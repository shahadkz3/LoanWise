"""LoanWise Streamlit academic showcase. Existing model; no training or FastAPI dependency."""
from pathlib import Path
import sys
import json
import pandas as pd
import streamlit as st

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0,str(HERE))
from runtime import ASSETS, load_bundle, read_json, parse_inputs, predict, verify_files

st.set_page_config(page_title='LoanWise | Repayment Risk Prediction',page_icon='📊',layout='wide')
st.markdown('''<style>
[data-testid="stAppViewContainer"] {background:#f7fafc;}
h1,h2,h3 {color:#17365d;}
[data-testid="stSidebar"] {background:#eaf0f6;}
[data-testid="stMetricValue"] {color:#008f92;}
</style>''',unsafe_allow_html=True)

@st.cache_resource(show_spinner='Loading the saved LoanWise model…')
def get_bundle():
    return load_bundle()

# Aggregate pages remain useful even if inference dependencies fail to load.
try:
    verify_files(include_model=False)
    schema = read_json('schema.json')
    cleaning = read_json('cleaning.json')
    evaluation = read_json('evaluation.json')
    manifest = read_json('manifest.json')
except Exception:
    st.error('Saved LoanWise files are missing or inconsistent. Restore the reviewed package.')
    st.stop()

PAGES=['Homepage','Dashboard','Data Quality','Applicant Assessment','Model Performance','About']
page=st.sidebar.radio('Pages',PAGES,key='navigation')
st.sidebar.title('LoanWise')
st.sidebar.caption('Loan Repayment Risk Prediction')
st.sidebar.caption('Academic demonstration · Human review required')
st.sidebar.link_button('View project on GitHub','https://github.com/shahadkz3/LoanWise')
st.caption('Historical Home Credit data · Synthetic demonstration inputs only')
if st.session_state.get('previous_page') != page:
    if st.session_state.get('previous_page') == 'Applicant Assessment':
        for key in list(st.session_state):
            if key in ('draft','assessment_result','step','example_note') or key.startswith('field_'):
                del st.session_state[key]
    st.session_state['previous_page']=page

DISCLOSURE='Additional data-quality issues were deliberately introduced for an academic cleaning demonstration.'
CONTEXT='Evaluation on the previously used test partition. This is not a fresh independent holdout.'
LABELS={
'NAME_CONTRACT_TYPE':'Contract type','AMT_INCOME_TOTAL':'Income amount','AMT_CREDIT':'Credit amount',
'AMT_ANNUITY':'Annuity amount','AMT_GOODS_PRICE':'Goods price','NAME_INCOME_TYPE':'Income type',
'OCCUPATION_TYPE':'Occupation type','ORGANIZATION_TYPE':'Organization type','DAYS_EMPLOYED':'Employment start relative to application',
'NAME_HOUSING_TYPE':'Housing situation','FLAG_OWN_CAR':'Car ownership flag','FLAG_OWN_REALTY':'Property ownership flag',
'OWN_CAR_AGE':'Car age (unit unverified)','FLAG_MOBIL':'Mobile phone supplied','FLAG_EMP_PHONE':'Employment phone supplied',
'FLAG_PHONE':'Home phone supplied','FLAG_EMAIL':'Email supplied','DAYS_LAST_PHONE_CHANGE':'Phone change relative to application',
'DAYS_REGISTRATION':'Registration change relative to application','DAYS_ID_PUBLISH':'Identity-document change relative to application'}
GROUPS=[('Loan & income',['NAME_CONTRACT_TYPE','AMT_INCOME_TOTAL','AMT_CREDIT','AMT_ANNUITY','AMT_GOODS_PRICE']),
('Employment & assets',['NAME_INCOME_TYPE','OCCUPATION_TYPE','ORGANIZATION_TYPE','DAYS_EMPLOYED','NAME_HOUSING_TYPE','FLAG_OWN_CAR','FLAG_OWN_REALTY','OWN_CAR_AGE']),
('Application history',['FLAG_MOBIL','FLAG_EMP_PHONE','FLAG_PHONE','FLAG_EMAIL','DAYS_LAST_PHONE_CHANGE','DAYS_REGISTRATION','DAYS_ID_PUBLISH'])]
FIELDS={f['original_column']:f for f in schema['features']}


