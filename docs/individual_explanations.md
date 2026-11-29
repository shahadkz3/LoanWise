# Individual repayment-difficulty classification and explanations

Current local activation: **cleaned_v1** now supplies predictions, corresponding Saabas explanations and saved Model Performance results. Dashboard labels modified/cleaned populations; Data Quality retains original-source distinctions. Earlier original-active statements below are historical. See [local activation and rollback](local_activation.md) and [current local model card](active_model_card.md).

The Applicant Assessment now displays **“Repayment difficulties predicted: Yes”** when the unchanged model score is greater than or equal to the frozen threshold, and **“Repayment difficulties predicted: No”** otherwise. The final button is **“Predict repayment difficulties”**. No prediction is shown before a successful response. Numerical inputs, Dashboard and Model Performance remain unchanged.

The result card contains no scores, percentages, thresholds, numerical contributions, model/schema versions or hidden metadata expanders. It contains the classification and up to three computed influences. When influences are shown, the note is “Model prediction only. These inputs influenced the model; actual repayment outcomes may differ.” When an explanation is unavailable or no influences are shown, the note is only “Model prediction only; actual repayment outcomes may differ.” Loading, validation, unavailable-model and API-error handling remain active. It is not an approval/rejection decision.

## Method and documented reference

The implemented method is **Saabas additive tree-path decomposition**, also known as the treeinterpreter-style path method. **It is not SHAP, and it is not presented as Shapley values.** This documented method is suitable for the exact saved binary scikit-learn Random Forest, and avoids adding compiled explanation dependencies to the frozen Python environment.

For each saved tree, use the training-weighted class-one fraction at the root as its reference. Walk the actual decision path for the transformed application. At every split, assign the change in class-one fraction from parent to child to the original split feature. Add repeated splits on the same feature, then average roots and contributions across all 80 trees. Thus:

```text
forest class-one score = average root reference + sum(encoded-feature contributions)
```

The explained class is always **TARGET=1**, including when the displayed classification is No. Positive contributions push towards repayment difficulties; negative contributions push towards no repayment difficulties. A No classification does not reverse the explained class or contribution signs.

The reference is the **mean of the saved trees' training-weighted root distributions**, not a typical applicant, an empirical population default rate or a calibrated probability. The frozen forest uses `class_weight='balanced_subsample'`; those class weights affect root and node distributions. UI copy describes comparison with the model's training-weighted starting point, without displaying its numeric value.

No background/reference records are required or created. Only the saved tree statistics from original training and the submitted inputs are used. This update does not read raw applicant rows or training/validation/test memberships for explanations; no validation/test records are used as background. Controlled unit tests fit only a tiny synthetic test forest, never the LoanWise classifier.

## Preprocessing and original-field aggregation

The frozen pipeline and weights are unchanged. Classification still calls the same saved `Pipeline.predict_proba` once, with the same input frame, class index and threshold. Explanation then independently applies the **same fitted preprocessor to the original frame**, not to already transformed inputs. This second read-only pass is separate from classification; there is no fitting or double transformation of the classification inputs. The explanation never changes or overwrites the prediction.

Mapping uses the fitted ColumnTransformer slices and encoder metadata, not fragile splitting of encoded column-name strings:

- Nine numerical channels map to their original numerical fields.
- All 105 one-hot columns, including missing-category channels where learned, map to their source categorical fields.
- Twenty explicit missing indicators map to their own original fields.
- The employment-sentinel indicator maps back to `DAYS_EMPLOYED`.

All 135 model channels therefore map back to the original 20 form fields. Unsupported layouts or incomplete mappings make the explanation unavailable; no guessed mappings are used. Contributions are **summed with their signs within each original field before ranking**. Positive and negative channels for a field can cancel; absolute values are not summed to inflate influence.

Rank fields by absolute net contribution and show at most three whose absolute net contribution is at least **0.005 uncalibrated score units**. This is a documented summary/noise filter, not a statistical-significance test, business importance guarantee, calibrated risk change or change to the prediction threshold. Fewer than three, including zero, is valid. Directions are shown only for the selected fields; no opposite-direction influence is fabricated to balance the list.

Missing values are described as missing information, including the effect of imputation/missing-category handling and indicators together. The employment placeholder is explicitly described as a placeholder treated as missing, not an omitted response or an employment status. Zero is a provided input, not missing. Wording such as “Your answer for ‘Home phone supplied’” refers to the flag response and does not assert the phone was supplied. Raw amounts, categories, currencies, time periods and unverified definitions are not invented or echoed.

