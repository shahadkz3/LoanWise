"""Create a disclosed cleaning exercise; never overwrite the supplied source.

Usage: python create_quality_issues.py ORIGINAL_CSV_OR_ZIP OUTPUT_DIRECTORY
Requires only the Python standard library. Seed: 42.
"""
import argparse
import collections
import contextlib
import csv
import hashlib
import io
import json
from pathlib import Path
import random
import zipfile


@contextlib.contextmanager
def read_csv(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            with archive.open('application_train.csv') as binary:
                with io.TextIOWrapper(binary, encoding='utf-8-sig', newline='') as stream:
                    yield csv.reader(stream)
    else:
        with open(path, encoding='utf-8-sig', newline='') as stream:
            yield csv.reader(stream)


def digest_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def row_digest(row):
    return hashlib.sha256(json.dumps(row, separators=(',', ':')).encode()).digest()


def main(source, output):
    source = Path(source).resolve()
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    destination = output / 'application_train.csv'
    if destination == source or destination.exists():
        raise ValueError('Output CSV must be a new file, separate from the source.')
    before_sha = digest_file(source)
    rng = random.Random(42)
    fields = ['AMT_ANNUITY', 'OCCUPATION_TYPE', 'NAME_INCOME_TYPE',
              'NAME_CONTRACT_TYPE', 'AMT_CREDIT', 'AMT_INCOME_TOTAL',
              'OWN_CAR_AGE', 'DAYS_EMPLOYED']
    candidates = {name: [] for name in fields}
    candidates['employment_block'] = []
    candidates['working_annuity'] = []
    source_targets = []
    source_ids = []
    original_missing = collections.Counter()
    with read_csv(source) as rows:
        header = next(rows)
        ix = {name: i for i, name in enumerate(header)}
        for n, row in enumerate(rows):
            assert len(row) == len(header)
            source_targets.append(row[ix['TARGET']])
            source_ids.append(row[ix['SK_ID_CURR']])
            for col in fields:
                if row[ix[col]]:
                    candidates[col].append(n)
            if all(row[ix[col]] for col in ['NAME_INCOME_TYPE', 'OCCUPATION_TYPE', 'ORGANIZATION_TYPE']):
                candidates['employment_block'].append(n)
            if row[ix['NAME_INCOME_TYPE']] == 'Working' and row[ix['AMT_ANNUITY']]:
                candidates['working_annuity'].append(n)
            original_missing.update(header[k] for k, v in enumerate(row) if v == '')
    source_count = len(source_ids)
    assert source_count == 307511 and len(header) == 122
    assert len(set(source_ids)) == source_count
    used = set()
    changes = {}
    definitions = []

    def assign(label, candidate, count, cols, transform, description):
        available = [n for n in candidates[candidate] if n not in used]
        chosen = sorted(rng.sample(available, count))
        for n in chosen:
            used.add(n)
            changes[n] = (label, cols, transform)
        definitions.append({'issue': label, 'rows': count, 'columns': cols,
                            'modified_cells': count * len(cols), 'description': description})

    assign('missing_scattered_numeric', 'AMT_ANNUITY', 2500, ['AMT_ANNUITY'],
           lambda v, n: '', 'Blank previously observed annuity cells at randomly selected rows.')
    assign('missing_scattered_category', 'OCCUPATION_TYPE', 1500, ['OCCUPATION_TYPE'],
           lambda v, n: '', 'Blank previously observed occupation labels at different random rows.')
    assign('missing_employment_block', 'employment_block', 1000,
           ['NAME_INCOME_TYPE', 'OCCUPATION_TYPE', 'ORGANIZATION_TYPE'],
           lambda v, n: '', 'Co-occurring blank cells across three related employment fields.')
    assign('missing_conditional_working', 'working_annuity', 1000, ['AMT_ANNUITY'],
           lambda v, n: '', 'Additional blank annuity cells restricted to original Working income category.')
    assign('category_case_whitespace', 'NAME_CONTRACT_TYPE', 1000, ['NAME_CONTRACT_TYPE'],
           lambda v, n: '  ' + v.upper() + '  ', 'Contract categories with changed case and surrounding spaces.')
    assign('category_controlled_spelling', 'NAME_INCOME_TYPE', 1000, ['NAME_INCOME_TYPE'],
           lambda v, n: {'Working': 'Workng', 'Commercial associate': 'Commercial assoc.',
                         'State servant': 'State-servant', 'Pensioner': 'Pensioners',
                         'Student': 'Studnt', 'Unemployed': 'Unemployd',
                         'Businessman': 'Business man', 'Maternity leave': 'Maternity-leave'}[v],
           'Controlled alternative spellings; complete normalisation dictionary supplied.')
    assign('numeric_thousands_format', 'AMT_CREDIT', 1000, ['AMT_CREDIT'],
           lambda v, n: format(float(v), ',.1f'), 'Quoted thousands-separated credit amounts within the CSV.')
    assign('numeric_text_suffix', 'AMT_INCOME_TOTAL', 1000, ['AMT_INCOME_TOTAL'],
           lambda v, n: v + ' units', 'Numeric income recorded as text with a generic units suffix; no currency conversion.')
    assign('impossible_negative_credit', 'AMT_CREDIT', 300, ['AMT_CREDIT'],
           lambda v, n: str(-abs(float(v))), 'Negative requested credit amounts.')
    assign('impossible_negative_car_age', 'OWN_CAR_AGE', 300, ['OWN_CAR_AGE'],
           lambda v, n: str(-max(1.0, abs(float(v)))), 'Negative car age values; distinct from legitimate relative-day signs.')
    assign('implausible_car_age', 'OWN_CAR_AGE', 200, ['OWN_CAR_AGE'],
           lambda v, n: '999.0', 'Artificial extreme car-age value requiring a documented plausibility check.')
    assign('extreme_income', 'AMT_INCOME_TOTAL', 200, ['AMT_INCOME_TOTAL'],
           lambda v, n: '1000000000000.0', 'Artificial extreme income; investigate rather than assume all high incomes are invalid.')
    duplicate_indices = set(rng.sample([n for n in range(source_count) if n not in used], 1000))
    duplicate_rows = []
    affected_ids = set()
    manifest = output / 'quality_issues_manifest.csv'
    with destination.open('w', encoding='utf-8', newline='') as out, manifest.open('w', encoding='utf-8', newline='') as audit:
        writer = csv.writer(out, lineterminator='\n')
        log = csv.writer(audit, lineterminator='\n')
        writer.writerow(header)
        log.writerow(['output_data_row_1based', 'SK_ID_CURR', 'issue', 'column', 'original_value', 'modified_value', 'source_data_row_1based'])
        with read_csv(source) as rows:
            assert next(rows) == header
            for n, row in enumerate(rows):
                if n in changes:
                    label, cols, transform = changes[n]
                    for col in cols:
                        old = row[ix[col]]
                        new = transform(old, n)
                        assert old != new
                        row[ix[col]] = new
                        log.writerow([n + 1, row[ix['SK_ID_CURR']], label, col, old, new, n + 1])
                    affected_ids.add(row[ix['SK_ID_CURR']])
                writer.writerow(row)
                if n in duplicate_indices:
                    duplicate_rows.append((n, row.copy()))
        for offset, (n, row) in enumerate(duplicate_rows):
            writer.writerow(row)
            log.writerow([source_count + offset + 1, row[ix['SK_ID_CURR']], 'exact_duplicate_appended', '*entire row*', '', 'Exact source-row copy', n + 1])
    definitions.append({'issue': 'exact_duplicate_appended', 'rows': 1000,
                        'columns': ['*entire row*'], 'modified_cells': 0,
                        'description': 'Append exact copies of 1,000 distinct unmodified original rows; retain their IDs and targets.'})
    observed_missing = collections.Counter()
    seen = set()
    target_counts = collections.Counter()
    duplicate_excess = 0
    ids = collections.Counter()
    with destination.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream)
        assert next(rows) == header
        for n, row in enumerate(rows):
            assert len(row) == 122
            if n < source_count:
                assert row[ix['SK_ID_CURR']] == source_ids[n]
                assert row[ix['TARGET']] == source_targets[n]
            ids[row[ix['SK_ID_CURR']]] += 1
            target_counts[row[ix['TARGET']]] += 1
            observed_missing.update(header[k] for k, v in enumerate(row) if v == '')
            fingerprint = row_digest(row)
            duplicate_excess += fingerprint in seen
            seen.add(fingerprint)
    total = n + 1
    assert total == 308511 and duplicate_excess == 1000
    assert sum(v - 1 for v in ids.values()) == 1000
    assert len(ids) == 307511 and set(target_counts) == {'0', '1'}
    assert digest_file(source) == before_sha
    report = {'project_name': 'LoanWise', 'dataset_filename': 'application_train.csv',
              'disclosure': 'Real historical Home Credit data with artificially introduced quality issues for an academic cleaning demonstration.',
              'seed': 42, 'original_rows': source_count, 'output_rows': total,
              'columns': len(header), 'original_rows_modified': len(changes),
              'original_cells_modified': sum(x['modified_cells'] for x in definitions),
              'exact_duplicate_excess': duplicate_excess, 'duplicate_id_excess': 1000,
              'unique_application_ids': len(ids), 'target_counts': dict(target_counts),
              'additional_missing_cells_before_duplicates': 8000,
              'original_missing_cells': sum(original_missing.values()),
              'output_missing_cells_including_duplicates': sum(observed_missing.values()),
              'missing_columns': len(observed_missing),
              'source_archive_or_csv_sha256': before_sha,
              'output_csv_sha256': digest_file(destination), 'issues': definitions,
              'quality_assignments': 'Each changed original row has exactly one issue type. Employment-block missingness changes three cells in that row. Duplicate copies come only from unchanged source rows.',
              'category_corrections': {'Workng': 'Working', 'Commercial assoc.': 'Commercial associate',
                                     'State-servant': 'State servant', 'Pensioners': 'Pensioner',
                                     'Studnt': 'Student', 'Unemployd': 'Unemployed',
                                     'Business man': 'Businessman', 'Maternity-leave': 'Maternity leave'}}
    (output / 'quality_issues_summary.json').write_text(json.dumps(report, indent=2) + '\n')
    with (output / 'quality_issues_summary.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['issue', 'rows', 'columns', 'modified_cells', 'description'])
        writer.writeheader()
        for item in definitions:
            writer.writerow({**item, 'columns': '; '.join(item['columns'])})
    print(json.dumps({k: report[k] for k in ['original_rows', 'output_rows', 'columns', 'original_rows_modified', 'original_cells_modified', 'exact_duplicate_excess', 'target_counts', 'output_csv_sha256']}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('output')
    args = parser.parse_args()
    main(args.source, args.output)
