"""Start local API from any working directory; host is deliberately fixed to loopback."""

import os
from pathlib import Path
import sys

for variable in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS']:
    os.environ[variable] = '2'
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn

if __name__ == '__main__':
    uvicorn.run('loanwise.api:create_app', factory=True, host='127.0.0.1',
                port=int(os.environ.get('LOANWISE_API_PORT', '8000')),
                access_log=False, proxy_headers=False)
