# Local LoanWise checkpoint — active cleaned_v1

Checkpoint date: 29 November 2026 (Asia/Dubai). Commit message: `Activate cleaned_v1 with documented cleaning and explanations`.

This checkpoint records the working local source/configuration and reviewed aggregate evidence. It does not deploy, push, retrain, evaluate again or rewrite original benchmark artifacts. The earlier source checkpoint is commit `35d8c96` (`Complete local LoanWise analytics and prediction prototype`).

## Dataset versions and disclosure

**Additional data-quality issues were deliberately introduced for an academic cleaning demonstration.** The modified file remains real historical Home Credit data, not a fully synthetic population or untouched original source.

| Version | Population | Columns | Columns with missing values |
| --- | --- | --- | --- |
| Immutable original benchmark | 307,511 original applications | 122 | 67 |
| Modified raw | 308,511 rows, including 1,000 exact duplicate copies | 122 | 69 |
| Cleaned derivative | 307,511 unique applications | 122 original + one employment indicator | 72 |

Original source: `data/original/application_train.csv`; modified raw: `data/raw/application_train.csv`; derivative: `data/processed/application_train_cleaned.csv`. All remain local/ignored and unchanged. Their SHA-256 values are respectively `52e96b895b1112e1c853f670e58372719c8441c5ed1c57ac2f7fad559d784f5f`, `c0a2cf365bc723026ae529d2d8ebb5be433beaf5a0e357b2d4092fb2af746513`, and `470154e05f541c9b258dc30210e3cbcc145fefe7311ce2b58f6261ca07a69d23`.

## Cleaning and training

Cleaning removed 1,000 exact duplicates and found zero conflicting applicant IDs. It corrected 2,000 category labels, parsed 2,000 formatted numerical values, changed 600 invalid negatives and 400 documented extreme markers to missing, and handled 55,374 employment placeholders with their indicator retained. Legitimate zeros and negative relative days survive. No backup/audit values restored missing observations; no global imputation was performed. Missing cells: modified all rows 9,190,558; retained before correction 9,160,465; cleaned 9,216,839. Unknown codes, units/currency/payment-period uncertainty and some meanings remain unresolved.

Separate `cleaned_v1` training reused the original ordered memberships, unchanged TARGET labels, original 20 predictors and classifier settings. The stored employment flag was preserved once. Learned imputation, encoding and scaling fitted training X only. Saved pipelines have 137 transformed inputs, not 137 original form fields. No new hyperparameter or threshold search occurred. See [cleaning](dataset_modification/cleaning_v1.md) and [training](cleaned_v1_training.md).

## Frozen evaluation and active local model

**Evaluation on the previously used test partition.** It is not a fresh independent holdout. The same test applicants had already been evaluated in the original benchmark; validation was also reused.

Random Forest was frozen based on highest cleaned_v1 validation average precision, at existing threshold 0.50. Reused-test results: 46,127 applications, 3,724 TARGET=1 (8.073363%); average precision 0.142674; ROC-AUC 0.656402; precision 12.8588%; recall 55.9345%; F1 0.209105. Review workload: 16,199 (35.118260%). Confusion matrix: TN=28,287, FP=14,116, FN=1,641, TP=2,083. This is a different input/model version from the retained original benchmark, not evidence of causal cleaning benefit or established performance improvement. Dummy precision is undefined when it flags nobody; numerical zero is only the documented software convention.

The single default manifest `config/active_model.json` selects `random_forest-cleaned_v1-d9ec60fa3168`, saved preprocessing/schema, matching validation/test artifacts and Saabas settings together. Pipeline SHA-256: `d9ec60fa3168dc6ec0c626563d30b85c5d5d80466b852614b3a704c9a6be2ea6`. Missing/mismatched artifacts fail clearly, with no alternate-model fallback. Original model, splits, metrics and freeze remain preserved.

The 20-field website form uses the saved pipeline's original-input boundary; an employment placeholder becomes missing with its indicator, without reconstructing an already-cleaned indicator. Saabas maps numerical/encoded/missing-indicator channels back to original fields and reconstructs TARGET=1 output relative to the trees' training-weighted roots. Influences are model associations, not causes or SHAP values. Prediction remains available on genuine explanation failure with an honest unavailable state. The result card shows Yes/No and computed directional influences; scores, threshold and metadata remain hidden there.

