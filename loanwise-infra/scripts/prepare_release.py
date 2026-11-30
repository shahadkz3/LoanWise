"""Package only frozen model + aggregate reports locally; never uploads or retrains."""
import argparse
import gzip
import io
import json
import os
from pathlib import Path
import sys
import tarfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'loanwise-infra/runtime'))
from release_bundle import FILES_BY_VERSION, CONFIGS, digest, verify_extract, verify_binding


def package(output, release_id, model_version='cleaned_v1'):
    import re
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}', release_id):
        raise ValueError('Invalid release ID')
    output=Path(output)
    if output.exists():raise ValueError('Output already exists; never overwrite a release')
    # Prevent private binaries or generated reports from accidentally entering source directories.
    if output.resolve().is_relative_to(ROOT):raise ValueError('Release output must be outside project source')
    output.parent.mkdir(parents=True,exist_ok=True)
    if model_version not in FILES_BY_VERSION:raise ValueError('Unsupported model version')
    files=FILES_BY_VERSION[model_version]
    manifest={'release_id':release_id,'model_version':model_version,'active_config':CONFIGS[model_version],'files':{name:digest(ROOT/name) for name in files}}
    verify_binding(ROOT,manifest)
    with os.fdopen(os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as raw, gzip.GzipFile(filename='',fileobj=raw,mode='wb',mtime=0) as gz, tarfile.open(fileobj=gz,mode='w') as archive:
        for name in (*files,'manifest.json'):
            data=json.dumps(manifest,sort_keys=True).encode() if name=='manifest.json' else (ROOT/name).read_bytes()
            info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o600
            archive.addfile(info,io.BytesIO(data))
    output.chmod(0o600)
    return {'release_id':release_id,'bundle_sha256':digest(output),'model_version':model_version,'files':len(files)}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);parser.add_argument('--release-id',required=True)
    parser.add_argument('--model-version',choices=sorted(FILES_BY_VERSION),default='cleaned_v1')
    args=parser.parse_args();print(json.dumps(package(args.output,args.release_id,args.model_version),indent=2))
