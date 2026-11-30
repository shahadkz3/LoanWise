# LoanWise — Loan Repayment Risk Prediction

**A local university website showcase. No deployment or paid service is required.** The existing Python/FastAPI backend and React/TypeScript/Vite frontend run on this Mac without AWS credentials, Docker or Cognito sign-in.

Start with the **[showcase guide](docs/showcase_guide.md)** for startup/shutdown, the six-page presentation order, both synthetic predictions and simple troubleshooting.

## Start locally

Open two terminals from the project root.

Backend:

```sh
cd /Users/shahadalzarooni/Desktop/LoanWise
LOANWISE_ENV=development LOANWISE_AUTH_MODE=local-development LOANWISE_API_PORT=8000 LOANWISE_ACTIVE_MODEL_CONFIG=config/active_model.json .venv/bin/python loanwise-backend/scripts/run_api.py
```

Frontend:

```sh
cd /Users/shahadalzarooni/Desktop/LoanWise
VITE_AUTH_MODE=local-development VITE_API_BASE_URL=http://127.0.0.1:8000 npm --prefix loanwise-frontend run dev
```

Open **http://127.0.0.1:5173/**. API documentation: http://127.0.0.1:8000/docs. Stop each server with **Control-C** in its terminal. If both servers are already running, open the website directly. Both stay bound to loopback; local mode is explicitly unauthenticated.

The existing `.venv`, node_modules and private model/report artifacts are required. Git excludes installed dependencies, datasets, saved memberships, model binaries, secrets, local environments and generated reports. A fresh source checkout is not a complete artifact backup; restore authorized local artifacts separately. Missing artifacts never trigger automatic training or fabricated fallback results.

## Six-page presentation

1. **Homepage** — introduce the academic loan-review support problem.
2. **Dashboard** — distinguish modified raw rows from cleaned unique applications and observed outcomes.
3. **Data Quality** — explain introduced issues, cleaning and original/modified/cleaned findings.
4. **Applicant Assessment** — load the primary synthetic example, Continue through the form and submit for **Yes**. Load the alternative, Continue and submit for **No**. Both use real API predictions and computed directional explanations; demo buttons only populate inputs.
5. **Model Performance** — show saved validation and reused-test evidence, confusion counts and the actual saved curve.
6. **About** — summarize methodology and limitations.

The active **cleaned_v1 Random Forest** uses the same 20 original predictors plus its engineered employment indicator. Its frozen threshold is 0.50. The assessment result card shows Yes/No and computed Saabas influences while keeping numerical scores, thresholds and metadata hidden. These are model influences, not causes; the output supports human review, not loan approval/rejection.

**Additional data-quality issues were deliberately introduced for an academic cleaning demonstration.** Original data and benchmark artifacts remain preserved. Learned preprocessing fits training data only. **Evaluation on the previously used test partition** is not a fresh independent holdout. Scores are uncalibrated; historical-population transfer, uncertain units/definitions and fairness remain limitations.

## Verification and troubleshooting

All six pages passed actual-API React rendering and HTTP refresh checks. All 87 backend tests, TypeScript and production-build checks passed. Both synthetic classifications and computed explanations passed live/direct-pipeline verification. The local showcase requires no bearer tokens or external sign-in/service requests. Optional repeat check:

```sh
VITE_AUTH_MODE=local-development VITE_API_BASE_URL=http://127.0.0.1:8000 npm --prefix loanwise-frontend run verify:showcase
```

For “API unavailable,” check the backend terminal and http://127.0.0.1:8000/health, then restart with the commands above and click **Recheck**. The [guide](docs/showcase_guide.md) covers model readiness, port conflicts and sign-in/configuration messages.

**Browser visual/click/keyboard checks remain pending**; HTTP/server rendering is separate evidence. Manually walk through the presentation before class.

## Project notes

- `loanwise-backend/`: local API, frozen-model inference/explanations, offline workflows and tests.
- `loanwise-frontend/`: six connected pages, local tooling and verification scripts.
- `docs/`: [showcase guide](docs/showcase_guide.md), [active model card](docs/active_model_card.md), [cleaning documentation](docs/dataset_modification/cleaning_v1.md), [activation/rollback](docs/local_activation.md) and [checkpoint](docs/checkpoint.md).
- `loanwise-infra/`: **preserved optional future work**. Cloud/deployment work is stopped and is not part of the showcase; no service subscription, cloud setup or Docker container is needed to present.

No model retraining, deployment, paid-service subscription or Git push is part of this local showcase workflow.
