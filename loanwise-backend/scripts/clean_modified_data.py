"""Clean the disclosed modified CSV only; never train or replace benchmark reports."""
import argparse
import csv
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import tempfile
from uuid import uuid4
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'loanwise-backend'))
from loanwise.modified_cleaning import CleaningError, FLAG, RULES_PATH, clean_file, sha256


def run(source, output, report_root):
    source, output, report_root = map(lambda p:Path(p).resolve(),(source,output,report_root))
    if source==output or source.is_symlink() or output.is_symlink():
        raise CleaningError('SOURCE_OUTPUT_MUST_BE_SEPARATE_REGULAR_PATHS')
    if output.parent != (ROOT/'data/processed').resolve() or output.name != 'application_train_cleaned.csv':
        raise CleaningError('OUTPUT_MUST_BE_DESIGNATED_IGNORED_DERIVATIVE')
    if not report_root.is_relative_to((ROOT/'reports/modified_dataset/cleaning_v1').resolve()):
        raise CleaningError('REPORTS_MUST_USE_SEPARATE_VERSIONED_DIRECTORY')
    run_id=datetime.now(ZoneInfo('Asia/Dubai')).strftime('%Y%m%dT%H%M%S')+'_'+uuid4().hex[:8]
    report_dir=report_root/run_id;report_dir.mkdir(parents=True,exist_ok=False)
    backup=ROOT/'data/original/application_train.csv'
    # Backup is opened ONLY for integrity hashing, never CSV reading/value recovery.
    source_sha, backup_sha = sha256(source), sha256(backup)
    source_columns=next(csv.reader(source.open(newline='',encoding='utf-8-sig')))
    is_repeat=FLAG in source_columns
    if not is_repeat:
        summary=json.loads((ROOT/'docs/dataset_modification/quality_issues_summary.json').read_text())
        if source_sha!=summary['output_csv_sha256']:
            raise CleaningError('UNEXPECTED_MODIFIED_SOURCE_CHECKSUM')
    output.parent.mkdir(parents=True,exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix='.modified-cleaning-',dir=output.parent) as staging:
            staged=Path(staging)/'first.csv';repeat=Path(staging)/'second.csv'
            stats=clean_file(source,staged)
            if stats['input_columns'] != (123 if is_repeat else 122) or stats['raw_rows'] != (307511 if is_repeat else 308511):
                raise CleaningError('UNEXPECTED_INPUT_DIMENSIONS')
            if stats['cleaned_rows']!=307511 or stats['unique_applicants']!=307511 or stats['exact_duplicate_rows_removed']!=(0 if is_repeat else 1000):
                raise CleaningError('UNEXPECTED_DEDUPLICATION_RESULT')
            second=clean_file(staged,repeat)
            if sha256(staged)!=sha256(repeat) or second['changes'] or second['exact_duplicate_rows_removed']:
                raise CleaningError('IDEMPOTENCE_VERIFICATION_FAILED')
            if stats['retained_id_target_sha256']!=second['retained_id_target_sha256'] or stats['target_counts_cleaned']!=second['target_counts_cleaned']:
                raise CleaningError('RETAINED_IDENTIFIERS_OR_TARGETS_CHANGED')
            if sha256(source)!=source_sha or sha256(backup)!=backup_sha:
                raise CleaningError('SOURCE_CHECKSUM_CHANGED')
            cleaned_sha=sha256(staged)
            if output.exists():
                if sha256(output)!=cleaned_sha:
                    raise CleaningError('REFUSE_DIFFERENT_EXISTING_CLEANED_OUTPUT')
            else:
                # Hard-link publication is atomic and refuses an existing destination.
                staged.chmod(0o600)
                os.link(staged,output)
            stats.update(status='complete',run_id=run_id,source=str(source.relative_to(ROOT)) if source.is_relative_to(ROOT) else str(source),
                         cleaned_path=str(output.relative_to(ROOT)),source_sha256=source_sha,
                         original_backup_sha256=backup_sha,cleaned_sha256=cleaned_sha,rules_sha256=sha256(RULES_PATH),
                         implementation_sha256=sha256(ROOT/'loanwise-backend/loanwise/modified_cleaning.py'),
                         idempotent_byte_for_byte=True,target_per_retained_id_preserved=True,
                         missing_totals={'raw_all_rows':sum(stats['missing_raw'].values()),
                                         'retained_before':sum(stats['missing_retained_before'].values()),
                                         'cleaned':sum(stats['missing_cleaned'].values())},
                         disclosure='Real historical Home Credit data with deliberately introduced academic quality issues. Not untouched original-source findings.',
                         learned_transformations='None. Imputation/encoding/scaling remain training-only future work.',
                         sentinel_contract='DAYS_EMPLOYED sentinel -> blank plus retained indicator. Use normalize_cleaned_for_training for future handoff; never stack the frozen normalizer on this derivative.',
                         remaining_issues=['Artificially removed values cannot be recovered without forbidden value restoration.',
                                           'Missing values intentionally remain for training-only imputation.',
                                           'Literal unknown codes and unverified units/concepts remain unresolved.',
                                           'Natural high values other than the two documented injection markers are not deleted/capped.',
                                           'Future training must use the indicator-aware deterministic handoff and versioned artifacts; existing benchmark/splits remain unchanged.'])
        (report_dir/'cleaning_report.json').write_text(json.dumps(stats,indent=2)+'\n')
        with (report_dir/'missing_values.csv').open('w',newline='') as stream:
            writer=csv.writer(stream);writer.writerow(['column','present_in_raw','raw_missing','raw_missing_percentage','retained_missing_before','cleaned_missing','cleaned_missing_percentage'])
            for name in stats['columns']:
                present=name in source_columns
                writer.writerow([name,present,stats['missing_raw'][name] if present else '',100*stats['missing_raw'][name]/stats['raw_rows'] if present else '',stats['missing_retained_before'][name] if present else '',stats['missing_cleaned'][name],100*stats['missing_cleaned'][name]/stats['cleaned_rows']])
        lines=['# Modified-data cleaning v1', '',stats['disclosure'],'',
               f"Raw rows: {stats['raw_rows']:,}; cleaned/unique applicants: {stats['cleaned_rows']:,}; exact duplicates removed: {stats['exact_duplicate_rows_removed']:,}; conflicting records: 0.",
               f"Columns: {stats['input_columns']} input -> {stats['output_columns']} output (original columns plus employment indicator).",'',
               '## Deterministic changes','']+[f'- {key}: {value:,}' for key,value in stats['changes'].items()]+['',
               '## Missing values','',f"All raw rows: {stats['missing_totals']['raw_all_rows']:,}; retained rows before correction: {stats['missing_totals']['retained_before']:,}; cleaned rows: {stats['missing_totals']['cleaned']:,}.",
               'See missing_values.csv for per-column counts and percentages, with explicit populations. Duplicates change the denominator; compare retained-before with cleaned for correction effects.','',
               '## Verification','', 'Byte-identical repeat cleaning, per-retained-ID TARGET preservation, zero/negative-relative-day preservation and both source hashes passed. No model/split/report/website update.','',
               '## Remaining issues','']+['- '+item for item in stats['remaining_issues']]+['','Unknown-code/unrecognised-category counts and all checksums are in cleaning_report.json. No applicant records appear in these reports.']
        (report_dir/'cleaning_report.md').write_text('\n'.join(lines)+'\n')
        return stats,report_dir
    except CleaningError as error:
        (report_dir/'failure.json').write_text(json.dumps({'status':'failed','code':error.code,'aggregate_details':error.stats,'no_conflicting_records_silently_discarded':True},indent=2)+'\n')
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,default=ROOT/'data/raw/application_train.csv')
    parser.add_argument('--output',type=Path,default=ROOT/'data/processed/application_train_cleaned.csv')
    parser.add_argument('--report-root',type=Path,default=ROOT/'reports/modified_dataset/cleaning_v1')
    args=parser.parse_args()
    try:
        stats,report_dir=run(args.input,args.output,args.report_root)
        print(json.dumps({'cleaned_rows':stats['cleaned_rows'],'duplicates_removed':stats['exact_duplicate_rows_removed'],'changes':stats['changes'],'missing_totals':stats['missing_totals'],'idempotent':stats['idempotent_byte_for_byte'],'report_directory':str(report_dir.relative_to(ROOT)),'cleaned_sha256':stats['cleaned_sha256']},indent=2))
    except CleaningError as error:
        print('Cleaning stopped safely: '+error.code,file=sys.stderr);sys.exit(1)
