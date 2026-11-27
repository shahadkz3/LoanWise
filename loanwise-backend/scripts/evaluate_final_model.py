"""Stage 5: evaluate frozen artifacts only; never train or select settings."""

import os
from pathlib import Path
import sys

for variable in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS']:
    os.environ[variable] = '2'
os.environ.setdefault('MPLCONFIGDIR', '/private/tmp/loanwise-matplotlib')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from loanwise.final_evaluation import main

if __name__ == '__main__':
    main()
