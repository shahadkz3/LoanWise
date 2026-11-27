"""Local unauthenticated FastAPI API. Requests never read raw data or fit models."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import numpy as np
import pandas as pd
from pydantic import BaseModel

from .api_contract import INPUT_POLICY, input_model
from .api_runtime import Runtime, read_json
from .api_settings import Settings


def create_app(settings=None):
    settings = Settings() if settings is None else settings
    try:
        schema = read_json(settings.schema_path)
        Input = input_model(schema)
    except (OSError, ValueError, KeyError, TypeError):
        schema = None
        Input = dict
    runtime = Runtime(settings, schema)

    @asynccontextmanager
    async def lifespan(app):
        runtime.startup()
        yield
        runtime.pipeline = None

    app = FastAPI(title='LoanWise Local API', version='0.1.0', lifespan=lifespan,
                  description='Academic loan-review support prototype. Local only; authentication is not implemented. Scores are uncalibrated. No automatic lending decisions.')
    app.state.runtime = runtime
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.allowed_origins),
                       allow_credentials=False, allow_methods=['GET', 'POST'],
                       allow_headers=['Content-Type'])

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Do not echo submitted financial values, request bodies, or parser context.
        errors = [{'loc': list(error['loc']), 'msg': error['msg'], 'type': error['type']}
                  for error in exc.errors()]
        return JSONResponse(status_code=422, content={'code': 'INPUT_VALIDATION_ERROR', 'detail': errors})

    @app.get('/health')
    def health():
        return {'api': {'available': True},
                'model': {'ready': runtime.pipeline is not None, 'reason': runtime.model_error,
                          'version': runtime.version},
                'authentication': {'implemented': False, 'scope': 'local development only'}}

    @app.get('/feature-schema')
    def feature_schema():
        if runtime.schema is None:
            raise HTTPException(503, detail={'code': 'SCHEMA_UNAVAILABLE'})
        return {'status': 'available', 'schema': runtime.schema, 'api_input_policy': INPUT_POLICY}

    @app.get('/model-info')
    def model_info():
        if not runtime.selection or not runtime.schema or not runtime.limitations:
            raise HTTPException(503, detail={'code': 'MODEL_INFORMATION_UNAVAILABLE'})
        return {'status': 'ready' if runtime.pipeline is not None else 'unavailable',
                'name': runtime.selection['model'], 'model_version': runtime.version,
                'threshold': runtime.selection['threshold'], 'review_rule': 'model_score >= threshold',
                'selected_features': runtime.selection['features'],
                'schema_version': runtime.schema['schema_version'],
                'target_definition': runtime.schema['target'],
                'limitations': runtime.limitations,
                'score_kind': 'uncalibrated_model_score', 'calibrated_probability': False,
                'threshold_status': 'provisional, not business-optimal',
                'purpose': 'Academic loan-review support prototype', 'authentication_implemented': False}

    def report(name):
        value = runtime.reports.get(name)
        if value is None:
            raise HTTPException(503, detail={'code': 'REPORT_UNAVAILABLE', 'report': name})
        return value

    @app.get('/model-performance')
    def model_performance():
        return report('performance')

    @app.get('/data-quality')
    def data_quality():
        return report('data_quality')

    @app.get('/dashboard')
    def dashboard():
        return report('dashboard')

    @app.post('/predict')
    def predict(payload: Input):
        if runtime.pipeline is None:
            raise HTTPException(503, detail={'code': 'MODEL_UNAVAILABLE', 'reason': runtime.model_error})
        values = payload.model_dump() if isinstance(payload, BaseModel) else payload
        # Explicitly null/omitted optional fields stay missing, including numerical zero.
        frame = pd.DataFrame([{name: np.nan if values.get(name) is None else values[name]
                               for name in runtime.selection['features']}])
        try:
            # Saved Pipeline does schema normalization + preprocessing exactly once.
            probabilities = runtime.pipeline.predict_proba(frame)
            score = float(probabilities[0, runtime.pipeline.classes_.tolist().index(1)])
            if not np.isfinite(score) or not 0 <= score <= 1:
                raise ValueError('Invalid model output.')
        except Exception:
            raise HTTPException(503, detail={'code': 'INFERENCE_UNAVAILABLE',
                                            'message': 'The saved pipeline could not score this validated input.'}) from None
        threshold = runtime.selection['threshold']
        return {'model_score': score, 'score_kind': 'uncalibrated_model_score',
                'calibrated_probability': False, 'threshold': threshold,
                'review_flag': score >= threshold, 'model_version': runtime.version,
                'schema_version': runtime.schema['schema_version'],
                'interpretation': 'Support for human loan review only; score calibration is not established.',
                'input_units': INPUT_POLICY['numeric_units']}

    return app
