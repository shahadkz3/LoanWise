# LoanWise architecture

Current scope: **local university showcase only; all further cloud/deployment work is stopped.** Infrastructure remains optional preserved future work. Use [showcase_guide.md](showcase_guide.md) and README for the main workflow; no AWS credentials, Cognito sign-in, Docker or paid services are needed. Earlier cloud-next-step proposals below are historical and do not authorize work.

Status: Stages 1–7 include the local FastAPI backend and React/TypeScript/Vite frontend, 27 November 2026. See `docs/local_backend.md` and `docs/local_frontend.md` for exact commands/contracts. Frontend type/build and actual API/rendering/HTTP checks passed; desktop/narrow-screen browser visuals/interactions remain pending. Frozen data/model artifacts remain unchanged. Local demo services remain loopback-only and explicitly unauthenticated. Stage 8 prepares optional Cognito integration and its CloudFormation template without deployment; see `authentication.md`. Real Cognito/browser verification remains pending.

## Purpose and dataset

LoanWise supports a lending company's review of applicants likely to experience repayment difficulties. Its outputs support human review, rather than automatic loan approval or rejection.

The project identifies the source as Home Credit Default Risk, stored at `data/raw/application_train.csv`. Stage 2 measured **307,511 rows and 122 columns**, matching the expected shape. Original source documentation has not yet been independently verified. `TARGET=1` means repayment difficulties under the original dataset definition; `TARGET=0` means otherwise. Preserve this wording and consult the source data dictionary before interpreting particular features or outcomes. Do not equate the target with every possible definition of default.

`SK_ID_CURR` is an identifier for traceability only. Exclude both it and `TARGET` from model inputs. Preserve the source CSV byte for byte. Store future derived data separately, without committing raw or applicant-level data to source control or placing it in public frontend assets.

## Workspace and ownership

| Location | Responsibility |
| --- | --- |
| `loanwise-infra/` | Future CloudFormation templates, scoped deployment roles, build configuration, parameter examples, and deployment/runbook documentation. |
| `loanwise-backend/` | Implemented local FastAPI service, data/model modules, schema-derived validation, startup artifact loading and meaningful tests. Training remains a separate offline command. |
| `loanwise-frontend/` | Local five-page React/TypeScript/Vite workspace, schema-driven assessment, API client, retained npm lockfile and live integration checks. |
| `docs/` | Architecture, implementation stages, and later decision records. |
| `data/raw/` | Original local dataset; immutable input to future inspection and training. |
| `.venv/`, `requirements.txt` | Existing local Python environment and resolved dependencies. The current pins describe Python 3.14.6 on macOS arm64; Linux container compatibility must be checked separately. |
| `.vscode/settings.json`, `.gitignore` | Existing editor configuration and ignore rules, preserved during Stage 1. |

Reports and prepared memberships/preprocessing artifacts live under ignored `reports/` and `data/processed/`. Stage 4 predictive pipelines and metadata live under ignored `models/`; no cloud publication has occurred. Do not move the root environment or dependency file merely to match the folder layout.

## Connections and workflows

```text
Local, offline workflow
  raw CSV -> inspection + quality reports -> split and preparation
          -> training-set-only fitting and validation -> held-out evaluation
          -> versioned pipeline + feature schema + metrics + provenance
          -> explicit reviewed publication to private S3 (later)

Hosted request workflow (future)
  Browser -> CloudFront -> private frontend S3 origin
  Browser <-> Cognito sign-in
  Browser + access token -> API Gateway -> FastAPI in Lambda container
                                              |-> precomputed reports
                                              |-> saved inference pipeline
  Private artifacts S3 -> version-pinned Lambda artifact loading/cache
  API Gateway + Lambda + build jobs -> CloudWatch

Build/deployment workflow (future)
  Reviewed source -> CodeBuild -> tested Linux image -> ECR
                             -> frontend build -> frontend S3
  CloudFormation + scoped deployment roles -> configured AWS resources
```

The browser receives aggregate results and an individual submitted assessment, never the training CSV or model file. No prediction request trains a model, refits preprocessing, scans the full source dataset, or performs an implicit model promotion. Initially, all workflows run locally; cloud publication is a later explicit action.

## Backend and model responsibilities

