# GitHub and Streamlit Community Cloud preparation

**Current update:** [model-free public showcase](public_streamlit_showcase.md) is
authorized and supports deployment with predictions unavailable. Model-distribution
blockers below apply to a future inference-enabled release, not this showcase.

Checked locally on **1 December 2026**. The user subsequently authorized a source-only
GitHub commit and push. The user subsequently authorized Streamlit deployment too; see
[the current attempt and blockers](streamlit_deployment_status.md).
Application design, model, preprocessing and threshold are unchanged.

## Current status

- Git already initialized: branch `main`; origin `https://github.com/shahadkz3/LoanWise.git`.
- Entrypoint: `streamlit_app/app.py`, executed from repository root.
- Requirements: `streamlit_app/requirements.txt`, next to the entrypoint. Official
  Streamlit dependency discovery gives this precedence over root requirements.
- Tested Python: **3.14.6**, macOS ARM64. Select **Python 3.14** in Cloud advanced
  settings; do not accept an automatic different minor version or upgrade model
  libraries silently. Exact hosted patch and Linux compatibility are not verified.
- Verified pins: Streamlit 1.67.0, numpy 2.5.5, pandas 3.1.1, scikit-learn 1.9.1,
  scipy 1.18.1, joblib 1.6.0, threadpoolctl 3.8.0. Both local environments pass
  `pip check`. Root requirements retain their resolved backend/offline pins.
- Model reload, class order `[0,1]`, 137 transformed dimensions, all manifest
  checksums and backend source hashes pass. Actual synthetic fixtures return
  Yes and No, each with three computed Saabas influences.
- Streamlit AppTest rendered Homepage, Dashboard, Data Quality, Applicant Assessment,
  Model Performance and About without exceptions. This is automated rendering,
  not screenshot/browser or hosted-cloud verification.
- 191 candidate files at audit: largest 1,587,604 bytes (homepage reference PNG),
  all below GitHub's 50 MiB warning / 100 MiB blocking thresholds. The ignored
  model itself is 2,138,641 bytes, also below both thresholds.
- No tracked data/models/reports paths found in the current index or named paths
  under those directories in local commit history. Publication candidates contain
  no raw/processed/original/audit data or installed environments. A targeted scan
  found no AWS access-key IDs, GitHub tokens or private-key headers in source/config
  candidates. This is not a guarantee that every possible secret format was detected.
- Source sample is synthetic, not real applicant rows. Aggregate artifacts expose
  counts/metrics only; actual model inputs are synthetic demo fixtures. Application
  flags such as `FLAG_PHONE` are not actual telephone numbers.

## Blockers and review boundaries

**Not yet a deployable source-only checkout:**
`streamlit_app/artifacts/random_forest.joblib` remains ignored. Do not force-add it.
The model must be made available through an explicitly approved distribution
method before Cloud can load it. Review Home Credit competition rules for derived
artifacts as well as data; no redistribution permission is asserted by this task.
A private GitHub repository can restrict source visibility but still requires
appropriate hosting/data permissions and intended app visibility review.

Expected model SHA-256:
`d9ec60fa3168dc6ec0c626563d30b85c5d5d80466b852614b3a704c9a6be2ea6`.
The existing manifest rejects a different artifact. Never replace it with another
model to make deployment start.

The app's About page contains existing team names. Confirm each student's consent
and spelling before public release; no new personal contact details were added.
Complete README student placeholders, source justification and AI declarations.
No instructor approval, public-hosting approval or model-distribution approval is
implied. Existing `streamlit_app/verification.json` is historical evidence; its old
Git dry-run claim predates the current private-model ignore rule.

The initial preparation did not install on Linux; a later Linux ARM64 test passed
(see the deployment status above). Hosted compatibility remains unverified. The frozen
model dependencies and Python 3.14 must resolve on Cloud's Linux environment.
Do not silently change versions if resolution fails; retain build errors and
investigate compatibility. Cloud deployment, external browser access, visual review,
resource limits and a permanent URL remain unverified.

## Release procedure and remaining deployment steps

1. Complete the reviews above. Decide whether the model may be distributed with
   this repository and whether repository/app access should be public or restricted.
   Keep historical applicant data and row-level audit files excluded in all cases.
2. After approval, allow **only** `streamlit_app/artifacts/random_forest.joblib`
   through the nested ignore file by adding `!artifacts/random_forest.joblib` after
   `*.joblib`. This is a future reviewed change, not performed now. Verify the SHA
   above with `shasum -a 256 streamlit_app/artifacts/random_forest.joblib`.
3. Review and stage only the prepared work, from repository root:

   ```sh
   git status --short
   git add -- README.md requirements.txt .gitignore docs/publication_readiness.md docs/streamlit_release_checklist.md data/sample/README.md data/sample/synthetic_demonstration.csv loanwise-backend/scripts/create_demo_sample.py streamlit_app/
   git diff --cached --check
   git diff --cached --stat
   git diff --cached --name-only
   ```

   Review all selected paths before committing. No `.venv`, node_modules, private
   datasets, audit records, `.env`, credentials or unrelated files may be included.
   For the future approved model release, confirm its exact path appears in the
   staged list; otherwise deployment will fail. Preserve each student's authorship;
   do not create commits attributed to someone else or invent prior contributions.
4. Only when ready and explicitly authorized to publish:

   ```sh
   git commit -m "Prepare LoanWise Streamlit showcase"
   git push origin main
   ```

   These commands are instructions only. Review staged content and attribution first;
   a push may require GitHub authentication and remote-conflict resolution.
5. Sign in to https://share.streamlit.io/ with the intended GitHub account. Choose
   **Create app**, existing GitHub repository:

   - Repository: `shahadkz3/LoanWise`
   - Branch: `main`
   - Main file: `streamlit_app/app.py`
   - Advanced settings → Python: **3.14**
   - Secrets: **none required**; never upload AWS credentials or customer records
   - Requested app slug: `cds4003-loanwise-intelligence`, if available

   Do not deploy if Python 3.14 is unavailable. The slug/URL is not reserved or
   verified. Check sharing visibility before allowing public access.
6. Deploy only after authorization. Inspect Linux build logs for unchanged model
   pins, load the six pages, submit both labelled synthetic examples, verify their
   computed explanations and test an invalid form input. Confirm no applicant
   records are displayed or offered as downloads. Do not submit real customer data
   to this unauthenticated academic showcase.
7. Test the actual assigned URL in a signed-out browser (or intended restricted
   viewer account), then replace the README live-link placeholder with that verified
   URL. Keep the introduced-quality-issues and reused-test-partition disclosures.

## Local pre-release command

Use the already prepared environment from the repository root:

```sh
streamlit_app/.venv/bin/python -m streamlit run streamlit_app/app.py --server.address 127.0.0.1 --server.port 8501
```

Open http://localhost:8501/; Control-C stops it. No FastAPI process, AWS credentials
or Cognito sign-in is needed for this Streamlit interface. The separate existing
React website and backend remain unchanged.

## Official references checked

- [Dependency discovery and Linux environment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)
- [GitHub entrypoint and Python settings](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
- [Repository-root execution](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization)
- [GitHub large-file limits](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)

## Authorized GitHub release scope

The current release includes source, dependency manifests, synthetic fixtures,
aggregate reports and documentation only. The trained model remains excluded:
source-data/derived-model redistribution permission has not been established.
The user authorized GitHub publication but explicitly requested unresolved model
distribution issues be reported; that does not establish third-party licence
permission. Streamlit will not load successfully from this checkout until the
exact checksum-matching model is supplied through an approved method. No dataset,
audit record, local environment or credential is part of this release.
