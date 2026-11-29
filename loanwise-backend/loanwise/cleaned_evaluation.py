"""Frozen cleaned_v1 reused-test evaluation. No training, tuning or activation."""
import csv
from datetime import datetime
import importlib.metadata
import io
import json
from pathlib import Path
import platform
import time
import warnings
from zoneinfo import ZoneInfo
import joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve
from threadpoolctl import threadpool_limits
from .final_evaluation import aggregate_metrics, verify_metrics_from_predictions, validation_reference
from .modeling import positive_scores
from .preparation import PROJECT_ROOT, SENTINEL_FLAG, feature_names, finite_matrix, sha256

LABEL='Evaluation on the previously used test partition.'


def now():return datetime.now(ZoneInfo('Asia/Dubai')).isoformat(timespec='microseconds')


def precision_text(metrics):
    return f'{metrics["precision"]:.6f}' if metrics['precision_defined'] else 'Undefined (no review flags)'


def freeze_selection(root=PROJECT_ROOT):
    """Persist before any test data loader runs; never silently rewrite a prior freeze."""
    root=Path(root);folder=root/'models/cleaned_v1'
    metadata_path=folder/'model_metadata.json';metadata=json.loads(metadata_path.read_text())
    if metadata['version']!='cleaned_v1' or metadata['threshold']!=.5:
        raise ValueError('Expected cleaned_v1 at the existing threshold 0.50.')
    # Selection determined exclusively by saved validation AP, before test access.
    learned={name:entry for name,entry in metadata['models'].items() if name!='dummy_prior'}
    if max(learned,key=lambda name:learned[name]['validation_metrics_at_0_50']['average_precision'])!='random_forest':
        raise ValueError('Requested RF is not the highest validation-AP candidate.')
    entry=metadata['models']['random_forest'];artifact=root/entry['artifact']
    if sha256(artifact)!=entry['artifact_sha256']:raise ValueError('Saved cleaned RF checksum mismatch.')
    for name,digest in metadata['code_sha256'].items():
        if sha256(root/name)!=digest:raise ValueError('Recorded training/preprocessing code changed.')
    for package,version in metadata['versions'].items():
        actual=platform.python_version() if package=='python' else importlib.metadata.version(package)
        if actual!=version:raise ValueError('Training dependency versions changed.')
    schema=json.loads((root/'docs/feature_schema.json').read_text())
    if sha256(root/'docs/feature_schema.json')!=metadata['schema_sha256'] or feature_names(schema)!=metadata['features']:
        raise ValueError('Schema or original features changed.')
    pipeline=joblib.load(artifact)
    preprocessor=pipeline.named_steps['preprocessing']
    if (pipeline.feature_names_in_.tolist()!=metadata['offline_input_columns']
            or preprocessor.get_feature_names_out().tolist()!=entry['transformed_features']
            or pipeline.named_steps['classifier'].get_params(deep=False)!=entry['parameters']):
        raise ValueError('Pipeline contract differs from training metadata.')
    frozen={'version':'cleaned_v1','model':'random_forest','artifact':entry['artifact'],
        'artifact_sha256':entry['artifact_sha256'],'threshold':.5,'features':metadata['features'],
        'offline_input_columns':metadata['offline_input_columns'],'schema_sha256':metadata['schema_sha256'],
        'transformed_features':entry['transformed_features'],'transformed_dimensions':entry['transformed_dimensions'],
        'fitted_preprocessing_joblib_hash':joblib.hash(preprocessor),'preprocessing_rules':metadata['preprocessing'],
        'model_settings':entry['parameters'],'training_metadata_sha256':sha256(metadata_path),
        'dataset':metadata['dataset'],'split_membership':metadata['split_membership'],
        'code_sha256':metadata['code_sha256'],'versions':metadata['versions'],
        'model_selection_reason':'Highest cleaned_v1 validation average precision.',
        'threshold_selection_reason':'Retain existing threshold 0.50 without new search; provisional, not business-optimal.',
        'evaluation_label':LABEL,'fresh_independent_holdout':False,
        'freeze_precedes_this_evaluation_test_access':True,'active_model_changed':False}
    path=folder/'final_selection.json'
    if path.exists():
        existing=json.loads(path.read_text())
        if {key:existing.get(key) for key in frozen}!=frozen:
            raise ValueError('Existing freeze differs; no reselection allowed.')
        frozen=existing
    else:
        frozen['frozen_at']=now()
        with path.open('x') as stream:json.dump(frozen,stream,indent=2);stream.write('\n')
    return frozen,pipeline,metadata


