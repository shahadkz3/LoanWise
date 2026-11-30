# LoanWise implementation plan

Current scope: **local university showcase only; all further cloud/deployment work is stopped.** Infrastructure remains optional preserved future work. Use [showcase_guide.md](showcase_guide.md) and README for the main workflow; no AWS credentials, Cognito sign-in, Docker or paid services are needed. Earlier cloud-next-step proposals below are historical and do not authorize work.

Status: Stages 1–7 include the local backend and frontend. Frontend TypeScript/build and real API/rendering/HTTP checks passed; browser visual/interaction verification remains pending. Later stages are a plan, not authorization to execute them now.

The local source checkpoint includes readability polish and responsive CSS review at 390px, 768px and 1440px. Screenshot-reviewed responsive layout and actual browser interaction remain pending, separately from automated checks. See `docs/checkpoint.md` for the evidence summary and deliberately excluded private artifacts.

## 1. Workspace and architecture — complete

- Inspect existing workspace and preserve `.venv`, root `requirements.txt`, `.vscode/settings.json`, `.gitignore`, and `data/raw/application_train.csv`.
- Reserve `loanwise-infra/`, `loanwise-backend/`, and `loanwise-frontend/` without scaffolding.
- Write architecture, ordered plan, and root `AGENTS.md` instructions.
- Gate: confirm required directories/documents exist and protected files have unchanged checksums. Do not implement features, install packages, train, provision, or deploy.

## 2. Data inspection — complete

Implemented `loanwise-backend/scripts/inspect_data.py` and generated all four requested reports under ignored `reports/`. Shape matches 307,511 × 122; identifiers are complete/unique and no full-row duplicates were found. Independent CSV checks verified shape, all missing counts, target distribution, duplicates, sentinel count, text frequencies, and category totals. Raw CSV and existing environment/settings/requirements checksums remained unchanged. Source data dictionary verification remains open; no semantic definitions or cleaning rules were invented.

- Confirm source provenance/data dictionary and fingerprint the original CSV. Read it without rewriting it.
- Measure shape against expected 307,511 rows and 122 columns. Verify `TARGET`, its values/distribution, identifier uniqueness, duplicate records, types, missingness, and suspicious/sentinel values.
- Produce reproducible inspection and aggregate quality reports with source hash and generation metadata; avoid exposing raw applicant records.
- Gate: explain discrepancies explicitly. No cleaning or modelling hidden inside inspection; agree separate output locations and ignore rules before creating reports.

## 3. Preparation and feature contract — implemented

Implemented reusable schema normalization, deterministic stratified 70/15/15 splitting with random_state=42, and training-only numerical/categorical sklearn preprocessing. The 20-original-feature contract, reasons for all 122 columns, sensitive/proxy decisions, and uncertain definitions are in the feature documents. Raw input is retained unchanged; memberships and preprocessing-only artifact are ignored local outputs. Verification and measured counts are in `reports/data_preparation.md`; no classifier or predictive evaluation is included. Source dictionary authenticity, certain units/codes, and operational suitability remain open.

- Define eligible application-time predictors. Exclude `SK_ID_CURR` and `TARGET`; investigate leakage proxies and duplicate/related records.
- Choose reproducible train/validation/test partitions, stratifying only if independence assumptions hold. Preserve split identifiers separately from predictors.
- Define schema, category handling, missingness, units, and rules for invalid inputs. Decide whether the eventual form uses a reduced feature set.
- Implement reusable preprocessing in a pipeline; fit only on training partitions/folds. Save derived outputs separately from raw data.
- Gate: verify split disjointness, schema behavior, and that validation/test data never influence learned transformations.

## 4. Local modelling and validation — complete

