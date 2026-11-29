# Separate cleaned_v1 model training

Completed locally on 29 November 2026 (Asia/Dubai). This is a separately versioned, **inactive** academic model comparison. The original API, explanations, Dashboard, Model Performance, benchmark artifacts and frozen threshold remain unchanged.

Additional data-quality issues were deliberately introduced for an academic cleaning demonstration. Cleaning cannot recover information that was removed.

## Outputs and reproduction

Run from the LoanWise project root with the existing environment:

```sh
.venv/bin/python loanwise-backend/scripts/train_cleaned_v1.py
.venv/bin/python -m unittest discover -s loanwise-backend/tests -v
```

The training command refuses to overwrite an existing `models/cleaned_v1/` or `reports/cleaned_v1/`. It does not invoke old training scripts, change API paths or activate the new pipelines. Dependencies were not changed.

- `models/cleaned_v1/dummy_prior.joblib`
- `models/cleaned_v1/logistic_regression.joblib`
- `models/cleaned_v1/random_forest.joblib`
- `models/cleaned_v1/model_metadata.json`: complete parameter dictionaries, dataset/schema/code/dependency versions and hashes, membership provenance, transformed names/dimensions, warnings, runtimes and verification.
- `reports/cleaned_v1/model_validation.md`: complete measured metrics, explicit confusion matrices, original validation comparison and limitations.
- `reports/cleaned_v1/model_comparison.csv`: actual validation metrics at 0.50 only.
- `reports/cleaned_v1/original_benchmark_comparison.csv`: original and cleaned metrics with deltas.
- `reports/cleaned_v1/verification.json`: final test/integrity evidence, separate from the immutable historical benchmark.

Model binaries, generated reports and applicant files remain Git-ignored. No row-level predictions were saved.

## Dataset and membership

Input is `data/processed/application_train_cleaned.csv`: 307,511 unique applications, 122 original columns plus `DAYS_EMPLOYED_WAS_365243`; SHA-256 `470154e05f541c9b258dc30210e3cbcc145fefe7311ce2b58f6261ca07a69d23`.

The original ordered ID memberships were reused exactly: 215,257 training applicants and 46,127 each for validation and test. Hashes match the original preparation manifest. Full coverage, unique IDs, no overlaps and exact per-ID TARGET equality were verified.

The original backup was read with **only ID and TARGET selected**, solely for integrity comparison. It supplied no model features, no recovered observations and no imputation statistics. The corruption manifest was not used. A separate streaming loader excludes test IDs before selecting/inferring feature values. Test IDs/labels were accessed only for the authorized integrity checks; no test features were retained/transformed/scored and no new test results were calculated.

**The original test set has already been evaluated. It is not a new or previously unseen holdout.** The reused validation results are also not independent new evidence.

## Preprocessing and existing-form compatibility

`loanwise.cleaned_modeling.CleanedApplicationFeatures` preserves the stored indicator during offline fitting/transformation. It requires the 20 original predictors plus this auxiliary indicator at training time. Missing required fields in the cleaned offline data are retained for training-only imputation; this does not relax HTTP/form validation.

For inputs containing only the existing original form fields, the boundary uses the original deterministic application normalizer, once only. It derives the flag from an original employment sentinel when present. It does not stack that normalizer on the stored cleaned flag or recreate a flag from already-missing employment values. No preprocessing or model behavior of the active benchmark was edited.

The ColumnTransformer remains the documented numeric median imputation and StandardScaler, categorical constant-missing imputation and one-hot encoding, missing indicators for all 20 original fields, and one passed-through employment flag. Every learned statistic/vocabulary fits training X only with no target passed to preprocessing. Each candidate gets a fresh preprocessor. No globally fitted imputation, resampling, new outlier policy or restoration was introduced.

All three candidates produce **137** transformed inputs, versus the original 135. The two added columns are training-observed missing-category encodings for `NAME_INCOME_TYPE` and `ORGANIZATION_TYPE`. These do not add original predictors. Test values did not determine output dimensions or vocabulary.

## Actual validation results

All models use the exact original parameter dictionaries and seed 42 where supported. Random Forest retains 80 trees, depth 12, minimum leaf 40, 65% bootstrap samples, square-root feature selection, balanced-subsample weights and two workers. Logistic Regression remains balanced, C=1, lbfgs, max_iter=1000, tol=1e-4. Dummy retains the natural training prior without weights. No hyperparameter, calibration or threshold search was run. Native threads were capped at two.

| Model | Average precision | ROC-AUC | Precision | Recall | F1 | Flagged for review |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dummy prior | 0.080734 | 0.500000 | 0* | 0 | 0 | 0% |
| Logistic Regression | 0.145965 | 0.660130 | 0.122533 | 0.636950 | 0.205528 | 41.966744% |
| Random Forest | 0.151225 | 0.663627 | 0.130300 | 0.573577 | 0.212358 | 35.538838% |

All classification metrics use threshold **0.50**, with ties flagged. *Dummy precision is undefined because it flags no applicants; the reporting convention is zero. Average precision is sklearn average precision, not a reconstructed PR curve.

Random Forest's original validation AP was 0.150952; its cleaned AP is 0.151225 (delta +0.000273). Logistic Regression's AP decreased from 0.147132 to 0.145965. These are small descriptive changes, not evidence of statistical significance or guaranteed improvement. Random Forest validation counts are TN=28,146, FP=14,257, FN=1,588, TP=2,136: 16,393/46,127 applicants flagged. Scores remain uncalibrated; class weights can shift their interpretation. No fairness or current-applicant generalization claim is made.

Training/report generation took 43.80 seconds with approximately 603.8 MiB peak process RSS. No warnings or convergence warnings were captured. Full-precision values and timing boundaries are recorded in the generated metadata/reports.

## Verification and next stage

Full validation scores matched after pipeline serialization/reload within 1e-12; native labels matched exactly. Training-only medians/scaler/vocabularies, finite outputs, single indicator preservation, optional missing values, unseen categories and 20-field form parity passed. Controlled tests cover poisoned test-feature exclusion, changed labels with unchanged aggregate class counts, overlap/coverage failures, indicator conflicts and prohibited identifier/target inputs.

Before and after checks verified 117 pre-existing data/model/report/frontend/infrastructure and selected backend files unchanged. All 74 backend tests passed, including eight new cleaned-model tests and the original preparation, cleaning, authentication, API and explanation regressions. No frontend source, dependency or active-model explanation artifact was changed.

Recommend the cleaned Random Forest as the candidate for a separately authorized frozen evaluation at the existing 0.50 threshold, based on highest validation average precision among the fixed learned candidates. Do not promote it yet. Freeze its checksum/settings before scoring, disclose the reused-test limitation, and do not use test results to choose another model/threshold. Unresolved units, missingness, sensitive proxies, historical-population transfer and unestablished calibration still prevent operational lending claims. Future API/explanation compatibility and deployment would be separate stages.