def reset_example(name=None):
    for key in list(st.session_state):
        if key.startswith('field_'):
            del st.session_state[key]
    st.session_state['draft']=read_json(name) if name else {}
    st.session_state['step']=0
    st.session_state.pop('assessment_result',None)
    st.session_state['example_note']=bool(name)

if page=='Homepage':
    st.title('LoanWise')
    st.subheader('Loan Repayment Risk Prediction')
    st.write('A team project exploring how historical application data can support human review of potential repayment difficulties.')
    a,b,c=st.columns(3)
    a.markdown('### 1. Explore the data\nReview the dataset, quality findings and model evidence.')
    b.markdown('### 2. Assess an application\nEnter the 20 original fields or load a clearly synthetic example.')
    c.markdown('### 3. Read the result\nPredictions and model influences require the authorized saved model.')
    if not (ASSETS/'random_forest.joblib').is_file():
        st.info('Predictions unavailable in this public showcase. The trained model is excluded while hosting permission is unresolved. Explore the saved results and data-quality findings.')
    else:
        st.info('Predictions support review. They do not approve or reject loans or guarantee repayment outcomes.')
    st.caption('This is the Streamlit interface to the same frozen cleaned_v1 model used by the local React/FastAPI website.')
    st.warning(DISCLOSURE)

elif page=='Dashboard':
    st.title('Dataset overview')
    c=st.columns(4)
    c[0].metric('Modified raw rows',f"{cleaning['raw_rows']:,}")
    c[1].metric('Cleaned unique applications',f"{cleaning['cleaned_rows']:,}")
    c[2].metric('Original predictors',len(schema['features']))
    c[3].metric('Observed difficulties',f"{24825/307511*100:.2f}%")
    st.subheader('Observed outcomes among cleaned unique applications')
    targets=cleaning['target_counts_cleaned']
    outcomes=pd.DataFrame({'Outcome':['Otherwise (TARGET=0)','Repayment difficulties (TARGET=1)'],
                           'Applications':[targets['0'],targets['1']]})
    st.bar_chart(outcomes.set_index('Outcome'))
    st.dataframe(outcomes,hide_index=True)
    st.caption('307,511 unique applications. Observed labels, not model predictions. “Otherwise” is not a repayment guarantee.')
    st.subheader('Dataset versions')
    st.dataframe(pd.DataFrame([
        {'Population':'Original benchmark','Rows':307511,'Columns':122,'Missing cells':9152465},
        {'Population':'Modified raw (includes duplicate copies)','Rows':cleaning['raw_rows'],'Columns':122,'Missing cells':cleaning['missing_totals']['raw_all_rows']},
        {'Population':'Cleaned derivative (before training imputation)','Rows':cleaning['cleaned_rows'],'Columns':123,'Missing cells':cleaning['missing_totals']['cleaned']}
    ]),hide_index=True)
    st.warning(DISCLOSURE)

elif page=='Data Quality':
    st.title('Understand the data')
    st.warning(DISCLOSURE)
    changes=cleaning['changes']
    corrections=[('Exact duplicates removed',cleaning['exact_duplicate_rows_removed']),
        ('Conflicting applicant IDs',cleaning['conflicting_records']),
        ('Category labels corrected',changes['category_case_whitespace_corrections']+changes['documented_spelling_corrections']),
        ('Formatted numerical values parsed',changes['credit_thousands_separators_parsed']+changes['income_units_suffixes_parsed']),
        ('Invalid negative values changed to missing',changes['negative_credit_to_missing']+changes['negative_car_age_to_missing']),
        ('Known injected extreme markers changed to missing',changes['injected_car_age_999_to_missing']+changes['injected_income_trillion_to_missing']),
        ('Employment placeholders handled',changes['employment_sentinel_to_missing'])]
    st.subheader('Documented corrections')
    st.dataframe(pd.DataFrame(corrections,columns=['Correction','Count']),hide_index=True)
    st.write('The cleaner preserved legitimate zeros, negative relative-day values and retained TARGET labels. It used fixed rules, not the private corruption manifest to restore answers.')
    st.subheader('Missingness across equal-population corrections')
    st.write(f"Retained-before: {cleaning['missing_totals']['retained_before']:,} missing cells → cleaned: {cleaning['missing_totals']['cleaned']:,}. Both contain 307,511 applications.")
    st.info('Missingness increases when invalid values and employment placeholders are correctly marked missing. Learned imputation uses training data only.')
    query=st.text_input('Find a column',placeholder='For example, OWN_CAR_AGE')
    rows=[{'Column':name,'Modified missing':cleaning['missing_raw'].get(name),
            'Cleaned missing':count,'Cleaned missing (%)':count/cleaning['cleaned_rows']*100}
          for name,count in cleaning['missing_cleaned'].items() if query.lower() in name.lower()]
    st.dataframe(pd.DataFrame(rows),hide_index=True)
    st.caption('Modified raw uses 308,511 rows; cleaned uses 307,511. The new employment indicator has no original raw counterpart.')
    st.write('Remaining limits: unresolved currency/payment periods, car-age units, historical-event definitions, literal unknown codes and missing observations.')
    with st.expander('Original benchmark before deliberate changes'):
        st.write('307,511 rows · 122 columns · 67 columns with missing values · zero exact duplicate excess.')
        st.write('Original inspection statistics describe a separate data version.')

