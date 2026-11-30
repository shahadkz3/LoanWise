# LoanWise AWS deployment preparation

29 November 2026 update: active cleaned_v1 packaging/source/runtime gaps were fixed and both cleaned_v1/original bundles passed host smoke fixtures. Docker is now installed and the subsequent [local container verification](container_verification.md) passed with the pinned historical Python 3.14.6 ARM64 image. See the current [short readiness report](aws_readiness.md); the historical checks table below records earlier work, not the current test count or cloud execution.

Status: infrastructure files prepared and checked locally, 28 November 2026 (Asia/Dubai). **Nothing has been deployed, uploaded, pushed to ECR/Git, or built in AWS.** Existing Cognito integration and local prototype are preserved. Docker is not installed: Linux container execution and all AWS integration remain unverified. Commands below are a later, separately authorized runbook, not actions performed in this stage.

## Resources and responsibilities

All implementation/support files are under `loanwise-infra/`. Eight numbered templates are independently reviewable. No VPC is required: Lambda needs only public S3 and Cognito/JWKS endpoints, not a private-network dependency. There are no NAT gateways, databases, agents or vector services.

| Template | Resources and purpose | Required inputs/dependencies |
| --- | --- | --- |
| `01-deployment-iam.yaml` | Trusted-operator deployment role; separate CloudFormation execution, CodeBuild and Lambda runtime roles. | A real trusted role ARN, stable project prefix and two chosen globally unique bucket names. Bootstrap with an independently authorized administrator, not the roles being created. |
| `02-storage.yaml` | Private model/report/source-artifact S3 bucket and private frontend S3 bucket. SSE-S3 encryption, versioning, ownership enforcement, public-access blocking. | Same bucket names as IAM. No raw-data bucket or automatic raw-data upload. |
| `03-registry.yaml` | Immutable-tag ECR repository, encryption, image scanning, narrowly scoped Lambda pull policy. | Same project prefix. Must precede image publication and Lambda creation. |
| `04-frontend.yaml` | CloudFront, private S3 OAC, bucket policy restricted to the distribution, SPA function, cache policies and security response headers. | Frontend bucket name and regional REST domain from storage. Outputs HTTPS origin, callback `/auth/callback` and logout `/`. No custom domain is assumed. |
| `05-cognito.yaml` | Existing Cognito user pool, public no-secret client, code flow, managed login v2 and branding. | Actual CloudFront callback/logout outputs and a unique domain prefix. Byte-identical to preserved `templates/cognito.yaml`; deploy **one**, never both copies. |
| `06-build.yaml` | One privileged ARM CodeBuild project and 30-day build logs; no scheduled/webhook build trigger. | Build-role ARN, pinned reviewed source ZIP S3 version, registry URI, reviewed base-image digest, release bundle identity and unique image tag. |
| `07-backend-api.yaml` | arm64 Lambda container, published version + `live` alias, HTTP API, Cognito JWT authorizer, exact CORS, seven explicit routes, 30-day API/function logs. | Runtime role, actual image digest already in ECR, release S3 version/checksum, Cognito outputs and actual frontend origin. |
| `08-monitoring.yaml` | Lambda error/throttle/p95-duration, API 5xx/4xx, explicit HTTP 429 log metric/alarm, CodeBuild failure alarms. | Function/API/build outputs; optional existing same-Region SNS topic. No topic or subscription is assumed or created. |

Parameter examples are under `loanwise-infra/parameters/`. Every example contains placeholders, including optional fields; replace them with reviewed values, or an empty string for no notification topic. Examples are not deploy-ready. Keep the same project prefix and bucket names across dependent stacks. Bucket names use lowercase letters, digits and hyphens (no dots) to avoid virtual-hosted TLS-name ambiguity. Stack output values are passed explicitly rather than hidden cross-stack exports.

## IAM boundaries and wildcard review

- **Deployment role:** trusted only by the explicitly provided operator role; can review/update project-prefixed stacks, pass only this project's CloudFormation execution role, publish source/release/frontend files, push to this one repository, explicitly start the one build project and invalidate CloudFront. No runtime credentials are stored in files or the frontend.
- **CloudFormation execution role:** manages the defined service resources and can pass only the named build/runtime roles to their respective services. It cannot create/update IAM roles or policies; IAM bootstrap/changes remain administrator-owned. Do not use the application execution role to manage template 01.
- **Build role:** trusted by CodeBuild with source-account/project conditions. Reads only source/release prefixes and bucket metadata, pushes only to the backend repository, and writes only project log streams. It cannot deploy stacks, write frontend assets or read raw data.
- **Runtime role:** trusted by Lambda. Reads **versioned objects only** in the artifact bucket's `releases/` prefix and writes project log streams. No S3 writes/listing, raw-data reads, ECR publishing or training privileges.