def load_frozen_test(root,selection):
    """Read only saved test members' cleaned features, ordered exactly by membership."""
    root=Path(root);source=root/selection['dataset']['path']
    if sha256(source)!=selection['dataset']['sha256']:raise ValueError('Frozen cleaned dataset changed.')
    memberships={}
    seen=set()
    for name,reference in selection['split_membership'].items():
        path=root/reference['path']
        if sha256(path)!=reference['sha256']:raise ValueError('Membership checksum mismatch.')
        ids=pd.read_csv(path).SK_ID_CURR
        if ids.isna().any() or ids.duplicated().any() or len(ids)!=reference['rows'] or seen&set(ids):
            raise ValueError('Invalid/overlapping saved membership.')
        seen.update(ids);memberships[name]=ids
    if len(seen)!=selection['dataset']['rows']:raise ValueError('Membership coverage size mismatch.')
    wanted={str(identifier) for identifier in memberships['test']}
    columns=selection['offline_input_columns']+['SK_ID_CURR','TARGET']
    buffer=[];observed=set()
    with source.open(newline='') as stream:
        reader=csv.reader(stream);header=next(reader)
        if len(header)!=selection['dataset']['columns'] or len(set(header))!=len(header):raise ValueError('Dataset shape changed.')
        positions=[header.index(name) for name in columns];id_position=header.index('SK_ID_CURR')
        for row in reader:
            identifier=row[id_position]
            if identifier in observed:raise ValueError('Duplicate applicant in cleaned dataset.')
            observed.add(identifier)
            if identifier in wanted:buffer.append([row[position] for position in positions])
    if observed!={str(identifier) for identifier in seen}:raise ValueError('Membership does not cover input applicants.')
    stream=io.StringIO();writer=csv.writer(stream);writer.writerow(columns);writer.writerows(buffer);stream.seek(0)
    frame=pd.read_csv(stream,low_memory=False).set_index('SK_ID_CURR')
    if not frame.index.is_unique or set(frame.index)!=set(memberships['test']):raise ValueError('Test membership incomplete.')
    frame=frame.loc[memberships['test'].to_numpy()]
    y=frame.TARGET.reset_index(drop=True)
    if y.isna().any() or set(y.unique())!={0,1}:raise ValueError('Invalid test labels.')
    return frame[selection['offline_input_columns']].reset_index(drop=True),y


def figures(y,scores,metrics,folder):
    folder.mkdir()
    fig,axis=plt.subplots(figsize=(6.7,5),constrained_layout=True)
    matrix=np.array(metrics['confusion_matrix']['matrix']);axis.imshow(matrix,cmap='Blues')
    labels=[['TN','FP'],['FN','TP']]
    for (i,j),value in np.ndenumerate(matrix):
        axis.text(j,i,f'{labels[i][j]}\n{value:,}',ha='center',va='center',fontsize=16,color='white' if value>matrix.max()/2 else '#12304A')
    axis.set(xticks=[0,1],yticks=[0,1],xticklabels=['No review flag','Review flag'],yticklabels=['TARGET=0','TARGET=1'],xlabel='Predicted review flag',ylabel='Observed target',title='cleaned_v1 · threshold 0.50\nPreviously used test partition')
    fig.savefig(folder/'test_confusion_matrix.png',dpi=160);plt.close(fig)
    precision,recall,thresholds=precision_recall_curve(y,scores)
    fig,axis=plt.subplots(figsize=(7.4,5),constrained_layout=True)
    axis.step(recall,precision,where='post',color='#008B8B',label=f'Random Forest: average precision={metrics["average_precision"]:.4f}')
    axis.axhline(metrics['target_prevalence'],linestyle=':',color='#718096',label='Observed prevalence')
    if metrics['precision_defined']:axis.scatter([metrics['recall']],[metrics['precision']],color='#12304A',label='Fixed threshold 0.50')
    axis.set(xlabel='Recall',ylabel='Precision',xlim=(0,1),ylim=(0,1),title='cleaned_v1 precision–recall\nPreviously used test partition')
    axis.legend(fontsize=8);axis.grid(alpha=.2)
    fig.savefig(folder/'test_precision_recall.png',dpi=160);plt.close(fig)
    # Aggregate curve, not applicant records. Last PR endpoint has no threshold.
    pd.DataFrame({'precision':precision,'recall':recall,'threshold':np.r_[thresholds,np.nan]}).to_csv(folder/'test_precision_recall.csv',index=False)


