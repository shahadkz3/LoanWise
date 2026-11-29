# LoanWise — Loan Repayment Risk Prediction

Current local workflow: **active cleaned_v1**, using deliberately modified historical data, documented cleaning, training-only learned preprocessing and a saved Random Forest at 0.50. Assessment shows Yes/No with computed Saabas influences; no score/threshold appears in its result card. See [current checkpoint](docs/checkpoint.md), [activation and rollback](docs/local_activation.md), and [active model card](docs/active_model_card.md). Earlier original-active notes below are historical.

**Additional data-quality issues were deliberately introduced for an academic cleaning demonstration. Evaluation on the previously used test partition; not a fresh independent holdout.**


Stage 8 update: configurable Cognito authentication is prepared without deployment. The local demo remains explicitly unauthenticated on loopback. Public `/health` now reports only API availability; use protected `/model-info` for readiness. See [authentication setup](docs/authentication.md) for configuration, production guards and verification limits.


A local university prototype for exploring historical repayment-difficulty data and supporting human loan review. Scores are uncalibrated, the frozen review threshold is provisional, and outputs are not lending decisions. Cognito authentication and its template are prepared locally; AWS deployment and real sign-in verification remain pending.

## Local startup

From the project root, in separate terminals:

```sh
.venv/bin/python loanwise-backend/scripts/run_api.py
```

```sh
npm --prefix loanwise-frontend run dev
```

Frontend: http://127.0.0.1:5173/ · API documentation: http://127.0.0.1:8000/docs

The working local environment already contains dependencies and private model/report artifacts. On another checkout, install Python dependencies into a compatible project `.venv` from `requirements.txt` and frontend dependencies using `npm --prefix loanwise-frontend ci`. Restore authorized private data/model/report artifacts separately; they are deliberately excluded from Git. Missing artifacts produce explicit unavailable states. Do not regenerate models or reevaluate the test set merely to start the application.

## Project structure

- `loanwise-backend/`: FastAPI service, offline data/model workflows and tests.
- `loanwise-frontend/`: React/TypeScript/Vite interface, locked dependencies and integration checks.
- `loanwise-infra/`: separate AWS preparation in the working tree, excluded from this local activation checkpoint; no cloud deployment.
- `docs/`: architecture, feature decisions/schema, model card, local commands and verification status.
- Local-only ignored directories: `.venv/`, `data/raw/`, `data/processed/`, `models/`, `reports/`, frontend dependencies/builds and verification output.

## Completed work and verification

Stages 1–6 cover architecture, read-only inspection, leakage-safe preparation, training/validation, frozen final test evaluation and the local API. Stage 7 implements all five frontend pages with actual API data, schema-driven inputs, synthetic demo labelling, error states and no browser storage of financial inputs. Readability polish and phone/tablet CSS refinements are included.

Current activation checks: 86 backend tests passed; frontend TypeScript and production builds passed; actual-API React server rendering, page-refresh HTTP routes, CORS, demo prediction and validation-error checks passed. The current synthetic primary returns Yes and the alternative No with real computed influences; verification scores are 0.597421 and 0.283131 respectively, hidden in the result card. The original benchmark score 0.6168 is historical. Historical final test metrics are documented in the model card; models were not retrained or tuned during interface work.

**Screenshot-reviewed responsive layout: pending, not passed.** CSS rules were inspected at 390px, 768px and 1440px without browser-control tools. No screenshots or rendered-browser measurements were reviewed. Browser navigation, keyboard/touch interaction, visual layout and measured horizontal overflow remain unverified. Automated API/server rendering is separate evidence and does not replace browser checks.

See [checkpoint verification](docs/checkpoint.md), [local backend](docs/local_backend.md), [local frontend](docs/local_frontend.md), [model card](docs/model_card.md), and [implementation plan](docs/implementation_plan.md).

This checkpoint is local source control, not a backup of ignored private artifacts. No push, publication or deployment is part of it.
