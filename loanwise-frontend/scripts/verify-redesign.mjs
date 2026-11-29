// SSR and contract checks. This deliberately does not claim browser interaction coverage.
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { fileURLToPath } from 'node:url'
const root = fileURLToPath(new URL('..', import.meta.url))
const vite = await createServer({ root, server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' })
const originalFetch = globalThis.fetch
try {
  const module = await vite.ssrLoadModule('/src/integration-render.tsx')
  let apiCalls = 0
  globalThis.fetch = () => { apiCalls++; throw new Error('Backend deliberately unavailable') }
  const homepage = module.renderRoute('/')
  assert.match(homepage, /Clearer insights/)
  assert.match(homepage, /How LoanWise works/)
  for (const route of ['/dashboard','/assessment','/about','/model-performance']) assert.ok(homepage.includes(`href="${route}"`))
  assert.equal(apiCalls, 0, 'Public homepage must not request backend data')
  globalThis.fetch = originalFetch
  const actual = await module.renderActualPages()
  const { features } = actual.assessment.contract.schema
  const assignments = module.assessmentSteps.flatMap((_,index) => module.stepFields(features,index).map(field => field.original_column))
  assert.equal(assignments.length, 20)
  assert.equal(new Set(assignments).size, 20)
  assert.deepEqual([...assignments].sort(), features.map(field => field.original_column).sort())
  const firstErrors = module.validateStep(features, {}, 0)
  assert.deepEqual(Object.keys(firstErrors).sort(), features.filter(field => field.required).map(field => field.original_column).sort())
  const values = Object.fromEntries(Object.entries(module.demo).map(([key,value]) => [key,String(value)]))
  values.AMT_CREDIT = '0'
  values.FLAG_PHONE = '0'
  values.OWN_CAR_AGE = ''
  const before = JSON.stringify(values)
  // Revisit every step in both directions; validation never clears the shared input object.
  for (const index of [0,1,2,1,0,1,2]) assert.deepEqual(module.validateStep(features, values, index), {})
  assert.equal(JSON.stringify(values),before)
  assert.equal(module.makePayload(features, values).payload.AMT_CREDIT,0)
  assert.equal(module.makePayload(features, values).payload.FLAG_PHONE,0)
  assert.equal(module.makePayload(features, values).payload.OWN_CAR_AGE,null)
  const invalidEmployment = { ...values, DAYS_EMPLOYED: 'not a number' }
  assert.ok(module.validateStep(features,invalidEmployment,1).DAYS_EMPLOYED)
  assert.equal(module.stepForField(features,'DAYS_EMPLOYED'),1)
  assert.equal(module.stepForField(features,'FLAG_PHONE'),2)
  assert.ok(module.validateStep(features,{...values, FLAG_PHONE:'2'},2).FLAG_PHONE)
  for (const field of features) assert.equal((actual.html['/assessment'].match(new RegExp(`id="field-${field.original_column}"`,'g')) || []).length,1)
  assert.match(actual.html['/assessment'], /hidden=""/)
  assert.match(actual.html['/assessment'], /Continue/)
  assert.match(actual.html['/model-performance'], /Detailed results/)
  assert.match(actual.html['/data-quality'], /column-search/)
  assert.match(actual.html['/dashboard'], /Selected predictors|Original predictors/)
  console.log('Redesign checks passed: public root with backend disabled, all 20 unique fields across three steps, step-specific validation, unchanged input values/zero/null payloads, field-error routing and detail access in SSR.')
} finally { globalThis.fetch = originalFetch; await vite.close() }
const production = await createServer({ root, server: { middlewareMode: true, hmr: false, ws: false }, appType:'custom', define: { 'import.meta.env.DEV':'false','import.meta.env.VITE_AUTH_MODE':JSON.stringify('local-development') } })
try {
  const module = await production.ssrLoadModule('/src/integration-render.tsx')
  assert.match(module.renderRoute('/'),/Clearer insights/)
  assert.match(module.renderRoute('/dashboard'),/Authentication configuration required/)
  assert.ok(!module.renderRoute('/dashboard').includes('Dataset overview'))
  console.log('Production routing check passed: homepage stays public; workspace development bypass remains blocked.')
} finally { await production.close() }