- Implemented `loanwise-backend/scripts/train_models.py` and reusable loading/scoring/training modules. Used saved memberships and the unchanged 20-feature schema; no splits recreated.
- Fitted complete training-only preprocessing/classifier pipelines for DummyClassifier(prior), balanced Logistic Regression, and an 80-tree, depth-12, two-worker balanced-subsample Random Forest. No oversampling or cross-validation/hyperparameter search was run in this stage.
- Compared actual validation average precision, ROC-AUC, precision/recall/F1, confusion matrices, and review volume at 0.5 first and five fixed alternatives. Random Forest has the highest candidate validation AP (0.150952); 0.5 maximizes its validation F1 among the declared grid values. This is a provisional research criterion, not agreed business costs/capacity or a production decision.
- Saved complete pipelines/metadata in ignored `models/`, aggregate CSV/Markdown reports, and validation charts in ignored `reports/`. No convergence warnings were captured. Preparation tests still pass; saved probabilities/predictions reload consistently.
- Stop here: reserved test membership was not opened and no test evaluation occurred. Calibration, subgroup assessment, uncertainty estimates, operational suitability, and final test results remain unverified.

## 5. Final test evaluation and model documentation — complete locally

- Before test access, froze the saved Random Forest and threshold 0.5 in `models/final_selection.json`, with unchanged schema/preprocessing, artifact hashes, and validation-only selection reasons. No refitting, tuning, recalibration or reselection occurred.
- Implemented `loanwise-backend/scripts/evaluate_final_model.py` for frozen-artifact scoring only. Existing test membership was reused: 46,127 cases. Actual test AP is 0.143699 and ROC-AUC 0.655572. Reports contain precision/recall/F1, explicit confusion counts, review volume, validation comparison, and training-prior dummy reference.
- Created aggregate final test reports/JSON/charts and `docs/model_card.md`; independently verified metrics against predictions and preserved raw/model/source/schema/membership/freeze files. All 14 tests passed, including existing preparation/training checks.
- Local artifacts remain ignored and unpublished. No calibration, fairness, uncertainty intervals, temporal validation or external-country validation is claimed. The holdout has now been observed and must not become a tuning signal. No cloud artifact release or API/frontend work is authorized here.

## 6. Local backend — complete

Implemented all seven requested routes, schema-derived strict validation, startup-only frozen-pipeline loading, safe missing-artifact states, configured local CORS and offline aggregate generation. Pinned compatible API/test dependencies while preserving every existing installed version. All 32 tests passed; real loopback HTTP checks and a synthetic prediction passed, and the verification server was stopped. See `docs/local_backend.md` for exact commands/contracts and `reports/local_api_verification.json` for the live check. Authentication is explicitly not implemented. Raw/model/split/schema/metric artifacts remain preserved; no model reevaluation or tuning occurred.

- Finalize endpoint/error contracts for health, dashboard, data quality, model information, model performance, and prediction.
- Add FastAPI and required runtime/test dependencies only when this stage is authorized; preserve reproducible pins and check Python 3.14 compatibility first.
- Build report/artifact loaders and validated inference using shared modules/schema. No request-time fitting or dataset-wide scans.
- Return explicit analysis/model-unavailable states and HTTP 503 `MODEL_UNAVAILABLE` for prediction without a usable model. Reject invalid/extra features and identifier inputs.
- Gate: meaningful tests for validation, missing/incompatible artifacts, preprocessing/inference parity, real report provenance, and honest unavailable states. Distinguish liveness from readiness.

## 7. Local frontend — implemented; browser QA pending

Implemented five connected React/TypeScript/Vite pages in `loanwise-frontend/`, with a navy/white/teal responsive design, exact API integration, 20-field schema form, original units/uncertainty, synthetic demo loading, zero/null-safe payloads, honest result/error states and no browser storage. Retained stable pinned dependencies and package-lock.json. Actual saved test-chart image is version-gated and byte-verified; no curve was reconstructed from summary metrics. TypeScript, production build, all five actual-API React server renders/page-refresh URLs, synthetic prediction, validation error and CORS checks passed. No browser-control tool was available, so desktop/narrow-screen visuals and real browser keyboard/interaction checks remain pending. See `docs/local_frontend.md` for exact startup and verification steps. Backend/model/data artifacts were preserved; no authentication or deployment.

