# Data Quality: modified-data cleaning integration

Current local activation: **cleaned_v1** now supplies predictions, corresponding Saabas explanations and saved Model Performance results. Dashboard labels modified/cleaned populations; Data Quality retains original-source distinctions. Earlier original-active statements below are historical. See [local activation and rollback](local_activation.md) and [current local model card](active_model_card.md).

The Data Quality page now shows three separate populations from saved aggregate reports. Dashboard, prediction model, individual explanations, saved memberships and Model Performance remain the **original-data benchmark**. The current model was not trained on this cleaned derivative. A shared workspace notice makes this distinction visible without changing those results.

Additional data-quality issues were deliberately introduced for an academic cleaning demonstration.

## Source and API contract

The backend loads `reports/modified_dataset/cleaning_v1/20261129T092549_a909a8d5/cleaning_report.json` and `missing_values.csv` once at startup. `LOANWISE_CLEANING_RUN_ID` optionally selects another compatible saved run within `reports/modified_dataset/cleaning_v1/`. Restart the backend after changing artifacts or configuration. This integration does not run the cleaner, refresh original reports or read applicant CSVs during requests.

`GET /data-quality` preserves its original envelope and `data.stage_2`, `data.stage_3` and interpretation. It adds `data.modified_workflow` containing:

- `status`, disclosure, benchmark context and saved run/rules identifiers.
- `modified_before`: source dimensions, duplicate excess, actual missingness and population.
- `cleaning`: grouped correction counts plus the report's detailed counters.
- `cleaned`: retained dimensions, indicator count, missingness, unresolved unknown codes and issues.
- `missing_values`: all original columns plus the indicator, with separate raw and cleaned counts/percentages. Raw values for the added indicator are null, not invented observations.
- `provenance`: source and aggregate-artifact checksums.

JSON/CSV column lists, per-column counts and percentages, missingness totals, shape/deduplication checks and original-benchmark provenance are cross-checked. Missing or inconsistent cleaning artifacts produce `status: unavailable` and an actionable message, with no substitute modified-data counts. Original-source fields remain available. Legacy backend responses without the new field render the same honest unavailable state. Existing authentication protection is unchanged.

The model/report distribution used in a future cloud deployment must include the versioned cleaning reports to enable this extension. Without them, the extension is unavailable; original benchmark artifacts are not relabelled as new results. The new backend module is included in the existing container/source packaging allowlists; no AWS template or resource was changed.

## Verified saved findings

| Population | Rows | Columns | Columns with missing values | Missing cells |
| --- | ---: | ---: | ---: | ---: |
| Original-source benchmark | 307,511 | 122 | 67 | See retained original-source details |
| Modified raw, including duplicates | 308,511 | 122 | 69 | 9,190,558 |
| Retained before corrections | 307,511 | 122 | See per-column report | 9,160,465 |
| Cleaned derivative | 307,511 | 122 original + 1 employment indicator | 72 | 9,216,839 |

Cleaning removed 1,000 exact duplicates, found zero conflicting records, corrected 2,000 category labels, parsed 2,000 formatted numeric values, changed 600 invalid negatives and 400 documented extreme markers to missing, and handled 55,374 employment placeholders with their indicator retained. Grouped totals are calculated from saved counters, not literal frontend replacement statistics.

The increase of 56,374 missing cells on the same retained population reflects 55,374 employment placeholders and 1,000 invalid/extreme values marked missing. No imputation was performed. Learning imputation remains deferred to training-only preprocessing. Unknown codes, original units/currency/payment-period uncertainty and unverified field meanings remain explicit. The original 67-column finding is in a separate historical-source expander, not reused for the modified/cleaned populations. Detailed missingness remains searchable and keyboard-accessible.

## Local use

From the LoanWise root, use separate terminals:

```sh
.venv/bin/python loanwise-backend/scripts/run_api.py
npm --prefix loanwise-frontend run dev
```

Backend: `http://127.0.0.1:8000`, documentation: `http://127.0.0.1:8000/docs`, page: `http://127.0.0.1:5173/data-quality`. The existing explicitly labelled loopback-only local unauthenticated mode and Cognito settings are unchanged. See [authentication.md](authentication.md) for production fail-closed requirements.

## Verification

On 29 November 2026:

- All 66 backend tests passed, including six new cleaning-report/API regressions: real saved totals and per-column values, legacy equality, startup caching, absent reports, corrupt report/CSV provenance, artifact-derived grouping and safe run paths.
- The actual existing backend was identified and restarted to load the integration. A new `npm --prefix loanwise-frontend run verify:data-quality` check compared its response and actual React-rendered page with saved reports, including missing-report and legacy-response fixtures.
- Original-source API fields and Dashboard output were checked against their saved envelopes. No dataset, model, split or original report was regenerated.

Frontend integration, classification, authentication, redesign, live-explanation checks and production-build results are recorded with the completed verification below. Browser-control tools are unavailable: server rendering and HTTP checks do not verify CSS rendering, interactive filters, keyboard operation or visual layouts. Desktop/mobile visual review remains pending for this integration.

Completed checks: frontend `verify:data-quality`, `verify:integration`, `verify:redesign`, `verify:classification`, `verify:auth` and `verify:live-explanations` passed; TypeScript and Vite production build passed. All nine offline infrastructure/packaging tests passed after including the new backend module in packaging allowlists. The actual demo still returns score 0.6167504674806955 (display-rounding 0.6168), threshold 0.50, review flag Yes, and three available influences; no numeric prediction details were added to the result card. No AWS integration or browser visual test is claimed.
