import type { ApplicantPayload, Feature } from './types'

export interface FormGroup { title: string; description: string; fields: string[] }
export const groups: FormGroup[] = [
  { title: 'Loan & income', description: 'Original-scale application amounts. Currency and payment periods remain unverified.', fields: ['NAME_CONTRACT_TYPE', 'AMT_INCOME_TOTAL', 'AMT_CREDIT', 'AMT_ANNUITY', 'AMT_GOODS_PRICE'] },
  { title: 'Employment', description: 'Use the documented categories as provided. Do not infer meanings for opaque employer codes.', fields: ['NAME_INCOME_TYPE', 'OCCUPATION_TYPE', 'ORGANIZATION_TYPE', 'DAYS_EMPLOYED'] },
  { title: 'Housing & assets', description: 'Optional ownership and housing details. Blank values are passed as missing.', fields: ['NAME_HOUSING_TYPE', 'FLAG_OWN_CAR', 'FLAG_OWN_REALTY', 'OWN_CAR_AGE'] },
  { title: 'Contact availability', description: 'Flags indicate whether a contact channel was supplied. Do not enter phone numbers or email addresses.', fields: ['FLAG_MOBIL', 'FLAG_EMP_PHONE', 'FLAG_PHONE', 'FLAG_EMAIL', 'DAYS_LAST_PHONE_CHANGE'] },
  { title: 'Application history', description: 'Relative-day inputs preserve their original signs. Unverified event definitions are not interpreted.', fields: ['DAYS_REGISTRATION', 'DAYS_ID_PUBLISH'] },
]
export const fieldLabels: Record<string, string> = {
  NAME_CONTRACT_TYPE: 'Contract type', AMT_INCOME_TOTAL: 'Income amount', AMT_CREDIT: 'Credit amount', AMT_ANNUITY: 'Annuity amount', AMT_GOODS_PRICE: 'Goods price',
  NAME_INCOME_TYPE: 'Income type', OCCUPATION_TYPE: 'Occupation type', ORGANIZATION_TYPE: 'Organization type', DAYS_EMPLOYED: 'Employment start relative to application',
  NAME_HOUSING_TYPE: 'Housing situation', FLAG_OWN_CAR: 'Car ownership flag', FLAG_OWN_REALTY: 'Property ownership flag', OWN_CAR_AGE: 'Car age (unit unverified)',
  FLAG_MOBIL: 'Mobile phone supplied', FLAG_EMP_PHONE: 'Employment phone supplied', FLAG_PHONE: 'Home phone supplied', FLAG_EMAIL: 'Email supplied',
  DAYS_LAST_PHONE_CHANGE: 'Phone change relative to application', DAYS_REGISTRATION: 'Registration change relative to application', DAYS_ID_PUBLISH: 'Identity-document change relative to application',
}

export function makePayload(features: Feature[], values: Record<string, string>): { payload: ApplicantPayload; errors: Record<string, string> } {
  const payload: ApplicantPayload = {}, errors: Record<string, string> = {}
  for (const feature of features) {
    const name = feature.original_column
    const value = (values[name] ?? '').trim()
    if (value === '') {
      if (feature.required) errors[name] = 'This input is required.'
      else payload[name] = null
      continue
    }
    if (feature.data_type === 'number') {
      if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(value) || !Number.isFinite(Number(value))) errors[name] = 'Enter a finite number in the documented original units.'
      else payload[name] = Number(value)
    } else if (feature.data_type === 'binary_integer') {
      if (value !== '0' && value !== '1') errors[name] = 'Select 0 (no) or 1 (yes), or leave this optional input blank.'
      else payload[name] = Number(value)
    } else if (!feature.allowed_categories?.includes(value)) errors[name] = 'Select a category from the authoritative schema.'
    else payload[name] = value
  }
  return { payload, errors }
}
