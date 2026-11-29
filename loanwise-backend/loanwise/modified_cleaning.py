"""Deterministic, streaming cleaning of the disclosed modified-data version.

No audit/original row input, fitting, imputation or benchmark artifact changes.
"""
from collections import Counter
from decimal import Decimal, InvalidOperation
import csv
import hashlib
import json
from pathlib import Path
import re

FLAG = 'DAYS_EMPLOYED_WAS_365243'
RULES_PATH = Path(__file__).with_name('cleaning_rules_v1.json')
NUMBER = re.compile(r'^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$')
THOUSANDS = re.compile(r'^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$')
ZERO = re.compile(r'^[+-]?0+(?:\.0*)?(?:[eE][+-]?\d+)?$')
NUMERIC = ('AMT_CREDIT', 'AMT_INCOME_TOTAL', 'OWN_CAR_AGE', 'DAYS_EMPLOYED')


class CleaningError(ValueError):
    def __init__(self, code, stats=None):
        super().__init__(code)
        self.code, self.stats = code, stats or {}


def sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load_rules():
    return json.loads(RULES_PATH.read_text())


def category_maps(rules):
    maps = {}
    for column, labels in rules['categories'].items():
        values = {}
        for label in labels:
            key = label.strip().casefold()
            if key in values and values[key] != label:
                raise CleaningError('AMBIGUOUS_CANONICAL_CATEGORY')
            values[key] = label
        maps[column] = values
    return maps


def numeric_text(value, column, changes):
    if not value:
        return '', None
    text = value
    if column == 'AMT_CREDIT' and ',' in text:
        if not THOUSANDS.fullmatch(text):
            raise CleaningError('UNSUPPORTED_NUMERIC_FORMAT')
        text = text.replace(',', '')
        changes['credit_thousands_separators_parsed'] += 1
    if column == 'AMT_INCOME_TOTAL' and text.endswith(' units'):
        text = text[:-6]
        changes['income_units_suffixes_parsed'] += 1
    if not NUMBER.fullmatch(text):
        raise CleaningError('UNSUPPORTED_NUMERIC_FORMAT')
    try:
        number = Decimal(text)
    except InvalidOperation:
        raise CleaningError('UNSUPPORTED_NUMERIC_FORMAT') from None
    if not number.is_finite():
        raise CleaningError('NON_FINITE_NUMERIC_VALUE')
    return text, number


def clean_record(row, maps, corrections, has_indicator):
    result = dict(row)
    changes = Counter()
    unresolved = Counter()
    for column, lookup in maps.items():
        value = row.get(column, '')
        if not value:
            continue
        stripped = value.strip()
        if not stripped:
            result[column] = ''
            changes['whitespace_only_category_to_missing'] += 1
            continue
        canonical = lookup.get(stripped.casefold())
        if canonical is not None:
            if canonical != value:
                result[column] = canonical
                changes['category_case_whitespace_corrections'] += 1
                changes[f'category_case_whitespace:{column}'] += 1
        elif column == 'NAME_INCOME_TYPE' and stripped.casefold() in corrections:
            result[column] = corrections[stripped.casefold()]
            changes['documented_spelling_corrections'] += 1
        else:
            result[column] = stripped
            if stripped != value:
                changes['category_case_whitespace_corrections'] += 1
                changes[f'category_case_whitespace:{column}'] += 1
            unresolved[f'unrecognised_category:{column}'] += 1
        if result[column] in {'XNA', 'Unknown', 'not specified'}:
            unresolved[f'retained_unknown_code:{column}'] += 1
    numbers = {}
    for column in NUMERIC:
        result[column], numbers[column] = numeric_text(row[column], column, changes)
    for column, counter in [('AMT_CREDIT','negative_credit_to_missing'),('OWN_CAR_AGE','negative_car_age_to_missing')]:
        if numbers[column] is not None and numbers[column] < 0:
            result[column] = ''
            changes[counter] += 1
    # Version-specific known injection markers, not inferred population cutoffs.
    for column, extreme, counter in [('OWN_CAR_AGE', Decimal('999'), 'injected_car_age_999_to_missing'),
                                     ('AMT_INCOME_TOTAL', Decimal('1000000000000'), 'injected_income_trillion_to_missing')]:
        if numbers[column] == extreme:
            result[column] = ''
            changes[counter] += 1
    sentinel = numbers['DAYS_EMPLOYED'] == Decimal('365243')
    if has_indicator:
        flag = row.get(FLAG)
        if flag not in {'0','1'} or (flag == '1' and result['DAYS_EMPLOYED'] != '') or sentinel:
            raise CleaningError('INCONSISTENT_EXISTING_SENTINEL_INDICATOR')
        result[FLAG] = flag
    else:
        result[FLAG] = '1' if sentinel else '0'
        if sentinel:
            result['DAYS_EMPLOYED'] = ''
            changes['employment_sentinel_to_missing'] += 1
    return result, changes, unresolved


