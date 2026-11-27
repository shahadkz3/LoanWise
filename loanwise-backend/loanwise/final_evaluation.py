"""Frozen holdout evaluation and aggregate documentation; no fit/tuning calls."""

from datetime import datetime
import importlib.metadata
import json
from pathlib import Path
import warnings
from zoneinfo import ZoneInfo

import joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import rankdata
from threadpoolctl import threadpool_limits

from .modeling import positive_scores, validation_metrics
from .preparation import PROJECT_ROOT, feature_names, finite_matrix, load_partition, load_schema, sha256


def aggregate_metrics(y, scores):
    """Use the frozen 0.5 threshold. Names identify test sample size explicitly."""
    result = validation_metrics(y, scores, .5)
    result['sample_count'] = result.pop('validation_rows')
    result['target_prevalence'] = result['positive_count'] / result['sample_count']
    result['target_prevalence_percentage'] = result['target_prevalence'] * 100
    result['negative_count'] = result['sample_count'] - result['positive_count']
    result['confusion_matrix'] = {
        'layout': 'rows actual TARGET [0,1], columns review flag [0,1]',
        'matrix': [[result['tn'], result['fp']], [result['fn'], result['tp']]],
        'TN': result['tn'], 'FP': result['fp'], 'FN': result['fn'], 'TP': result['tp'],
    }
    return result


def verify_metrics_from_predictions(y, scores, metrics):
    """Independent arithmetic, grouped-score AP, and rank-based AUC verification."""
    labels, values = np.asarray(y), np.asarray(scores)
    flags = values >= .5
    counts = {
        'tn': int(((labels == 0) & ~flags).sum()), 'fp': int(((labels == 0) & flags).sum()),
        'fn': int(((labels == 1) & ~flags).sum()), 'tp': int(((labels == 1) & flags).sum()),
    }
    for name, value in counts.items():
        if metrics[name] != value:
            raise ValueError('Confusion count mismatch: ' + name)
    tp, fp, fn = counts['tp'], counts['fp'], counts['fn']
    n_positive = int(labels.sum())
    n_negative = len(labels) - n_positive
    order = np.argsort(-values, kind='stable')
    sorted_values, sorted_labels = values[order], labels[order]
    ends = np.r_[np.flatnonzero(np.diff(sorted_values) != 0), len(values) - 1]
    cumulative_tp = np.cumsum(sorted_labels)[ends]
    positive_increments = np.diff(np.r_[0, cumulative_tp])
    ap = float(np.sum(positive_increments / n_positive * cumulative_tp / (ends + 1)))
    ranks = rankdata(values, method='average')
    auc = float((ranks[labels == 1].sum() - n_positive * (n_positive + 1) / 2) /
                (n_positive * n_negative))
    expected = {
        'average_precision': ap, 'roc_auc': auc,
        'precision': tp / (tp + fp) if tp + fp else 0,
        'recall': tp / (tp + fn), 'f1': 2 * tp / (2 * tp + fp + fn),
        'flagged_percentage': float(flags.mean() * 100),
    }
    for name, value in expected.items():
        np.testing.assert_allclose(metrics[name], value, rtol=1e-12, atol=1e-12)
    if metrics['flagged_count'] != int(flags.sum()) or metrics['sample_count'] != len(labels):
        raise ValueError('Workload/sample size mismatch.')


def validation_reference(row):
    keys = ['threshold', 'average_precision', 'roc_auc', 'precision', 'precision_defined',
            'recall', 'f1', 'tn', 'fp', 'fn', 'tp', 'flagged_count',
            'flagged_percentage', 'positive_count', 'validation_rows']
    result = {key: row[key].item() if isinstance(row[key], np.generic) else row[key] for key in keys}
    result['sample_count'] = result.pop('validation_rows')
    result['target_prevalence_percentage'] = result['positive_count'] / result['sample_count'] * 100
    return result


