"""Startup-only artifact loading and cached aggregate reports. No training imports."""

import csv
import importlib.metadata
import json

import joblib

from .preparation import feature_names, sha256
from .explanations import IndividualExplainer
from .quality_reports import load_modified_quality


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
        self.explainer = None
        self.model_error = 'MODEL_UNAVAILABLE'
        self.selection = None
        self.version = None
        self.limitations = None
        self.reports = {}

    def startup(self):
        config = self.settings.active_config
        if not config:
            self.model_error = 'ACTIVE_MODEL_CONFIGURATION_UNAVAILABLE'
            return
        # One selected bundle only. No fallback to another pipeline/version.
        try:
            for key in ['selection_path', 'metadata_path', 'schema_path', 'model_card_path']:
                if sha256(getattr(self.settings, key)) != config['sha256'][key]:
                    raise ValueError('Active bundle checksum mismatch.')
            if config['explanation'] != {'method': 'saabas_tree_path', 'reference': 'saved_training_weighted_tree_roots',
                                         'minimum_influence': .005, 'mapping': 'fitted_branches_to_original_fields'}:
                raise ValueError('Unsupported explanation configuration.')
        except (OSError, ValueError, KeyError, TypeError):
            self.model_error = 'ACTIVE_MODEL_CONFIGURATION_MISMATCH'
            return
        if config['version'] == 'cleaned_v1':
            self.startup_cleaned()
        else:
            self.startup_original()

    def startup_original(self):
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
        self.explainer = None
        if self.pipeline is not None:
            try:
                self.explainer = IndividualExplainer(self.pipeline, self.schema)
            except Exception:
                pass  # Explanation availability is independent; never log inputs.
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
        quality = self.reports.get('data_quality')
        if quality is not None:
            workflow = load_modified_quality(self.settings.reports_dir / 'modified_dataset' / 'cleaning_v1' / self.settings.cleaning_run_id,
                                             self.selection['raw_sha256'])
            # Additive only: preserve every original envelope/stage_2/stage_3 field.
            self.reports['data_quality'] = {**quality, 'data': {**quality['data'], 'modified_workflow': workflow}}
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

    def startup_cleaned(self):
        try:
            self.selection = read_json(self.settings.selection_path)
            selection = self.selection
            self.version = f'random_forest-cleaned_v1-{selection["artifact_sha256"][:12]}'
            card = self.settings.model_card_path.read_text()
            self.limitations = [paragraph.strip() for paragraph in card.split('## Limitations and permitted next steps\n', 1)[1].split('\n\n') if paragraph.strip()]
            metadata = read_json(self.settings.metadata_path)
            if (selection['version'] != 'cleaned_v1' or selection['model'] != 'random_forest' or selection['threshold'] != .5
                    or sha256(self.settings.metadata_path) != selection['training_metadata_sha256']
                    or sha256(self.settings.schema_path) != selection['schema_sha256']
                    or feature_names(self.schema) != selection['features']
                    or self.settings.active_config['sha256']['model_path'] != selection['artifact_sha256']):
                raise ValueError('Active selection mismatch.')
            for name in ['numpy', 'pandas', 'scikit-learn', 'scipy', 'joblib']:
                if importlib.metadata.version(name) != metadata['versions'][name]:
                    raise ValueError('Model environment changed.')
            # Versioned preprocessing source is part of the frozen model contract.
            from .api_settings import ROOT
            for name, expected in selection['code_sha256'].items():
                if sha256(ROOT / name) != expected:
                    raise ValueError('Frozen preprocessing/training source changed.')
            if sha256(self.settings.model_path) != selection['artifact_sha256']:
                raise ValueError('Active model checksum mismatch.')
            pipeline = joblib.load(self.settings.model_path)
            preprocessing = pipeline.named_steps['preprocessing']
            if (pipeline.feature_names_in_.tolist() != selection['offline_input_columns']
                    or preprocessing.get_feature_names_out().tolist() != selection['transformed_features']
                    or joblib.hash(preprocessing) != selection['fitted_preprocessing_joblib_hash']):
                raise ValueError('Frozen preprocessing mismatch.')
            self.pipeline = pipeline
            self.model_error = None
            try:
                self.explainer = IndividualExplainer(pipeline, self.schema, self.settings.active_config['explanation']['minimum_influence'])
            except Exception:
                self.explainer = None
        except Exception:
            self.pipeline = None
            self.model_error = 'MODEL_ARTIFACT_UNAVAILABLE_OR_INCOMPATIBLE'
        self.load_cleaned_reports()

    def checked_report(self, filename):
        path = self.settings.reports_dir / filename
        if sha256(path) != self.settings.active_config['reports'][filename]:
            raise ValueError('Active report checksum mismatch.')
        return path

    def load_cleaned_reports(self):
        from copy import deepcopy
        from .api_settings import ROOT
        config = self.settings.active_config
        try:
            original_quality = read_json(self.settings.reports_dir / 'api/data_quality.json')
            original_dashboard = read_json(self.settings.reports_dir / 'api/dashboard.json')
            if (original_quality['raw_sha256'] != config['original_benchmark_sha256']
                    or original_dashboard['raw_sha256'] != config['original_benchmark_sha256']):
                raise ValueError('Original aggregate provenance changed.')
            directory = f'modified_dataset/cleaning_v1/{self.settings.cleaning_run_id}'
            cleaning_path = self.checked_report(directory + '/cleaning_report.json')
            self.checked_report(directory + '/missing_values.csv')
            cleaning = read_json(cleaning_path)
            workflow = load_modified_quality(cleaning_path.parent, config['original_benchmark_sha256'])
            if (workflow['status'] != 'available' or not self.selection
                    or cleaning['cleaned_sha256'] != self.selection['dataset']['sha256']):
                raise ValueError('Cleaning reports do not match active dataset.')
            context = 'Active cleaned_v1 model: modified data → cleaning → training-only preprocessing → saved Random Forest. Original-source statistics remain separately labelled historical benchmark evidence.'
            workflow['benchmark_context'] = context
            original_quality = deepcopy(original_quality)
            original_quality['data']['modified_workflow'] = workflow
            original_quality['data']['active_workflow'] = context
            self.reports['data_quality'] = original_quality
            populations = {}
            for key, rows, counts, missing, affected, description in [
                ('modified_raw', cleaning['raw_rows'], cleaning['target_counts_raw'], cleaning['missing_totals']['raw_all_rows'], workflow['modified_before']['columns_with_missing_values'], 'Modified raw rows, including exact duplicate copies.'),
                ('cleaned', cleaning['cleaned_rows'], cleaning['target_counts_cleaned'], cleaning['missing_totals']['cleaned'], workflow['cleaned']['columns_with_missing_values'], 'Cleaned unique applications before training-only imputation.')]:
                if sum(counts.values()) != rows:
                    raise ValueError('Target-distribution denominator mismatch.')
                populations[key] = {'population': description, 'rows': rows, 'original_columns': cleaning['input_columns'],
                    'employment_indicators': 1 if key == 'cleaned' else 0,
                    'missing_cells': missing, 'columns_with_missing_values': affected,
                    'target_distribution': [{'target_value': int(label), 'count': count, 'percentage': count / rows * 100} for label, count in sorted(counts.items())]}
            dashboard = deepcopy(original_dashboard)
            dashboard['data']['dataset_versions'] = populations
            dashboard['data']['active_model_version'] = self.version
            dashboard['data']['original_benchmark_note'] = 'Legacy statistics below describe the original source only; dataset_versions separates modified and cleaned populations.'
            dashboard['data']['disclosure'] = workflow['disclosure']
            self.reports['dashboard'] = dashboard
        except (OSError, ValueError, KeyError, TypeError):
            self.reports['data_quality'] = None
            self.reports['dashboard'] = None
        try:
            report = read_json(self.checked_report('cleaned_v1/final_test_metrics.json'))
            evaluation = read_json(self.checked_report('cleaned_v1/evaluation_metadata.json'))
            comparison = read_records(self.checked_report('cleaned_v1/model_comparison.csv'))
            if (not self.selection or report['artifact_sha256'] != self.selection['artifact_sha256']
                    or report['selection_sha256'] != sha256(self.settings.selection_path)
                    or report['dataset']['sha256'] != self.selection['dataset']['sha256']
                    or evaluation['selection_sha256'] != report['selection_sha256']
                    or report['threshold'] != .5 or report['fresh_independent_holdout']):
                raise ValueError('Active performance artifacts mismatch.')
            for row in comparison:
                expected = read_json(self.settings.metadata_path)['models'][row['model']]['validation_metrics_at_0_50']
                for key, value in expected.items():
                    if row[key] != value and not (isinstance(value, float) and abs(row[key] - value) < 1e-12):
                        raise ValueError('Validation metrics mismatch.')
            self.reports['performance'] = {'status': 'available', 'dataset_version': 'cleaned_v1', 'model_version': self.version,
                'validation': {'population': 'cleaned_v1 saved validation partition; training-only fitted preprocessing.', 'comparisons_at_0_5': comparison, 'threshold_comparison': []},
                'final_test': {'population': report['evaluation_label'] + ' Not a fresh independent holdout.',
                    'model': report['model'], 'threshold': report['threshold'], 'metrics': report['test'],
                    'corresponding_validation': report['corresponding_validation'],
                    'test_minus_validation': report['comparisons']['test_minus_cleaned_validation'],
                    'dummy_prior_reference': report['dummy_training_prior_reference']},
                'original_benchmark': report['original_test_benchmark'],
                'sources': ['cleaned_v1/model_comparison.csv', 'cleaned_v1/final_test_metrics.json'], 'calibration_established': False}
        except (OSError, ValueError, KeyError, TypeError):
            self.reports['performance'] = None
