"""Offline extracted-release gate. Synthetic RSA/JWKS fixtures, never AWS credentials/network."""
import json
import os
from pathlib import Path
import time
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
from release_bundle import verify_extract,settings_paths

def smoke_release(bundle,expected_sha,release_id,model_version='cleaned_v1',examples=None):
    initialization_started=time.perf_counter()
    root=verify_extract(bundle,expected_sha,release_id,Path(tempfile.mkdtemp())/'release',model_version)
    os.environ.update(settings_paths(root,model_version))
    os.environ.update(LOANWISE_ENV='production',LOANWISE_AUTH_MODE='cognito',
        LOANWISE_COGNITO_ISSUER='https://cognito-idp.eu-west-1.amazonaws.com/eu-west-1_Fixture',
        LOANWISE_COGNITO_CLIENT_ID='fixtureclient',LOANWISE_FRONTEND_ORIGINS='https://fixture.example')
    from loanwise.api import create_app
    from mangum import Mangum
    from loanwise.explanations import path_decomposition,aggregate_fields
    import joblib
    import numpy as np
    import pandas as pd
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
    app=create_app();runtime=app.state.runtime;runtime.startup()
    assert runtime.pipeline is not None and runtime.explainer is not None and len(runtime.reports)==3 and all(runtime.reports.values()),'Frozen selected release unavailable'
    initialization_seconds=time.perf_counter()-initialization_started
    handler=Mangum(app,lifespan='off')
    def event(path,payload=None,token=None):
        return {'version':'2.0','rawPath':path,'rawQueryString':'','headers':{'host':'fixture.example',**({'content-type':'application/json'} if payload else {}),**({'authorization':'Bearer '+token} if token else {})},'requestContext':{'http':{'method':'POST' if payload else 'GET','path':path,'sourceIp':'192.0.2.1','protocol':'HTTP/1.1'},'requestId':'fixture','stage':'$default'},'body':json.dumps(payload) if payload else None,'isBase64Encoded':False}
    health=handler(event('/health'),None)
    assert health['statusCode']==200 and json.loads(health['body'])=={'api':{'available':True}}
    for endpoint in ['/dashboard','/predict','/model-info','/model-performance','/data-quality']:
        assert handler(event(endpoint,{'NAME_CONTRACT_TYPE':'Cash loans','AMT_INCOME_TOTAL':0,'AMT_CREDIT':0} if endpoint=='/predict' else None),None)['statusCode']==401
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    token=jwt.encode({'iss':os.environ['LOANWISE_COGNITO_ISSUER'],'client_id':'fixtureclient','token_use':'access','scope':'openid','sub':'synthetic-smoke','iat':int(time.time()),'exp':int(time.time())+300},key,algorithm='RS256',headers={'kid':'controlled-fixture'})
    examples=Path(examples or '/var/task/loanwise-backend/examples')
    state=joblib.hash(runtime.pipeline);summaries=[]
    with patch('loanwise.authentication.PyJWKClient.get_signing_key_from_jwt',return_value=SimpleNamespace(key=key.public_key())):
        invalid_cases={'malformed':'not-a-token'}
        claims={'iss':os.environ['LOANWISE_COGNITO_ISSUER'],'client_id':'fixtureclient','token_use':'access','scope':'openid','sub':'synthetic-smoke','iat':int(time.time()),'exp':int(time.time())+300}
        for label,updates in [('expired',{'exp':int(time.time())-60}),('wrong_issuer',{'iss':'https://fixture.invalid/issuer'}),('wrong_client',{'client_id':'otherclient'}),('id_token',{'token_use':'id'})]:
            invalid_cases[label]=jwt.encode({**claims,**updates},key,algorithm='RS256',headers={'kid':'controlled-fixture'})
        other_key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        invalid_cases['invalid_signature']=jwt.encode(claims,other_key,algorithm='RS256',headers={'kid':'controlled-fixture'})
        for invalid in invalid_cases.values():
            assert handler(event('/dashboard',token=invalid),None)['statusCode']==401
        info=handler(event('/model-info',token=token),None);assert info['statusCode']==200
        assert json.loads(info['body'])['dataset_version']==model_version
        for name in ['demonstration_input.json','demonstration_no.json']:
            demo=json.loads((examples/name).read_text())
            frame=pd.DataFrame([{field:np.nan if demo.get(field) is None else demo[field] for field in runtime.selection['features']}])
            direct=float(runtime.pipeline.predict_proba(frame)[0,1])
            response=handler(event('/predict',demo,token),None);assert response['statusCode']==200
            result=json.loads(response['body'])
            assert abs(result['model_score']-direct)<1e-12 and result['threshold']==.5 and result['review_flag']==(direct>=.5)
            assert result['explanation']['status']=='available'
            matrix=runtime.pipeline.named_steps['preprocessing'].transform(frame)
            baseline,encoded=path_decomposition(runtime.pipeline.named_steps['classifier'],matrix)
            assert abs(baseline+encoded.sum()-direct)<1e-10
            grouped=aggregate_fields(runtime.explainer.mapping,encoded,runtime.selection['features'])
            assert abs(sum(grouped.values())-encoded.sum())<1e-12
            for influence in result['explanation']['influences']:
                assert influence['direction']==('towards_difficulties' if grouped[influence['field']]>0 else 'towards_no_difficulties')
            summaries.append({'synthetic_example':name,'score':direct,'review_flag':result['review_flag'],'explanation_available':True})
        performance=handler(event('/model-performance',token=token),None);assert performance['statusCode']==200
        saved=json.loads((root/('reports/cleaned_v1/final_test_metrics.json' if model_version=='cleaned_v1' else 'reports/final_test_metrics.json')).read_text())
        assert json.loads(performance['body'])['final_test']['metrics']==saved['test']
        for endpoint in ['/dashboard','/data-quality']:
            assert handler(event(endpoint,token=token),None)['statusCode']==200
    from loanwise.api_settings import Settings
    try:
        Settings(environment='production',auth_mode='local-development')
    except ValueError:
        production_bypass_rejected=True
    else:
        raise AssertionError('Production accepted development bypass')
    import runpy
    with patch.dict(os.environ,{'LOANWISE_AUTH_MODE':'local-development'}),patch('subprocess.run') as forbidden_network:
        try:
            runpy.run_path(str(Path(__file__).with_name('lambda_handler.py')))
        except RuntimeError:
            cloud_bypass_rejected=True
        else:
            raise AssertionError('Cloud entrypoint accepted development bypass')
        forbidden_network.assert_not_called()
    assert state==joblib.hash(runtime.pipeline)
    return {'model_version':model_version,'actual_runtime_version':runtime.version,'production_cognito_fixture':True,'no_real_aws_signin_claimed':True,'synthetic_cases':summaries,'minimal_health':True,'missing_token_denied':True,'saved_metrics_match':True,'model_unchanged':True,'invalid_token_cases_rejected':list(invalid_cases),'production_development_bypass_rejected':production_bypass_rejected,'cloud_entrypoint_bypass_rejected_before_network':cloud_bypass_rejected,'local_extraction_import_and_model_ready_seconds':initialization_seconds,'startup_timing_context':'Local container/host process only, not an AWS cold-start measurement'}

if __name__=='__main__':
    import sys
    print(json.dumps(smoke_release(*sys.argv[1:]),indent=2))
