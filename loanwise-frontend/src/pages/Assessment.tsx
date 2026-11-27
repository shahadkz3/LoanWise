import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ApiError, request } from '../api'
import { Card, Heading, Notice, SourceNote, TechnicalDetails } from '../components'
import { fieldLabels, groups, makePayload } from '../form'
import demo from '../data/demo.json'
import type { Feature, FeatureContract, ModelInfo, Prediction } from '../types'

const sectionInstructions: Record<string, string> = {
  'Loan & income': 'Use original units; currency and payment periods remain unverified.',
  Employment: 'Choose listed labels and preserve relative-day signs.',
  'Housing & assets': 'Leave unknown optional values blank.',
  'Contact availability': 'Indicate availability only; do not enter contact details.',
  'Application history': 'Preserve relative-day signs. Event definitions remain unverified.',
}

export function AssessmentResult({ result }: { result: Prediction }) {
  return <section className="card result-card" id="assessment-result" tabIndex={-1} aria-live="polite">
    <h2>Assessment result</h2>
    <span className="score-label">Model score</span><strong className="model-score">{result.model_score.toFixed(4)}</strong>
    <dl className="key-values"><div><dt>Review threshold</dt><dd>{result.threshold.toFixed(2)}</dd></div></dl>
    <p className={`result-outcome ${result.review_flag ? 'review-suggested' : ''}`}>{result.review_flag ? 'Additional review suggested' : 'No review flag'}</p>
    <p className="result-explanation">This uncalibrated score supports human review, not a lending decision.</p>
    <TechnicalDetails label="Technical details for this assessment result">
      <dl className="technical-metadata"><div><dt>Model version</dt><dd>{result.model_version}</dd></div><div><dt>Schema version</dt><dd>{result.schema_version}</dd></div><div><dt>Score type</dt><dd>{result.score_kind}</dd></div></dl>
      <p>{result.interpretation}</p><p>{result.input_units}</p>
      <p>The threshold is provisional, chosen using validation F1 rather than agreed business costs or review capacity. No review flag is not a repayment guarantee.</p>
    </TechnicalDetails>
  </section>
}

export function Assessment({ contract, model }: { contract: FeatureContract; model: ModelInfo }) {
  const [values, setValues] = useState<Record<string, string>>({}), [errors, setErrors] = useState<Record<string, string>>({})
  const [result, setResult] = useState<Prediction | null>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false), [isDemo, setDemo] = useState(false)
  const controller = useRef<AbortController | null>(null)
  const features = contract.schema.features
  useEffect(() => () => controller.current?.abort(), [])
  function change(name: string, value: string) {
    setValues(previous => ({ ...previous, [name]: value })); setResult(null); setError(''); setDemo(false)
    setErrors(previous => { const next = { ...previous }; delete next[name]; return next })
  }
  function loadDemo() {
    setValues(Object.fromEntries(features.map(feature => [feature.original_column, String((demo as Record<string, unknown>)[feature.original_column] ?? '')])))
    setDemo(true); setErrors({}); setError(''); setResult(null)
  }
  async function submit(event: FormEvent) {
    event.preventDefault(); setResult(null); setError('')
    const built = makePayload(features, values)
    setErrors(built.errors)
    if (Object.keys(built.errors).length) { requestAnimationFrame(() => document.getElementById('form-errors')?.focus()); return }
    controller.current = new AbortController(); setBusy(true)
    try {
      const prediction = await request<Prediction>('/predict', { method: 'POST', body: JSON.stringify(built.payload), signal: controller.current.signal })
      if (prediction.score_kind !== 'uncalibrated_model_score' || prediction.calibrated_probability || !Number.isFinite(prediction.model_score)) throw new ApiError('The prediction response does not match the documented score contract. Check the backend.')
      setResult(prediction)
      requestAnimationFrame(() => document.getElementById('assessment-result')?.focus())
    } catch (caught) {
      if (controller.current.signal.aborted) return
      if (caught instanceof ApiError && caught.status === 422) {
        const fieldErrors: Record<string, string> = {}
        caught.fields.forEach(field => { const name = String(field.loc[field.loc.length - 1]); fieldErrors[name] = field.msg })
        setErrors(fieldErrors); setError(caught.message)
      } else setError(caught instanceof Error ? caught.message : 'Assessment unavailable. Check the backend and try again.')
      requestAnimationFrame(() => document.getElementById('form-errors')?.focus())
    } finally { setBusy(false) }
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
    <Heading eyebrow="Review support" title="Applicant assessment">Enter the required details or load the synthetic example.</Heading>
    <Notice><strong>Academic demo using historical Home Credit data.</strong> Use synthetic inputs, not personal information.</Notice>
    {model.status !== 'ready' && <Notice tone="error"><strong>Model unavailable.</strong> Check the backend's /health and model artifacts, then refresh. No simulated score will be shown.</Notice>}
    <div className="assessment-layout assessment-compact"><div>
      <div className="form-toolbar"><div><strong>Application inputs</strong><p>Optional blanks remain missing. Inputs are not saved.</p></div><div className="button-row"><button className="button" onClick={loadDemo} disabled={busy}>Load demo example</button><button className="button ghost" disabled={busy} onClick={() => { setValues({}); setErrors({}); setResult(null); setError(''); setDemo(false) }}>Clear inputs</button></div></div>
      {isDemo && <Notice><strong>Synthetic example loaded.</strong> These are not an actual applicant's details.</Notice>}
      <form onSubmit={submit} noValidate autoComplete="off">
        {(error || Object.keys(errors).length > 0) && <div id="form-errors" tabIndex={-1} role="alert" className="error-summary"><h2>Please check the assessment</h2>{error && <p>{error}</p>}<ul>{Object.entries(errors).map(([name, message]) => <li key={name}><a href={`#field-${name}`}>{fieldLabels[name] || name}: {message}</a></li>)}</ul></div>}
        {groups.map(group => <fieldset className="card form-section" key={group.title} disabled={busy}><legend>{group.title}</legend><p className="section-description">{sectionInstructions[group.title] || group.description}</p><div className="form-grid">{group.fields.map(name => features.find(feature => feature.original_column === name)).filter((feature): feature is Feature => !!feature).map(field)}</div></fieldset>)}
        {remaining.length > 0 && <fieldset className="card form-section" disabled={busy}><legend>Other schema inputs</legend><div className="form-grid">{remaining.map(field)}</div></fieldset>}
        <div className="submit-row"><button type="submit" className="button primary" disabled={busy || model.status !== 'ready'}>{busy ? 'Requesting model score…' : 'Run assessment'}</button><p>Inputs clear when you leave or refresh this page.</p></div>
      </form>
    </div><aside className="assessment-aside">
      {result ? <AssessmentResult result={result} />
        : <Card title="Assessment result"><div className="empty-result"><h3>No score requested</h3><p>Run an assessment to see the result.</p></div><TechnicalDetails label="Technical details about the assessment model"><SourceNote>Model: {model.model_version}<br />Schema: {contract.schema.schema_version}</SourceNote><p>The score is uncalibrated. The threshold is provisional and was selected using validation F1. Optional missing values are handled by the saved pipeline.</p></TechnicalDetails></Card>}
    </aside></div>
  </>
}
