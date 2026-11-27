"""Local API configuration; relative environment paths resolve against the project."""

from dataclasses import dataclass, field
import os
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]


def configured_path(variable, default):
    path = Path(os.environ.get(variable, str(default))).expanduser()
    return path.resolve() if path.is_absolute() else (ROOT / path).resolve()


@dataclass(frozen=True)
class Settings:
    model_path: Path = field(default_factory=lambda: configured_path('LOANWISE_MODEL_PATH', 'models/random_forest.joblib'))
    selection_path: Path = field(default_factory=lambda: configured_path('LOANWISE_SELECTION_PATH', 'models/final_selection.json'))
    schema_path: Path = field(default_factory=lambda: configured_path('LOANWISE_SCHEMA_PATH', 'docs/feature_schema.json'))
    model_card_path: Path = field(default_factory=lambda: configured_path('LOANWISE_MODEL_CARD_PATH', 'docs/model_card.md'))
    metadata_path: Path = field(default_factory=lambda: configured_path('LOANWISE_METADATA_PATH', 'models/model_metadata.json'))
    reports_dir: Path = field(default_factory=lambda: configured_path('LOANWISE_REPORTS_DIR', 'reports'))
    allowed_origins: tuple[str, ...] = field(default_factory=lambda: tuple(
        value.strip() for value in os.environ.get(
            'LOANWISE_FRONTEND_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173').split(',') if value.strip()))

    def __post_init__(self):
        for origin in self.allowed_origins:
            parsed = urlparse(origin)
            if (parsed.scheme != 'http' or parsed.hostname not in {'localhost', '127.0.0.1'}
                    or parsed.path or parsed.query or parsed.fragment or parsed.username):
                raise ValueError('Stage 6 CORS origins must be explicit local HTTP origins.')
