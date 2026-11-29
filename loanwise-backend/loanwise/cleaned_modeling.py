"""cleaned_v1 input boundary and membership auditing; no split creation or test scoring."""
import csv
import io
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from .modified_cleaning import normalize_cleaned_for_training
from .preparation import (ApplicationFeatures, PROJECT_ROOT, SENTINEL_FLAG, feature_names,
                          load_schema, make_preprocessor, sha256)

VERSION = 'cleaned_v1'
CLEANING_RUN = '20261129T092549_a909a8d5'


class CleanedApplicationFeatures(TransformerMixin, BaseEstimator):
    """Preserve stored offline indicator; accept unchanged original-field form inputs.

    Fit requires the cleaned derivative's stored indicator. Transform with indicator
    is the deterministic cleaned handoff (missing required fields allowed offline).
    Transform without it is the existing original-form normalization, once only.
    No fitted statistics or labels are used in this boundary.
    """
    def __init__(self, schema):
        self.schema = schema

    def fit(self, X, y=None):
        if SENTINEL_FLAG not in X.columns:
            raise ValueError('Cleaned training requires its preserved employment indicator.')
        normalize_cleaned_for_training(X, self.schema)
        self.feature_names_in_ = np.array(feature_names(self.schema)+[SENTINEL_FLAG],dtype=object)
        self.n_features_in_ = len(self.feature_names_in_)
        return self

    def transform(self, X):
        if not isinstance(X,pd.DataFrame):
            raise TypeError('Provide named input fields in a DataFrame.')
        if SENTINEL_FLAG in X.columns:
            return normalize_cleaned_for_training(X,self.schema)
        return ApplicationFeatures(self.schema).transform(X)

    def get_feature_names_out(self,input_features=None):
        return np.array(feature_names(self.schema)+[SENTINEL_FLAG],dtype=object)


def make_cleaned_preprocessor(schema):
    # Reuse unchanged numeric/categorical/missing-indicator ColumnTransformer.
    result=make_preprocessor(schema)
    result.set_params(application=CleanedApplicationFeatures(schema))
    return result


def audit_membership(cleaned_identity, original_identity, memberships):
    """Only ID/TARGET integrity; no feature access, fitting, or test outcome metrics."""
    for frame in [cleaned_identity,original_identity]:
        if list(frame.columns)!=['SK_ID_CURR','TARGET'] or frame.isna().any().any():
            raise ValueError('Integrity input must contain only complete IDs and labels.')
        if frame.SK_ID_CURR.duplicated().any() or not set(frame.TARGET.unique()) <= {0,1}:
            raise ValueError('Duplicate IDs or invalid labels.')
    original=original_identity.set_index('SK_ID_CURR').TARGET
    cleaned=cleaned_identity.set_index('SK_ID_CURR').TARGET
    if set(original.index)!=set(cleaned.index):
        raise ValueError('Cleaned applicants differ from the original benchmark.')
    if not np.array_equal(original.loc[cleaned.index].to_numpy(),cleaned.to_numpy()):
        raise ValueError('TARGET changed for at least one applicant.')
    seen=set()
    for name in ['train','validation','test']:
        ids=memberships[name]
        values=set(ids)
        if ids.isna().any() or len(values)!=len(ids) or seen&values:
            raise ValueError('Missing, duplicated, or overlapping membership IDs.')
        seen.update(values)
    if seen!=set(cleaned.index):
        raise ValueError('Membership does not completely cover cleaned applicants.')
    return {'unique_ids':True,'complete_coverage':True,'no_overlap':True,
            'all_target_labels_unchanged_per_applicant':True,
            'test_access':'IDs and labels for integrity only; no test features retained, transformed or scored.'}


