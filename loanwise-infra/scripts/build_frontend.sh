#!/bin/sh
# Local build only. Supply reviewed public Cognito/API configuration in the shell.
set -eu
: "${VITE_API_BASE_URL:?HTTPS API endpoint required}"
: "${VITE_COGNITO_AUTHORITY:?Cognito issuer required}"
: "${VITE_COGNITO_CLIENT_ID:?Public client ID required}"
: "${VITE_COGNITO_DOMAIN:?Managed login URL required}"
: "${VITE_AUTH_CALLBACK_URL:?Exact registered callback URL required}"
: "${VITE_AUTH_LOGOUT_URL:?Exact registered logout URL required}"
export VITE_AUTH_MODE=cognito
# Public configuration only; no secret/client credentials belong in VITE variables.
for url in "$VITE_API_BASE_URL" "$VITE_COGNITO_AUTHORITY" "$VITE_COGNITO_DOMAIN" "$VITE_AUTH_CALLBACK_URL" "$VITE_AUTH_LOGOUT_URL"; do
  case "$url" in https://*) ;; *) echo 'Hosted URLs must use HTTPS' >&2; exit 1;; esac
done
PROJECT_ROOT=$(CDPATH='' cd -- "$(dirname -- "$0")/../.." && pwd)
npm --prefix "$PROJECT_ROOT/loanwise-frontend" ci
npm --prefix "$PROJECT_ROOT/loanwise-frontend" run build