Some permissions cannot be reduced to a concrete resource ARN before creation. These are explicitly listed rather than using `service:*` allow policies:

| Scope | Reason and remaining restriction |
| --- | --- |
| `ecr:GetAuthorizationToken`, resource `*` | ECR authentication has no repository-level resource scope. Actual image operations are restricted to the one repository. |
| CloudFormation `ValidateTemplate` / `GetTemplateSummary`, resource `*` | Template inspection lacks a concrete stack resource. Other actions are limited to project-prefixed stacks/change sets. |
| Cognito `CreateUserPool` / domain discovery, resource `*` | New pool ID is not yet known / service API resource constraints. Restricted to the chosen Region. Other Cognito operations use account/Region user-pool ARNs. |
| CloudWatch Logs delivery/resource-policy administration, resource `*` | API access-log delivery requires account-level APIs. Restricted to the chosen Region. Ordinary log-group/stream/metric-filter operations use project log-group ARNs. |
| CloudFront create APIs, resource `*` | Distribution/policy/OAC IDs are allocated by the service. Later operations are scoped to the account's relevant resource types and the named SPA function. |
| Generated IDs in API Gateway, Cognito and CloudFront ARNs | Initial bootstrap necessarily uses generated-ID wildcards. This can affect other same-account resources of those types. Record actual IDs after creation and narrow policies before broader production access. This is a documented bootstrap trade-off, not a claim of final per-ID least privilege. |
| Project log-stream suffixes and S3 object prefixes | New log streams and immutable releases/source revisions require dynamic suffixes; they stay inside the named buckets/project log groups. S3 `s3:*` appears only in transport-security **deny** statements. |

IAM action/schema lint is not IAM policy simulation. Review a concrete change set and validate policies against the actual account/SCPs/permission boundaries before deployment. A deployment identity with CloudFormation permissions remains privileged within these scopes. Retain SSO/MFA/federated operator controls; this project does not create AWS users or long-lived access keys.

## Region and dependency decisions

Choose one supported **commercial AWS Region** for regional resources; no account or Region has been selected. ECR and Lambda must be in the same Region. Use the same Region for artifact storage, HTTP API, Cognito, CodeBuild, logs and alarms to simplify provenance and avoid cross-Region transfers. Check CodeBuild `ARM_CONTAINER` availability, Cognito Essentials/managed-login availability, service quotas and residency requirements in the chosen Region. The prepared commercial-domain patterns are not a claim of China/GovCloud support.

CloudFront is global and uses the regional S3 REST origin with signed HTTPS OAC. Its default `cloudfront.net` HTTPS certificate requires no ACM resource or domain ownership. A future custom CloudFront domain requires an ACM certificate in **us-east-1**, even if the workload is elsewhere. A custom API Gateway regional domain would need a certificate in the API Region; neither custom-domain resource is included. SNS notification topics should be in the alarm Region with a policy permitting CloudWatch publication; encrypted topics additionally need suitable KMS permissions. No cross-Region SNS/KMS policy is prepared by default.

### Order that avoids initial circular dependencies

1. Administrator reviews/bootstrap-deploys IAM (01). Choose stable bucket names before doing so.
2. Create storage (02), then registry (03). Neither needs an image, API or frontend build.
3. Create the empty frontend distribution (04). It yields its real HTTPS URL before any assets exist. A temporary S3 error is expected until publication; do not expose it as a working site yet.
4. Create Cognito (05) with that real CloudFront callback/logout origin. No temporary wildcard or fabricated callback is needed. Administrator-created reviewer accounts are a separate later step.
5. Package/check the frozen local release; explicitly upload its versioned bundle and a reviewed allowlisted source ZIP after upload permission is confirmed. Create CodeBuild (06) using those actual object versions and the reviewed base digest. Creating the project does **not** run it.
6. Separately authorize/run the image build, offline container smoke gates and ECR publication. Record the resulting immutable image digest. An empty ECR repository is insufficient for Lambda creation.
7. Create backend/API (07) with that digest, artifact version/checksum, Cognito issuer/client and exact CloudFront origin. All values exist now. The version description binds the image digest and bundle SHA. A unique `ReleaseRevision` must also change for every configuration/release update so CloudFormation replaces/publishes a version and moves the alias. Do not invoke `$LATEST` as a release.
8. Build the frontend with actual API/Cognito/CloudFront outputs, publish assets first then `index.html`, then create monitoring (08). Monitoring depends on existing log groups.
9. Perform real Cognito sign-in, callback, logout, authentication-negative cases, end-to-end inference parity, CORS, cold/warm performance and security review before treating this as a working deployed service.

