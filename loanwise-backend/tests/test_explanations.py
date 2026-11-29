"""Controlled fixtures and actual frozen-pipeline explanation invariants."""
from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
import joblib
from fastapi.testclient import TestClient
from sklearn.ensemble import RandomForestClassifier
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loanwise.api import create_app
from loanwise.api_settings import ROOT
from loanwise.explanations import (IndividualExplainer, aggregate_fields, describe_influences,
                                   path_decomposition, transformed_field_mapping)

class ExplanationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context=TestClient(create_app(),client=('127.0.0.1',50000))
        cls.client=cls.context.__enter__();cls.runtime=cls.context.app.state.runtime
        cls.demo=json.loads((ROOT/'loanwise-backend/examples/demonstration_input.json').read_text())
    @classmethod
    def tearDownClass(cls):cls.context.__exit__(None,None,None)

    def frame(self, values):
        return pd.DataFrame([{name:np.nan if values.get(name) is None else values[name]
                              for name in self.runtime.selection['features']}])

    def test_known_tree_class_one_reference_and_signed_reconstruction(self):
        # Tiny synthetic test classifier only. Never train/retrain the LoanWise model.
        x=np.array([[0.],[0.],[1.],[1.]])
        forest=RandomForestClassifier(n_estimators=1,bootstrap=False,max_depth=1,random_state=42).fit(x,[0,0,1,1])
        for value,expected in [(0.,-.5),(1.,.5)]:
            row=np.array([[value]]);base,contrib=path_decomposition(forest,row)
            self.assertEqual(base,.5);self.assertEqual(contrib[0],expected)
            self.assertAlmostEqual(base+contrib.sum(),forest.predict_proba(row)[0,1],places=12)
            # Choosing class zero would reverse these signs, so check both explicitly.
            self.assertAlmostEqual(1-(base+contrib.sum()),forest.predict_proba(row)[0,0],places=12)

    def test_mapping_all_encoded_channels_to_original_fields(self):
        explainer=self.runtime.explainer;mapping=explainer.mapping
        self.assertEqual(len(mapping),self.runtime.pipeline.named_steps['classifier'].n_features_in_)
        self.assertEqual(set(mapping),set(self.runtime.selection['features']))
        columns=explainer.preprocessing.named_steps['columns']
        for field,index in zip(self.runtime.selection['features'],range(20),strict=True):
            self.assertEqual(mapping[columns.output_indices_['missing'].start+index],field)
        self.assertEqual(mapping[columns.output_indices_['sentinel'].start],'DAYS_EMPLOYED')
        cursor=columns.output_indices_['categorical'].start
        encoder=columns.named_transformers_['categorical'].named_steps['encoder']
        inputs=next(inputs for name,_,inputs in columns.transformers_ if name=='categorical')
        for field,categories in zip(inputs,encoder.categories_,strict=True):
            self.assertEqual(mapping[cursor:cursor+len(categories)],(field,)*len(categories));cursor+=len(categories)

    def test_aggregation_is_signed_sum_before_ranking(self):
        grouped=aggregate_fields(['AMT_CREDIT','AMT_CREDIT','FLAG_PHONE'],np.array([.1,-.095,-.04]),['AMT_CREDIT','FLAG_PHONE'])
        self.assertAlmostEqual(grouped['AMT_CREDIT'],.005)
        self.assertAlmostEqual(sum(grouped.values()),-.035)
        influences=describe_influences(grouped,pd.DataFrame([{'AMT_CREDIT':0,'FLAG_PHONE':0}]),minimum=.004)
        self.assertEqual(influences[0]['field'],'FLAG_PHONE')
        self.assertEqual(influences[0]['direction'],'towards_no_difficulties')
        self.assertEqual(influences[1]['direction'],'towards_difficulties')

    def test_actual_score_parity_reconstruction_and_no_fitted_state_change(self):
        pipeline=self.runtime.pipeline;before=joblib.hash(pipeline)
        frame=self.frame(self.demo);score=float(pipeline.predict_proba(frame)[0,1])
        matrix=pipeline.named_steps['preprocessing'].transform(frame)
        base,encoded=path_decomposition(pipeline.named_steps['classifier'],matrix)
        self.assertAlmostEqual(base+sum(encoded),score,places=10)
        response=self.client.post('/predict',json=self.demo);self.assertEqual(response.status_code,200)
        result=response.json();self.assertAlmostEqual(result['model_score'],score,places=12)
        self.assertEqual(result['explanation']['status'],'available')
        legacy={'model_score','score_kind','calibrated_probability','threshold','review_flag','model_version','schema_version','interpretation','input_units'}
        self.assertEqual(set(result),legacy|{'explanation'})
        self.assertEqual(result['explanation']['explained_class'],1)
        self.assertLessEqual(len(result['explanation']['influences']),3)
        grouped=aggregate_fields(self.runtime.explainer.mapping,encoded,self.runtime.selection['features'])
        for influence in result['explanation']['influences']:
            self.assertEqual(set(influence),{'field','label','direction','input_state','description'})
            self.assertFalse(any(character.isdigit() for character in influence['description']))
            self.assertEqual(influence['direction'],'towards_difficulties' if grouped[influence['field']]>0 else 'towards_no_difficulties')
        self.assertEqual(joblib.hash(pipeline),before)
        self.assertEqual(result['review_flag'],score>=.5)

    def test_missing_and_placeholder_language_never_claims_provided_input(self):
        raw=pd.DataFrame([{'OWN_CAR_AGE':np.nan,'DAYS_EMPLOYED':365243,'FLAG_PHONE':0}])
        influences=describe_influences({'OWN_CAR_AGE':.08,'DAYS_EMPLOYED':-.05,'FLAG_PHONE':.03},raw)
        self.assertEqual([i['input_state'] for i in influences],['missing','employment_placeholder','provided'])
        self.assertIn('Missing information',influences[0]['description'])
        self.assertIn('treated as missing',influences[1]['description'])
        self.assertNotIn('365243',influences[1]['description'])
        minimal={key:self.demo[key] for key in ['NAME_CONTRACT_TYPE','AMT_INCOME_TOTAL','AMT_CREDIT']}
        result=self.client.post('/predict',json=minimal).json()
        self.assertEqual(result['explanation']['status'],'available')
        for influence in result['explanation']['influences']:
            if influence['field'] not in minimal:self.assertEqual(influence['input_state'],'missing')
        result=self.client.post('/predict',json={**self.demo,'DAYS_EMPLOYED':365243}).json()
        self.assertEqual(result['explanation']['status'],'available')

    def test_fewer_than_three_or_no_meaningful_influences(self):
        raw=pd.DataFrame([{'AMT_CREDIT':0,'FLAG_PHONE':0}])
        self.assertEqual(describe_influences({'AMT_CREDIT':.001,'FLAG_PHONE':-.002},raw),[])
        self.assertEqual(len(describe_influences({'AMT_CREDIT':.03,'FLAG_PHONE':0},raw)),1)

    def test_explanation_failure_does_not_change_prediction_or_leak_exception(self):
        expected=self.client.post('/predict',json=self.demo).json()
        with patch.object(self.runtime.explainer,'explain',side_effect=RuntimeError('PRIVATE_INPUT_DETAIL')):
            response=self.client.post('/predict',json=self.demo)
        self.assertEqual(response.status_code,200);result=response.json()
        self.assertAlmostEqual(result['model_score'],expected['model_score'],places=12)
        self.assertEqual(result['review_flag'],expected['review_flag'])
        self.assertEqual(result['explanation'],{'status':'unavailable','influences':[],'message':'Explanation currently unavailable'})
        self.assertNotIn('PRIVATE_INPUT_DETAIL',response.text)

    def test_score_reconstruction_mismatch_fails_explanation(self):
        with self.assertRaises(ValueError):self.runtime.explainer.explain(self.frame(self.demo),.01)

    def test_boundary_and_below_boundary_classification_when_explanation_fails(self):
        for score,yes in [(.499999,False),(.5,True),(.500001,True)]:
            with patch.object(self.runtime.pipeline,'predict_proba',return_value=np.array([[1-score,score]])),patch.object(self.runtime.explainer,'explain',side_effect=RuntimeError('controlled failure')):
                result=self.client.post('/predict',json=self.demo).json()
            self.assertEqual(result['review_flag'],yes);self.assertEqual(result['threshold'],.5)
            self.assertEqual(result['explanation']['status'],'unavailable')

if __name__=='__main__':unittest.main()