Plan separate modules for inspection, preparation, training, evaluation, inference, report loading, API routes, configuration, and authentication. Keep the reusable data/model modules independent of HTTP request handling. FastAPI should run locally with an ASGI server; a Lambda-compatible ASGI adapter and runtime integration are needed for the future container deployment. Neither is installed in Stage 1.

Use the versioned `docs/feature_schema.json` for preparation and later inference/form contracts. Stage 3 selects 20 original application-time predictors; `docs/feature_selection.md` explains every original column decision and sensitive/proxy assessments, and `docs/cleaning_log.md` records corrections and source uncertainty. Currency/periods, some historical-event definitions, and opaque organization categories still need verification before form design. The frontend must not invent answers or unit conversions. A changed feature set requires a matching trained model or an explicit, evaluated missing-input strategy.

Save preprocessing and the estimator together as a pipeline. Split before fitting imputers, encoders, scalers, feature selection, or resampling; fit these only on training folds. Keep a final test set untouched until the evaluation stage. Detect duplicates or related records before choosing a split and avoid placing related applicants in different partitions. Keep identifiers out of predictors, check candidate fields for availability at application time, and investigate leakage proxies.

A model bundle should include its pipeline, schema version, model version, training-code revision, source fingerprint, split seed/definition, package versions, feature list, evaluation provenance, and any chosen threshold. Load only trusted artifacts: pickle/joblib files can execute code. Pin deployed artifacts to an immutable version and verify integrity. Do not load arbitrary user-supplied artifact paths.

Implemented endpoint contracts (all application endpoints require an access token in Cognito mode; hosted deployment remains future work):

| Endpoint | Responsibility and absent-data behavior |
| --- | --- |
| `GET /health` | Minimal service liveness; does not imply model readiness. |
| `GET /feature-schema` | Unchanged authoritative feature schema plus explicit HTTP validation policy; no guessed unit conversions. |
| `GET /dashboard` | Aggregated, precomputed dataset summaries; explicit analysis-unavailable status until generated. |
| `GET /data-quality` | Real inspection results and source/report provenance; explicit unavailable status if missing. |
| `GET /model-info` | Model readiness, version, feature contract, training provenance, and limitations; `status: unavailable` if no model exists. |
| `GET /model-performance` | Saved evaluation results with split/sample definitions; explicit unavailable status until evaluated. |
| `POST /predict` | Validate fields/types/ranges/categories, reject unknown features and identifiers, apply saved pipeline only, return model/schema version and review-support output. Return HTTP 503 with code `MODEL_UNAVAILABLE` when no usable model exists. |

Use a consistent response/error shape with availability status, reason, and provenance where appropriate. Invalid prediction inputs should produce validation errors. Missing or incompatible artifacts must fail clearly, never trigger dummy probabilities or fallback fabricated metrics. Only describe a score as a calibrated probability if calibration has been evaluated. Any risk bands or thresholds need an evaluated, documented rationale.

Stage 6 loads the frozen Random Forest once at application startup and calls its complete pipeline once per prediction. Standalone `build_api_reports.py` produces provenance-labelled historical dataset/data-quality JSON from saved Stage 2/3 aggregate artifacts; request handlers cache these and saved model metrics. Local CORS allows explicit localhost:5173/127.0.0.1:5173 origins, while the provided server binds only 127.0.0.1. The default local mode is not authenticated; Cognito mode protects application endpoints, with production bypass disabled. HTTP inputs use the catalogued categories and strict finite numeric types; the saved pipeline's broader unseen-category protection remains unchanged internally. Bare numerical units cannot be semantically verified, so unresolved original units remain explicitly unverified.

## Frontend responsibilities

Use React + TypeScript + Vite with a professional navy, white, and teal visual style, responsive layouts, keyboard access, labelled forms, useful validation messages, sufficient contrast, and loading/error/empty states.

- **Dashboard:** real aggregate summaries and dataset context.
- **Data Quality:** real completeness, validity, and inspection findings.
- **Applicant Assessment:** schema-driven validated inputs and review-support results, with model readiness and limitations visible.
- **Model Performance:** real evaluation results and their sample/split context; no charts populated with invented values.
- **About the Project:** business purpose, source, target definition, method, limitations, and intended use.
- **Sign-in:** added with authentication, using Cognito rather than custom password storage.