def comparison_table(rows):
    keys=['sample_count','target_prevalence_percentage','average_precision','roc_auc','precision','recall','f1','tn','fp','fn','tp','flagged_count','flagged_percentage']
    lines=['| Metric | cleaned_v1 validation | cleaned_v1 reused test | Original test benchmark |','| --- | ---: | ---: | ---: |']
    for key in keys:
        cells=[]
        for row in rows:
            value=row[key]
            cells.append(precision_text(row) if key=='precision' else (f'{value:.6f}' if isinstance(value,float) else str(value)))
        lines.append('| '+key+' | '+' | '.join(cells)+' |')
    return '\n'.join(lines)


def main():
    root=PROJECT_ROOT;folder=root/'reports/cleaned_v1';models=root/'models/cleaned_v1'
    output_paths=[folder/'final_test_metrics.json',folder/'final_test_evaluation.md',folder/'evaluation_metadata.json',folder/'test_comparison.csv',folder/'test_figures',models/'model_card.md']
    if any(path.exists() for path in output_paths):raise FileExistsError('Evaluation outputs already exist; no artifacts overwritten.')
    protected_paths=[p for directory in ['models','reports','data','loanwise-frontend','loanwise-infra'] for p in (root/directory).rglob('*') if p.is_file() and not any(part in p.parts for part in ['node_modules','dist','.verification','__pycache__'])]
    protected={str(path.relative_to(root)):sha256(path) for path in protected_paths}
    started=time.perf_counter()
    selection,pipeline,metadata=freeze_selection(root)  # MUST precede test loader.
    selection_path=models/'final_selection.json';selection_sha=sha256(selection_path)
    evaluation_started=now()
    if selection['frozen_at']>evaluation_started:raise ValueError('Freeze timestamp is after evaluation start.')
    # Test data is accessed only after persisted freeze and identity checks.
    X,y=load_frozen_test(root,selection)
    state=joblib.hash(pipeline)
    with warnings.catch_warnings(record=True) as captured,threadpool_limits(limits=2):
        warnings.simplefilter('always')
        preprocessor=pipeline.named_steps['preprocessing'];matrix=preprocessor.transform(X);finite_matrix(matrix)
        if matrix.shape[1]!=selection['transformed_dimensions']:raise ValueError('Transformed dimension mismatch.')
        names=preprocessor.get_feature_names_out().tolist()
        if names!=selection['transformed_features'] or names.count('sentinel__'+SENTINEL_FLAG)!=1:raise ValueError('Transformed schema changed.')
        indicator=matrix[:,names.index('sentinel__'+SENTINEL_FLAG)]
        np.testing.assert_array_equal(indicator.toarray().ravel() if hasattr(indicator,'toarray') else indicator.ravel(),X[SENTINEL_FLAG].to_numpy())
        scores=positive_scores(pipeline,X)
        restored=joblib.load(root/selection['artifact'])
        np.testing.assert_allclose(positive_scores(restored,X),scores,rtol=1e-12,atol=1e-12)
        if state!=joblib.hash(pipeline):raise ValueError('Scoring modified fitted state.')
    metrics=aggregate_metrics(y,scores);verify_metrics_from_predictions(y,scores,metrics)
    validation=metadata['models']['random_forest']['validation_metrics_at_0_50'].copy()
    validation=validation_reference(pd.Series(validation))
    original_path=root/'reports/final_test_metrics.json';original=json.loads(original_path.read_text())
    if original['test_membership_sha256']!=selection['split_membership']['test']['sha256']:raise ValueError('Original benchmark uses different test applicants.')
    if original['test']['positive_count']!=metrics['positive_count'] or original['test']['sample_count']!=metrics['sample_count']:raise ValueError('Test label integrity changed.')
    prior=metadata['target_counts']['train']['1']/sum(metadata['target_counts']['train'].values())
    dummy=aggregate_metrics(y,np.full(len(y),prior));verify_metrics_from_predictions(y,np.full(len(y),prior),dummy)
    result={'version':'cleaned_v1','evaluation_label':LABEL,'fresh_independent_holdout':False,'selection_frozen_at':selection['frozen_at'],
        'evaluation_started_at':evaluation_started,'selection_sha256':selection_sha,'model':'random_forest','threshold':.5,
        'artifact_sha256':selection['artifact_sha256'],'dataset':selection['dataset'],'test_membership':selection['split_membership']['test'],
        'test':metrics,'corresponding_validation':validation,'original_test_benchmark':{'dataset_version':'Original historical benchmark, before deliberate modification and cleaning.','dataset_sha256':original['raw_sha256'],'artifact_sha256':original['artifact_sha256'],'metrics':original['test'],'source_sha256':sha256(original_path)},
        'comparisons':{label:{key:metrics[key]-reference[key] for key in ['average_precision','roc_auc','precision','recall','f1','flagged_percentage','tn','fp','fn','tp','flagged_count']} for label,reference in [('test_minus_cleaned_validation',validation),('cleaned_test_minus_original_test',original['test'])]},
        'dummy_training_prior_reference':{'training_prior':prior,'test':dummy,'method':'Constant prior from saved training class counts, not fitted on test.'},
        'software_conventions':{'undefined_precision':'Numerical precision=0 with precision_defined=false follows zero_division=0. Human-readable reports label this Undefined (no review flags).','f1':'Zero when there are positive outcomes but no positive predictions.'},
        'warnings':[{'category':w.category.__name__,'message':str(w.message)} for w in captured],
        'verification':{'frozen_before_this_evaluation_test_access':True,'metrics_independently_verified_from_predictions':True,'reload_scores_match_1e_12':True,'fitted_state_unchanged':True,'stored_indicator_preserved_once':True,'no_retraining_tuning_recalibration_or_threshold_change':True},
        'applicant_level_outputs_saved':False,'activated':False,'calibrated_probability':False}
    figures(y,scores,metrics,folder/'test_figures')
    rows=[{'population':'cleaned_v1 validation','dataset_version':'cleaned_v1',**validation},{'population':LABEL,'dataset_version':'cleaned_v1',**metrics},{'population':'Original previously used test benchmark','dataset_version':'original',**original['test']}]
    pd.DataFrame([{key:value for key,value in row.items() if key!='confusion_matrix'} for row in rows]).to_csv(folder/'test_comparison.csv',index=False)
    # Serialize, reload and verify the actual saved metrics against predictions.
    (folder/'final_test_metrics.json').write_text(json.dumps(result,indent=2)+'\n')
    saved=json.loads((folder/'final_test_metrics.json').read_text())
    verify_metrics_from_predictions(y,scores,saved['test'])
    verify_metrics_from_predictions(y,np.full(len(y),prior),saved['dummy_training_prior_reference']['test'])
    table=comparison_table([validation,metrics,original['test']])
    write_documents(models,folder,result,metadata,table)
    changed=[name for name,digest in protected.items() if sha256(root/name)!=digest]
    if changed or sha256(selection_path)!=selection_sha:raise ValueError('Protected artifacts changed.')
    evaluation={'version':'cleaned_v1','evaluation_label':LABEL,'selection_sha256':selection_sha,
        'training_metadata_sha256':sha256(models/'model_metadata.json'),'versions':metadata['versions'],'preprocessing':selection['preprocessing_rules'],
        'features':selection['features'],'transformed_features':selection['transformed_features'],
        'evaluation_code_sha256':{str(p.relative_to(root)):sha256(p) for p in [Path(__file__),root/'loanwise-backend/scripts/evaluate_cleaned_v1.py',root/'loanwise-backend/loanwise/final_evaluation.py']},
        'protected_files_unchanged':protected,'runtime_seconds':time.perf_counter()-started,'no_activation':True,
        'outputs_sha256':{str(p.relative_to(root)):sha256(p) for p in [selection_path,models/'model_card.md',*sorted(folder.glob('final_test*')),*sorted((folder/'test_figures').iterdir()),folder/'test_comparison.csv']}}
    (folder/'evaluation_metadata.json').write_text(json.dumps(evaluation,indent=2)+'\n')
    print(json.dumps({'label':LABEL,'test':metrics,'warnings':result['warnings'],'protected_files_unchanged':len(protected)},indent=2))


