"""Startup-only artifact loading and cached aggregate reports. No training imports."""

import csv
import importlib.metadata
import json

import joblib

from .preparation import feature_names, sha256


def read_json(path):
    return json.loads(path.read_text())


def read_records(path):
    # Read small aggregate CSVs only; infer JSON scalar types without pandas warnings.
    with path.open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    def scalar(value):
        if value in {'True', 'False'}:
            return value == 'True'
        try:
            return int(value)
        except ValueError:
            try:
                return float(value)
            except ValueError:
                return value
    return [{key: scalar(value) for key, value in row.items()} for row in rows]


class Runtime:
    def __init__(self, settings, schema):
        self.settings = settings
        self.schema = schema
        self.pipeline = None
        self.model_error = 'MODEL_UNAVAILABLE'
        self.selection = None
        self.version = None
        self.limitations = None
        self.reports = {}

    def startup(self):
        try:
            self.selection = read_json(self.settings.selection_path)
            self.version = (f'{self.selection["model"]}-{self.selection["selection_version"]}-'
                            f'{self.selection["artifact_sha256"][:12]}')
            card = self.settings.model_card_path.read_text()
            section = card.split('## Limitations and geographic/time transfer\n', 1)[1].split('\n## ', 1)[0]
            self.limitations = [line[2:] for line in section.splitlines() if line.startswith('- ')]
        except (OSError, ValueError, KeyError, IndexError):
            self.model_error = 'MODEL_CONFIGURATION_UNAVAILABLE'
        try:
            selection = self.selection
            if not selection or not self.schema or not self.limitations:
                raise ValueError('Required model documentation unavailable.')
            if selection['model'] != 'random_forest' or selection['threshold'] != .5:
                raise ValueError('Only the frozen Random Forest at 0.5 is supported.')
            if sha256(self.settings.schema_path) != selection['schema_sha256']:
                raise ValueError('Schema checksum mismatch.')
            if feature_names(self.schema) != selection['features']:
                raise ValueError('Feature contract mismatch.')
            metadata = read_json(self.settings.metadata_path)
            if sha256(self.settings.metadata_path) != selection['stage4_metadata_sha256']:
                raise ValueError('Training metadata mismatch.')
            for name in ['numpy', 'pandas', 'scikit-learn', 'scipy', 'joblib']:
                if importlib.metadata.version(name) != metadata['versions'][name]:
                    raise ValueError('Model environment version mismatch.')
            if sha256(self.settings.model_path) != selection['artifact_sha256']:
                raise ValueError('Model artifact checksum mismatch.')
            # Exactly one deserialization per application lifespan, never per request.
            pipeline = joblib.load(self.settings.model_path)
            if pipeline.feature_names_in_.tolist() != selection['features']:
                raise ValueError('Pipeline input contract mismatch.')
            if joblib.hash(pipeline.named_steps['preprocessing']) != selection['fitted_preprocessing_joblib_hash']:
                raise ValueError('Preprocessing differs from frozen state.')
            self.pipeline = pipeline
            self.model_error = None
        except Exception:
            # Public errors are stable codes, never internal paths or deserialization details.
            self.pipeline = None
            if self.model_error != 'MODEL_CONFIGURATION_UNAVAILABLE':
                self.model_error = 'MODEL_ARTIFACT_UNAVAILABLE_OR_INCOMPATIBLE'
        self.load_reports()

    def load_reports(self):
        for name in ['dashboard', 'data_quality']:
            try:
                path = self.settings.reports_dir / 'api' / f'{name}.json'
                envelope = read_json(path)
                data = envelope['data']
                if not self.selection or envelope['raw_sha256'] != self.selection['raw_sha256']:
                    raise ValueError('Aggregate source provenance mismatch.')
                if name == 'data_quality' and envelope['schema_sha256'] != self.selection['schema_sha256']:
                    raise ValueError('Aggregate schema mismatch.')
                if envelope['kind'] != name or not isinstance(data, dict):
                    raise ValueError('Invalid aggregate envelope.')
                if name == 'dashboard' and (not data.get('statistics') or not data.get('target_distribution')):
                    raise ValueError('Incomplete dashboard aggregate.')
                if name == 'data_quality' and not {'stage_2', 'stage_3'}.issubset(data):
                    raise ValueError('Incomplete quality aggregate.')
                self.reports[name] = envelope
            except (OSError, ValueError, KeyError, TypeError):
                self.reports[name] = None
        try:
            report = read_json(self.settings.reports_dir / 'final_test_metrics.json')
            if (not self.selection or report['artifact_sha256'] != self.selection['artifact_sha256']
                    or report['schema_sha256'] != self.selection['schema_sha256']
                    or report['selection_sha256'] != sha256(self.settings.selection_path)):
                raise ValueError('Performance artifact mismatch.')
            comparison = read_records(self.settings.reports_dir / 'model_comparison.csv')
            thresholds = read_records(self.settings.reports_dir / 'threshold_comparison.csv')
            metadata = read_json(self.settings.metadata_path)
            if sha256(self.settings.metadata_path) != self.selection['stage4_metadata_sha256']:
                raise ValueError('Performance metadata changed.')
            for filename in ['model_comparison.csv', 'threshold_comparison.csv']:
                if sha256(self.settings.reports_dir / filename) != metadata['report_files_sha256'][f'reports/{filename}']:
                    raise ValueError('Validation artifact checksum mismatch.')
            if not comparison or not thresholds:
                raise ValueError('Empty validation artifacts.')
            self.reports['performance'] = {
                'status': 'available',
                'validation': {'population': 'Saved validation partition of application_train.csv; never training or final test results.',
                               'comparisons_at_0_5': comparison, 'threshold_comparison': thresholds},
                'final_test': {'population': 'Saved final test partition of application_train.csv; frozen Random Forest at 0.5.',
                               'model': report['model'], 'threshold': report['threshold'], 'metrics': report['test'],
                               'corresponding_validation': report['corresponding_validation'],
                               'test_minus_validation': report['test_minus_validation'],
                               'dummy_prior_reference': report['dummy_prior_reference']},
                'sources': ['model_comparison.csv', 'threshold_comparison.csv', 'final_test_metrics.json'],
                'calibration_established': False,
            }
        except (OSError, ValueError, KeyError, TypeError):
            self.reports['performance'] = None
