# Stage 3 feature selection

This is a documented research contract, chosen before classifier training. Exactly **20 original predictors** are selected; the other 102 original columns each have an explicit reason below. No feature was selected by held-out target association or model performance. `TARGET` and `SK_ID_CURR` are always separate.

## Application-time availability and limits

Income/loan terms, ownership, employment, housing, contact-channel flags, and optional historical dates can be supplied at review time. No external scores, bureau feed, relational-table histories, social-circle behavior, or document numbers are requested. Broad definitions are paraphrased in [feature_schema.json](feature_schema.json), with per-field sources and uncertainty. Currency, income/annuity period, car-age units, registration/change-event detail, and opaque employer subtype mappings remain unverified. Keep original scales; do not silently equate them with AED/months/years. These fields must be clarified before a public form is implemented.

Requiring at least 20 fields introduces tradeoffs: contact flags can be weak/near-constant, historical dates are optional, and employer codes can be awkward to collect. None is claimed to be predictive. Do not invent missing answers; keep missing indicators and later reassess usability without inspecting test performance.

## Sensitive attributes and proxies

Exclude direct gender, age, marital/family composition, education, and accompanying-person fields now. This is a research design choice, not a claim of legal compliance or guaranteed fairness. Selected income type can disclose pension/student/maternity status; occupation, employer sector, housing/ownership, asset age, contact access, identity dates, employment history, and missingness can proxy protected characteristics. Their inclusion is provisional because they describe financial/work context or can be collected without identifying details; downstream fairness, necessity, and usability review is still required before any operational use. Do not assume dropping direct attributes removes bias, and do not derive replacements for excluded sensitive attributes. No fairness/performance evaluation occurs in Stage 3.

## Per-column decision

