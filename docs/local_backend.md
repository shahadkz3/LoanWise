# LoanWise local backend — Stage 6

Current local activation: **cleaned_v1** now supplies predictions, corresponding Saabas explanations and saved Model Performance results. Dashboard labels modified/cleaned populations; Data Quality retains original-source distinctions. Earlier original-active statements below are historical. See [local activation and rollback](local_activation.md) and [current local model card](active_model_card.md).

Latest Data Quality update: the page/API separate modified-before-cleaning, cleaning results and the cleaned derivative using saved cleaning artifacts. Dashboard, predictions/explanations, splits and Model Performance remain the original-data benchmark; the current model was not trained on this derivative. See [Data Quality integration](data_quality_integration.md) for source paths, additive contract, counts and verification limits.

Latest assessment update: the final button is **Predict repayment difficulties**. The result card now shows **Repayment difficulties predicted: Yes/No** and computed individual influences, with no numerical prediction details or metadata. Existing numeric API fields are preserved; explanations are additive and failure-safe. See [individual explanations](individual_explanations.md) for method/reference, limitations, contracts and checks. Earlier score-card descriptions below are historical.


Stage 8 update: configurable Cognito authentication is prepared without deployment. The local demo remains explicitly unauthenticated on loopback. Public `/health` now reports only API availability; use protected `/model-info` for readiness. See [authentication setup](authentication.md) for configuration, production guards and verification limits.


The local FastAPI backend is implemented and verified. Its default development mode is **unauthenticated**; optional Cognito mode is described in `authentication.md`. Run it on `127.0.0.1` only; CORS is a browser-origin rule, not authentication or access control. No AWS resource or deployment is included; Stage 6 verification below is historical.

## Exact commands from the project root

```sh
cd /Users/shahadalzarooni/Desktop/LoanWise
.venv/bin/python loanwise-backend/scripts/build_api_reports.py
.venv/bin/python loanwise-backend/scripts/run_api.py
```

The first command separately builds `reports/api/dashboard.json` and `reports/api/data_quality.json` from Stage 2/3 aggregate findings. It fingerprints the source once for provenance but does not clean data, evaluate a model, or change splits/models. Those reports already exist after Stage 6; regeneration is necessary only when intentionally updating source report artifacts. The server does not invoke the generator.

The second command starts one Uvicorn worker on **127.0.0.1:8000**. Stop with **Control-C**. No shell activation is required because the commands explicitly use `.venv/bin/python`. The startup script and artifact paths are resolved from their project location, independently of the current working directory.

- API base: `http://127.0.0.1:8000`
- Interactive API documentation: **http://127.0.0.1:8000/docs**
- OpenAPI contract: `http://127.0.0.1:8000/openapi.json`
- Health: `http://127.0.0.1:8000/health`

Dependencies were installed inside `.venv` from stable wheels only: FastAPI **0.165.0**, Uvicorn **0.54.0**, Pydantic **2.14.4**, Starlette **1.10.0**, HTTPX **0.29.0**, and HTTPX2 **2.16.2** with resolved dependencies. The installed Starlette uses HTTPX2 for TestClient; HTTPX is also available for HTTP tooling. All pre-existing package versions were preserved. `requirements.txt` now pins the complete resolved environment. Standard-library `unittest` supplies the test runner; no pytest dependency was necessary.

## Endpoints