def create_figures(y, scores, dummy_scores, metrics, dummy, folder):
    from sklearn.metrics import precision_recall_curve
    folder.mkdir(parents=True, exist_ok=True)
    fig, axis = plt.subplots(figsize=(6.5, 5), constrained_layout=True)
    matrix = np.array(metrics['confusion_matrix']['matrix'])
    axis.imshow(matrix, cmap='Blues')
    labels = [['TN', 'FP'], ['FN', 'TP']]
    for (i, j), count in np.ndenumerate(matrix):
        axis.text(j, i, f'{labels[i][j]}\n{count:,}', ha='center', va='center',
                  color='white' if count > matrix.max() / 2 else '#12304A', fontsize=16)
    axis.set(xticks=[0, 1], yticks=[0, 1], xticklabels=['No review flag', 'Review flag'],
             yticklabels=['TARGET=0', 'TARGET=1'], xlabel='Predicted review flag', ylabel='Observed target',
             title='Frozen Random Forest: test confusion matrix\nScore threshold 0.5')
    fig.savefig(folder / 'test_confusion_matrix.png', dpi=160)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(7.5, 5), constrained_layout=True)
    for name, values, ap, color in [
        ('Frozen Random Forest', scores, metrics['average_precision'], '#008B8B'),
        ('Training-prior dummy', dummy_scores, dummy['average_precision'], '#718096'),
    ]:
        precision, recall, _ = precision_recall_curve(y, values)
        axis.step(recall, precision, where='post', color=color, label=f'{name}: AP={ap:.4f}')
    axis.scatter([metrics['recall']], [metrics['precision']], color='#12304A',
                 label='Frozen threshold 0.5', zorder=4)
    axis.set(xlim=(0, 1), ylim=(0, 1), xlabel='Recall', ylabel='Precision',
             title='Test precision–recall: frozen model and reference\nAP is average precision, not trapezoidal area')
    axis.legend(fontsize=9)
    axis.grid(alpha=.2)
    fig.savefig(folder / 'test_precision_recall.png', dpi=160)
    plt.close(fig)