elif page=='Applicant Assessment':
    st.title('Applicant assessment')
    st.info('Use synthetic information only. Optional blanks remain missing; amounts keep the original dataset scale. Currency and payment periods are unverified.')
    try:
        bundle=get_bundle()
    except Exception:
        bundle=None
        st.session_state.pop('assessment_result',None)
        st.warning('Predictions unavailable. The saved model is not available in this showcase while hosting permission remains unresolved, or could not be verified. No prediction or explanation will be generated. You can explore the form using synthetic inputs.')
    a,b,c=st.columns(3)
    a.button('Load primary synthetic example',on_click=reset_example,args=('example_yes.json',))
    b.button('Load alternative synthetic example',on_click=reset_example,args=('example_no.json',))
    c.button('Clear all inputs',on_click=reset_example)
    st.session_state.setdefault('draft',{})
    st.session_state.setdefault('step',0)
    if st.session_state.get('example_note'):
        st.caption('Synthetic example loaded. These are demonstration inputs, not a prediction.' if bundle is None else 'Synthetic example loaded. Submit the form to request a real model prediction.')
    if 'assessment_result' in st.session_state:
        result=st.session_state['assessment_result']
        st.subheader('Assessment result')
        st.markdown(f"### Repayment difficulties predicted: **{result['classification']}**")
        st.subheader('What influenced this prediction?')
        exp=result['explanation']
        if exp.get('status')=='available':
            st.caption('Compared with the saved model’s training-weighted starting point:')
            for item in exp.get('influences',[])[:3]:
                st.markdown('- '+item['description'])
            if not exp.get('influences'):
                st.write('No meaningful individual influences to summarize.')
            st.caption('These describe model influence, not causes or universal rules. Saabas tree-path explanations, not SHAP.')
        else:
            st.write('Explanation currently unavailable')
        st.warning('Model prediction only; actual repayment outcomes may differ.')
        st.button('Start another assessment',on_click=reset_example)
    else:
        step=st.session_state['step'];title,names=GROUPS[step]
        st.progress((step+1)/3,text=f'Step {step+1} of 3: {title}')
        st.subheader(title)
        with st.form(f'assessment_step_{step}'):
            entered={}
            cols=st.columns(2)
            for i,name in enumerate(names):
                f=FIELDS[name];stored=st.session_state['draft'].get(name)
                label=LABELS[name]+(' *' if f['required'] else ' (optional)')
                help_text=f['meaning']+' Units: '+f['units']
                with cols[i%2]:
                    if f['data_type']=='number':
                        entered[name]=st.text_input(label,value='' if stored is None else str(stored),key='field_'+name,help=help_text)
                    else:
                        options=[None]+f['allowed_categories']
                        index=options.index(stored) if stored in options else 0
                        entered[name]=st.selectbox(label,options,index=index,key='field_'+name,
                            format_func=lambda x:'Leave blank' if x is None else str(x),help=help_text)
            go=st.form_submit_button('Continue' if step<2 else ('Predictions unavailable' if bundle is None else 'Predict repayment difficulties'),type='primary',disabled=step==2 and bundle is None)
        if go:
            combined={**st.session_state['draft'],**entered}
            values,errors=parse_inputs(schema,combined)
            relevant={n:e for n,e in errors.items() if n in names} if step<2 else errors
            if relevant:
                for name,message in relevant.items():st.error(LABELS[name]+': '+message)
            else:
                st.session_state['draft']=combined
                if step<2:
                    st.session_state['step']=step+1
                    st.rerun()
                else:
                    try:
                        with st.spinner('Processing the submitted inputs…'):
                            result=predict(bundle,values)
                        st.session_state['assessment_result']=result
                        st.rerun()
                    except Exception:
                        st.error('Prediction currently unavailable. No fallback result has been substituted.')
        if step>0 and st.button('Back'):
            st.session_state['draft'].update(entered)
            st.session_state['step']=step-1
            st.rerun()
    st.caption('No applicant data is written to files, URLs or browser persistent storage. Session inputs are cleared when you leave this page.')

