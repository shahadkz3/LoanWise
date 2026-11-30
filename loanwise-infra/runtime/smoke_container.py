"""Linux/arm64 + exact dependency gate, then offline selected-release smoke."""
import importlib.metadata
import json
import platform
from pathlib import Path
import sys
import tarfile
from smoke_release import smoke_release
from release_bundle import FILES_BY_VERSION,digest

def smoke(bundle,expected_sha,release_id,model_version='cleaned_v1'):
    assert platform.system()=='Linux' and platform.machine()=='aarch64'
    assert model_version in FILES_BY_VERSION and digest(bundle)==expected_sha
    with tarfile.open(bundle) as archive:
        assert set(archive.getnames())==set(FILES_BY_VERSION[model_version])|{'manifest.json'}
        path='models/cleaned_v1/model_metadata.json' if model_version=='cleaned_v1' else 'models/model_metadata.json'
        metadata=json.load(archive.extractfile(path))
    assert platform.python_version()==metadata['versions']['python'],'Review Python patch mismatch; never silently change frozen compatibility'
    for package in ['numpy','pandas','scikit-learn','scipy','joblib','threadpoolctl']:
        assert importlib.metadata.version(package)==metadata['versions'][package],package
    summary=smoke_release(bundle,expected_sha,release_id,model_version)
    summary['linux_arm64_exact_versions_verified']=True
    print(json.dumps(summary,indent=2))
if __name__=='__main__':smoke(*sys.argv[1:])
