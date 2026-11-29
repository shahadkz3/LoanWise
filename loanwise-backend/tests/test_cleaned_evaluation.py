"""Frozen reused-test evaluation, no-refit behavior and truthful undefined precision."""
import csv
from datetime import datetime
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loanwise.cleaned_evaluation import LABEL, freeze_selection, load_frozen_test, precision_text, main
from loanwise.final_evaluation import aggregate_metrics, verify_metrics_from_predictions
from loanwise.preparation import PROJECT_ROOT, SENTINEL_FLAG, sha256

class CleanedEvaluationTests(unittest.TestCase):
    def make_freeze_root(self,directory):
        root=Path(directory)
        metadata=json.loads((PROJECT_ROOT/'models/cleaned_v1/model_metadata.json').read_text())
        paths=list(metadata['code_sha256'])+['docs/feature_schema.json','models/cleaned_v1/model_metadata.json',metadata['models']['random_forest']['artifact']]
        for name in paths:
            target=root/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(PROJECT_ROOT/name,target)
        return root

    def test_freeze_requires_no_test_access_and_is_immutable(self):
        with tempfile.TemporaryDirectory() as directory:
            root=self.make_freeze_root(directory)
            selection,_,_=freeze_selection(root)
            path=root/'models/cleaned_v1/final_selection.json';digest=sha256(path)
            self.assertFalse((root/'data').exists())
            self.assertEqual(selection['threshold'],.5)
            self.assertEqual(selection['model_selection_reason'],'Highest cleaned_v1 validation average precision.')
            self.assertFalse(selection['fresh_independent_holdout'])
            self.assertEqual(freeze_selection(root)[0],selection)
            self.assertEqual(sha256(path),digest)
            altered={**selection,'threshold':.4};path.write_text(json.dumps(altered))
            bad_digest=sha256(path)
            with self.assertRaises(ValueError):freeze_selection(root)
            self.assertEqual(sha256(path),bad_digest)

    def test_tampered_model_rejected_before_any_data_access(self):
        with tempfile.TemporaryDirectory() as directory:
            root=self.make_freeze_root(directory)
            artifact=root/'models/cleaned_v1/random_forest.joblib'
            with artifact.open('ab') as stream:stream.write(b'tampered')
            with self.assertRaises(ValueError):freeze_selection(root)
            self.assertFalse((root/'models/cleaned_v1/final_selection.json').exists())

    def test_boundary_and_undefined_precision_are_reported_honestly(self):
        y=np.array([0,1,0,1]);scores=np.array([.5,.5,.2,.8])
        metrics=aggregate_metrics(y,scores)
        self.assertEqual([metrics[k] for k in ['tn','fp','fn','tp']],[1,1,0,2])
        verify_metrics_from_predictions(y,scores,metrics)
        dummy=aggregate_metrics(y,np.full(4,.1))
        self.assertEqual(dummy['precision'],0.)
        self.assertFalse(dummy['precision_defined'])
        self.assertEqual(precision_text(dummy),'Undefined (no review flags)')
        verify_metrics_from_predictions(y,np.full(4,.1),dummy)
        wrong={**metrics,'average_precision':metrics['average_precision']+.05}
        with self.assertRaises(AssertionError):verify_metrics_from_predictions(y,scores,wrong)

    def test_saved_metrics_freeze_comparison_and_documents(self):
        directory=PROJECT_ROOT/'reports/cleaned_v1'
        if not (directory/'final_test_metrics.json').exists():self.skipTest('Evaluation not yet run.')
        result=json.loads((directory/'final_test_metrics.json').read_text())
        selection_path=PROJECT_ROOT/'models/cleaned_v1/final_selection.json'
        selection=json.loads(selection_path.read_text())
        self.assertEqual(result['evaluation_label'],LABEL)
        self.assertFalse(result['fresh_independent_holdout'])
        self.assertLessEqual(datetime.fromisoformat(selection['frozen_at']),datetime.fromisoformat(result['evaluation_started_at']))
        self.assertEqual(result['selection_sha256'],sha256(selection_path))
        self.assertEqual(result['artifact_sha256'],sha256(PROJECT_ROOT/selection['artifact']))
        metrics=result['test'];self.assertEqual(sum(metrics[k] for k in ['tn','fp','fn','tp']),metrics['sample_count'])
        self.assertEqual(metrics['tp']+metrics['fp'],metrics['flagged_count'])
        original=json.loads((PROJECT_ROOT/'reports/final_test_metrics.json').read_text())
        self.assertEqual(result['original_test_benchmark']['metrics'],original['test'])
        self.assertNotEqual(result['dataset']['sha256'],original['raw_sha256'])
        self.assertTrue(all(result['verification'].values()))
        for name in ['final_test_evaluation.md']:
            report=(directory/name).read_text();self.assertIn(LABEL,report)
            self.assertIn('Undefined (no review flags)',report)
            self.assertIn('software convention',report)
        card=(PROJECT_ROOT/'models/cleaned_v1/model_card.md').read_text()
        self.assertIn(LABEL,card);self.assertIn('not been established as calibrated probabilities',card)

    def test_existing_results_cannot_be_silently_overwritten(self):
        if not (PROJECT_ROOT/'reports/cleaned_v1/final_test_metrics.json').exists():self.skipTest('Evaluation not yet run.')
        with self.assertRaises(FileExistsError):main()

    def test_test_loader_only_keeps_saved_members_and_preserved_flag(self):
        metadata=json.loads((PROJECT_ROOT/'models/cleaned_v1/model_metadata.json').read_text())
        features=metadata['offline_input_columns']
        demo=json.loads((PROJECT_ROOT/'loanwise-backend/examples/demonstration_input.json').read_text())
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'cleaned.csv'
            fields=['SK_ID_CURR','TARGET']+features
            with source.open('w',newline='') as stream:
                writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
                for identifier in range(1,7):
                    row={**demo,'SK_ID_CURR':identifier,'TARGET':identifier%2,SENTINEL_FLAG:0}
                    if identifier<=4:
                        for name in features:row[name]='EXCLUDED_TRAIN_VALIDATION_POISON'
                    elif identifier==6:
                        row['DAYS_EMPLOYED']='';row[SENTINEL_FLAG]=1
                    writer.writerow(row)
            references={}
            for name,ids in [('train',[1,2]),('validation',[3,4]),('test',[6,5])]:
                path=root/f'{name}.csv';pd.DataFrame({'SK_ID_CURR':ids}).to_csv(path,index=False)
                references[name]={'path':path.name,'sha256':sha256(path),'rows':2}
            selection={'dataset':{'path':source.name,'sha256':sha256(source),'rows':6,'columns':len(fields)},'split_membership':references,'offline_input_columns':features}
            X,y=load_frozen_test(root,selection)
            self.assertEqual(X[SENTINEL_FLAG].tolist(),[1,0])
            self.assertEqual(y.tolist(),[0,1])
            self.assertTrue(pd.isna(X.loc[0,'DAYS_EMPLOYED']))
            self.assertTrue(pd.api.types.is_numeric_dtype(X.AMT_CREDIT))
            self.assertEqual(X.columns.tolist(),features)
            (root/'test.csv').write_text('SK_ID_CURR\n1\n2\n')
            with self.assertRaises(ValueError):load_frozen_test(root,selection)
