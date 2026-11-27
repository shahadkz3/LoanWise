# LoanWise project instructions

## Purpose and current scope

LoanWise — Loan Repayment Risk Prediction is a university project supporting lending review. Explain risk as support for human review, never automatic approval or rejection. Follow the user's current authorized stage; a documented future plan is not permission to implement it.

Stages 1–7 cover architecture, data/model workflows, final evaluation, the local FastAPI backend and the local React/TypeScript/Vite frontend. See `docs/local_backend.md` and `docs/local_frontend.md` for commands, contracts and verification limits. Python workflows remain under `loanwise-backend/`, and Node tooling under `loanwise-frontend/` with its retained package lock. Reports, raw data, memberships and model binaries remain ignored. Stop after Stage 7. Do not retrain/tune/recalibrate, reevaluate models, recreate splits, change features/thresholds, add authentication/AWS infrastructure, or deploy unless later requested.

Read `docs/architecture.md` and `docs/implementation_plan.md` before implementation. Keep those documents aligned with actual decisions; distinguish proposals, measured facts, and completed work.

Before later modelling, also read `docs/feature_selection.md`, `docs/feature_schema.json`, `docs/cleaning_log.md`, and the preparation report. The current contract has 20 original predictors with explicit reasons and unverified details. Preserve literal unknown codes until verified; only the exact employment sentinel is replaced with missing plus a retained indicator. Do not silently reinterpret dataset currency/periods or opaque categories. Recreate/clone fresh preprocessing inside training folds; the saved Stage 3 fitted preprocessor is not a predictive model.

Stage 4 pipelines combine fresh training-only preprocessing with DummyClassifier(prior), balanced Logistic Regression, or resource-limited balanced-subsample Random Forest. Read `reports/model_validation.md` and ignored `models/model_metadata.json` for measured results/settings/provenance. The research recommendation uses validation average precision; any grid/F1 threshold is provisional, not business-optimal. Scores are uncalibrated. Test membership is not opened by the training workflow. Never substitute test metrics for validation metrics or treat a local model file as a deployed service.

Stage 5 froze the saved Random Forest, threshold 0.5, and unchanged features/preprocessing in `models/final_selection.json` before test access. Read `reports/final_test_evaluation.md`, `reports/final_test_metrics.json`, and `docs/model_card.md`. Test results are now observed: do not use this holdout for further selection or claim it remains untouched. The evaluation entry point only scores the frozen artifact. Frozen artifact SHA-256 is the authoritative identity check; in-memory forest hashes vary across reloads, so compare fitted state within the same loaded object and verify reload prediction parity. Do not rewrite the original freeze or historical Stage 4 metadata to conceal results or change the selection rationale.

Stage 6 is local and explicitly unauthenticated. Use `run_api.py`, which binds only 127.0.0.1. Load one trusted checksum-verified frozen pipeline at startup; requests must never fit/reload it or read the raw CSV. Use `build_api_reports.py` separately for cached Stage 2/3 aggregate reports. Never fabricate missing model/report fallback data. Keep API units in their original documented scale, preserve valid zeros, pass optional missing fields to the saved pipeline, and reject unknown keys, invalid types and categories outside the documented HTTP catalog. The HTTP category whitelist is narrower than the pipeline's defensive unseen-category support; the frozen schema/preprocessing remain unchanged. Return uncalibrated scores and review flags, not calibrated probabilities or invented feature explanations. Do not log applicant financial details or echo submitted values in errors. Authentication and any public exposure remain future work.

Stage 7 frontend has Dashboard, Data Quality, Applicant Assessment, Model Performance and About routes. Use actual API responses, configurable VITE_API_BASE_URL, schema-derived inputs and original units. Optional blanks become null and valid zeros remain zero; do not persist financial inputs/results in browser storage or URLs. Demo values must remain clearly synthetic. Saved chart images must match their provenance/model version; never reconstruct curves from summary metrics. Keep historical dataset populations, original/prepared findings and validation/test results distinct. No fake login or authentication claim. Current functional evidence is TypeScript/build, actual-API React server rendering and HTTP/CORS checks; desktop/narrow-screen visual and browser-interaction verification is explicitly pending because no browser-control tool was available.

## Workspace boundaries

