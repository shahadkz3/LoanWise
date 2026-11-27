"""Independent final-metric checks, including tied constant-prior scores."""

import os
from pathlib import Path
import sys
import unittest

os.environ.setdefault('MPLCONFIGDIR', '/private/tmp/loanwise-matplotlib')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from loanwise.final_evaluation import aggregate_metrics, verify_metrics_from_predictions


class FinalMetricTests(unittest.TestCase):
    def test_tied_prior_reference(self):
        y, scores = [0, 0, 0, 1], [.08] * 4
        metrics = aggregate_metrics(y, scores)
        verify_metrics_from_predictions(y, scores, metrics)
        self.assertEqual(metrics['average_precision'], .25)
        self.assertEqual(metrics['roc_auc'], .5)
        self.assertEqual(metrics['confusion_matrix']['FN'], 1)
        self.assertFalse(metrics['precision_defined'])

    def test_score_ties_and_threshold_boundary(self):
        y, scores = [0, 1, 0, 1, 0, 1], [.9, .9, .5, .5, .1, .1]
        metrics = aggregate_metrics(y, scores)
        verify_metrics_from_predictions(y, scores, metrics)
        self.assertEqual(metrics['flagged_count'], 4)
        self.assertEqual(metrics['confusion_matrix']['matrix'], [[1, 2], [1, 2]])

    def test_corrupted_saved_metric_detected(self):
        y, scores = [0, 1, 0, 1], [.1, .8, .2, .9]
        metrics = aggregate_metrics(y, scores)
        metrics['average_precision'] = .5
        with self.assertRaises(AssertionError):
            verify_metrics_from_predictions(y, scores, metrics)


if __name__ == '__main__':
    unittest.main()
