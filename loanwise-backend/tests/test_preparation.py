"""Behavioral checks for leakage, sentinel handling, and missing/unseen inputs."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from scipy import sparse

from loanwise.preparation import (
    ApplicationFeatures, SENTINEL_FLAG, feature_names, finite_matrix, load_schema,
    make_preprocessor, split_indices, verify_fitted_training_state, verify_partitions,
)


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.schema = load_schema()
        self.X = pd.DataFrame({
            f['original_column']: ([float(i + 1) for i in range(8)]
                if f['preprocessing_group'] == 'numeric' else
                [f['allowed_categories'][0]] * 8)
            for f in self.schema['features']
        })
        self.X['DAYS_EMPLOYED'] = [-20., -10., 365243., -30., -1., 0., -40., -60.]

    def test_sentinel_only_and_no_input_mutation(self):
        original = self.X.copy(deep=True)
        result = ApplicationFeatures(self.schema).fit_transform(self.X)
        pd.testing.assert_frame_equal(original, self.X)
        self.assertTrue(np.isnan(result.loc[2, 'DAYS_EMPLOYED']))
        self.assertEqual(result[SENTINEL_FLAG].sum(), 1)
        self.assertEqual(result.loc[0, 'DAYS_EMPLOYED'], -20)
        self.assertEqual(result.loc[5, 'DAYS_EMPLOYED'], 0)

    def test_holdout_changes_never_learned(self):
        train = self.X.iloc[:4].copy()
        train.loc[0, 'AMT_ANNUITY'] = np.nan
        pipeline = make_preprocessor(self.schema).fit(train)
        verify_fitted_training_state(pipeline, train)
        before = joblib.hash(pipeline)
        holdout = self.X.iloc[4:].copy()
        holdout['AMT_ANNUITY'] = 1e12
        holdout['OCCUPATION_TYPE'] = 'UNSEEN_IN_TRAINING'
        finite_matrix(pipeline.transform(holdout))
        self.assertEqual(before, joblib.hash(pipeline))
        encoder = pipeline.named_steps['columns'].named_transformers_['categorical'].named_steps['encoder']
        self.assertFalse(any('UNSEEN_IN_TRAINING' in categories for categories in encoder.categories_))
        self.assertNotEqual(pipeline.named_steps['columns'].named_transformers_['numeric'].named_steps['imputer'].statistics_[2], 1e12)
        self.assertFalse(hasattr(clone(pipeline).named_steps['columns'], 'transformers_'))

    def test_optional_missing_even_when_complete_at_fit(self):
        pipeline = make_preprocessor(self.schema).fit(self.X)
        probe = self.X.iloc[:1].drop(columns=['OWN_CAR_AGE', 'FLAG_EMAIL']).copy()
        probe['OCCUPATION_TYPE'] = 'UNSEEN_IN_TRAINING'
        matrix = pipeline.transform(probe)
        finite_matrix(matrix)
        values = matrix.toarray() if sparse.issparse(matrix) else matrix
        names = pipeline.get_feature_names_out().tolist()
        for column in ['OWN_CAR_AGE', 'FLAG_EMAIL']:
            self.assertEqual(values[0, names.index('missing__missingindicator_' + column)], 1)
        category_positions = [i for i, name in enumerate(names) if name.startswith('categorical__OCCUPATION_TYPE_')]
        self.assertTrue(np.all(values[:, category_positions] == 0))

    def test_all_empty_training_optional_feature_kept(self):
        train = self.X.copy()
        train['OWN_CAR_AGE'] = np.nan
        pipeline = make_preprocessor(self.schema).fit(train)
        matrix = pipeline.transform(self.X)
        finite_matrix(matrix)
        self.assertIn('numeric__OWN_CAR_AGE', pipeline.get_feature_names_out())

    def test_invalid_and_forbidden_inputs_rejected(self):
        transformer = ApplicationFeatures(self.schema)
        for forbidden in ['TARGET', 'SK_ID_CURR', 'UNEXPECTED']:
            with self.assertRaises(ValueError):
                transformer.transform(self.X.assign(**{forbidden: 1}))
        with self.assertRaises(ValueError):
            transformer.transform(self.X.drop(columns=['AMT_CREDIT']))
        with self.assertRaises(ValueError):
            transformer.transform(self.X.assign(AMT_CREDIT=np.inf))
        with self.assertRaises(ValueError):
            transformer.transform(self.X.assign(FLAG_EMAIL=2))

    def test_unknown_codes_preserved_not_decoded(self):
        raw = self.X.copy()
        raw['ORGANIZATION_TYPE'] = 'XNA'
        result = ApplicationFeatures(self.schema).transform(raw)
        self.assertTrue(result['ORGANIZATION_TYPE'].eq('XNA').all())

    def test_split_reproducibility_coverage_and_overlap_detection(self):
        frame = pd.DataFrame({'SK_ID_CURR': np.arange(1000), 'TARGET': [0, 1] * 500})
        first = split_indices(frame)
        second = split_indices(frame)
        self.assertEqual([len(first[n]) for n in first], [700, 150, 150])
        for name in first:
            np.testing.assert_array_equal(first[name], second[name])
        corrupted = dict(first)
        corrupted['test'] = first['validation']
        with self.assertRaises(ValueError):
            verify_partitions(frame, corrupted)
        with self.assertRaises(ValueError):
            split_indices(frame.assign(SK_ID_CURR=1))


if __name__ == '__main__':
    unittest.main()
