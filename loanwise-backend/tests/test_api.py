"""Real-artifact local API contracts; all applicant inputs below are synthetic."""

from dataclasses import replace
import csv
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joblib
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from functools import partial
TestClient = partial(TestClient, client=('127.0.0.1', 50000))

from loanwise.api import create_app
from loanwise.api_settings import Settings, ROOT


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads((ROOT / 'docs/feature_schema.json').read_text())
        cls.demo = json.loads((ROOT / 'loanwise-backend/examples/demonstration_input.json').read_text())
        cls.app = create_app(Settings(active_config_path=ROOT / 'config/original_model.json'))
        cls.context = TestClient(cls.app)
        cls.client = cls.context.__enter__()
        cls.direct = joblib.load(ROOT / 'models/random_forest.joblib')

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None, None, None)

    def direct_score(self, values):
        columns = [f['original_column'] for f in self.schema['features']]
        frame = pd.DataFrame([{name: np.nan if values.get(name) is None else values[name] for name in columns}])
        return float(self.direct.predict_proba(frame)[0, self.direct.classes_.tolist().index(1)])

    def test_health_and_model_info(self):
        health = self.client.get('/health').json()
        self.assertTrue(health['api']['available'])
        self.assertEqual(health, {'api': {'available': True}})
        info = self.client.get('/model-info').json()
        self.assertEqual(info['name'], 'random_forest')
        self.assertEqual(info['threshold'], .5)
        self.assertEqual(len(info['selected_features']), 20)
        self.assertTrue(info['limitations'])
        self.assertFalse(info['calibrated_probability'])

    def test_real_prediction_matches_saved_pipeline_and_threshold(self):
        response = self.client.post('/predict', json=self.demo)
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertAlmostEqual(result['model_score'], self.direct_score(self.demo), places=12)
        self.assertEqual(result['threshold'], .5)
        self.assertEqual(result['review_flag'], result['model_score'] >= .5)
        self.assertEqual(result['score_kind'], 'uncalibrated_model_score')
        self.assertFalse(result['calibrated_probability'])
        self.assertEqual(result['model_version'], self.client.get('/model-info').json()['model_version'])
        self.assertNotIn('feature_explanations', result)

    def test_prediction_and_explanation_preprocess_original_inputs_independently(self):
        preprocessing = self.app.state.runtime.pipeline.named_steps['preprocessing']
        with patch.object(preprocessing, 'transform', wraps=preprocessing.transform) as transformed:
            self.assertEqual(self.client.post('/predict', json=self.demo).status_code, 200)
        self.assertEqual(transformed.call_count, 2)
        # Each path starts from the same original fields, never an encoded matrix.
        first, second = [call.args[0] for call in transformed.call_args_list]
        pd.testing.assert_frame_equal(first, second)
        self.assertEqual(first.columns.tolist(), self.app.state.runtime.selection['features'])

    def test_valid_zeros_preserved(self):
        values = {**self.demo, 'AMT_INCOME_TOTAL': 0, 'AMT_CREDIT': 0,
                  'AMT_ANNUITY': 0, 'DAYS_EMPLOYED': 0, 'FLAG_PHONE': 0}
        pipeline = self.app.state.runtime.pipeline
        with patch.object(pipeline, 'predict_proba', wraps=pipeline.predict_proba) as predict:
            response = self.client.post('/predict', json=values)
        self.assertEqual(response.status_code, 200, response.text)
        frame = predict.call_args.args[0]
        self.assertEqual(frame.loc[0, 'AMT_CREDIT'], 0)
        self.assertEqual(frame.loc[0, 'FLAG_PHONE'], 0)
        self.assertEqual(frame.loc[0, 'DAYS_EMPLOYED'], 0)
        self.assertAlmostEqual(response.json()['model_score'], self.direct_score(values), places=12)

    def test_optional_omitted_and_explicit_null(self):
        minimal = {key: self.demo[key] for key in ['NAME_CONTRACT_TYPE', 'AMT_INCOME_TOTAL', 'AMT_CREDIT']}
        first = self.client.post('/predict', json=minimal)
        second = self.client.post('/predict', json={**minimal, 'OWN_CAR_AGE': None, 'FLAG_EMAIL': None})
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(second.status_code, 200, second.text)
        self.assertAlmostEqual(first.json()['model_score'], self.direct_score(minimal), places=12)
        self.assertAlmostEqual(first.json()['model_score'], second.json()['model_score'], places=12)

    def test_invalid_names_types_categories_and_required_fields(self):
        invalid = [
            {**self.demo, 'TARGET': 0}, {**self.demo, 'SK_ID_CURR': 123},
            {**self.demo, 'unknown_field': 1}, {**self.demo, 'AMT_CREDIT': '500000'},
            {**self.demo, 'AMT_CREDIT': '500000 AED'}, {**self.demo, 'AMT_CREDIT': True},
            {**self.demo, 'AMT_CREDIT': None}, {**self.demo, 'FLAG_PHONE': 2},
            {**self.demo, 'FLAG_PHONE': False}, {**self.demo, 'FLAG_PHONE': '0'},
            {**self.demo, 'NAME_CONTRACT_TYPE': 'not_a_contract'},
            {**self.demo, 'OCCUPATION_TYPE': 'not_in_allowed_catalog'},
            {key: value for key, value in self.demo.items() if key != 'AMT_CREDIT'},
        ]
        for values in invalid:
            with self.subTest(fields=list(values)):
                response = self.client.post('/predict', json=values)
                self.assertEqual(response.status_code, 422, response.text)
                self.assertEqual(response.json()['code'], 'INPUT_VALIDATION_ERROR')
                self.assertTrue(response.json()['detail'])

    def test_error_response_never_echoes_submitted_values(self):
        response = self.client.post('/predict', json={**self.demo, 'AMT_CREDIT': 'PRIVATE_FINANCIAL_DETAIL'})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn('PRIVATE_FINANCIAL_DETAIL', response.text)
        self.assertNotIn('"input"', response.text)

    def test_non_finite_and_malformed_json_rejected(self):
        for token in ['NaN', 'Infinity', '-Infinity']:
            payload = json.dumps(self.demo).replace('500000', token)
            response = self.client.post('/predict', content=payload, headers={'content-type': 'application/json'})
            self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.client.post('/predict', content='{', headers={'content-type': 'application/json'}).status_code, 422)

    def test_feature_schema_and_openapi(self):
        response = self.client.get('/feature-schema')
        self.assertEqual(response.json()['schema'], self.schema)
        specification = self.client.get('/openapi.json').json()
        contract = specification['components']['schemas']['ApplicantInput']
        self.assertEqual(len(contract['properties']), 20)
        self.assertFalse(contract['additionalProperties'])
        self.assertEqual(contract['required'], ['NAME_CONTRACT_TYPE', 'AMT_INCOME_TOTAL', 'AMT_CREDIT'])
        self.assertEqual(self.client.get('/docs').status_code, 200)

    def test_performance_matches_saved_artifacts(self):
        response = self.client.get('/model-performance')
        self.assertEqual(response.status_code, 200)
        actual = response.json()
        saved = json.loads((ROOT / 'reports/final_test_metrics.json').read_text())
        self.assertEqual(actual['final_test']['metrics'], saved['test'])
        self.assertEqual(actual['final_test']['dummy_prior_reference'], saved['dummy_prior_reference'])
        with (ROOT / 'reports/model_comparison.csv').open(newline='') as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(actual['validation']['comparisons_at_0_5']), len(rows))
        for value, row in zip(actual['validation']['comparisons_at_0_5'], rows):
            self.assertEqual(value['model'], row['model'])
            for metric in ['average_precision', 'roc_auc', 'precision', 'recall', 'f1']:
                self.assertEqual(value[metric], float(row[metric]))

    def test_aggregate_populations_and_denominators(self):
        dashboard = self.client.get('/dashboard').json()['data']
        self.assertEqual(dashboard['statistics']['row_count']['value'], 307511)
        self.assertEqual(dashboard['statistics']['column_count']['value'], 122)
        for stat in dashboard['statistics'].values():
            self.assertTrue(stat['population'])
            self.assertTrue(stat['definition'])
            self.assertGreater(stat['denominator']['value'], 0)
        target = {row['target_value']: row for row in dashboard['target_distribution']}
        self.assertEqual(target[1]['count']['value'], 24825)
        self.assertEqual(target[1]['percentage']['denominator']['value'], 307511)
        quality = self.client.get('/data-quality').json()['data']
        self.assertEqual(quality['stage_2']['statistics']['full_row_duplicate_excess']['value'], 0)
        self.assertEqual(quality['stage_3']['statistics']['employment_sentinel_to_missing']['value'], 55374)

    def test_requests_never_reload_model_read_csv_or_train(self):
        pipeline = self.app.state.runtime.pipeline
        with (patch('joblib.load', side_effect=AssertionError('No request-time deserialization')),
             patch('pandas.read_csv', side_effect=AssertionError('No request-time CSV scan')),
             patch.object(pipeline, 'fit', side_effect=AssertionError('No request-time fitting'))):
            for route in ['/health', '/model-info', '/feature-schema', '/model-performance', '/data-quality', '/dashboard']:
                self.assertEqual(self.client.get(route).status_code, 200)
            self.assertEqual(self.client.post('/predict', json=self.demo).status_code, 200)

    def test_local_cors(self):
        allowed = self.client.options('/predict', headers={'Origin': 'http://localhost:5173',
            'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'content-type'})
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.headers['access-control-allow-origin'], 'http://localhost:5173')
        refused = self.client.options('/predict', headers={'Origin': 'https://untrusted.example',
            'Access-Control-Request-Method': 'POST'})
        self.assertNotIn('access-control-allow-origin', refused.headers)


class ApiUnavailableTests(unittest.TestCase):
    def test_unavailable_model_keeps_api_alive(self):
        with tempfile.TemporaryDirectory() as temporary:
            settings = replace(Settings(active_config_path=ROOT / 'config/original_model.json'), model_path=Path(temporary) / 'missing.joblib')
            with TestClient(create_app(settings)) as client:
                self.assertTrue(client.get('/health').json()['api']['available'])
                self.assertEqual(client.get('/model-info').json()['status'], 'unavailable')
                response = client.post('/predict', json={'NAME_CONTRACT_TYPE': 'Cash loans', 'AMT_INCOME_TOTAL': 0, 'AMT_CREDIT': 0})
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()['detail']['code'], 'MODEL_UNAVAILABLE')

    def test_corrupt_model_not_deserialized(self):
        with tempfile.TemporaryDirectory() as temporary:
            artifact = Path(temporary) / 'corrupt.joblib'
            artifact.write_bytes(b'not a trusted model')
            with patch('joblib.load', side_effect=AssertionError('Must verify checksum first')) as loaded:
                with TestClient(create_app(replace(Settings(active_config_path=ROOT / 'config/original_model.json'), model_path=artifact))) as client:
                    self.assertEqual(client.get('/model-info').json()['status'], 'unavailable')
            loaded.assert_not_called()

    def test_missing_reports_return_unavailable_without_fallback(self):
        with tempfile.TemporaryDirectory() as temporary:
            with TestClient(create_app(replace(Settings(active_config_path=ROOT / 'config/original_model.json'), reports_dir=Path(temporary)))) as client:
                self.assertEqual(client.get('/model-info').json()['status'], 'ready')
                for route in ['/model-performance', '/data-quality', '/dashboard']:
                    response = client.get(route)
                    self.assertEqual(response.status_code, 503)
                    self.assertEqual(response.json()['detail']['code'], 'REPORT_UNAVAILABLE')

    def test_model_is_loaded_once_per_lifespan(self):
        with patch('joblib.load', wraps=joblib.load) as loaded:
            with TestClient(create_app(Settings(active_config_path=ROOT / 'config/original_model.json'))) as client:
                for _ in range(2):
                    self.assertEqual(client.get('/health').status_code, 200)
                    self.assertEqual(client.post('/predict', json={'NAME_CONTRACT_TYPE': 'Cash loans', 'AMT_INCOME_TOTAL': 0, 'AMT_CREDIT': 0}).status_code, 200)
            self.assertEqual(loaded.call_count, 1)

    def test_default_paths_independent_of_working_directory(self):
        previous = Path.cwd()
        with tempfile.TemporaryDirectory() as temporary:
            try:
                os.chdir(temporary)
                settings = Settings(active_config_path=ROOT / 'config/original_model.json')
                self.assertEqual(settings.model_path, ROOT / 'models/random_forest.joblib')
                with TestClient(create_app(settings)) as client:
                    self.assertEqual(client.get('/model-info').json()['status'], 'ready')
            finally:
                os.chdir(previous)


if __name__ == '__main__':
    unittest.main()
