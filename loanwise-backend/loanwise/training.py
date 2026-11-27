"""Reproducible local training and validation of three fixed candidate pipelines."""

from datetime import datetime
import importlib.metadata
import json
from pathlib import Path
import platform
import resource
import time
import warnings
from zoneinfo import ZoneInfo

import joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import precision_recall_curve, roc_curve
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from .modeling import (
    THRESHOLDS, estimators, load_training_validation, positive_scores,
    recommend, validation_metrics,
)
from .preparation import (
    PROJECT_ROOT, SCHEMA_PATH, SOURCE_PATH, feature_names, finite_matrix,
    make_preprocessor, sha256, verify_fitted_training_state,
)


def markdown_table(frame):
    def cell(value):
        if isinstance(value, (float, np.floating)):
            return f'{value:.6f}'
        return str(value).replace('|', '\\|').replace('\n', ' ')
    lines = ['| ' + ' | '.join(frame.columns) + ' |',
             '| ' + ' | '.join(['---'] * len(frame.columns)) + ' |']
    lines += ['| ' + ' | '.join(cell(v) for v in row) + ' |'
              for row in frame.itertuples(index=False, name=None)]
    return '\n'.join(lines)


def plot_validation(y, scores, comparison, thresholds, recommended_model, folder):
    """Charts contain aggregate validation results only; never applicant scatterplots."""
    folder.mkdir(parents=True, exist_ok=True)
    palette = {'dummy_prior': '#718096', 'logistic_regression': '#12304A',
               'random_forest': '#008B8B'}
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), constrained_layout=True)
    for name, values in scores.items():
        row = comparison[comparison.model == name].iloc[0]
        precision, recall, _ = precision_recall_curve(y, values)
        axes[0].step(recall, precision, where='post', color=palette[name],
                     label=f'{name}: AP={row.average_precision:.4f}')
        fpr, tpr, _ = roc_curve(y, values)
        axes[1].plot(fpr, tpr, color=palette[name], label=f'{name}: ROC-AUC={row.roc_auc:.4f}')
    axes[0].axhline(float(np.mean(y)), color='#A0AEC0', linestyle=':', label='Validation prevalence')
    axes[0].set(xlabel='Recall', ylabel='Precision', title='Validation precision–recall (AP, not trapezoidal area)',
                xlim=(0, 1), ylim=(0, 1))
    axes[1].plot([0, 1], [0, 1], ':', color='#A0AEC0')
    axes[1].set(xlabel='False-positive rate', ylabel='Recall / true-positive rate',
                title='Validation ROC', xlim=(0, 1), ylim=(0, 1))
    for axis in axes:
        axis.legend(fontsize=8)
        axis.grid(alpha=.15)
    fig.savefig(folder / 'validation_curves.png', dpi=160)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(12, 4), constrained_layout=True)
    for axis, row in zip(axes, comparison.itertuples()):
        matrix = np.array([[row.tn, row.fp], [row.fn, row.tp]])
        axis.imshow(matrix, cmap='Blues')
        for (i, j), count in np.ndenumerate(matrix):
            axis.text(j, i, f'{count:,}', ha='center', va='center',
                      color='white' if count > matrix.max() / 2 else '#12304A')
        axis.set(xticks=[0, 1], yticks=[0, 1], xticklabels=['No flag', 'Review flag'],
                 yticklabels=['TARGET=0', 'TARGET=1'], xlabel='Predicted review flag',
                 ylabel='Observed target', title=row.model + '\nthreshold 0.5')
    fig.savefig(folder / 'confusion_matrices_05.png', dpi=160)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), constrained_layout=True)
    selected = thresholds[thresholds.model == recommended_model].sort_values('threshold')
    for metric in ['precision', 'recall', 'f1']:
        axes[0].plot(selected.threshold, selected[metric], marker='o', label=metric)
    axes[0].set(xlabel='Score threshold', ylabel='Validation metric', ylim=(0, 1),
                title=f'{recommended_model}: validation threshold trade-offs')
    axes[0].legend()
    axes[1].plot(selected.threshold, selected.flagged_percentage, marker='o', color='#008B8B')
    axes[1].set(xlabel='Score threshold', ylabel='Applicants flagged for review (%)',
                ylim=(0, 100), title='Review workload on validation applicants')
    for axis in axes:
        axis.grid(alpha=.2)
    fig.savefig(folder / 'threshold_tradeoffs.png', dpi=160)
    plt.close(fig)


