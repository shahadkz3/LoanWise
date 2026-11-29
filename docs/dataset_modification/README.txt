LoanWise — Home Credit Default Risk

Dataset filename: application_train.csv (unchanged)
Rows: 308,511, excluding the header
Original columns: 122 (unchanged)
Original applications: 307,511; added exact duplicate rows: 1,000

DISCLOSURE
This is real historical Home Credit data with deliberately introduced data-quality
issues for an academic cleaning demonstration. It is not an untouched Kaggle
file and is not a fully synthetic dataset. Keep the project and dataset names,
but disclose these modifications in your methodology and data-quality page.
Confirm that this approach is acceptable to your instructor.

ADDED ISSUES
- 8,000 additional blank cells before duplicate rows are appended.
  Patterns: scattered numeric missingness, scattered categorical missingness,
  related employment-field blocks, and conditional missingness among Working rows.
- 1,000 contract labels with case/whitespace variants.
- 1,000 income-type labels with controlled spelling variants.
- 1,000 credit amounts with thousands separators.
- 1,000 income values with a generic ' units' suffix.
- 300 negative credit amounts; 300 negative car ages.
- 200 extreme car-age values (999); 200 extreme income values (1 trillion).
- 1,000 exact copied rows, with their original identifiers and targets retained.

Changes affect 11,000 distinct original rows and 13,000 original cells.
Issue types do not overlap across changed original rows. Employment-block
missingness affects three columns in each selected row. Appended duplicates are
copies of unchanged source rows. Existing natural missingness and the original
employment placeholder remain. All original TARGET labels are preserved.

FILES
application_train.csv — the modified dataset, with the filename unchanged.
create_quality_issues.py — reproducible standard-library Python generation code.
quality_issues_summary.csv / .json — issue counts, settings, and checksums.
quality_issues_manifest.csv — exact per-cell audit and duplicate lineage.

REPRODUCTION
Run against an untouched original CSV or the original dataset ZIP:
python create_quality_issues.py ORIGINAL_CSV_OR_ZIP NEW_OUTPUT_DIRECTORY
Seed: 42. The script refuses to overwrite its source or an existing output CSV.
Audit files are for verification and documentation, not model predictors or
an answer key used to shortcut the cleaning process. Keep row-level audit files
and datasets out of Git. Publish generation code and non-record-level summaries.

BEFORE REPLACING THE VS CODE DATASET
1. Back up the existing original CSV outside data/raw before replacement.
2. Keep the project name LoanWise and destination data/raw/application_train.csv.
3. Update inspection/cleaning scripts to parse the introduced formats, normalise
   labels, detect duplicates, and treat confirmed invalid values appropriately.
4. Remove introduced duplicate copies before splitting; preserve original
   applicant IDs so the same applicant cannot enter different partitions.
5. Do not feed this deliberately corrupted CSV directly into the frozen pipeline.
6. Rebuild analysis/preparation reports. Existing performance figures describe
   the previous original-data benchmark, not this modified-data workflow.
   Any retraining or evaluation needs a separate versioned run; retain the old
   artifacts. Do not tune new models using the already exposed old test set.
7. Artificial missingness removes information: ordinary cleaning cannot guarantee
   recovery of the original training inputs or preservation of old predictions.

SOURCE
Original dataset: Home Credit Default Risk, Home Credit Group, Kaggle (2018)
https://www.kaggle.com/competitions/home-credit-default-risk/data
Governing terms: https://www.kaggle.com/competitions/home-credit-default-risk/rules
Source copy retrieved from public Kaggle mirror:
https://www.kaggle.com/datasets/adarshpathak2004/home-credit-default-risk
These artificial modifications do not replace the original usage terms.
