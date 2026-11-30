# LoanWise local showcase guide

LoanWise is a **local university website showcase**. It runs on this Mac using the existing Python environment, saved cleaned_v1 pipeline and Vite frontend. **No AWS credentials, Cognito sign-in, Docker, deployment, account subscription or paid service is needed.** Existing infrastructure files are preserved as optional future work; further cloud/deployment work is stopped.

## Start the showcase

If the website is already working at the URLs below, use those running servers. Otherwise open two terminals and keep both open during the presentation.

**Terminal 1 — backend:**

```sh
cd /Users/shahadalzarooni/Desktop/LoanWise
LOANWISE_ENV=development LOANWISE_AUTH_MODE=local-development LOANWISE_API_PORT=8000 LOANWISE_ACTIVE_MODEL_CONFIG=config/active_model.json .venv/bin/python loanwise-backend/scripts/run_api.py
```

**Terminal 2 — frontend:**

```sh
cd /Users/shahadalzarooni/Desktop/LoanWise
VITE_AUTH_MODE=local-development VITE_API_BASE_URL=http://127.0.0.1:8000 npm --prefix loanwise-frontend run dev
```

Open **http://127.0.0.1:5173/**. API documentation is at http://127.0.0.1:8000/docs. These commands explicitly select local unauthenticated development, keep both servers on loopback, and use the active cleaned_v1 manifest. No cloud configuration is required. Use the Vite development command above for the presentation; production builds retain hosted authentication guards.

The existing `.venv`, node_modules, local models and report artifacts must remain on this Mac. Startup loads saved artifacts; it does not clean data, train or evaluate models. On a new checkout, restore authorized private model/report artifacts and recreate dependencies separately; Git does not contain those private artifacts. Do not regenerate or retrain merely to start the showcase.

## Stop the servers

Press **Control-C in Terminal 2** to stop the frontend, then **Control-C in Terminal 1** to stop the backend. Closing the browser does not stop either process. No cloud cleanup or Docker command is needed.

For servers started in an older terminal, identify the listeners first:

```sh
lsof -nP -iTCP:8000 -sTCP:LISTEN
lsof -nP -iTCP:5173 -sTCP:LISTEN
```

Check a listed process with `ps -p <PID> -o command=`. If it is the LoanWise server you intend to stop and its terminal is unavailable, use `kill <PID>` with that verified PID. Leave unrelated processes alone. If a port is already used by a working LoanWise instance, opening the website is sufficient; do not start a second copy.

## Page-by-page presentation order

| Order | Page and route | What to explain |
| --- | --- | --- |
| 1 | Homepage `/` | LoanWise explores repayment-difficulty patterns and supports human review. Use “Open workspace” or the dashboard button. The public homepage loads even when the backend is stopped. |
| 2 | Dashboard `/dashboard` | Show separate modified raw rows (308,511, including duplicate copies) and cleaned unique applications (307,511). Explain TARGET=1 as repayment difficulties under the historical definition; the displayed rate is an observed outcome, not a prediction. There are 20 original predictors and one separate engineered employment indicator. |
| 3 | Data Quality `/data-quality` | Explain deliberate academic modifications and documented cleaning: duplicate removal, category/numeric parsing, invalid/extreme markers changed to missing, employment indicator preserved. Show modified/cleaned missingness and the separate original-source details. Original 67, modified 69 and cleaned 72 columns with missing values describe different versions. |
| 4 | Applicant Assessment `/assessment` | Demonstrate both synthetic examples using the steps below. Only submission computes a real prediction and individual explanation. |
| 5 | Model Performance `/model-performance` | Show actual saved validation comparisons and the separately labelled reused-test results. Open detailed results for confusion counts and the saved precision–recall chart. Explain false positives as extra review workload and false negatives as missed difficulties. |
| 6 | About `/about` | Summarize modified data → cleaning → training-only preprocessing → saved Random Forest → Yes/No prediction and Saabas influences. End with the academic purpose and limitations. |

## Demonstrate both predictions