def write_documents(models,folder,result,metadata,comparison):
    metrics=result['test'];dummy=result['dummy_training_prior_reference']['test']
    shared=f'''{LABEL}

This is **not a fresh independent holdout**: these applicants were evaluated in the original benchmark. The model and threshold were frozen before this evaluation's test access, using cleaned_v1 validation average precision, not these test results. Reused validation and test evidence limits independent generalization claims. No selection, tuning, recalibration or threshold change followed evaluation.

## Actual results at threshold 0.50

{comparison}

Comparison columns distinguish cleaned_v1 validation, cleaned_v1 test inputs, and the **original input-data version** test benchmark. The applicant membership/labels are the same; both the training/input-data version and fitted model differ. Differences are descriptive, not an isolated causal estimate of cleaning benefit or statistical significance.

The test population contains **{metrics['sample_count']:,}** applications, **{metrics['positive_count']:,}** TARGET=1 outcomes (**{metrics['target_prevalence_percentage']:.6f}%**). TARGET=1 means repayment difficulties under the original dataset definition; TARGET=0 means otherwise.

Confusion matrix (rows observed TARGET [0,1], columns review flag [0,1]):

| | No review flag | Review flag |
| --- | ---: | ---: |
| TARGET=0 | TN = {metrics['tn']:,} | FP = {metrics['fp']:,} |
| TARGET=1 | FN = {metrics['fn']:,} | TP = {metrics['tp']:,} |

**{metrics['flagged_count']:,} / {metrics['sample_count']:,} ({metrics['flagged_percentage']:.6f}%)** are flagged for additional review. False positives are review flags among TARGET=0 cases; false negatives are observed repayment-difficulty cases without a flag. This supports review, never automatic loan approval or rejection.

Training-prior reference: constant score from saved training prevalence, not test fitting. Average precision {dummy['average_precision']:.6f}, ROC-AUC {dummy['roc_auc']:.6f}, precision **{precision_text(dummy)}**, recall {dummy['recall']:.6f}, F1 {dummy['f1']:.6f}, flagged {dummy['flagged_count']}. Numerical JSON uses precision=0 with precision_defined=false under sklearn's zero_division=0 convention; this is a software convention, not defined precision.
'''
    report=f'''# LoanWise cleaned_v1 frozen evaluation

{shared}

## Provenance and verification

Frozen pipeline SHA-256: `{result['artifact_sha256']}`. Freeze timestamp: {result['selection_frozen_at']}; evaluation began: {result['evaluation_started_at']}. Freeze-file SHA-256: `{result['selection_sha256']}`. Input derivative SHA-256: `{result['dataset']['sha256']}`.

The saved pipeline was only transformed/scored, never fitted. Current 20 original features and the preserved employment indicator passed through the saved preprocessing once, yielding 137 finite transformed inputs. Full prediction scores matched after reload within 1e-12 and fitted state stayed unchanged. Independent grouped-score average precision, rank-based ROC-AUC and confusion/workload arithmetic verified the JSON after saving. Curves are computed from actual scores, not reconstructed from summary metrics. No applicant-level outputs were saved. All pre-existing artifacts and the freeze were checksum-verified unchanged; detailed evidence is in evaluation_metadata.json.

Warnings: {json.dumps(result['warnings'])}. No activation, website statistics update, deployment or push. See models/cleaned_v1/model_card.md for purpose, limitations and data-quality disclosures.
'''
    (folder/'final_test_evaluation.md').write_text(report)
    features=', '.join(f'`{name}`' for name in metadata['features'])
    card=f'''# LoanWise cleaned_v1 model card

## Purpose and status

Inactive academic loan-review support prototype, not an operational lending decision system. Saved Random Forest; threshold 0.50 is provisional, not business-optimal. Current website/API still use the original benchmark model and its explanations. This version has not been activated or deployed.

## Dataset, procedure and introduced issues

Historical [Home Credit Default Risk](https://www.kaggle.com/competitions/home-credit-default-risk/data) application_train population, not a representative sample of current applicants or other countries. Original competition histories do not establish present-day applicability.

**Additional data-quality issues were deliberately introduced for an academic cleaning demonstration.** The modified raw had 308,511 rows including 1,000 appended exact duplicates. Documented cleaning retained 307,511 applicants: 2,000 category-label corrections; 2,000 formatted numeric values parsed; 600 invalid negative values and 400 documented extreme markers changed to missing; 55,374 employment placeholders marked missing with their indicator preserved. Original-source findings are distinct from introduced issues. Missing observations removed by the exercise were not recovered. Unknown codes and unresolved currency/payment periods, car-age units and event definitions remain explicit. No corruption manifest or backup feature values restored missing information.

Existing 215,257/46,127/46,127 train/validation/test memberships were reused with unique IDs, complete coverage, no overlaps and unchanged per-applicant TARGET labels. Preprocessing learned only from training X: numeric median imputation/scaling, constant categorical missing token, training-only one-hot vocabularies, 20 original missing indicators and one preserved employment flag; 137 transformed inputs. ID/TARGET are never predictors. No oversampling, new hyperparameter/threshold search or recalibration.

Selected original features: {features}.

External scores, direct gender, age, family status/composition and education were excluded according to the existing feature decisions. Selected work, income, housing, asset and contact fields/missingness can still act as demographic proxies; excluding direct attributes does not establish fairness. No fairness certification is claimed.

Classifier settings: 80 trees, max_depth=12, min_samples_leaf=40, max_samples=0.65, sqrt features, random_state=42, n_jobs=2, class_weight=balanced_subsample. Inverse-frequency weighting emphasizes the minority outcome within bootstrap samples and can shift score levels. Scores have **not been established as calibrated probabilities**. No individual-explanation compatibility or deployment verification is claimed for this inactive version.

{shared}

## Limitations and permitted next steps

The historical data and deliberate missingness constrain transfer to current applicants and other countries. Repayment labels have the original competition definition, not a universal default guarantee. Review workload, false positives and missed difficulties are material; business costs/capacity are not agreed. Missingness bias, proxy effects, subgroup fairness, calibration and temporal/geographic validation remain unresolved. Small differences against the original benchmark do not prove improvement. Preserve this freeze and all evaluation results; do not tune or change threshold in response to test results. Activation, live explanations and deployment require separate authorization and verification.

Frozen artifact SHA-256 `{result['artifact_sha256']}`; cleaned input SHA-256 `{result['dataset']['sha256']}`. Full model versions, schema, parameters, code hashes and training warnings are in model_metadata.json; evaluation provenance and verification are in reports/cleaned_v1/evaluation_metadata.json. Saved metrics were independently checked against actual predictions; no applicant records are exposed.
'''
    (models/'model_card.md').write_text(card)
