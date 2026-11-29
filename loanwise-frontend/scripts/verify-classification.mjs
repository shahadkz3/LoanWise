// Controlled SSR fixtures; no invented runtime predictions or browser-test claim.
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { fileURLToPath } from 'node:url'
const root = fileURLToPath(new URL('..', import.meta.url))
const vite = await createServer({ root, server: { middlewareMode:true, hmr:false, ws:false }, appType:'custom' })
try {
  const module = await vite.ssrLoadModule('/src/integration-render.tsx')
  const explanation = { status:'available', method:'saabas_tree_path', explained_class:1,
    reference:'Training-weighted tree roots', influences:[
      { field:'AMT_CREDIT', label:'Credit amount', direction:'towards_difficulties',input_state:'provided',description:'Your credit amount input shifted the model towards repayment difficulties.' },
      { field:'OWN_CAR_AGE',label:'Car age',direction:'towards_no_difficulties',input_state:'missing',description:'Missing information for car age shifted the model towards no repayment difficulties.' },
    ] }
  const fixture = { model_score:.5, threshold:.5,review_flag:true,model_version:'MODEL-METADATA-123',schema_version:'SCHEMA-987',score_kind:'uncalibrated_model_score',calibrated_probability:false,interpretation:'INTERNAL-DETAIL',input_units:'INTERNAL-UNITS',explanation }
  for (const [score,yes] of [[.499999,false],[.5,true],[.500001,true]]) {
    const html = module.renderAssessmentResult({...fixture,model_score:score,review_flag:yes})
    const text = html.replace(/<[^>]*>/g,' ').replace(/\s+/g,' ')
    assert.ok(text.includes(`Repayment difficulties predicted: ${yes?'Yes':'No'}`))
    assert.ok(text.includes('What influenced this prediction?'))
    assert.ok(text.includes('Missing information for car age'))
    assert.ok(!/[0-9%]/.test(text),text)
    for (const forbidden of ['MODEL-METADATA','SCHEMA-987','INTERNAL','Model score','Review threshold','saabas_tree_path']) assert.ok(!html.includes(forbidden))
  }
  const unavailable = module.renderAssessmentResult({...fixture,explanation:{status:'unavailable',influences:[]}})
  assert.match(unavailable,/Explanation currently unavailable/)
  assert.match(unavailable,/>Yes<\/strong>/)
  assert.ok(!unavailable.includes('Your credit amount'))
  assert.match(unavailable,/Model prediction only; actual repayment outcomes may differ\./)
  assert.ok(!unavailable.includes('These inputs influenced the model'))
  // Actual observed failure: the old running backend returned NO explanation key.
  const legacy = {...fixture}; delete legacy.explanation
  const legacyHtml = module.renderAssessmentResult(legacy)
  assert.match(legacyHtml,/Explanation currently unavailable/)
  assert.match(legacyHtml,/>Yes<\/strong>/)
  assert.match(legacyHtml,/Model prediction only; actual repayment outcomes may differ\./)
  assert.ok(!legacyHtml.includes('These inputs influenced the model'))
  assert.match(module.renderAssessmentResult({...fixture,explanation:{...explanation,influences:[{...explanation.influences[0],direction:'unsupported'}]}}),/Explanation currently unavailable/)
  const noInfluences = module.renderAssessmentResult({...fixture,explanation:{...explanation,influences:[]}})
  assert.match(noInfluences,/No meaningful individual influences/)
  assert.ok(!noInfluences.includes('Your credit amount'))
  assert.ok(!noInfluences.includes('These inputs influenced the model'))
  assert.match(noInfluences,/Model prediction only; actual repayment outcomes may differ\./)
  const actual = await module.renderActualPages()
  assert.ok(!actual.html['/assessment'].includes('Repayment difficulties predicted:'))
  assert.ok(!actual.html['/assessment'].includes('What influenced this prediction?'))
  assert.ok(actual.html['/assessment'].includes('No prediction has been requested.'))
  assert.ok(actual.html['/dashboard'].includes('307,511'))
  assert.ok(actual.html['/model-performance'].includes(actual.performance.performance.final_test.metrics.roc_auc.toFixed(4)))
  console.log('Classification UI fixtures passed: Yes/No, exact boundary, both directions, missing inputs, explanation failure/absent/empty states, no numerical result or metadata, no pre-submit prediction, unchanged numeric dashboards.')
} finally { await vite.close() }
