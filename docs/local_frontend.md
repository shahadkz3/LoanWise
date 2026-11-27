# LoanWise local frontend — Stage 7

Implemented a local React + TypeScript + Vite workspace in `loanwise-frontend/`. It uses the existing Stage 6 API directly, without changing backend code, the feature schema, model behavior, raw data, saved splits or model binaries. There is no login, authentication, deployment or AWS integration.

## Exact startup commands

Use separate terminals, starting from the project root:

```sh
cd /Users/shahadalzarooni/Desktop/LoanWise
.venv/bin/python loanwise-backend/scripts/run_api.py
```

In the second terminal:

```sh
cd /Users/shahadalzarooni/Desktop/LoanWise
npm --prefix loanwise-frontend run dev
```

Dependencies are already installed. For a fresh checkout, install the exact locked frontend dependency tree with:

```sh
npm --prefix loanwise-frontend ci
```

- Frontend: **http://127.0.0.1:5173/** (redirects to Dashboard).
- Dashboard: `http://127.0.0.1:5173/dashboard`
- Data Quality: `http://127.0.0.1:5173/data-quality`
- Applicant Assessment: `http://127.0.0.1:5173/assessment`
- Model Performance: `http://127.0.0.1:5173/model-performance`
- About: `http://127.0.0.1:5173/about`
- API: `http://127.0.0.1:8000`
- API documentation: `http://127.0.0.1:8000/docs`

Both launchers bind only to **127.0.0.1**. Vite uses port **5173 with strictPort**, so it will not silently switch to an origin outside the backend's CORS allowlist. Stop each process with Control-C. The verification-owned servers were stopped after checks; start them with the commands above for use.

## API configuration

`loanwise-frontend/.env.example` contains the public setting, without secrets:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000
```

This is also the local default, so the supplied setup works without creating another file. To override it, copy `.env.example` to ignored `.env.local` and edit the value, then restart Vite:

```sh
cp loanwise-frontend/.env.example loanwise-frontend/.env.local
```

Vite exposes `VITE_*` values in the browser build. Do not put secrets, tokens or applicant details there. If changing the backend port, set the existing `LOANWISE_API_PORT` and the matching frontend URL. The current backend already allows both `http://127.0.0.1:5173` and `http://localhost:5173`; no CORS change or proxy was needed. CORS does not implement authentication.

## Pages and actual data bindings

| Page | Backend contracts and behavior |
| --- | --- |
| Dashboard | `GET /dashboard`: source application totals, observed TARGET=1 rate, target counts/distribution, original column counts and numerical/text column distribution. Every chart is derived from returned aggregates. Population and denominators explicitly refer to historical labelled source rows/columns, not a live portfolio. |
| Data Quality | `GET /data-quality` plus `/dashboard`: original dimensions, all-column missingness with search/filter, separate identifier/full-row duplicate findings, employment sentinel treatment, actual retained/removed counts and saved preparation partition summaries. Stage 2 source findings and Stage 3 feature-copy results are clearly separated. |
| Applicant Assessment | `GET /feature-schema` plus `/model-info`; `POST /predict`: all 20 schema fields, required/optional status, original names/units, grouped sections, catalogued selects, documented uncertainty and dictionary source. No source applicant records are exposed. |
| Model Performance | `GET /model-performance` plus `/model-info`: all three validation comparisons, a separate final-test section, actual confusion matrix/workload, metric definitions and dummy reference. No model is scored on a partition or reevaluated by the frontend. |
| About | `/model-info` plus `/feature-schema`: business purpose, source link, method/technology summary, academic/local scope and actual model-card limitations returned by the backend. |

The sidebar connects all five pages with React Router. Vite dev/preview history fallback serves page refresh URLs. No fake login, account, company logo or certification is shown. An API/model status indicator can be rechecked; data pages expose retry actions and honest loading/empty/error states. Missing API/report/model information is never replaced by invented values or simulated predictions.

## Assessment behavior and privacy