- Set up React + TypeScript + Vite and stable Node.js dependencies only when authorized. Keep backend and frontend dependencies separate.
- Implement navy/white/teal responsive layouts for Dashboard, Data Quality, Applicant Assessment, Model Performance, and About the Project.
- Connect real backend contracts. Include accessible forms, keyboard navigation, loading, error, and empty states; derive fields from the agreed feature schema.
- Gate: verify real API integration, form errors, small-screen layouts, and no fabricated metrics/predictions or automatic approval/rejection language.

## 8. Authentication — prepared locally; AWS sign-in unverified

Implemented Cognito-only CloudFormation preparation, backend access-token verification/JWKS cache, frontend OIDC PKCE lifecycle and production bypass guards. Local demo remains loopback-only. See `authentication.md` for configuration and actual checks; no AWS resources were created.

- Implement token-verification boundaries and tests for issuer, signature, expiry, intended client/audience, token use, scopes, and key rotation.
- Implement the sign-in UI with authorization code + PKCE and a public client without a secret. Integrate actual Cognito resources when infrastructure is ready.
- Define protected routes and exact local/deployed allowed origins/callbacks. Keep any local development bypass explicit and impossible in deployed configuration.
- Gate: invalid/missing tokens are rejected on protected routes; never log tokens or applicant payloads. Complete end-to-end Cognito verification after Stage 9 and before exposure to users.

## 9. Infrastructure and build preparation

- Resolve AWS account/Region, data permissions/residency, budget, runtime/architecture, source integration, and retention choices. Reconfirm that no customer VPC is required.
- Write scoped IAM and CloudFormation for bootstrap/storage, ECR, Lambda container, HTTP API, Cognito, private S3/CloudFront OAC delivery, and CloudWatch monitoring.
- Write CodeBuild configuration for checks, target-Linux container builds, ECR push, and frontend build; document separate reviewed deployment steps. Do not include local training in prediction/build requests.
- Check dependency compatibility in the target Linux image; do not copy the Mac `.venv`. Document parameters, credentials, artifact promotion, initial deployment ordering, costs, rollback, and cleanup.
- Gate: template/build validation, scoped-role review, no secrets/public data, versioned artifacts/images, and documented change set. Writing infrastructure does not authorize creating AWS resources.

## 10. Deployment and final verification — separate authorization required

- Only after explicit authorization, review the concrete change set and deploy to the agreed development account. Bootstrap ECR before image publication and Lambda creation.
- Verify HTTPS frontend delivery, private buckets, restricted invocation, authentication/CORS, real API responses, unavailable states, and artifact version consistency.
- Check invalid-input behavior, known-pipeline prediction parity, responsive/accessibility behavior, cold/warm latency, memory, errors, throttles, alarms, and safe logging.
- Confirm raw-data checksum remains unchanged. Document actual verification outcomes, remaining limitations, rollback rehearsal, and cleanup/retained-resource costs.
- Gate: demonstrate reproducible results and review-support wording. Never describe planned or unrun checks as passed.

## Current stop point

Stop after Stage 8 authentication preparation. Real AWS sign-in/deployment and browser/screenshot review remain unverified. Do not deploy, push, retrain, tune, recalibrate, reevaluate models, recreate splits or change the frozen model/features/threshold. The final holdout must not become a tuning signal.

## Separate cleaned_v1 validation checkpoint

The modified-data derivative has a separately authorized, inactive training/validation version under `models/cleaned_v1/` and `reports/cleaned_v1/`; see [cleaned_v1 training](cleaned_v1_training.md). Existing memberships, 20 predictors, classifier settings and threshold 0.50 are reused. No threshold/hyperparameter search or test evaluation is part of this stage. The old test set is already observed and must not be called a fresh holdout. A later explicitly authorized evaluation must first freeze the candidate/checksum and retain this limitation. API activation and explanation compatibility remain separate future work; the original benchmark continues serving the website.

## Local cleaned_v1 activation checkpoint

The cleaned_v1 RF was frozen and evaluated on the previously used test partition, then separately authorized for local activation. The local API now loads its matching prediction/explanation/report bundle via an explicit manifest; frontend displays saved cleaned_v1 results and labelled populations. Original artifacts and explicit rollback remain. Read [local activation](local_activation.md). Stop after live local verification; further training, deployment, cloud packaging or activation changes require a later request.
