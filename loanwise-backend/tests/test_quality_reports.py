"""Aggregate integration uses saved artifacts, with honest missing/corrupt states."""
from dataclasses import replace
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from loanwise.api import create_app
from loanwise.api_settings import ROOT, Settings
from loanwise.quality_reports import load_modified_quality

class QualityReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = Settings(active_config_path=ROOT / 'config/original_model.json')
        cls.directory = ROOT/'reports/modified_dataset/cleaning_v1'/cls.settings.cleaning_run_id
        cls.report = json.loads((cls.directory/'cleaning_report.json').read_text())
        cls.original = json.loads((ROOT/'reports/api/data_quality.json').read_text())
        cls.sha = cls.original['raw_sha256']

    def test_saved_counts_and_every_column_are_used(self):
        data = load_modified_quality(self.directory,self.sha)
        self.assertEqual(data['status'],'available')
        self.assertEqual(data['modified_before']['rows'],self.report['raw_rows'])
        self.assertEqual(data['cleaned']['unique_applications'],self.report['cleaned_rows'])
        self.assertEqual([data['modified_before']['columns_with_missing_values'],data['cleaned']['columns_with_missing_values']],[69,72])
        self.assertEqual([data['cleaning'][key] for key in ['duplicate_rows_removed','conflicting_applicant_records','category_labels_corrected','formatted_numerical_values_parsed','invalid_negative_values_to_missing','documented_extreme_values_to_missing','employment_placeholders_handled']], [1000,0,2000,2000,600,400,55374])
        for row in data['missing_values']:
            self.assertEqual(row['cleaned_missing_count'],self.report['missing_cleaned'][row['column']])
            if row['present_in_raw']:
                self.assertEqual(row['raw_missing_count'],self.report['missing_raw'][row['column']])
            else:
                self.assertIsNone(row['raw_missing_count'])
        self.assertEqual(data['cleaned']['total_columns'],123)

    def test_api_addition_preserves_legacy_contract_and_cached_reads(self):
        with TestClient(create_app(Settings(active_config_path=ROOT / 'config/original_model.json')),client=('127.0.0.1',50000)) as client:
            with patch('loanwise.api_runtime.load_modified_quality',side_effect=AssertionError('Must cache at startup')):
                response=client.get('/data-quality')
                self.assertEqual(response.status_code,200)
                actual=response.json()
                extension=actual['data'].pop('modified_workflow')
                self.assertEqual(extension['status'],'available')
                self.assertEqual(actual,self.original)
                self.assertEqual(client.get('/dashboard').json(),json.loads((ROOT/'reports/api/dashboard.json').read_text()))
                self.assertEqual(client.get('/data-quality').status_code,200)

    def test_missing_run_is_honest_and_preserves_original_api(self):
        with TestClient(create_app(replace(self.settings,cleaning_run_id='missing')),client=('127.0.0.1',50000)) as client:
            actual=client.get('/data-quality').json()
            extension=actual['data'].pop('modified_workflow')
            self.assertEqual(extension['status'],'unavailable')
            self.assertNotIn('cleaning',extension)
            self.assertEqual(actual,self.original)

    def test_corrupt_artifacts_and_wrong_benchmark_are_rejected(self):
        self.assertEqual(load_modified_quality(self.directory,'wrong')['status'],'unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/self.directory.name
            shutil.copytree(self.directory,directory)
            path=directory/'missing_values.csv'
            # Alter a saved percentage while leaving JSON counts intact.
            import csv
            with path.open(newline='') as stream:
                reader=csv.DictReader(stream); columns=reader.fieldnames; rows=list(reader)
            rows[0]['raw_missing_percentage']='1'
            with path.open('w',newline='') as stream:
                writer=csv.DictWriter(stream,fieldnames=columns);writer.writeheader();writer.writerows(rows)
            self.assertEqual(load_modified_quality(directory,self.sha)['status'],'unavailable')
            shutil.copy(self.directory/'missing_values.csv',path)
            report=json.loads((directory/'cleaning_report.json').read_text())
            report['missing_totals']['cleaned']+=1
            (directory/'cleaning_report.json').write_text(json.dumps(report))
            self.assertEqual(load_modified_quality(directory,self.sha)['status'],'unavailable')

    def test_correction_totals_come_from_artifact_not_replacements(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/self.directory.name
            shutil.copytree(self.directory,directory)
            report=json.loads((directory/'cleaning_report.json').read_text())
            report['changes']['documented_spelling_corrections']=7
            (directory/'cleaning_report.json').write_text(json.dumps(report))
            result=load_modified_quality(directory,self.sha)
            self.assertEqual(result['cleaning']['category_labels_corrected'],report['changes']['category_case_whitespace_corrections']+7)

    def test_unsafe_run_path_rejected(self):
        with self.assertRaises(ValueError):replace(self.settings,cleaning_run_id='../outside')