1. Open **Applicant Assessment** and choose **Load demo example**. The synthetic-example notice appears; no prediction is shown yet.
2. Choose **Continue** through **Loan & income**, **Employment & assets**, and **Application history**. Back/Continue preserve entered values; unknown optional fields remain blank.
3. Click **Predict repayment difficulties**. The current saved model returns **“Repayment difficulties predicted: Yes”**, with three computed directional influences.
4. Choose **Load alternative demo**. This replaces the form values, resets to the first step and clears the previous result. Continue through the steps and submit again.
5. The current saved model returns **“Repayment difficulties predicted: No”**, also with three computed influences.

These are synthetic demonstration inputs, not real applicant records. Demo buttons populate fields only; all results come from the API. Scores, thresholds and model metadata stay hidden in the result card. Individual influences describe how the model moved relative to its training-weighted starting point; they are not causes or universal financial rules. Missing inputs are described as missing. If an explanation genuinely fails, the valid prediction remains with the honest unavailable message; never substitute an invented explanation.

## Disclosures and evaluation limits

**Additional data-quality issues were deliberately introduced for an academic cleaning demonstration.** The original backup and modified raw CSV remain unchanged; cleaning writes a separate derivative. Learned imputation/encoding/scaling fitted training data only. The current cleaned_v1 model and original benchmark remain separately preserved.

**Evaluation on the previously used test partition.** These applicants were already evaluated in the original benchmark; this is not a fresh independent holdout. Results are historical academic evidence. Scores are uncalibrated, the frozen threshold is provisional, units/definitions and fairness/transfer limits remain unresolved, and excluding direct demographic attributes does not prove fairness. Yes/No supports review, not automatic loan approval or rejection; a No is not a repayment guarantee.

## Troubleshooting “API unavailable”

- Keep both server terminals open. Confirm Terminal 1 started without an error, then open http://127.0.0.1:8000/health. Expected: `{"api":{"available":true}}`. This confirms API availability only.
- If health cannot connect, restart the backend with the exact Terminal 1 command. Use the project root and `.venv/bin/python`. If the port is busy, identify its process as described above.
- If health works but prediction does not, open http://127.0.0.1:8000/model-info. It should report `status: ready` and `random_forest-cleaned_v1-d9ec60fa3168`. Missing/mismatched model/report artifacts produce clear unavailable errors; restore the existing authorized artifacts and restart. Do not retrain or fabricate results.
- Restart the frontend with the exact Terminal 2 command so its API URL is `http://127.0.0.1:8000` and mode is `local-development`. Open the website at `127.0.0.1:5173`, refresh, and use **Recheck** in the top bar. Re-submit a demo to replace an old result after a restart.
- If a sign-in/configuration screen appears, restart both servers with the explicit local commands above. No AWS credentials or Cognito settings need to be supplied. Keep production authentication protections intact.
- Detailed error reports can be checked in the backend terminal or http://127.0.0.1:8000/docs. Do not enter personal financial information for troubleshooting; use the synthetic buttons.

## Verified readiness and remaining manual check

On 29 November 2026, all six React page components rendered using actual local API responses and all six refresh URLs returned HTTP 200. The live backend reported unauthenticated local mode; frontend checks used local-development mode with no bearer token, no OIDC login and no external fetch requests. Both synthetic Yes/No examples returned computed explanations. Live scores matched direct saved-pipeline use, and Saabas reconstruction/directions were independently checked. No model behavior, data, metrics or infrastructure changed.

All **87 backend tests** passed, including a local-mode regression with an empty cloud/credential environment, disabled network connections and a forbidden Cognito key lookup. TypeScript and production-build checks also passed; the presentation still uses `npm run dev`. All 62 protected model/data/report files and 38 optional infrastructure files retained their checksums.

**Browser visual/click/keyboard verification remains pending** because no browser-control tool is available. HTTP and server-rendering checks do not establish actual browser layout or interaction. Before presenting, manually open the six pages, click both demonstrations, expand Technical details, and check the intended projector/window size. This is a presentation check, not cloud work.

Repeat the optional local-only checks with the servers running:

```sh
VITE_AUTH_MODE=local-development VITE_API_BASE_URL=http://127.0.0.1:8000 npm --prefix loanwise-frontend run verify:showcase
.venv/bin/python loanwise-backend/scripts/verify_active_model.py
```
