import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ApiError, request } from '../api'
import { Card, Heading, Notice, TechnicalDetails } from '../components'
import { fieldLabels, groups, makePayload } from '../form'
import { Icon } from '../design'
import { assessmentSteps, validateStep, stepForField } from '../assessment-steps'
import demo from '../data/demo.json'
import demoNo from '../data/demo-no.json'
import type { Feature, FeatureContract, ModelInfo, Prediction } from '../types'

const sectionInstructions: Record<string, string> = {
  'Loan & income': 'Use original units; currency and payment periods remain unverified.',
  Employment: 'Choose listed labels and preserve relative-day signs.',
  'Housing & assets': 'Leave unknown optional values blank.',
  'Contact availability': 'Indicate availability only; do not enter contact details.',
  'Application history': 'Preserve relative-day signs. Event definitions remain unverified.',
}

export function AssessmentResult({ result }: { result: Prediction }) {
  const yes = result.model_score >= result.threshold
  const explanation = result.explanation
  const available = explanation?.status === 'available' && explanation.method === 'saabas_tree_path' && explanation.explained_class === 1 && Array.isArray(explanation.influences) && explanation.influences.every(influence =>
    influence && typeof influence.field === 'string' && Object.hasOwn(fieldLabels, influence.field) &&
    ['towards_difficulties', 'towards_no_difficulties'].includes(influence.direction) &&
    ['provided', 'missing', 'employment_placeholder'].includes(influence.input_state) &&
    typeof influence.description === 'string' && influence.description.length > 0 && !/[0-9%]/.test(influence.description))
  return <section className="card result-card" id="assessment-result" tabIndex={-1} aria-live="polite">
    <h2>Assessment result</h2>
    <p className={`classification-result ${yes ? 'difficulties-yes' : 'difficulties-no'}`}>Repayment difficulties predicted: <strong>{yes ? 'Yes' : 'No'}</strong></p>
    <div className="individual-explanation"><h3>What influenced this prediction?</h3>
      {available ? <><p className="explanation-reference">Compared with the model’s training-weighted starting point:</p>
        {explanation.influences.length ? <ul className="influence-list">{explanation.influences.slice(0, 3).map(influence => <li key={influence.field} className={influence.direction}><span className="influence-direction">{influence.direction === 'towards_difficulties' ? 'Towards repayment difficulties' : 'Towards no repayment difficulties'}</span><p>{influence.description}</p></li>)}</ul> : <p>No meaningful individual influences to summarize.</p>}
        <p className="influence-limitation">These describe model influence, not causes or universal rules.</p></>
        : <p className="explanation-unavailable">Explanation currently unavailable</p>}
    </div>
    <p className="result-explanation">{available && explanation.influences.length > 0 ? 'Model prediction only. These inputs influenced the model; actual repayment outcomes may differ.' : 'Model prediction only; actual repayment outcomes may differ.'}</p>
  </section>
}

