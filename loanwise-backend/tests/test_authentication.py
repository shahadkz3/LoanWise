"""Locally generated RSA fixtures only; no AWS calls or production tokens."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch, MagicMock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from loanwise.api import create_app
from loanwise.api_settings import ROOT, Settings

ISSUER = 'https://cognito-idp.eu-west-1.amazonaws.com/eu-west-1_Fixture'
CLIENT = 'fixtureclient'

class AuthenticationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.rotated = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.settings = replace(Settings(active_config_path=ROOT / 'config/original_model.json'), auth_mode='cognito', cognito_issuer=ISSUER, cognito_client_id=CLIENT)
        cls.context = TestClient(create_app(cls.settings))
        cls.client = cls.context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None, None, None)

    def jwks(self, key=None, kid='fixture'):
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk((key or self.private).public_key()))
        return {'keys': [{**jwk, 'kid': kid, 'use': 'sig', 'alg': 'RS256'}]}

    def token(self, changes=None, key=None, kid='fixture'):
        claims = dict(iss=ISSUER, sub='synthetic-reviewer', client_id=CLIENT, token_use='access',
                      exp=int(time.time())+300, iat=int(time.time()), scope='openid email')
        claims.update(changes or {})
        return jwt.encode(claims, key or self.private, algorithm='RS256', headers={'kid': kid})

    def fetch(self, data=None):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(data or self.jwks()).encode()
        return patch('urllib.request.OpenerDirector.open', return_value=response)

    def test_valid_and_invalid_claims_and_signature(self):
        cases = [({}, None, 200), ({'exp': int(time.time())-10}, None, 401),
                 ({'iss': 'https://wrong.example'}, None, 401), ({'client_id': 'wrong'}, None, 401),
                 ({'token_use': 'id', 'aud': CLIENT}, None, 401), ({}, self.rotated, 401),
                 ({'scope': 'email'}, None, 403)]
        with self.fetch():
            for changes, key, status in cases:
                with self.subTest(changes=changes, wrong_key=key is not None):
                    token = self.token(changes, key)
                    response = self.client.get('/feature-schema', headers={'Authorization': 'Bearer '+token})
                    self.assertEqual(response.status_code, status)
                    self.assertNotIn(token, response.text)

    def test_missing_and_malformed_on_every_protected_route(self):
        for path in ['/model-info', '/feature-schema', '/model-performance', '/data-quality', '/dashboard', '/predict']:
            response = self.client.post(path, json={}) if path == '/predict' else self.client.get(path)
            self.assertEqual(response.status_code, 401, path)
            self.assertIn('Bearer', response.headers['www-authenticate'])
        self.assertEqual(self.client.get('/dashboard', headers={'Authorization': 'Bearer invalid'}).status_code, 401)

    def test_public_health_has_no_internal_details(self):
        self.assertEqual(self.client.get('/health').json(), {'api': {'available': True}})

    def test_cache_and_rotation(self):
        # Isolate key cache from other tests; exercise real PyJWKClient HTTP/cache path.
        with TestClient(create_app(self.settings)) as client:
            with self.fetch() as fetch:
                for _ in range(2):
                    self.assertEqual(client.get('/feature-schema', headers={'Authorization': 'Bearer '+self.token()}).status_code, 200)
                self.assertEqual(fetch.call_count, 1)
            with self.fetch(self.jwks(self.rotated, 'rotated')) as fetch, patch('jwt.jwks_client.time.monotonic', return_value=time.monotonic()+31):
                self.assertEqual(client.get('/feature-schema', headers={'Authorization': 'Bearer '+self.token(key=self.rotated, kid='rotated')}).status_code, 200)
                self.assertEqual(fetch.call_count, 1)

    def test_jwks_outage_fails_closed(self):
        from urllib.error import URLError
        with TestClient(create_app(self.settings)) as client, patch('urllib.request.OpenerDirector.open', side_effect=URLError('fixture outage')):
            self.assertEqual(client.get('/feature-schema', headers={'Authorization': 'Bearer '+self.token()}).status_code, 503)

    def test_authenticated_prediction_retains_frozen_demo_score(self):
        demo = json.loads((Path(__file__).resolve().parents[1] / 'examples/demonstration_input.json').read_text())
        with self.fetch():
            response = self.client.post('/predict', json=demo, headers={'Authorization': 'Bearer '+self.token()})
        self.assertEqual(response.status_code, 200)
        self.assertAlmostEqual(response.json()['model_score'], 0.6167504674806955, places=12)
        self.assertEqual(response.json()['threshold'], .5)
        self.assertTrue(response.json()['review_flag'])

    def test_production_configuration_cannot_bypass(self):
        for updates in [dict(environment='production'), dict(environment='production', auth_mode='local-development'),
                        dict(environment='production', auth_mode='cognito'), dict(auth_mode='unexpected')]:
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                replace(Settings(active_config_path=ROOT / 'config/original_model.json'), **updates)
        settings = replace(self.settings, environment='production', allowed_origins=('https://frontend.example',))
        with TestClient(create_app(settings)) as client:
            self.assertEqual(client.get('/dashboard').status_code, 401)
            self.assertEqual(client.get('/docs').status_code, 404)
            self.assertEqual(client.get('/openapi.json').status_code, 404)

    def test_development_refuses_non_loopback_clients(self):
        with TestClient(create_app(Settings(active_config_path=ROOT / 'config/original_model.json')), client=('192.0.2.1', 1234)) as client:
            self.assertEqual(client.get('/dashboard').status_code, 403)

    def test_lambda_cannot_default_to_development_bypass(self):
        with patch.dict('os.environ', {'AWS_LAMBDA_FUNCTION_NAME': 'controlled-fixture'}), self.assertRaises(ValueError):
            Settings(active_config_path=ROOT / 'config/original_model.json')

    def test_cors_accepts_bearer_preflight(self):
        response = self.client.options('/predict', headers={'Origin': 'http://localhost:5173',
            'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'authorization,content-type'})
        self.assertEqual(response.status_code, 200)

if __name__ == '__main__':
    unittest.main()
