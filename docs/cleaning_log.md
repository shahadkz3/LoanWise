# Stage 3 cleaning and transformation decisions

Only the in-memory selected predictors and derived outputs are changed. `data/raw/application_train.csv` is never opened for writing. Source hashes, exact split counts, per-feature missing counts, and per-partition imputation/sentinel counts are recorded in `reports/data_preparation.md` and ignored `data/processed/preparation_manifest.json`.

## Evidence and uncertainty

1. [Original column dictionary mirror](https://github.com/juhoward/home-credit-default-risk/blob/master/_data/HomeCredit_columns_description.csv) describes employment timing relative to application. It does not by itself establish the meaning of every special code. The official dictionary download has not been locally authenticated; definitions and unresolved units are marked in `feature_schema.json`.
2. [Original competition discussion about 365243](https://www.kaggle.com/competitions/home-credit-default-risk/discussion/57412) identifies it as a special missing-value scheme and points to [discussion 57247](https://www.kaggle.com/competitions/home-credit-default-risk/discussion/57247). The latter was not readable in this session; no host statement is claimed from it. The readable discussion is firsthand participant evidence, not an authenticated field-specific host codebook.
3. Local Stage 2 inspection measured 55,374 occurrences of 365243 in `DAYS_EMPLOYED`, distinct from its nonpositive ordinary values. Together with the relative-day definition and implausible roughly thousand-year magnitude, this supports treating the exact code as an unknown/unavailable duration. It does **not** establish that every affected applicant is unemployed, retired, or missing for the same reason.

## Applied rules

| Rule | Exact action | Counts / justification |
| --- | --- | --- |
| Employment sentinel | Replace only `DAYS_EMPLOYED == 365243` with missing in the selected feature copy; retain `DAYS_EMPLOYED_WAS_365243=1` before replacement. | 55,374 cells; no rows removed. This prevents a special code from being treated as a literal employment duration while preserving its occurrence. |
| Other relative days | Preserve all other values and signs, including zero. No absolute value, blanket negation, or age conversion. | 0 recodings; dates relative to application can legitimately be negative. |
| Numerical outliers | Retain values; no deletion, winsorization, clipping, or guessed upper bounds. | 0 deletions/caps. Statistical rarity does not establish error. |
| Optional missing fields | Preserve nulls/omitted columns until the pipeline handles them. | All applicants retained; counts appear in the preparation report. No mandatory complete-case filtering. |
| Numeric imputation | Fit medians only on training X; preserve empty features. If a training feature is entirely empty, sklearn uses 0 as a computational fallback, paired with an explicit missing indicator. | Later validation/test transforms reuse training statistics. No claim that an imputed number is an observed applicant fact. |
| Numeric scaling | Fit StandardScaler only after training-only imputation. | Scale transformation, not outlier correction; exact training means/variances are checked. |
| Categorical missingness | Use reserved `__MISSING__` for genuinely absent categorical values; one-hot encode with training-only vocabulary. | Missing indicators are present for every original feature, including those complete in training. |
| Unseen categories | One-hot `handle_unknown='ignore'`; the unseen field's encoded block is zero. | No guessed category mapping and no refitting from validation/test. |
| Binary flags | Represent valid original 0/1 codes as categorical strings; missing stays missing. | Representation only, not an ordinal numeric effect. Reject values other than 0/1 or missing. |
| Identifiers/target | Separate `SK_ID_CURR` into partition membership and `TARGET` into y before any fitting. | Neither enters imputers, encoders, scalers, or output features. |

## Unknown category codes investigated

Observed Stage 2 counts:

- `ORGANIZATION_TYPE = XNA`: **55,374**, selected field.
- `CODE_GENDER = XNA`: **4**, excluded field.
- `NAME_FAMILY_STATUS = Unknown`: **2**, excluded field.
- `FONDKAPREMONT_MODE = not specified`: **5,687**, excluded field.
- `XAP`: **0 observed** in the Stage 2 categorical frequency output.

The accessed dictionary describes the fields broadly but does not provide a verified code-to-meaning mapping for `XNA`, `XAP`, opaque employer subtypes, or all unknown-like labels. Therefore **0 categorical label corrections** are applied: preserve the exact labels rather than asserting that XNA means unemployment or that Unknown equals a particular family status. For selected `ORGANIZATION_TYPE`, XNA remains a separate category when present in training. Literal codes and actual nulls remain distinguishable; source rows containing excluded fields are not deleted or edited. Do not merge all occurrences of Other/not specified/XNA/XAP globally.

## What remains unverified

Currency and any normalization, income/payment periods, car-age units, registration/change-event details, and opaque employer codes require a verified source before public form labels or unit conversions. No AED conversion, inferred loan term, debt ratio, or external score is invented. Proxy-feature suitability and missingness bias remain research questions; no fairness or predictive-performance claim is made here.

## Reproduction and verification

From project root:

```sh
.venv/bin/python loanwise-backend/scripts/prepare_data.py
.venv/bin/python -m unittest discover -s loanwise-backend/tests -v
```

The workflow checks deterministic stratification, saved membership readback, disjoint IDs and complete coverage, both target classes per partition, training-only preprocessing statistics/vocabulary, finite matrices, unseen categories, omitted/null optional values, stable indicators, unchanged fitted state after holdout transforms, serialized preprocessing parity, and unchanged raw SHA-256. It saves preprocessing only, not a classifier. Future cross-validation must fit a fresh pipeline inside each training fold. Stage 3 stops before oversampling, training, threshold choice, and predictive evaluation.
