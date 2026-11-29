# Cognito authentication preparation

Stage 8 is implemented locally, with no AWS resource creation or deployment. Real Cognito sign-in is **unverified** until a separately authorized deployment and browser end-to-end test. The model, threshold 0.5, predictors, datasets and saved partitions are unchanged.

## Keep using the local demo

From the project root, in separate terminals:

```sh
LOANWISE_ENV=development LOANWISE_AUTH_MODE=local-development .venv/bin/python loanwise-backend/scripts/run_api.py
npm --prefix loanwise-frontend run dev
```

With no authentication environment overrides, these remain the defaults. The API binds `127.0.0.1:8000` and Vite binds `127.0.0.1:5173`. Open `http://127.0.0.1:5173`; API documentation is `http://127.0.0.1:8000/docs`. Remove stale local VITE authentication overrides if using this mode. Do not copy placeholder examples unchanged into active environment files. The runner does not load backend `.env` files automatically; export variables in the shell.

Development bypass is explicitly labelled and accepts only loopback API clients. Keep both listeners on loopback and never reverse-proxy or tunnel this mode. Production backend configuration rejects development bypass; an AWS Lambda runtime also rejects the default bypass. Production frontend builds refuse the development mode even on localhost: use Vite development mode for the local demo, not production preview. CORS is not an authentication control.

## Infrastructure prepared, not deployed

`loanwise-infra/templates/cognito.yaml` defines only a retained Cognito user pool, no-secret browser client, managed login v2 domain, default branding and required callback/logout URL parameters. Essentials tier is explicit because managed login requires an eligible tier; review costs before deployment. Email sign-in, verified email recovery, a 12-character password policy, and administrator-created reviewers are initial defaults. Self-registration is disabled; there are no role/group-based authorization rules yet. No VPC, IAM deployment roles, API Gateway or other AWS resources are created by this template.

Only the code grant is enabled; the SPA library supplies S256 PKCE. CloudFormation has no separate switch that forces all clients to use PKCE, so retain this client integration and verify its outgoing authorization request before release. Client secret generation is disabled. Access and ID tokens last 15 minutes; refresh tokens last one day, but the current frontend deliberately does not refresh sessions automatically.

Required parameters: a unique domain prefix and exact callback/logout allowlists. Use HTTPS when hosted; loopback HTTP is for development integration only. Do not use wildcard URLs. `cognito-parameters.example.json` is placeholders, not a deploy-ready parameter file. No account or Region has been chosen. The standard prefix-domain URL output targets commercial AWS Cognito; verify service/tier/domain availability and partition-specific endpoints before any deployment outside commercial AWS.

Outputs: pool ID, public client ID, issuer, JWKS URL and managed login URL. A later deployment also needs reviewed account/Region/budget, administrator-created reviewer accounts, actual callback registration, HTTPS frontend/API hosting and CORS origins. Do not run deployment commands in this stage. User-pool deletion/replacement retains the pool; document cleanup/cost implications before deployment.

## Backend configuration and boundary

See `loanwise-backend/.env.example` (placeholders only):

| Variable | Meaning |
| --- | --- |
| `LOANWISE_ENV` | `development` locally; `production` for deployment. Unknown values fail startup. |
| `LOANWISE_AUTH_MODE` | `local-development` or `cognito`; production requires `cognito`. |
| `LOANWISE_COGNITO_ISSUER` | Exact user-pool issuer output, without trailing slash. |
| `LOANWISE_COGNITO_CLIENT_ID` | Public browser-client ID output. |
| `LOANWISE_FRONTEND_ORIGINS` | Comma-separated exact origins; HTTPS required in production. |

Cognito mode fails startup if pool/client configuration is missing or malformed. All six application/data/prediction routes require an RS256 access token: `/dashboard`, `/data-quality`, `/feature-schema`, `/model-info`, `/model-performance`, `/predict`. It verifies the signature against the configured issuer's JWKS, issuer, expiry, issued-at, subject, `token_use=access`, matching `client_id`, and requested `openid` scope. It does not accept an ID token as API authorization. Cognito access-token `aud` is not the browser client identity claim; client matching uses `client_id`. Resource-bound audience restrictions would need an additional explicit API-resource configuration if adopted later.

PyJWT caches JWKS for 300 seconds; unknown key IDs refresh after its 30-second network-refresh cooldown. Old per-key caching is disabled so the JWKS lifespan remains effective. A newly rotated key can be rejected during that cooldown; the user may retry shortly. Unavailable signing-key service fails closed with HTTP 503; invalid/missing tokens give 401 with Bearer challenge; insufficient scope gives 403. No tokens or applicant payloads are logged. The local runner disables request access logs.

Public `/health` now returns only `{"api":{"available":true}}`; it exposes no model paths, readiness reasons, versions or authentication internals. Model readiness remains on protected `/model-info`. Development `/docs` and `/openapi.json` remain available for local work; production disables them. CORS permits Authorization headers for exact configured origins.

