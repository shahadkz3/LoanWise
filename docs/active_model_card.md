# LoanWise active local cleaned_v1 model card

## Purpose and status

Locally active academic loan-review support prototype, not an operational lending decision system. Saved Random Forest; threshold 0.50 is provisional, not business-optimal. The local website/API use cleaned_v1 predictions and corresponding computed Saabas explanations. The original benchmark is preserved for explicit rollback. No cloud deployment has occurred.

## Dataset, procedure and introduced issues

Historical [Home Credit Default Risk](https://www.kaggle.com/competitions/home-credit-default-risk/data) application_train population, not a representative sample of current applicants or other countries. Original competition histories do not establish present-day applicability.

**Additional data-quality issues were deliberately introduced for an academic cleaning demonstration.** The modified raw had 308,511 rows including 1,000 appended exact duplicates. Documented cleaning retained 307,511 applicants: 2,000 category-label corrections; 2,000 formatted numeric values parsed; 600 invalid negative values and 400 documented extreme markers changed to missing; 55,374 employment placeholders marked missing with their indicator preserved. Original-source findings are distinct from introduced issues. Missing observations removed by the exercise were not recovered. Unknown codes and unresolved currency/payment periods, car-age units and event definitions remain explicit. No corruption manifest or backup feature values restored missing information.

Existing 215,257/46,127/46,127 train/validation/test memberships were reused with unique IDs, complete coverage, no overlaps and unchanged per-applicant TARGET labels. Preprocessing learned only from training X: numeric median imputation/scaling, constant categorical missing token, training-only one-hot vocabularies, 20 original missing indicators and one preserved employment flag; 137 transformed inputs. ID/TARGET are never predictors. No oversampling, new hyperparameter/threshold search or recalibration.

Selected original features: `NAME_CONTRACT_TYPE`, `FLAG_OWN_CAR`, `FLAG_OWN_REALTY`, `AMT_INCOME_TOTAL`, `AMT_CREDIT`, `AMT_ANNUITY`, `AMT_GOODS_PRICE`, `NAME_INCOME_TYPE`, `NAME_HOUSING_TYPE`, `DAYS_EMPLOYED`, `DAYS_REGISTRATION`, `DAYS_ID_PUBLISH`, `OWN_CAR_AGE`, `FLAG_MOBIL`, `FLAG_EMP_PHONE`, `FLAG_PHONE`, `FLAG_EMAIL`, `OCCUPATION_TYPE`, `ORGANIZATION_TYPE`, `DAYS_LAST_PHONE_CHANGE`.

External scores, direct gender, age, family status/composition and education were excluded according to the existing feature decisions. Selected work, income, housing, asset and contact fields/missingness can still act as demographic proxies; excluding direct attributes does not establish fairness. No fairness certification is claimed.

Classifier settings: 80 trees, max_depth=12, min_samples_leaf=40, max_samples=0.65, sqrt features, random_state=42, n_jobs=2, class_weight=balanced_subsample. Inverse-frequency weighting emphasizes the minority outcome within bootstrap samples and can shift score levels. Scores have **not been established as calibrated probabilities**. Local original-field explanation mapping and Saabas reconstruction have been verified for this version; cloud deployment remains unverified.

Evaluation on the previously used test partition.

This is **not a fresh independent holdout**: these applicants were evaluated in the original benchmark. The model and threshold were frozen before this evaluation's test access, using cleaned_v1 validation average precision, not these test results. Reused validation and test evidence limits independent generalization claims. No selection, tuning, recalibration or threshold change followed evaluation.

## Actual results at threshold 0.50

| Metric | cleaned_v1 validation | cleaned_v1 reused test | Original test benchmark |
| --- | ---: | ---: | ---: |
| sample_count | 46127 | 46127 | 46127 |
| target_prevalence_percentage | 8.073363 | 8.073363 | 8.073363 |
| average_precision | 0.151225 | 0.142674 | 0.143699 |
| roc_auc | 0.663627 | 0.656402 | 0.655572 |
| precision | 0.130300 | 0.128588 | 0.128359 |
| recall | 0.573577 | 0.559345 | 0.558002 |
| f1 | 0.212358 | 0.209105 | 0.208708 |
| tn | 28146 | 28287 | 28292 |
| fp | 14257 | 14116 | 14111 |
| fn | 1588 | 1641 | 1646 |
| tp | 2136 | 2083 | 2078 |
| flagged_count | 16393 | 16199 | 16189 |
| flagged_percentage | 35.538838 | 35.118260 | 35.096581 |

Comparison columns distinguish cleaned_v1 validation, cleaned_v1 test inputs, and the **original input-data version** test benchmark. The applicant membership/labels are the same; both the training/input-data version and fitted model differ. Differences are descriptive, not an isolated causal estimate of cleaning benefit or statistical significance.

The test population contains **46,127** applications, **3,724** TARGET=1 outcomes (**8.073363%**). TARGET=1 means repayment difficulties under the original dataset definition; TARGET=0 means otherwise.

Confusion matrix (rows observed TARGET [0,1], columns review flag [0,1]):

| | No review flag | Review flag |
| --- | ---: | ---: |
| TARGET=0 | TN = 28,287 | FP = 14,116 |
| TARGET=1 | FN = 1,641 | TP = 2,083 |

**16,199 / 46,127 (35.118260%)** are flagged for additional review. False positives are review flags among TARGET=0 cases; false negatives are observed repayment-difficulty cases without a flag. This supports review, never automatic loan approval or rejection.

Training-prior reference: constant score from saved training prevalence, not test fitting. Average precision 0.080734, ROC-AUC 0.500000, precision **Undefined (no review flags)**, recall 0.000000, F1 0.000000, flagged 0. Numerical JSON uses precision=0 with precision_defined=false under sklearn's zero_division=0 convention; this is a software convention, not defined precision.


## Limitations and permitted next steps

The historical data and deliberate missingness constrain transfer to current applicants and other countries. Repayment labels have the original competition definition, not a universal default guarantee. Review workload, false positives and missed difficulties are material; business costs/capacity are not agreed. Missingness bias, proxy effects, subgroup fairness, calibration and temporal/geographic validation remain unresolved. Small differences against the original benchmark do not prove improvement. Preserve this freeze and all evaluation results; do not tune or change threshold in response to test results. Local activation and live explanations are verified. Any deployment remains a separate authorization and verification stage.

Frozen artifact SHA-256 `d9ec60fa3168dc6ec0c626563d30b85c5d5d80466b852614b3a704c9a6be2ea6`; cleaned input SHA-256 `470154e05f541c9b258dc30210e3cbcc145fefe7311ce2b58f6261ca07a69d23`. Full model versions, schema, parameters, code hashes and training warnings are in model_metadata.json; evaluation provenance and verification are in reports/cleaned_v1/evaluation_metadata.json. Saved metrics were independently checked against actual predictions; no applicant records are exposed.
