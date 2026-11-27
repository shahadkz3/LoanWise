"""Stage 3 only. Run from root: .venv/bin/python loanwise-backend/scripts/prepare_data.py"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from loanwise.preparation_run import main

if __name__ == '__main__':
    main()