- Required fields come from the API schema, currently `NAME_CONTRACT_TYPE`, `AMT_INCOME_TOTAL`, and `AMT_CREDIT`; all remaining fields are optional.
- Blank optional inputs are sent as **null**, and valid numeric/binary **zero** remains 0. Strict parsing rejects invalid numeric strings and non-finite values. Categories come from the actual API catalog; no guessed category meanings or applicant answers are added.
- Relative-day signs and amounts remain in original units. Fields marked unverified display that uncertainty. No AED, annual/monthly period, car-age unit or opaque employer-code meaning is inferred. Original unit uncertainty is a documented limitation, not solved by UI validation.
- The form calls the backend once per submission; preprocessing remains entirely in the existing saved backend pipeline. There is no client-side model, threshold control, imputation or invented feature explanation.
- The result shows **Model score**, the review threshold, and “Additional review suggested” or “No review flag”, with one concise uncalibrated/review-support explanation. Versions and detailed interpretation are under **Technical details**. No-flag results are not described as repayment guarantees.
- Editing any input clears the previous result. Demo and clear buttons also clear stale results/errors. Fields/actions are disabled during an in-flight request; navigation aborts the pending client request.
- Inputs/results stay in React memory only: no localStorage, sessionStorage, IndexedDB, cookies, URL parameters, analytics or request-body logging. Browser autocomplete is disabled on the assessment form. Navigating away or refreshing clears its state; no durability is promised.
- “Load demo example” uses an unchanged copy of the backend's **synthetic** demonstration JSON. It is explicitly labelled and does not submit automatically. Its arbitrary original-scale amounts are not a statement about any actual applicant or a specific currency/period.
- Local and backend validation errors are mapped to field labels, with an error summary and input links. Backend/model unavailability gives actionable messages rather than a fallback score.

## Saved precision–recall chart

`src/assets/test-precision-recall.png` is a byte-identical copy of the actual Stage 5 aggregate chart `reports/figures/test_precision_recall.png`. `src/data/saved-chart.json` records its source/hash and frozen model version. The page displays it only when `/model-info` identifies that version; otherwise it shows an unavailable state. The chart is not reconstructed from AP, precision, recall or another single summary metric. It is labelled as saved final-test evidence and links to its full-resolution image. No individual scores or applicant records were copied.

## Design and accessibility implementation

The interface uses a navy sidebar, off-white workspace, white cards and teal accents, system-font typography, restrained outline navigation icons and labelled charts/tables. CSS provides desktop, intermediate and narrow-screen layouts, a collapsible mobile navigation region, stacked form/result layouts and horizontal table scrolling. Keyboard-oriented implementation includes a skip link, active navigation semantics, visible focus states, labelled inputs/fieldsets, error associations, focused error/result summaries and focusable scrolling tables. Loading and status updates have live-region semantics. Reduced-motion preferences are respected.

These are implemented behaviors, **not a completed browser accessibility or visual audit**. Desktop/narrow-screen rendering and keyboard interactions still need browser verification below.

## Dependencies and files

Pinned stable versions: React/React DOM **19.3.1**, React Router DOM **7.18.7**, TypeScript **7.0.2**, Vite **8.4.0**, `@vitejs/plugin-react` **6.3.0** and compatible React type packages. Checked against the installed Node **24.21.0** and npm **11.19.0**. `package-lock.json` retains all resolved dependencies; installation reported zero vulnerabilities. No existing Python dependencies were changed.

Main files:

- `package.json`, `package-lock.json`, `tsconfig.json`, `vite.config.ts`, `index.html`, `.env.example` and frontend `.gitignore`.
- `src/App.tsx`, `main.tsx`, `styles.css`: navigation, local status, page shell and responsive styles.
- `src/api.ts`, `types.ts`, `components.tsx`, `form.ts`: actual API types/client, request states, shared UI and schema-to-payload validation.
- `src/pages/`: five page components.
- `src/data/demo.json`, `saved-chart.json` and `src/assets/test-precision-recall.png`: labelled synthetic inputs and aggregate chart provenance.
- `scripts/verify-integration.mjs`, `src/integration-render.tsx`: actual-API React rendering, form contract and HTTP integration checks. The verification entry is not imported into the browser bundle.
- Generated `node_modules/`, `dist/`, `.verification/`, local environment files and helper runtime files are ignored. No backend Python source was edited.

## Verification completed

With backend and Vite running:

