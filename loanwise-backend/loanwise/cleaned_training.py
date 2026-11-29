"""Isolated fixed-setting cleaned_v1 training and validation; no test evaluation."""
from datetime import datetime
import importlib.metadata
import json
from pathlib import Path
import platform
import resource
import shutil
import tempfile
import time
import warnings
from zoneinfo import ZoneInfo
import joblib
import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits
from .cleaned_modeling import VERSION, CLEANING_RUN, load_cleaned_training, make_cleaned_preprocessor
from .modeling import estimators, positive_scores, validation_metrics
from .preparation import (PROJECT_ROOT, SENTINEL_FLAG, feature_names, finite_matrix,
                          sha256, verify_fitted_training_state)


def checksums(paths):
    return {str(p.relative_to(PROJECT_ROOT)):sha256(p) for p in paths}


def verify_reload(pipeline, restored, X, values, schema):
    np.testing.assert_allclose(positive_scores(restored,X),values,rtol=1e-12,atol=1e-12)
    np.testing.assert_array_equal(pipeline.predict(X),restored.predict(X))
    preprocess=restored.named_steps['preprocessing']
    normalized=preprocess.named_steps['application'].transform(X)
    np.testing.assert_array_equal(normalized[SENTINEL_FLAG],X[SENTINEL_FLAG])
    names=preprocess.get_feature_names_out().tolist()
    if names.count('sentinel__'+SENTINEL_FLAG)!=1:
        raise ValueError('Employment indicator missing or duplicated.')
    matrix=preprocess.transform(X);finite_matrix(matrix)
    sentinel=matrix[:,names.index('sentinel__'+SENTINEL_FLAG)]
    np.testing.assert_array_equal(sentinel.toarray().ravel() if hasattr(sentinel,'toarray') else np.asarray(sentinel).ravel(),X[SENTINEL_FLAG].to_numpy())
    probe=X.iloc[:2].copy();probe['OWN_CAR_AGE']=np.nan;probe['OCCUPATION_TYPE']='__CLEANED_V1_UNSEEN__'
    positive_scores(restored,probe)
    # Public form contract has 20 original fields, never asks for the derived flag.
    demo=json.loads((PROJECT_ROOT/'loanwise-backend/examples/demonstration_input.json').read_text())
    form=pd.DataFrame([demo]).reindex(columns=feature_names(schema))
    for employed in [form.at[0,'DAYS_EMPLOYED'],365243,np.nan]:
        form['DAYS_EMPLOYED']=employed
        online=preprocess.named_steps['application'].transform(form)
        offline=form.copy();offline[SENTINEL_FLAG]=float(employed==365243)
        if employed==365243:offline['DAYS_EMPLOYED']=np.nan
        pd.testing.assert_frame_equal(online,preprocess.named_steps['application'].transform(offline))
        np.testing.assert_allclose(positive_scores(restored,form),positive_scores(restored,offline),rtol=1e-12,atol=1e-12)
    return {'reload_all_validation_scores_match_1e_12':True,'reload_native_labels_match':True,
            'finite_validation_inputs':True,'stored_employment_indicator_preserved_once':True,
            'unseen_category_and_optional_missing':True,'existing_20_field_form_compatible':True,
            'form_vs_explicit_cleaned_handoff_parity':True}


def table(frame):
    lines=['| '+' | '.join(frame.columns)+' |','| '+' | '.join(['---']*len(frame.columns))+' |']
    for row in frame.itertuples(index=False,name=None):
        lines.append('| '+' | '.join(f'{v:.6f}' if isinstance(v,float) else str(v) for v in row)+' |')
    return '\n'.join(lines)


