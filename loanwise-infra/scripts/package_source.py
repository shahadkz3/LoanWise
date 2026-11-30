"""Exact allowlisted CodeBuild ZIP outside repository; no directory-wide globbing/uploads."""
import argparse
from pathlib import Path
import zipfile
from source_files import ROOT,SOURCE_FILES,safe_source

def package(output):
    output=Path(output).resolve()
    if output.is_relative_to(ROOT):raise ValueError('Source ZIP must be outside the project')
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_DEFLATED) as archive:
        for name in SOURCE_FILES:archive.write(safe_source(name),name)
    return len(SOURCE_FILES)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);args=parser.parse_args()
    print('Packaged',package(args.output),'safe source files. No uploads performed.')
