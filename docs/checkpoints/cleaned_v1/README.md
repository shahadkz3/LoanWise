# Aggregate evidence snapshots

These are byte-identical copies of saved cleaning and cleaned_v1 validation/evaluation reports, reviewed for this local checkpoint. `provenance.json` records their original ignored paths and SHA-256 checksums. CSVs contain column-level or model-level aggregates, not applicant records. JSON contains aggregate metrics/counts and provenance only.

Evaluation on the previously used test partition. This is not a fresh independent holdout. Deliberately introduced academic quality issues are disclosed in the reports. All original benchmark files and model binaries remain local, unchanged and ignored.

Snapshots are documentation evidence, not a complete runtime artifact bundle or backup. The running application still loads its checksum-verified files from `reports/` and `models/`; restore authorized artifacts separately on a new checkout. Do not retrain, reevaluate or use dataset/manifest information to silently reconstruct missing artifacts.

Narrow `.gitattributes` entries preserve the two reviewed CRLF aggregate CSVs without newline normalization; CRLF line endings are not treated as trailing whitespace. Source/snapshot checksums remain byte-identical.