| Route | Behavior |
| --- | --- |
| `GET /health` | Minimal public API liveness: `api.available` only. Protected `/model-info` reports model readiness. |
| `GET /model-info` | Frozen model name/content-based version, threshold, selected features, target definition, model-card limitations, provisional threshold and uncalibrated-score status. Can describe the frozen model even when its binary is unavailable. Missing essential documentation gives HTTP 503. |
| `GET /feature-schema` | Unmodified authoritative schema plus explicit HTTP input policy. OpenAPI also exposes the generated 20-field request contract. Missing schema gives HTTP 503. |
| `GET /model-performance` | Saved validation comparisons/threshold grid under `validation`, and saved final test metrics/dummy reference under `final_test`. No metric is recomputed by requests; partitions and populations are explicitly separated. |
| `GET /data-quality` | Cached, provenance-labelled Stage 2/3 aggregates: missingness/types, ID and full-row duplicate findings separately, constant/empty columns, cleaning counts and saved partition denominators. |
| `GET /dashboard` | Cached historical dataset counts and target distribution. Every statistic specifies population, denominator, unit and definition. These are historical labelled-source summaries, not live applicant/portfolio monitoring. |
| `POST /predict` | Accepts original selected predictor keys; calls the frozen complete pipeline once and returns model score, threshold, review flag, model/schema version and uncalibrated interpretation. |

Missing/unreadable/incompatible report artifacts return **HTTP 503 `REPORT_UNAVAILABLE`**, never invented data or dummy metrics. Their absence does not imply that the API process or model itself is unavailable. Fix configured files and restart to refresh the startup cache.

## Input contract and honest unit limits

- Required: `NAME_CONTRACT_TYPE`, `AMT_INCOME_TOTAL`, `AMT_CREDIT`; each must be non-null.
- The other 17 original fields are optional and may be omitted or null. The API passes missingness to the saved pipeline, without inserting applicant answers or filling medians itself.
- Numeric inputs must be finite JSON numbers; booleans, numeric strings, `NaN` and infinities are rejected. Valid **zero** values are preserved. No unverified positive-only ranges, clipping or outlier limits were added.
- Binary flags must be integer **0 or 1**, not booleans or strings.
- Category labels must exactly match each field's `allowed_categories` catalog. This HTTP boundary is deliberately narrower than the saved pipeline's defensive unseen-category handling; the unchanged original schema's unseen-category policy still describes what preprocessing can safely transform internally. No category meanings are invented, and original `XNA` remains a catalogued label where documented.
- Only the original selected predictor keys are accepted. Extra fields, including `TARGET`, `SK_ID_CURR`, derived sentinel indicators, unit wrappers and guessed feature names, return HTTP 422.
- Values must use the original units described by each schema field. JSON types and category membership can be checked mechanically; the API **cannot prove which currency or time period a bare number represents**. Original monetary currency/periods, car-age units, certain event definitions and employer codes remain unverified. The API neither converts them nor guesses AED/month/year semantics. Unit-suffixed strings are rejected rather than interpreted. This is a local research contract, not a ready public lending questionnaire.
- Valid negative relative-day values and zero are preserved. The saved pipeline alone converts the exact employment sentinel and performs missingness handling, scaling and encoding, once.

Invalid requests return helpful HTTP **422 `INPUT_VALIDATION_ERROR`**, with field locations/messages/types. Submitted values and parser input bodies are omitted from errors. No submitted financial details are logged; Uvicorn access logging is disabled by the provided launcher.

## Demonstration inputs and request

`loanwise-backend/examples/demonstration_input.json` is **synthetic demonstration data**, not a copied applicant record. Its arbitrary original-scale numbers are not claims about a particular country, currency, annual income, payment period or a person's risk.

With the server running, use another terminal from the project root:

```sh
curl --silent --show-error http://127.0.0.1:8000/health
curl --silent --show-error \
  --header 'Content-Type: application/json' \
  --data-binary @loanwise-backend/examples/demonstration_input.json \
  http://127.0.0.1:8000/predict
```

The verified synthetic example returned `model_score` approximately **0.6167504675**, `threshold: 0.5`, `review_flag: true`, `score_kind: uncalibrated_model_score`, and model version **random_forest-1.0.0-b17ce199cb16**. A review flag supports human review only; it is not a calibrated probability or an automatic lending decision. No invented feature explanations are produced. Last-bit floating-point differences can occur from parallel forest summation; parity tests use 1e−12 tolerance.

## Artifact loading and configuration

