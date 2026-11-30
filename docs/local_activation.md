# Local cleaned_v1 activation

Activated locally on 29 November 2026 (Asia/Dubai). No retraining, new test evaluation, deployment or Git push occurred. Original and cleaned frozen model/evaluation artifacts are preserved unchanged.

## One explicit bundle configuration

The default `config/active_model.json` selects **cleaned_v1 Random Forest**, model version `random_forest-cleaned_v1-d9ec60fa3168`, frozen threshold **0.50**, unchanged original feature schema, saved preprocessing, corresponding validation/test artifacts, and Saabas explanation configuration. Its model artifact SHA-256 is `d9ec60fa3168dc6ec0c626563d30b85c5d5d80466b852614b3a704c9a6be2ea6`.

Use `LOANWISE_ACTIVE_MODEL_CONFIG` to select exactly one complete manifest. Paths resolve from the project root, independent of the shell working directory. Individual old path overrides remain checksum-checked against the selected bundle; they cannot silently activate another version. Prefer the manifest rather than mixing overrides. Restart the backend after a configuration change.

The manifest pins the freeze, metadata, schema, current local model card and relevant report checksums. The pipeline checksum, frozen preprocessing hash, transformed names, input contract and dependency/code versions are verified before use. Missing/mismatched configuration or model artifacts produce unavailable errors; no alternative model is loaded. Missing/mismatched reports produce HTTP 503 for their endpoints, never substituted benchmark figures. Health stays minimal and public. Prediction can remain ready when only an independent report is unavailable.

`docs/active_model_card.md` describes current local status. `models/cleaned_v1/model_card.md` remains the unchanged historical evaluation-time card, which recorded the model as inactive at that time. Frozen training/evaluation metadata retains its original historical status; activation does not rewrite it.

## Startup and rollback

From the LoanWise root, stop the current backend with Ctrl-C in its terminal before starting another process on port 8000. Configuration files are not auto-reloaded. Use separate terminals for API and frontend.

```sh
# Default selected bundle: cleaned_v1
LOANWISE_ACTIVE_MODEL_CONFIG=config/active_model.json .venv/bin/python loanwise-backend/scripts/run_api.py

# Frontend, unchanged local URL
npm --prefix loanwise-frontend run dev
```

Local URLs: `http://127.0.0.1:8000/docs`, `http://127.0.0.1:5173/`, `/dashboard`, `/data-quality`, `/assessment`, `/model-performance`, `/about`. Refresh/re-submit an assessment after changing model versions; existing browser component state is not automatically rescored.

**Rollback command**, after stopping the backend:

```sh
LOANWISE_ACTIVE_MODEL_CONFIG=config/original_model.json .venv/bin/python loanwise-backend/scripts/run_api.py
```

This selects the original model, reports, schema/preprocessing and Saabas settings together; no artifact moves/copies or retraining. Restart with `config/active_model.json` to return to cleaned_v1. If old individual `LOANWISE_MODEL_PATH`, `LOANWISE_SELECTION_PATH`, `LOANWISE_METADATA_PATH`, `LOANWISE_SCHEMA_PATH` or `LOANWISE_MODEL_CARD_PATH` overrides were exported, unset them before switching bundles. No such overrides were used in live verification.

The existing explicitly labelled unauthenticated development mode remains loopback-only. Production still requires Cognito and cannot enable the local bypass. Authentication, tokens, CORS protection and financial-input logging policy are unchanged. This is a local activation: existing cloud packaging/templates were not updated or deployed for this manifest. A future deployment must explicitly package the chosen config, cleaned-model normalization modules, card and selected artifact bundle and rerun container/cloud integration checks. Local success is not AWS integration evidence.

## Predictions and explanation consistency

The 20 original form fields are unchanged. The saved cleaned_v1 boundary derives the employment indicator from original form values exactly once. An original employment placeholder becomes missing with indicator 1; a genuinely omitted employment value has indicator 0. Offline cleaned records use the stored indicator without reconstructing it from already-missing values. No learned transformation is refitted during requests.

The Saabas explainer accepts the frozen 21-column offline training contract (20 original predictors plus preserved indicator), while explaining the actual 20-field form. Its fitted-branch mapping combines numerical, one-hot and missing-indicator contributions into the original fields; the employment-indicator contribution maps to `DAYS_EMPLOYED`. Contributions reconstruct class TARGET=1 relative to the saved trees' training-weighted root reference. It is split-order dependent, not SHAP or causation, and needs no applicant background records. Explanation computation is independent/read-only and cannot change classification. Genuine failures retain the valid Yes/No prediction and the honest unavailable state.

The result card still shows only Yes/No, computed directional influences and the concise limitation note. It hides scores, thresholds and model/schema metadata. Both synthetic demo loaders populate inputs and clear any old result; only an actual POST /predict creates a result.

