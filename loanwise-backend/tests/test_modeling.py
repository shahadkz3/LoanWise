"""Metric arithmetic, validation-only selection, and reserved-data isolation checks."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

from loanwise.modeling import load_training_validation, recommend, validation_metrics
from loanwise.preparation import feature_names, load_schema, sha256


class ModelingTests(unittest.TestCase):
    def test_metrics_and_flag_threshold_arithmetic(self):
        row = validation_metrics([0, 0, 1, 1], [.1, .6, .5, .2], .5)
        self.assertEqual([row[k] for k in ['tn', 'fp', 'fn', 'tp']], [1, 1, 1, 1])
        self.assertEqual(row['flagged_percentage'], 50)
        self.assertEqual(row['precision'], .5)
        self.assertEqual(row['recall'], .5)
        self.assertEqual(row['f1'], .5)
        self.assertAlmostEqual(row['average_precision'], (1 / 2 + 2 / 3) / 2)

    def test_prior_baseline_and_zero_flags_convention(self):
        row = validation_metrics([0, 0, 0, 1], [.25] * 4, .5)
        self.assertEqual(row['average_precision'], .25)
        self.assertEqual(row['roc_auc'], .5)
        self.assertEqual(row['flagged_count'], 0)
        self.assertFalse(row['precision_defined'])
        self.assertEqual(row['precision'], 0)
        self.assertEqual(row['fn'], 1)

    def test_recommendation_uses_ap_then_grid_f1(self):
        comparison = pd.DataFrame([
            {'model': 'dummy_prior', 'average_precision': .1, 'roc_auc': .5},
            {'model': 'logistic_regression', 'average_precision': .2, 'roc_auc': .8},
            {'model': 'random_forest', 'average_precision': .3, 'roc_auc': .7},
        ])
        thresholds = pd.DataFrame([
            {'model': 'random_forest', 'threshold': .2, 'f1': .4, 'flagged_percentage': 50},
            {'model': 'random_forest', 'threshold': .5, 'f1': .4, 'flagged_percentage': 25},
        ])
        model, threshold = recommend(comparison, thresholds)
        self.assertEqual(model, 'random_forest')
        self.assertEqual(threshold.threshold, .5)

    def test_loader_uses_saved_order_without_test_membership_or_labels(self):
        schema = load_schema()
        with tempfile.TemporaryDirectory(prefix='loanwise-training-test-') as temporary:
            root = Path(temporary)
            for name in ['docs', 'data/raw', 'data/processed']:
                (root / name).mkdir(parents=True, exist_ok=True)
            schema_path = root / 'docs/feature_schema.json'
            schema_path.write_text(json.dumps(schema))
            raw = pd.DataFrame({
                feature['original_column']: [1 if feature['preprocessing_group'] == 'numeric'
                    else feature['allowed_categories'][0]] * 80
                for feature in schema['features']
            })
            raw['SK_ID_CURR'] = np.arange(100, 180)
            raw['TARGET'] = ([0, 1] * 30) + ['RESERVED_LABEL_DO_NOT_USE'] * 20
            raw['AMT_CREDIT'] = raw['AMT_CREDIT'].astype(object)
            raw.loc[60:, 'AMT_CREDIT'] = 'RESERVED_FEATURE_DO_NOT_USE'
            source = root / 'data/raw/application_train.csv'
            raw.to_csv(source, index=False)
            paths = {}
            counts = {}
            for name, ids in [('train', list(range(139, 99, -1))),
                              ('validation', list(range(159, 139, -1)))]:
                filename = f'{name}_ids.csv'
                path = root / 'data/processed' / filename
                pd.DataFrame({'SK_ID_CURR': ids}).to_csv(path, index=False)
                paths[filename] = sha256(path)
                counts[name] = {'rows': len(ids), 'target_0': len(ids) // 2, 'target_1': len(ids) // 2}
            manifest = {'raw_sha256': sha256(source), 'schema_sha256': sha256(schema_path),
                        'features': feature_names(schema), 'files_sha256': paths, 'partitions': counts}
            (root / 'data/processed/preparation_manifest.json').write_text(json.dumps(manifest))
            # No test membership file exists. Reserved raw labels/features are invalid
            # intentionally; loading/typing them as training data would fail this check.
            data, _, _ = load_training_validation(root)
            X, y, ids = data['train']
            self.assertEqual(ids.iloc[0], 139)
            self.assertEqual(X.shape, (40, 20))
            self.assertEqual(set(y), {0, 1})
            self.assertEqual(X['AMT_CREDIT'].dtype.kind, 'i')
            self.assertNotIn('TARGET', X)
            self.assertNotIn('SK_ID_CURR', X)


if __name__ == '__main__':
    unittest.main()
