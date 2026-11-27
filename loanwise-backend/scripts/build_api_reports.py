"""Offline API report generation, never called by an HTTP handler."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loanwise.api_aggregates import build

if __name__ == '__main__':
    build()
