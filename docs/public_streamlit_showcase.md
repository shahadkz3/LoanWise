# Public Streamlit showcase — model excluded

Current deployment mode, authorized 1 December 2026. This supersedes earlier
instructions that blocked all deployment until model distribution was resolved.
The public source-only app is now designed to work without any model or dataset.
The preserved local model remains unchanged and Git-ignored.

## Behavior and verification

- All six pages retain the existing layout, colors and navigation.
- Homepage discloses that live predictions are unavailable when the model is absent.
- Assessment retains the three-step synthetic demo form. Final prediction submission
  is disabled without a verified model; no Yes/No result or explanation is fabricated.
  Previously cached assessment results are removed if the model cannot load.
- Dashboard, Data Quality and Model Performance display the existing saved aggregate
  evidence, not live predictions. The performance page explicitly labels this as
  previously computed evaluation of the preserved local cleaned_v1 model.
- Aggregate/schema/chart checksum verification remains mandatory. Only the model's
  presence/checksum is excluded from aggregate-page verification. Inference itself
  still requires all artifact/source checksums and exact saved package versions.
- Deliberately introduced quality issues and reused-test limitations remain disclosed.
- No model, private applicant data, audit records, secrets or environments are included.

Verification: three unittest regression tests pass, covering all six pages without
any model, both synthetic demo form flows, disabled submission/no prediction,
removal of stale results, strict inference failure, and rejection of corrupt report
artifacts. Tests use temporary aggregate-only copies; no local model is moved.
Preserved local model checksum validation and both Yes/No cases with computed
influences also pass. No model/evaluation was retrained or recomputed.

Command:

```sh
streamlit_app/.venv/bin/python -m unittest discover -s streamlit_app -p test_public_showcase.py
```

Earlier Linux ARM64 wheel-install/rendering results are recorded in
`streamlit_deployment_status.md`. These new regression tests ran on macOS Python
3.14.6. Actual Community Cloud execution and browser visual checks remain pending.

## Exact remaining manual step

The owner chose to complete the Streamlit account form themselves. No signed-in
Streamlit connection is available to this agent. After the fixes are pushed:

1. Sign in at https://share.streamlit.io/ using the GitHub account that can access
   `shahadkz3/LoanWise`.
2. Click **Create app** → **Yup, I have an app**.
3. Set repository **shahadkz3/LoanWise**, branch **main**, main file
   **streamlit_app/app.py**.
4. In **Advanced settings**, choose **Python 3.14**. Do not add credentials or
   application secrets. Existing `streamlit_app/requirements.txt` supplies the pins.
5. Request URL slug **cds4003-loanwise-intelligence**, if available. Availability
   and the resulting URL have not been verified; do not assume it is reserved.
6. Click **Deploy**. No model upload or dataset download is needed for this mode.
7. Set the intended public viewer access. Test the assigned URL while signed out.
   Open all six pages and confirm Assessment says **Predictions unavailable**;
   demo buttons populate inputs only. Saved metrics remain historical evidence.
8. Send the actual assigned URL and any build error text for hosted verification.
   Never send secrets. Update README's live-link placeholder only once verified.

The dataset/model permission question remains open for any future live-inference
release; it no longer prevents this explicitly model-free showcase deployment.