```sh
npm --prefix loanwise-frontend run typecheck
npm --prefix loanwise-frontend run build
npm --prefix loanwise-frontend run verify:integration
```

Passed:

- TypeScript strict checks and production build.
- Real React server rendering of all five page components using responses fetched through the actual frontend API client from the running Stage 6 backend.
- All five fresh page URLs return the Vite entry HTML, supporting browser refresh routing.
- All 20 schema inputs appear in the rendered form; required inputs, zero values, optional nulls and local invalid inputs were checked.
- A real synthetic POST returned score approximately **0.6167504675**, threshold **0.5**, `review_flag=true`, the expected frozen version and uncalibrated score kind.
- A real invalid POST returned HTTP **422** with errors for invalid `AMT_CREDIT` and unexpected `TARGET`; frontend error parsing identified the fields.
- Actual CORS OPTIONS preflight and POST from `http://127.0.0.1:5173` returned the correct allow-origin header.
- Saved chart bytes/hash match the original and model version matches the API; actual dashboard counts/test confusion counts appeared in rendered output.
- Backend source, existing Python requirements, schema, dataset, splits, preprocessing, model binaries and frozen selection/metadata were verified unchanged. No model reevaluation/tuning, authentication or deployment occurred.

Detailed generated results: `loanwise-frontend/.verification/integration.json` (ignored).

## Remaining verification limit

**Desktop/narrow-screen visual verification and real browser interaction/keyboard testing are pending.** No browser-control tool was available in this session. Server rendering and HTTP checks do not establish that CSS, click/focus behavior, client-side navigation or responsive layouts were visually correct in a browser. Open the local URL and check desktop and approximately 375px-wide layouts, navigation/menu, table scrolling, loading/error states, schema form, demo submission and error focus before treating browser QA as complete.

For a local production-build preview, stop the dev frontend first (same CORS-approved port), then run:

```sh
npm --prefix loanwise-frontend run build
npm --prefix loanwise-frontend run preview
```

Preview remains `http://127.0.0.1:5173/` and still needs the local backend. Stop after Stage 7; authentication, public deployment and AWS resources remain unimplemented.

## Readability polish

Presentation was shortened after Stage 7: compact assessment sections, shorter page context, and native collapsed **Technical details** expanders for raw field names, definitions/sources, versions and methodology. Labels, required/optional status, essential original units and unresolved unit warnings remain visible. The result card uses one concise explanation rather than repeated banners. Form fields, payload validation, API contracts, metric values, synthetic inputs and model artifacts are unchanged.

TypeScript, production build and actual-API frontend integration checks passed after polishing. The same synthetic example still returns **0.6167504675** (displayed **0.6168**), review flag **true** (“Additional review suggested”), threshold **0.50**. Checks also verify all 20 fields remain present, field metadata is inside collapsed expanders, and validation/CORS behavior is unchanged. Existing local servers were reused rather than replaced. Visual/browser-interaction verification remains pending; no browser-control tool was available.

## Responsive CSS review: 390px, 768px and 1440px

No browser-control tool was available for this review. The following records active CSS rules and intended layout, **not measured browser dimensions or screenshots**:

| Width | CSS-reviewed behavior |
| --- | --- |
| **390px** | In-flow header with collapsible navigation; one form-field column; result follows the form in DOM/grid order; no sticky result. Buttons, controls and Technical details have at least 44px height. Numeric controls use 16px text to avoid small-text input zoom on phones. |
| **768px** | Collapsible navigation replaces the fixed wide sidebar, giving the workspace full width. Form fields remain in two columns, with the result below the form and non-sticky. |
| **1440px** | Existing fixed navy sidebar, desktop field columns and side-by-side assessment/result layout are preserved. The new rules apply only at 900px and below. |

Shrinking grid children, bounded controls, wrapping technical text/legends and container-local table scrolling address plausible page-wide horizontal overflow. Page overflow is not hidden globally, so content/focus is not silently clipped. Actual rendered overflow (`scrollWidth` versus viewport), menu interaction, scrolling, touch usability and visual appearance at all three widths remain **pending browser verification**.

Only responsive CSS and this documentation changed. Assessment markup/order, navigation state/handlers, field validation, API code, demo inputs, metrics and saved artifacts were preserved. TypeScript and the production build passed after these changes.
