# LoanWise dataset replacement record

Subsequent authorised stage: [modified-data cleaning v1](cleaning_v1.md) is complete, with a separate derivative and versioned reports. Models, saved splits and website benchmark artifacts remain unchanged; the replacement record below is historical.


Replacement completed locally on 29 November 2026 (Asia/Dubai). Project name remains **LoanWise** and the active dataset filename remains **application_train.csv**. No inspection/report-generation, cleaning, preparation, training or evaluation workflow was run against the replacement.

## Deliberate modifications, not original-source findings

The new CSV is real historical Home Credit data with **deliberately introduced quality issues for an academic cleaning demonstration**. It is neither an untouched Kaggle file nor a fully synthetic dataset. Preserve the disclosure and original usage terms in the supplied [README.txt](README.txt). The supplied summaries describe artificial changes; earlier Stage 2/3 findings describe the original benchmark. Do not merge or relabel those findings as measurements of this modified version.

The root file was actually named `application_train copy.csv`; no root `application_train.csv` existed. Its exact checksum matched `quality_issues_summary.json`, so that verified file was used and renamed to the required canonical destination. No guessing based solely on the filename was used.

## Verified dataset paths

| Role | Path from project root | SHA-256 |
| --- | --- | --- |
| Immutable original backup | `data/original/application_train.csv` | `52e96b895b1112e1c853f670e58372719c8441c5ed1c57ac2f7fad559d784f5f` |
| Active modified CSV | `data/raw/application_train.csv` | `c0a2cf365bc723026ae529d2d8ebb5be433beaf5a0e357b2d4092fb2af746513` |

The existing raw file matched the frozen model selection's original raw checksum before copying. The backup was created exclusively (no overwrite), flushed to disk, and checksum-verified **before** replacement. A different existing backup would have blocked replacement. The verified incoming CSV was then moved atomically over the raw path, and both final checksums were checked again.

The provided summary also records a `source_archive_or_csv_sha256` of `70eaac856e66f3aed4447ec2a238326a533188aa559adac555ce6b9d38369632`. This generation-input hash is different from the project's original CSV hash; it may identify an archive or another source representation. No corresponding generation source was supplied for independent verification. It is not substituted for the measured original-backup checksum.

## Replacement-only verification

A standalone read-only CSV parse (not an existing inspection or report-generation script) confirmed:

- Exact new CSV SHA-256 matches the supplied JSON summary.
- **308,511 data rows**, excluding the header; **122 columns** in every record.
- Column names and order exactly match the existing original CSV header.
- TARGET counts match the summary: **24,901** labelled 1 and **283,610** labelled 0.
- **9,190,558** blank cells across **69** columns match the summary's output missingness totals.
- All supporting files were moved without editing their contents and their hashes were verified after moving.

The summaries report 1,000 appended duplicate rows and deliberate missingness, format/category variants, negative values and extremes. This stage did **not** independently replay generation, audit every row-level change, deduplicate or clean the data. The declared issue counts remain generator documentation, distinct from the limited checks above. No individual applicant records are printed or included here.

## Supporting files

- `loanwise-backend/scripts/create_quality_issues.py` — supplied generation script, moved unchanged and **not executed**.
- `data/audit/quality_issues_manifest.csv` — private row-level audit and duplicate lineage, moved unchanged and ignored by Git.
- `docs/dataset_modification/quality_issues_summary.csv` — supplied non-record-level summary.
- `docs/dataset_modification/quality_issues_summary.json` — supplied counts/settings/checksums.
- `docs/dataset_modification/README.txt` — supplied disclosure and instructions, preserved byte-for-byte.
- `docs/dataset_modification/replacement_verification.json` — measured replacement verification and hashes of all relocated files.

Root ignore rules preserve existing entries and additionally exclude `data/original/`, `data/audit/`, dataset files matching `application_train*.csv` and the row-level manifest by name. `data/raw/` and `data/processed/` remain ignored. No dataset or manifest is tracked/staged.

## Existing benchmark remains unchanged

Existing saved models, preprocessing, features, threshold, partitions, evaluation results and cached website statistics belong to the **original 307,511-row dataset benchmark**. They have **not** been updated, retrained, reevaluated or regenerated for the 308,511-row modified version. Website statistics deliberately remain the original benchmark statistics. Authentication, frontend behavior and AWS infrastructure are unchanged.

Before any later modified-data workflow, cleaning must be explicitly updated to handle the documented formats/categories, missingness and duplicate lineage safely. Preserve original IDs and prevent duplicate applicants from crossing partitions. Do not use the row-level audit as predictors or a shortcut cleaning answer key, and do not silently reuse old benchmark metrics as modified-data results. Artificial missingness loses information; cleaning cannot guarantee recovery of original inputs or identical old predictions. Any later analysis/retraining/evaluation requires separate authorization and versioned artifacts.

Stop after this replacement. No cloud upload, deployment or Git push was performed.
