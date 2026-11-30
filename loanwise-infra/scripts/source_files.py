"""Exact inference/provenance source allowlist shared by Docker and CodeBuild ZIP."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
MODULES=('__init__.py','api.py','api_contract.py','api_runtime.py','api_settings.py','authentication.py',
         'preparation.py','explanations.py','quality_reports.py','cleaned_modeling.py','modified_cleaning.py',
         'cleaning_rules_v1.json','cleaned_training.py','modeling.py')
RUNTIME=('check_sdk.py','lambda_handler.py','release_bundle.py','sdk_download.py','smoke_container.py','smoke_release.py')
CONTEXT_FILES=tuple(f'loanwise-backend/loanwise/{name}' for name in MODULES)+(
    'loanwise-backend/scripts/train_cleaned_v1.py', # Hash provenance only, never executed by inference.
    'loanwise-backend/examples/demonstration_input.json','loanwise-backend/examples/demonstration_no.json',
    *(f'loanwise-infra/runtime/{name}' for name in RUNTIME),
    'loanwise-infra/Dockerfile','loanwise-infra/Dockerfile.dockerignore',
    'loanwise-infra/requirements-runtime.txt','loanwise-infra/requirements-sdk.txt')
SOURCE_FILES=CONTEXT_FILES+('loanwise-infra/scripts/prepare_context.py','loanwise-infra/scripts/source_files.py',
                           'loanwise-infra/buildspec-backend.yml')

def safe_source(name):
    source=ROOT/name
    if source.is_symlink() or any(parent.is_symlink() for parent in source.parents if parent!=ROOT.parent):
        raise ValueError('Symlinks are not allowed in source packages')
    if not source.is_file():raise ValueError('Missing allowlisted source file: '+name)
    return source
