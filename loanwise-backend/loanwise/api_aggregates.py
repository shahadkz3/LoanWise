"""Offline conversion of verified Stage 2/3 artifacts to aggregate API JSON."""

from datetime import datetime
import json
import re
from zoneinfo import ZoneInfo

import pandas as pd

from .preparation import PROJECT_ROOT, sha256


def statistic(value, unit, denominator, denominator_unit, population, definition):
    return {'value': value, 'unit': unit, 'population': population,
            'denominator': {'value': denominator, 'unit': denominator_unit, 'population': population},
            'definition': definition}


def build(root=PROJECT_ROOT):
    reports = root / 'reports'
    prep_path = root / 'data/processed/preparation_manifest.json'
    prep = json.loads(prep_path.read_text())
    schema_path = root / 'docs/feature_schema.json'
    if sha256(root / prep['raw_source']) != prep['raw_sha256']:
        raise ValueError('Raw source no longer matches the inspection/preparation provenance.')
    if sha256(schema_path) != prep['schema_sha256']:
        raise ValueError('Schema differs from prepared provenance.')
    inspection = (reports / 'data_inspection.md').read_text()
    if prep['raw_sha256'] not in inspection:
        raise ValueError('Inspection provenance differs from preparation.')
    summary = pd.read_csv(reports / 'column_summary.csv')
    missing = pd.read_csv(reports / 'missing_values.csv')
    categories = pd.read_csv(reports / 'category_frequencies.csv', keep_default_na=False)
    rows, columns = prep['raw_shape']
    if len(summary) != columns or len(missing) != columns:
        raise ValueError('Column report dimensions differ.')
    if not (summary.non_missing_count + summary.missing_count).eq(rows).all():
        raise ValueError('Inspection row counts differ.')
    target = categories[categories.column == 'TARGET']
    if int(target['count'].sum()) != rows or set(target.value) != {'0', '1'}:
        raise ValueError('Invalid source target aggregates.')
    duplicate_match = re.search(
        r'Full-row duplicates across all columns, reported separately: \*\*([\d,]+)\*\* rows participate; \*\*([\d,]+)\*\* occurrences beyond the first', inspection)
    if duplicate_match is None:
        raise ValueError('Full-row duplicate finding missing; no guessed fallback permitted.')
    duplicate_members, duplicate_excess = [int(value.replace(',', '')) for value in duplicate_match.groups()]
    population = 'All labelled application rows in the historical Home Credit application_train.csv; not live applicants and not one model partition.'
    column_population = 'All original columns in the same historical labelled source, including identifier and target.'
    def row_stat(value, definition, unit='applicant_rows'):
        return statistic(value, unit, rows, 'applicant_rows', population, definition)
    def col_stat(value, definition):
        return statistic(value, 'columns', columns, 'columns', column_population, definition)
    targets = []
    for row in target.itertuples():
        count = int(row.count)
        targets.append({'target_value': int(row.value),
                        'count': row_stat(count, f'Rows whose original TARGET equals {row.value}.'),
                        'percentage': row_stat(count / rows * 100, f'Count of TARGET={row.value} divided by all source rows × 100.', 'percent')})
    dashboard = {
        'population': population, 'source': 'Home Credit Default Risk, labelled application_train.csv',
        'target_definition': 'TARGET=1: repayment difficulties under original dataset definition; 0: otherwise.',
        'statistics': {
            'row_count': row_stat(rows, 'All labelled source rows, not applications scored by this API.'),
            'column_count': col_stat(columns, 'All original columns, including TARGET and SK_ID_CURR.'),
            'columns_with_missing_values': col_stat(int((missing.missing_count > 0).sum()), 'Columns with at least one parsed missing cell.'),
            'numeric_columns': col_stat(int(summary.is_numeric.sum()), 'Columns inferred numerical in Stage 2, not the selected model input count.'),
            'text_columns': col_stat(int((~summary.is_numeric).sum()), 'Columns inferred as text in Stage 2.'),
        },
        'target_distribution': targets,
        'interpretation': 'Historical dataset description only; not portfolio monitoring or model predictions.'}
    identifier = summary[summary.column == 'SK_ID_CURR'].iloc[0]
    missing_rows = [{'column': row.column,
                     'missing_count': row_stat(int(row.missing_count), f'Parsed missing cells in {row.column}, at most one per applicant row.'),
                     'missing_percentage': row_stat(float(row.missing_percentage), f'Missing cells in {row.column} divided by all source rows × 100.', 'percent')}
                    for row in missing.itertuples()]
    stage3_partitions = {}
    for name, partition in prep['partitions'].items():
        n = partition['rows']
        p = f'Saved {name} partition from Stage 3; {n} labelled application rows.'
        counts = prep['cleaning_counts']['by_partition'][name]
        stage3_partitions[name] = {
            'rows': statistic(n, 'applicant_rows', rows, 'applicant_rows', population, 'Rows allocated to this saved partition.'),
            'sentinel_to_missing': statistic(counts['sentinel_to_missing'], 'cells', n, 'applicant_rows', p, 'DAYS_EMPLOYED=365243 cells marked missing with a retained sentinel flag.'),
            'missing_cells_to_impute': statistic(counts['missing_cells_to_impute'], 'cells', n * len(prep['features']), 'selected_feature_cells', p, 'Missing selected-feature cells after deterministic correction and before learned imputation.'),
        }
    quality = {
        'stage_2': {'population': population,
                    'statistics': {
                        'missing_identifiers': row_stat(int(identifier.missing_count), 'Missing SK_ID_CURR values.'),
                        'duplicate_identifier_excess': row_stat(int(identifier.non_missing_count - identifier.unique_non_missing), 'Identifier occurrences beyond the first, excluding missing values.'),
                        'full_row_duplicate_members': row_stat(duplicate_members, 'Rows participating in full-row duplicate groups.'),
                        'full_row_duplicate_excess': row_stat(duplicate_excess, 'Full-row occurrences beyond the first; separate from duplicate identifiers.'),
                        'completely_empty_columns': col_stat(int(summary.is_completely_empty.sum()), 'Columns with no non-missing values.'),
                        'constant_non_missing_columns': col_stat(int(summary.is_constant_non_missing.sum()), 'Columns with one distinct non-missing value.'),
                    }, 'missing_values': missing_rows,
                    'column_types': summary[['column', 'dtype']].to_dict(orient='records')},
        'stage_3': {'population': population, 'selected_features': prep['features'],
                    'statistics': {
                        'retained_rows': row_stat(prep['retained_rows'], 'Applicants retained during preparation.'),
                        'rows_removed': row_stat(prep['cleaning_counts']['rows_removed'], 'Applicants removed during preparation.'),
                        'employment_sentinel_to_missing': row_stat(prep['cleaning_counts']['DAYS_EMPLOYED_365243_to_missing'], 'Exact employment sentinel converted to missing in feature copies, with a retained indicator.', 'cells'),
                    }, 'cleaning_counts': prep['cleaning_counts'],
                    'cleaning_counts_denominators': {'per_feature_missing_counts': row_stat(rows, 'Each per-feature count is over all source applicant rows.'),
                                                    'partition_counts': stage3_partitions},
                    'partitions': stage3_partitions},
        'interpretation': 'Negative relative days and statistical outliers are not automatically errors. No rows were dropped solely for missing inputs. Unknown labels retain their original spelling.'}
    inputs = [reports / 'data_inspection.md', reports / 'missing_values.csv',
              reports / 'column_summary.csv', reports / 'category_frequencies.csv', prep_path, schema_path]
    provenance = {'generated_at': datetime.now(ZoneInfo('Asia/Dubai')).isoformat(timespec='seconds'),
                  'raw_sha256': prep['raw_sha256'], 'schema_sha256': prep['schema_sha256'],
                  'input_artifact_sha256': {str(path.relative_to(root)): sha256(path) for path in inputs}}
    output = reports / 'api'
    output.mkdir(parents=True, exist_ok=True)
    for name, data in [('dashboard', dashboard), ('data_quality', quality)]:
        envelope = {'status': 'available', 'kind': name, **provenance, 'data': data}
        (output / f'{name}.json').write_text(json.dumps(envelope, indent=2, allow_nan=False) + '\n')
    print('Generated reports/api/dashboard.json and data_quality.json from saved Stage 2/3 aggregate findings.')
    print('Raw CSV fingerprint verified once offline; no models evaluated or changed.')