elif page=='Model Performance':
    st.title('Model performance')
    st.warning(CONTEXT)
    st.caption('Previously computed evaluation of the preserved local cleaned_v1 model. Saved results do not mean live predictions are available in this public app.')
    st.subheader('Validation comparison · model selection')
    comparison=pd.read_csv(ASSETS/'validation.csv')
    displayed=comparison[['model','average_precision','roc_auc','precision','recall','f1','flagged_percentage']].copy()
    displayed['precision']=[f'{value:.6f}' if defined else 'Undefined (no flags)' for value,defined in zip(comparison['precision'],comparison['precision_defined'])]
    st.dataframe(displayed,hide_index=True)
    st.caption('All validation candidates: 46,127 applications; threshold 0.50. AP is average precision, not precision at one threshold.')
    test=evaluation['test']
    st.subheader('Random Forest · previously used test partition')
    a,b,c,d=st.columns(4)
    a.metric('Average precision',f"{test['average_precision']:.6f}")
    b.metric('ROC-AUC',f"{test['roc_auc']:.6f}")
    c.metric('Precision',f"{test['precision']*100:.2f}%")
    d.metric('Recall',f"{test['recall']*100:.2f}%")
    st.write(f"F1: {test['f1']:.6f}. Flagged for review: {test['flagged_count']:,} / {test['sample_count']:,} ({test['flagged_percentage']:.2f}%).")
    st.image(str(ASSETS/'confusion_matrix.png'),caption=CONTEXT)
    with st.expander('Saved precision–recall curve'):
        st.image(str(ASSETS/'precision_recall.png'),caption='Actual saved curve, not reconstructed from summary metrics.')
    with st.expander('Original-data benchmark (different data/model version)'):
        original=evaluation['original_test_benchmark']['metrics']
        st.write(f"AP {original['average_precision']:.6f}; ROC-AUC {original['roc_auc']:.6f}. Same previously used applicants, different fitted model and input-data version.")
    st.caption('Fixed settings; no systematic hyperparameter search, new threshold search or calibration in cleaned_v1. No causal cleaning-benefit or operational-lending claim.')

else:
    st.title('About LoanWise')
    st.write('LoanWise explores repayment-difficulty prediction as support for human loan review.')
    st.subheader('Team')
    st.write('Hessa Badr Salem Ahmed Alshehhi · Shahad Khalid Abdelrahman Mohamed Alzarooni · Sara Salah Khamis Saleh Almashjari')
    st.subheader('Method')
    st.write('307,511 unique historical applications; 20 original predictors; 137 transformed inputs. Training-only imputation, scaling and one-hot encoding. Dummy prior, balanced Logistic Regression and balanced-subsample Random Forest compared on validation. Frozen cleaned_v1 forest selected by validation average precision.')
    st.subheader('Technology')
    st.write('This interface: Streamlit and the saved scikit-learn model, without a separate running FastAPI server. The repository also contains the original React/TypeScript/Vite + FastAPI local website. Prepared AWS/Cognito work is separate and is not used here.')
    st.warning(DISCLOSURE)
    st.write(CONTEXT)
    st.write('Scores are uncalibrated; historical-population transfer, missingness, proxy bias, source units and source usage terms need further review. A No prediction does not guarantee repayment. The application is not an operational lending system.')
    st.link_button('Official dataset','https://www.kaggle.com/competitions/home-credit-default-risk/data')
    st.link_button('Dataset usage rules','https://www.kaggle.com/competitions/home-credit-default-risk/rules')
    st.caption('AI coding assistance: ChatGPT helped create this Streamlit adapter and its checks. Existing model, preprocessing, threshold, splits and saved evaluation results were preserved.')