def clean_file(source, destination, rules=None):
    """Write a NEW output; fail on conflicting IDs before publishing any derivative.

    Caller must stage the destination and publish only after all checks pass.
    Errors contain only codes/aggregate counts, never applicant IDs or values.
    """
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve() or destination.exists():
        raise CleaningError('REFUSE_SOURCE_OR_EXISTING_OUTPUT_OVERWRITE')
    rules = load_rules() if rules is None else rules
    maps = category_maps(rules)
    corrections = {key.casefold():value for key,value in rules['income_spelling_corrections'].items()}
    if any(value not in maps['NAME_INCOME_TYPE'].values() for value in corrections.values()):
        raise CleaningError('UNSUPPORTED_CORRECTION_DESTINATION')
    before, retained_before, after = Counter(), Counter(), Counter()
    changes, unresolved, targets_before, targets_after = Counter(), Counter(), Counter(), Counter()
    negatives, zeros = Counter(), Counter()
    seen = {}
    target_digest = hashlib.sha256()
    rows = removed = conflicts = retained = 0
    destination.parent.mkdir(parents=True,exist_ok=True)
    try:
        with source.open(newline='',encoding='utf-8-sig') as incoming, destination.open('x',newline='',encoding='utf-8') as outgoing:
            reader = csv.DictReader(incoming)
            header = reader.fieldnames
            required = {'SK_ID_CURR','TARGET',*NUMERIC}
            if not header or len(set(header)) != len(header) or not required <= set(header):
                raise CleaningError('INVALID_SOURCE_HEADER')
            has_indicator = FLAG in header
            original = [name for name in header if name != FLAG]
            output_header = original + [FLAG]
            writer = csv.DictWriter(outgoing,fieldnames=output_header,lineterminator='\n')
            writer.writeheader()
            for row in reader:
                rows += 1
                if None in row or any(value is None for value in row.values()):
                    raise CleaningError('NON_RECTANGULAR_CSV')
                identifier, target = row['SK_ID_CURR'], row['TARGET']
                if not identifier or not identifier.isdigit() or target not in {'0','1'}:
                    raise CleaningError('INVALID_IDENTIFIER_OR_TARGET')
                before.update(name for name in header if row[name] == '')
                targets_before[target] += 1
                # Exact row identity before normalising anything. Include existing
                # indicator on repeat runs so contradictory flags cannot be dropped.
                fingerprint = hashlib.sha256(json.dumps([row[name] for name in header],separators=(',',':')).encode()).digest()
                if identifier in seen:
                    if seen[identifier] == fingerprint:
                        removed += 1
                    else:
                        conflicts += 1
                    continue
                seen[identifier] = fingerprint
                retained_before.update(name for name in header if row[name] == '')
                cleaned, delta, issues = clean_record(row,maps,corrections,has_indicator)
                for name in original:
                    if ZERO.fullmatch(row[name] or ''):
                        zeros[name] += 1
                        if cleaned[name] != row[name]:
                            raise CleaningError('ZERO_VALUE_CHANGED')
                    if name.startswith('DAYS_') and row[name].startswith('-'):
                        try:
                            negative = Decimal(row[name]) < 0
                        except InvalidOperation:
                            raise CleaningError('UNSUPPORTED_RELATIVE_DAY_FORMAT') from None
                        if negative:
                            negatives[name] += 1
                            if cleaned[name] != row[name]:
                                raise CleaningError('NEGATIVE_RELATIVE_DAY_CHANGED')
                if cleaned['TARGET'] != target or cleaned['SK_ID_CURR'] != identifier:
                    raise CleaningError('IDENTITY_OR_TARGET_CHANGED')
                target_digest.update(json.dumps([identifier,target],separators=(',',':')).encode()+b'\n')
                after.update(name for name in output_header if cleaned[name] == '')
                changes.update(delta);unresolved.update(issues);targets_after[target] += 1
                writer.writerow(cleaned);retained += 1
            if conflicts:
                raise CleaningError('CONFLICTING_APPLICANT_IDS',{'raw_rows':rows,'conflicting_records':conflicts,'exact_duplicates':removed})
        return {'rules_version':rules['version'],'input_columns':len(header),'output_columns':len(output_header),
                'columns':output_header,'raw_rows':rows,'cleaned_rows':retained,'exact_duplicate_rows_removed':removed,
                'conflicting_records':0,'unique_applicants':len(seen),
                'changes':{key:value for key,value in changes.items() if not key.startswith('category_case_whitespace:')},
                'category_case_whitespace_by_column':{key.split(':',1)[1]:value for key,value in changes.items() if key.startswith('category_case_whitespace:')},
                'unresolved_counts':dict(unresolved),
                'target_counts_raw':dict(targets_before),'target_counts_cleaned':dict(targets_after),
                'retained_id_target_sha256':target_digest.hexdigest(),
                'missing_raw':{name:before[name] for name in output_header},
                'missing_retained_before':{name:retained_before[name] for name in output_header},
                'missing_cleaned':{name:after[name] for name in output_header},
                'legitimate_zeros_preserved':dict(zeros),'negative_relative_days_preserved':dict(negatives)}
    except Exception:
        destination.unlink(missing_ok=True)
        raise


def normalize_cleaned_for_training(frame, schema):
    """Deterministic future-training handoff, NOT the frozen prediction pipeline.

    Select original predictor columns plus FLAG before calling. An already-cleaned
    employment value is not converted again, and its stored indicator survives.
    Allow missing predictors offline; later imputers must be fit on training only.
    """
    from copy import deepcopy
    import numpy as np
    import pandas as pd
    from .preparation import ApplicationFeatures, feature_names
    names = feature_names(schema)
    if set(frame.columns) != set(names) | {FLAG} or not frame.columns.is_unique:
        raise CleaningError('CLEANED_HANDOFF_REQUIRES_PREDICTORS_AND_INDICATOR_ONLY')
    flags = pd.to_numeric(frame[FLAG],errors='raise')
    if flags.isna().any() or not flags.isin([0,1]).all():
        raise CleaningError('INVALID_CLEANED_SENTINEL_INDICATOR')
    inputs = frame[names].astype(object).where(frame[names].notna(),np.nan).replace('',np.nan)
    days = pd.to_numeric(inputs['DAYS_EMPLOYED'],errors='raise')
    if days.eq(365243).any() or (flags.eq(1) & days.notna()).any():
        raise CleaningError('SENTINEL_NOT_CLEANED_OR_INDICATOR_CONFLICT')
    offline_schema = deepcopy(schema)
    for feature in offline_schema['features']:
        feature['required'] = False
    result = ApplicationFeatures(offline_schema).transform(inputs)
    result[FLAG] = flags.to_numpy(dtype=float)
    return result