Live synthetic demonstrations after activation: primary score 0.5974208833 → Yes; alternative 0.2831305649 → No; both have three computed influences. Optional-missing and employment-placeholder cases also matched direct pipeline use. Maximum observed reconstruction error was about 3.5e-15. Demo buttons populate inputs and clear results; POST /predict computes every result. No applicant records or browser persistence of submitted financial details are included.

Dashboard now labels modified raw/cleaned populations and target denominators separately. Data Quality retains original/modified/cleaned findings. Model Performance reads actual saved cleaned_v1 results and a provenance-matched chart, with the original benchmark separately labelled. About describes the active modified-data cleaning/training/inference workflow and disclosure.

## Startup and rollback

From the project root, use separate terminals:

```sh
LOANWISE_ACTIVE_MODEL_CONFIG=config/active_model.json .venv/bin/python loanwise-backend/scripts/run_api.py
npm --prefix loanwise-frontend run dev
```

Frontend `http://127.0.0.1:5173/`; API documentation `http://127.0.0.1:8000/docs`. After stopping the current API, explicit original-model rollback is:

```sh
LOANWISE_ACTIVE_MODEL_CONFIG=config/original_model.json .venv/bin/python loanwise-backend/scripts/run_api.py
```

Clear any previously exported individual model/schema/card/metadata path overrides before switching bundles. Restore cleaned_v1 by restarting with `config/active_model.json`. See [activation/rollback](local_activation.md), [current local model card](active_model_card.md) and [authentication](authentication.md). Explicit unauthenticated development remains loopback-only; production requires Cognito and cannot enable that bypass. Real AWS sign-in remains unverified.

## Performed verification — automated/live checks

The activation stage passed 86 backend tests, including direct-pipeline parity, Saabas mapping/reconstruction, zeros/missing/unseen inputs, failure and exact-threshold fixtures, matching reports, no silent fallback, authentication guards and explicit original rollback. Existing local port-8000/5173 services were checked, not only newly created mock applications.

Frontend activation, actual-API integration, Data Quality, redesign, classification, authentication and live-explanation checks passed, along with TypeScript and production build. Those checks cover real API responses rendered by React, both synthetic Yes/No cases, saved chart/metric provenance, HTTP routes/CORS, error states and no numerical result-card details. Activation verified 62 protected data/model/report/schema/preprocessing/dependency files unchanged. This Git checkpoint separately verifies the preserved artifact checksums and performs staged-file exclusion, size and secret reviews; it does not claim the application suite was rerun merely to make a commit.

## Screenshot/browser review — separate, pending

**No screenshot-reviewed responsive layout is recorded as passed.** Browser-control tools were unavailable. Previous CSS/source review at 390px, 768px and 1440px and current server rendering/HTTP checks do not establish rendered layout, measured horizontal overflow, keyboard/focus behavior, touch controls, expanded details or scrolling. Desktop/mobile visual and browser-interaction verification remains pending. Local Cognito fixtures do not establish real AWS sign-in. Cloud/container packaging and AWS integration for this active manifest remain unverified; no deployment occurred.

Scientific limits remain: reused evaluation populations, deliberately introduced missingness, uncertain units/definitions, class weighting and unestablished calibration, demographic proxies/fairness, and unverified transfer to current or other-country applicants. Predictions support human review, not loan approval/rejection.

## Checkpoint contents and exclusions

Included: relevant local backend/frontend source, tests, active/original safe configuration manifests, documentation, exact dependency manifests/lockfile, placeholder-only environment examples, synthetic demonstration inputs and aggregate chart assets. Reviewed byte-identical aggregate evidence snapshots are in [checkpoints/cleaned_v1](checkpoints/cleaned_v1/README.md), with source checksums; original generated reports are not modified or force-added.

Excluded: all original/modified/cleaned applicant datasets, row-level audit manifest, saved membership IDs, model/preprocessing binaries and model directory, generated `reports/`, installed dependencies (`node_modules`), `.venv`, local environments/secrets/credentials, caches, logs and builds. Dependency manifests/lockfiles are included; installed dependency trees are not. A checkout is not a complete private-artifact backup: restore authorized model/report/data artifacts separately. Missing files never trigger automatic retraining or fabricated fallback.

Earlier AWS-infrastructure preparation under `loanwise-infra/`, `docs/aws_deployment_plan.md` and PNG design-reference files remain outside this commit as separate working-tree work. No unrelated changes are discarded or staged. No push or deployment is performed.
