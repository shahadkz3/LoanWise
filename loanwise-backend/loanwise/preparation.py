"""Schema-driven, leakage-safe preparation shared by local training and inference."""

from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import MissingIndicator, SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.utils.validation import check_is_fitted

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = PROJECT_ROOT / 'docs/feature_schema.json'
SOURCE_PATH = PROJECT_ROOT / 'data/raw/application_train.csv'
SENTINEL_FLAG = 'DAYS_EMPLOYED_WAS_365243'


def sha256(path):
    with Path(path).open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def load_schema(path=SCHEMA_PATH):
    schema = json.loads(Path(path).read_text())
    names = feature_names(schema)
    if len(names) != len(set(names)) or {'TARGET', 'SK_ID_CURR'} & set(names):
        raise ValueError('Schema must have unique predictors and exclude target/identifier.')
    return schema


def feature_names(schema):
    return [feature['original_column'] for feature in schema['features']]


class ApplicationFeatures(TransformerMixin, BaseEstimator):
    """Deterministic schema checks and sentinel correction; never learns from labels."""

    def __init__(self, schema):
        self.schema = schema

    def fit(self, X, y=None):
        self.transform(X)
        self.feature_names_in_ = np.array(feature_names(self.schema), dtype=object)
        self.n_features_in_ = len(self.feature_names_in_)
        return self

    def transform(self, X):
        if not isinstance(X, pd.DataFrame):
            raise TypeError('Provide a DataFrame with original feature names.')
        names = feature_names(self.schema)
        if not X.columns.is_unique:
            raise ValueError('Duplicate input column names.')
        if set(X.columns) - set(names):
            raise ValueError('Unexpected input columns; identifiers and target are prohibited.')
        result = X.reindex(columns=names).copy()
        for feature in self.schema['features']:
            name = feature['original_column']
            values = result[name]
            if feature['required'] and values.isna().any():
                raise ValueError(f'Required feature is missing: {name}')
            if feature['preprocessing_group'] == 'numeric':
                values = pd.to_numeric(values, errors='raise').astype(float)
                if np.isinf(values.to_numpy()).any():
                    raise ValueError(f'Infinite numeric input: {name}')
            elif feature['data_type'] == 'binary_integer':
                values = pd.to_numeric(values, errors='raise').astype(float)
                if not values.dropna().isin([0, 1]).all():
                    raise ValueError(f'Expected binary 0/1: {name}')
                values = values.map(lambda v: np.nan if pd.isna(v) else str(int(v)))
            else:
                values = values.map(lambda v: np.nan if pd.isna(v) else str(v))
                if values.eq('__MISSING__').any():
                    raise ValueError('Reserved missing-value token cannot be supplied.')
            result[name] = values
        result[SENTINEL_FLAG] = result['DAYS_EMPLOYED'].eq(365243).astype(float)
        result.loc[result[SENTINEL_FLAG].eq(1), 'DAYS_EMPLOYED'] = np.nan
        # Convert pandas nullable strings to numpy-compatible object/NaN for sklearn.
        for feature in self.schema['features']:
            if feature['preprocessing_group'] == 'categorical':
                name = feature['original_column']
                result[name] = result[name].astype(object).where(result[name].notna(), np.nan)
        return result

    def get_feature_names_out(self, input_features=None):
        return np.array(feature_names(self.schema) + [SENTINEL_FLAG], dtype=object)


def make_preprocessor(schema=None):
    """Return an unfitted pipeline. Pass only training X to fit; never pass TARGET."""
    schema = load_schema() if schema is None else schema
    numeric = [f['original_column'] for f in schema['features']
               if f['preprocessing_group'] == 'numeric']
    categorical = [f['original_column'] for f in schema['features']
                   if f['preprocessing_group'] == 'categorical']
    columns = ColumnTransformer([
        ('numeric', Pipeline([
            ('imputer', SimpleImputer(strategy='median', keep_empty_features=True)),
            ('scaler', StandardScaler()),
        ]), numeric),
        ('categorical', Pipeline([
            ('imputer', SimpleImputer(strategy='constant', fill_value='__MISSING__',
                                      keep_empty_features=True)),
            ('encoder', OneHotEncoder(handle_unknown='ignore', sparse_output=True)),
        ]), categorical),
        ('missing', MissingIndicator(features='all', error_on_new=False), feature_names(schema)),
        ('sentinel', 'passthrough', [SENTINEL_FLAG]),
    ], remainder='drop', sparse_threshold=1.0)
    return Pipeline([('application', ApplicationFeatures(schema)), ('columns', columns)])