Use honest unavailable states until reports and models exist. Keep all data access through the backend. Do not place tokens, secrets, raw rows, or model files in build-time frontend configuration. Revisit demographic/proxy features and fairness limitations before presenting results as suitable for operational lending.

Stage 7 implements the five non-authentication pages against the existing endpoints. The frontend uses VITE_API_BASE_URL and CORS-approved port 5173; no proxy or backend/model change was needed. Inputs/results stay in component memory, optional blanks become null and zeros are preserved. A labelled synthetic example and a version-matched copy of the actual saved final-test PR image are the only bundled demonstration/evidence assets; no raw applicant data is shipped. Validation and final test evidence remain separate. No fake sign-in exists. Browser visual/interaction QA remains pending; server-rendered components and HTTP checks do not establish visual correctness.

## AWS infrastructure proposal

### VPC decision

**Default: do not create or attach a customer-managed VPC.** No current requirement involves a private database, private network service, fixed egress address, or private-only API. Lambda already runs in AWS-managed networking; attaching a customer VPC is for access to resources in that VPC. Reassess only when such a requirement is documented. Do not provision subnets, NAT gateways, security groups, or VPC endpoints speculatively. See [AWS Lambda VPC documentation](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc.html).

### Components

| Component | Proposed configuration and responsibility |
| --- | --- |
| Deployment IAM roles | Separate deployment caller/build roles, CloudFormation execution role, and Lambda runtime role. Restrict trust relationships, project/environment resource scope, and `iam:PassRole` to named roles/services. Avoid administrator policies; document any unavoidable wildcard action and its justification. Bootstrap permissions separately from application deployment. |
| Private data S3 bucket | Optional later upload of authorized raw/derived data; encryption, public-access block, TLS-only policy, versioning, retention, and least-privilege access. Runtime inference does not need raw-data read access. No upload is authorized in Stage 1. |
| Model/artifact S3 bucket | Private versioned pipeline bundles, schema, reports, and metrics. Runtime role reads only selected published prefixes/versions; publishing is a separate permission. |
| Frontend S3 bucket | Private compiled static assets only. CloudFront accesses the regular S3 origin through Origin Access Control, with a distribution-scoped bucket policy; no public website bucket. See [AWS CloudFront OAC documentation](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html). |
| ECR | Private backend image repository; immutable release tags/digests, scanning, and retention rules. No training dataset baked into images. |
| Lambda container | Initially one stateless FastAPI function for the API and inference. Load a versioned trusted model once per execution environment; use bounded temporary caching. Tune memory, timeout, concurrency, and artifact size after measurement. No training route. |
| API Gateway | HTTP API with explicit CORS allowlist, request limits, structured errors, logging, and Cognito JWT authorizer for protected routes. Restrict Lambda invocation to the intended gateway. See [AWS HTTP API JWT documentation](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-jwt-authorizer.html). |
| Cognito | User pool, public SPA client without a client secret, managed sign-in with authorization code + PKCE, exact callback/logout URLs, and scoped access tokens. Backend verifies signature, issuer, intended client/audience as appropriate, expiry, token use, and scopes; cache signing keys safely and support rotation. No public deployed bypass mode. |
| CloudFront | HTTPS frontend distribution, private S3 origin, deliberate SPA fallback and cache policy, short-lived HTML and immutable hashed assets. Backend requests use a configured API URL; do not cache authenticated results in the CDN. |
| CloudWatch | Structured application/access/build logs with retention, request IDs, latency/error/throttle monitoring and alarms. Log model version and safe operational metadata, not applicant payloads, bearer tokens, or raw dataset rows. |
| CodeBuild | Future build configuration for checks, Linux dependency resolution, container build/test/push to ECR, and frontend build. Separate scoped service roles and permissions; enable privileged container builds only if the selected method requires them. Deployment uses reviewed CloudFormation changes. Training stays local. |

CloudFormation should separate bootstrap/storage and application concerns so ECR exists before publishing the first image and Lambda creation. Document initial deployment, artifact publication, updates, rollback, and cleanup. Retain source data and versioned model artifacts by default; explain ongoing storage costs and deliberate deletion separately.

Container compatibility is an explicit later gate: Lambda images must target a single Linux architecture and implement its runtime API. ECR must be in the function's Region. Do not copy the macOS `.venv` into an image or assume its wheels work on Linux. Use a supported Python 3.14 container/runtime integration if verified at implementation time; otherwise resolve the choice explicitly without silently replacing the working local environment. See [AWS Lambda container requirements](https://docs.aws.amazon.com/lambda/latest/dg/images-create.html).

