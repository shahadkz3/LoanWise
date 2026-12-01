"""Regression checks for the model-free public showcase; no real applicant inputs."""
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest
import runtime


class PublicShowcaseTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.assets = Path(self.directory.name)
        for source in runtime.ASSETS.iterdir():
            if source.is_file() and source.suffix != '.joblib':
                shutil.copy2(source, self.assets/source.name)
        self.patcher = patch.object(runtime, 'ASSETS', self.assets)
        self.patcher.start()
        st.cache_resource.clear()

    def tearDown(self):
        st.cache_resource.clear()
        self.patcher.stop()
        self.directory.cleanup()

    def test_public_reports_verify_without_model_but_inference_stays_strict(self):
        runtime.verify_files(include_model=False)
        with self.assertRaises(FileNotFoundError):
            runtime.load_bundle()
        (self.assets/'cleaning.json').write_text('{}')
        with self.assertRaises(ValueError):
            runtime.verify_files(include_model=False)

    def test_all_pages_and_demo_form_without_prediction(self):
        app = AppTest.from_file(str(Path(__file__).with_name('app.py')), default_timeout=45).run()
        for page in list(app.radio[0].options):
            app.radio[0].set_value(page).run()
            self.assertFalse(app.exception, page)
        app.radio[0].set_value('Applicant Assessment').run()
        self.assertTrue(any('Predictions unavailable' in item.value for item in app.warning))
        for demo in ('Load primary synthetic example', 'Load alternative synthetic example'):
            next(button for button in app.button if button.label == demo).click().run()
            for _ in range(2):
                next(button for button in app.button if button.label == 'Continue').click().run()
                self.assertFalse(app.exception)
            submit = next(button for button in app.button if button.label == 'Predictions unavailable')
            self.assertTrue(submit.disabled)
            self.assertNotIn('assessment_result', app.session_state)
            self.assertFalse(any('Repayment difficulties predicted:' in item.value for item in app.markdown))

    def test_stale_result_is_removed_when_model_is_unavailable(self):
        app = AppTest.from_file(str(Path(__file__).with_name('app.py')), default_timeout=45).run()
        app.session_state['assessment_result'] = {'classification': 'Yes', 'explanation': {'status':'available'}}
        app.radio[0].set_value('Applicant Assessment').run()
        self.assertFalse(app.exception)
        self.assertNotIn('assessment_result', app.session_state)


if __name__ == '__main__':
    unittest.main()