def main():
    started=time.perf_counter();root=PROJECT_ROOT
    destination_models=root/'models'/VERSION;destination_reports=root/'reports'/VERSION
    if destination_models.exists() or destination_reports.exists():
        raise FileExistsError('cleaned_v1 already exists; no artifacts overwritten.')
    # Protect all pre-existing model/evaluation/data artifacts, including the old freeze.
    protected_paths=[p for folder in ['models','reports','data'] for p in (root/folder).rglob('*') if p.is_file()]
    protected=checksums(protected_paths)
    original_path=root/'models/model_metadata.json'
    original=json.loads(original_path.read_text())
    versions={name:importlib.metadata.version(name) for name in original['versions'] if name!='python'}
    versions['python']=platform.python_version()
    if versions!=original['versions']:raise ValueError('Environment differs from original benchmark; do not silently upgrade.')
    candidates=estimators()
    for name,model in candidates.items():
        if model.get_params(deep=False)!=original['models'][name]['parameters']:
            raise ValueError('Candidate settings differ from original benchmark.')
    if sha256(root/'data/original/application_train.csv')!=original['raw_sha256']:
        raise ValueError('Original identity/target integrity source checksum mismatch.')
    benchmark=pd.read_csv(root/'reports/model_comparison.csv')
    if sha256(root/'reports/model_comparison.csv')!=original['report_files_sha256']['reports/model_comparison.csv']:
        raise ValueError('Original validation report changed.')
    data,schema,manifest,cleaning,integrity=load_cleaned_training()
    train,y_train=data['train'];validation,y_validation=data['validation']
    features=feature_names(schema)
    if features!=original['features'] or {'SK_ID_CURR','TARGET'}&set(features):raise ValueError('Predictor contract changed.')
    root.joinpath('models').mkdir(exist_ok=True);root.joinpath('reports').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.cleaned_v1-',dir=root/'models') as tmp_models, tempfile.TemporaryDirectory(prefix='.cleaned_v1-',dir=root/'reports') as tmp_reports:
        staging_models=Path(tmp_models);staging_reports=Path(tmp_reports)
        details={};rows=[]
        for name,classifier in candidates.items():
            print(f'Training {name}: {len(train):,} training / {len(validation):,} validation; fixed threshold 0.50.',flush=True)
            tick=time.perf_counter()
            with warnings.catch_warnings(record=True) as captured,threadpool_limits(limits=2):
                warnings.simplefilter('always')
                preprocessing=make_cleaned_preprocessor(schema)
                matrix=preprocessing.fit_transform(train)  # No y in any learned transformation.
                finite_matrix(matrix);verify_fitted_training_state(preprocessing,train)
                names=preprocessing.get_feature_names_out().tolist()
                classifier.fit(matrix,y_train);del matrix
                fit_seconds=time.perf_counter()-tick
                pipeline=Pipeline([('preprocessing',preprocessing),('classifier',classifier)])
                before=joblib.hash(pipeline)
                tick=time.perf_counter();values=positive_scores(pipeline,validation);score_seconds=time.perf_counter()-tick
                path=staging_models/f'{name}.joblib';joblib.dump(pipeline,path,compress=3)
                restored=joblib.load(path)
                verification=verify_reload(pipeline,restored,validation,values,schema)
                if before!=joblib.hash(pipeline):raise ValueError('Validation changed fitted pipeline state.')
            warning_rows=[{'category':w.category.__name__,'message':str(w.message)} for w in captured]
            metrics=validation_metrics(y_validation,values,.5)
            rows.append({'model':name,**metrics,'fit_seconds':fit_seconds,'validation_score_seconds':score_seconds})
            details[name]={'classifier':type(classifier).__name__,'parameters':classifier.get_params(deep=False),
                'artifact':str((destination_models/path.name).relative_to(root)),'artifact_sha256':sha256(path),
                'artifact_bytes':path.stat().st_size,'fit_seconds_including_training_preprocessing_checks':fit_seconds,
                'validation_score_seconds':score_seconds,'validation_metrics_at_0_50':metrics,
                'transformed_features':names,'transformed_dimensions':len(names),'warnings':warning_rows,
                'convergence_warning':any(issubclass(w.category,ConvergenceWarning) for w in captured),
                'iterations':classifier.n_iter_.tolist() if hasattr(classifier,'n_iter_') else None,
                'verification':{**verification,'training_only_preprocessing_statistics':True,'validation_did_not_change_fitted_state':True}}
            print(f'{name}: AP={metrics["average_precision"]:.6f}, ROC-AUC={metrics["roc_auc"]:.6f}, F1={metrics["f1"]:.6f}; fit={fit_seconds:.1f}s; warnings={len(warning_rows)}.',flush=True)
            del restored,pipeline,preprocessing
        comparison=pd.DataFrame(rows)
        comparison.to_csv(staging_reports/'model_comparison.csv',index=False)
        keys=['average_precision','roc_auc','precision','recall','f1','flagged_percentage','tn','fp','fn','tp']
        versus=comparison[['model']+keys].merge(benchmark[['model']+keys],on='model',suffixes=('_cleaned_v1','_original'),validate='one_to_one')
        for key in keys:versus[f'{key}_delta']=versus[f'{key}_cleaned_v1']-versus[f'{key}_original']
        versus.to_csv(staging_reports/'original_benchmark_comparison.csv',index=False)
        code_paths=[Path(__file__),Path(__file__).with_name('cleaned_modeling.py'),Path(__file__).with_name('modified_cleaning.py'),Path(__file__).with_name('cleaning_rules_v1.json'),Path(__file__).with_name('modeling.py'),Path(__file__).with_name('preparation.py'),root/'loanwise-backend/scripts/train_cleaned_v1.py']
        provenance_paths=[root/'docs/feature_schema.json',root/'docs/feature_selection.md',root/'docs/dataset_modification/cleaning_v1.md',root/'data/processed/preparation_manifest.json',original_path,root/'reports/model_comparison.csv',root/f'reports/modified_dataset/cleaning_v1/{CLEANING_RUN}/cleaning_report.json',root/'requirements.txt']
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if platform.system()=='Darwin' else 1024)
        metadata={'version':VERSION,'generated_at':datetime.now(ZoneInfo('Asia/Dubai')).isoformat(timespec='seconds'),
            'dataset':{'path':'data/processed/application_train_cleaned.csv','sha256':cleaning['cleaned_sha256'],
                       'rows':cleaning['cleaned_rows'],'columns':cleaning['output_columns'],'cleaning_rules':cleaning['rules_version'],
                       'cleaning_run':CLEANING_RUN,'disclosure':'Additional data-quality issues were deliberately introduced for an academic cleaning demonstration.'},
            'features':features,'schema_version':schema['schema_version'],'schema_sha256':sha256(root/'docs/feature_schema.json'),
            'offline_input_columns':features+[SENTINEL_FLAG],'online_original_fields':features,
            'preprocessing':{'deterministic_boundary':'CleanedApplicationFeatures: stored indicator handoff for cleaned records; original-form normalization only when no stored indicator is supplied.',
                'employment_indicator':'Preserved from cleaning, passed through once; never reconstructed from already-missing employment.',
                'numeric':'Training median (keep_empty_features=True), then training StandardScaler.',
                'categorical':'Constant __MISSING__ token; training vocabulary OneHotEncoder(handle_unknown=ignore).',
                'missing_indicators':'All 20 original fields, plus exactly one preserved employment-placeholder indicator.',
                'learned_fit_population':'Training X only, with no y supplied to preprocessing; fresh preprocessor per candidate.',
                'outliers':'No additional deletion, capping, or value restoration.'},
            'membership_integrity':integrity,'split_recreated':False,
            'split_membership':{name:{'path':f'data/processed/{name}_ids.csv','sha256':manifest['files_sha256'][f'{name}_ids.csv'],'rows':manifest['partitions'][name]['rows']} for name in ['train','validation','test']},
            'target_counts':{name:{str(k):int(v) for k,v in y.value_counts().items()} for name,(_,y) in data.items()},
            'test_context':'Original test partition was previously evaluated. It is not new or previously unseen. This stage checks only its ID/label integrity; no test evaluation or test-feature use.',
            'test_evaluated_in_this_run':False,'hyperparameter_search':False,'threshold_search':False,'threshold':.5,
            'threshold_reason':'Reuse existing 0.50 as requested; provisional, not business-optimal.',
            'random_state':42,'native_thread_limit':2,'forest_workers':2,'oversampling':False,
            'class_weight_reason':original['class_weight_reason'],'balanced_training_weights':{str(label):len(y_train)/(2*int(y_train.eq(label).sum())) for label in [0,1]},
            'calibrated_probability':False,'versions':versions,'platform':platform.platform(),'machine':platform.machine(),
            'models':details,'code_sha256':checksums(code_paths),'provenance_sha256':checksums(provenance_paths),
            'report_files_sha256':{f'reports/{VERSION}/{p.name}':sha256(p) for p in staging_reports.iterdir()},
            'runtime_seconds_to_reports':time.perf_counter()-started,'process_peak_rss_mib':rss,
            'active_model_changed':False}
        current=checksums(protected_paths)
        if current!=protected:raise ValueError('An existing data/model/report artifact changed; refusing publication.')
        metadata['preexisting_artifact_checksums_verified_unchanged']=len(protected)
        (staging_models/'model_metadata.json').write_text(json.dumps(metadata,indent=2)+'\n')
        write_report(staging_reports,metadata,comparison,versus)
        # Both destinations were checked absent. No existing benchmark outputs are replaced.
        destination_models.mkdir();destination_reports.mkdir()
        for p in staging_models.iterdir():shutil.move(str(p),destination_models/p.name)
        for p in staging_reports.iterdir():shutil.move(str(p),destination_reports/p.name)
    print('cleaned_v1 saved separately. No test evaluation, active-model activation, or threshold search.',flush=True)


