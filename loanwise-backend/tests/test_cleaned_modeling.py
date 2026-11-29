"""Cleaned-model handoff/leakage regressions use synthetic records, never test features."""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest
import joblib
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loanwise.cleaned_modeling import (CleanedApplicationFeatures, audit_membership,
    make_cleaned_preprocessor, read_selected_features)
from loanwise.modeling import estimators, positive_scores
from loanwise.preparation import (PROJECT_ROOT, SENTINEL_FLAG, feature_names, finite_matrix,
    load_schema, sha256, verify_fitted_training_state)

class CleanedModelingTests(unittest.TestCase):
    def setUp(self):
        self.schema=load_schema();self.names=feature_names(self.schema)
        self.demo=json.loads((PROJECT_ROOT/'loanwise-backend/examples/demonstration_input.json').read_text())
        self.form=pd.DataFrame([self.demo]*8).reindex(columns=self.names)
        self.cleaned=self.form.copy()
        self.cleaned['AMT_CREDIT']=[0.,100.,200.,300.,400.,500.,600.,np.nan]
        self.cleaned['AMT_INCOME_TOTAL']=[np.nan,100.,200.,300.,400.,500.,600.,700.]
        self.cleaned['DAYS_EMPLOYED']=[np.nan,np.nan,-200.,-100.,0.,-30.,-40.,-50.]
        self.cleaned[SENTINEL_FLAG]=[1.,0.,0.,0.,0.,0.,0.,0.]

    def test_preserved_indicator_zeros_and_negative_days_without_mutation(self):
        before=self.cleaned.copy(deep=True)
        normalized=CleanedApplicationFeatures(self.schema).fit_transform(self.cleaned)
        pd.testing.assert_frame_equal(before,self.cleaned)
        np.testing.assert_array_equal(normalized[SENTINEL_FLAG],self.cleaned[SENTINEL_FLAG])
        self.assertEqual(normalized.at[0,'AMT_CREDIT'],0.)
        self.assertEqual(normalized.at[2,'DAYS_EMPLOYED'],-200.)
        self.assertTrue(pd.isna(normalized.at[0,'AMT_INCOME_TOTAL']))
        self.assertTrue(pd.isna(normalized.at[0,'DAYS_EMPLOYED']))

    def test_missing_indicator_at_fit_and_conflicting_stored_flags_rejected(self):
        with self.assertRaises(ValueError):CleanedApplicationFeatures(self.schema).fit(self.form)
        for value in [-20.,365243.]:
            invalid=self.cleaned.copy();invalid.at[0,'DAYS_EMPLOYED']=value
            with self.assertRaises(ValueError):CleanedApplicationFeatures(self.schema).fit(invalid)
        invalid=self.cleaned.copy();invalid.at[0,SENTINEL_FLAG]=np.nan
        with self.assertRaises(ValueError):CleanedApplicationFeatures(self.schema).fit(invalid)
        for prohibited in ['TARGET','SK_ID_CURR']:
            with self.assertRaises(ValueError):CleanedApplicationFeatures(self.schema).fit(self.cleaned.assign(**{prohibited:0}))

    def test_training_only_statistics_unseen_missing_and_one_indicator(self):
        pipeline=make_cleaned_preprocessor(self.schema)
        finite_matrix(pipeline.fit_transform(self.cleaned))
        verify_fitted_training_state(pipeline,self.cleaned)
        state=joblib.hash(pipeline)
        probe=self.cleaned.copy();probe['AMT_CREDIT']=1e9
        probe['OCCUPATION_TYPE']='UNSEEN_FIXTURE';probe['OWN_CAR_AGE']=np.nan
        finite_matrix(pipeline.transform(probe))
        self.assertEqual(state,joblib.hash(pipeline))
        output=pipeline.get_feature_names_out().tolist()
        self.assertEqual(output.count('sentinel__'+SENTINEL_FLAG),1)
        self.assertFalse(any('TARGET' in value or 'SK_ID_CURR' in value for value in output))
        column=pipeline.transform(self.cleaned)[:,output.index('sentinel__'+SENTINEL_FLAG)]
        np.testing.assert_array_equal(column.toarray().ravel() if hasattr(column,'toarray') else column.ravel(),self.cleaned[SENTINEL_FLAG])

    def test_form_twenty_fields_and_cleaned_handoff_are_equivalent(self):
        normalizer=CleanedApplicationFeatures(self.schema).fit(self.cleaned)
        for value,flag in [(365243.,1.),(-100.,0.),(np.nan,0.)]:
            form=self.form.iloc[:1].drop(columns=['OWN_CAR_AGE']).copy();form['DAYS_EMPLOYED']=value
            online=normalizer.transform(form)
            offline=form.reindex(columns=self.names);offline[SENTINEL_FLAG]=flag
            if flag:offline['DAYS_EMPLOYED']=np.nan
            pd.testing.assert_frame_equal(online,normalizer.transform(offline))

    def test_settings_identical_to_original_benchmark(self):
        metadata=json.loads((PROJECT_ROOT/'models/model_metadata.json').read_text())
        for name,model in estimators().items():self.assertEqual(model.get_params(deep=False),metadata['models'][name]['parameters'])

    def test_identity_labels_complete_membership_and_no_overlap(self):
        identity=pd.DataFrame({'SK_ID_CURR':[1,2,3,4,5,6],'TARGET':[0,1,0,1,0,1]})
        membership={'train':pd.Series([1,2]),'validation':pd.Series([3,4]),'test':pd.Series([5,6])}
        self.assertTrue(audit_membership(identity,identity,membership)['all_target_labels_unchanged_per_applicant'])
        swapped=identity.copy();swapped['TARGET']=[1,0,0,1,0,1]
        with self.assertRaises(ValueError):audit_membership(swapped,identity,membership)
        for values in [[2,6],[5],[5,5]]:
            with self.assertRaises(ValueError):audit_membership(identity,identity,{**membership,'test':pd.Series(values)})
        with self.assertRaises(ValueError):audit_membership(pd.concat([identity,identity.iloc[:1]]),identity,membership)

    def test_loader_excludes_poisoned_test_features_before_type_inference(self):
        columns=['SK_ID_CURR','TARGET']+self.names+[SENTINEL_FLAG]+[f'UNUSED_{i}' for i in range(100)]
        self.assertEqual(len(columns),123)
        membership={'train':pd.Series([1,2]),'validation':pd.Series([3,4]),'test':pd.Series([5,6])}
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'fixture.csv'
            with path.open('w',newline='') as stream:
                writer=csv.DictWriter(stream,fieldnames=columns);writer.writeheader()
                for i in range(1,7):
                    row={**self.demo,'SK_ID_CURR':i,'TARGET':i%2,SENTINEL_FLAG:0}
                    if i>=5:
                        for name in self.names+[SENTINEL_FLAG]:row[name]='POISON_TEST_VALUE_NEVER_PARSED'
                    writer.writerow(row)
            data=read_selected_features(path,self.names,membership)
        self.assertEqual(set(data),{'train','validation'})
        for frame,_ in data.values():
            self.assertEqual(frame.columns.tolist(),self.names+[SENTINEL_FLAG])
            self.assertTrue(pd.api.types.is_numeric_dtype(frame.AMT_CREDIT))
            finite_matrix(make_cleaned_preprocessor(self.schema).fit_transform(frame))

    def test_saved_run_metadata_hashes_and_form_predictions(self):
        path=PROJECT_ROOT/'models/cleaned_v1/model_metadata.json'
        if not path.exists():self.skipTest('Versioned training has not completed yet.')
        metadata=json.loads(path.read_text())
        self.assertFalse(metadata['test_evaluated_in_this_run'])
        self.assertFalse(metadata['threshold_search']);self.assertEqual(metadata['threshold'],.5)
        for name,entry in metadata['models'].items():
            artifact=PROJECT_ROOT/entry['artifact']
            self.assertEqual(sha256(artifact),entry['artifact_sha256'])
            self.assertEqual(entry['parameters'],estimators()[name].get_params(deep=False))
            pipeline=joblib.load(artifact)
            values=positive_scores(pipeline,self.form.iloc[:2])
            self.assertEqual(len(values),2)
            self.assertTrue(all(entry['verification'].values()))
            self.assertEqual(entry['validation_metrics_at_0_50']['validation_rows'],46127)
            self.assertEqual(entry['transformed_dimensions'],len(entry['transformed_features']))
