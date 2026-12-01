# LoanWise — Loan Repayment Risk Prediction

A university loan-review support prototype. The main local website uses FastAPI
and React/TypeScript/Vite; a separate Streamlit interface is also available.
No AWS account, paid service or deployment is required for the local showcase.

## Business problem

Technical scope: identify patterns associated with historical repayment difficulties
and support human review, without making loan approval or rejection decisions.

**[Students: write your own business-problem explanation and stakeholder context.]**

## Project objectives

Implemented scope: inspect and clean data, fit training-only preprocessing, compare
three classifiers, document evaluation limitations, and present real predictions
with computed individual model influences.

**[Students: state and justify your project objectives in your own words.]**

## Team members and roles

| Member | Role | Own contribution |
| --- | --- | --- |
| [Student name] | [Role] | [Describe own work] |
| [Student name] | [Role] | [Describe own work] |
| [Student name] | [Role] | [Describe own work] |

Do not add private email addresses or phone numbers. Each member must commit their
own work with meaningful messages; do not fabricate contribution records or history.

## Dataset source and licence

Historical source: Home Credit Group, **Home Credit Default Risk (2018)**,
[Kaggle competition data](https://www.kaggle.com/competitions/home-credit-default-risk/data).
Kaggle lists the licence as **Subject to Competition Rules**, not an assumed
open-data licence. Read the [governing rules](https://www.kaggle.com/competitions/home-credit-default-risk/rules)
and confirm permitted use and redistribution before publishing data or derived
artifacts. No instructor approval or redistribution permission is asserted here.

**[Students: justify source choice, document acquisition date and permitted use,
and confirm the applicable licence/terms and any required instructor approval.]**

The original file contains 307,511 rows and 122 columns. `TARGET=1` means repayment
difficulties under the original definition; `0` means otherwise. `SK_ID_CURR`
is an identifier, excluded from predictors. See [feature decisions](docs/feature_selection.md).

**Additional data-quality issues were deliberately introduced for an academic cleaning demonstration.**
The modified raw file has 308,511 rows including 1,000 duplicate rows; the cleaned
derivative has 307,511 unique applications, 122 original columns and an employment
indicator. The supplied modification generator is
[create_quality_issues.py](loanwise-backend/scripts/create_quality_issues.py),
not a reconstruction of the historical dataset generation process.

## Dataset acquisition instructions

1. Open the official Kaggle data page above. Sign in/register and accept the
   competition rules if required. Download `application_train.csv` and the column
   dictionary through the normal authorized download interface.
2. Keep the downloaded original privately under `data/original/application_train.csv`.
   Never overwrite a different existing file. The locally preserved original SHA-256 is
   `52e96b895b1112e1c853f670e58372719c8441c5ed1c57ac2f7fad559d784f5f`.
   Check with `shasum -a 256 data/original/application_train.csv`; investigate any
   difference instead of assuming equivalence.
3. Do not substitute the original download for the deliberately modified
   `data/raw/application_train.csv`. Follow the supplied
   [modification documentation](docs/dataset_modification/README.txt) and
   [cleaning rules](docs/dataset_modification/cleaning_v1.md) for separate offline
   reproduction. Generation/cleaning commands must use new output locations and
   must not overwrite preserved artifacts.

The official page and access requirements were checked; no authenticated download
was performed during repository preparation. Existing provenance records mention
a Kaggle mirror; this does not independently establish redistribution permission.

A privacy-safe [sample](data/sample/README.md) contains two **synthetic demonstration
inputs**, not real applicant rows or anonymized historical records. No real-record
sample is published without an approved privacy/terms review. It has no identifiers
or invented outcome labels and is not suitable for training or evaluation.

## Project folder structure

```text
loanwise-backend/     FastAPI, preprocessing, explanations, offline scripts, tests
loanwise-frontend/    React + TypeScript + Vite website and Node lockfile
streamlit_app/       Separate Streamlit interface, safe aggregate artifacts
loanwise-infra/      Preserved optional future infrastructure; not required locally
config/              Explicit model bundle selection and rollback configuration
data/sample/         Public synthetic demonstration inputs only
data/original/       Private original source (ignored)
data/raw/            Private modified input (ignored)
data/processed/      Private cleaned data and memberships (ignored)
data/audit/          Private row-level modification evidence (ignored)
models/              Private saved pipelines and metadata (ignored)
reports/             Private generated reports (ignored)
docs/                Methodology, guides and reviewed aggregate checkpoint evidence
requirements.txt     Existing resolved backend/offline Python environment
```

## Installation instructions

Verified local environment: **Python 3.14.6**, macOS ARM64, **Node.js 24.21.0**,
**npm 11.19.0**. Both Python environments pass `pip check`; requirements pins match
installed package metadata. Other operating systems/Python versions are unverified.
Use the matching model-library versions; do not silently upgrade or retrain to fix loading.

From the project root (use your clone location):

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm --prefix loanwise-frontend ci
```

Skip environment creation if the working `.venv` already exists. The root pins retain
existing backend/offline dependencies, including optional infrastructure tooling;
Streamlit has its own requirements file and environment.

**A fresh Git checkout is not a complete runnable artifact backup.** Datasets,
model binaries, generated reports and environments are excluded. An authorized
project owner must restore the checksum-matching private active bundle listed in
`config/active_model.json`, or the Streamlit bundle listed in
`streamlit_app/artifacts/manifest.json`. Never load untrusted pickle/joblib files.
Missing artifacts produce an unavailable state, not fabricated results or retraining.

## Commands for running the project

Terminal 1, project root:

```sh
LOANWISE_ENV=development LOANWISE_AUTH_MODE=local-development LOANWISE_API_PORT=8000 LOANWISE_ACTIVE_MODEL_CONFIG=config/active_model.json .venv/bin/python loanwise-backend/scripts/run_api.py
```

Terminal 2, project root:

```sh
VITE_AUTH_MODE=local-development VITE_API_BASE_URL=http://127.0.0.1:8000 npm --prefix loanwise-frontend run dev
```

Website: http://127.0.0.1:5173/ · API docs: http://127.0.0.1:8000/docs.
Stop each server with **Control-C**. Local mode is explicitly unauthenticated and
loopback-only; production authentication guards must not be bypassed.
See [showcase guide](docs/showcase_guide.md) for the six-page presentation and troubleshooting.

## Commands for running the Streamlit application

From the project root, with the authorized local Streamlit artifact bundle present:

```sh
.venv/bin/python -m venv streamlit_app/.venv
streamlit_app/.venv/bin/python -m pip install -r streamlit_app/requirements.txt
streamlit_app/.venv/bin/python -m streamlit run streamlit_app/app.py --server.address 127.0.0.1 --server.port 8501
```

Skip environment creation if it exists. Open http://localhost:8501/; stop with
**Control-C**. This adapter needs no separate FastAPI process, AWS credentials or
Cognito sign-in. Use synthetic examples only. See [Streamlit notes](streamlit_app/README.md).

## Model results

Active version: **cleaned_v1 Random Forest**, 20 original predictors plus derived
employment indicator. Training/validation/test membership is 70%/15%/15%, seed 42.
Learned transformations fit training only. Frozen threshold: **0.50**.

Actual saved results, not recomputed for repository preparation:

| Partition | Applications | Average precision | ROC-AUC | Precision | Recall | F1 | Flagged |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Validation | 46,127 | 0.151225 | 0.663627 | 13.0299% | 57.3577% | 0.212358 | 16,393 (35.5388%) |
| Previously used test | 46,127 | 0.142674 | 0.656402 | 12.8588% | 55.9345% | 0.209105 | 16,199 (35.1183%) |

Test positives: 3,724 (8.0734%). Confusion counts: **TN 28,287; FP 14,116;
FN 1,641; TP 2,083**. Source: reviewed
[metrics](docs/checkpoints/cleaned_v1/final_test_metrics.json) and
[validation comparison](docs/checkpoints/cleaned_v1/model_comparison.csv).
The validation comparison also includes Dummy and Logistic Regression results;
Dummy flags nobody, so precision is undefined (software convention: zero).

**Evaluation on the previously used test partition.** It is not a fresh independent
holdout. Threshold is provisional, not business-optimal; scores have not been
established as calibrated probabilities. Saabas explanations describe model
influence relative to its tree-root reference, not causation. Historical population,
uncertain units and fairness limit interpretation. Excluding demographic fields does
not prove fairness. See the [active model card](docs/active_model_card.md).

**[Students: interpret the results and trade-offs in your own words.]**

## Live Streamlit application link

**Current public deployment mode: model-free showcase.** All six pages use saved
aggregate evidence; predictions and individual explanations are unavailable without
the private model. See [the exact manual deployment step](docs/public_streamlit_showcase.md).

**[Add the actual verified permanent Streamlit URL after authorized publication.]**
See the [deployment attempt and Linux checks](docs/streamlit_deployment_status.md).
No permanent deployment has been verified. `localhost` links work only on the host
computer; temporary tunnels are not permanent hosting. Do not invent a `.streamlit.app` URL.

## References

- Home Credit Group (2018), [Home Credit Default Risk](https://www.kaggle.com/competitions/home-credit-default-risk).
- [Dataset access and files](https://www.kaggle.com/competitions/home-credit-default-risk/data).
- [Competition rules](https://www.kaggle.com/competitions/home-credit-default-risk/rules).
- [scikit-learn documentation](https://scikit-learn.org/stable/).
- [Streamlit documentation](https://docs.streamlit.io/).
- [GitHub file-size limits](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github).
- Local [feature schema](docs/feature_schema.json), [cleaning documentation](docs/dataset_modification/cleaning_v1.md), and [activation/rollback guide](docs/local_activation.md).

**[Students: complete references actually consulted and your source justification.]**

## AI assistance disclosure

AI coding assistance was used during this project's development and documentation,
including interface work, integration, explanations and verification preparation.
This is not a declaration of independent student authorship or instructor approval.

**[Each student: declare tools used, tasks assisted, your own contributions, how you
reviewed/verified the work, and compliance with your university's policy.]**
**[Students: add any required instructor approval or academic-integrity declaration
only after obtaining and verifying it.]**

## Publication checks

See [publication readiness](docs/publication_readiness.md) and the
[exact GitHub/Streamlit release checklist](docs/streamlit_release_checklist.md). Private data, audit rows,
models, environments, installed dependencies and secrets remain excluded. The user
authorized source publication to GitHub; Streamlit deployment remains pending,
in model-free showcase mode. Model distribution permission is required only for a
future live-inference release. No team contributions or
commit histories are fabricated. Browser visual
review and real hosted Streamlit verification remain separate from automated checks.