| Original column | Decision | Reason |
| --- | --- | --- |
| `SK_ID_CURR` | Exclude | Identifier only; saved separately for partition membership, never transformed. |
| `TARGET` | Exclude | Outcome label; separated as y, never a predictor or imputer input. |
| `NAME_CONTRACT_TYPE` | Select | Core application product; cash versus revolving is reviewer-provided. |
| `CODE_GENDER` | Exclude | Direct sensitive gender attribute; excluded from predictors; preserve raw only. No inference from names or proxy replacement. |
| `FLAG_OWN_CAR` | Select | Applicant-reported asset context; wealth proxy requiring later review. |
| `FLAG_OWN_REALTY` | Select | Applicant-reported housing asset; wealth proxy requiring later review. |
| `CNT_CHILDREN` | Exclude | Family/dependency attribute; not collected for this initial scoring contract. |
| `AMT_INCOME_TOTAL` | Select | Core affordability input; do not label it annual or convert to AED without verification. |
| `AMT_CREDIT` | Select | Core loan amount known during review. |
| `AMT_ANNUITY` | Select | Scheduled loan payment input if available; no monthly interpretation assumed. |
| `AMT_GOODS_PRICE` | Select | Collectable for applicable consumer loans; permit missing for other products. |
| `NAME_TYPE_SUITE` | Exclude | Accompanying-person context risks family/disability proxies and is not essential to a web application. |
| `NAME_INCOME_TYPE` | Select | Collectable income context; pensioner/student/maternity labels can proxy age or pregnancy, so use is provisional and requires fairness review. |
| `NAME_EDUCATION_TYPE` | Exclude | Socioeconomic/age proxy; excluded to limit personal profiling. |
| `NAME_FAMILY_STATUS` | Exclude | Marital/family status is sensitive and unnecessary for this initial website. |
| `NAME_HOUSING_TYPE` | Select | Collectable recurring-living-context input; socioeconomic and family proxies require review. |
| `REGION_POPULATION_RELATIVE` | Exclude | Normalized/private geographic rating or demographic measure; cannot reproduce from a simple website input; geographic proxy concerns. |
| `DAYS_BIRTH` | Exclude | Direct age attribute; excluded rather than automatically using eligibility-age information for repayment scoring. |
| `DAYS_EMPLOYED` | Select | Employment duration is collectable from start date; sentinel is not an actual duration, employment status is not inferred. |
| `DAYS_REGISTRATION` | Select | Optional historical stability input; applicant may know date, but registration meaning must be clarified before a public form. |
| `DAYS_ID_PUBLISH` | Select | Optional issue/change date metadata without collecting document number; age/renewal proxy and privacy concerns require review. |
| `OWN_CAR_AGE` | Select | Optional asset detail for car owners; missing retained for non-owners or unknown age, no structural zero is invented. |
| `FLAG_MOBIL` | Select | Collectable contact-channel availability without number; near constant, retain provisionally without claims of predictive value. |
| `FLAG_EMP_PHONE` | Select | Optional work-contact availability; do not require actual employer phone; employment-status proxy requires review. |
| `FLAG_WORK_PHONE` | Exclude | Dictionary describes home phone despite work-like name; ambiguity and overlap with FLAG_PHONE mean no safe question mapping. |
| `FLAG_CONT_MOBILE` | Exclude | Reachability outcome needs lender contact verification; not equivalent to applicant supplying a number. |
| `FLAG_PHONE` | Select | Optional contact-channel availability; access/age proxy, not a contactability outcome. |
| `FLAG_EMAIL` | Select | Optional contact-channel availability without address; digital-access proxy requiring later review. |
| `OCCUPATION_TYPE` | Select | Self-reportable work context; missing common and retained; socioeconomic/gender proxies require review. |
| `CNT_FAM_MEMBERS` | Exclude | Household/family composition; excluded to reduce intrusive collection and sensitive proxies. |
| `REGION_RATING_CLIENT` | Exclude | Normalized/private geographic rating or demographic measure; cannot reproduce from a simple website input; geographic proxy concerns. |
| `REGION_RATING_CLIENT_W_CITY` | Exclude | Normalized/private geographic rating or demographic measure; cannot reproduce from a simple website input; geographic proxy concerns. |
| `WEEKDAY_APPR_PROCESS_START` | Exclude | Historical processing workflow/timezone differs from website submission; avoid channel/timing artifacts. |
| `HOUR_APPR_PROCESS_START` | Exclude | Historical processing workflow/timezone differs from website submission; avoid channel/timing artifacts. |
| `REG_REGION_NOT_LIVE_REGION` | Exclude | Geographic mismatch profile; avoid collecting granular workplace/residence links and associated location proxies. |
| `REG_REGION_NOT_WORK_REGION` | Exclude | Geographic mismatch profile; avoid collecting granular workplace/residence links and associated location proxies. |
| `LIVE_REGION_NOT_WORK_REGION` | Exclude | Geographic mismatch profile; avoid collecting granular workplace/residence links and associated location proxies. |
| `REG_CITY_NOT_LIVE_CITY` | Exclude | Geographic mismatch profile; avoid collecting granular workplace/residence links and associated location proxies. |
| `REG_CITY_NOT_WORK_CITY` | Exclude | Geographic mismatch profile; avoid collecting granular workplace/residence links and associated location proxies. |
| `LIVE_CITY_NOT_WORK_CITY` | Exclude | Geographic mismatch profile; avoid collecting granular workplace/residence links and associated location proxies. |
| `ORGANIZATION_TYPE` | Select | Optional employer sector/type; exact opaque business/industry codes need a verified mapping before UI choices; preserve labels without guesses. |
| `EXT_SOURCE_1` | Exclude | Opaque external score unavailable to the website; excluded regardless of potential predictive strength. |
| `EXT_SOURCE_2` | Exclude | Opaque external score unavailable to the website; excluded regardless of potential predictive strength. |
| `EXT_SOURCE_3` | Exclude | Opaque external score unavailable to the website; excluded regardless of potential predictive strength. |
| `APARTMENTS_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `BASEMENTAREA_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `YEARS_BEGINEXPLUATATION_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `YEARS_BUILD_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `COMMONAREA_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `ELEVATORS_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `ENTRANCES_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `FLOORSMAX_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `FLOORSMIN_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `LANDAREA_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `LIVINGAPARTMENTS_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `LIVINGAREA_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `NONLIVINGAPARTMENTS_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `NONLIVINGAREA_AVG` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `APARTMENTS_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `BASEMENTAREA_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `YEARS_BEGINEXPLUATATION_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `YEARS_BUILD_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `COMMONAREA_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `ELEVATORS_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `ENTRANCES_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `FLOORSMAX_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `FLOORSMIN_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `LANDAREA_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `LIVINGAPARTMENTS_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `LIVINGAREA_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `NONLIVINGAPARTMENTS_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `NONLIVINGAREA_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `APARTMENTS_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `BASEMENTAREA_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `YEARS_BEGINEXPLUATATION_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `YEARS_BUILD_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `COMMONAREA_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `ELEVATORS_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `ENTRANCES_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `FLOORSMAX_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `FLOORSMIN_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `LANDAREA_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `LIVINGAPARTMENTS_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `LIVINGAREA_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `NONLIVINGAPARTMENTS_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `NONLIVINGAREA_MEDI` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `FONDKAPREMONT_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `HOUSETYPE_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `TOTALAREA_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `WALLSMATERIAL_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `EMERGENCYSTATE_MODE` | Exclude | Normalized/aggregated building or housing descriptors lack a verified website collection/normalization mapping and add location/wealth proxies. |
| `OBS_30_CNT_SOCIAL_CIRCLE` | Exclude | Third-party social-circle credit behavior is intrusive and not verifiably collectable from an applicant form. |
| `DEF_30_CNT_SOCIAL_CIRCLE` | Exclude | Third-party social-circle credit behavior is intrusive and not verifiably collectable from an applicant form. |
| `OBS_60_CNT_SOCIAL_CIRCLE` | Exclude | Third-party social-circle credit behavior is intrusive and not verifiably collectable from an applicant form. |
| `DEF_60_CNT_SOCIAL_CIRCLE` | Exclude | Third-party social-circle credit behavior is intrusive and not verifiably collectable from an applicant form. |
| `DAYS_LAST_PHONE_CHANGE` | Select | Optional self-reported history, not provider telemetry; event definition must be clarified before a public form. |
| `FLAG_DOCUMENT_2` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_3` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_4` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_5` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_6` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_7` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_8` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_9` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_10` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_11` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_12` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_13` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_14` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_15` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_16` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_17` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_18` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_19` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_20` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `FLAG_DOCUMENT_21` | Exclude | Anonymous document-number semantics cannot be mapped reliably to a meaningful website question. |
| `AMT_REQ_CREDIT_BUREAU_HOUR` | Exclude | Requires verified bureau access unavailable in the initial website; self-report is not an equivalent measurement. |
| `AMT_REQ_CREDIT_BUREAU_DAY` | Exclude | Requires verified bureau access unavailable in the initial website; self-report is not an equivalent measurement. |
| `AMT_REQ_CREDIT_BUREAU_WEEK` | Exclude | Requires verified bureau access unavailable in the initial website; self-report is not an equivalent measurement. |
| `AMT_REQ_CREDIT_BUREAU_MON` | Exclude | Requires verified bureau access unavailable in the initial website; self-report is not an equivalent measurement. |
| `AMT_REQ_CREDIT_BUREAU_QRT` | Exclude | Requires verified bureau access unavailable in the initial website; self-report is not an equivalent measurement. |
| `AMT_REQ_CREDIT_BUREAU_YEAR` | Exclude | Requires verified bureau access unavailable in the initial website; self-report is not an equivalent measurement. |

## Definition sources

- [Original dictionary mirror](https://github.com/juhoward/home-credit-default-risk/blob/master/_data/HomeCredit_columns_description.csv): source for the brief meanings in the schema. It is a third-party copy, not an authenticated local original download; unresolved semantics stay marked unverified.
- [Official competition data](https://www.kaggle.com/competitions/home-credit-default-risk/data): original distribution location; obtain/authenticate the official dictionary before a production form.
- `reports/category_frequencies.csv`: observed labels only; labels do not establish semantics. Allowed-category catalogs include observed codes without decoding them and are not used to fit encoders.

The same schema drives normalization and preprocessing. Required fields are contract decisions (`NAME_CONTRACT_TYPE`, `AMT_INCOME_TOTAL`, `AMT_CREDIT`); the other 17 fields are optional. Numeric ranges are not inferred from sample extrema. Unknown future categories are safe to transform, not silently interpreted as a known category.