The application deserializes the trusted saved pipeline **once per startup**, after checking its frozen file checksum, feature/schema contract, preprocessing hash and core package versions. Requests never call `fit`, load an applicant dataset, reload the model, or write model/split files. Only the full saved pipeline receives the original fields: the API does not independently pre-transform them.

The model version combines frozen `selection_version` with the artifact SHA-256 prefix, so it identifies the saved content without retraining or modifying metadata. The frozen threshold remains **0.5**. A missing, corrupt or incompatible model keeps minimal `/health` available and `/model-info` reports unavailable; a valid prediction request then returns **HTTP 503 `MODEL_UNAVAILABLE`**. There is no dummy prediction fallback. Invalid inputs still fail normal input validation.

Optional environment variables (absolute paths or project-root-relative paths):

| Variable | Default |
| --- | --- |
| `LOANWISE_MODEL_PATH` | `models/random_forest.joblib` |
| `LOANWISE_SELECTION_PATH` | `models/final_selection.json` |
| `LOANWISE_SCHEMA_PATH` | `docs/feature_schema.json` |
| `LOANWISE_MODEL_CARD_PATH` | `docs/model_card.md` |
| `LOANWISE_METADATA_PATH` | `models/model_metadata.json` |
| `LOANWISE_REPORTS_DIR` | `reports` |
| `LOANWISE_FRONTEND_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` |
| `LOANWISE_API_PORT` | `8000` |

Path changes permit relocating the **same trusted frozen artifacts**, not replacing the model with unverified content. Local mode restricts CORS to loopback origins; Cognito production configuration requires explicit HTTPS origins. The launcher fixes the host to `127.0.0.1` and disables proxy-header trust. No credentials or authentication tokens are needed or claimed locally. Restart after changing configuration/artifacts; there is no request-time refresh/training/promotion route.

## Verification performed

```sh
MPLCONFIGDIR=/private/tmp/loanwise-matplotlib \
  .venv/bin/python -m unittest discover -s loanwise-backend/tests -v
.venv/bin/python loanwise-backend/scripts/verify_local_api.py
.venv/bin/python -m pip --isolated --disable-pip-version-check --no-cache-dir check
```

- **32 tests passed**: 18 API tests plus all 14 existing preparation/modeling/metric tests. Existing model tests use synthetic inputs and saved reports; no final holdout was evaluated again.
- Actual API scores match direct saved-pipeline use; review flags match `score >= 0.5`; model version matches `/model-info`.
- Verified zero values, optional omitted/null inputs, missingness through the saved pipeline, exact-once preprocessing, strict category/type/name validation, malformed JSON and finite-number checks, and redacted validation errors.
- Verified one model load per lifespan, no request-time CSV read/model reload/fitting, missing/corrupt-model 503 states, missing-report 503 states without fallback, original schema/OpenAPI equality, saved performance-artifact parity, explicit aggregate denominators, local CORS and working-directory-independent model paths.
- Started a real Uvicorn server on **127.0.0.1:8000**. `/health`, `/docs`, `/openapi.json`, `/model-info`, `/feature-schema`, `/model-performance`, `/data-quality` and `/dashboard` returned HTTP 200. One clearly labelled synthetic `/predict` returned HTTP 200. Recorded in ignored `reports/local_api_verification.json`.
- The verification helper stopped its own server afterward. Use the normal startup command above for an ongoing development session.
- `pip check` found no broken requirements. Original package versions, raw CSV, saved splits, preparation artifacts, frozen model binaries/selection/metadata, schema and historical metrics were preserved. No model evaluation/tuning, frontend, authentication or infrastructure work was performed.

Implementation uses FastAPI lifespan startup and schema-derived Pydantic validation; see [FastAPI lifespan guidance](https://fastapi.tiangolo.com/advanced/events/) and [Pydantic strict validation](https://pydantic.dev/docs/validation/latest/concepts/strict_mode/).
