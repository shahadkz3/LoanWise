# Synthetic demonstration sample

`synthetic_demonstration.csv` contains two manually specified synthetic input
examples already used by the local app, with all 20 original predictor columns.
Optional missing entries are blank; valid zero values are preserved. These are
not historical applicant records, not claims of anonymization of real people,
and not training/evaluation data. No identifier or TARGET label is provided.
Do not interpret demo model outputs as real outcomes.

Reproduce from the existing synthetic fixtures only:

```sh
.venv/bin/python loanwise-backend/scripts/create_demo_sample.py
```

Inputs: `streamlit_app/artifacts/example_yes.json` and `example_no.json`.
Column order: `docs/feature_schema.json`. No raw dataset, original backup or audit
manifest is read. Units, categories and definition limitations remain those in
the schema; no currency or payment period is invented.

The historical Home Credit dataset itself is not synthetic. Its deliberately
introduced quality issues have the supplied generator
`loanwise-backend/scripts/create_quality_issues.py`; this sample exporter does
not reconstruct that process. Students must provide the original generator and
provenance for any additional synthetic dataset they later introduce.
