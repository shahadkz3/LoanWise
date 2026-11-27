"""Read-only aggregate inspection. Run: .venv/bin/python loanwise-backend/scripts/inspect_data.py"""

from datetime import datetime
from hashlib import file_digest
from pathlib import Path
import platform
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'data/raw/application_train.csv'
REPORTS = ROOT / 'reports'
EXPECTED_SHAPE = (307_511, 122)


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def table(frame):
    """Render aggregate tables without an optional Markdown dependency."""
    def cell(value):
        if pd.isna(value):
            return '—'
        if isinstance(value, (float, np.floating)):
            return f'{value:.6g}'
        return str(value).replace('|', '\\|').replace('\n', ' ')
    rows = ['| ' + ' | '.join(map(str, frame.columns)) + ' |',
            '| ' + ' | '.join(['---'] * len(frame.columns)) + ' |']
    rows.extend('| ' + ' | '.join(cell(v) for v in row) + ' |'
                for row in frame.itertuples(index=False, name=None))
    return '\n'.join(rows)


def inspect():
    before = digest(SOURCE)
    # Parsing infers types and recognizes pandas default NA tokens; no data is rewritten.
    frame = pd.read_csv(SOURCE, low_memory=False)
    rows, columns = frame.shape
    if not rows:
        raise ValueError('Source has no data rows; percentage inspection is undefined.')
    required = {'SK_ID_CURR', 'TARGET', 'DAYS_EMPLOYED'}
    if not required.issubset(frame.columns):
        raise ValueError('Required inspection columns are missing.')

    missing = pd.DataFrame({
        'column': frame.columns,
        'missing_count': frame.isna().sum().to_numpy(),
        'missing_percentage': frame.isna().mean().to_numpy() * 100,
    })
    summary_rows, category_rows = [], []
    for name in frame.columns:
        series = frame[name]
        unique = int(series.nunique(dropna=True))
        numeric = pd.api.types.is_numeric_dtype(series)
        record = {
            'column': name, 'dtype': str(series.dtype),
            'non_missing_count': int(series.notna().sum()),
            'missing_count': int(series.isna().sum()),
            'missing_percentage': float(series.isna().mean() * 100),
            'unique_non_missing': unique, 'is_numeric': numeric,
            'is_constant_non_missing': unique == 1,
            'is_completely_empty': unique == 0,
        }
        if numeric:
            values = series.dropna().to_numpy(dtype=float)
            finite = values[np.isfinite(values)]
            record.update({
                'finite_count': len(finite),
                'positive_infinity_count': int(np.isposinf(values).sum()),
                'negative_infinity_count': int(np.isneginf(values).sum()),
                'zero_count': int((values == 0).sum()),
                'negative_count': int((values < 0).sum()),
            })
            if finite.size:
                q1, median, q3 = np.quantile(finite, [.25, .5, .75])
                iqr = q3 - q1
                lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
                record.update({
                    'mean': float(finite.mean()),
                    'std': float(finite.std(ddof=1)) if len(finite) > 1 else np.nan,
                    'min': float(finite.min()), 'p01': float(np.quantile(finite, .01)),
                    'p25': q1, 'median': median, 'p75': q3,
                    'p99': float(np.quantile(finite, .99)), 'max': float(finite.max()),
                    'iqr_lower_fence': lower, 'iqr_upper_fence': upper,
                    'outside_iqr_fences_count': int(((finite < lower) | (finite > upper)).sum()),
                })
        summary_rows.append(record)
        # Include every text category and low-cardinality numeric codes, not unique identifiers.
        if name != 'SK_ID_CURR' and (not numeric or unique <= 20):
            for value, count in series.value_counts(dropna=False).items():
                is_missing = bool(pd.isna(value))
                category_rows.append({
                    'column': name, 'dtype': str(series.dtype),
                    'category_kind': 'numeric_low_cardinality' if numeric else 'text',
                    'value': '' if is_missing else str(value), 'is_missing': is_missing,
                    'count': int(count), 'percentage_all_rows': int(count) / rows * 100,
                })

    summary = pd.DataFrame(summary_rows)
    categories = pd.DataFrame(category_rows)
    target_rows = []
    for value, count in frame['TARGET'].value_counts(dropna=False).items():
        target_rows.append({'TARGET': 'Missing' if pd.isna(value) else str(value),
                            'count': int(count), 'percentage_all_rows': int(count) / rows * 100})
    target = pd.DataFrame(target_rows)
    ids = frame['SK_ID_CURR'].dropna()
    id_missing = int(frame['SK_ID_CURR'].isna().sum())
    id_duplicate_excess = int(ids.duplicated().sum())
    id_duplicate_members = int(ids.duplicated(keep=False).sum())
    id_duplicate_values = int(ids[ids.duplicated(keep=False)].nunique())
    full_excess = int(frame.duplicated().sum())
    full_members = int(frame.duplicated(keep=False).sum())
    sentinel = int(frame['DAYS_EMPLOYED'].eq(365243).sum())
    invalid_target = int((frame['TARGET'].notna() & ~frame['TARGET'].isin([0, 1])).sum())
    days = summary[summary['column'].str.startswith('DAYS_')]
    numeric_summary = summary[summary['is_numeric']]
    unusual = numeric_summary[
        numeric_summary['column'].ne('SK_ID_CURR') &
        ((numeric_summary['outside_iqr_fences_count'].fillna(0) > 0) |
         (numeric_summary['positive_infinity_count'].fillna(0) > 0) |
         (numeric_summary['negative_infinity_count'].fillna(0) > 0))
    ]
    constant = summary.loc[summary['is_constant_non_missing'], 'column'].tolist()
    empty = summary.loc[summary['is_completely_empty'], 'column'].tolist()
    after = digest(SOURCE)
    if before != after:
        raise RuntimeError('Source checksum changed during inspection; reports not written.')

    report = f'''# LoanWise data inspection

Generated: {datetime.now(ZoneInfo('Asia/Dubai')).isoformat(timespec='seconds')}

## Provenance and method

- Source: `data/raw/application_train.csv` (project-relative).
- Source SHA-256 before and after inspection: `{before}` (unchanged).
- Script: `loanwise-backend/scripts/inspect_data.py`; SHA-256: `{digest(Path(__file__))}`.
- Environment: Python {platform.python_version()}, pandas {pd.__version__}, NumPy {np.__version__}.
- Reproduce from project root: `.venv/bin/python loanwise-backend/scripts/inspect_data.py`.
- This is aggregate, read-only inspection. No cleaning, imputation, encoding, splitting, or modelling occurred. No individual applicant records or identifier values are included.
- Types are pandas-inferred CSV types, not confirmed semantic definitions. Default pandas NA tokens are interpreted as missing; percentages use all {rows:,} rows unless stated otherwise. No column meanings or units were inferred.
- Dataset identity and expected shape were supplied by the project; original source documentation/data dictionary has not been independently verified in this stage.

## Shape and identifiers

- Exact rows: **{rows:,}**; exact columns: **{columns}**.
- Expected: {EXPECTED_SHAPE[0]:,} rows and {EXPECTED_SHAPE[1]} columns. Match: **{frame.shape == EXPECTED_SHAPE}**.
- Missing `SK_ID_CURR`: **{id_missing:,}**.
- Duplicate non-missing identifier values: **{id_duplicate_values:,}** distinct values; **{id_duplicate_members:,}** rows participate; **{id_duplicate_excess:,}** occurrences beyond the first.
- Full-row duplicates across all columns, reported separately: **{full_members:,}** rows participate; **{full_excess:,}** occurrences beyond the first. Missing cells in corresponding positions count as equal for this check.

## Target distribution

`TARGET=1` means repayment difficulties under the original dataset definition; `0` means otherwise.

{table(target)}

Missing TARGET: **{int(frame['TARGET'].isna().sum()):,}**. Non-missing values outside 0/1: **{invalid_target:,}**.
Class frequencies describe this dataset, not a model's predictive performance or approval policy.

## Missingness

Columns with missing values: **{int((missing['missing_count'] > 0).sum())}**.
Completely empty columns: **{len(empty)}** ({', '.join(empty) or 'none'}).
Constant among non-missing values: **{len(constant)}** ({', '.join(constant) or 'none'}). This definition can include a column with one observed value plus missing cells; empty columns are separate.

The table below lists every column. `missing_values.csv` contains the same counts and percentages.

{table(missing.sort_values('missing_count', ascending=False, kind='stable'))}

## Column names and inferred types

{table(summary[['column', 'dtype', 'non_missing_count', 'unique_non_missing']])}

## Numerical summaries

Statistics below use finite non-missing values. Standard deviation uses n−1. `column_summary.csv` also contains p01/p99, negative/zero/infinite counts, missingness, uniqueness, constant/empty flags, and IQR fences/counts for every numeric column. Identifier statistics are descriptive only: `SK_ID_CURR` must never become a predictor.

{table(numeric_summary[['column', 'finite_count', 'mean', 'std', 'min', 'p25', 'median', 'p75', 'max']])}

## Potentially unusual values: investigate, do not automatically remove

- `DAYS_EMPLOYED = 365243`: **{sentinel:,}** rows (**{sentinel / rows * 100:.6f}%**). This is a sentinel candidate requiring source-definition verification; no replacement was made.
- Negative `DAYS_*` values are counted below and are **not assumed to be errors**. Verify reference dates and original definitions before interpretation.
- IQR findings use values below Q1−1.5×IQR or above Q3+1.5×IQR. They are descriptive flags, not invalidity rules; skewed, discrete, and binary columns (especially IQR=0) can be flagged legitimately. No records were removed. Identifier IQR flags are omitted below.
- No semantic validity or business ranges have been invented. Category labels, including unknown-like labels, are preserved in frequency output and require dictionary review.

{table(days[['column', 'min', 'max', 'negative_count', 'zero_count']])}

{table(unusual[['column', 'outside_iqr_fences_count', 'positive_infinity_count', 'negative_infinity_count']])}

## Categorical frequency coverage

`category_frequencies.csv` contains every observed text category and every observed numeric value for columns with at most 20 distinct non-missing values, excluding `SK_ID_CURR`. Missing values have a separate `is_missing` flag and an empty value cell; this avoids confusing a literal category with missingness. No truncation or top-N filtering is used. Percentages are relative to all rows, including missing rows.

- Columns covered: **{categories['column'].nunique()}**.
- Frequency rows: **{len(categories):,}**.
- Text columns: **{int((~summary['is_numeric']).sum())}**.

## Outputs and limits

- `reports/data_inspection.md`: aggregate narrative, shape, target, missingness, types, statistics, and investigation flags.
- `reports/missing_values.csv`: missing counts and percentages for every column.
- `reports/column_summary.csv`: one row per column with type, completeness, uniqueness, and numerical summaries.
- `reports/category_frequencies.csv`: complete categorical and low-cardinality numeric frequencies.

Reports are local ignored outputs. This inspection does not establish feature eligibility, causation, fairness, leakage absence, or model quality. Review source definitions and findings before a separately authorized preparation stage. Stop after inspection.
'''
    REPORTS.mkdir(parents=True, exist_ok=True)
    missing.to_csv(REPORTS / 'missing_values.csv', index=False)
    summary.to_csv(REPORTS / 'column_summary.csv', index=False)
    categories.to_csv(REPORTS / 'category_frequencies.csv', index=False)
    (REPORTS / 'data_inspection.md').write_text(report, encoding='utf-8')
    print(f'Inspection complete: {rows:,} rows, {columns} columns; source SHA-256 unchanged.')
    print(f'Identifier missing: {id_missing}; duplicate excess: {id_duplicate_excess}; full-row duplicate excess: {full_excess}.')
    print('TARGET aggregates:')
    print(target.to_string(index=False))
    print(f'DAYS_EMPLOYED=365243: {sentinel:,} ({sentinel / rows * 100:.6f}%).')
    print(f'Columns with missing values: {(missing.missing_count > 0).sum()}; constant: {len(constant)}; empty: {len(empty)}.')
    print('Saved the four reports under reports/.')


if __name__ == '__main__':
    inspect()
