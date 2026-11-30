// Six-page local showcase check. No remote services, login, containers or model changes.
import assert from 'node:assert/strict'
import {readFile,mkdir,writeFile} from 'node:fs/promises'
import {fileURLToPath} from 'node:url'
import {createServer} from 'vite'
const root=fileURLToPath(new URL('..',import.meta.url))
const backend=process.env.VITE_API_BASE_URL||'http://127.0.0.1:8000'
const frontend=process.env.FRONTEND_URL||'http://127.0.0.1:5173'
for(const value of [backend,frontend])assert.ok(['127.0.0.1','localhost'].includes(new URL(value).hostname),'Showcase check must remain local')
const realFetch=globalThis.fetch
let backendRequests=0
// Fail instead of contacting an OIDC/remote endpoint or silently adding credentials.
globalThis.fetch=async(input,options={})=>{
 const url=new URL(typeof input==='string'?input:input.url||String(input))
 assert.ok(['127.0.0.1','localhost'].includes(url.hostname),'No external service is required for this verification')
 assert.equal(new Headers(options.headers).has('authorization'),false,'Local showcase must not require a bearer token')
 if(url.origin===new URL(backend).origin)backendRequests++
 return realFetch(input,options)
}
const vite=await createServer({root,server:{middlewareMode:true,hmr:false,ws:false},appType:'custom'})
try {
 const module=await vite.ssrLoadModule('/src/integration-render.tsx')
 const before=backendRequests
 const home=module.renderHomepage()
 assert.equal(backendRequests,before,'Public homepage must not request the backend')
 assert.match(home,/<h1>/)
 const actual=await module.renderActualPages()
 assert.equal(actual.assessment.model.authentication_implemented,false,'Running backend must use local unauthenticated mode')
 assert.equal(actual.assessment.model.dataset_version,'cleaned_v1')
 const auth=await vite.ssrLoadModule('/src/auth.ts')
 assert.equal(auth.AUTH_MODE,'local-development');assert.equal(auth.authConfigurationError,null)
 assert.equal(await auth.accessToken(),null)
 const pages={'/':home,...actual.html};assert.equal(Object.keys(pages).length,6)
 for(const [route,html] of Object.entries(pages)) {
  assert.match(html,/<h1>/);assert.ok(!html.includes('NaN'))
  const response=await fetch(frontend+route);assert.equal(response.status,200,route)
  assert.match(await response.text(),/id="root"/)
  assert.ok(!module.renderRoute(route).includes('Authentication configuration required'))
 }
 const examples=[]
 for(const [filename,yes] of [['demo.json',true],['demo-no.json',false]]) {
  const values=JSON.parse(await readFile(new URL('../src/data/'+filename,import.meta.url),'utf8'))
  const form=Object.fromEntries(Object.entries(values).map(([key,value])=>[key,String(value)]))
  for(let step=0;step<3;step++)assert.deepEqual(module.validateStep(actual.assessment.contract.schema.features,form,step),{})
  const built=module.makePayload(actual.assessment.contract.schema.features,form);assert.deepEqual(built.errors,{})
  const result=await module.request('/predict',{method:'POST',body:JSON.stringify(built.payload)})
  assert.equal(result.review_flag,yes);assert.equal(result.model_version,actual.assessment.model.model_version)
  assert.equal(result.explanation.status,'available');assert.ok(result.explanation.influences.length>0)
  const html=module.renderAssessmentResult(result)
  const text=html.replace(/<[^>]*>/g,' ').replace(/\s+/g,' ')
  assert.ok(text.includes(`Repayment difficulties predicted: ${yes?'Yes':'No'}`))
  assert.ok(!/[0-9%]/.test(text),'No numerical prediction details in result card')
  for(const influence of result.explanation.influences)assert.ok(html.includes(influence.description))
  examples.push({synthetic_example:filename,classification:yes?'Yes':'No',influences:result.explanation.influences.length})
 }
 assert.ok(actual.html['/data-quality'].includes('deliberately introduced'))
 assert.ok(actual.html['/model-performance'].includes('previously used test partition'))
 const summary={routes:Object.keys(pages),six_pages_actual_api_react_rendered:true,six_refresh_urls_http_200:true,public_homepage_independent:true,backend_authentication_implemented:false,frontend_mode:'local-development',bearer_tokens_required:false,external_service_requests:0,model_version:actual.assessment.model.model_version,examples,browser_visual_interaction_checks:'Pending: no browser-control tool available; HTTP/SSR are not browser visual or click checks.'}
 await mkdir(new URL('../.verification/',import.meta.url),{recursive:true})
 await writeFile(new URL('../.verification/showcase.json',import.meta.url),JSON.stringify(summary,null,2)+'\n')
 console.log(JSON.stringify(summary,null,2))
} finally {globalThis.fetch=realFetch;await vite.close()}
