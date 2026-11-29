// Checks the EXISTING running services; does not launch a fresh backend to mask staleness.
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'
const root = fileURLToPath(new URL('..', import.meta.url))
const backend = process.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const frontend = process.env.FRONTEND_URL || 'http://127.0.0.1:5173'
for (const value of [backend,frontend]) assert.ok(['127.0.0.1','localhost'].includes(new URL(value).hostname),'Live synthetic check is loopback-only')
const demo = JSON.parse(await readFile(new URL('../src/data/demo.json',import.meta.url),'utf8'))
const response = await fetch(`${backend}/predict`,{method:'POST',headers:{'Content-Type':'application/json',Origin:frontend},body:JSON.stringify(demo)})
assert.equal(response.status,200,'Actual local prediction endpoint must succeed')
const prediction = await response.json()
assert.ok(Object.hasOwn(prediction,'explanation'),'Running backend is stale: /predict has no explanation field. Restart loanwise-backend/scripts/run_api.py; the default runner does not auto-reload code.')
assert.equal(prediction.explanation.status,'available','Running backend explanation failed; investigate the actual explainer rather than fabricating a fallback')
assert.ok(prediction.explanation.influences.length>0 && prediction.explanation.influences.length<=3)
assert.ok(Number.isFinite(prediction.model_score) && prediction.model_score>=0 && prediction.model_score<=1)
assert.equal(prediction.threshold,.5)
assert.equal(prediction.review_flag,true)
const served = await fetch(`${frontend}/src/pages/Assessment.tsx`)
assert.equal(served.status,200,'Running Vite must serve the current assessment component')
assert.ok((await served.text()).includes('Model prediction only; actual repayment outcomes may differ.'))
const vite = await createServer({root,server:{middlewareMode:true,hmr:false,ws:false},appType:'custom'})
try {
  const module = await vite.ssrLoadModule('/src/integration-render.tsx')
  const html = module.renderAssessmentResult(prediction)
  assert.match(html,/>Yes<\/strong>/)
  assert.ok(!html.includes('Explanation currently unavailable'))
  for (const influence of prediction.explanation.influences) assert.ok(html.includes(influence.description),'Live influence must render in the real component')
  assert.ok(!/[0-9%]/.test(html.replace(/<[^>]*>/g,' ')),'Result card must hide numerical details')
  const legacy = {...prediction};delete legacy.explanation
  const fallback = module.renderAssessmentResult(legacy)
  assert.match(fallback,/Explanation currently unavailable/)
  assert.ok(!fallback.includes('These inputs influenced the model'))
  console.log(JSON.stringify({backend,frontend,existing_running_services_checked:true,explanation_status:prediction.explanation.status,influence_count:prediction.explanation.influences.length,actual_active_model_prediction:true,current_served_frontend:true,actual_response_rendered:true,legacy_missing_field_fallback_verified:true,browser_visual_check:'Pending; SSR and served source are not browser interaction testing.'},null,2))
} finally {await vite.close()}
