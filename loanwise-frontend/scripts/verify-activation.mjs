import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {fileURLToPath} from 'node:url'
import {createServer} from 'vite'
const root=fileURLToPath(new URL('..',import.meta.url))
const vite=await createServer({root,server:{middlewareMode:true,hmr:false,ws:false},appType:'custom'})
try {
 const module=await vite.ssrLoadModule('/src/integration-render.tsx')
 const actual=await module.renderActualPages()
 const model=actual.assessment.model
 assert.equal(model.dataset_version,'cleaned_v1')
 const saved=JSON.parse(await readFile(new URL('../../reports/cleaned_v1/final_test_metrics.json',import.meta.url),'utf8'))
 assert.deepEqual(actual.performance.performance.final_test.metrics,saved.test)
 const performance=actual.html['/model-performance']
 for(const value of [saved.test.average_precision,saved.test.roc_auc,saved.test.f1])assert.ok(performance.includes(value.toFixed(6)))
 for(const value of [saved.test.precision,saved.test.recall])assert.ok(performance.includes((value*100).toFixed(4)+'%'))
 for(const key of ['tn','fp','fn','tp','flagged_count'])assert.ok(performance.includes(saved.test[key].toLocaleString('en-US')))
 assert.ok(performance.includes('Evaluation on the previously used test partition.'))
 assert.ok(performance.includes('cleaned-v1-test-precision-recall.png'))
 assert.ok(!performance.includes('The saved curve image does not match'))
 assert.ok(actual.html['/dashboard'].includes('Modified raw rows'))
 assert.ok(actual.html['/dashboard'].includes('Cleaned unique applications'))
 assert.ok(actual.html['/dashboard'].includes('Engineered employment indicator'))
 assert.ok(actual.html['/about'].includes('training-only preprocessing'))
 assert.ok(actual.html['/about'].includes('deliberately introduced'))
 assert.ok(actual.html['/data-quality'].includes('Active cleaned_v1'))
 for(const [filename,expected] of [['demo.json',true],['demo-no.json',false]]) {
  const demo=JSON.parse(await readFile(new URL('../src/data/'+filename,import.meta.url),'utf8'))
  const built=module.makePayload(actual.assessment.contract.schema.features,Object.fromEntries(Object.entries(demo).map(([key,value])=>[key,String(value)])))
  assert.deepEqual(built.errors,{})
  const result=await module.request('/predict',{method:'POST',body:JSON.stringify(built.payload)})
  assert.equal(result.model_version,model.model_version);assert.equal(result.review_flag,expected)
  assert.equal(result.explanation.status,'available')
  const html=module.renderAssessmentResult(result)
  const text=html.replace(/<[^>]*>/g,' ').replace(/\s+/g,' ')
  assert.ok(text.includes(`Repayment difficulties predicted: ${expected?'Yes':'No'}`))
  assert.ok(!/[0-9%]/.test(text))
  assert.ok(!html.includes(model.model_version))
  for(const influence of result.explanation.influences)assert.ok(html.includes(influence.description))
 }
 const assessmentSource=await readFile(new URL('../src/pages/Assessment.tsx',import.meta.url),'utf8')
 const loader=assessmentSource.slice(assessmentSource.indexOf('function loadDemo'),assessmentSource.indexOf('async function submit'))
 assert.ok(loader.includes('setResult(null)'))
 assert.ok(!loader.includes('request('))
 assert.ok(actual.html['/assessment'].includes('Load alternative demo'))
 assert.ok(!actual.html['/assessment'].includes('Repayment difficulties predicted:'))
 console.log('Activation checks passed: saved cleaned_v1 metrics/rounding/chart, explicit Dashboard populations, Data Quality distinctions, active About workflow, real synthetic Yes and No with computed influences, no numeric result details, and input-only demo loaders. Browser visual/interaction review pending.')
} finally {await vite.close()}
