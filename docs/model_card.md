# LoanWise model card

## Identity and intended use

Frozen model: saved resource-limited Random Forest pipeline, threshold **0.5**. Freeze record: `models/final_selection.json`, dated 2026-11-27T14:32:00.711408+04:00. Artifact SHA-256: `b17ce199cb166d875815e40fd2f2e44168e035a1bbdbb7f792671fb4bdb32030`. This card describes that exact artifact, not a refitted model.

LoanWise — Loan Repayment Risk Prediction is an **academic loan-review support prototype**. Its business purpose is to help a lending company identify applications that may merit additional review for repayment difficulties. Outputs are review-support flags/scores, not automatic loan approval or rejection, verified ability-to-repay determinations, credit limits, pricing decisions, or a production underwriting system. Stage 6 implements an unauthenticated local API bound to 127.0.0.1; no public service is deployed. The frozen model and performance below are unchanged.

## Target and historical dataset population

The original `TARGET=1` means repayment difficulties under the dataset's original definition; `TARGET=0` means otherwise. The mirrored dictionary refers to late-payment criteria during initial loan installments, but does not disclose exact day/installment cutoffs. Do not substitute a guessed horizon, lifetime default/loss definition, or another institution's target.

Source: Home Credit Group's [Home Credit Default Risk competition](https://www.kaggle.com/competitions/home-credit-default-risk), held in 2018. The [official description](https://www.kaggle.com/competitions/home-credit-default-risk/overview/description) motivates lending to people with limited credit history. That description does not establish that this sample represents all unbanked people or all applicants in any country.

Local source is the historical labelled application table `data/raw/application_train.csv`, **307,511 rows and 122 columns**, preserved unchanged. The original collection/origination date window, exact country composition, sampling/acceptance process, and representativeness are not verified here. A 2018 competition date is not evidence that every application originated in 2018. Only this table is used; no bureau/history-table joins, proprietary scores, names, document numbers or live customer data were added. See `docs/feature_schema.json` for source and definition uncertainty.

## Inputs, exclusions and sensitive proxies

Exactly these 20 original inputs are unchanged:

- `NAME_CONTRACT_TYPE`
- `FLAG_OWN_CAR`
- `FLAG_OWN_REALTY`
- `AMT_INCOME_TOTAL`
- `AMT_CREDIT`
- `AMT_ANNUITY`
- `AMT_GOODS_PRICE`
- `NAME_INCOME_TYPE`
- `NAME_HOUSING_TYPE`
- `DAYS_EMPLOYED`
- `DAYS_REGISTRATION`
- `DAYS_ID_PUBLISH`
- `OWN_CAR_AGE`
- `FLAG_MOBIL`
- `FLAG_EMP_PHONE`
- `FLAG_PHONE`
- `FLAG_EMAIL`
- `OCCUPATION_TYPE`
- `ORGANIZATION_TYPE`
- `DAYS_LAST_PHONE_CHANGE`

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

| Metric | Validation | Final test | Test − validation |
| --- | --- | --- | --- |
| sample_count | 46127.000000 | 46127.000000 | +0.000000 |
| target_prevalence_percentage | 8.073363 | 8.073363 | +0.000000 |
| average_precision | 0.150952 | 0.143699 | -0.007253 |
| roc_auc | 0.663475 | 0.655572 | -0.007903 |
| precision | 0.130264 | 0.128359 | -0.001906 |
| recall | 0.571429 | 0.558002 | -0.013426 |
| f1 | 0.212164 | 0.208708 | -0.003456 |
| tn | 28195.000000 | 28292.000000 | +97.000000 |
| fp | 14208.000000 | 14111.000000 | -97.000000 |
| fn | 1596.000000 | 1646.000000 | +50.000000 |
| tp | 2128.000000 | 2078.000000 | -50.000000 |
| flagged_count | 16336.000000 | 16189.000000 | -147.000000 |
| flagged_percentage | 35.415267 | 35.096581 | -0.318685 |

