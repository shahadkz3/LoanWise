"""Cleaning rules tested on controlled records; no original/audit value restoration."""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loanwise.modified_cleaning import (CleaningError, FLAG, category_maps, clean_record, clean_file, load_rules, normalize_cleaned_for_training, sha256)
from loanwise.preparation import ApplicationFeatures

class ModifiedCleaningTests(unittest.TestCase):
    def setUp(self):
        self.rules=load_rules();self.maps=category_maps(self.rules)
        self.corrections={k.casefold():v for k,v in self.rules['income_spelling_corrections'].items()}
        self.base={'SK_ID_CURR':'101','TARGET':'1','NAME_CONTRACT_TYPE':'Cash loans','NAME_INCOME_TYPE':'Working',
                   'AMT_CREDIT':'450000.0','AMT_INCOME_TOTAL':'100000.0','OWN_CAR_AGE':'0.0','DAYS_EMPLOYED':'-1000.0',
                   'DAYS_BIRTH':'-16000','DAYS_REGISTRATION':'0.0'}
    def clean(self,values,flag=False):
        return clean_record({**self.base,**values},self.maps,self.corrections,flag)
    def write(self,path,rows):
        with path.open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)

    def test_canonical_case_whitespace_and_only_explicit_spelling_dictionary(self):
        row,counts,_=self.clean({'NAME_CONTRACT_TYPE':'  CASH LOANS  ','NAME_INCOME_TYPE':'  Workng  '})
        self.assertEqual(row['NAME_CONTRACT_TYPE'],'Cash loans');self.assertEqual(row['NAME_INCOME_TYPE'],'Working')
        self.assertEqual(counts['category_case_whitespace_corrections'],1);self.assertEqual(counts['documented_spelling_corrections'],1)
        for wrong,right in self.rules['income_spelling_corrections'].items():self.assertEqual(self.clean({'NAME_INCOME_TYPE':wrong})[0]['NAME_INCOME_TYPE'],right)
        row,_,issues=self.clean({'NAME_INCOME_TYPE':'Unknown new occupation'})
        self.assertEqual(row['NAME_INCOME_TYPE'],'Unknown new occupation');self.assertTrue(issues)
        row,_,_=self.clean({'ORGANIZATION_TYPE':' xna '})
        self.assertEqual(row['ORGANIZATION_TYPE'],'XNA')
        self.assertEqual(self.clean({'NAME_INCOME_TYPE':'   '})[0]['NAME_INCOME_TYPE'],'')

    def test_documented_numeric_formats_and_no_invented_unit_conversion(self):
        row,counts,_=self.clean({'AMT_CREDIT':'1,234,567.5','AMT_INCOME_TOTAL':'0.0 units'})
        self.assertEqual(row['AMT_CREDIT'],'1234567.5');self.assertEqual(row['AMT_INCOME_TOTAL'],'0.0')
        self.assertEqual(counts['credit_thousands_separators_parsed'],1);self.assertEqual(counts['income_units_suffixes_parsed'],1)
        for column,text in [('AMT_CREDIT','12,34.0'),('AMT_INCOME_TOTAL','100 dollars'),('AMT_INCOME_TOTAL','NaN')]:
            with self.subTest(column=column,text=text),self.assertRaises(CleaningError):self.clean({column:text})

    def test_confirmed_invalids_and_exact_injection_extremes_become_missing(self):
        row,counts,_=self.clean({'AMT_CREDIT':'-1','OWN_CAR_AGE':'-2'})
        self.assertEqual(row['AMT_CREDIT'],'');self.assertEqual(row['OWN_CAR_AGE'],'')
        self.assertEqual(counts['negative_credit_to_missing'],1);self.assertEqual(counts['negative_car_age_to_missing'],1)
        row,counts,_=self.clean({'OWN_CAR_AGE':'999.0','AMT_INCOME_TOTAL':'1e12'})
        self.assertEqual(row['OWN_CAR_AGE'],'');self.assertEqual(row['AMT_INCOME_TOTAL'],'')
        self.assertEqual(counts['injected_car_age_999_to_missing'],1);self.assertEqual(counts['injected_income_trillion_to_missing'],1)
        row,_,_=self.clean({'OWN_CAR_AGE':'998','AMT_INCOME_TOTAL':'999999999999.0'})
        self.assertEqual(row['OWN_CAR_AGE'],'998');self.assertEqual(row['AMT_INCOME_TOTAL'],'999999999999.0')

    def test_zeros_negative_relative_days_and_missingness_preserved(self):
        values={'AMT_CREDIT':'-0.0','AMT_INCOME_TOTAL':'0','OWN_CAR_AGE':'0.0','DAYS_EMPLOYED':'-125','DAYS_BIRTH':'-16000','DAYS_REGISTRATION':'0.0'}
        row,_,_=self.clean(values)
        for name,value in values.items():self.assertEqual(row[name],value)
        row,_,_=self.clean({'AMT_INCOME_TOTAL':'','OWN_CAR_AGE':'','NAME_INCOME_TYPE':''})
        self.assertEqual(row['AMT_INCOME_TOTAL'],'');self.assertEqual(row['NAME_INCOME_TYPE'],'')

    def test_sentinel_indicator_survives_repeat_cleaning_without_reconversion(self):
        first,counts,_=self.clean({'DAYS_EMPLOYED':'365243.0'})
        self.assertEqual(first['DAYS_EMPLOYED'],'');self.assertEqual(first[FLAG],'1')
        self.assertEqual(counts['employment_sentinel_to_missing'],1)
        second,counts,_=clean_record(first,self.maps,self.corrections,True)
        self.assertEqual(first,second);self.assertFalse(counts)
        for days,flag in [('-100','1'),('365243','0'),('','invalid')]:
            with self.assertRaises(CleaningError):self.clean({'DAYS_EMPLOYED':days,FLAG:flag},True)
        self.assertEqual(self.clean({'DAYS_EMPLOYED':''})[0][FLAG],'0')

    def test_exact_dedup_precedes_cleaning_and_preserves_per_id_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'raw.csv';out=Path(tmp)/'out.csv';again=Path(tmp)/'again.csv'
            self.write(source,[self.base,{**self.base,'SK_ID_CURR':'102','TARGET':'0'},self.base])
            result=clean_file(source,out)
            self.assertEqual(result['exact_duplicate_rows_removed'],1);self.assertEqual(result['unique_applicants'],2)
            self.assertEqual(result['target_counts_cleaned'],{'1':1,'0':1})
            repeat=clean_file(out,again)
            self.assertEqual(sha256(out),sha256(again));self.assertFalse(repeat['changes'])
            self.assertEqual(result['retained_id_target_sha256'],repeat['retained_id_target_sha256'])

    def test_conflicting_id_records_never_silently_discarded_even_if_normalisation_matches(self):
        for different in [{'TARGET':'0'},{'NAME_CONTRACT_TYPE':' CASH LOANS '}]:
            with tempfile.TemporaryDirectory() as tmp:
                source=Path(tmp)/'raw.csv';out=Path(tmp)/'out.csv';self.write(source,[self.base,{**self.base,**different}])
                with self.assertRaises(CleaningError) as caught:clean_file(source,out)
                self.assertEqual(caught.exception.code,'CONFLICTING_APPLICANT_IDS');self.assertFalse(out.exists())
                self.assertNotIn('101',str(caught.exception))

    def test_source_and_existing_destination_are_never_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'raw.csv';out=Path(tmp)/'out.csv';self.write(source,[self.base]);out.write_text('existing')
            before=sha256(source)
            with self.assertRaises(CleaningError):clean_file(source,source)
            with self.assertRaises(CleaningError):clean_file(source,out)
            self.assertEqual(out.read_text(),'existing');self.assertEqual(sha256(source),before)

    def test_indicator_aware_handoff_does_not_reset_flag_or_impute(self):
        schema=json.loads((Path(__file__).resolve().parents[2]/'docs/feature_schema.json').read_text())
        names=[f['original_column'] for f in schema['features']]
        raw=pd.DataFrame([{name:np.nan for name in names}],dtype=object)
        raw.loc[0,'NAME_CONTRACT_TYPE']='Cash loans';raw.loc[0,'AMT_CREDIT']=0;raw.loc[0,'AMT_INCOME_TOTAL']=100000;raw.loc[0,'DAYS_EMPLOYED']=365243
        expected=ApplicationFeatures(schema).transform(raw)
        cleaned=raw.copy();cleaned['DAYS_EMPLOYED']=np.nan;cleaned[FLAG]=1
        actual=normalize_cleaned_for_training(cleaned,schema)
        pd.testing.assert_frame_equal(expected,actual)
        self.assertEqual(actual[FLAG].iloc[0],1);self.assertTrue(pd.isna(actual['DAYS_EMPLOYED'].iloc[0]))
        cleaned['AMT_INCOME_TOTAL']=np.nan
        actual=normalize_cleaned_for_training(cleaned,schema)
        self.assertTrue(pd.isna(actual['AMT_INCOME_TOTAL'].iloc[0]))
        self.assertTrue(next(f for f in schema['features'] if f['original_column']=='AMT_INCOME_TOTAL')['required'])
        with self.assertRaises(CleaningError):normalize_cleaned_for_training(cleaned.assign(TARGET=1),schema)
        with self.assertRaises(CleaningError):normalize_cleaned_for_training(cleaned.assign(DAYS_EMPLOYED=-100),schema)

if __name__=='__main__':unittest.main()
