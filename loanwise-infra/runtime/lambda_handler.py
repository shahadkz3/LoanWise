"""Cloud-only entrypoint; startup downloads/validates once, never per request."""
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from release_bundle import verify_extract, settings_paths


def require_production():
    if os.environ.get('LOANWISE_ENV') != 'production' or os.environ.get('LOANWISE_AUTH_MODE') != 'cognito':
        raise RuntimeError('Cloud entrypoint requires production Cognito configuration')


def initialize():
    require_production()
    from loanwise.api_settings import Settings
    # Fail closed before any network calls if identity/CORS settings are incomplete.
    Settings()
    model_version = os.environ.get('LOANWISE_MODEL_VERSION')
    if model_version not in {'cleaned_v1', 'original'}:
        raise RuntimeError('Explicit deployed model version is required')
    cache = Path(tempfile.mkdtemp(prefix='loanwise-', dir='/tmp'))
    bundle = cache/'bundle.tar.gz'
    subprocess.run([sys.executable, '-I', str(Path(__file__).with_name('sdk_download.py')), str(bundle)],
                   check=True, timeout=20, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    root = verify_extract(bundle, os.environ['LOANWISE_BUNDLE_SHA256'], os.environ['LOANWISE_RELEASE_ID'], cache/'release', model_version)
    os.environ.update(settings_paths(root, model_version))
    from loanwise.api import create_app
    from mangum import Mangum
    app = create_app()
    # Mangum runs lifespan per invocation by default. Load once here instead.
    app.state.runtime.startup()
    if app.state.runtime.pipeline is None or any(value is None for value in app.state.runtime.reports.values()):
        raise RuntimeError('RELEASE_UNAVAILABLE_OR_INCOMPATIBLE')
    # Unhandled ASGI errors must not dump the API Gateway event/financial input.
    logging.getLogger('mangum').disabled = True
    logging.getLogger('mangum.http').disabled = True
    logging.getLogger('mangum.adapter').disabled = True
    return Mangum(app, lifespan='off')

# Set once per cold start. No public configuration path enables development bypass.
handler = initialize()
