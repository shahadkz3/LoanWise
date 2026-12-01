# Streamlit deployment attempt — 1 December 2026

**Later update:** the user authorized a model-free public showcase. The source now
loads without the model. Follow [current manual steps](public_streamlit_showcase.md).
Earlier model-required blocking statements below are historical and apply only to
live inference; no model distribution is needed for the current showcase.

## Result

Deployment is authorized by the project owner but **not performed**. There is no
verified Community Cloud URL. No model or applicant data was uploaded. Existing
design, preprocessing, model, threshold and evaluation artifacts are unchanged.

## Actual compatibility checks

A temporary local Linux ARM64 container ran Python 3.14.6 using the existing
`loanwise-backend:local-check` image:
`sha256:40a08eec8e10e551ae4088d0d90f34e5f565f1da3805d499040f3f8123e1f4d0`.

- Installed `streamlit_app/requirements.txt` successfully with `--only-binary=:all:`
  into temporary container storage. No source builds or package-pin changes.
- Loaded the existing cleaned_v1 model after manifest/source checksum validation.
- Primary synthetic example: **Yes**, three computed influences.
- Alternative synthetic example: **No**, three computed influences.
- Available explanations pass the existing reconstruction checks: class-one score
  within absolute tolerance 1e-10; original-field aggregation within 1e-12.
- Streamlit AppTest rendered Homepage, Dashboard, Data Quality, Applicant
  Assessment, Model Performance and About without exceptions.

Only an explicit allowlist of 20 source/model/schema/aggregate files (2,395,731
bytes) was mounted read-only. No historical dataset, audit rows, environments or
credentials were mounted. No host ports were published. The temporary container
exited successfully and was removed automatically; the existing image is retained.
Root/local Python environments were not changed. The temporary test used no AWS
services and uploaded no artifacts.

This is **local Linux aarch64** evidence, not hosted verification or an x86_64
runtime test. Fresh transitive dependency resolution included Uvicorn 0.55.0 and
narwhals 2.30.0; frozen model-library pins stayed exact. Streamlit currently pins
its direct dependencies but not every transitive UI dependency. Hosted build logs,
actual CPU/runtime, resource limits, screenshots, public access and actual form
submission on Community Cloud remain unverified.

## Model distribution: unresolved, not declared forbidden

Official source:
https://www.kaggle.com/competitions/home-credit-default-risk/rules

Both official URL variants were checked via the web reader. A direct HTTP fetch
returned a 5,549-byte JavaScript shell with no readable Data Access and Use or Data
Security clauses. No authenticated Kaggle session or source-specific written
permission was available. The local supplied provenance points to this competition
and a Kaggle mirror; a mirror's availability is not verified permission to host
this trained artifact. Other competitions' templates and third-party summaries
were not substituted for the actual Home Credit terms.

Consequently this check neither establishes that model hosting is prohibited nor
establishes that public redistribution is permitted. The precise open question is
whether the governing terms permit this saved model to be publicly distributed
and served as a non-commercial academic prediction/explanation app outside Kaggle.

Required next input: obtain the actual competition terms while signed in, including
Data Access and Use, Data Security and any model/code-sharing clauses. If those
clauses do not resolve this use, obtain clarification/permission from the relevant
rights holder or an authorized university reviewer. Do not send account credentials.
Do not upload the private data. Do not use a public download, private repository,
remote artifact store or model export format as a workaround for unresolved rights.

The exact model remains Git-ignored:
`streamlit_app/artifacts/random_forest.joblib` (2,138,641 bytes), SHA-256
`d9ec60fa3168dc6ec0c626563d30b85c5d5d80466b852614b3a704c9a6be2ea6`.
Once distribution is verified, the existing release checklist describes a narrow
allowlist exception for this file. Missing artifacts must not trigger fallback
models or fabricated predictions.

## Account access and exact final deployment inputs

No connected Streamlit service or signed-in browser automation was available.
An optional browser integration, TinyFish, was found but is not connected. The
owner chose to complete the final Streamlit form themselves. No browser integration
is required for that chosen route.
Never provide passwords, cookies or tokens in chat.

After model rights and supply are resolved:

1. Open https://share.streamlit.io/ and sign in with the intended GitHub account.
2. Create app → existing app/repository.
3. Repository `shahadkz3/LoanWise`, branch `main`, entrypoint
   `streamlit_app/app.py`.
4. Advanced settings → Python **3.14**, no application secrets required.
5. Requested slug `cds4003-loanwise-intelligence`, if available; it is not reserved.
6. Deploy, inspect Linux build logs, verify all six pages and submit both synthetic
   demos with computed influences. Check invalid input handling and intended
   signed-out viewer access. Retain quality-issue and reused-test disclosures.
7. Record only the actual assigned working URL in README after these checks pass.

Do not press Deploy on the present source-only checkout: its required model is
intentionally absent, so it cannot deliver working predictions.

Official deployment reference (checked):
https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
