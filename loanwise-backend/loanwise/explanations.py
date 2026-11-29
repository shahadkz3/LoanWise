"""Read-only Saabas tree-path decomposition, NOT SHAP or a causal explanation.

Reference: mean training-weighted root class distribution of the saved trees.
No applicant background records, fitting, validation/test data or new artifacts.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from .preparation import SENTINEL_FLAG, feature_names

METHOD = 'saabas_tree_path'
REFERENCE = "Compared with the saved trees' training-weighted starting point."
MIN_INFLUENCE = 0.005  # Summary filter in uncalibrated score units; not a decision threshold.
LABELS = {
    'NAME_CONTRACT_TYPE': 'Contract type', 'AMT_INCOME_TOTAL': 'Income amount',
    'AMT_CREDIT': 'Credit amount', 'AMT_ANNUITY': 'Annuity amount', 'AMT_GOODS_PRICE': 'Goods price',
    'NAME_INCOME_TYPE': 'Income type', 'OCCUPATION_TYPE': 'Occupation type',
    'ORGANIZATION_TYPE': 'Organization type', 'DAYS_EMPLOYED': 'Employment start relative to application',
    'NAME_HOUSING_TYPE': 'Housing situation', 'FLAG_OWN_CAR': 'Car ownership flag',
    'FLAG_OWN_REALTY': 'Property ownership flag', 'OWN_CAR_AGE': 'Car age',
    'FLAG_MOBIL': 'Mobile phone supplied', 'FLAG_EMP_PHONE': 'Employment phone supplied',
    'FLAG_PHONE': 'Home phone supplied', 'FLAG_EMAIL': 'Email supplied',
    'DAYS_LAST_PHONE_CHANGE': 'Phone change relative to application',
    'DAYS_REGISTRATION': 'Registration change relative to application',
    'DAYS_ID_PUBLISH': 'Identity-document change relative to application',
}


def unavailable():
    return {'status': 'unavailable', 'influences': [], 'message': 'Explanation currently unavailable'}


def transformed_field_mapping(preprocessing, names, output_count):
    """Use fitted branch metadata, never split encoded strings on underscores."""
    columns = preprocessing.named_steps['columns']
    mapping = [None] * output_count
    for branch, transformer, inputs in columns.transformers_:
        positions = columns.output_indices_[branch]
        if branch == 'remainder' and positions.start == positions.stop:
            continue
        if branch == 'numeric':
            sources = list(inputs)
        elif branch == 'categorical':
            encoder = transformer.named_steps['encoder']
            if encoder.drop is not None or encoder.min_frequency is not None or encoder.max_categories is not None:
                raise ValueError('Unsupported encoder layout')
            sources = [name for name, categories in zip(inputs, encoder.categories_, strict=True) for _ in categories]
        elif branch == 'missing':
            sources = [inputs[int(index)] for index in transformer.features_]
        elif branch == 'sentinel' and list(inputs) == [SENTINEL_FLAG]:
            sources = ['DAYS_EMPLOYED']
        else:
            raise ValueError('Unsupported preprocessing branch')
        if positions.stop - positions.start != len(sources) or any(name not in names for name in sources):
            raise ValueError('Transformed input mapping mismatch')
        mapping[positions.start:positions.stop] = sources
    if len(mapping) != output_count or any(name is None for name in mapping):
        raise ValueError('Unmapped model inputs')
    return tuple(mapping)


def path_decomposition(forest, matrix):
    """Return root reference and signed encoded contributions for class TARGET=1.

    Along each actual decision path: add P(child,1)-P(parent,1) to the
    parent's split feature. Sum repeated splits, then average over trees.
    This telescopes exactly to the forest's class-one output, not SHAP values.
    """
    if not isinstance(forest, RandomForestClassifier) or forest.n_outputs_ != 1 or forest.classes_.tolist() != [0, 1]:
        raise ValueError('Expected the binary frozen forest with classes [0, 1]')
    if matrix.shape != (1, forest.n_features_in_):
        raise ValueError('Explain one transformed application')
    contributions = np.zeros(forest.n_features_in_, dtype=float)
    reference = 0.0
    for estimator in forest.estimators_:
        tree = estimator.tree_
        values = tree.value[:, 0, :]
        probabilities = values[:, 1] / values.sum(axis=1)
        if not np.isfinite(probabilities).all():
            raise ValueError('Non-finite tree distribution')
        reference += probabilities[0]
        path = set(estimator.decision_path(matrix).indices.tolist())
        node = 0
        while tree.children_left[node] != tree.children_right[node]:
            left, right = int(tree.children_left[node]), int(tree.children_right[node])
            candidates = [child for child in (left, right) if child in path]
            if len(candidates) != 1:
                raise ValueError('Ambiguous tree path')
            child = candidates[0]
            contributions[tree.feature[node]] += probabilities[child] - probabilities[node]
            node = child
    count = len(forest.estimators_)
    return reference / count, contributions / count


def aggregate_fields(mapping, encoded, names):
    grouped = {name: 0.0 for name in names}
    for name, value in zip(mapping, encoded, strict=True):
        grouped[name] += float(value)
    return grouped


def describe_influences(grouped, raw, minimum=MIN_INFLUENCE):
    """Rank absolute NET grouped contributions; never rank encoded channels first."""
    ranked = sorted(grouped, key=lambda name: -abs(grouped[name]))
    influences = []
    for name in ranked:
        amount = grouped[name]
        if not np.isfinite(amount):
            raise ValueError('Invalid contribution')
        if abs(amount) < minimum:
            continue
        label = LABELS[name]
        value = raw.iloc[0][name]
        placeholder = name == 'DAYS_EMPLOYED' and not pd.isna(value) and value == 365243
        missing = bool(pd.isna(value))
        state = 'employment_placeholder' if placeholder else 'missing' if missing else 'provided'
        direction = 'towards_difficulties' if amount > 0 else 'towards_no_difficulties'
        destination = 'towards repayment difficulties' if amount > 0 else 'towards no repayment difficulties'
        subject = ('The employment placeholder, treated as missing,' if placeholder else
                   f'Missing information for {label.lower()}' if missing else f'Your answer for “{label}”')
        influences.append({'field': name, 'label': label, 'direction': direction, 'input_state': state,
                           'description': f'{subject} shifted the model {destination}.'})
        if len(influences) == 3:
            break
    return influences


class IndividualExplainer:
    def __init__(self, pipeline, schema, minimum=MIN_INFLUENCE):
        self.preprocessing = pipeline.named_steps['preprocessing']
        self.forest = pipeline.named_steps['classifier']
        self.names = feature_names(schema)
        self.minimum = minimum
        fitted_inputs = pipeline.feature_names_in_.tolist()
        if self.forest.classes_.tolist() != [0, 1] or fitted_inputs not in [self.names, self.names + [SENTINEL_FLAG]]:
            raise ValueError('Explanation class/schema mismatch')
        self.mapping = transformed_field_mapping(self.preprocessing, self.names, self.forest.n_features_in_)

    def explain(self, raw, model_score):
        # Independent read-only preprocessing of ORIGINAL inputs, not reprocessing
        # the classification matrix. A failure cannot affect classification.
        matrix = self.preprocessing.transform(raw)
        reference, encoded = path_decomposition(self.forest, matrix)
        if not np.isclose(reference + encoded.sum(), model_score, atol=1e-10, rtol=0):
            raise ValueError('Explanation does not reconstruct the class-one score')
        grouped = aggregate_fields(self.mapping, encoded, self.names)
        if not np.isclose(sum(grouped.values()), encoded.sum(), atol=1e-12, rtol=0):
            raise ValueError('Aggregation changed the contribution total')
        return {'status': 'available', 'method': METHOD, 'explained_class': 1, 'reference': REFERENCE,
                'influences': describe_influences(grouped, raw, self.minimum),
                'limitations': 'Split-order-dependent model influences, not causal effects or Shapley values.'}
