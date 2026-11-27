# Local LoanWise checkpoint

Checkpoint date: 27 November 2026 (Asia/Dubai).

## Completed stages

| Stage | Local result |
| --- | --- |
| 1 | Three-part architecture, scoped plan and project instructions. Infrastructure remains a proposal, with no customer-managed VPC requirement. |
| 2 | Read-only inspection: 307,511 rows, 122 columns; source checksum preserved. |
| 3 | Documented 20-feature schema/decisions, deterministic saved 70/15/15 partitions, training-only preprocessing and missingness handling. |
| 4 | Dummy prior, Logistic Regression and resource-limited Random Forest pipelines; actual validation comparisons and six-threshold review. |
| 5 | Random Forest and threshold 0.5 frozen before final test evaluation; model card and real aggregate results. No later reselection. |
| 6 | Loopback-only, unauthenticated FastAPI service with seven routes, offline aggregates, validated inference and unavailable-artifact states. |
| 7 | Five-page React/TypeScript/Vite frontend using actual backend contracts; schema form, synthetic demo, zero/null-safe inputs, real metrics and saved chart. |
| Interface follow-up | Shorter copy, collapsed Technical details, simplified result card and responsive CSS refinements. Application/model behavior preserved. |

## Automated and source-level evidence

- Backend: 32 tests passed during Stage 6, including API/direct-pipeline parity, exact-once preprocessing, validation, zeros/nulls, missing artifacts and saved-metric parity.
- Frontend: TypeScript and production builds passed, most recently after responsive CSS changes.
- Integration: all five React page components rendered against actual API responses; all five page-refresh URLs returned entry HTML; actual CORS preflight/POST, a synthetic prediction and a 422 validation error passed.
- Demo result remained approximately 0.6167504675, displayed 0.6168, threshold 0.50, review flag true. Inputs are synthetic, not an applicant record.
- Presentation preservation checks confirmed unchanged validation/API source, schema, demo inputs, saved metrics, model binaries, data and split membership.
- Responsive review inspected active CSS at 390px, 768px and 1440px. Phone uses collapsible navigation, one field column, result below form and no sticky result; tablet uses collapsible navigation and non-sticky result below the form; desktop rules were preserved.

Generated evidence remains local/ignored in `reports/` and `loanwise-frontend/.verification/`. This document summarizes performed checks; it does not claim every earlier run was repeated during the Git checkpoint.

## Screenshot/browser review — separate status

**Pending. No screenshot-reviewed responsive layout is recorded as passed.** No browser-control tool was available, no responsive screenshots were reviewed, and no actual browser viewport/scrollWidth measurements were taken at 390px, 768px or 1440px. Browser navigation, focus/keyboard behavior, touch controls, expanded Technical details, scrolling and visual layout still need verification. CSS/source inspection and server-side React rendering cannot establish those outcomes.

## Scope of the local commit

Include source, tests, documentation, exact Python dependency pins, npm manifest/lockfile, safe editor settings and the secret-free `.env.example`. The bundled demo JSON is synthetic. The bundled precision–recall PNG is an aggregate chart from the frozen model, not model weights or applicant records; its provenance is documented.

Exclude raw/processed applicant data, `.venv`, node_modules, model/preprocessing binaries, model directory, generated reports, local environment/credential files, caches, logs and frontend builds. All ignored artifacts stay on disk. A source checkout alone does not restore private artifacts required for predictions; do not promise a self-contained backup or silently recreate models.

No remote push, publication, deployment, authentication implementation, model modification, new training or new test-set evaluation is authorized by this checkpoint. Remaining scientific limits include unresolved feature units/definitions, unestablished calibration/fairness, and unverified transfer to current or other-country applicants.
