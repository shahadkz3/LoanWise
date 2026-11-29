"""Check existing running loopback API with labelled synthetic inputs only."""
import json
import os
from pathlib import Path
import sys
from urllib.request import Request,urlopen
from urllib.parse import urlparse
import joblib
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loanwise.api_settings import ROOT,Settings
from loanwise.explanations import aggregate_fields,path_decomposition,transformed_field_mapping
from loanwise.preparation import sha256

def main():
    base=os.environ.get('LOANWISE_VERIFY_API','http://127.0.0.1:8000').rstrip('/')
    if urlparse(base).hostname not in {'127.0.0.1','localhost'}:raise ValueError('Verification is loopback-only.')
    def request(path,payload=None):
        body=None if payload is None else json.dumps(payload).encode()
        with urlopen(Request(base+path,data=body,headers={'Content-Type':'application/json'}),timeout=15) as response:return json.load(response)
    settings=Settings();config=settings.active_config
    if sha256(settings.model_path)!=config['sha256']['model_path']:raise ValueError('Configured model checksum differs.')
    selection=json.loads(settings.selection_path.read_text())
    pipeline=joblib.load(settings.model_path);state=joblib.hash(pipeline)
    info=request('/model-info')
    assert info['dataset_version']==config['version']=='cleaned_v1'
    assert info['model_version']==f'random_forest-cleaned_v1-{selection["artifact_sha256"][:12]}'
    assert info['status']=='ready' and info['threshold']==.5
    examples={name:json.loads((ROOT/'loanwise-backend/examples'/filename).read_text()) for name,filename in [('synthetic_primary','demonstration_input.json'),('synthetic_alternative','demonstration_no.json')]}
    examples['synthetic_missing_optional']={key:value for key,value in examples['synthetic_primary'].items() if key in ['NAME_CONTRACT_TYPE','AMT_CREDIT','AMT_INCOME_TOTAL']}
    examples['synthetic_employment_placeholder']={**examples['synthetic_primary'],'DAYS_EMPLOYED':365243}
    cases=[]
    for name,inputs in examples.items():
        result=request('/predict',inputs)
        frame=pd.DataFrame([{field:np.nan if inputs.get(field) is None else inputs[field] for field in selection['features']}])
        direct=float(pipeline.predict_proba(frame)[0,1]);assert abs(result['model_score']-direct)<1e-12
        assert result['threshold']==.5 and result['review_flag']==(direct>=.5)
        assert result['model_version']==info['model_version']
        assert result['explanation']['status']=='available' and result['explanation']['method']=='saabas_tree_path'
        preprocessor=pipeline.named_steps['preprocessing'];forest=pipeline.named_steps['classifier'];matrix=preprocessor.transform(frame)
        baseline,encoded=path_decomposition(forest,matrix)
        assert abs(baseline+encoded.sum()-direct)<1e-10
        mapping=transformed_field_mapping(preprocessor,selection['features'],forest.n_features_in_)
        grouped=aggregate_fields(mapping,encoded,selection['features'])
        assert abs(sum(grouped.values())-encoded.sum())<1e-12
        for influence in result['explanation']['influences']:
            assert influence['direction']==('towards_difficulties' if grouped[influence['field']]>0 else 'towards_no_difficulties')
        normalized=preprocessor.named_steps['application'].transform(frame)
        assert normalized['DAYS_EMPLOYED_WAS_365243'].iloc[0]==float(inputs.get('DAYS_EMPLOYED')==365243)
        cases.append({'synthetic_example':name,'actual_model_score':direct,'review_flag':result['review_flag'],'explanation_available':True,'influence_count':len(result['explanation']['influences']),'reconstruction_error':float(abs(baseline+encoded.sum()-direct))})
    assert cases[0]['review_flag'] and not cases[1]['review_flag']
    assert state==joblib.hash(pipeline)
    performance=request('/model-performance');saved=json.loads((ROOT/'reports/cleaned_v1/final_test_metrics.json').read_text())
    assert performance['final_test']['metrics']==saved['test']
    assert performance['final_test']['corresponding_validation']==saved['corresponding_validation']
    quality=request('/data-quality');dashboard=request('/dashboard')
    assert quality['data']['modified_workflow']['status']=='available'
    report=json.loads((ROOT/'reports/modified_dataset/cleaning_v1'/settings.cleaning_run_id/'cleaning_report.json').read_text())
    assert dashboard['data']['dataset_versions']['modified_raw']['rows']==report['raw_rows']
    assert dashboard['data']['dataset_versions']['cleaned']['rows']==report['cleaned_rows']
    summary={'existing_api':base,'active_model_version':info['model_version'],'artifact_sha256':selection['artifact_sha256'],'threshold':.5,'synthetic_cases':cases,'performance_matches_saved_cleaned_v1':True,'original_modified_cleaned_quality_retained':True,'model_state_unchanged':True,'no_test_evaluation_or_training':True}
    path=ROOT/'loanwise-backend/.verification/local_activation.json';path.parent.mkdir(exist_ok=True);path.write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
