import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const root = fileURLToPath(new URL('..', import.meta.url))
const frontend = process.env.FRONTEND_URL || 'http://127.0.0.1:5173'
const origin = new URL(frontend).origin
const backend = process.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const vite = await createServer({ root, server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' })
try {
  const module = await vite.ssrLoadModule('/src/integration-render.tsx')
  const actual = await module.renderActualPages()
  const pages = Object.entries(actual.html)
  for (const [route, html] of pages) {
    assert.match(html, /<h1>/, route)
    assert.ok(!html.includes('NaN'), route)
    const response = await fetch(frontend + route)
    assert.equal(response.status, 200, route)
    assert.match(await response.text(), /id="root"/, route)
  }
  assert.ok(actual.html['/dashboard'].includes(actual.dashboard.data.statistics.row_count.value.toLocaleString('en-US')))
  const fields = actual.assessment.contract.schema.features
  assert.equal(fields.length, 20)
  for (const field of fields) assert.ok(actual.html['/assessment'].includes(`id="field-${field.original_column}"`), field.original_column)
  assert.ok(actual.html['/model-performance'].includes(actual.performance.performance.final_test.metrics.tp.toLocaleString('en-US')))
  assert.ok(actual.html['/about'].includes('https://www.kaggle.com/competitions/home-credit-default-risk'))
  assert.ok(actual.html['/model-performance'].includes('test-precision-recall.png'))
  const zeros = Object.fromEntries(fields.map(field => [field.original_column,
    field.data_type === 'number' || field.data_type === 'binary_integer' ? '0' : String(field.allowed_categories[0])]))
  const zeroPayload = module.makePayload(fields, zeros)
  assert.deepEqual(zeroPayload.errors, {})
  assert.equal(zeroPayload.payload.AMT_CREDIT, 0)
  assert.equal(zeroPayload.payload.FLAG_PHONE, 0)
  const minimal = module.makePayload(fields, { NAME_CONTRACT_TYPE: 'Cash loans', AMT_INCOME_TOTAL: '0', AMT_CREDIT: '0' })
  assert.deepEqual(minimal.errors, {})
  assert.equal(minimal.payload.OWN_CAR_AGE, null)
  assert.equal(minimal.payload.OCCUPATION_TYPE, null)
  const invalidLocal = module.makePayload(fields, { NAME_CONTRACT_TYPE: 'invalid', AMT_INCOME_TOTAL: 'not a number' })
  assert.ok(invalidLocal.errors.NAME_CONTRACT_TYPE && invalidLocal.errors.AMT_INCOME_TOTAL && invalidLocal.errors.AMT_CREDIT)
  const demoForm = Object.fromEntries(Object.entries(module.demo).map(([name, value]) => [name, String(value)]))
  const built = module.makePayload(fields, demoForm)
  assert.deepEqual(built.errors, {})
  const preflight = await fetch(backend + '/predict', { method: 'OPTIONS', headers: {
    Origin: origin, 'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'content-type',
  } })
  assert.equal(preflight.status, 200)
  assert.equal(preflight.headers.get('access-control-allow-origin'), origin)
  const predictionResponse = await fetch(backend + '/predict', { method: 'POST', headers: {
    Origin: origin, 'Content-Type': 'application/json',
  }, body: JSON.stringify(built.payload) })
  assert.equal(predictionResponse.status, 200)
  assert.equal(predictionResponse.headers.get('access-control-allow-origin'), origin)
  const prediction = await predictionResponse.json()
  assert.equal(prediction.review_flag, prediction.model_score >= prediction.threshold)
  assert.equal(prediction.threshold, 0.5)
  assert.equal(prediction.score_kind, 'uncalibrated_model_score')
  assert.equal(prediction.calibrated_probability, false)
  assert.equal(prediction.model_version, actual.assessment.model.model_version)
  assert.ok(Number.isFinite(prediction.model_score) && prediction.model_score >= 0 && prediction.model_score <= 1, 'Use the active model output; do not force the original benchmark score')
  const resultHtml = module.renderAssessmentResult(prediction)
  assert.ok(resultHtml.includes('Repayment difficulties predicted:') && resultHtml.includes('Yes'))
  assert.ok(resultHtml.includes('What influenced this prediction?'))
  assert.equal(prediction.explanation.status, 'available')
  const visibleResult = resultHtml.replace(/<[^>]*>/g, ' ')
  assert.ok(!/[0-9%]/.test(visibleResult), 'No numerical prediction details in result card')
  for (const forbidden of ['Model score', 'Review threshold', prediction.model_version, prediction.schema_version, prediction.score_kind]) assert.ok(!resultHtml.includes(forbidden))
  for (const field of fields) {
    const id = actual.html['/assessment'].indexOf(`id="field-${field.original_column}"`)
    assert.ok(id >= 0)
    const details = [...actual.html['/assessment'].matchAll(/<details\b[^>]*>[\s\S]*?<\/details>/g)]
      .map(match => match[0]).find(html => html.includes(`<code>${field.original_column}</code>`))
    assert.ok(details, `${field.original_column} metadata must be in a Technical details expander`)
    assert.ok(details.includes('Technical details'))
    assert.ok(!/<details[^>]*\bopen(?:=|\s|>)/.test(details))
  }
  let invalidApi
  try {
    await module.request('/predict', { method: 'POST', body: JSON.stringify({ ...built.payload, AMT_CREDIT: 'invalid', TARGET: 0 }) })
  } catch (error) { invalidApi = error }
  assert.equal(invalidApi?.status, 422)
  assert.ok(invalidApi.fields.some(field => field.loc.includes('AMT_CREDIT')))
  assert.ok(invalidApi.fields.some(field => field.loc.includes('TARGET')))
  const cleaned = actual.assessment.model.dataset_version === 'cleaned_v1'
  const provenance = JSON.parse(await readFile(new URL(cleaned ? '../src/data/cleaned-chart.json' : '../src/data/saved-chart.json', import.meta.url), 'utf8'))
  const copied = await readFile(new URL(cleaned ? '../src/assets/cleaned-v1-test-precision-recall.png' : '../src/assets/test-precision-recall.png', import.meta.url))
  const original = await readFile(new URL('../../'+provenance.source, import.meta.url))
  assert.ok(copied.equals(original))
  assert.equal(createHash('sha256').update(copied).digest('hex'), provenance.sha256)
  assert.equal(provenance.modelVersion, actual.assessment.model.model_version)
  const summary = {
    frontend, backend, routes: pages.map(([route]) => route),
    checks: { five_pages_react_rendered_from_actual_api_responses: true,
      five_page_refresh_urls_return_entry_html: true, schema_fields: fields.length,
      valid_zero_and_optional_null_payloads: true, local_validation_errors: true,
      actual_backend_validation_error_422: true, actual_demo_prediction: true,
      active_model_demo_and_yes_no_result_presentation: true, actual_individual_explanation: true,
      actual_cors_preflight_and_post: true, saved_curve_image_byte_identical_and_model_version_matches: true },
    synthetic_demonstration_result: prediction,
    visual_browser_verification: 'Pending: no browser-control tool available. React server rendering and HTTP checks do not verify visual layout, browser interaction, keyboard behavior, or CSS rendering.',
  }
  await mkdir(new URL('../.verification/', import.meta.url), { recursive: true })
  await writeFile(new URL('../.verification/integration.json', import.meta.url), JSON.stringify(summary, null, 2) + '\n')
  console.log(JSON.stringify(summary, null, 2))
} finally {
  await vite.close()
}