## Additive API contract and failures

All existing `/predict` fields, meanings, authorization and HTTP behavior remain. The only response addition is optional `explanation`:

```text
explanation:
  status: available | unavailable
  method: saabas_tree_path                # available only
  explained_class: 1                     # available only; not displayed
  reference: training-weighted tree roots # descriptive text
  influences:                            # at most three; no numerical values
    - field: original field name
      label: friendly field label
      direction: towards_difficulties | towards_no_difficulties
      input_state: provided | missing | employment_placeholder
      description: short model-influence sentence
  limitations: split-order-dependent, not causal or Shapley
```

If initialization, computation, mapping or reconstruction fails, the valid prediction remains HTTP 200 with the original score/flag and:

```json
{"status":"unavailable","influences":[],"message":"Explanation currently unavailable"}
```

The frontend also accepts an older response without `explanation`, displaying that same unavailable message beside the valid classification. An explanation failure never causes a dummy/fabricated explanation or a substituted classification. If no contributions meet the summary criterion, status is available with an empty list and a clear “No meaningful individual influences to summarize” message.

Before returning influences, the backend checks that reference plus every encoded contribution reconstructs the already-computed class-one output within absolute tolerance `1e-10`, and that grouping preserves the contribution sum within `1e-12`. Numerical reference/contribution values remain internal; existing score/threshold API fields stay unchanged. No submitted input details or explanation exceptions are logged. Model artifacts are neither modified nor written.

## Limitations

Path attributions depend on the trees' split order and conditional paths. Unlike exact Tree SHAP, this method does not have Shapley consistency guarantees and can overemphasize later/lower splits. Correlated features, one-hot representation and imputation affect attribution allocation. Exact reconstruction establishes arithmetic consistency, not a uniquely correct explanation, causality, fairness or real-world predictive certainty. Grouping improves readability but does not remove representation dependence.

Only the largest net field influences are summarized; smaller contributions and cancellations remain undisplayed. A field can influence the model through its supplied value, an imputed value, a missing indicator or the absence of an encoded category. No universal rules, affordability judgments, counterfactual recommendations or guaranteed outcomes are inferred. Scores remain uncalibrated; the historical-data, fairness, geography and time-transfer limitations of the unchanged model card still apply.

## Dependencies, artifacts and changed files

No packages were installed/upgraded and no background dataset or explanation artifact was created. Compatibility was verified against the actual Python 3.14.6 environment, numpy 2.5.5, scipy 1.18.1 and scikit-learn 1.9.1, and the trusted checksum-verified saved Random Forest. Existing dependency pins remain unchanged.

Backend: new `loanwise/explanations.py`, optional startup explainer in `api_runtime.py`, additive response handling in `api.py`, focused explanation tests and an updated test distinguishing the two independent original-input preprocessing passes. Frontend: result component/button/loading copy, optional explanation types, narrowly scoped card styles and contract/integration fixtures. Two existing future-image/source packaging allowlists now include the new backend module; no AWS template/resource/configuration was changed and no cloud build was triggered.

Raw/processed datasets, saved memberships, model files/metadata, preprocessing/schema, evaluation results, authentication and other frontend page sources are preserved. Existing unrelated changes remain in the working tree. No deployment or Git push occurred.

## Verification

Passed:

- **51 backend tests**, including previous API/authentication/preparation/model checks and nine explanation tests.
- Known synthetic-tree class-one reference, positive/negative directions and exact additive reconstruction; actual saved forest output reconstruction and full fitted-state hash preservation.
- Mapping of numerical/one-hot/missing/sentinel channels; signed aggregation before ranking, zero/fewer-than-three summaries, missing/placeholder wording and valid zeros.
- Controlled exact threshold boundary (0.50 → Yes), below/above-boundary classification, unavailable explanations with unchanged valid prediction, and safe failure responses.
- Frontend controlled SSR fixtures for Yes/No/boundary, direction/missingness text, absent/failed/empty explanations, zero numerical result content/metadata and no prediction before submission.
- TypeScript and production build; existing frontend integration/redesign/OIDC fixtures, actual API/CORS/422 requests, and the unchanged synthetic demo score approximately **0.6167504675**, flag true, threshold **0.50**. The UI displays **Yes** rather than those numbers.
- Model/dataset/split/evaluation checksum preservation. The fitted full pipeline hash was also unchanged after explanation.