## Frozen model and release packaging

`prepare_release.py --model-version cleaned_v1` creates a private local tar.gz outside the repository, from **13 exact allowlisted files plus its manifest**: selected active configuration, frozen Random Forest/selection/training metadata, schema/current model card, original-source API aggregates, cleaning reports and matching cleaned_v1 validation/test/evaluation metadata. `--model-version original` explicitly creates a separate original rollback bundle (also 13 files plus manifest); only the selected model is included. No raw/processed applicant data, IDs, individual predictions, environments or credentials are included. Missing files cause an error; nothing is regenerated or retrained.

The internal manifest identifies the release and hashes every file. Selection/model/schema/metadata hashes must agree with the existing freeze. Upload to `releases/<RELEASE_ID>/bundle.tar.gz` in the private artifact bucket and retain the returned **non-null S3 VersionId**. Lambda configuration pins the release ID, S3 version and SHA-256 of the entire compressed bundle. A version ID is mandatory; runtime IAM cannot read an unversioned object.

Cloud startup runs the isolated S3 downloader once, verifies the exact downloaded bytes before opening the archive, rejects non-allowlisted paths/duplicates/symlinks, enforces compressed/expanded size limits, and verifies all manifest and frozen-selection hashes before deserializing. It writes only under a private `/tmp` directory, supplies absolute settings paths and lets the existing runtime enforce feature order, package versions, preprocessing hash, model checksum and report provenance. Unavailable/incompatible bundles fail initialization; public health must not be interpreted as model readiness. No silent fallback, raw CSV scan or request-time download/training is introduced.

Mangum is the Lambda/FastAPI adapter. The cloud entrypoint explicitly requires `production` and `cognito`; these are fixed template values, not parameters. It validates Cognito/CORS before downloading, initializes the application/model once per cold start and uses Mangum `lifespan='off'` so request handling does not reload or reset the pipeline. Existing local entrypoints remain unchanged. Request/adapter logging is disabled; API logs contain only request ID, status, integration status and response length, not authorization headers, query strings, applicant bodies or user identifiers.

### Python, Linux and SDK compatibility

- The runtime lock retains the existing inference/API dependency closure, including numpy 2.5.5, pandas 3.1.1, scikit-learn 1.9.1, scipy 1.18.1, joblib 1.6.0 and python-dateutil 4.0.0. Mangum 0.22.0 is the adapter addition. No existing pin was upgraded and no model was retrained.
- A live constrained dependency check found that boto3/botocore require `python-dateutil<3`, conflicting with the frozen 4.0.0. Therefore the SDK is **not merged into inference**. Docker removes the AWS base's bundled SDK, installs model/API pins normally, and installs the separately resolved SDK lock into `/opt/aws-sdk`. Only an isolated `python -I` downloader subprocess imports that target. No SDK modules/dateutil objects cross into inference. The downloader receives standard temporary Lambda-role credentials through AWS's runtime environment, never frontend config or source secrets.
- Base image is a **mandatory reviewed digest**, from the Lambda Python 3.14 image family on Amazon Linux 2023, not a floating tag/default. Python patch version must match frozen metadata **3.14.6** in the smoke gate. The base digest has not been selected or pulled. If no reviewed compatible 3.14.6 base is available, deployment is blocked pending an explicitly reviewed compatibility decision; do not quietly substitute another Python version.
- Binary-only cross-platform resolution downloaded all **26** exact runtime wheels for CPython 3.14 / Linux aarch64 (manylinux tags compatible with AL2023 glibc 2.34). This establishes wheel availability, **not** runtime compatibility. No source compilation fallback is allowed.
- `prepare_context.py` builds an allowlisted source-only Docker context; the Dockerfile-specific ignore file is a second guard. Do not send the whole project/data tree to Docker. The separate CodeBuild source ZIP is also allowlisted. Models/reports stay out of the image and are obtained only from the version-pinned private bundle.
- CodeBuild uses ARM/AL2023, one concurrent build and a 30-minute limit. It builds a **single** `linux/arm64` image with provenance attestations disabled for Lambda compatibility. Offline smoke uses a read-only container, bounded tmpfs and no network/AWS credentials; it checks Linux/arm64, Python and package versions, full frozen pipeline/report loading, synthetic score parity, minimal public health and missing-token denial. A separate SDK-process import check must pass before ECR push. Failure prevents publication. Image tags are immutable and unique; deploy only `repository@sha256:...`.

