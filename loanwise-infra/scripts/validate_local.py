"""Offline configuration checks only; never deploys or calls AWS."""
import ast
import json
from pathlib import Path
import re
import subprocess
import sys
import yaml
class CfnLoader(yaml.SafeLoader):
    pass

def intrinsic(loader, tag, node):
    value = (loader.construct_scalar(node) if isinstance(node,yaml.ScalarNode) else
             loader.construct_sequence(node) if isinstance(node,yaml.SequenceNode) else loader.construct_mapping(node))
    return {('Ref' if tag=='Ref' else 'Fn::'+tag):value}
CfnLoader.add_multi_constructor('!',intrinsic)
ROOT=Path(__file__).resolve().parents[2]
INFRA=ROOT/'loanwise-infra'

def validate():
    templates=list(sorted((INFRA/'templates').glob('0*.yaml')))
    assert len(templates)==8
    for path in templates:
        text=path.read_text()
        assert not re.search(r'^[^#\n]*[&*]id\d+',text,re.M),'CloudFormation rejects YAML aliases'
        template=yaml.load(text,Loader=CfnLoader)
        for resource in template['Resources'].values():
            assert not resource['Type'].startswith(('AWS::EC2::','AWS::RDS::','AWS::OpenSearchService::','AWS::Bedrock::'))
        example=json.loads((INFRA/'parameters'/f'{path.stem}.example.json').read_text())
        assert {p['ParameterKey'] for p in example}==set(template['Parameters'])
        assert all(p['ParameterValue'].startswith('<') and p['ParameterValue'].endswith('>') for p in example)
    backend=yaml.safe_load((INFRA/'templates/07-backend-api.yaml').read_text())
    env=backend['Resources']['Function']['Properties']['Environment']['Variables']
    assert env['LOANWISE_AUTH_MODE']=='cognito' and env['LOANWISE_ENV']=='production'
    assert not {'LOANWISE_AUTH_MODE','LOANWISE_ENV'}&set(backend['Parameters'])
    routes=[r['Properties'] for r in backend['Resources'].values() if r['Type']=='AWS::ApiGatewayV2::Route']
    assert [r['RouteKey'] for r in routes if r['AuthorizationType']=='NONE']==['GET /health']
    assert all(r.get('AuthorizationScopes')==['openid'] for r in routes if r['RouteKey']!='GET /health')
    frozen={line.lower().replace('_','-') for line in (ROOT/'requirements.txt').read_text().splitlines() if '==' in line}
    runtime={line.lower().replace('_','-') for line in (INFRA/'requirements-runtime.txt').read_text().splitlines() if '==' in line}
    assert runtime-{'mangum==0.22.0'}<=frozen,'Runtime must not change existing package pins'
    from source_files import CONTEXT_FILES
    from hashlib import file_digest
    selected=json.loads((ROOT/'models/cleaned_v1/final_selection.json').read_text())
    metadata=json.loads((ROOT/'models/cleaned_v1/model_metadata.json').read_text())
    for name,expected in selected['code_sha256'].items():
        assert name in CONTEXT_FILES, 'Frozen provenance source missing from Docker context: '+name
        with (ROOT/name).open('rb') as stream:assert file_digest(stream,'sha256').hexdigest()==expected
    for package in ['numpy','pandas','scikit-learn','scipy','joblib','threadpoolctl']:
        assert package+'=='+metadata['versions'][package] in runtime, 'Frozen model runtime pin mismatch: '+package
    assert metadata['versions']['python']=='3.14.6'
    for name in ['cleaned_modeling.py','modified_cleaning.py','cleaning_rules_v1.json','explanations.py']:
        assert 'loanwise-backend/loanwise/'+name in CONTEXT_FILES
    docker=(INFRA/'Dockerfile').read_text()
    assert 'PYTHONPATH=/var/task/loanwise-backend' in docker and 'COPY loanwise-backend /var/task/loanwise-backend' in docker
    assert env['LOANWISE_MODEL_VERSION']=={'Ref':'ModelVersion'}
    assert backend['Parameters']['ModelVersion']['AllowedValues']==['cleaned_v1','original']
    for path in [*list((INFRA/'runtime').glob('*.py')),*list((INFRA/'scripts').glob('*.py'))]:ast.parse(path.read_text(),filename=str(path))
    build=yaml.safe_load((INFRA/'buildspec-backend.yml').read_text())
    assert build['version']==.2 and set(build['phases'])=={'pre_build','build','post_build'}
    assert all(isinstance(c,str) for phase in build['phases'].values() for c in phase['commands'])
    subprocess.run(['sh','-n',str(INFRA/'scripts/build_frontend.sh')],check=True)
    print('Eight templates/examples, no-VPC boundary, production/auth routes, model-version binding, exact frozen pins/source provenance and source layout, Python/buildspec/shell syntax passed.')
if __name__=='__main__':validate()