Final test prevalence: **8.0734%**. The training-prior dummy gives test AP **0.080734**, ROC-AUC **0.500000**, and zero review flags at 0.5. Its prior comes from training, not test prevalence. Undefined dummy precision is represented as 0 with an explicit definition flag in JSON.

The forest flags **16,189 of 46,127 (35.097%)** for review, including **TP=2,078** observed repayment-difficulty cases and **FP=14,111** TARGET=0 cases. It misses **FN=1,646** observed difficulties; **TN=28,292** TARGET=0 cases receive no flag. False-positive cases are **87.164% of all flags**; **44.200%** of observed difficulties are missed. These figures expose a substantial review burden and missed-case risk, not evidence of readiness for operational lending.

False positives may cause avoidable investigation or delay if reviewers treat the flag too strongly. False negatives can leave repayment difficulties unnoticed. Neither outcome establishes causation, guarantees actual repayment, or proves what a human review would have concluded. Do not use scores or the unflagged state as a guarantee. No model/threshold was changed in response to these final test results.

## Limitations and geographic/time transfer

- Historical data, lender-specific selection, potentially selective observed outcomes and an undisclosed cohort composition limit generalization. Labels do not by themselves describe outcomes for rejected/unobserved applicants.
- No demonstrated transfer to the UAE or any other specific country, other lenders/products, current applicants or changing economic conditions. Currency conventions, product terms, borrower mix, credit access, application channels, feature collection and outcome definitions can differ.
- A random held-out sample from the same source is not prospective, temporal, external-country, or deployment validation. The validation AP difference between learned candidates was small; no statistical significance or confidence interval was established.
- No calibration, subgroup fairness evaluation, robustness to deliberate input manipulation, drift monitoring, or operational human-review study has been completed. Test performance must not now become a repeated tuning signal; further selection requires a separately governed evaluation design.
- Form-friendly inputs may not match original lender measurements, particularly unverified codes/units and historical-event questions. Treat schema uncertainties and proxy risks as unresolved.
- Resource-limited settings were chosen for Mac feasibility, not exhaustive optimization. Missing values are imputed with training summaries and do not become known applicant facts.

## Reproducibility, integrity and ownership

Raw SHA-256: `52e96b895b1112e1c853f670e58372719c8441c5ed1c57ac2f7fad559d784f5f`. Schema SHA-256: `fa69ce8d47e862b3571e84f27057f3a64796037b1c3ccbc1de1de4ca1ffbffae`. Test membership SHA-256: `41f8addfe7b31fafef28f9570d7dd1ad54997ac0f2cd4d4bd8b2585687f6d765`. Versions: `{"joblib": "1.6.0", "matplotlib": "3.11.2", "numpy": "2.5.5", "pandas": "3.1.1", "python": "3.14.6", "scikit-learn": "1.9.1", "scipy": "1.18.1", "threadpoolctl": "3.8.0"}`. Existing seeds, settings and training/validation membership hashes remain in `models/model_metadata.json`; the final frozen choices remain in `models/final_selection.json`. Final aggregate metrics and independent checks are in `reports/final_test_metrics.json`.

Run `.venv/bin/python loanwise-backend/scripts/evaluate_final_model.py` from project root to reproduce frozen-artifact scoring. No fitting or parameter selection is performed. Load only trusted local joblib artifacts with verified checksums; `loanwise-backend` must be importable for the custom preprocessing class. Model binaries, memberships, raw data and reports remain Git-ignored; no individual applicant records or scores are included in this card/reports.

Project context: university prototype maintained in the LoanWise workspace. No production owner, incident process, decision governance, deployment approval or operational validation has been established. Stage 6 local startup/validation is documented in `docs/local_backend.md`; authentication is not implemented. Stop after local backend verification; frontend, authentication, infrastructure and deployment remain later work requiring their own authorization.
