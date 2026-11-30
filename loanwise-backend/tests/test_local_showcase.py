"""Local showcase needs no credential environment, Cognito lookup or network service."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from loanwise.api import create_app
from loanwise.api_settings import ROOT,Settings

class LocalShowcaseTests(unittest.TestCase):
    def test_all_local_api_pages_and_demos_without_cloud_settings_or_network(self):
        environment={'LOANWISE_ENV':'development','LOANWISE_AUTH_MODE':'local-development',
                     'LOANWISE_ACTIVE_MODEL_CONFIG':str(ROOT/'config/active_model.json')}
        with patch.dict(os.environ,environment,clear=True), \
                patch('loanwise.authentication.PyJWKClient',side_effect=AssertionError('Local mode must not create a Cognito key client')) as keys, \
                patch('socket.create_connection',side_effect=AssertionError('Local ASGI showcase must not need a network service')):
            settings=Settings()
            self.assertEqual(settings.cognito_issuer,'');self.assertEqual(settings.cognito_client_id,'')
            self.assertFalse(any(name.startswith('AWS_') for name in os.environ))
            with TestClient(create_app(settings),client=('127.0.0.1',1111)) as client:
                for path in ['/health','/model-info','/feature-schema','/dashboard','/data-quality','/model-performance']:
                    self.assertEqual(client.get(path).status_code,200,path)
                self.assertFalse(client.get('/model-info').json()['authentication_implemented'])
                for filename,flag in [('demonstration_input.json',True),('demonstration_no.json',False)]:
                    values=json.loads((ROOT/'loanwise-backend/examples'/filename).read_text())
                    response=client.post('/predict',json=values)
                    self.assertEqual(response.status_code,200)
                    self.assertEqual(response.json()['review_flag'],flag)
                    self.assertEqual(response.json()['explanation']['status'],'available')
            keys.assert_not_called()
