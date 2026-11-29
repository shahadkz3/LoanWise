"""Local API configuration; relative environment paths resolve against the project."""

from dataclasses import dataclass, field
import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]


def configured_path(variable, default):
    path = Path(os.environ.get(variable, str(default))).expanduser()
    return path.resolve() if path.is_absolute() else (ROOT / path).resolve()


@dataclass(frozen=True)
class Settings:
    environment: str = field(default_factory=lambda: os.environ.get('LOANWISE_ENV', 'development'))
    auth_mode: str = field(default_factory=lambda: os.environ.get('LOANWISE_AUTH_MODE', 'local-development'))
    cognito_issuer: str = field(default_factory=lambda: os.environ.get('LOANWISE_COGNITO_ISSUER', ''))
    cognito_client_id: str = field(default_factory=lambda: os.environ.get('LOANWISE_COGNITO_CLIENT_ID', ''))
    active_config_path: Path = field(default_factory=lambda: configured_path('LOANWISE_ACTIVE_MODEL_CONFIG', 'config/active_model.json'))
    active_config: dict = field(default_factory=dict, init=False, repr=False)
    model_path: Path | None = None
    selection_path: Path | None = None
    schema_path: Path | None = None
    model_card_path: Path | None = None
    metadata_path: Path | None = None
    cleaning_run_id: str = field(default_factory=lambda: os.environ.get('LOANWISE_CLEANING_RUN_ID', '20261129T092549_a909a8d5'))
    reports_dir: Path = field(default_factory=lambda: configured_path('LOANWISE_REPORTS_DIR', 'reports'))
    allowed_origins: tuple[str, ...] = field(default_factory=lambda: tuple(
        value.strip() for value in os.environ.get(
            'LOANWISE_FRONTEND_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173').split(',') if value.strip()))

    def __post_init__(self):
        try:
            config = json.loads(self.active_config_path.read_text())
            if config['version'] not in {'original', 'cleaned_v1'} or config['threshold'] != .5:
                raise ValueError('Unsupported active model configuration.')
            object.__setattr__(self, 'active_config', config)
        except (OSError, ValueError, KeyError, TypeError):
            object.__setattr__(self, 'active_config', {})
        for name in ['model_path', 'selection_path', 'schema_path', 'model_card_path', 'metadata_path']:
            if getattr(self, name) is None:
                configured = self.active_config.get('paths', {}).get(name, '__unavailable_active_config__')
                object.__setattr__(self, name, configured_path('LOANWISE_' + name.upper(), configured))
        if not re.fullmatch(r'[A-Za-z0-9_-]+', self.cleaning_run_id):
            raise ValueError('Configure a safe saved cleaning run ID.')
        if self.environment not in {'development', 'production'}:
            raise ValueError('Invalid LOANWISE_ENV.')
        if self.auth_mode not in {'local-development', 'cognito'}:
            raise ValueError('Invalid LOANWISE_AUTH_MODE.')
        if (self.environment == 'production' or os.environ.get('AWS_LAMBDA_FUNCTION_NAME')) and self.auth_mode != 'cognito':
            raise ValueError('Production requires Cognito authentication.')
        if self.auth_mode == 'cognito':
            if not re.fullmatch(r'https://cognito-idp\.[a-z0-9-]+\.amazonaws\.com(?:\.cn)?/[a-z0-9-]+_[A-Za-z0-9]+', self.cognito_issuer):
                raise ValueError('Configure an exact HTTPS Cognito user-pool issuer.')
            if not re.fullmatch(r'[a-z0-9]{1,128}', self.cognito_client_id):
                raise ValueError('Configure the Cognito public app client ID.')
        for origin in self.allowed_origins:
            parsed = urlparse(origin)
            local = parsed.hostname in {'localhost', '127.0.0.1'}
            if (not parsed.hostname or parsed.scheme not in {'http', 'https'}
                    or (parsed.scheme == 'http' and not local)
                    or (self.auth_mode == 'local-development' and not local)
                    or (self.environment == 'production' and parsed.scheme != 'https')
                    or parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password):
                raise ValueError('CORS requires explicit HTTPS origins, or loopback HTTP in development.')
