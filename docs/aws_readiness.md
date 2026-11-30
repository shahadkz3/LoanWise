# AWS readiness review — active cleaned_v1

Reviewed locally on 29 November 2026 (Asia/Dubai). **Local container verification now passes; AWS deployment/integration remains unverified.** No AWS credentials or private/account AWS APIs were accessed; no resources, artifact uploads, image pushes, cloud builds, deployments or Git pushes occurred. Only public documentation/registry reads, anonymous official base-image pulls and public package downloads were used for local verification.

## 1. Ready locally

- Version-specific release packaging now defaults to **cleaned_v1** and preserves explicit `original` rollback. Each bundle has 13 allowlisted model/config/schema/card/report files plus its manifest. It includes the active manifest, frozen RF and metadata, matching validation/evaluation reports, legacy original-source aggregate evidence and cleaning reports needed by Dashboard/Data Quality. No dataset, membership IDs, row-level audit, applicant predictions, credentials or environment is included. The frontend's saved PR chart stays in its static aggregate assets.
- Compressed bundle SHA-256, immutable release ID, selected model version, exact entry allowlist, per-file hashes and active-config/frozen-selection bindings are verified before deserialization. Archive traversal, links, duplicates, wrong versions and mismatched configuration are rejected. Only the selected model is packaged; missing files never select another model.
- Fixed missing cleaned-model modules/rules and frozen code-provenance files. Docker preserves `/var/task/loanwise-backend/...`, matching frozen source-relative hashes. The 27-file Docker context and 30-file CodeBuild source ZIP use exact allowlists, replacing broad infrastructure globbing. Config/model/report files come only from the separately verified release bundle, not the source image.
- Lambda receives verified absolute active-config/artifact/report paths and explicit `LOANWISE_MODEL_VERSION`; stacks 06/07 have matching `ModelVersion` (`cleaned_v1` or explicitly approved `original`). Production/Cognito remain fixed, not bypass parameters. Access tokens still require signature, issuer, expiry, access-token type, client and scope validation. Minimal health alone is public.
- Host checks passed: **14 infrastructure tests**, including both extracted bundles imported exclusively from generated source, synthetic Yes/No direct-pipeline parity, Saabas reconstruction/directions, real saved metrics, controlled signed JWT/JWKS fixtures, missing-token rejection and cold-start caching. **86 backend tests**, frontend authentication fixtures, TypeScript and production build passed. These are controlled local checks, not AWS verification.
- CloudFormation linting and local configuration validation passed. Required inference pins match frozen metadata/root pins. All **26** CPython 3.14 Linux/arm64 binary wheels resolved from the existing cache with `--no-index`; no dependency was installed, built or upgraded. `pip check` passed. **62 protected data/model/report/preprocessing/dependency files remain unchanged.**

## 2. Local container verified; AWS remains unverified

Docker Desktop **4.100.1**, engine **29.9.3**, is installed and running Linux ARM64. The image `loanwise-backend:local-check` was built and retained locally with verified Python **3.14.6**. Native imports, frozen source/preprocessing parity, selected model/reports, synthetic Yes/No predictions and Saabas reconstruction, authenticated aggregate endpoints, invalid/missing token denial, production bypass rejection and isolated SDK checks all passed in network-disabled, read-only containers. The 62 protected artifacts remain unchanged; no temporary test containers remain.

Local extraction/import/model readiness was **1.39 seconds**, not an AWS cold-start measurement. See [full container verification](container_verification.md) for the actual base digest, resulting image ID/size, commands, timing scope and remaining AWS limitations. Real Lambda/S3 bootstrap, AWS cold-start/memory/timing and cloud integration remain unverified.

To repeat the verified **local-only** gates from the project root with a fresh temporary directory, use the reviewed historical Lambda Python 3.14.6 ARM64 digest below. The current floating 3.14 tag was rejected because it runs 3.14.10. They may download public base images/packages; they do not publish anything:

```sh
export MODEL_VERSION=cleaned_v1
export RELEASE_ID=cleaned-v1-local-check
export RELEASE_DIR="$(mktemp -d /private/tmp/loanwise-release.XXXXXX)"
export BUILD_CONTEXT="$RELEASE_DIR/context"
export BASE_IMAGE='public.ecr.aws/lambda/python@sha256:5642e6847c95fda01b188347049e0e7ff2e2df197a5b5346c74b3da50eae2893'
.venv/bin/python loanwise-infra/scripts/prepare_release.py --model-version "$MODEL_VERSION" --release-id "$RELEASE_ID" --output "$RELEASE_DIR/bundle.tar.gz"
# Set BUNDLE_SHA256 to the exact value printed above.
export BUNDLE_SHA256='<PRINTED_BUNDLE_SHA256>'
.venv/bin/python loanwise-infra/scripts/prepare_context.py --output "$BUILD_CONTEXT"
docker buildx build --load --platform linux/arm64 --provenance=false --build-arg "BASE_IMAGE=$BASE_IMAGE" -f "$BUILD_CONTEXT/loanwise-infra/Dockerfile" -t loanwise-backend:local-check "$BUILD_CONTEXT"
docker run --rm --network none --read-only --tmpfs /tmp:rw,size=512m --mount "type=bind,source=$RELEASE_DIR/bundle.tar.gz,target=/release/bundle.tar.gz,readonly" --entrypoint python loanwise-backend:local-check /var/task/smoke_container.py /release/bundle.tar.gz "$BUNDLE_SHA256" "$RELEASE_ID" "$MODEL_VERSION"
docker run --rm --network none --read-only --entrypoint python loanwise-backend:local-check -I /var/task/check_sdk.py
```

The smoke gate verifies Linux/aarch64, exact Python/native package versions, frozen state and both production-authenticated synthetic predictions with corresponding explanations using controlled offline JWT fixtures. It uses no AWS credentials or network. To validate rollback, repeat with `MODEL_VERSION=original`, a new release directory/ID and the same compatible source image. Never change the model, preprocessing hash check or dependency versions to conceal a compatibility failure.

Real Cognito login, API Gateway authorization/CORS, private S3/OAC, cloud service/IAM behavior, alarms/notifications, browser accessibility/responsiveness and AWS load/cost behavior remain unverified.

## 3. Required AWS settings and decisions

Choose an account and supported commercial Region, authorized deployment/bootstrap identity, project prefix and globally unique bucket/Cognito domain names; none is assumed. Confirm model/data licensing and permission to upload **model and aggregate artifacts only**, residency, budget, retention/teardown ownership, reviewer invitations/MFA policy, supported ARM CodeBuild/Lambda quotas and optional same-Region SNS notification topic.

Required release inputs: reviewed base digest; explicit ModelVersion; source ZIP S3 version; release ID, S3 object VersionId and bundle SHA; immutable same-Region ECR image digest; Cognito issuer/public client/domain; exact HTTPS frontend origin/callback/logout URLs; unique release revision. No browser client secret or AWS credentials belong in frontend configuration. Resolve the real CloudFront URL before Cognito callbacks; build/publish the frontend after API/Cognito outputs exist. No customer VPC/NAT/database is required.

## 4. Next step and resulting resources

**Local Docker/native verification is complete.** The next deployment preparation step is to agree the settings/permissions/budget and review the actual AWS parameter files. After those decisions, a separately authorized reviewed change set for **01-deployment-iam** would create the separate deployment, CloudFormation execution, build and Lambda runtime IAM roles/policies. No such change set was created here.

Later order remains 02 private artifact/frontend S3 buckets → 03 ECR → 04 CloudFront/OAC → 05 Cognito → separately authorized artifact/source upload and 06 CodeBuild project/build/image publication → 07 Lambda version/alias + HTTP API → frontend publication and 08 logs/alarms. ECR/image and CloudFront/Cognito callback bootstrap dependencies must be resolved first. Services and retained objects/logs/images may incur charges. Rollback uses a previously reviewed **image + bundle version/SHA + ModelVersion + frontend version** tuple; original-model bundles remain supported without changing any frozen artifact.

See [deployment plan](aws_deployment_plan.md) for IAM wildcards, regional restrictions, stack parameters and retained-resource/teardown limits. Official references checked: [Lambda Python images](https://docs.aws.amazon.com/lambda/latest/dg/python-image.html), [digest-pinned base images](https://docs.aws.amazon.com/lambda/latest/dg/cmr-base-images.html), and [HTTP API JWT authorizers](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-jwt-authorizer.html). These support configuration choices, not a claim of successful cloud integration.