export function Assessment({ contract, model }: { contract: FeatureContract; model: ModelInfo }) {
  const [step, setStep] = useState(0)
  const [values, setValues] = useState<Record<string, string>>({}), [errors, setErrors] = useState<Record<string, string>>({})
  const [result, setResult] = useState<Prediction | null>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false), [isDemo, setDemo] = useState(false)
  const controller = useRef<AbortController | null>(null)
  const features = contract.schema.features
  useEffect(() => () => controller.current?.abort(), [])
  function change(name: string, value: string) {
    setValues(previous => ({ ...previous, [name]: value })); setResult(null); setError(''); setDemo(false)
    setErrors(previous => { const next = { ...previous }; delete next[name]; return next })
  }
  function loadDemo(example = demo) {
    setValues(Object.fromEntries(features.map(feature => [feature.original_column, String((example as Record<string, unknown>)[feature.original_column] ?? '')])))
    setStep(0); setDemo(true); setErrors({}); setError(''); setResult(null)
  }
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (step < assessmentSteps.length - 1) { continueStep(); return }
    setResult(null); setError('')
    const built = makePayload(features, values)
    setErrors(built.errors)
    if (Object.keys(built.errors).length) { setStep(Math.max(0, stepForField(features, Object.keys(built.errors)[0]))); requestAnimationFrame(() => document.getElementById('form-errors')?.focus()); return }
    controller.current = new AbortController(); setBusy(true)
    try {
      const prediction = await request<Prediction>('/predict', { method: 'POST', body: JSON.stringify(built.payload), signal: controller.current.signal })
      if (prediction.score_kind !== 'uncalibrated_model_score' || prediction.calibrated_probability || !Number.isFinite(prediction.model_score) || prediction.threshold !== 0.5 || prediction.review_flag !== (prediction.model_score >= prediction.threshold)) throw new ApiError('The prediction response does not match the documented score contract. Check the backend.')
      setResult(prediction)
      requestAnimationFrame(() => document.getElementById('assessment-result')?.focus())
    } catch (caught) {
      if (controller.current.signal.aborted) return
      if (caught instanceof ApiError && caught.status === 422) {
        const fieldErrors: Record<string, string> = {}
        caught.fields.forEach(field => { const name = String(field.loc[field.loc.length - 1]); fieldErrors[name] = field.msg })
        setErrors(fieldErrors); setError(caught.message)
        if (Object.keys(fieldErrors).length) setStep(Math.max(0, stepForField(features, Object.keys(fieldErrors)[0])))
      } else setError(caught instanceof Error ? caught.message : 'Assessment unavailable. Check the backend and try again.')
      requestAnimationFrame(() => document.getElementById('form-errors')?.focus())
    } finally { setBusy(false) }
  }
  function continueStep() {
    const currentErrors = validateStep(features, values, step)
    setErrors(currentErrors)
    if (Object.keys(currentErrors).length) { requestAnimationFrame(() => document.getElementById('form-errors')?.focus()); return }
    setStep(current => Math.min(assessmentSteps.length - 1, current + 1))
    requestAnimationFrame(() => document.getElementById('assessment-step-title')?.focus())
  }
  function clear() { setValues({}); setErrors({}); setResult(null); setError(''); setDemo(false); setStep(0) }
  function focusField(name: string) {
    setStep(Math.max(0, stepForField(features, name)))
    requestAnimationFrame(() => document.getElementById(`field-${name}`)?.focus())
  }
  function field(feature: Feature) {
    const name = feature.original_column, id = `field-${name}`
    const uncertain = feature.units.includes('unverified') || name === 'ORGANIZATION_TYPE'
    return <div className="form-field" key={name}>
      <label htmlFor={id}>{fieldLabels[name] || name} <span className={feature.required ? 'required' : 'optional'}>{feature.required ? 'Required' : 'Optional'}</span></label>
      {feature.data_type === 'number' ? <input id={id} inputMode="decimal" type="text" value={values[name] ?? ''} onChange={event => change(name, event.target.value)} aria-invalid={!!errors[name]} aria-describedby={`${id}-help${errors[name] ? ` ${id}-error` : ''}`} required={feature.required} autoComplete="off" />
        : <select id={id} value={values[name] ?? ''} onChange={event => change(name, event.target.value)} aria-invalid={!!errors[name]} aria-describedby={`${id}-help${errors[name] ? ` ${id}-error` : ''}`} required={feature.required}>
          <option value="">{feature.required ? 'Select an option' : 'Not provided (missing)'}</option>
          {feature.allowed_categories?.map(category => <option key={String(category)} value={String(category)}>{feature.data_type === 'binary_integer' ? `${category} — ${category === 1 ? 'Yes' : 'No'}` : String(category)}</option>)}
        </select>}
      <div id={`${id}-help`} className="field-help">
        {feature.data_type === 'number' || feature.data_type === 'binary_integer' ? <p><strong>Units:</strong> {feature.units}.</p> : <p>{uncertain ? 'Category meanings remain unverified; use a listed label.' : 'Choose a listed option.'}</p>}
      </div>
      {errors[name] && <p id={`${id}-error`} className="field-error">{errors[name]}</p>}
      <TechnicalDetails label={`Technical details for ${fieldLabels[name] || name}`}>
        <dl className="technical-metadata"><div><dt>Original column</dt><dd><code>{name}</code></dd></div><div><dt>Definition</dt><dd>{feature.meaning}</dd></div><div><dt>Units</dt><dd>{feature.units}</dd></div><div><dt>Unresolved details</dt><dd>{feature.unverified_details}</dd></div></dl>
        <p>{feature.definition_status}. <a href={feature.definition_source} target="_blank" rel="noreferrer">View dictionary source</a></p>
      </TechnicalDetails>
    </div>
  }
  const known = new Set(groups.flatMap(group => group.fields))
  const remaining = features.filter(feature => !known.has(feature.original_column))
  return <>
    <Heading eyebrow="Review support" title="Assess an application" action={<div className="button-row"><button className="button outline" onClick={()=>loadDemo()} disabled={busy}><Icon name="checklist" />Load demo example</button><button className="button secondary" type="button" disabled={busy} onClick={()=>loadDemo(demoNo)}>Load alternative demo</button></div>}>Enter application details or load a demonstration example.</Heading>
    <ol className="assessment-progress" aria-label="Assessment progress">{assessmentSteps.map((item, index) => <li key={item.title} className={index === step ? 'current' : index < step ? 'complete' : ''} aria-current={index === step ? 'step' : undefined}><span className="step-number">{index < step ? <Icon name="check" /> : index + 1}</span><span>{item.title}</span></li>)}</ol>
    {model.status !== 'ready' && <Notice tone="error"><strong>Model unavailable.</strong> Check the backend model information and frozen artifacts, then refresh. No simulated score will be shown.</Notice>}
    {isDemo && <Notice><strong>Synthetic example loaded.</strong> These are not an actual applicant's details.</Notice>}
    <div className="assessment-layout"><div className="card assessment-form-card">
      <h2 id="assessment-step-title" tabIndex={-1}>{assessmentSteps[step].title}</h2>
      <Notice><Icon name="info" /> Use original dataset units. Currency and payment periods remain unverified.</Notice>
      <form onSubmit={submit} noValidate autoComplete="off">
        {(error || Object.keys(errors).length > 0) && <div id="form-errors" tabIndex={-1} role="alert" className="error-summary"><h2>Please check the assessment</h2>{error && <p>{error}</p>}<ul>{Object.entries(errors).map(([name, message]) => <li key={name}><a href={`#field-${name}`} onClick={event => { event.preventDefault(); focusField(name) }}>{fieldLabels[name] || name}: {message}</a></li>)}</ul></div>}
        {assessmentSteps.map((item, index) => <div key={item.title} hidden={step !== index}>{item.groups.map(group => <fieldset className={`form-section ${index === 0 ? 'first-step-section' : ''}`} key={group.title} disabled={busy || step !== index}><legend>{group.title}</legend><p className="section-description">{sectionInstructions[group.title] || group.description}</p><div className="form-grid">{group.fields.map(name => features.find(feature => feature.original_column === name)).filter((feature): feature is Feature => !!feature).map(field)}</div></fieldset>)}</div>)}
        {remaining.length > 0 && <fieldset className="form-section" hidden={step !== assessmentSteps.length - 1} disabled={busy || step !== assessmentSteps.length - 1}><legend>Other schema inputs</legend><div className="form-grid">{remaining.map(field)}</div></fieldset>}
        <div className="step-actions">{step > 0 && <button type="button" className="button outline" disabled={busy} onClick={() => { setStep(current => current - 1); setErrors({}); requestAnimationFrame(() => document.getElementById('assessment-step-title')?.focus()) }}>Back</button>}<button type="submit" className="button primary" disabled={busy || (step === assessmentSteps.length - 1 && model.status !== 'ready')}>{busy ? 'Predicting repayment difficulties…' : step < assessmentSteps.length - 1 ? 'Continue' : 'Predict repayment difficulties'}</button><button type="button" className="button ghost" disabled={busy} onClick={clear}>Clear</button><span>Step {step + 1} of {assessmentSteps.length}</span></div>
        <p className="form-privacy">Optional blanks remain missing. Inputs stay in memory and clear when you leave or refresh.</p>
      </form>
    </div><aside className="assessment-aside">
      {result ? <AssessmentResult result={result} />
        : <Card className="result-placeholder"><Icon name="checklist" /><h2>Assessment result</h2><div className="empty-result"><h3>{busy ? 'Prediction in progress…' : 'Ready when you are'}</h3><p>{busy ? 'Please wait while the model processes the submitted inputs.' : 'Complete and submit the form to view the prediction.'}</p></div><p className="result-explanation">{busy ? 'No prediction is shown until submission succeeds.' : 'No prediction has been requested.'}</p></Card>}

    </aside></div>
    <p className="page-context"><Icon name="info" /> Academic demonstration · Historical Home Credit data. Use synthetic inputs, not personal information.</p>
  </>
}
