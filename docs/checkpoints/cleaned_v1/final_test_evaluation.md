# LoanWise cleaned_v1 frozen evaluation

Evaluation on the previously used test partition.

This is **not a fresh independent holdout**: these applicants were evaluated in the original benchmark. The model and threshold were frozen before this evaluation's test access, using cleaned_v1 validation average precision, not these test results. Reused validation and test evidence limits independent generalization claims. No selection, tuning, recalibration or threshold change followed evaluation.

## Actual results at threshold 0.50

| Metric | cleaned_v1 validation | cleaned_v1 reused test | Original test benchmark |
| --- | ---: | ---: | ---: |
| sample_count | 46127 | 46127 | 46127 |
| target_prevalence_percentage | 8.073363 | 8.073363 | 8.073363 |
| average_precision | 0.151225 | 0.142674 | 0.143699 |
| roc_auc | 0.663627 | 0.656402 | 0.655572 |
| precision | 0.130300 | 0.128588 | 0.128359 |
| recall | 0.573577 | 0.559345 | 0.558002 |
| f1 | 0.212358 | 0.209105 | 0.208708 |
| tn | 28146 | 28287 | 28292 |
| fp | 14257 | 14116 | 14111 |
| fn | 1588 | 1641 | 1646 |
| tp | 2136 | 2083 | 2078 |
| flagged_count | 16393 | 16199 | 16189 |
| flagged_percentage | 35.538838 | 35.118260 | 35.096581 |

Comparison columns distinguish cleaned_v1 validation, cleaned_v1 test inputs, and the **original input-data version** test benchmark. The applicant membership/labels are the same; both the training/input-data version and fitted model differ. Differences are descriptive, not an isolated causal estimate of cleaning benefit or statistical significance.

The test population contains **46,127** applications, **3,724** TARGET=1 outcomes (**8.073363%**). TARGET=1 means repayment difficulties under the original dataset definition; TARGET=0 means otherwise.

Confusion matrix (rows observed TARGET [0,1], columns review flag [0,1]):

| | No review flag | Review flag |
| --- | ---: | ---: |
| TARGET=0 | TN = 28,287 | FP = 14,116 |
| TARGET=1 | FN = 1,641 | TP = 2,083 |

**16,199 / 46,127 (35.118260%)** are flagged for additional review. False positives are review flags among TARGET=0 cases; false negatives are observed repayment-difficulty cases without a flag. This supports review, never automatic loan approval or rejection.

Training-prior reference: constant score from saved training prevalence, not test fitting. Average precision 0.080734, ROC-AUC 0.500000, precision **Undefined (no review flags)**, recall 0.000000, F1 0.000000, flagged 0. Numerical JSON uses precision=0 with precision_defined=false under sklearn's zero_division=0 convention; this is a software convention, not defined precision.


## Provenance and verification

Frozen pipeline SHA-256: `d9ec60fa3168dc6ec0c626563d30b85c5d5d80466b852614b3a704c9a6be2ea6`. Freeze timestamp: 2026-11-29T09:53:26.546298+04:00; evaluation began: 2026-11-29T09:53:26.546950+04:00. Freeze-file SHA-256: `aef66b10ce5d16d8cd28e94eaf62ac3adec96d1fb89472ee56ed1a93c0f5b8e9`. Input derivative SHA-256: `470154e05f541c9b258dc30210e3cbcc145fefe7311ce2b58f6261ca07a69d23`.

The saved pipeline was only transformed/scored, never fitted. Current 20 original features and the preserved employment indicator passed through the saved preprocessing once, yielding 137 finite transformed inputs. Full prediction scores matched after reload within 1e-12 and fitted state stayed unchanged. Independent grouped-score average precision, rank-based ROC-AUC and confusion/workload arithmetic verified the JSON after saving. Curves are computed from actual scores, not reconstructed from summary metrics. No applicant-level outputs were saved. All pre-existing artifacts and the freeze were checksum-verified unchanged; detailed evidence is in evaluation_metadata.json.

Warnings: []. No activation, website statistics update, deployment or push. See models/cleaned_v1/model_card.md for purpose, limitations and data-quality disclosures.
