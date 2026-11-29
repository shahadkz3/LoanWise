# Modified-dataset cleaning v1

Completed locally on 29 November 2026 (Asia/Dubai). This workflow cleans the disclosed **deliberately modified historical Home Credit dataset**, not an untouched source. It does not update the original benchmark, website statistics, saved splits or models.

## Files and reproducibility

From the LoanWise project root:

```sh
.venv/bin/python loanwise-backend/scripts/clean_modified_data.py
.venv/bin/python -m unittest discover -s loanwise-backend/tests -p test_modified_cleaning.py -v
```

The reusable implementation is `loanwise-backend/loanwise/modified_cleaning.py`; fixed rules and canonical category metadata are in `cleaning_rules_v1.json`. The script streams rows rather than loading the full dataset into memory. It uses no random operations, fitted statistics, imputation, resampling or model training.

- Input: `data/raw/application_train.csv` — **308,511 rows, 122 columns**.
- Derivative: `data/processed/application_train_cleaned.csv` — **307,511 rows, 123 columns**. The original 122 columns retain their names/order; the additional column is the existing pipeline's derived `DAYS_EMPLOYED_WAS_365243` indicator, not a new original predictor.
- Versioned reports: `reports/modified_dataset/cleaning_v1/20261129T092549_a909a8d5/` containing `cleaning_report.md`, `cleaning_report.json` and `missing_values.csv`.

Each run gets a new report directory, never the website's existing report paths. Existing derivative content is reused only if its checksum matches; different existing content is refused. Input/output equality is refused. A staged derivative is published only after the expected shape/deduplication, target preservation, source-integrity and full-data idempotence checks pass. Conflicting IDs or unsupported numeric formats stop safely rather than silently discarding records; aggregate failure diagnostics are versioned separately without applicant identifiers.

## Cleaning inputs and provenance

Only the modified CSV and fixed rule/category metadata determine cleaned values. **Neither the row-level audit manifest nor original backup supplies replacement values.** The original backup is opened only for independent before/after checksum verification, never as CSV input to cleaning.

The explicit income-spelling dictionary comes from the supplied modification documentation. The canonical category catalog contains only the previously recorded Stage 2 **aggregate category labels**, with its source-file checksum in the rules JSON. These fixed labels establish case/whitespace spelling, not applicant values, statistical imputation, category meanings or an encoder vocabulary. Future encoders must still learn their vocabulary on training data only. No row-level lookup or value restoration was performed.

## Exact rules and actual results

Exact duplicates are detected on the original row contents **before** normalisation. The first copy is retained. Every repeated applicant ID is compared with its original full row; differences, including different targets or formatting that might later normalise to the same value, are treated as conflicts and block publication.

| Check or correction | Actual result |
| --- | ---: |
| Raw rows | 308,511 |
| Exact duplicate rows removed | 1,000 |
| Retained unique applicants | 307,511 |
| Conflicting applicant records | 0 |
| Canonical category case/whitespace corrections | 1,000 |
| Documented income-type spelling corrections | 1,000 |
| Thousands-separated credit values parsed | 1,000 |
| Generic income ` units` suffixes parsed | 1,000 |
| Negative credit amounts changed to missing | 300 |
| Negative car ages changed to missing | 300 |
| Deliberately injected car age `999` changed to missing | 200 |
| Deliberately injected income `1,000,000,000,000` changed to missing | 200 |
| Employment sentinel converted to missing with indicator retained | 55,374 |

Canonical labels are matched using trimmed, case-folded text; unrecognised labels are retained (trimmed) and counted, never guessed. Literal unknown codes remain literal codes. The explicit spelling dictionary is:

| Variant | Canonical label |
| --- | --- |
| Workng | Working |
| Commercial assoc. | Commercial associate |
| State-servant | State servant |
| Pensioners | Pensioner |
| Studnt | Student |
| Unemployd | Unemployed |
| Business man | Businessman |
| Maternity-leave | Maternity leave |

Numeric parsing removes only valid thousands grouping in `AMT_CREDIT` and the documented literal generic suffix in `AMT_INCOME_TOTAL`. Decimal parsing validates numbers without float rounding or invented currency/payment-period conversions. Unsupported formats fail rather than being silently coerced to missing.

Negative requested credit and negative car age are confirmed invalid under this exercise's documented rules. The exact extreme car-age and income markers are removed because the supplied generator explicitly inserted them. This is a version-specific marker policy, **not** a general claim that all large values are invalid, not an inferred age-unit limit, and not a winsorisation/capping rule. Adjacent/unrelated high values are retained for later investigation. The default wrapper checks the known modified-source checksum before applying these rules.

## Missingness and legitimate values

| Population | Missing cells |
| --- | ---: |
| All 308,511 raw rows, before deduplication | 9,190,558 |
| Retained 307,511 rows, before corrections | 9,160,465 |
| Cleaned 307,511 rows | 9,216,839 |