Offline JWT verification cannot immediately detect Cognito revocation or administrator removal. Sign-out clears browser tokens and ends the managed-login session; an already copied access token may remain valid to this API until its 15-minute expiry. No immediate-revocation guarantee is claimed. Use trusted reviewer accounts only; public exposure needs a separate security/deployment review, including MFA and roles if required.

## Frontend configuration and session behavior

See `loanwise-frontend/.env.example`; all values are placeholders:

- `VITE_API_BASE_URL`: actual API origin/base URL.
- `VITE_AUTH_MODE`: `cognito` when integrating AWS; `local-development` only with local Vite development.
- `VITE_COGNITO_AUTHORITY`: issuer output.
- `VITE_COGNITO_CLIENT_ID`: public client ID output.
- `VITE_COGNITO_DOMAIN`: managed login URL output.
- `VITE_AUTH_CALLBACK_URL`: registered absolute callback URL, recommended path `/auth/callback`.
- `VITE_AUTH_LOGOUT_URL`: registered absolute logout URL, recommended path `/`.

These build-time values are public configuration. Never add AWS credentials, a browser client secret or private keys. Authentication URLs require HTTPS except loopback HTTP during development. Callback and logout origins must serve this SPA; hosted routing must return its entry page for callback/page-refresh paths. Vite does so locally. Rebuild for changed production values.

`oidc-client-ts` manages authorization-code exchange, PKCE verifier/challenge, request state and nonce validation. The wrapper supplies a fresh nonce and does not implement its own token exchange. Login uses the managed-login authorize endpoint. Cognito logout uses its documented `client_id` plus `logout_uri` parameters. No fake successful-login path exists.

Tokens are held in memory, never localStorage. Only short-lived OIDC redirect state/verifier/nonce is held in sessionStorage so the callback can complete, then consumed by the library. No financial fields/results are persisted. A page refresh loses in-memory tokens and asks for sign-in again (Cognito's existing session may streamline that redirect). Expiry or API 401 clears the authenticated view and prompts sign-in; no silent renew is claimed. Explicit sign-out clears in-memory tokens before redirect. Callback errors display a generic retry message and remove callback query parameters, without exposing tokens or authorization codes.

## Changed files and reproducible checks

Backend: `authentication.py`, settings/API boundary, health-aware local verification script, API tests and new controlled RSA authentication fixtures. Frontend: `auth.ts`, `AuthGate.tsx`, API bearer handling, public-health UI/type changes, mode labels, session-control styling, OIDC fixture check script and dependency manifest/lockfile. Infrastructure: Cognito template, placeholder parameters and README. Root Python pins preserve all previous versions and add PyJWT/cryptography and local cfn-lint tooling. Guidance/status documents now link here; no model/data code was changed.

```sh
.venv/bin/python -m unittest discover -s loanwise-backend/tests -v
npm --prefix loanwise-frontend run verify:auth
npm --prefix loanwise-frontend run typecheck
npm --prefix loanwise-frontend run build
.venv/bin/cfn-lint loanwise-infra/templates/cognito.yaml
```

Passed: 42 backend tests (including valid, expired, wrong issuer/client/type, invalid signature, missing/malformed token, scope denial, cached key rotation, JWKS outage, protected routes, production/Lambda bypass guards and existing preparation/model/API tests); frontend controlled OIDC request/bearer/expiry/logout and production fail-closed checks; TypeScript and production build; cfn-lint with no findings. Local HTTP verification passed, including synthetic prediction retaining score 0.6167504674806955, threshold 0.5 and review flag true. Five-page React server-rendering and HTTP regression also passed on temporary loopback ports 5188/8020, including page refresh routes, schema/zero/null checks, real CORS and a real 422 error. Both temporary servers stopped; the existing Vite server was preserved. Data/model checksum preservation was checked separately.

Not performed: AWS `validate-template` (would call AWS), deployment, real user login/code exchange/Cognito logout, browser callback/session interactions, screenshot/layout/accessibility review. Controlled fixtures and builds are not browser or AWS integration tests. Existing responsive screenshot checks remain pending.

## Official configuration references

- [AWS token verification and Cognito client claims](https://docs.aws.amazon.com/cognito/latest/developerguide/amazon-cognito-user-pools-using-tokens-verifying-a-jwt.html).
- [AWS PKCE code flow](https://docs.aws.amazon.com/cognito/latest/developerguide/using-pkce-in-authorization-code.html).
- [CloudFormation user-pool client](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-cognito-userpoolclient.html).
- [Managed login domain version](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-cognito-userpooldomain.html) and [branding resource](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-cognito-managedloginbranding.html).
- [Cognito logout endpoint](https://docs.aws.amazon.com/cognito/latest/developerguide/logout-endpoint.html).
- [Maintained oidc-client-ts documentation](https://authts.github.io/oidc-client-ts/).