def main():
    started = time.perf_counter()
    raw_before = sha256(SOURCE_PATH)
    data, schema, preparation = load_training_validation()
    X_train, y_train, train_ids = data['train']
    X_validation, y_validation, validation_ids = data['validation']
    features = feature_names(schema)
    if len(features) != 20 or X_train.columns.tolist() != features or X_validation.columns.tolist() != features:
        raise ValueError('Stage 4 must use exactly the unchanged 20 selected predictors.')
    if {'TARGET', 'SK_ID_CURR'} & set(features):
        raise ValueError('Prohibited predictor detected.')
    models = PROJECT_ROOT / 'models'
    reports = PROJECT_ROOT / 'reports'
    models.mkdir(exist_ok=True)
    reports.mkdir(exist_ok=True)
    comparisons, threshold_rows, metadata, scores = [], [], {}, {}
    for name, classifier in estimators().items():
        print(f'Training {name} on {len(X_train):,} saved training members...', flush=True)
        before = time.perf_counter()
        with warnings.catch_warnings(record=True) as captured, threadpool_limits(limits=2):
            warnings.simplefilter('always')
            preprocessing = make_preprocessor(schema)
            # Fit learned preprocessing on X only, never supply TARGET even as an ignored y.
            matrix = preprocessing.fit_transform(X_train)
            finite_matrix(matrix)
            verify_fitted_training_state(preprocessing, X_train)
            transformed_names = preprocessing.get_feature_names_out().tolist()
            if transformed_names != preparation['output_features']:
                raise ValueError('Transformed inputs differ from the Stage 3 contract.')
            classifier.fit(matrix, y_train)
            del matrix
            fit_seconds = time.perf_counter() - before
            pipeline = Pipeline([('preprocessing', preprocessing), ('classifier', classifier)])
            if pipeline.feature_names_in_.tolist() != features:
                raise ValueError('Fitted pipeline input schema differs.')
            if classifier.n_features_in_ != len(transformed_names):
                raise ValueError('Classifier feature width differs from preprocessing.')
            fitted_hash = joblib.hash(pipeline)
            prediction_started = time.perf_counter()
            values = positive_scores(pipeline, X_validation)
            predict_seconds = time.perf_counter() - prediction_started
            native_labels = pipeline.predict(X_validation)
            if joblib.hash(pipeline) != fitted_hash:
                raise ValueError('Validation prediction changed fitted pipeline state.')
            path = models / f'{name}.joblib'
            joblib.dump(pipeline, path, compress=3)
            restored = joblib.load(path)  # Trusted artifact just created locally.
            np.testing.assert_allclose(positive_scores(restored, X_validation), values,
                                       rtol=1e-12, atol=1e-12)
            np.testing.assert_array_equal(restored.predict(X_validation), native_labels)
            # Validate model-independent missing/unseen handling after serialization.
            probe = X_validation.iloc[:2].drop(columns=['OWN_CAR_AGE']).copy()
            probe['OCCUPATION_TYPE'] = '__STAGE4_UNSEEN__'
            positive_scores(restored, probe)
        warning_rows = [{'category': w.category.__name__, 'message': str(w.message)} for w in captured]
        scores[name] = values
        row = {'model': name, **validation_metrics(y_validation, values, .5),
               'fit_seconds': fit_seconds, 'validation_score_seconds': predict_seconds,
               'artifact_bytes': path.stat().st_size}
        comparisons.append(row)
        threshold_rows.extend({'model': name, **validation_metrics(y_validation, values, threshold)}
                              for threshold in THRESHOLDS)
        metadata[name] = {
            'classifier': type(classifier).__name__, 'parameters': classifier.get_params(deep=False),
            'fit_seconds_including_preprocessing_checks': fit_seconds,
            'validation_score_seconds': predict_seconds, 'artifact': str(path.relative_to(PROJECT_ROOT)),
            'artifact_sha256': sha256(path), 'artifact_bytes': path.stat().st_size,
            'warnings': warning_rows,
            'convergence_warning': any(issubclass(w.category, ConvergenceWarning) for w in captured),
            'iterations': classifier.n_iter_.tolist() if hasattr(classifier, 'n_iter_') else None,
            'transformed_features': transformed_names,
            'verification': {'reload_scores_match_at_1e_12': True, 'reload_native_predictions_match': True,
                             'schema_matches': True, 'training_only_preprocessing_statistics': True,
                             'validation_did_not_change_fitted_state': True,
                             'unseen_category_optional_missing_after_reload': True},
        }
        print(f'{name}: validation AP={row["average_precision"]:.6f}, ROC-AUC={row["roc_auc"]:.6f}; '
              f'fit {fit_seconds:.1f}s; warnings={len(warning_rows)}.', flush=True)
        del pipeline, restored, classifier, preprocessing

    comparison = pd.DataFrame(comparisons)
    thresholds = pd.DataFrame(threshold_rows)
    recommended_model, provisional = recommend(comparison, thresholds)
    comparison.to_csv(reports / 'model_comparison.csv', index=False)
    thresholds.to_csv(reports / 'threshold_comparison.csv', index=False)
    plot_validation(y_validation, scores, comparison, thresholds, recommended_model, reports / 'figures')
    if sha256(SOURCE_PATH) != raw_before:
        raise ValueError('Raw CSV changed during training.')
    for name in ['train', 'validation']:
        if sha256(PROJECT_ROOT / f'data/processed/{name}_ids.csv') != preparation['files_sha256'][f'{name}_ids.csv']:
            raise ValueError('Membership changed during training.')
    if sha256(SCHEMA_PATH) != preparation['schema_sha256']:
        raise ValueError('Schema changed during training.')
    versions = {name: importlib.metadata.version(name) for name in
                ['pandas', 'numpy', 'scikit-learn', 'joblib', 'scipy', 'matplotlib', 'threadpoolctl']}
    versions['python'] = platform.python_version()
    maxrss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_mib = maxrss / (1024 ** 2 if platform.system() == 'Darwin' else 1024)
    balanced = {str(label): len(y_train) / (2 * int((y_train == label).sum())) for label in [0, 1]}
    overall = {
        'stage': 4, 'generated_at': datetime.now(ZoneInfo('Asia/Dubai')).isoformat(timespec='seconds'),
        'raw_sha256': raw_before, 'schema_version': schema['schema_version'],
        'schema_sha256': sha256(SCHEMA_PATH), 'features': features,
        'versions': versions, 'platform': platform.platform(), 'machine': platform.machine(),
        'random_state': 42, 'native_thread_limit': 2, 'forest_workers': 2,
        'split_membership': {
            name: {'path': f'data/processed/{name}_ids.csv',
                   'sha256': preparation['files_sha256'][f'{name}_ids.csv'],
                   'rows': len(data[name][2])} for name in ['train', 'validation']
        },
        'reserved_test': {'status': 'not loaded, transformed, predicted, or evaluated',
                          'membership_sha256_reference_only': preparation['files_sha256']['test_ids.csv'],
                          'reference_source': 'existing Stage 3 manifest; test_ids.csv not opened'},
        'preparation_manifest_sha256': sha256(PROJECT_ROOT / 'data/processed/preparation_manifest.json'),
        'split_recreated': False, 'features_changed': False, 'oversampling': False,
        'training_class_counts': {str(k): int(v) for k, v in y_train.value_counts().items()},
        'validation_class_counts': {str(k): int(v) for k, v in y_validation.value_counts().items()},
        'balanced_training_weights': balanced,
        'class_weight_reason': 'Inverse-frequency weighting emphasizes the minority outcome without synthetic rows. Dummy prior stays unweighted; RF recomputes balanced weights per bootstrap. Weighted scores are not calibrated repayment probabilities.',
        'candidate_settings_policy': 'One fixed configuration per model, no hyperparameter sweep/cross-validation in this stage.',
        'models': metadata, 'threshold_grid_in_reporting_order': list(THRESHOLDS),
        'threshold_rule': 'review flag when score >= threshold; positive class TARGET=1',
        'recommended_model': recommended_model,
        'model_selection_criterion': 'Highest validation average precision among the two learned candidates; exact ties use ROC-AUC then model name. No significance claim.',
        'provisional_threshold': float(provisional.threshold),
        'provisional_threshold_criterion': 'Maximum validation F1 among the predeclared six thresholds for the recommended model; ties prefer fewer review flags then higher threshold. Exploratory, not business-optimal or production-approved.',
        'calibration_evaluated': False, 'test_evaluated': False,
        'runtime_seconds_to_outputs': time.perf_counter() - started,
        'process_peak_rss_mib_to_outputs': peak_mib,
        'code_sha256': {str(path.relative_to(PROJECT_ROOT)): sha256(path) for path in
                       [Path(__file__), Path(__file__).with_name('modeling.py'),
                        Path(__file__).with_name('preparation.py'),
                        PROJECT_ROOT / 'loanwise-backend/scripts/train_models.py']},
        'report_files_sha256': {str(path.relative_to(PROJECT_ROOT)): sha256(path) for path in
                               [reports / 'model_comparison.csv', reports / 'threshold_comparison.csv',
                                *sorted((reports / 'figures').glob('*.png'))]},
    }
    (models / 'model_metadata.json').write_text(json.dumps(overall, indent=2) + '\n')
    write_report(overall, comparison, thresholds, provisional)
    print(f'Recommended research candidate: {recommended_model}; provisional grid/F1 threshold {provisional.threshold:.2f}.', flush=True)
    print('Stage 4 finished. Test membership unopened; no test evaluation. Raw CSV unchanged.', flush=True)


