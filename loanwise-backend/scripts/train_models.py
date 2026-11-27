"""Stage 4: .venv/bin/python loanwise-backend/scripts/train_models.py"""

import os
from pathlib import Path
import sys

# Bound native-library threads before numpy/sklearn imports; RF has its own two-worker cap.
for variable in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS']:
    os.environ[variable] = '2'
os.environ.setdefault('MPLCONFIGDIR', '/private/tmp/loanwise-matplotlib')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from loanwise.training import main

if __name__ == '__main__':
    main()