Actual live scores at 0.50 (reported here for verification, hidden in the result card):

| Synthetic case | Actual score | Review flag | Explanation |
| --- | ---: | --- | --- |
| Existing primary example | 0.5974208833 | Yes | Available, 3 influences |
| Alternative example | 0.2831305649 | No | Available, 3 influences |
| Optional fields omitted | 0.5068510039 | Yes | Available, 3 influences |
| Employment placeholder | 0.5424744435 | Yes | Available, 3 influences |

The original primary score 0.6167504675 was not forced onto this model. The supplied workspace had one saved synthetic input example and controlled Yes/No display fixtures; an additional explicit valid synthetic No example is now saved as `loanwise-backend/examples/demonstration_no.json` and frontend `src/data/demo-no.json`. Both existing and alternative examples were validated against the real input schema/API. Neither uses real applicant records or guarantees a future model's classification.

## Data and performance presentation

Dashboard displays separate saved-report populations: modified raw 308,511 rows including duplicate copies; cleaned 307,511 unique applications; 20 original predictors plus one separate employment indicator. Each population has its own target counts, denominator, missingness and column count. Cleaned TARGET=1 count is 24,825/307,511; modified raw is 24,901/308,511. Source statistics in legacy dashboard fields remain original-source benchmark evidence, explicitly labelled; new UI reads `dataset_versions` instead of mixing those fields with new populations.

Data Quality preserves original 67, modified 69 and cleaned 72 missingness findings and its detailed tables. Original-source preparation/partition findings remain separate historical evidence. The cleaning report's prospective notes are labelled as recorded at cleaning time; active-model preprocessing was subsequently fitted on training data only.

Model Performance reads the saved cleaned_v1 comparison and final_test_metrics.json; it performs no evaluation during requests. It shows AP 0.142674, ROC-AUC 0.656402, precision 12.8588%, recall 55.9345%, F1 0.209105, flags 16,199/46,127 and TN/FP/FN/TP 28,287/14,116/1,641/2,083. Precision/recall use four percentage decimals; AP/ROC-AUC/F1 use six fractional decimals. The PR chart is a byte-identical copy of the saved cleaned_v1 image, checked against its model-version provenance; the original chart is retained for rollback. Original benchmark metrics, when shown, have a separate label identifying a different input-data version.

**Evaluation on the previously used test partition.** It is not a fresh independent holdout. Threshold 0.50 was retained without a new search and remains provisional, not business-optimal. Missingness, unverified units, demographic proxies, fairness and calibration limits remain explicit. The score is uncalibrated and the classification supports review, never lending approval/rejection.

The active workflow is modified dataset → documented cleaning → training-only preprocessing → saved model → Yes/No prediction and computed explanation. **Additional data-quality issues were deliberately introduced for an academic cleaning demonstration.**

## Verification

- Actual existing backend identified and restarted on 127.0.0.1:8000. Vite remains on 127.0.0.1:5173.
- `verify_active_model.py` compared live predictions with direct checksum-verified pipeline use, directions and original-field aggregation for both demos, optional missingness and employment sentinel. Reconstruction errors were at most approximately 3.5e-15; fitted model state was unchanged.
- Live performance matched saved cleaned_v1 metrics/validation; Dashboard and Data Quality matched saved cleaning artifacts. No raw CSV is read during requests.
- All 86 backend tests passed, including activation, missing/corrupt configuration/model/report fixtures, explicit original rollback, existing authentication, explanation failure, exact threshold boundary and preparation/evaluation regressions. Rollback fixtures reproduce the original primary score 0.6167504675 and original saved performance.
- Frontend activation/integration/Data Quality/redesign/classification/authentication/live-explanation checks, TypeScript and production build are recorded in the completed local verification. Real React components render actual API responses; demo loaders do not submit or generate results.
- Browser-control tools are unavailable. No new claim of desktop/mobile screenshot review, CSS rendering, keyboard interaction or real Cognito sign-in is made; visual/interaction review remains pending. Existing responsive CSS and authentication behavior are preserved.

Re-run local live checks:

```sh
.venv/bin/python loanwise-backend/scripts/verify_active_model.py
npm --prefix loanwise-frontend run verify:activation
npm --prefix loanwise-frontend run verify:integration
npm --prefix loanwise-frontend run verify:data-quality
npm --prefix loanwise-frontend run typecheck
npm --prefix loanwise-frontend run build
```

## Later offline AWS packaging review

The subsequent [AWS readiness review](aws_readiness.md) fixes the missing cleaned_v1 source/config/report bundle and source-relative image layout, with explicit original rollback and host production-Cognito fixture smoke checks. Subsequent [local container verification](container_verification.md) passed Linux ARM64/native, inference/explanation and controlled authentication checks; real AWS integration remains unverified. The local active model and all frozen artifacts are unchanged.
