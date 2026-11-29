"""Cognito access-token boundary. Never log tokens or trust token-supplied URLs."""
from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi import Depends
import jwt
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError


def authentication_dependency(settings):
    bearer = HTTPBearer(auto_error=False)
    # Cache JWKS for five minutes; PyJWKClient refreshes on an unknown kid after a 30-second refresh cooldown.
    # Disable its unbounded-age per-key cache so rotation/removal is observed.
    keys = PyJWKClient(settings.cognito_issuer + '/.well-known/jwks.json',
                       cache_jwk_set=True, lifespan=300, cache_keys=False, timeout=5) if settings.auth_mode == 'cognito' else None

    def authenticate(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if settings.auth_mode == 'local-development':
            # Defense beyond the fixed-loopback runner: direct non-loopback clients fail.
            if not request.client or request.client.host not in {'127.0.0.1', '::1'}:
                raise HTTPException(403, detail={'code': 'LOCAL_DEVELOPMENT_LOOPBACK_ONLY'})
            return None
        if credentials is None or credentials.scheme.lower() != 'bearer':
            raise HTTPException(401, detail={'code': 'AUTHENTICATION_REQUIRED'}, headers={'WWW-Authenticate': 'Bearer'})
        try:
            token = credentials.credentials
            if len(token) > 16384:
                raise jwt.InvalidTokenError()
            header = jwt.get_unverified_header(token)
            if header.get('alg') != 'RS256' or not isinstance(header.get('kid'), str):
                raise jwt.InvalidTokenError()
            key = keys.get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=['RS256'], issuer=settings.cognito_issuer,
                                options={'require': ['exp', 'iat', 'iss', 'sub', 'token_use', 'client_id'], 'verify_aud': False})
            # Cognito access tokens identify the SPA via client_id, not ID-token aud.
            if claims['token_use'] != 'access' or claims['client_id'] != settings.cognito_client_id:
                raise jwt.InvalidTokenError()
            if 'openid' not in claims.get('scope', '').split():
                raise HTTPException(403, detail={'code': 'INSUFFICIENT_SCOPE'})
            return claims
        except PyJWKClientConnectionError:
            raise HTTPException(503, detail={'code': 'AUTHENTICATION_UNAVAILABLE'}) from None
        except (jwt.PyJWTError, ValueError, TypeError):
            raise HTTPException(401, detail={'code': 'INVALID_ACCESS_TOKEN'}, headers={'WWW-Authenticate': 'Bearer error="invalid_token"'}) from None
    return authenticate