def main():
    selection_path = PROJECT_ROOT / 'models/final_selection.json'
    selection = json.loads(selection_path.read_text())
    # This function never writes/reselects final_selection.json, even on rerun.
    if selection['model'] != 'random_forest' or selection['threshold'] != .5:
        raise ValueError('Expected the user-frozen Random Forest / 0.5 selection.')
    if not selection['frozen_before_test_access']:
        raise ValueError('Selection must be recorded before test access.')
    metadata_path = PROJECT_ROOT / 'models/model_metadata.json'
    metadata = json.loads(metadata_path.read_text())
    if sha256(metadata_path) != selection['stage4_metadata_sha256']:
        raise ValueError('Stage 4 metadata differs from frozen provenance.')
    artifact = PROJECT_ROOT / selection['artifact']
    source = PROJECT_ROOT / 'data/raw/application_train.csv'
    schema_path = PROJECT_ROOT / 'docs/feature_schema.json'
    membership = PROJECT_ROOT / 'data/processed/test_ids.csv'
    protected = [selection_path, metadata_path, artifact, source, schema_path, membership,
                 PROJECT_ROOT / 'data/processed/preparation_manifest.json',
                 PROJECT_ROOT / 'data/processed/train_ids.csv',
                 PROJECT_ROOT / 'data/processed/validation_ids.csv',
                 PROJECT_ROOT / 'models/dummy_prior.joblib',
                 PROJECT_ROOT / 'reports/model_comparison.csv',
                 PROJECT_ROOT / 'reports/threshold_comparison.csv']
    before = {str(path.relative_to(PROJECT_ROOT)): sha256(path) for path in protected}
    if before[selection['artifact']] != selection['artifact_sha256'] or before['data/raw/application_train.csv'] != selection['raw_sha256']:
        raise ValueError('Frozen model or raw source checksum mismatch.')
    if before['docs/feature_schema.json'] != selection['schema_sha256']:
        raise ValueError('Feature schema changed after selection.')
    if before['data/processed/test_ids.csv'] != selection['test_membership_sha256_reference']:
        raise ValueError('Reserved test membership differs from the prior reference.')
    for name, expected in metadata['code_sha256'].items():
        if sha256(PROJECT_ROOT / name) != expected:
            raise ValueError('Stage 4/preprocessing code changed: ' + name)
    for name in ['numpy', 'pandas', 'scikit-learn', 'joblib', 'scipy']:
        if importlib.metadata.version(name) != metadata['versions'][name]:
            raise ValueError('Artifact environment changed: ' + name)
    pipeline = joblib.load(artifact)  # Trusted local artifact, checksum verified first.
    # Forest object hashes can vary between deserializations even for identical
    # bytes (native tree representations). The frozen SHA-256 is authoritative.
    # Compare object state only before/after operations on this same loaded object.
    loaded_state_hash = joblib.hash(pipeline)
    if joblib.hash(pipeline.named_steps['preprocessing']) != selection['fitted_preprocessing_joblib_hash']:
        raise ValueError('Frozen preprocessing state mismatch.')
    schema = load_schema()
    if feature_names(schema) != selection['features'] or len(selection['features']) != 20:
        raise ValueError('Selected features changed.')
    if pipeline.feature_names_in_.tolist() != selection['features']:
        raise ValueError('Saved pipeline input names differ from schema.')
    evaluation_started = datetime.now(ZoneInfo('Asia/Dubai')).isoformat(timespec='microseconds')
    if selection['frozen_at'] >= evaluation_started:
        raise ValueError('Freeze record must precede test evaluation.')
    X, y, ids = load_partition('test')
    if list(X.columns) != selection['features'] or {'TARGET', 'SK_ID_CURR'} & set(X.columns):
        raise ValueError('Test predictor contract mismatch.')
    for name in ['train', 'validation']:
        other_ids = pd.read_csv(PROJECT_ROOT / f'data/processed/{name}_ids.csv')['SK_ID_CURR']
        if set(ids) & set(other_ids):
            raise ValueError('Test membership overlaps training/validation.')
    with warnings.catch_warnings(record=True) as captured, threadpool_limits(limits=2):
        warnings.simplefilter('always')
        transformed = pipeline.named_steps['preprocessing'].transform(X)
        finite_matrix(transformed)
        if transformed.shape != (len(X), 135):
            raise ValueError('Expected unchanged 135 transformed inputs.')
        del transformed
        scores = positive_scores(pipeline, X)
        restored = joblib.load(artifact)
        np.testing.assert_allclose(positive_scores(restored, X), scores, rtol=1e-12, atol=1e-12)
    metrics = aggregate_metrics(y, scores)
    verify_metrics_from_predictions(y, scores, metrics)
    counts = metadata['training_class_counts']
    training_prior = counts['1'] / (counts['0'] + counts['1'])
    dummy_details = metadata['models']['dummy_prior']
    if before['models/dummy_prior.joblib'] != dummy_details['artifact_sha256']:
        raise ValueError('Saved dummy reference differs from Stage 4.')
    dummy_pipeline = joblib.load(PROJECT_ROOT / dummy_details['artifact'])
    dummy_classifier = dummy_pipeline.named_steps['classifier']
    np.testing.assert_allclose(dummy_classifier.class_prior_[dummy_classifier.classes_.tolist().index(1)], training_prior)
    dummy_scores = np.full(len(y), training_prior)
    dummy = aggregate_metrics(y, dummy_scores)
    verify_metrics_from_predictions(y, dummy_scores, dummy)
    validation = pd.read_csv(PROJECT_ROOT / 'reports/model_comparison.csv')
    validation_rf = validation_reference(validation[validation.model == 'random_forest'].iloc[0])
    validation_dummy = validation_reference(validation[validation.model == 'dummy_prior'].iloc[0])
    if validation_rf['threshold'] != .5 or validation_dummy['threshold'] != .5:
        raise ValueError('Validation reference threshold mismatch.')
    if joblib.hash(pipeline) != loaded_state_hash:
        raise ValueError('Evaluation changed fitted state.')
    for path in protected:
        if sha256(path) != before[str(path.relative_to(PROJECT_ROOT))]:
            raise ValueError('Protected input changed during evaluation.')
    create_figures(y, scores, dummy_scores, metrics, dummy, PROJECT_ROOT / 'reports/figures')
    result = {
        'stage': 5, 'evaluation_started_at': evaluation_started,
        'selection_frozen_at': selection['frozen_at'],
        'selection_sha256': before['models/final_selection.json'],
        'model': 'random_forest', 'threshold': .5,
        'model_selection_reason': selection['model_selection_reason'],
        'threshold_selection_reason': selection['threshold_selection_reason'],
        'test': metrics, 'corresponding_validation': validation_rf,
        'test_minus_validation': {key: metrics[key] - validation_rf[key] for key in
                                 ['average_precision', 'roc_auc', 'precision', 'recall', 'f1', 'flagged_percentage']},
        'dummy_prior_reference': {'training_prior': training_prior,
                                  'method': 'Constant training-set prior from Stage 4 class counts; checked against saved fitted DummyClassifier; no refit or test-prevalence estimation.',
                                  'test': dummy, 'corresponding_validation': validation_dummy},
        'features': selection['features'], 'schema_sha256': selection['schema_sha256'],
        'artifact_sha256': selection['artifact_sha256'], 'raw_sha256': selection['raw_sha256'],
        'test_membership_sha256': before['data/processed/test_ids.csv'],
        'versions': metadata['versions'], 'forest_parameters': metadata['models']['random_forest']['parameters'],
        'warnings': [{'category': warning.category.__name__, 'message': str(warning.message)} for warning in captured],
        'integrity_note': 'Frozen artifact SHA-256 is authoritative across reloads. The extra forest object hash in the original freeze record varied after deserialization despite identical file bytes; it is not used as a cross-load identity check. Preprocessing hash matches the frozen value; same-loaded-object state is checked before/after scoring, and a second reload produces matching scores. The freeze record is unchanged.',
        'verification': {'metrics_independently_checked_against_predictions': True,
                         'frozen_selection_preceded_test_access': True,
                         'no_retraining_tuning_recalibration_or_reselection': True,
                         'schema_and_feature_order_unchanged': True,
                         'test_membership_disjoint_from_training_validation': True,
                         'finite_135_column_model_inputs': True,
                         'saved_pipeline_reload_scores_match': True,
                         'fitted_state_unchanged': True, 'protected_files_unchanged': before},
        'evaluation_code_sha256': sha256(Path(__file__)),
        'chart_files': ['reports/figures/test_confusion_matrix.png', 'reports/figures/test_precision_recall.png'],
        'applicant_level_outputs_saved': False, 'calibration_established': False, 'fairness_established': False,
    }
    (PROJECT_ROOT / 'reports/final_test_metrics.json').write_text(json.dumps(result, indent=2) + '\n')
    write_documentation(result, selection)
    print('Frozen Random Forest final test results (threshold 0.5):')
    print(json.dumps(metrics, indent=2))
    print('Dummy prior:', training_prior, 'AP:', dummy['average_precision'], 'ROC-AUC:', dummy['roc_auc'])
    print('Independent metric checks passed; raw source, model, schema, memberships, and selection unchanged.')


