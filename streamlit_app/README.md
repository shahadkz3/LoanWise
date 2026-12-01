# LoanWise Streamlit addition

**Current public release:** a model-free showcase works with the model excluded.
All six pages are available; prediction submission is clearly unavailable.
Follow [current deployment instructions](../docs/public_streamlit_showcase.md);
earlier inference-release instructions below describe the optional local-model path.

This folder adds a six-page Streamlit interface to the existing LoanWise repository.
It reuses the checksum-pinned cleaned_v1 Random Forest, preprocessing and Saabas
explanation code. It does not alter the React/FastAPI website, train models or
recalculate held-out evaluation results. It needs no running FastAPI server,
AWS resources, Cognito configuration or secrets.

## Install on the existing Mac project

Place this entire `streamlit_app` folder directly inside the existing LoanWise
project, beside `loanwise-backend`, `loanwise-frontend` and the root README.
Do not replace the root requirements.txt or existing model directories.

From the LoanWise root in VS Code, create a separate environment:

```sh
.venv/bin/python -m venv streamlit_app/.venv
streamlit_app/.venv/bin/python -m pip install -r streamlit_app/requirements.txt
streamlit_app/.venv/bin/python -m streamlit run streamlit_app/app.py
```

Open the localhost address printed by Streamlit (normally http://localhost:8501).
Stop with Control-C. This separate environment preserves the existing website's
installed dependency set. If installation fails, retain the error; do not change
scikit-learn/numpy/pandas versions to conceal an artifact compatibility problem.

## Publication preparation

No publication is performed by these instructions. The model binary is ignored
pending explicit distribution approval and source-terms review. A source-only
clone cannot predict until an authorized owner separately restores the trusted
artifact at `streamlit_app/artifacts/random_forest.joblib` and verifies its SHA-256
against `artifacts/manifest.json`. Do not use `git add -f` to bypass this safeguard.
See the root README and `docs/publication_readiness.md` for the review checklist.
Each student must commit their own work; do not create commits on their behalf.

## Future deployment on Streamlit Community Cloud

Follow [the release checklist](../docs/streamlit_release_checklist.md) first.
Model distribution remains pending review. A source-only checkout can now deploy
as the explicit model-free showcase; keep the model excluded.


1. Sign in at https://share.streamlit.io/ with the GitHub account.
2. Click Create app, then choose the existing GitHub app option.
3. Repository: `shahadkz3/LoanWise`.
4. Branch: `main`.
5. Entrypoint/main file path: `streamlit_app/app.py`.
6. Advanced settings: select Python 3.14, matching the tested major/minor.
   Exact model-library versions are pinned in the requirements.txt beside the app.
   No secrets are needed for this academic demonstration.
7. Deploy, then inspect the build logs and test both synthetic examples.
8. Ensure the app's sharing settings permit the instructor to open its real URL.
   Check the GitHub and Streamlit links in a signed-out/private browser window.

The supplied folder is locally tested code, not proof of successful Community
Cloud deployment. Do not put a guessed Streamlit URL into the report. Add the
actual working URL to the repository's root README and report after deployment.

If Python 3.14 is unavailable in the service UI, stop and report that limitation;
do not rebuild or retrain the frozen model using a different library version.

## Pages and accuracy boundaries

Homepage; Dashboard; Data Quality; Applicant Assessment; Model Performance; About.
The three-step assessment uses the same 20 original fields. Blank optional values
stay missing and valid zeros remain zero. The final result shows Yes/No and up to
three computed influences. Explanations are Saabas tree-path influences, not SHAP,
causes or guaranteed outcomes. Scores/thresholds are not shown in that result card.

The model and reports remain cleaned_v1. Additional data-quality issues were
deliberately introduced for the academic cleaning demonstration. Original,
modified and cleaned populations remain separate. Saved evaluation reuses the
previously used test partition and is not a fresh independent holdout. No
systematic parameter tuning, new threshold search or calibration is claimed.

Use synthetic demonstration inputs only. The app writes no applicant inputs or
results to files, query strings or persistent browser storage. Streamlit session
state is temporary server memory; the app clears its assessment state when the
user leaves the assessment page. It has no operational lending authentication.

## Source and AI declaration

Original dataset: Home Credit Default Risk, Home Credit Group (2018), Kaggle.
https://www.kaggle.com/competitions/home-credit-default-risk/data
Governing terms: https://www.kaggle.com/competitions/home-credit-default-risk/rules
The package contains no training application CSV or private corruption manifest.

ChatGPT assisted in creating this Streamlit adapter, packaging existing artifacts,
and checking it against the existing frozen model and synthetic examples. Add this
coding assistance to the root README/report's complete AI-use inventory. The team
must review and understand the code and retain any required instructor permission.

Official deployment/dependency references:
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies
