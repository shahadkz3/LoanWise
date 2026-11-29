"""Start a loopback server, verify it with synthetic inputs, and stop that process."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
PORT = int(os.environ.get('LOANWISE_API_PORT', '8000'))
BASE = f'http://127.0.0.1:{PORT}'


def main():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with tempfile.TemporaryFile(mode='w+t') as log:
        server = subprocess.Popen([sys.executable, str(ROOT / 'loanwise-backend/scripts/run_api.py')],
                                  stdout=log, stderr=log, cwd=ROOT)
        try:
            for _ in range(100):
                if server.poll() is not None:
                    log.seek(0)
                    raise RuntimeError('Local server did not start: ' + log.read())
                try:
                    with opener.open(BASE + '/health', timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError('Local server readiness timed out.')
            results = {'base_url': BASE,
                       'description': 'Synthetic demonstration only; no source applicant record or new model evaluation.'}
            for route in ['/health', '/docs', '/openapi.json', '/model-info', '/feature-schema',
                          '/model-performance', '/data-quality', '/dashboard']:
                with opener.open(BASE + route, timeout=10) as response:
                    assert response.status == 200, route
                    results[route] = response.status
                    if route == '/health':
                        results['health'] = json.load(response)
                        assert results['health']['api']['available']
                        assert results['health'] == {'api': {'available': True}}
            payload = (ROOT / 'loanwise-backend/examples/demonstration_input.json').read_bytes()
            request = urllib.request.Request(BASE + '/predict', data=payload,
                                             headers={'Content-Type': 'application/json'}, method='POST')
            with opener.open(request, timeout=10) as response:
                assert response.status == 200
                result = json.load(response)
            assert result['threshold'] == .5
            assert result['review_flag'] == (result['model_score'] >= .5)
            assert result['score_kind'] == 'uncalibrated_model_score'
            results['synthetic_demonstration_prediction'] = result
        finally:
            if server.poll() is None:
                server.send_signal(signal.SIGINT)
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.terminate()
                    server.wait(timeout=5)
    results['verification_server_stopped'] = True
    (ROOT / 'reports/local_api_verification.json').write_text(json.dumps(results, indent=2) + '\n')
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