Container execution and actual Linux native-library loading remain **pending because Docker is unavailable**. In particular, the Mac-origin preprocessing joblib hash must be verified on Linux; do not remove that check to make deployment succeed.

## Runtime limits, monitoring and frontend caching

Lambda: arm64, 2048 MB, 28-second timeout, 1024 MB `/tmp`, reserved concurrency 2, native thread environment limits 2. S3 download subprocess is bounded to 20 seconds. HTTP API integration timeout is 29 seconds with rate 2 requests/second and burst 5. These are conservative starting limits, not benchmarked capacity guarantees. Check reserved-concurrency quota/unreserved-account minimum before creation; small/new accounts may require a reviewed quota/default adjustment. Cold starts include native imports and artifact verification and must be measured.

Public health is minimal; application routes have API Gateway JWT authorization with the `openid` scope and retain the backend's stricter `token_use=access`/`client_id` checks. Gateway prefers `aud` over `client_id` if `aud` is present; this design does not request a resource-bound audience. If later adopting one, configure a deliberate matching API audience; do not weaken backend client verification. Production has no API docs endpoint and no development bypass. Scope alone is not role-based authorization: provision approved reviewers only. Revocation, calibration/fairness and model applicability limits from the model card still apply.

Logs retain 30 days but log groups are retained on stack deletion. Alarms cover errors, Lambda throttles, p95 duration >=24 seconds, elevated API 4xx, API 5xx, HTTP 429 and failed builds. The 429 metric filter counts statuses only. Optional SNS actions are disabled when the parameter is empty. No real alarm delivery, cold-start test or AWS quota check has occurred.

CloudFront serves only S3 frontend content; API calls use the separate HTTPS API URL. Only known SPA paths (`/`, the five pages and `/auth/callback`) rewrite to `/index.html`. Missing assets, unknown paths and API-looking paths keep their errors; there is **no blanket 403/404-to-200 mapping** and no API origin that could be masked. Update this allowlist if deliberately changing the registered callback path.

Default/index behavior disables edge caching (TTL 0). Publish `index.html` with `Cache-Control: no-store`. Vite's content-hashed `/assets/*` use a one-year edge TTL and `public,max-age=31536000,immutable` upload metadata; never reuse an asset key for different content. Keep previous assets for rollback. Responses include HSTS, no-referrer, nosniff and frame denial. CloudFront request logging is not enabled; do not add query-string logging that would capture callback codes.

## Local checks actually performed

| Check | Result |
| --- | --- |
| cfn-lint 1.61.0, eight numbered templates plus preserved Cognito original | Passed with no findings after fixes. Not AWS service validation or IAM simulation. |
| Local configuration validator | Passed template/example coverage, no VPC/extra services, protected routes/production constants, unchanged runtime pins, Python AST, shell and buildspec syntax. |
| Infrastructure controlled fixtures | 9 passed: release allowlist/integrity, archive attacks, source context privacy, exact S3 version selection, cloud bypass rejection, one-time adapter/model startup, minimal health and protected route denial, real JavaScript SPA rewrite behavior and Cognito parity. No AWS calls. |
| Existing backend/preparation/model/auth tests | All 42 passed. No new model performance evaluation or training. |
| Frontend OIDC fixture checks, TypeScript and production build | Passed; existing API/frontend behavior preserved. |
| Linux binary wheel availability | All 26 runtime wheels downloaded for CPython 3.14/Linux arm64; not installed in the Mac environment. |
| SDK isolation | Separate host subprocess import/pin check passed; frozen environment `pip check` passed. SDK conflict was resolved by isolation, not a model dependency change. |
| Local source/context/release packaging | Passed; generated only outside the repository, no uploads. |
| Dataset/model integrity | Raw/processed/model checksums match the pre-stage baseline. |
| Docker build/run | **Pending: Docker executable is absent.** |
| AWS and browser integration | **Unverified:** no AWS calls/resources/uploads/builds, real Cognito, container service behavior, CORS on AWS, notifications or browser/screenshot review. |

