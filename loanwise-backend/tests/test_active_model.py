"""Actual cleaned_v1 activation and explicit original rollback, no model fitting."""
from dataclasses import replace
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import joblib
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loanwise.api import create_app
from loanwise.api_settings import ROOT,Settings
from loanwise.explanations import aggregate_fields,path_decomposition

class ActiveModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=create_app();cls.context=TestClient(cls.app,client=('127.0.0.1',1111));cls.client=cls.context.__enter__()
        cls.runtime=cls.app.state.runtime
        cls.yes=json.loads((ROOT/'loanwise-backend/examples/demonstration_input.json').read_text())
        cls.no=json.loads((ROOT/'loanwise-backend/examples/demonstration_no.json').read_text())
    @classmethod
    def tearDownClass(cls):cls.context.__exit__(None,None,None)
    def test_selected_bundle_performance_and_dataset_populations(self):
        info=self.client.get('/model-info').json()
        self.assertEqual(info['dataset_version'],'cleaned_v1')
        self.assertEqual(info['model_version'],'random_forest-cleaned_v1-d9ec60fa3168')
        self.assertEqual(info['threshold'],.5);self.assertEqual(info['explanation_method'],'saabas_tree_path')
        performance=self.client.get('/model-performance').json()
        saved=json.loads((ROOT/'reports/cleaned_v1/final_test_metrics.json').read_text())
        self.assertEqual(performance['final_test']['metrics'],saved['test'])
        self.assertEqual(performance['final_test']['corresponding_validation'],saved['corresponding_validation'])
        self.assertIn('previously used test partition',performance['final_test']['population'])
        self.assertEqual(performance['validation']['threshold_comparison'],[])
        data=self.client.get('/dashboard').json()['data']['dataset_versions']
        report=json.loads((ROOT/'reports/modified_dataset/cleaning_v1/20261129T092549_a909a8d5/cleaning_report.json').read_text())
        for key,counts,rows in [('modified_raw',report['target_counts_raw'],report['raw_rows']),('cleaned',report['target_counts_cleaned'],report['cleaned_rows'])]:
            self.assertEqual(data[key]['rows'],rows)
            self.assertEqual({str(row['target_value']):row['count'] for row in data[key]['target_distribution']},counts)
            for row in data[key]['target_distribution']:self.assertAlmostEqual(row['percentage'],row['count']/rows*100)
        self.assertEqual(data['cleaned']['employment_indicators'],1)
        self.assertIn('Active cleaned_v1',self.client.get('/data-quality').json()['data']['active_workflow'])
    def test_yes_no_scores_reconstruction_and_mapping_use_active_pipeline(self):
        for values,flag in [(self.yes,True),(self.no,False),({**self.yes,'DAYS_EMPLOYED':365243},None),({k:v for k,v in self.yes.items() if k in ['NAME_CONTRACT_TYPE','AMT_CREDIT','AMT_INCOME_TOTAL']},None)]:
            response=self.client.post('/predict',json=values)
            self.assertEqual(response.status_code,200)
            result=response.json()
            frame=pd.DataFrame([{name:np.nan if values.get(name) is None else values[name] for name in self.runtime.selection['features']}])
            direct=float(self.runtime.pipeline.predict_proba(frame)[0,1])
            self.assertAlmostEqual(result['model_score'],direct,places=12)
            if flag is not None:self.assertEqual(result['review_flag'],flag)
            self.assertEqual(result['explanation']['status'],'available')
            preprocessing=self.runtime.pipeline.named_steps['preprocessing']
            matrix=preprocessing.transform(frame)
            base,encoded=path_decomposition(self.runtime.pipeline.named_steps['classifier'],matrix)
            self.assertAlmostEqual(base+encoded.sum(),direct,places=10)
            grouped=aggregate_fields(self.runtime.explainer.mapping,encoded,self.runtime.selection['features'])
            self.assertEqual(set(grouped),set(self.runtime.selection['features']))
            self.assertAlmostEqual(sum(grouped.values()),encoded.sum(),places=12)
            for influence in result['explanation']['influences']:
                self.assertEqual(influence['direction'],'towards_difficulties' if grouped[influence['field']]>0 else 'towards_no_difficulties')
            normalized=preprocessing.named_steps['application'].transform(frame)
            self.assertEqual(normalized.iloc[0]['DAYS_EMPLOYED_WAS_365243'],float(values.get('DAYS_EMPLOYED')==365243))
    def test_missing_model_has_no_fallback(self):
        with TestClient(create_app(replace(Settings(),model_path=ROOT/'models/cleaned_v1/missing.joblib')),client=('127.0.0.1',1111)) as client:
            self.assertEqual(client.post('/predict',json=self.yes).status_code,503)
            self.assertEqual(client.get('/model-info').json()['dataset_version'],'cleaned_v1')
            self.assertEqual(client.get('/model-info').json()['status'],'unavailable')
    def test_missing_config_or_mismatched_pins_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'active.json'
            for content in [None,{**Settings().active_config,'sha256':{**Settings().active_config['sha256'],'selection_path':'wrong'}}]:
                if content:path.write_text(json.dumps(content))
                with patch('joblib.load',side_effect=AssertionError('Do not deserialize mismatched bundle')):
                    with TestClient(create_app(Settings(active_config_path=path)),client=('127.0.0.1',1111)) as client:
                        self.assertEqual(client.get('/health').status_code,200)
                        self.assertEqual(client.post('/predict',json=self.yes).status_code,503)
                        self.assertEqual(client.get('/model-performance').status_code,503)
    def test_mismatched_performance_report_is_not_substituted(self):
        with tempfile.TemporaryDirectory() as temp:
            destination=Path(temp);(destination/'cleaned_v1').mkdir()
            for name in ['model_comparison.csv','final_test_metrics.json','evaluation_metadata.json']:
                shutil.copyfile(ROOT/'reports/cleaned_v1'/name,destination/'cleaned_v1'/name)
            path=destination/'cleaned_v1/final_test_metrics.json';saved=json.loads(path.read_text());saved['test']['tp']+=1;path.write_text(json.dumps(saved))
            with TestClient(create_app(replace(Settings(),reports_dir=destination)),client=('127.0.0.1',1111)) as client:
                self.assertEqual(client.get('/model-performance').status_code,503)
                self.assertEqual(client.post('/predict',json=self.yes).status_code,200)
    def test_explicit_original_config_rolls_predictions_back(self):
        settings=Settings(active_config_path=ROOT/'config/original_model.json')
        with TestClient(create_app(settings),client=('127.0.0.1',1111)) as client:
            result=client.post('/predict',json=self.yes).json()
            self.assertAlmostEqual(result['model_score'],.6167504674806955,places=12)
            self.assertEqual(client.get('/model-info').json()['dataset_version'],'original')
            self.assertEqual(result['explanation']['status'],'available')
            original=json.loads((ROOT/'reports/final_test_metrics.json').read_text())
            self.assertEqual(client.get('/model-performance').json()['final_test']['metrics'],original['test'])