def comparison_table(result):
    lines = ['| Metric | Validation | Final test | Test − validation |', '| --- | --- | --- | --- |']
    for key in ['sample_count', 'target_prevalence_percentage', 'average_precision', 'roc_auc',
                'precision', 'recall', 'f1', 'tn', 'fp', 'fn', 'tp', 'flagged_count', 'flagged_percentage']:
        validation, test = result['corresponding_validation'][key], result['test'][key]
        lines.append(f'| {key} | {validation:.6f} | {test:.6f} | {test - validation:+.6f} |')
    return '\n'.join(lines)


def write_documentation(result, selection):
    test = result['test']
    dummy = result['dummy_prior_reference']['test']
    missed_percentage = test['fn'] / test['positive_count'] * 100
    false_flag_percentage = test['fp'] / test['flagged_count'] * 100
    comparison = comparison_table(result)
    warning_text = json.dumps(result['warnings']) if result['warnings'] else 'No prediction-time warnings were captured.'
    report = f'''# LoanWise final test evaluation — Stage 5

## Frozen selection and scope

Selection was written to `models/final_selection.json` at **{selection['frozen_at']}**, before opening test membership/results. Test evaluation started **{result['evaluation_started_at']}**. Freeze-record SHA-256: `{result['selection_sha256']}`.

- Saved model: **Random Forest**, `models/random_forest.joblib`.
- Threshold: **0.5**, flag when score **>= 0.5**; `TARGET=1` is positive.
- Model-selection reason: highest Stage 4 validation **average precision**.
- Threshold-selection reason: highest validation F1 among six checked values for this model; **provisional, not business-optimal**.
- Same 20 original predictors and 135 transformed inputs. No retraining, tuning, recalibration, feature changes, split recreation, or threshold/model reselection.
- This evaluates the held-out subset of local `application_train.csv`, not Kaggle's separate unlabelled `application_test.csv`. Stage 3 checked split membership and technical transform validity; no classifier-based test results were used for Stage 4 selection.

## Final test results at the frozen threshold

Test applicants: **{test['sample_count']:,}**. `TARGET=1`: **{test['positive_count']:,} ({test['target_prevalence_percentage']:.6f}%)**; `TARGET=0`: **{test['negative_count']:,}**.

- **Average precision:** {test['average_precision']:.6f} (score-based AP, not trapezoidal PR area).
- **ROC-AUC:** {test['roc_auc']:.6f}.
- **Precision:** {test['precision']:.6f}; **recall:** {test['recall']:.6f}; **F1:** {test['f1']:.6f}.
- **Flagged for review:** {test['flagged_count']:,} / {test['sample_count']:,} (**{test['flagged_percentage']:.6f}%**).

Confusion matrix: rows actual TARGET, columns review flag.

| | No review flag | Review flag |
| --- | --- | --- |
| TARGET=0 | **TN = {test['tn']:,}** | **FP = {test['fp']:,}** |
| TARGET=1 | **FN = {test['fn']:,}** | **TP = {test['tp']:,}** |

The {test['fp']:,} false-positive flags concern TARGET=0 cases, accounting for **{false_flag_percentage:.3f}% of all review flags**. The model misses {test['fn']:,} observed repayment-difficulty cases (**{missed_percentage:.3f}% of TARGET=1**). These are substantial limitations. A flag supports review, not a conclusion about an applicant's repayment ability; TARGET=0 does not imply that every review would be unnecessary under all business objectives.

## Corresponding validation results

{comparison}

Precision/recall/F1/AP/AUC are fractions; prevalence and flagged percentage are percentages. Percentage-column differences are percentage points. This comparison is descriptive: no confidence intervals or significance test were computed. The selected model and threshold remain unchanged regardless of the observed differences.

## Dummy-prior reference

Constant score from training only: **{result['dummy_prior_reference']['training_prior']:.12f}**, computed from the recorded Stage 4 class counts and checked against the saved fitted DummyClassifier. The test class frequency was not used to estimate this score; there is no fitting in this stage.

At threshold 0.5: AP **{dummy['average_precision']:.6f}**, ROC-AUC **{dummy['roc_auc']:.6f}**, recall **{dummy['recall']:.6f}**, F1 **{dummy['f1']:.6f}**; **{dummy['flagged_count']:,} flags ({dummy['flagged_percentage']:.3f}%)**. Precision is undefined because there are no positive predictions; JSON stores 0 by convention with `precision_defined=false`.

Dummy confusion counts: **TN={dummy['tn']:,}, FP={dummy['fp']:,}, FN={dummy['fn']:,}, TP={dummy['tp']:,}**. Constant-score AP equals the test prevalence as a property of the metric, even though the constant score comes from training. Corresponding validation AP was {result['dummy_prior_reference']['corresponding_validation']['average_precision']:.6f}, ROC-AUC 0.5, with no flags at 0.5.

## Integrity and verification

- Raw SHA-256 unchanged: `{result['raw_sha256']}`.
- Random Forest artifact SHA-256 unchanged: `{result['artifact_sha256']}`.
- Schema SHA-256 unchanged: `{result['schema_sha256']}`.
- Existing test membership SHA-256: `{result['test_membership_sha256']}`; checked against the pre-existing Stage 3/4 reference and preserved.
- IDs and target were not model inputs. Test IDs were verified disjoint from saved training/validation IDs; saved membership order was reused.
- Metrics were checked independently from actual score/label arrays: manual confusion/workload/precision/recall/F1 arithmetic, tie-grouped AP, and rank-based ROC-AUC matched sklearn to 1e−12 tolerance. Reloaded model scores also matched to 1e−12. No applicant-level arrays/records are saved in reports.
- Frozen fitted state and all protected source, artifact, selection, schema, membership and validation-reference files stayed unchanged.
- Integrity method: {result['integrity_note']}
- {warning_text}

Existing tests can be reproduced with `.venv/bin/python -m unittest discover -s loanwise-backend/tests -v`. Reproduce the same frozen-artifact evaluation with `.venv/bin/python loanwise-backend/scripts/evaluate_final_model.py`; the script reads but never rewrites the freeze record and has no fitting/tuning/selection step. Repeating it is an integrity/reproducibility check, not permission to use test results for further selection.

## Outputs and interpretation limits

- `reports/final_test_metrics.json`: full-precision aggregate test/reference/validation metrics, provenance and verification.
- `reports/figures/test_confusion_matrix.png` and `test_precision_recall.png`: labelled aggregate test charts.
- `docs/model_card.md`: purpose, population, features, methods, actual workload, fairness/calibration limits and intended use.

Models, memberships, raw data and reports remain Git-ignored. Scores are not established calibrated probabilities; `balanced_subsample` weighting changes the learning objective. No fairness assessment, temporal/external-country validation, or present-day operational validation has been completed. This is an academic loan-review support prototype. No API, website, AWS resources, or deployment were created. Stop after final reporting.
'''
    (PROJECT_ROOT / 'reports/final_test_evaluation.md').write_text(report)
    features = '\n'.join(f'- `{name}`' for name in selection['features'])
    card = f'''# LoanWise model card

## Identity and intended use

Frozen model: saved resource-limited Random Forest pipeline, threshold **0.5**. Freeze record: `models/final_selection.json`, dated {selection['frozen_at']}. Artifact SHA-256: `{result['artifact_sha256']}`. This card describes that exact artifact, not a refitted model.

LoanWise — Loan Repayment Risk Prediction is an **academic loan-review support prototype**. Its business purpose is to help a lending company identify applications that may merit additional review for repayment difficulties. Outputs are review-support flags/scores, not automatic loan approval or rejection, verified ability-to-repay determinations, credit limits, pricing decisions, or a production underwriting system. No API or public service is implemented.

## Target and historical dataset population

The original `TARGET=1` means repayment difficulties under the dataset's original definition; `TARGET=0` means otherwise. The mirrored dictionary refers to late-payment criteria during initial loan installments, but does not disclose exact day/installment cutoffs. Do not substitute a guessed horizon, lifetime default/loss definition, or another institution's target.

Source: Home Credit Group's [Home Credit Default Risk competition](https://www.kaggle.com/competitions/home-credit-default-risk), held in 2018. The [official description](https://www.kaggle.com/competitions/home-credit-default-risk/overview/description) motivates lending to people with limited credit history. That description does not establish that this sample represents all unbanked people or all applicants in any country.

Local source is the historical labelled application table `data/raw/application_train.csv`, **307,511 rows and 122 columns**, preserved unchanged. The original collection/origination date window, exact country composition, sampling/acceptance process, and representativeness are not verified here. A 2018 competition date is not evidence that every application originated in 2018. Only this table is used; no bureau/history-table joins, proprietary scores, names, document numbers or live customer data were added. See `docs/feature_schema.json` for source and definition uncertainty.

## Inputs, exclusions and sensitive proxies

Exactly these 20 original inputs are unchanged:

{features}

`TARGET` is the label and `SK_ID_CURR` is membership metadata; neither is a predictor. Excluded fields include external scores `EXT_SOURCE_1/2/3`, unavailable bureau-enquiry data, social-circle repayment behavior, anonymous document flags, unverified normalized building/geographic features, direct gender (`CODE_GENDER`), direct age (`DAYS_BIRTH`), marital/family composition, education and accompanying-person context. Per-column decisions for all original columns are in `docs/feature_selection.md`.

**Excluding direct demographic attributes does not prove fairness.** Income type (including pension/student/maternity labels), employment/occupation/employer type, housing/ownership, contact access, historical dates and missingness can still encode sensitive or socioeconomic proxies. No group fairness, disparate-impact, subgroup calibration, explanation-validity, or legal-compliance assessment has been completed. No inference about a sensitive attribute is authorized by this model.

Some currency/period definitions, car-age units, registration/phone-change meanings, and employer subtype codes remain unverified. Do not convert values to AED, invent monthly/annual labels, or deploy a public questionnaire until these mappings are verified.

## Preprocessing, training and selection procedure

Stage 3 created stratified **70/15/15** memberships with random_state=42: 215,257 training, 46,127 validation and 46,127 test applications. Stage 4 reused those files without recreating splits. Unique IDs are disjoint; related-person/household independence cannot be established from these identifiers. Random splitting is not temporal validation. The test subset is from the labelled local source, not Kaggle's separate unlabelled test table.

The complete saved pipeline normalizes the schema; converts only `DAYS_EMPLOYED=365243` to missing with a sentinel flag; preserves other relative-day signs, unknown category labels and numerical outliers; applies training-only median imputation and StandardScaler for numerical inputs; constant missing token and one-hot encoding for categorical inputs; and missingness indicators for all 20 original inputs. Unseen categories have a zero one-hot block for that field. It produces 135 numerical inputs. Missingness/unknown handling is a computational strategy, not proof that inputs are reliable or interchangeable across populations.

Only training data fitted preprocessing and classifiers. Stage 4 compared DummyClassifier(prior), balanced Logistic Regression, and Random Forest using validation data. Random Forest was selected for highest validation **average precision**. The threshold 0.5 maximized validation F1 among **six predefined values** for that model. Those choices were explicitly frozen before test evaluation. The threshold remains provisional and **not business-optimal**: review capacity and false-positive/false-negative business costs were not agreed.

Forest settings: 80 trees, max_depth=12, min_samples_leaf=40, max_features=sqrt, bootstrap=True, max_samples=0.65, **class_weight=balanced_subsample**, n_jobs=2, random_state=42. Inverse-frequency weights are recomputed within training bootstrap samples to emphasize the minority target class. No oversampling, new tuning, retraining or recalibration occurs during final evaluation. No cross-validation was run in Stage 4.

Class weights alter the objective and can shift scores. **Scores have not been established as calibrated probabilities** of repayment difficulties in this sample, other countries, or current applicants. A score of 0.5 does not establish a 50% real-world event probability. No calibration, probability adjustment, or empirical business-cost policy has been evaluated here.

## Actual performance and review workload

All values below are measured from the saved frozen artifact. AP is average precision, not trapezoidal PR area. Threshold-dependent values use score >= 0.5.

{comparison}

Final test prevalence: **{test['target_prevalence_percentage']:.4f}%**. The training-prior dummy gives test AP **{dummy['average_precision']:.6f}**, ROC-AUC **{dummy['roc_auc']:.6f}**, and zero review flags at 0.5. Its prior comes from training, not test prevalence. Undefined dummy precision is represented as 0 with an explicit definition flag in JSON.

The forest flags **{test['flagged_count']:,} of {test['sample_count']:,} ({test['flagged_percentage']:.3f}%)** for review, including **TP={test['tp']:,}** observed repayment-difficulty cases and **FP={test['fp']:,}** TARGET=0 cases. It misses **FN={test['fn']:,}** observed difficulties; **TN={test['tn']:,}** TARGET=0 cases receive no flag. False-positive cases are **{false_flag_percentage:.3f}% of all flags**; **{missed_percentage:.3f}%** of observed difficulties are missed. These figures expose a substantial review burden and missed-case risk, not evidence of readiness for operational lending.

False positives may cause avoidable investigation or delay if reviewers treat the flag too strongly. False negatives can leave repayment difficulties unnoticed. Neither outcome establishes causation, guarantees actual repayment, or proves what a human review would have concluded. Do not use scores or the unflagged state as a guarantee. No model/threshold was changed in response to these final test results.

## Limitations and geographic/time transfer

- Historical data, lender-specific selection, potentially selective observed outcomes and an undisclosed cohort composition limit generalization. Labels do not by themselves describe outcomes for rejected/unobserved applicants.
- No demonstrated transfer to the UAE or any other specific country, other lenders/products, current applicants or changing economic conditions. Currency conventions, product terms, borrower mix, credit access, application channels, feature collection and outcome definitions can differ.
- A random held-out sample from the same source is not prospective, temporal, external-country, or deployment validation. The validation AP difference between learned candidates was small; no statistical significance or confidence interval was established.
- No calibration, subgroup fairness evaluation, robustness to deliberate input manipulation, drift monitoring, or operational human-review study has been completed. Test performance must not now become a repeated tuning signal; further selection requires a separately governed evaluation design.
- Form-friendly inputs may not match original lender measurements, particularly unverified codes/units and historical-event questions. Treat schema uncertainties and proxy risks as unresolved.
- Resource-limited settings were chosen for Mac feasibility, not exhaustive optimization. Missing values are imputed with training summaries and do not become known applicant facts.

## Reproducibility, integrity and ownership

Raw SHA-256: `{result['raw_sha256']}`. Schema SHA-256: `{result['schema_sha256']}`. Test membership SHA-256: `{result['test_membership_sha256']}`. Versions: `{json.dumps(result['versions'], sort_keys=True)}`. Existing seeds, settings and training/validation membership hashes remain in `models/model_metadata.json`; the final frozen choices remain in `models/final_selection.json`. Final aggregate metrics and independent checks are in `reports/final_test_metrics.json`.

Run `.venv/bin/python loanwise-backend/scripts/evaluate_final_model.py` from project root to reproduce frozen-artifact scoring. No fitting or parameter selection is performed. Load only trusted local joblib artifacts with verified checksums; `loanwise-backend` must be importable for the custom preprocessing class. Model binaries, memberships, raw data and reports remain Git-ignored; no individual applicant records or scores are included in this card/reports.

Project context: university prototype maintained in the LoanWise workspace. No production owner, incident process, decision governance, deployment approval or operational validation has been established. Stop after Stage 5 final reporting; later API, website, infrastructure and deployment work requires its own authorization.
'''
    (PROJECT_ROOT / 'docs/model_card.md').write_text(card)