def write_report(metadata, comparison, thresholds, provisional):
    models = metadata['models']
    warnings_text = []
    for name, details in models.items():
        for warning in details['warnings']:
            warnings_text.append(f'- `{name}`: **{warning["category"]}** — {warning["message"]}')
    warning_summary = '\n'.join(warnings_text) if warnings_text else 'No warnings were captured during fitting, validation predictions, or reload checks, including no convergence warnings.'
    settings = '\n'.join(f'- `{name}`: `{json.dumps(details["parameters"], sort_keys=True)}`; iterations: `{details["iterations"]}`.'
                         for name, details in models.items())
    metric_columns = ['model', 'average_precision', 'roc_auc', 'precision', 'recall', 'f1',
                      'tn', 'fp', 'fn', 'tp', 'flagged_percentage']
    best_name = metadata['recommended_model']
    reference = comparison[comparison.model == best_name].iloc[0]
    report = f'''# LoanWise Stage 4 model validation

Generated: {metadata['generated_at']}. All results below are from actual local training/validation runs. **No test-set evaluation.**

## Inputs and leakage boundaries

- Source: `data/raw/application_train.csv`; SHA-256 `{metadata['raw_sha256']}`, unchanged before/after.
- Unchanged feature schema `{metadata['schema_version']}`; SHA-256 `{metadata['schema_sha256']}`. Exactly the same **20 original predictors** and **135 transformed inputs** as Stage 3.
- Saved training membership: **{metadata['split_membership']['train']['rows']:,}**; saved validation membership: **{metadata['split_membership']['validation']['rows']:,}**. Membership hashes and ordered files are recorded in `models/model_metadata.json`; splits were not recreated.
- Loader scans the combined raw CSV in bounded chunks, immediately discarding all rows outside saved train/validation membership. It does not open `test_ids.csv`, retain/transform test rows, compute test-label summaries, or produce test predictions. The test hash in metadata is only a reference copied from the existing preparation manifest.
- All imputers, scalers, and encoder vocabularies fit **training X only**, explicitly without y. Classifiers fit only those transformed training inputs and training labels. No identifiers or target columns enter preprocessing. No oversampling or synthetic applicants.
- Each saved sklearn Pipeline contains the documented schema/sentinel normalization, ColumnTransformer preprocessing, and fitted classifier. A fresh preprocessor is fitted for each candidate using the existing `make_preprocessor`; the Stage 3 artifact and schema are not changed.

## Fixed training settings and resource limits

{settings}

DummyClassifier `strategy="prior"` is unweighted and predicts the empirical training prevalence. Logistic Regression uses L2 regularization (`C=1`, `l1_ratio=0`), `lbfgs`, at most 1,000 iterations, and balanced class weights. Random Forest uses balanced weights per bootstrap sample, 80 trees, maximum depth 12, at least 40 samples per leaf, 65% bootstrap samples per tree, square-root feature subsampling, and two workers. Random state is 42 wherever supported. Native thread pools are limited to two; candidates run sequentially, not in parallel. No hyperparameter grid or cross-validation was run.

Inverse-frequency training weights for Logistic Regression: `{json.dumps(metadata['balanced_training_weights'])}`. The forest computes analogous weights from each training bootstrap sample. Weighting emphasizes repayment-difficulty cases without duplicating applicants. It changes the objective and may shift scores; **calibration has not been evaluated**, so scores are not established real-world repayment probabilities. The dummy intentionally preserves natural prevalence as a reference.

Versions: `{json.dumps(metadata['versions'], sort_keys=True)}`. Process peak resident memory up to output generation: **{metadata['process_peak_rss_mib_to_outputs']:.1f} MiB** (OS high-water measurement for this process, not whole-Mac usage). Total elapsed time up to charts/metadata: **{metadata['runtime_seconds_to_outputs']:.1f} seconds**. Per-model fit/prediction times and artifact sizes are in `model_comparison.csv` and metadata. Timing includes preprocessing verification for each fit; small floating-point/runtime differences can occur across machines/BLAS implementations.

## Validation metrics at threshold 0.5 first

Positive outcome is original `TARGET=1` (repayment difficulties under the dataset definition). A review flag means **score >= threshold**, never approval/rejection. Validation contains {metadata['validation_class_counts']['1']:,} positive cases and {metadata['validation_class_counts']['0']:,} other cases.

**Average precision (AP)** is `average_precision_score` on scores, not precision at threshold 0.5 and not trapezoidal precision–recall area. ROC-AUC also uses scores. Precision, recall, F1, confusion counts, and review percentage use the stated threshold. Confusion matrices use rows actual [0,1], columns flag [0,1]: `[[TN, FP], [FN, TP]]`. FP means review flagged despite TARGET=0; FN means missed TARGET=1. Zero flagged cases give undefined precision, stored as 0 by convention with `precision_defined=false` in the CSV.

{markdown_table(comparison[metric_columns])}

## Alternative validation thresholds

The fixed grid was declared before fitting: 0.5 first, then 0.10, 0.20, 0.30, 0.40, 0.60. AP and ROC-AUC do not change with this threshold choice; no retraining happens between thresholds. Full actual results for every model are in `threshold_comparison.csv`:

{markdown_table(thresholds[['model', 'threshold', 'precision', 'recall', 'f1', 'fp', 'fn', 'tp', 'flagged_count', 'flagged_percentage']])}

Lowering the threshold usually catches more observed repayment difficulties (fewer FN) while increasing review volume and flags among TARGET=0 applicants (more FP). Raising it generally reduces workload/FP while missing more difficulties. A review flag is not proof of inability to repay, and TARGET=0 does not establish that a review was useless under every business objective.

## Research recommendation and provisional threshold

Recommend **{best_name}** for the next research stage because it has the highest validation **average precision** among the two learned candidates under the predeclared comparison criterion: **{reference.average_precision:.6f}**, with ROC-AUC **{reference.roc_auc:.6f}**. Exact AP ties would use ROC-AUC then model name. This is a descriptive selection from three fixed candidates on one validation split, not a statistical significance or production-suitability claim.

Provisional threshold **{provisional.threshold:.2f}**, chosen solely as **maximum validation F1 among the six predeclared grid values** for that candidate; ties prefer fewer flags then a higher threshold. It gives precision **{provisional.precision:.6f}**, recall **{provisional.recall:.6f}**, F1 **{provisional.f1:.6f}**, and flags **{provisional.flagged_percentage:.3f}%** of validation applicants: **{int(provisional.tp):,}** true-positive flags, **{int(provisional.fp):,}** flags among TARGET=0, and **{int(provisional.fn):,}** missed TARGET=1 cases.

At 0.5 the same model flags **{reference.flagged_percentage:.3f}%**, with **{int(reference.fp):,}** FP and **{int(reference.fn):,}** FN. These actual counts make the provisional trade-off explicit. F1 is a research summary, not an agreed business cost function. No business costs or review capacity have been agreed; **this threshold is not business-optimal, production-approved, or an automatic loan decision**. Pipeline native `predict` retains the classifier's standard decision rule; the provisional recommendation is metadata, not a modified classifier or deployed policy.

## Warnings and limitations

{warning_summary}

- No calibration, subgroup fairness analysis, confidence intervals, temporal validation, cross-validation, or final test evaluation in this stage. Class weighting makes uncalibrated-score interpretation especially important.
- Candidate/threshold selection uses this same validation split and can overfit it. The final untouched test remains for separately authorized Stage 5 evaluation after freezing decisions.
- Forest resource limits deliberately trade model capacity for Mac runtime/memory. No broad tuning or claim that these are the best possible algorithms/settings.
- Dictionary authenticity, units/periods, certain event meanings and opaque employer codes remain unverified as documented in Stage 3. Selected fields and missingness can still proxy sensitive attributes despite direct exclusions; historical results do not establish operational lending suitability.

## Saved outputs, verification, and reproduction

- `models/dummy_prior.joblib`, `models/logistic_regression.joblib`, `models/random_forest.joblib`: complete fitted preprocessing/classifier pipelines, private local ignored artifacts.
- `models/model_metadata.json`: features, schema/source/code/artifact hashes, versions, saved memberships, seeds, settings/weights, timings, warnings, iteration count, verification outcomes, and research recommendation.
- `reports/model_comparison.csv`, `reports/threshold_comparison.csv`: actual aggregate validation results.
- `reports/figures/validation_curves.png`, `reports/figures/confusion_matrices_05.png`, `reports/figures/threshold_tradeoffs.png`: aggregate validation charts.

For all three candidates, saved/reloaded probabilities match on the full validation partition to 1e−12 tolerance, native predicted labels match exactly, the input schema matches, training-only preprocessing statistics are verified, and validation prediction leaves fitted state unchanged. Reloaded pipelines also handle an unseen category and optional missing field. Raw data, saved memberships, and schema are checked unchanged. No applicant-level scores/predictions are written. `models/`, `reports/`, `data/processed/`, and raw data remain excluded from Git; never load untrusted joblib files.

Run from project root:

```sh
.venv/bin/python loanwise-backend/scripts/train_models.py
.venv/bin/python -m unittest discover -s loanwise-backend/tests -v
```

When loading a pipeline in another local script, make `loanwise-backend` importable (for example `PYTHONPATH=loanwise-backend`) so the reusable `loanwise.preparation.ApplicationFeatures` class resolves. Verify metadata checksums before loading trusted artifacts.

Metric definition: [scikit-learn average precision](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html). Weight semantics: [scikit-learn Random Forest](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html).

Stop after validation. No API, website, AWS resources, or deployment.
'''
    (PROJECT_ROOT / 'reports/model_validation.md').write_text(report)
