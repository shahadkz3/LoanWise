"""Build source-only Docker context; no config/data/models/reports/env dependencies."""
import argparse
from pathlib import Path
import shutil
from source_files import ROOT,CONTEXT_FILES,safe_source

def prepare(output):
    output=Path(output).resolve()
    if output.is_relative_to(ROOT):raise ValueError('Context must be outside the project tree')
    output.mkdir(parents=True,exist_ok=False)
    for name in CONTEXT_FILES:
        source=safe_source(name)
        target=output/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    return len(CONTEXT_FILES)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);args=parser.parse_args()
    print('Prepared',prepare(args.output),'allowlisted source files.')