### Configuration and deployment documentation to add later

Parameterize project/environment, AWS account and Region, resource names, image digest/architecture, artifact bucket/key/version/checksum, schema/model version, Cognito issuer/client/scopes, frontend/API URLs, allowed origins, callback/logout URLs, Lambda limits, log retention, alarm destination, and resource retention policies. Keep secrets out of source control and frontend bundles. Document required tooling, credentials/role assumption, parameter files, costs, change-set review, verification, rollback, and cleanup before any deployment.

## Open choices and recommended defaults

These are recommendations, not completed implementation or permission to deploy.

| Choice still to resolve | Recommended starting point and decision gate |
| --- | --- |
| Network and persistence | No customer VPC and no database. Read versioned report/model files; do not persist applicant submissions initially. Reassess for a concrete audit/history requirement. |
| Data permissions and cloud upload | Keep raw data local until dataset terms, account ownership, and permission to upload are checked. |
| AWS Region, account, costs, and domain | One development environment in a supported Region chosen for residency and service availability. Use generated URLs initially; set budget expectations before deployment. |
| API shape and function count | One HTTP API and one Lambda container initially; split functions only for measured workload or security needs. |
| Model and split | Saved Stage 3 memberships remain fixed. Stage 5 evaluated the exact saved Random Forest at the pre-frozen 0.5 threshold after validation-only selection. Test AP is 0.143699 and ROC-AUC 0.655572; this did not change the selection. No cross-validation, calibration, fairness, temporal/external-country or operational validation is established. Further model selection must not reuse the observed final test as a tuning set. |
| Metrics and decision threshold | Report ROC-AUC, PR-AUC, recall, precision, confusion matrix, and calibration with class prevalence and evaluation context. Choose a threshold on validation evidence and review capacity/costs; never tune it on the test set. |
| Input feature set | Stage 3 contract selects 20 original predictors and excludes identifier, target, external scores, direct age/gender/family attributes, and uncollectable data. Confirm unverified units/codes, proxy necessity, and usability before a public form. |
| Artifact delivery | Immutable S3 release bundle with integrity manifest; Lambda caches the explicitly selected version. Local file loading uses the same bundle contract. |
| Container/runtime architecture | Prefer Linux arm64 if all pinned dependencies and runtime integration are supported; benchmark and verify in the target image before adoption. Existing macOS pins remain preserved. |
| Authentication timing and roles | Local-only development may precede auth; implement Cognito before cloud exposure. Start with authenticated reviewer access; add separate roles only when workflows require them. |
| Frontend package versions and API contract | Select stable compatible releases at the frontend stage; derive TypeScript contracts from the backend schema/OpenAPI where practical. No frontend setup now. |
| Build source integration | Manual reviewed build invocation initially; choose repository provider and restricted federation/trust when available. No long-lived AWS credentials in source. |

No AI agents, knowledge bases, vector services, databases, or additional networking are required by this design. Any later addition needs a written requirement and tradeoff assessment.

## Inactive cleaned-data model version

`loanwise.cleaned_modeling` and `loanwise.cleaned_training` add a separate local workflow for the cleaned derivative, without changing deployed/local API selection. Complete pipelines and measured validation outputs live under `models/cleaned_v1/` and `reports/cleaned_v1/`. Its deterministic boundary preserves the stored employment flag for offline records and supports the existing original-field form via a separate once-only normalization path. Learned preprocessing is training-only; original classifiers/settings, memberships and threshold are reused. No new test evaluation or activation occurred. See [cleaned_v1 training](cleaned_v1_training.md) for integrity controls and the already-observed-test limitation.

## Local cleaned_v1 activation

The subsequently authorized evaluation and activation now select cleaned_v1 locally through `config/active_model.json`. Runtime loads a single checksum-pinned model/schema/preprocessing/report/explanation bundle; original rollback is an explicit alternate config, never fallback. Dashboard populations are separately labelled modified/cleaned; original source findings and benchmark metrics remain historical evidence. Performance uses saved results from the previously used test partition. See [local activation](local_activation.md) for current behavior, provenance, limitations and rollback. No AWS deployment or cloud packaging update occurred.