Raw-to-cleaned totals use different row populations. The meaningful correction comparison is **retained-before versus cleaned**: an increase of **56,374** missing cells, comprising 55,374 employment sentinels plus 1,000 confirmed invalid/artificial extreme values. Missingness affects 69 raw columns and 72 cleaned original columns; the new indicator has no missing values. Per-column counts/percentages and denominator distinctions are in `missing_values.csv`.

No missing values were filled and no incomplete applicant was deleted. Artificially removed observations cannot be recovered by ordinary cleaning. Training-fitted imputation and all other learned transformations remain future work.

Legitimate zero values were checked row-by-row for preservation. All negative relative-day values were also checked and preserved unchanged:

| Relative-day column | Negative values preserved |
| --- | ---: |
| DAYS_BIRTH | 307,511 |
| DAYS_EMPLOYED | 252,135 |
| DAYS_REGISTRATION | 307,431 |
| DAYS_ID_PUBLISH | 307,495 |
| DAYS_LAST_PHONE_CHANGE | 269,838 |

Both literal `0` and `-0.0` remain zero, not missing. Negative relative-day values are not interpreted as invalid ages or durations.

## Employment indicator and future preprocessing boundary

The cleaner changes only `DAYS_EMPLOYED=365243` into a blank and records indicator `1`; all other rows receive `0`, including genuinely missing employment values not known to be the sentinel. Re-cleaning accepts and validates the existing indicator, does not recompute it from already-blank employment values, and refuses contradictory flags.

The **frozen `preparation.py`, saved pipeline and schema remain unchanged**. Do not pass the full derivative into that frozen pipeline: it was trained on the original benchmark, accepts only original predictors, and its old application normalizer would reject/reset an already-preserved indicator.

A separate deterministic function, `normalize_cleaned_for_training`, provides an explicit future-training handoff:

1. Caller selects the unchanged 20 original predictor columns plus the stored indicator; IDs and TARGET are rejected as inputs.
2. Validate that flagged employment cells are already missing and that no raw sentinel remains.
3. Reuse the documented type/category normalisation without fitting, allow offline missing predictors, then retain the stored employment indicator exactly. No sentinel is converted a second time.
4. Later, after an explicitly authorised split/training workflow, use the normalised data with a **fresh** training-fitted ColumnTransformer. Do not stack the old application normalizer onto this handoff or reuse fitted benchmark preprocessing on the new workflow.

Allowing missing offline predictors is separate from required website-form inputs. The existing schema file and API validation are not modified. The handoff is tested but no new training/preprocessing pipeline is fitted or saved in this stage.

## TARGET and idempotence verification

Raw TARGET counts are 24,901 labelled 1 and 283,610 labelled 0. After removing only duplicate copies, retained counts are **24,825 labelled 1** and **282,686 labelled 0**. The change in counts reflects removed copies, not edited outcomes. Every retained applicant's ID and TARGET were checked against that applicant's modified-raw record, and an ordered ID/TARGET digest was verified again from the second cleaning pass. No original-backup labels were consulted.

The full derivative was cleaned again in a private temporary file. The second pass removed **zero** rows, applied **zero** corrections, preserved the stored indicator and produced **byte-identical CSV content**. The two-pass verification is built into the default run, not limited to a toy fixture.

## Integrity and Git boundaries

| File | SHA-256 |
| --- | --- |
| Modified raw, unchanged | `c0a2cf365bc723026ae529d2d8ebb5be433beaf5a0e357b2d4092fb2af746513` |
| Original backup, unchanged | `52e96b895b1112e1c853f670e58372719c8441c5ed1c57ac2f7fad559d784f5f` |
| Cleaned derivative | `470154e05f541c9b258dc30210e3cbcc145fefe7311ce2b58f6261ca07a69d23` |

Both source files, existing model artifacts, saved memberships, old preprocessing/schema, historical reports, frontend source and infrastructure were checksum-checked against the pre-run baseline. Dataset copies, the derivative and row-level audit paths are Git-ignored and untracked. Reports contain aggregate counts/checksums only. The root `/reports/` ignore rule also keeps generated reports local. No new row-level cleaning audit was needed or published.

## Tests and unresolved issues

All **60 backend tests** passed, including nine focused cleaning tests for explicit category/numeric rules, marker-based extreme handling, zeros/negative days, missingness, exact deduplication, conflicting records, idempotence, no-overwrite protection and indicator-aware handoff. No package additions were needed.

Remaining issues are deliberately not concealed:

- Missing observations remain; information removed by the exercise cannot be reconstructed without forbidden value restoration. Fit imputation only on training data later.
- Literal unknown codes remain: organization `XNA` (55,374), building-fund `not specified` (5,687), gender `XNA` (4) and family-status `Unknown` (2). No unrecognised category label remained after the documented corrections, but these code meanings remain unresolved.
- Original currency/period, car-age unit and some category/event meanings remain unverified. Other natural high values are not automatically deleted or capped.
- Existing models, metrics, splits and website statistics **still belong to the original benchmark**, not this modified/cleaned-data workflow. No performance claim or old-prediction preservation claim is made for the derivative.

No retraining, resplitting, website/report-cache refresh, authentication/infrastructure change, deployment or Git push was performed. Stop after cleaning and these verification results.
