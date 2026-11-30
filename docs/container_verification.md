# Local backend container verification

Completed 29 November 2026 (Asia/Dubai). **Local build and offline container smoke passed. No deployment or AWS account access.** Public registry/base-image reads and public package downloads only; no AWS credentials, private account APIs, artifact uploads, image pushes, cloud builds or Git pushes were used.

## Exact image identity

| Item | Actual result |
| --- | --- |
| Official source tag | `public.ecr.aws/lambda/python:3.14.2026.07.31.13-arm64` |
| Reviewed ARM64 base digest | `sha256:5642e6847c95fda01b188347049e0e7ff2e2df197a5b5346c74b3da50eae2893` |
| Python verified inside base and final image | **3.14.6** |
| Platform | **Linux / arm64** (`aarch64`) |
| Built local tag | `loanwise-backend:local-check` |
| Built image ID | `sha256:40a08eec8e10e551ae4088d0d90f34e5f565f1da3805d499040f3f8123e1f4d0` |
| Docker-reported image size | **1,451,390,325 bytes** (1.35 GiB; not compressed transfer size) |
| Build time | **73.09 seconds**, excluding public base-image resolution/pulls |
| Docker Desktop / engine | 4.100.1 / 29.9.3 |
| Mac available disk | Approximately 42 GiB before; 36 GiB after pulls/build |

The floating official `3.14` tag was inspected and rejected: its ARM64 digest `sha256:d1676b777beca5b36e47ff3a34b6b6ffa0e85978de9d2c36f1148540c537c89e` actually runs **3.14.10**. The exact `3.14.6` tag was not found. Published historical tags were checked, and the selected historical tag was independently resolved in **the official public.ecr.aws registry** and then run network-disabled to verify 3.14.6/Linux/aarch64. Its digest, not a floating tag or guessed patch tag, was passed to FROM. Python and all dependency pins were preserved.

Build used `buildx build --load --platform linux/arm64 --provenance=false`, with the reviewed digest as `BASE_IMAGE`, the allowlisted context and the requested local tag. The sole Dockerfile lint warning was `InvalidDefaultArgInFrom`: BASE_IMAGE intentionally has no floating default. The actual invocation supplied the verified digest; the build succeeded. No unsupported substitution or source-built Python/library was used.

## Packaging and privacy

The final Docker context contains exactly **27 allowlisted source/dependency/synthetic-fixture files**. It excludes datasets, audit rows, model binaries, report data, config/environment files, `.venv`, node_modules and unrelated workspace content. The source image preserves frozen source-relative paths required by checksum checks.

The separate **cleaned_v1-only** release contains 13 allowlisted model/config/schema/card/aggregate-report files plus its manifest. Model weights are not baked into the image. The bundle was verified and mounted read-only only for testing; it includes no raw/processed applicant rows, audit records or partition IDs. Release SHA-256: `2da0ebd65db3582652535d4323956cabd34c976b577c33262e106fbe50609aea`. Release ID: `cleaned-v1-local-container`. Active model: `random_forest-cleaned_v1-d9ec60fa3168`; frozen threshold 0.50.

Anonymous Docker registry operations used a temporary empty Docker auth configuration rather than stored registry credentials. No AWS credential or applicant-data directory was mounted. All test runs used `--network none --read-only`; no ports were published. Only the model/report bundle was mounted. Temporary test containers used task-specific names and `--rm`; all have exited and none remain. No unrelated container, image or cache was pruned. The built image remains tagged locally.

## Actual Linux container checks

- Linux/aarch64 and exact Python, numpy, pandas, scipy, scikit-learn, joblib and threadpoolctl versions verified. Required API/crypto/native libraries imported and executed. Binary-only dependency installation and build `pip check` passed.
- Frozen cleaned_v1 pipeline, schema, source/preprocessing hashes, active manifest and all required reports loaded successfully. Saved model state remained unchanged.
- Existing offline **Mangum/API Gateway event** procedure exercised FastAPI in production Cognito mode: minimal public `/health`; authenticated `/model-info`, `/dashboard`, `/data-quality`, `/model-performance` and `/predict` with controlled signed RSA/JWKS fixtures. Saved performance metrics matched the selected artifacts exactly.
- Container synthetic primary score **0.5974208832746694 → Yes**; alternative **0.2831305649297565 → No**. Both match direct use of the Mac's saved pipeline within 1e-12; no previous outcomes/scores were forced. Both return computed Saabas influences; baseline + encoded contributions reconstruct TARGET=1 score within 1e-10, original-field aggregation preserves the total within 1e-12, and influence directions match the grouped contributions.
- Missing tokens rejected. Malformed, expired, wrong-issuer, wrong-client, ID-token and invalid-signature fixtures rejected with 401. Production Settings reject local-development mode. The actual cloud entrypoint rejects that bypass **before** its downloader subprocess can run. No authentication was weakened or real successful Cognito sign-in claimed.
- Separate `python -I /var/task/check_sdk.py` container passed pinned SDK imports, confirming SDK dateutil 2.9.0.post0 is isolated from inference's frozen dateutil 4.0.0. No SDK client/AWS request was made.
- All **14 host infrastructure regression tests** passed with the expanded negative-token and bypass checks. All **62 protected data/model/report/schema/preprocessing/dependency artifacts** retain their checksums. No training, test evaluation, metric, threshold, schema or active-model change occurred.

## Local timing and remaining limits

Extraction + native imports + model/report readiness took **1.391 seconds** in this one local container process. The complete Docker smoke command took **2.903 seconds**, including container setup and all synthetic checks; it is not a startup-only duration. The isolated SDK command took 0.386 seconds.

**These are local measurements, not AWS cold-start measurements or latency guarantees.** The production Lambda entrypoint normally downloads a versioned S3 bundle; that live download and AWS runtime bootstrap were not invoked because AWS access is outside scope. Tests use the documented offline adapter path, not a publicly exposed HTTP server or deployed Lambda. Real Cognito/JWKS, API Gateway/CORS, S3/IAM/OAC, network/download timing, Lambda quotas/concurrency/load, alarms and browser integration remain unverified. Review the historical pinned base's suitability before any separately authorized deployment; never silently replace the frozen Python/dependencies.

## Evidence and repeat procedure

Machine-readable receipt: `loanwise-infra/.verification/container_verification.json` (ignored). Local raw build/smoke logs and verified packages: `/private/tmp/loanwise-container-olrksdwj`; these temporary artifacts are not committed. Original benchmark artifacts and local rollback remain preserved.

Follow [AWS readiness](aws_readiness.md) for the exact source-context/release preparation and local smoke commands. The validated base value is:

```sh
export BASE_IMAGE='public.ecr.aws/lambda/python@sha256:5642e6847c95fda01b188347049e0e7ff2e2df197a5b5346c74b3da50eae2893'
```

Use a fresh temporary context/release directory for a repeat run. Keep network disabled during smoke tests, pass `cleaned_v1` explicitly, and never mount credentials/datasets. The actual image is retained; no push or deployment is authorized by this verification.

Official references: [Lambda Python container images](https://docs.aws.amazon.com/lambda/latest/dg/python-image.html) and [Python 3.14.6 release](https://www.python.org/downloads/release/python-3146/). Registry/runtime observations above, not the documentation's floating tag, establish the selected image's exact version.