def read_selected_features(path,features,memberships):
    """Filter rows by saved training/validation ID BEFORE selecting or inferring features."""
    wanted={str(value) for name in ['train','validation'] for value in memberships[name]}
    columns=features+[SENTINEL_FLAG,'SK_ID_CURR','TARGET']
    chunks=[];buffer=[]
    def parse(records):
        stream=io.StringIO();writer=csv.writer(stream);writer.writerow(columns);writer.writerows(records);stream.seek(0)
        return pd.read_csv(stream,low_memory=False)
    with Path(path).open(newline='') as stream:
        reader=csv.reader(stream);header=next(reader)
        if len(header)!=len(set(header)) or len(header)!=123:
            raise ValueError('Expected cleaned original columns plus one indicator.')
        positions=[header.index(column) for column in columns];identifier=header.index('SK_ID_CURR')
        for row in reader:
            if row[identifier] not in wanted:
                continue
            buffer.append([row[position] for position in positions])
            if len(buffer)>=25000:
                chunks.append(parse(buffer));buffer=[]
    if buffer:chunks.append(parse(buffer))
    if not chunks:raise ValueError('No training/validation members found.')
    frame=pd.concat(chunks,ignore_index=True).set_index('SK_ID_CURR')
    if not frame.index.is_unique or {str(value) for value in frame.index}!=wanted:
        raise ValueError('Training/validation rows incomplete or duplicated.')
    data={}
    for name in ['train','validation']:
        selected=frame.loc[memberships[name].to_numpy()]
        y=selected.TARGET.reset_index(drop=True)
        if set(y.unique())!={0,1}:raise ValueError('Training/validation need both classes.')
        data[name]=(selected[features+[SENTINEL_FLAG]].reset_index(drop=True),y)
    return data


def load_cleaned_training(root=PROJECT_ROOT):
    root=Path(root);processed=root/'data/processed'
    source=processed/'application_train_cleaned.csv'
    manifest=json.loads((processed/'preparation_manifest.json').read_text())
    cleaning_path=root/'reports/modified_dataset/cleaning_v1'/CLEANING_RUN/'cleaning_report.json'
    cleaning=json.loads(cleaning_path.read_text())
    schema=load_schema(root/'docs/feature_schema.json');features=feature_names(schema)
    if (cleaning['status']!='complete' or cleaning['rules_version']!='modified_cleaning_v1'
            or sha256(source)!=cleaning['cleaned_sha256']
            or cleaning['original_backup_sha256']!=manifest['raw_sha256']
            or not cleaning['idempotent_byte_for_byte'] or not cleaning['target_per_retained_id_preserved']
            or sha256(root/'docs/feature_schema.json')!=manifest['schema_sha256']
            or features!=manifest['features'] or len(features)!=20):
        raise ValueError('Cleaned dataset/schema provenance mismatch.')
    memberships={}
    for name in ['train','validation','test']:
        path=processed/f'{name}_ids.csv'
        if sha256(path)!=manifest['files_sha256'][path.name]:raise ValueError('Membership checksum mismatch.')
        ids=pd.read_csv(path).SK_ID_CURR
        if len(ids)!=manifest['partitions'][name]['rows']:raise ValueError('Membership size mismatch.')
        memberships[name]=ids
    # Backup is used ONLY for independently checking ID/TARGET equality, never as X
    # or a source of replacement values. No test features are selected in this pass.
    identity=pd.read_csv(source,usecols=['SK_ID_CURR','TARGET'])[['SK_ID_CURR','TARGET']]
    original=pd.read_csv(root/'data/original/application_train.csv',usecols=['SK_ID_CURR','TARGET'])[['SK_ID_CURR','TARGET']]
    integrity=audit_membership(identity,original,memberships)
    if len(identity)!=cleaning['cleaned_rows']:raise ValueError('Cleaned row count mismatch.')
    del identity,original
    data=read_selected_features(source,features,memberships)
    for name,(_,y) in data.items():
        for target in [0,1]:
            if int(y.eq(target).sum())!=manifest['partitions'][name][f'target_{target}']:
                raise ValueError('Training/validation label counts changed.')
    return data,schema,manifest,cleaning,integrity
