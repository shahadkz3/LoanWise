"""Read-only adapter to LoanWise's existing frozen pipeline. Never fits or reads raw CSVs."""
from pathlib import Path
import hashlib
import importlib.metadata
import json
import math
import re
import sys
import warnings

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ASSETS = HERE / 'artifacts'
DECIMAL = re.compile(r'^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$')


def read_json(name):
    return json.loads((ASSETS / name).read_text())


def verify_files(*, include_model=True):
    manifest = read_json('manifest.json')
    for name, expected in manifest['artifacts'].items():
        if name == 'random_forest.joblib' and not include_model:
            continue
        if hashlib.sha256((ASSETS/name).read_bytes()).hexdigest() != expected:
            raise ValueError('Saved application artifacts do not match the reviewed version.')
    for name, expected in manifest['source_hashes'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != expected:
            raise ValueError('Existing LoanWise model modules do not match this Streamlit package.')
    return manifest


def load_bundle():
    manifest = verify_files()
    for package, version in manifest['packages'].items():
        if importlib.metadata.version(package) != version:
            raise ValueError('Use the matching dependencies from streamlit_app/requirements.txt.')
    backend = str(ROOT/'loanwise-backend')
    if backend not in sys.path:
        sys.path.insert(0, backend)
    import joblib
    from sklearn.exceptions import InconsistentVersionWarning
    from loanwise.explanations import IndividualExplainer
    schema = read_json('schema.json')
    # The trusted artifact is checksum-verified before joblib deserialization.
    with warnings.catch_warnings():
        warnings.simplefilter('error', InconsistentVersionWarning)
        pipeline = joblib.load(ASSETS/'random_forest.joblib')
    if pipeline.classes_.tolist() != [0, 1]:
        raise ValueError('Expected the reviewed binary model.')
    if pipeline.named_steps['classifier'].n_features_in_ != 137:
        raise ValueError('Unexpected active model feature dimension.')
    try:
        explainer = IndividualExplainer(pipeline, schema)
    except Exception:
        explainer = None
    return pipeline, explainer, schema, manifest


def parse_inputs(schema, supplied):
    expected = {f['original_column'] for f in schema['features']}
    if set(supplied)-expected:
        raise ValueError('Only documented original predictors are accepted.')
    values, errors = {}, {}
    for field in schema['features']:
        name = field['original_column']
        value = supplied.get(name)
        if value is None or (isinstance(value,str) and not value.strip()):
            values[name] = None
            if field['required']:
                errors[name] = 'This input is required.'
            continue
        if field['data_type'] == 'number':
            text = str(value).strip()
            if isinstance(value,bool) or not DECIMAL.fullmatch(text):
                errors[name] = 'Enter a finite number in the original dataset units.'
                continue
            number = float(text)
            if not math.isfinite(number):
                errors[name] = 'Enter a finite number.'
                continue
            values[name] = number
        elif field['data_type'] == 'binary_integer':
            if isinstance(value,bool) or str(value) not in ('0','1'):
                errors[name] = 'Select 0 or 1, or leave blank.'
            else:
                values[name] = int(value)
        else:
            if value not in field['allowed_categories']:
                errors[name] = 'Select a documented category.'
            else:
                values[name] = value
    return values, errors


def predict(bundle, supplied):
    import numpy as np
    import pandas as pd
    pipeline, explainer, schema, manifest = bundle
    values, errors = parse_inputs(schema, supplied)
    if errors:
        raise ValueError('Correct the highlighted input fields.')
    names = [f['original_column'] for f in schema['features']]
    frame = pd.DataFrame([{name:np.nan if values[name] is None else values[name] for name in names}])
    score = float(pipeline.predict_proba(frame)[0, pipeline.classes_.tolist().index(1)])
    if not math.isfinite(score) or not 0 <= score <= 1:
        raise ValueError('The saved model could not produce a valid result.')
    explanation = {'status':'unavailable','influences':[]}
    if explainer is not None:
        try:
            explanation = explainer.explain(frame, score)
        except Exception:
            pass
    # Numerical scores remain private to inference, never displayed in the result card.
    return {'classification':'Yes' if score >= manifest['threshold'] else 'No',
            'explanation':explanation, 'model_version':manifest['version']}
