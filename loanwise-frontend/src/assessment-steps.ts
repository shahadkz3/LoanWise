import { groups, makePayload } from './form'
import type { Feature } from './types'
export const assessmentSteps = [
  { title: 'Loan & income', groups: [groups[0]] },
  { title: 'Employment & assets', groups: [groups[1], groups[2]] },
  { title: 'Application history', groups: [groups[3], groups[4]] },
]
export function stepFields(features: Feature[], step: number) {
  const names = new Set(assessmentSteps[step].groups.flatMap(group => group.fields))
  const known = new Set(groups.flatMap(group => group.fields))
  return features.filter(feature => names.has(feature.original_column) || (step === assessmentSteps.length - 1 && !known.has(feature.original_column)))
}
export function validateStep(features: Feature[], values: Record<string, string>, step: number) { return makePayload(stepFields(features, step), values).errors }
export function stepForField(features: Feature[], name: string) { return assessmentSteps.findIndex((_, index) => stepFields(features, index).some(field => field.original_column === name)) }