def split_indices(frame, random_state=42):
    """Stratified 70/15/15 row-index partitions with explicit rounding by sklearn."""
    if not frame.index.is_unique:
        raise ValueError('Row index must be unique.')
    if frame['SK_ID_CURR'].isna().any() or frame['SK_ID_CURR'].duplicated().any():
        raise ValueError('Identifiers must be complete and unique before splitting.')
    target = frame['TARGET']
    if target.isna().any() or set(target.unique()) != {0, 1}:
        raise ValueError('TARGET must contain both 0 and 1, and no missing/other values.')
    train, holdout = train_test_split(frame.index.to_numpy(), test_size=.30,
                                      random_state=random_state, stratify=target)
    validation, test = train_test_split(holdout, test_size=.50, random_state=random_state,
                                       stratify=frame.loc[holdout, 'TARGET'])
    partitions = {'train': train, 'validation': validation, 'test': test}
    verify_partitions(frame, partitions)
    return partitions


def verify_partitions(frame, partitions):
    seen_rows, seen_ids = set(), set()
    for name, indices in partitions.items():
        rows = set(indices)
        ids = set(frame.loc[indices, 'SK_ID_CURR'])
        if len(rows) != len(indices) or seen_rows & rows or seen_ids & ids:
            raise ValueError(f'Duplicate or overlapping partition: {name}')
        if set(frame.loc[indices, 'TARGET'].unique()) != {0, 1}:
            raise ValueError(f'Partition lacks both target classes: {name}')
        seen_rows.update(rows)
        seen_ids.update(ids)
    if seen_rows != set(frame.index) or seen_ids != set(frame['SK_ID_CURR']):
        raise ValueError('Partitions do not cover the retained dataset.')


def finite_matrix(matrix):
    """Check sparse stored values without densifying the full applicant matrix."""
    from scipy import sparse
    values = matrix.data if sparse.issparse(matrix) else np.asarray(matrix)
    if matrix.shape[1] == 0 or not np.isfinite(values).all():
        raise ValueError('Preprocessing produced empty or non-finite model inputs.')


def verify_fitted_training_state(pipeline, X_train):
    """Check imputer/scaler/vocabulary against training X, independent of holdouts."""
    check_is_fitted(pipeline.named_steps['columns'])
    normalized = pipeline.named_steps['application'].transform(X_train)
    columns = pipeline.named_steps['columns']
    numeric = columns.transformers_[0][2]
    categorical = columns.transformers_[1][2]
    imputer = columns.named_transformers_['numeric'].named_steps['imputer']
    expected = normalized[numeric].median().fillna(0).to_numpy()
    np.testing.assert_allclose(imputer.statistics_, expected)
    imputed = normalized[numeric].fillna(dict(zip(numeric, expected))).to_numpy()
    scaler = columns.named_transformers_['numeric'].named_steps['scaler']
    np.testing.assert_allclose(scaler.mean_, imputed.mean(axis=0))
    np.testing.assert_allclose(scaler.var_, imputed.var(axis=0))
    encoder = columns.named_transformers_['categorical'].named_steps['encoder']
    for name, learned in zip(categorical, encoder.categories_):
        expected_values = set(normalized[name].fillna('__MISSING__'))
        if set(learned) != expected_values:
            raise ValueError(f'Encoder vocabulary differs from training data: {name}')


def load_partition(name, processed_dir=None, source=SOURCE_PATH):
    """Reconstruct separated X/y/IDs in saved membership order; verify source first."""
    if name not in {'train', 'validation', 'test'}:
        raise ValueError('Unknown partition.')
    processed_dir = PROJECT_ROOT / 'data/processed' if processed_dir is None else Path(processed_dir)
    manifest = json.loads((processed_dir / 'preparation_manifest.json').read_text())
    if sha256(source) != manifest['raw_sha256'] or sha256(SCHEMA_PATH) != manifest['schema_sha256']:
        raise ValueError('Raw source or schema differs from prepared version.')
    filename = f'{name}_ids.csv'
    if sha256(processed_dir / filename) != manifest['files_sha256'][filename]:
        raise ValueError('Membership checksum mismatch.')
    ids = pd.read_csv(processed_dir / filename)['SK_ID_CURR']
    if ids.isna().any() or ids.duplicated().any():
        raise ValueError('Invalid membership IDs.')
    frame = pd.read_csv(source, low_memory=False).set_index('SK_ID_CURR', drop=False)
    selected = frame.loc[ids.to_numpy()]
    X = selected[feature_names(load_schema())].reset_index(drop=True)
    y = selected['TARGET'].reset_index(drop=True)
    return X, y, ids