Repeat offline checks from the project root:

```sh
.venv/bin/cfn-lint loanwise-infra/templates/*.yaml
.venv/bin/python loanwise-infra/scripts/validate_local.py
.venv/bin/python -m unittest discover -s loanwise-infra/tests -v
.venv/bin/python -m unittest discover -s loanwise-backend/tests -v
npm --prefix loanwise-frontend run verify:auth
npm --prefix loanwise-frontend run build
```

Install only the pinned Mangum adapter if recreating the local check environment (`.venv/bin/python -m pip install --only-binary=:all: -c requirements.txt mangum==0.22.0`). The SDK stays isolated; do not install `requirements-sdk.txt` into `.venv`. The original root requirements remain unchanged.

## Later deployment commands — NOT executed

First resolve account/Region, approved identity/profile, budget, data/model upload rights and residency, base digest, Docker smoke and AWS policy review. Replace all placeholders and review every parameter file. Do not paste placeholder examples into deployment unchanged.

```sh
export AWS_PROFILE='<APPROVED_PROFILE>'
export AWS_REGION='<CHOSEN_SUPPORTED_REGION>'
export PROJECT='<STABLE_PROJECT_PREFIX>'
```

Administrator-owned IAM bootstrap: use the following change-set pattern for template 01 **without** `--role-arn`, with the authorized administrator profile. For subsequent templates 02–08, use the deployment identity and the execution-role ARN returned by 01:

```sh
# Select exactly one numbered template/filled parameter file in documented order.
export STACK="$PROJECT-02-storage"
export CHANGE_SET="$PROJECT-reviewed-<UNIQUE_REVISION>"
export CF_EXECUTION_ROLE='<EXECUTION_ROLE_ARN_OUTPUT>'
aws cloudformation create-change-set --region "$AWS_REGION" \
  --stack-name "$STACK" --change-set-name "$CHANGE_SET" --change-set-type CREATE \
  --template-body file://loanwise-infra/templates/02-storage.yaml \
  --parameters file://<REVIEWED_02_PARAMETERS_JSON> \
  --role-arn "$CF_EXECUTION_ROLE" --capabilities CAPABILITY_NAMED_IAM
aws cloudformation wait change-set-create-complete --stack-name "$STACK" --change-set-name "$CHANGE_SET"
aws cloudformation describe-change-set --stack-name "$STACK" --change-set-name "$CHANGE_SET"
# Execute only after reviewing the concrete changes and receiving deployment authorization.
aws cloudformation execute-change-set --stack-name "$STACK" --change-set-name "$CHANGE_SET"
aws cloudformation wait stack-create-complete --stack-name "$STACK"
aws cloudformation describe-stacks --stack-name "$STACK" --query 'Stacks[0].Outputs'
```

Use `UPDATE` / `stack-update-complete` for existing stacks. Change-set names must use the project prefix to match IAM. Template 01 is a separate bootstrap operation, not an execution-role self-update. Template 07 must wait until its actual image digest exists.

Package privately and then, **only after separate upload authorization**, record immutable object versions:

```sh
export MODEL_VERSION='<cleaned_v1_OR_original>'
export RELEASE_ID='<REVIEWED_RELEASE_ID>'
export RELEASE_BUNDLE='<PRIVATE_ABSOLUTE_OUTPUT_PATH>/bundle.tar.gz'
export SOURCE_ZIP='<PRIVATE_ABSOLUTE_OUTPUT_PATH>/source.zip'
export SOURCE_REVISION='<REVIEWED_SOURCE_REVISION>'
export ARTIFACT_BUCKET='<ARTIFACT_BUCKET_OUTPUT>'
.venv/bin/python loanwise-infra/scripts/prepare_release.py --model-version "$MODEL_VERSION" --release-id "$RELEASE_ID" --output "$RELEASE_BUNDLE"
.venv/bin/python loanwise-infra/scripts/package_source.py --output "$SOURCE_ZIP"
# Keep printed bundle SHA-256 in the release receipt and filled 06/07 parameters.
aws s3api put-object --bucket "$ARTIFACT_BUCKET" --key "releases/$RELEASE_ID/bundle.tar.gz" \
  --body "$RELEASE_BUNDLE" --server-side-encryption AES256 --query VersionId --output text
aws s3api put-object --bucket "$ARTIFACT_BUCKET" --key "source/$SOURCE_REVISION.zip" \
  --body "$SOURCE_ZIP" --server-side-encryption AES256 --query VersionId --output text
# Record each non-null VersionId; never point 06/07 at an unversioned/latest object.
```