def write_report(folder,metadata,comparison,versus):
    warning_text='\n'.join(f'- {name}: {w["category"]}: {w["message"]}' for name,entry in metadata['models'].items() for w in entry['warnings']) or 'No warnings captured, including no convergence warnings.'
    metric_columns=['model','average_precision','roc_auc','precision','recall','f1','tn','fp','fn','tp','flagged_count','flagged_percentage']
    compact=versus[['model','average_precision_original','average_precision_cleaned_v1','average_precision_delta','roc_auc_original','roc_auc_cleaned_v1','f1_original','f1_cleaned_v1']]
    best=comparison[comparison.model!='dummy_prior'].sort_values('average_precision',ascending=False).iloc[0]
    body=f'''# LoanWise cleaned_v1 training and validation

Generated {metadata['generated_at']}. These are actual results for a separate, inactive model version. Additional data-quality issues were deliberately introduced for an academic cleaning demonstration.

## Membership and integrity boundaries

Input: `{metadata['dataset']['path']}`, SHA-256 `{metadata['dataset']['sha256']}`; {metadata['dataset']['rows']:,} unique applications, 122 original columns plus the preserved employment indicator.

Existing ordered memberships were reused, not recreated: training {metadata['split_membership']['train']['rows']:,}, validation {metadata['split_membership']['validation']['rows']:,}, test {metadata['split_membership']['test']['rows']:,}. Unique IDs, complete coverage, no overlap, and unchanged TARGET per applicant were verified. Original backup reads selected only ID/TARGET for independent integrity checking, never training features or replacement values. No corruption manifest was used. Test rows were filtered out before feature selection/type inference in the modeling loader.

**The original test set has already been evaluated. It is not a new or previously unseen holdout.** This run accessed its IDs/labels only for membership and integrity checks, not performance, tuning, transformation or model selection. No test features were retained and no test scores were computed. Reused validation also means this comparison is not independent new performance evidence.

## Predictors and training-only preprocessing

The unchanged 20 original predictors and schema are recorded in `models/cleaned_v1/model_metadata.json`. ID and TARGET never enter X. Cleaned training records carry the existing employment flag as auxiliary preprocessing input, not an additional original form predictor. It survives cleaning, is passed through exactly once, and is not regenerated from already-missing employment values. The complete pipelines also accept the unchanged 20-field form via the original deterministic normalizer, once only; future API integration still requires separate authorization and explanation compatibility work.

Fresh numeric median imputers/scalers and categorical constant-missing/one-hot encoders fit only training X; no y was supplied to preprocessing. Every original field has a missing indicator. Encoder vocabularies are training-only and unseen categories are ignored safely. No new capping, restoration, resampling or outlier rules were applied. Actual transformed dimensions: {', '.join(f'{name}={entry["transformed_dimensions"]}' for name,entry in metadata['models'].items())}.

All classifier parameter dictionaries were checked for exact equality with original metadata. Dummy uses prior with no class weights. Logistic Regression uses balanced weights, C=1, lbfgs, L2/l1_ratio=0, max_iter=1000, tol=1e-4. Random Forest uses 80 trees, depth 12, minimum leaf 40, max_samples=0.65, sqrt features, balanced_subsample, two workers. Seed 42 wherever supported; native threads limited to two. No hyperparameter or threshold search. Weighted scores are uncalibrated and are not established real-world probabilities.

## Validation at the existing threshold 0.50

TARGET=1 means repayment difficulties under the original dataset definition. Review flags use score >= 0.50, not lending decisions. Average precision is explicitly sklearn average precision, not a reconstructed curve or trapezoidal PR area. Zero-division precision/F1 are reported as zero; dummy precision is undefined because it flags no one.

{table(comparison[metric_columns])}

Confusion counts are explicit: TN=correct no flag; FP=unnecessary review flag against the observed target; FN=missed repayment difficulty; TP=flagged observed difficulty. These are historical outcomes, not causal or current-applicant guarantees.

## Comparison with the original validation benchmark

Same applicants, labels, settings and threshold; values come from the saved original report and this actual run. Full deltas, including workload and all confusion counts, are in `original_benchmark_comparison.csv`.

{table(compact)}

Deliberate missingness removed information; cleaning does not guarantee improved prediction. Small changes are descriptive, with no statistical-significance claim. The class balance remains {metadata['target_counts']}. Provisional research candidate by highest validation average precision among the two learned models: **{best['model']}**. Threshold remains 0.50 without searching alternatives and is not business-optimal.

## Runtime, warnings and verification

Runtime to reports: {metadata['runtime_seconds_to_reports']:.2f}s; process peak RSS: {metadata['process_peak_rss_mib']:.1f} MiB. Per-model fit/score times, parameters, iteration counts, package/code versions, checksums and full feature names are in the model metadata.

{warning_text}

All saved pipelines reloaded with full validation scores matching within 1e-12 and native labels identical. Training-only imputer/scaler/vocabulary statistics were checked independently. Finite inputs, stored-indicator preservation exactly once, missing/unseen handling and 20-field form parity (including raw employment sentinel vs explicit cleaned handoff) passed. {metadata['preexisting_artifact_checksums_verified_unchanged']} pre-existing data/model/report artifacts retained their checksums.

The version is ready for a separately authorized **frozen** evaluation stage as an academic comparison, subject to the limitations above and any recorded convergence warning. Any later test results must be labelled reused-test benchmark evidence, not a fresh holdout. Freeze model identity and threshold before evaluation; do not select among candidates/thresholds using test results. No deployment, active-model promotion, calibrated-probability, fairness or operational-lending claim is made. Original API/website/explanations and benchmark artifacts remain unchanged.
'''
    (folder/'model_validation.md').write_text(body)
