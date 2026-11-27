"""Reusable Stage 4 training/validation helpers. No test-partition loader or splitter."""

import csv
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score, confusion_matrix, f1_score, precision_score,
    recall_score, roc_auc_score,
)

from .preparation import PROJECT_ROOT, feature_names, load_schema, sha256

THRESHOLDS = (0.50, 0.10, 0.20, 0.30, 0.40, 0.60)


def load_training_validation(root=PROJECT_ROOT):
    """Use saved ordered memberships only; never open test_ids.csv or recreate splits.

    The combined raw file must be scanned, but only train/validation members are
    retained. No test features/targets are transformed, summarized, or scored.
    """
    root = Path(root)
    processed = root / 'data/processed'
    source = root / 'data/raw/application_train.csv'
    schema_path = root / 'docs/feature_schema.json'
    manifest = json.loads((processed / 'preparation_manifest.json').read_text())
    if sha256(source) != manifest['raw_sha256'] or sha256(schema_path) != manifest['schema_sha256']:
        raise ValueError('Source/schema differs from Stage 3; no training performed.')
    schema = load_schema(schema_path)
    features = feature_names(schema)
    if features != manifest['features']:
        raise ValueError('Selected features/order differ from prepared membership provenance.')
    memberships = {}
    for name in ('train', 'validation'):
        filename = f'{name}_ids.csv'
        if sha256(processed / filename) != manifest['files_sha256'][filename]:
            raise ValueError('Saved membership checksum mismatch.')
        ids = pd.read_csv(processed / filename)['SK_ID_CURR']
        if ids.isna().any() or ids.duplicated().any():
            raise ValueError('Saved membership must be unique and complete.')
        if len(ids) != manifest['partitions'][name]['rows']:
            raise ValueError('Membership size differs from preparation.')
        memberships[name] = ids
    if set(memberships['train']) & set(memberships['validation']):
        raise ValueError('Training and validation overlap.')
    wanted = set(memberships['train']) | set(memberships['validation'])
    # Filter CSV strings by ID before pandas type/NA inference, so even dtype
    # inference cannot depend on reserved test features or labels.
    wanted_strings = {str(value) for value in wanted}
    columns = features + ['SK_ID_CURR', 'TARGET']
    chunks, buffer = [], []

    def parse_selected(records):
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(records)
        stream.seek(0)
        return pd.read_csv(stream, low_memory=False)

    with source.open(newline='') as stream:
        reader = csv.reader(stream)
        header = next(reader)
        positions = [header.index(column) for column in columns]
        id_position = header.index('SK_ID_CURR')
        for row in reader:
            if row[id_position] not in wanted_strings:
                continue
            buffer.append([row[position] for position in positions])
            if len(buffer) >= 25_000:
                chunks.append(parse_selected(buffer))
                buffer = []
    if buffer:
        chunks.append(parse_selected(buffer))
    if not chunks:
        raise ValueError('No saved train/validation members found.')
    frame = pd.concat(chunks, ignore_index=True).set_index('SK_ID_CURR')
    if not frame.index.is_unique or set(frame.index) != wanted:
        raise ValueError('Saved membership cannot be reconstructed uniquely from source.')
    result = {}
    for name, ids in memberships.items():
        selected = frame.loc[ids.to_numpy()]
        X = selected[features].reset_index(drop=True)
        y = selected['TARGET'].reset_index(drop=True)
        if y.isna().any() or set(y.unique()) != {0, 1}:
            raise ValueError('Train/validation labels must contain both 0 and 1 only.')
        counts = y.value_counts()
        for label in (0, 1):
            if int(counts[label]) != manifest['partitions'][name][f'target_{label}']:
                raise ValueError('Target counts differ from preparation.')
        result[name] = (X, y, ids)
    return result, schema, manifest


def estimators():
    """Fixed settings chosen before validation, not a validation hyperparameter search."""
    return {
        'dummy_prior': DummyClassifier(strategy='prior', random_state=42),
        'logistic_regression': LogisticRegression(
            C=1.0, solver='lbfgs', l1_ratio=0.0, class_weight='balanced',
            max_iter=1000, tol=1e-4, random_state=42,
        ),
        'random_forest': RandomForestClassifier(
            n_estimators=80, max_depth=12, min_samples_leaf=40,
            max_features='sqrt', bootstrap=True, max_samples=0.65,
            class_weight='balanced_subsample', n_jobs=2, random_state=42,
        ),
    }


def positive_scores(pipeline, X):
    probabilities = np.asarray(pipeline.predict_proba(X))
    classes = pipeline.classes_.tolist()
    if set(classes) != {0, 1} or probabilities.shape != (len(X), 2):
        raise ValueError('Expected a two-class pipeline with TARGET labels 0/1.')
    if not np.isfinite(probabilities).all() or ((probabilities < 0) | (probabilities > 1)).any():
        raise ValueError('Invalid model scores.')
    np.testing.assert_allclose(probabilities.sum(axis=1), 1, atol=1e-10)
    return probabilities[:, classes.index(1)]


def validation_metrics(y, scores, threshold):
    """TARGET=1 is positive. Review flags use score >= threshold, including ties."""
    y, scores = np.asarray(y), np.asarray(scores)
    if set(np.unique(y)) != {0, 1} or len(y) != len(scores):
        raise ValueError('Both target classes and matching score lengths are required.')
    if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
        raise ValueError('Scores must be finite and between 0 and 1.')
    if not 0 <= threshold <= 1:
        raise ValueError('Threshold must be between 0 and 1.')
    flags = scores >= threshold
    tn, fp, fn, tp = map(int, confusion_matrix(y, flags, labels=[0, 1]).ravel())
    return {
        'threshold': float(threshold),
        'average_precision': float(average_precision_score(y, scores)),
        'roc_auc': float(roc_auc_score(y, scores)),
        'precision': float(precision_score(y, flags, zero_division=0)),
        'precision_defined': bool(flags.any()),
        'recall': float(recall_score(y, flags, zero_division=0)),
        'f1': float(f1_score(y, flags, zero_division=0)),
        'tn': tn, 'fp': fp, 'fn': fn, 'tp': tp,
        'flagged_count': int(flags.sum()),
        'flagged_percentage': float(flags.mean() * 100),
        'validation_rows': len(y), 'positive_count': int(y.sum()),
    }


def recommend(comparison, thresholds):
    """Predeclared research criteria, not an assertion of business optimality."""
    candidates = comparison[comparison['model'] != 'dummy_prior']
    ranked = candidates.sort_values(['average_precision', 'roc_auc', 'model'],
                                    ascending=[False, False, True])
    model = ranked.iloc[0]['model']
    rows = thresholds[thresholds['model'] == model]
    choice = rows.sort_values(['f1', 'flagged_percentage', 'threshold'],
                             ascending=[False, True, False]).iloc[0]
    return model, choice
