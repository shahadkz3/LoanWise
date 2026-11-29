# LoanWise cleaned_v1 training and validation

Generated 2026-11-29T09:47:45+04:00. These are actual results for a separate, inactive model version. Additional data-quality issues were deliberately introduced for an academic cleaning demonstration.

## Membership and integrity boundaries

Input: `data/processed/application_train_cleaned.csv`, SHA-256 `470154e05f541c9b258dc30210e3cbcc145fefe7311ce2b58f6261ca07a69d23`; 307,511 unique applications, 122 original columns plus the preserved employment indicator.

Existing ordered memberships were reused, not recreated: training 215,257, validation 46,127, test 46,127. Unique IDs, complete coverage, no overlap, and unchanged TARGET per applicant were verified. Original backup reads selected only ID/TARGET for independent integrity checking, never training features or replacement values. No corruption manifest was used. Test rows were filtered out before feature selection/type inference in the modeling loader.

**The original test set has already been evaluated. It is not a new or previously unseen holdout.** This run accessed its IDs/labels only for membership and integrity checks, not performance, tuning, transformation or model selection. No test features were retained and no test scores were computed. Reused validation also means this comparison is not independent new performance evidence.

## Predictors and training-only preprocessing

The unchanged 20 original predictors and schema are recorded in `models/cleaned_v1/model_metadata.json`. ID and TARGET never enter X. Cleaned training records carry the existing employment flag as auxiliary preprocessing input, not an additional original form predictor. It survives cleaning, is passed through exactly once, and is not regenerated from already-missing employment values. The complete pipelines also accept the unchanged 20-field form via the original deterministic normalizer, once only; future API integration still requires separate authorization and explanation compatibility work.

Fresh numeric median imputers/scalers and categorical constant-missing/one-hot encoders fit only training X; no y was supplied to preprocessing. Every original field has a missing indicator. Encoder vocabularies are training-only and unseen categories are ignored safely. No new capping, restoration, resampling or outlier rules were applied. Actual transformed dimensions: dummy_prior=137, logistic_regression=137, random_forest=137.

All classifier parameter dictionaries were checked for exact equality with original metadata. Dummy uses prior with no class weights. Logistic Regression uses balanced weights, C=1, lbfgs, L2/l1_ratio=0, max_iter=1000, tol=1e-4. Random Forest uses 80 trees, depth 12, minimum leaf 40, max_samples=0.65, sqrt features, balanced_subsample, two workers. Seed 42 wherever supported; native threads limited to two. No hyperparameter or threshold search. Weighted scores are uncalibrated and are not established real-world probabilities.

## Validation at the existing threshold 0.50

TARGET=1 means repayment difficulties under the original dataset definition. Review flags use score >= 0.50, not lending decisions. Average precision is explicitly sklearn average precision, not a reconstructed curve or trapezoidal PR area. Zero-division precision/F1 are reported as zero; dummy precision is undefined because it flags no one.

| model | average_precision | roc_auc | precision | recall | f1 | tn | fp | fn | tp | flagged_count | flagged_percentage |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dummy_prior | 0.080734 | 0.500000 | 0.000000 | 0.000000 | 0.000000 | 42403 | 0 | 3724 | 0 | 0 | 0.000000 |
| logistic_regression | 0.145965 | 0.660130 | 0.122533 | 0.636950 | 0.205528 | 25417 | 16986 | 1352 | 2372 | 19358 | 41.966744 |
| random_forest | 0.151225 | 0.663627 | 0.130300 | 0.573577 | 0.212358 | 28146 | 14257 | 1588 | 2136 | 16393 | 35.538838 |

Confusion counts are explicit: TN=correct no flag; FP=unnecessary review flag against the observed target; FN=missed repayment difficulty; TP=flagged observed difficulty. These are historical outcomes, not causal or current-applicant guarantees.

## Comparison with the original validation benchmark

Same applicants, labels, settings and threshold; values come from the saved original report and this actual run. Full deltas, including workload and all confusion counts, are in `original_benchmark_comparison.csv`.

| model | average_precision_original | average_precision_cleaned_v1 | average_precision_delta | roc_auc_original | roc_auc_cleaned_v1 | f1_original | f1_cleaned_v1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| dummy_prior | 0.080734 | 0.080734 | 0.000000 | 0.500000 | 0.500000 | 0.000000 | 0.000000 |
| logistic_regression | 0.147132 | 0.145965 | -0.001167 | 0.660667 | 0.660130 | 0.205908 | 0.205528 |
| random_forest | 0.150952 | 0.151225 | 0.000273 | 0.663475 | 0.663627 | 0.212164 | 0.212358 |

Deliberate missingness removed information; cleaning does not guarantee improved prediction. Small changes are descriptive, with no statistical-significance claim. The class balance remains {'train': {'0': 197880, '1': 17377}, 'validation': {'0': 42403, '1': 3724}}. Provisional research candidate by highest validation average precision among the two learned models: **random_forest**. Threshold remains 0.50 without searching alternatives and is not business-optimal.

## Runtime, warnings and verification

Runtime to reports: 43.80s; process peak RSS: 603.8 MiB. Per-model fit/score times, parameters, iteration counts, package/code versions, checksums and full feature names are in the model metadata.

No warnings captured, including no convergence warnings.

All saved pipelines reloaded with full validation scores matching within 1e-12 and native labels identical. Training-only imputer/scaler/vocabulary statistics were checked independently. Finite inputs, stored-indicator preservation exactly once, missing/unseen handling and 20-field form parity (including raw employment sentinel vs explicit cleaned handoff) passed. 39 pre-existing data/model/report artifacts retained their checksums.

The version is ready for a separately authorized **frozen** evaluation stage as an academic comparison, subject to the limitations above and any recorded convergence warning. Any later test results must be labelled reused-test benchmark evidence, not a fresh holdout. Freeze model identity and threshold before evaluation; do not select among candidates/thresholds using test results. No deployment, active-model promotion, calibrated-probability, fairness or operational-lending claim is made. Original API/website/explanations and benchmark artifacts remain unchanged.
