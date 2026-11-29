// Actual running API artifacts rendered through the real Data Quality component.
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'
const root=fileURLToPath(new URL('..',import.meta.url))
const backend=process.env.VITE_API_BASE_URL||'http://127.0.0.1:8000'
assert.ok(['127.0.0.1','localhost'].includes(new URL(backend).hostname))
const vite=await createServer({root,server:{middlewareMode:true,hmr:false,ws:false},appType:'custom'})
try {
  const module=await vite.ssrLoadModule('/src/integration-render.tsx')
  const {dashboard,quality}=await module.loadQuality()
  const data=quality.data.modified_workflow
  assert.equal(data?.status,'available','Restart the existing backend with saved cleaning reports')
  const report=JSON.parse(await readFile(new URL(`../../reports/modified_dataset/cleaning_v1/${data.run_id}/cleaning_report.json`,import.meta.url),'utf8'))
  const original=JSON.parse(await readFile(new URL('../../reports/api/data_quality.json',import.meta.url),'utf8'))
  const legacy=structuredClone(quality);delete legacy.data.modified_workflow;delete legacy.data.active_workflow
  assert.deepEqual(legacy,original)
  assert.equal(data.modified_before.rows,report.raw_rows)
  assert.equal(data.modified_before.original_columns,report.input_columns)
  assert.equal(data.cleaned.unique_applications,report.cleaned_rows)
  for(const row of data.missing_values) {
    assert.equal(row.cleaned_missing_count,report.missing_cleaned[row.column])
    if(row.present_in_raw)assert.equal(row.raw_missing_count,report.missing_raw[row.column])
    else assert.equal(row.raw_missing_count,null)
  }
  const html=module.renderDataQuality(dashboard,quality)
  // StatCard nests sections, so use page-region boundaries for complete population checks.
  const modified=html.slice(html.indexOf('id="modified-before-quality"'),html.indexOf('id="cleaning-results-quality"'))
  const cleaned=html.slice(html.indexOf('id="cleaned-quality"'),html.indexOf('id="original-benchmark-quality"'))
  const historical=html.slice(html.indexOf('id="original-benchmark-quality"'))
  const format=value=>Number(value).toLocaleString('en-US')
  for(const value of [report.raw_rows,report.input_columns,report.exact_duplicate_rows_removed,69,report.missing_totals.raw_all_rows])assert.ok(modified.includes(format(value)))
  for(const value of [report.cleaned_rows,72,report.missing_totals.cleaned])assert.ok(cleaned.includes(format(value)))
  assert.match(historical,/67 columns with missing values|67<\/strong> columns with missing values/)
  for(const [key,value] of Object.entries(data.cleaning))if(typeof value==='number')assert.ok(html.includes(format(value)),key)
  assert.ok(html.includes(data.disclosure))
  assert.match(html,/Imputation is deferred to training-only preprocessing/)
  assert.match(html,/Active cleaned_v1 model|not trained on the cleaned data/)
  assert.match(html,/Currency, payment periods, car-age units/)
  assert.ok(!html.includes('NaN'))
  const unavailable=structuredClone(quality)
  unavailable.data.modified_workflow={status:'unavailable',code:'MODIFIED_QUALITY_ARTIFACTS_UNAVAILABLE',message:'Restore saved reports.',benchmark_context:data.benchmark_context}
  for(const fixture of [unavailable,legacy]) {
    const fallback=module.renderDataQuality(dashboard,fixture)
    assert.match(fallback,/Modified-data reports unavailable/)
    assert.ok(!fallback.includes('id="modified-before-quality"'))
    assert.ok(!fallback.includes('id="cleaned-quality"'))
    assert.match(fallback,/Original-source benchmark/)
  }
  const served=await fetch('http://127.0.0.1:5173/src/pages/DataQuality.tsx')
  assert.equal(served.status,200)
  assert.ok((await served.text()).includes('Modified dataset before cleaning'))
  console.log('Data Quality checks passed: actual running API, all per-column saved counts, unchanged legacy fields, three dataset populations, original 67 versus modified 69 versus cleaned 72, every correction total, honest missing-report/legacy fallback, and current Vite source. Visual browser checks pending.')
} finally {await vite.close()}
