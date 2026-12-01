# GitHub publication preparation — 1 December 2026

Prepared locally; no commit, push, deployment, package installation, training or
artifact regeneration was performed. Existing untracked `streamlit_app/` was
preserved; only its publication instructions/ignore policy were adjusted.

## Verified

- Root backend/offline requirements and separate Streamlit requirements match all
  installed pinned package versions. Both environments: Python 3.14.6 macOS ARM64;
  `pip check` reports no broken requirements. Node 24.21.0 / npm 11.19.0.
- Root requirements pins were preserved, with explanatory comments only.
- README metrics transcribed from saved cleaned_v1 aggregate artifacts, not a new
  test evaluation. Reused-test disclosure is retained.
- Two-row, 20-column synthetic sample contains no TARGET or applicant identifier.
  Generator reads existing synthetic fixtures only. Sample SHA-256:
  `746181b06bacafe899144d44d08d7ca6009311e5382c72c1414a7ed77418738e`.
- Ignore checks cover original/raw/processed datasets, row-level audit, both Python
  environments, node_modules, model binaries, .env, Streamlit secrets and Kaggle
  credentials. The synthetic sample is not ignored. Model binary previously
  allowed by the nested Streamlit ignore file is now excluded, without deletion.
- Streamlit manifest verifies all packaged artifact and backend source checksums.
- All 190 publication candidates at the initial audit were below 50 MiB. Largest:
  `design-references/01_Homepage.png`, 1,587,604 bytes. New readiness documentation
  is also below the limit. GitHub warns above 50 MiB and blocks files above 100 MiB:
  [official limits](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github).
- `git diff --check` passed. No applicant CSV was read or changed for this preparation.

## Complete before publication

1. Students fill the business explanation, objectives, team roles, source
   justification, results interpretation and individual AI declarations. Do not
   publish contacts, claim instructor approval or invent contributions/history.
   Each member commits their own actual work with meaningful messages.
2. Review dataset and derived-artifact distribution rights. Official Kaggle data
   page lists the licence as subject to competition rules and requires normal
   sign-in/rules acceptance for access. This check did not perform authenticated
   acquisition or establish permission to redistribute data/models. No real-row
   sample is included: synthetic demonstrations are the privacy-safe substitute.
3. A source-only checkout cannot predict without authorized checksum-matching
   private model/report artifacts. Do not force-add ignored binaries or data to
   make it runnable. Separately agree a permitted distribution method if needed.
4. Review all selected files, existing application attribution and repository
   history before any later authorized push. Ignore rules do not remove anything
   already committed. No new email/phone information was added to the template.
5. Permanent Streamlit URL remains a placeholder until genuinely deployed and
   tested. Public links/localhost tunnels are not evidence of permanent hosting.
6. Current automated checks do not establish browser visual/accessibility review,
   hosted Streamlit behavior, fresh-machine installation or cross-platform support.
   Existing application verification is documented separately; this task did not
   rerun model evaluation or browser tests.

## Dataset provenance boundary

Home Credit historical source is not fully synthetic. The supplied modification
script exists at `loanwise-backend/scripts/create_quality_issues.py`; its supporting
README and non-record-level summaries remain under `docs/dataset_modification/`.
No generation process was reconstructed and no source-search or instructor approval
was fabricated. Ask students for the original generator/provenance if they supply
any other synthetic dataset. Private original, modified, cleaned, split and audit
files remain local, alongside unchanged model/evaluation artifacts.