After Docker is installed, select a reviewed base digest with the required Python version and run locally before cloud builds:

```sh
export BASE_IMAGE='public.ecr.aws/lambda/python@sha256:<REVIEWED_BASE_DIGEST>'
export BUILD_CONTEXT='<NEW_ABSOLUTE_TEMP_DIRECTORY>/context'
export BUNDLE_SHA256='<PREPARE_RELEASE_SHA256>'
.venv/bin/python loanwise-infra/scripts/prepare_context.py --output "$BUILD_CONTEXT"
docker buildx build --load --platform linux/arm64 --provenance=false \
  --build-arg "BASE_IMAGE=$BASE_IMAGE" -f "$BUILD_CONTEXT/loanwise-infra/Dockerfile" \
  -t loanwise-backend:local-check "$BUILD_CONTEXT"
docker run --rm --network none --read-only --tmpfs /tmp:rw,size=512m \
  --mount "type=bind,source=$RELEASE_BUNDLE,target=/release/bundle.tar.gz,readonly" \
  --entrypoint python loanwise-backend:local-check /var/task/smoke_container.py \
  /release/bundle.tar.gz "$BUNDLE_SHA256" "$RELEASE_ID" "$MODEL_VERSION"
docker run --rm --network none --read-only --entrypoint python \
  loanwise-backend:local-check -I /var/task/check_sdk.py
```

The CodeBuild file repeats these gates before its ECR push. After stack 06 and explicit cloud-build/publication authorization:

```sh
aws codebuild start-build --project-name "$PROJECT-backend-build"
aws codebuild batch-get-builds --ids '<RETURNED_BUILD_ID>'
# After success, use its printed digest in 07; never use latest or a mutable tag.
aws ecr describe-images --repository-name "$PROJECT-backend" \
  --image-ids imageTag='<UNIQUE_IMAGE_TAG>' --query 'imageDetails[0].imageDigest' --output text
```

Build and publish frontend after 07, with actual values from stack outputs. `frontend.env.example` contains public placeholders only; export reviewed values in the shell, not AWS credentials/client secrets. The build wrapper forces Cognito and HTTPS. Publication is separate from building:

```sh
sh loanwise-infra/scripts/build_frontend.sh
export FRONTEND_BUCKET='<FRONTEND_BUCKET_OUTPUT>'
aws s3 cp loanwise-frontend/dist/assets/ "s3://$FRONTEND_BUCKET/assets/" --recursive \
  --cache-control 'public,max-age=31536000,immutable'
# Upload any future non-index/non-asset public files explicitly with reviewed cache metadata.
# Publish index last, record its VersionId, retain the previous version for rollback.
aws s3api put-object --bucket "$FRONTEND_BUCKET" --key index.html \
  --body loanwise-frontend/dist/index.html --content-type 'text/html' \
  --cache-control 'no-store' --query VersionId --output text
```

Do not use `s3 sync --delete`: previous hashed assets are needed for cached pages and rollback. Before public use verify TLS/private S3 denial, missing-asset/API error behavior, callback/logout URLs, tokens/scopes, local bypass rejection, exact CORS, saved synthetic prediction parity, initialization timing, resource alarms and notifications. No raw applicant records belong in these checks.

## Rollback and teardown

Keep a deployment receipt outside source control with stack parameters, source version, image digest, release ID/object version/SHA, published Lambda version and frontend index VersionId. Do not include tokens or AWS credentials.

For backend rollback, prepare a new **UPDATE change set** for 07 with the previous approved image/release/ModelVersion tuple and a new unique `ReleaseRevision`; retain Cognito/production settings. Review/execute using the same commands above with UPDATE and wait for stack-update-complete. This creates a replacement version and moves `live` through CloudFormation, avoiding unaudited alias drift. Only a previously reviewed bundle of the unchanged frozen model is in scope; changing model/features/thresholds requires separate authorization. Do not repush an immutable tag or delete a digest referenced by a published version.