Repeat from the project root:

```sh
.venv/bin/python -m unittest discover -s loanwise-backend/tests -v
npm --prefix loanwise-frontend run typecheck
npm --prefix loanwise-frontend run build
# With existing loopback backend/frontend running and matching configured URLs:
npm --prefix loanwise-frontend run verify:classification
npm --prefix loanwise-frontend run verify:integration
npm --prefix loanwise-frontend run verify:redesign
npm --prefix loanwise-frontend run verify:auth
```

Browser visual/keyboard/click testing remains pending: no browser-control tool is available. SSR/controlled fixtures are not browser or AWS sign-in tests. Lambda/container execution and cloud deployment remain unverified; no AWS resources were touched. This stage does not claim SHAP equivalence, causal validity or production suitability.

## Primary method references

- [Ando Saabas, Interpreting random forests](https://blog.datadive.net/interpreting-random-forests/): original additive path formulation and forest averaging.
- [scikit-learn RandomForestClassifier](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html): mean tree class outputs, class ordering and decision paths.
- [SHAP TreeExplainer documentation](https://shap.readthedocs.io/en/stable/generated/shap.TreeExplainer.html): explicitly distinguishes Saabas-style path approximation from exact SHAP and documents split-order/consistency limitations.


## Live stale-backend incident and fix — 28 November 2026

The actual existing website used Vite on `127.0.0.1:5173` and the default API on `127.0.0.1:8000`; its served configuration had no alternative API URL. The backend process had started on 27 November at 15:11, before explanation support. A real HTTP synthetic-demo request to that process returned a valid Yes prediction but **no `explanation` property at all**, not an explanation-computation error. The frontend's backward-compatible missing-property handling therefore correctly displayed unavailable. Earlier checks had launched fresh temporary backends and missed this stale long-running service.

The identified project backend alone was gracefully stopped and restarted with the existing runner on the same loopback port, in the existing local development mode. Vite was preserved. No Saabas/preprocessing/classification algorithm change was necessary or made for this fix. The runner does not auto-reload Python changes: restart it after backend source changes. An already-displayed response stays in React state; reload/re-submit the demo to obtain the new response rather than assuming it will refresh itself.

Actual post-restart `/predict` verification, against port 8000:

- Explanation status available, with three computed influences, including both directional categories.
- Original 20 inputs -> 135 fitted transformed channels -> class-one path decomposition -> signed original-field aggregation.
- Class order `[0, 1]`; class one is explained for both Yes and No classifications.
- Mean training-weighted tree-root reference approximately `0.5000000000000143`; reconstructed output residual approximately `6.66e-16`, below the `1e-10` tolerance.
- Same synthetic score approximately `0.6167504675`, frozen threshold `0.50`, Yes/review flag true, with parity within `1e-12` before/after restart.
- CORS allowed the actual frontend origin. The real served assessment module was fetched from Vite, and rendering the actual HTTP response through the real React result component showed all three influences with no unavailable message or numerical prediction details.

The disclaimer now avoids the unsupported claim “These inputs influenced the model” whenever unavailable, absent, unsupported or empty explanations show no influences. Genuine explanation failures still keep the valid classification and honest unavailable state; no fabricated influences are substituted.

Regression coverage now explicitly reproduces the observed legacy HTTP shape by removing the entire explanation property, retaining Yes, unavailable wording and only the neutral note. `verify:live-explanations` checks **already-running** loopback services rather than starting a fresh backend; it fails with a restart instruction if `/predict` lacks the explanation property, verifies live influences and unchanged prediction, checks served frontend source, and renders the real response. It sends only the labelled synthetic demo and prints no submitted fields or tokens.

```sh
# Keep using the existing project root; stop the backend's own terminal with Ctrl-C before restarting.
LOANWISE_ENV=development LOANWISE_AUTH_MODE=local-development .venv/bin/python loanwise-backend/scripts/run_api.py
# Separate terminal, with the existing frontend on port 5173:
npm --prefix loanwise-frontend run verify:live-explanations
```

After this fix: 51 backend tests, classification/legacy-response fixtures, existing frontend integration/redesign/OIDC checks, TypeScript and production build passed. The live checks used the actual ports 8000/5173. Browser visual/click verification remains pending; HTTP/SSR checks are not a claim of observing the user's browser. The restarted backend is left running for local use. Models, datasets, saved splits, evaluation artifacts, preprocessing/schema and authentication are unchanged. No deployment or push occurred.
