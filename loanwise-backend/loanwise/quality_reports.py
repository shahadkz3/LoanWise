"""Read validated aggregate cleaning artifacts once; never read applicant CSVs."""
import csv
import json
from .preparation import sha256

BENCHMARK_CONTEXT = ('Dashboard, prediction model, individual explanations, saved splits and Model Performance '
                     'remain the original-data benchmark. The current model was not trained on the cleaned derivative.')
DISCLOSURE = 'Additional data-quality issues were deliberately introduced for an academic cleaning demonstration.'


def load_modified_quality(directory, original_sha):
    report_path, missing_path = directory/'cleaning_report.json', directory/'missing_values.csv'
    try:
        report = json.loads(report_path.read_text())
        if (report['status'] != 'complete' or report['rules_version'] != 'modified_cleaning_v1'
                or report['run_id'] != directory.name or report['original_backup_sha256'] != original_sha
                or not report['idempotent_byte_for_byte'] or not report['target_per_retained_id_preserved']):
            raise ValueError('Cleaning provenance mismatch')
        for key in ['raw_rows','cleaned_rows','input_columns','output_columns','unique_applicants','exact_duplicate_rows_removed','conflicting_records']:
            if type(report[key]) is not int or report[key] < 0:
                raise ValueError('Invalid aggregate count')
        raw_rows, cleaned_rows = report['raw_rows'], report['cleaned_rows']
        columns = report['columns'];original = columns[:report['input_columns']]
        if (not raw_rows or not cleaned_rows or len(set(columns)) != len(columns)
                or len(columns) != report['output_columns'] or len(original) != report['input_columns']
                or report['output_columns'] != report['input_columns']+1
                or columns[-1] != 'DAYS_EMPLOYED_WAS_365243'
                or report['unique_applicants'] != cleaned_rows or report['conflicting_records'] != 0
                or raw_rows-cleaned_rows != report['exact_duplicate_rows_removed']):
            raise ValueError('Inconsistent cleaning totals')
        rows=[]
        with missing_path.open(newline='') as stream:
            records=list(csv.DictReader(stream))
        if [row['column'] for row in records] != columns:
            raise ValueError('Missingness column list mismatch')
        for row in records:
            name=row['column'];present=name in original
            if row['present_in_raw'] != str(present):
                raise ValueError('Missingness population mismatch')
            clean=report['missing_cleaned'][name]
            if type(clean) is not int or not 0 <= clean <= cleaned_rows or int(row['cleaned_missing'])!=clean:
                raise ValueError('Inconsistent cleaned missingness')
            raw=report['missing_raw'][name] if present else None
            retained=report['missing_retained_before'][name] if present else None
            if present and (type(raw) is not int or not 0<=raw<=raw_rows or not 0<=retained<=cleaned_rows
                            or int(row['raw_missing'])!=raw or int(row['retained_missing_before'])!=retained):
                raise ValueError('Inconsistent raw missingness')
            if (abs(float(row['cleaned_missing_percentage'])-clean/cleaned_rows*100)>1e-8
                    or (present and abs(float(row['raw_missing_percentage'])-raw/raw_rows*100)>1e-8)):
                raise ValueError('Missingness percentage denominator mismatch')
            rows.append({'column':name,'present_in_raw':present,'raw_missing_count':raw,
                         'raw_missing_percentage':raw/raw_rows*100 if present else None,
                         'retained_before_missing_count':retained,'cleaned_missing_count':clean,
                         'cleaned_missing_percentage':clean/cleaned_rows*100})
        raw_missing=sum(report['missing_raw'][name] for name in original)
        retained_missing=sum(report['missing_retained_before'][name] for name in original)
        cleaned_missing=sum(report['missing_cleaned'].values())
        if report['missing_totals'] != {'raw_all_rows':raw_missing,'retained_before':retained_missing,'cleaned':cleaned_missing}:
            raise ValueError('Missingness totals mismatch')
        changes=report['changes']
        required=['category_case_whitespace_corrections','documented_spelling_corrections',
                  'credit_thousands_separators_parsed','income_units_suffixes_parsed',
                  'negative_credit_to_missing','negative_car_age_to_missing',
                  'injected_car_age_999_to_missing','injected_income_trillion_to_missing','employment_sentinel_to_missing']
        if any(type(changes[key]) is not int or changes[key]<0 for key in required):
            raise ValueError('Invalid correction counts')
        unknown=[]
        for key,count in report['unresolved_counts'].items():
            if type(count) is not int or count<0:raise ValueError('Invalid unresolved count')
            kind,column=key.split(':',1)
            unknown.append({'column':column,'kind':kind,'count':count})
        return {'status':'available','rules_version':report['rules_version'],'run_id':report['run_id'],
                'disclosure':DISCLOSURE,'benchmark_context':BENCHMARK_CONTEXT,
                'modified_before':{'population':'All modified rows before cleaning, including appended exact duplicates.',
                    'rows':raw_rows,'original_columns':report['input_columns'],
                    'exact_duplicate_rows':report['exact_duplicate_rows_removed'],
                    'missing_cells':raw_missing,'columns_with_missing_values':sum(report['missing_raw'][name]>0 for name in original),
                    'source_sha256':report['source_sha256']},
                'cleaning':{'population':'Corrections on retained applicants, after exact duplicate removal.',
                    'duplicate_rows_removed':report['exact_duplicate_rows_removed'],'conflicting_applicant_records':report['conflicting_records'],
                    'category_labels_corrected':changes['category_case_whitespace_corrections']+changes['documented_spelling_corrections'],
                    'formatted_numerical_values_parsed':changes['credit_thousands_separators_parsed']+changes['income_units_suffixes_parsed'],
                    'invalid_negative_values_to_missing':changes['negative_credit_to_missing']+changes['negative_car_age_to_missing'],
                    'documented_extreme_values_to_missing':changes['injected_car_age_999_to_missing']+changes['injected_income_trillion_to_missing'],
                    'employment_placeholders_handled':changes['employment_sentinel_to_missing'],
                    'retained_missing_before':retained_missing,'details':changes},
                'cleaned':{'population':'Unique retained applications in the cleaned derivative, before learned imputation.',
                    'unique_applications':report['unique_applicants'],'original_columns':report['input_columns'],
                    'employment_indicators':report['output_columns']-report['input_columns'],'total_columns':report['output_columns'],
                    'missing_cells':cleaned_missing,'columns_with_missing_values':sum(value>0 for value in report['missing_cleaned'].values()),
                    'unknown_codes':unknown,'unresolved_issues':report['remaining_issues'],
                    'imputation':report['learned_transformations'],'source_sha256':report['cleaned_sha256']},
                'missing_values':rows,'provenance':{'cleaning_report_sha256':sha256(report_path),
                                                  'missing_values_sha256':sha256(missing_path),
                                                  'original_benchmark_sha256':original_sha}}
    except (OSError,ValueError,KeyError,TypeError,IndexError):
        return {'status':'unavailable','code':'MODIFIED_QUALITY_ARTIFACTS_UNAVAILABLE',
                'message':'The configured saved cleaning reports are missing or inconsistent. Restore the reports and restart the backend.',
                'benchmark_context':BENCHMARK_CONTEXT}
