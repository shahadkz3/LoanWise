"""Auditable Stage 3 local workflow; preprocessing only, no classifier."""

from datetime import datetime
import json
from pathlib import Path
import platform
from zoneinfo import ZoneInfo

import joblib
import numpy as np
import pandas as pd
from scipy import sparse
import sklearn

from .preparation import (
    PROJECT_ROOT, SCHEMA_PATH, SOURCE_PATH, SENTINEL_FLAG, feature_names,
    finite_matrix, load_schema, make_preprocessor, sha256, split_indices,
    verify_fitted_training_state, verify_partitions,
)


def main():
    raw_hash = sha256(SOURCE_PATH)
    inspection = (PROJECT_ROOT / 'reports/data_inspection.md').read_text()
    if raw_hash not in inspection:
        raise ValueError('Source no longer matches Stage 2 inspection provenance.')
    schema = load_schema()
    names = feature_names(schema)
    frame = pd.read_csv(SOURCE_PATH, low_memory=False)
    partitions = split_indices(frame)
    repeated = split_indices(frame)
    for name in partitions:
        np.testing.assert_array_equal(partitions[name], repeated[name])
    # Deliberately separate identifiers and label before constructing any transformer.
    X = frame[names].copy()
    y = frame['TARGET'].copy()
    pipeline = make_preprocessor(schema)
    train = partitions['train']
    pipeline.fit(X.loc[train])  # Neither y nor any holdout is passed to fit.
    verify_fitted_training_state(pipeline, X.loc[train])
    fitted_state = joblib.hash(pipeline)
    output_names = pipeline.get_feature_names_out().tolist()
    if any('TARGET' in name or 'SK_ID_CURR' in name for name in output_names):
        raise ValueError('Identifier or target leaked into transformed features.')
    stats = {}
    for name, indices in partitions.items():
        matrix = pipeline.transform(X.loc[indices])
        finite_matrix(matrix)
        if matrix.shape != (len(indices), len(output_names)):
            raise ValueError('Unexpected transformed shape.')
        counts = y.loc[indices].value_counts()
        stats[name] = {
            'rows': len(indices), 'percentage_all_rows': len(indices) / len(frame) * 100,
            'target_0': int(counts[0]), 'target_1': int(counts[1]),
            'target_1_percentage': float(counts[1] / len(indices) * 100),
            'matrix_shape': list(matrix.shape), 'sparse': sparse.issparse(matrix),
            'finite': True,
        }
        del matrix
    # Synthetic robustness checks use copied inputs and do not alter stored applicants.
    probe = X.loc[train[:2]].copy()
    probe['OCCUPATION_TYPE'] = '__STAGE3_UNSEEN_CATEGORY__'
    probe = probe.drop(columns=['OWN_CAR_AGE', 'FLAG_EMAIL'])
    probe['AMT_ANNUITY'] = np.nan
    finite_matrix(pipeline.transform(probe))
    normalized_probe = pipeline.named_steps['application'].transform(probe)
    if not normalized_probe[['OWN_CAR_AGE', 'FLAG_EMAIL', 'AMT_ANNUITY']].isna().all().all():
        raise ValueError('Optional missing inputs lost before imputation.')
    probe_matrix = pipeline.transform(probe)
    probe_array = probe_matrix.toarray() if sparse.issparse(probe_matrix) else probe_matrix
    for column in ['OWN_CAR_AGE', 'FLAG_EMAIL', 'AMT_ANNUITY']:
        indicator = output_names.index('missing__missingindicator_' + column)
        np.testing.assert_array_equal(probe_array[:, indicator], 1)
    if joblib.hash(pipeline) != fitted_state:
        raise ValueError('Transform changed fitted state; possible holdout leakage.')

    normalizer = pipeline.named_steps['application']
    normalized = normalizer.transform(X)
    cleaning = {
        'DAYS_EMPLOYED_365243_to_missing': int(X['DAYS_EMPLOYED'].eq(365243).sum()),
        'rows_removed': 0, 'numeric_outliers_deleted_or_capped': 0,
        'negative_relative_days_recoded': 0, 'unknown_category_labels_recoded': 0,
        'missing_before': X.isna().sum().astype(int).to_dict(),
        'missing_after_deterministic_correction': normalized[names].isna().sum().astype(int).to_dict(),
        'by_partition': {},
        'observed_unknown_codes': {},
    }
    category_report = pd.read_csv(PROJECT_ROOT / 'reports/category_frequencies.csv', keep_default_na=False)
    for row in category_report[category_report.value.isin(['XNA', 'XAP', 'Unknown', 'not specified'])].itertuples():
        cleaning['observed_unknown_codes'].setdefault(row.column, {})[row.value] = int(row.count)
    for name, indices in partitions.items():
        cleaning['by_partition'][name] = {
            'sentinel_to_missing': int(normalized.loc[indices, SENTINEL_FLAG].sum()),
            'missing_cells_to_impute': int(normalized.loc[indices, names].isna().sum().sum()),
        }
    if raw_hash != sha256(SOURCE_PATH):
        raise RuntimeError('Raw CSV changed during preparation; refusing to save outputs.')

    processed = PROJECT_ROOT / 'data/processed'
    processed.mkdir(parents=True, exist_ok=True)
    for name, indices in partitions.items():
        membership = pd.DataFrame({'SK_ID_CURR': frame.loc[indices, 'SK_ID_CURR'].to_numpy()})
        membership.to_csv(processed / f'{name}_ids.csv', index=False)
    # A trusted, local preprocessing artifact, not a trained predictive model.
    artifact = processed / 'preprocessor.joblib'
    joblib.dump(pipeline, artifact)
    restored = joblib.load(artifact)
    restored_probe = restored.transform(probe)
    np.testing.assert_allclose(
        restored_probe.toarray() if sparse.issparse(restored_probe) else restored_probe,
        probe_array,
    )
    # Read back memberships and verify coverage/order, rather than only trusting writes.
    lookup = pd.Series(frame.index.to_numpy(), index=frame['SK_ID_CURR'].to_numpy())
    loaded = {}
    for name, indices in partitions.items():
        ids = pd.read_csv(processed / f'{name}_ids.csv')['SK_ID_CURR']
        np.testing.assert_array_equal(ids, frame.loc[indices, 'SK_ID_CURR'])
        loaded[name] = lookup.loc[ids].to_numpy()
    verify_partitions(frame, loaded)

    manifest = {
        'generated_at': datetime.now(ZoneInfo('Asia/Dubai')).isoformat(timespec='seconds'),
        'raw_source': 'data/raw/application_train.csv', 'raw_sha256': raw_hash,
        'raw_shape': list(frame.shape), 'retained_rows': len(frame),
        'schema_version': schema['schema_version'], 'schema_sha256': sha256(SCHEMA_PATH),
        'random_state': 42,
        'split_method': 'train_test_split(test_size=0.30, stratify=TARGET, random_state=42), then holdout test_size=0.50 with stratify and random_state=42; preserve input CSV row order before splitting.',
        'versions': {'python': platform.python_version(), 'pandas': pd.__version__,
                     'numpy': np.__version__, 'scikit-learn': sklearn.__version__,
                     'joblib': joblib.__version__},
        'features': names, 'output_features': output_names, 'partitions': stats,
        'cleaning_counts': cleaning,
        'code_sha256': {str(path.relative_to(PROJECT_ROOT)): sha256(path) for path in
                       [Path(__file__), Path(__file__).with_name('preparation.py'),
                        PROJECT_ROOT / 'loanwise-backend/scripts/prepare_data.py']},
        'files_sha256': {name: sha256(processed / name) for name in
                         ['train_ids.csv', 'validation_ids.csv', 'test_ids.csv', 'preprocessor.joblib']},
        'verification': {
            'disjoint_memberships': True, 'complete_coverage': True,
            'both_classes_each_split': True, 'deterministic_memberships': True,
            'training_only_statistics_and_vocabulary': True,
            'finite_consistent_width_all_splits': True, 'unseen_category_handled': True,
            'optional_omitted_and_null_values_handled': True,
            'missing_indicators_preserved_for_probe': True,
            'holdout_transform_did_not_change_fitted_state': True,
            'serialized_reload_parity': True, 'saved_membership_readback': True,
            'raw_csv_unchanged': True,
        },
        'classifier_trained': False,
    }
    (processed / 'preparation_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')

    split_table = '\n'.join(
        f'| {name} | {s["rows"]:,} | {s["percentage_all_rows"]:.6f}% | {s["target_0"]:,} | {s["target_1"]:,} | {s["target_1_percentage"]:.6f}% |'
        for name, s in stats.items())
    missing_table = '\n'.join(
        f'| `{name}` | {cleaning["missing_before"][name]:,} | {cleaning["missing_after_deterministic_correction"][name]:,} |'
        for name in names)
    report = f'''# LoanWise Stage 3 data preparation

Generated: {manifest['generated_at']}.

## Provenance and retained applicants

- Original source: `data/raw/application_train.csv`; {len(frame):,} rows, {len(frame.columns)} columns.
- SHA-256 before and after: `{raw_hash}` (unchanged; matches Stage 2).
- Retained: **{len(frame):,}**; removed: **0**. IDs are complete/unique; missing or invalid labels cause a failure, not silent deletion.
- Schema: `docs/feature_schema.json`, version {schema['schema_version']}; SHA-256 `{manifest['schema_sha256']}`.
- Versions: `{json.dumps(manifest['versions'], sort_keys=True)}`.
- Reproduce from root: `.venv/bin/python loanwise-backend/scripts/prepare_data.py`.
- Meaningful synthetic checks: `.venv/bin/python -m unittest discover -s loanwise-backend/tests -v`.

## Features and transformations

Exactly **{len(names)} original predictors**; reasons for all 122 original columns are in `docs/feature_selection.md`. Original `TARGET` is separated as y and `SK_ID_CURR` as membership metadata; neither enters normalization, imputers, encoders, scalers, or transformed features.

The reusable sklearn pipeline first normalizes the shared schema and corrects only the specific employment sentinel, then uses a ColumnTransformer: numeric median imputation plus StandardScaler; categorical constant missing token plus one-hot encoding (`handle_unknown='ignore'`); one missingness indicator for every original feature; one employment-sentinel flag. All-empty training numeric columns would get 0 as a documented computational fallback plus a missing flag, not a factual value. Empty features are retained.

All learned statistics and vocabulary are fitted on **training X only**. No target is supplied to `fit`. Validation/test are transformed solely to check technical input validity; no predictive metrics are computed. Future cross-validation must clone/build a fresh unfitted pipeline inside each training fold, rather than reuse this already-fitted preprocessing artifact.

Unknown future categories produce an all-zero one-hot block for that field. Missing indicators distinguish actual missingness, even if missing values were absent during fitting. Literal unknown-like labels are retained, not assigned invented meanings. Negative relative-day signs and numerical outliers are preserved; no capping, row removal, or automatic zero replacement for phone-history values.

## Reproducible stratified partitions

Random state **42** for both splits. First training 70% / holdout 30%; then split holdout equally into validation/test, stratified each time on TARGET. Rounding to whole rows explains tiny deviations from nominal percentages. Original CSV row order and package versions are recorded.

| Partition | Rows | All rows | TARGET=0 | TARGET=1 | TARGET=1 percentage |
| --- | --- | --- | --- | --- | --- |
{split_table}

Partition row/ID sets are disjoint and their union covers every retained applicant. Both classes occur in each. Membership was reproduced with the same seed and verified after writing/reading the CSV files. Unique IDs are a practical split key; no household/person linkage is available here to prove independence of related people. Identical selected feature profiles can legitimately occur for different IDs; they are not automatically deleted.

## Cleaning counts

- `DAYS_EMPLOYED=365243` converted to missing: **{cleaning['DAYS_EMPLOYED_365243_to_missing']:,}**; preserved in `DAYS_EMPLOYED_WAS_365243`.
- Rows removed, outliers deleted/capped, negative-day recodings, unknown-label recodings: **0 each**.
- Unknown-like observed label counts: `{json.dumps(cleaning['observed_unknown_codes'], sort_keys=True)}`. These are from Stage 2 aggregate counts, not new semantic claims.
- Per-partition sentinel/imputation counts: `{json.dumps(cleaning['by_partition'], sort_keys=True)}`.
- Correction rationale and source limitations: `docs/cleaning_log.md`.

| Feature | Missing before correction | Missing after correction, before imputation |
| --- | --- | --- |
{missing_table}

## Verification and outputs

Every transformed partition has **{len(output_names)} finite numeric output columns**, consistent order/width, and sparse output. Verified training medians, scaler means/variances, and category vocabularies against training-only data. Holdout and synthetic transforms left fitted state unchanged. An unseen occupation, omitted optional numeric/binary fields, and a null optional amount were transformed successfully with missing indicators retained. Saved preprocessing reload produces identical probe outputs.

Saved locally under ignored `data/processed/`:

- `train_ids.csv`, `validation_ids.csv`, `test_ids.csv`: applicant IDs in reproducible partition order, not predictors.
- `preprocessor.joblib`: fitted preprocessing only; **not a predictive model**. Load only trusted local artifacts with manifest integrity checks.
- `preparation_manifest.json`: source/schema/code/artifact hashes, memberships' hashes, versions, feature order, split and cleaning counts, and verification results.

No transformed applicant matrices are saved unnecessarily. `loanwise.preparation.load_partition` reconstructs separated X, y, and IDs from unchanged raw data and checked memberships. The preprocessor can be recreated through `make_preprocessor` for later fold-local training. Reports and all processed applicant files remain ignored by Git.

No oversampling, classifiers, thresholds, predictive evaluation, website, API, infrastructure, or deployment was performed. Monetary units/periods, certain historical-event meanings, employer subtype codes, and proxy-feature necessity still need verification before operational use. Stop after Stage 3.
'''
    reports = PROJECT_ROOT / 'reports'
    reports.mkdir(exist_ok=True)
    (reports / 'data_preparation.md').write_text(report)
    for name, s in stats.items():
        print(f'{name}: {s["rows"]:,} applicants; TARGET=1 {s["target_1"]:,} ({s["target_1_percentage"]:.6f}%); matrix {s["matrix_shape"]}.')
    print(f'{len(names)} original predictors; {len(output_names)} transformed inputs. All Stage 3 workflow checks passed.')
    print('Raw CSV unchanged. No classifier trained. Reports and processed outputs saved locally.')
