"""Bounded version-specific artifact extraction; no raw data, AWS or deserialization."""
import hashlib
import json
from pathlib import Path
import re
import tarfile

CLEANING='reports/modified_dataset/cleaning_v1/20261129T092549_a909a8d5/'
COMMON=('docs/feature_schema.json','reports/api/dashboard.json','reports/api/data_quality.json',
        CLEANING+'cleaning_report.json',CLEANING+'missing_values.csv')
CONFIGS={'cleaned_v1':'config/active_model.json','original':'config/original_model.json'}
FILES_BY_VERSION={
 'cleaned_v1':COMMON+('config/active_model.json','models/cleaned_v1/random_forest.joblib',
  'models/cleaned_v1/final_selection.json','models/cleaned_v1/model_metadata.json','docs/active_model_card.md',
  'reports/cleaned_v1/final_test_metrics.json','reports/cleaned_v1/model_comparison.csv','reports/cleaned_v1/evaluation_metadata.json'),
 'original':COMMON+('config/original_model.json','models/random_forest.joblib','models/final_selection.json',
  'models/model_metadata.json','docs/model_card.md','reports/final_test_metrics.json',
  'reports/model_comparison.csv','reports/threshold_comparison.csv')}
FILES=FILES_BY_VERSION['cleaned_v1']
MAX_BUNDLE=64*1024*1024
MAX_EXPANDED=128*1024*1024

def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def verify_binding(root,manifest):
    version=manifest['model_version'];config_path=CONFIGS[version]
    if manifest.get('active_config')!=config_path:raise ValueError('Wrong active manifest for selected model version')
    config=json.loads((root/config_path).read_text())
    if config['version']!=version or config['threshold']!=.5:raise ValueError('Wrong active version or threshold')
    if config['explanation']!={'method':'saabas_tree_path','reference':'saved_training_weighted_tree_roots','minimum_influence':.005,'mapping':'fitted_branches_to_original_fields'}:raise ValueError('Unsupported explanation configuration')
    expected_paths=({'model_path':'models/cleaned_v1/random_forest.joblib','selection_path':'models/cleaned_v1/final_selection.json',
        'metadata_path':'models/cleaned_v1/model_metadata.json','schema_path':'docs/feature_schema.json','model_card_path':'docs/active_model_card.md'} if version=='cleaned_v1' else
        {'model_path':'models/random_forest.joblib','selection_path':'models/final_selection.json','metadata_path':'models/model_metadata.json','schema_path':'docs/feature_schema.json','model_card_path':'docs/model_card.md'})
    if config['paths']!=expected_paths:raise ValueError('Config paths differ from version allowlist')
    for role,name in config['paths'].items():
        if manifest['files'].get(name)!=config['sha256'][role]:raise ValueError('Config artifact checksum mismatch')
    for name,expected in config['reports'].items():
        if manifest['files'].get('reports/'+name)!=expected:raise ValueError('Config report checksum mismatch')
    selection=json.loads((root/config['paths']['selection_path']).read_text())
    for role,key in [('model_path','artifact_sha256'),('metadata_path','training_metadata_sha256' if version=='cleaned_v1' else 'stage4_metadata_sha256'),('schema_path','schema_sha256')]:
        if manifest['files'][config['paths'][role]]!=selection[key]:raise ValueError('Release differs from frozen selection')
    if selection['model']!='random_forest' or selection['threshold']!=.5:raise ValueError('Expected frozen RF at 0.50')
    if version=='cleaned_v1' and selection['version']!='cleaned_v1':raise ValueError('Wrong frozen model version')
    return config

def verify_extract(bundle,expected_sha,release_id,destination,expected_model_version='cleaned_v1'):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}',release_id) or expected_model_version not in FILES_BY_VERSION:
        raise ValueError('Invalid release identifier/model version')
    if not re.fullmatch(r'[a-f0-9]{64}',expected_sha) or Path(bundle).stat().st_size>MAX_BUNDLE or digest(bundle)!=expected_sha:
        raise ValueError('Release bundle integrity check failed')
    files=FILES_BY_VERSION[expected_model_version]
    destination=Path(destination);destination.mkdir(parents=True,exist_ok=False,mode=0o700)
    with tarfile.open(bundle,'r:gz') as archive:
        members=archive.getmembers();names=[member.name for member in members]
        if (len(names)!=len(set(names)) or set(names)!=set(files)|{'manifest.json'}
                or any(not member.isfile() or member.size<0 for member in members)
                or sum(member.size for member in members)>MAX_EXPANDED):raise ValueError('Invalid release archive entries')
        if archive.getmember('manifest.json').size>65536:raise ValueError('Invalid manifest size')
        manifest=json.load(archive.extractfile('manifest.json'))
        if (manifest.get('release_id')!=release_id or manifest.get('model_version')!=expected_model_version
                or set(manifest.get('files',{}))!=set(files)):raise ValueError('Release/version manifest mismatch')
        for name in files:
            data=archive.extractfile(name).read()
            if hashlib.sha256(data).hexdigest()!=manifest['files'][name]:raise ValueError('Artifact checksum mismatch')
            path=destination/name;path.parent.mkdir(parents=True,exist_ok=True,mode=0o700);path.write_bytes(data);path.chmod(0o600)
    verify_binding(destination,manifest)
    (destination/'manifest.json').write_text(json.dumps(manifest,sort_keys=True))
    (destination/'manifest.json').chmod(0o600)
    return destination

def settings_paths(root,model_version='cleaned_v1'):
    root=Path(root).resolve()
    if model_version not in CONFIGS:raise ValueError('Unsupported model version')
    config_path=root/CONFIGS[model_version]
    # Recheck verified bindings so standalone use cannot silently select workspace files.
    manifest=json.loads((root/'manifest.json').read_text()) if (root/'manifest.json').exists() else None
    if manifest is None or manifest.get('model_version') != model_version:raise ValueError('Verified selected release manifest is required')
    config=verify_binding(root,manifest)
    return {'LOANWISE_ACTIVE_MODEL_CONFIG':str(config_path),'LOANWISE_REPORTS_DIR':str(root/'reports'),
            **{'LOANWISE_'+role.upper():str(root/name) for role,name in config['paths'].items()}}