- `loanwise-infra/`: future CloudFormation, scoped IAM, build configuration, parameters, and deployment documentation.
- `loanwise-backend/`: existing local FastAPI API and offline data/model modules; preserve frozen artifacts and contracts.
- `loanwise-frontend/`: local React + TypeScript + Vite UI, locked Node dependencies and integration checks.
- Keep `.venv`, root `requirements.txt`, VS Code settings, and `.gitignore` in place. Preserve existing content when updating configuration.
- Use `/Users/shahadalzarooni/Desktop/LoanWise/.venv/bin/python` for local Python work. Do not replace system Python or install libraries globally. Check compatibility before authorized dependency changes; do not build packages from source without explicit authorization.
- Root dependency pins currently describe Python 3.14.6 on macOS arm64. Validate target Linux compatibility separately before container deployment. Never copy `.venv` into containers.

## Data and model integrity

- Preserve `data/raw/application_train.csv` unchanged. Expected Home Credit shape is 307,511 rows and 122 columns; measure later and report any mismatch honestly.
- `TARGET=1` means repayment difficulties under the original dataset definition; `0` means otherwise. Consult original feature definitions rather than inventing meanings.
- `SK_ID_CURR` is traceability metadata only, never a predictor. `TARGET` is the label, never an input feature.
- Store derived data, reports, and artifacts separately. Agree ignore rules before producing them; never commit raw/applicant-level data or expose it in frontend assets/logs.
- Split before fitting learned preprocessing. Fit imputation, encoding, scaling, feature selection, and resampling only on training folds; keep final test data untouched until evaluation. Check duplicates/related records and availability-at-application leakage.
- Keep training an explicit local workflow, separate from inference requests. Never train, refit, or silently promote a model in a prediction endpoint.
- Share a versioned feature schema and save preprocessing plus estimator as one pipeline with provenance, metrics, split definition, and package versions. Only load trusted serialized artifacts with verified version/integrity.
- Never fabricate predictions, metrics, analyses, or validation results. Missing reports/models require honest unavailable states; prediction without a usable model returns HTTP 503 `MODEL_UNAVAILABLE`.
- Choose models, calibration, risk thresholds, and feature subsets using measured evidence. Document evaluation context and limitations; avoid unsupported claims about operational lending suitability.

## Backend and frontend

- Plan FastAPI authentication/token verification, aggregate dashboard, data-quality, model-info/performance, and validated prediction endpoints. Serve precomputed reports; do not scan the full dataset for each request.
- Validate inputs against the shared feature contract. Reject identifiers/target and unknown fields; never invent applicant defaults to satisfy a model.
- Use real backend results in the React/TypeScript/Vite pages: Dashboard, Data Quality, Applicant Assessment, Model Performance, About, and Sign-in when authentication is implemented.
- Use navy, white, and teal; responsive layouts, accessible forms, keyboard support, and clear loading/error/empty states. Label results as support for review.
- Add meaningful tests for leakage boundaries, schema validation, saved-pipeline parity, unavailable states, authentication, and integration when the relevant functionality is authorized. Do not add tests that merely duplicate implementation details.

## Cloud and security defaults

- No customer-managed VPC initially: there is no private-network resource requirement. Do not add networking, databases, AI agents, knowledge bases, or vector services without a concrete requirement.
- Future cloud scope: scoped deployment IAM, private S3 buckets for data/artifacts/frontend assets, ECR, a Lambda container API/inference service, API Gateway, Cognito, CloudFront, CloudWatch, and CodeBuild via CloudFormation.
- Separate build/deployment, CloudFormation execution, artifact publishing, and Lambda runtime permissions. Restrict trust and role passing. Runtime should not need the raw training dataset.
- Default to private encrypted storage, versioned artifacts, CloudFront OAC, immutable image releases, and explicitly configured CORS. No secrets in source/frontend bundles and no tokens or applicant payloads in logs.
- Implement Cognito access-token verification and protected routes before exposing a deployed app. Use a public SPA client with PKCE; no deployed authentication bypass.
- Resolve account/Region, budget, dataset upload permission, target Linux runtime compatibility, retention, and rollback before deployment. Infrastructure documentation alone does not authorize AWS changes.

## Reporting

Explain changes simply, report what was actually verified, and stop at the requested stage. Record unresolved choices with recommended defaults without presenting them as implemented decisions.