If an update fails:

```sh
aws cloudformation describe-stack-events --stack-name "$PROJECT-07-backend-api"
# Only for UPDATE_ROLLBACK_FAILED after diagnosing the cause:
aws cloudformation continue-update-rollback --stack-name "$PROJECT-07-backend-api" --role-arn "$CF_EXECUTION_ROLE"
```

Use the actual stack name consistently (choose/record it at creation; numeric template names do not force stack names). For frontend rollback, fetch the previous index version and publish it as the new current version; existing hashed assets must remain:

```sh
aws s3api get-object --bucket "$FRONTEND_BUCKET" --key index.html \
  --version-id '<PREVIOUS_INDEX_VERSION_ID>' '<PRIVATE_TEMP_PATH>/index.html'
aws s3api put-object --bucket "$FRONTEND_BUCKET" --key index.html \
  --body '<PRIVATE_TEMP_PATH>/index.html' --content-type 'text/html' --cache-control 'no-store'
# Optional targeted invalidation if needed; index edge TTL is already zero.
aws cloudfront create-invalidation --distribution-id '<DISTRIBUTION_ID>' \
  --paths '/' '/index.html' '/dashboard' '/assessment' '/data-quality' '/model-performance' '/about' '/auth/callback'
```

Teardown requires separate destructive-action authorization. Delete monitoring before API log groups, stop builds, remove API/Lambda alias integrations, disable/remove CloudFront and its S3 policy, then remove dependent service stacks; bootstrap IAM is last and administrator-owned. CloudFront deletion waits for propagation. **S3 buckets/versions and their policies, ECR repository/images, Cognito user pool, log groups, the Lambda function and published Lambda versions are retained** where specified; stack deletion is not data erasure and retained resources can block recreation under the same names. No automatic bucket emptying, image lifecycle deletion or log/model cleanup is provided. Inventory retained versions, delivery policies and costs before any manual deletion; retain rollback digests and approved reports as required.

## Charges and outstanding decisions

Potential charges: Cognito Essentials/users, Lambda duration/requests/ephemeral-storage use, API Gateway requests, CodeBuild minutes, ECR image storage/scanning, S3 object versions/requests/transfers, CloudFront requests/egress, CloudWatch logs/metrics/alarms and optional SNS notifications. SSE-S3 avoids a customer-managed KMS key charge by default. Retained artifacts/logs/images can continue to cost money after stack deletion; reserved concurrency is a limit, not provisioned concurrency. No NAT/database cost is introduced. Free-tier eligibility or zero cost is not assumed.

Outstanding: account/Region/profile and upload/license approval; budget/retention owner; actual role trust and IAM policy simulation; supported ARM quota; reviewed 3.14.6 base digest; Docker/native/preprocessing-hash compatibility; actual immutable image/bundle versions; AWS change-set/service validation; real Cognito and API/CloudFront integration, MFA/roles decision, notifications and browser/accessibility/responsiveness checks. These files are preparation, not a verified production release.

## Official documentation checked

- [Lambda Python container images](https://docs.aws.amazon.com/lambda/latest/dg/python-image.html) and [image/ECR requirements](https://docs.aws.amazon.com/lambda/latest/dg/images-create.html): Python 3.14/AL2023, architecture/image requirements and same-Region ECR.
- [Lambda CloudFormation function](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-lambda-function.html) and [published versions](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-lambda-version.html): publish/alias behavior and updates.
- [HTTP API JWT authorizers](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-jwt-authorizer.html): issuer, audience/client and scope validation. [HTTP API logging](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-logging.html): log delivery permissions and format controls.
- [CloudFront private S3 OAC](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html): REST origin, signed HTTPS and distribution-bound bucket policy.
- [CodeBuild image catalog](https://docs.aws.amazon.com/codebuild/latest/userguide/ec2-compute-images.html) and [compute/Region availability](https://docs.aws.amazon.com/codebuild/latest/userguide/build-env-ref-compute-types.html): ARM/AL2023 image and regional restrictions.
- [Cognito configuration references](authentication.md#official-configuration-references) remain authoritative for the preserved authentication design.
