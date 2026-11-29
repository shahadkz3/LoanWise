// Controlled browser primitives and OIDC fixtures; no AWS or browser-test claim.
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { User } from 'oidc-client-ts'
const originalFetch = globalThis.fetch
const events = new EventTarget()
let redirected
const storage = new Map()
globalThis.window = {
  location: { hostname: '127.0.0.1', origin: 'http://127.0.0.1:5173', pathname: '/dashboard',
    assign: url => { redirected = url; queueMicrotask(() => events.dispatchEvent(new Event('pageshow'))) }, replace: url => { redirected = url } },
  sessionStorage: { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value),
    removeItem: key => storage.delete(key), key: n => [...storage.keys()][n], get length() { return storage.size } },
  addEventListener: events.addEventListener.bind(events), removeEventListener: events.removeEventListener.bind(events),
  dispatchEvent: events.dispatchEvent.bind(events), top: null, self: null,
}
window.top = window; window.self = window
async function server(mode, production = false, incomplete = false) {
  return createServer({ configFile: false, server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom',
    define: { 'import.meta.env.DEV': JSON.stringify(!production),
      'import.meta.env.VITE_AUTH_MODE': JSON.stringify(mode),
      'import.meta.env.VITE_COGNITO_AUTHORITY': JSON.stringify(incomplete ? '' : 'https://cognito-idp.eu-west-1.amazonaws.com/eu-west-1_Fixture'),
      'import.meta.env.VITE_COGNITO_CLIENT_ID': JSON.stringify('fixtureclient'),
      'import.meta.env.VITE_COGNITO_DOMAIN': JSON.stringify('https://fixture.auth.eu-west-1.amazoncognito.com'),
      'import.meta.env.VITE_AUTH_CALLBACK_URL': JSON.stringify('http://127.0.0.1:5173/auth/callback'),
      'import.meta.env.VITE_AUTH_LOGOUT_URL': JSON.stringify('http://127.0.0.1:5173/') } })
}
let vite = await server('cognito')
try {
  const auth = await vite.ssrLoadModule('/src/auth.ts')
  assert.equal(auth.authConfigurationError, null)
  const manager = auth.userManager()
  // Real library creates PKCE challenge, nonce and state; intercept navigation only.
  await auth.signIn()
  const authorize = new URL(redirected)
  for (const name of ['state', 'nonce', 'code_challenge']) assert.ok(authorize.searchParams.get(name))
  assert.equal(authorize.searchParams.get('response_type'), 'code')
  assert.equal(authorize.searchParams.get('code_challenge_method'), 'S256')
  assert.ok(storage.size > 0, 'Protocol state survives authorization redirect')
  await assert.rejects(manager.signinRedirectCallback('http://127.0.0.1:5173/auth/callback?code=fixture&state=unknown'), /state/i)
  const token = 'controlled-fixture-access-token'
  await manager.storeUser(new User({ access_token: token, token_type: 'Bearer', expires_at: Math.floor(Date.now()/1000)+300, profile: { sub: 'fixture', iss: manager.settings.authority, aud: 'fixtureclient', exp: Math.floor(Date.now()/1000)+300, iat: Math.floor(Date.now()/1000) } }))
  let sent
  globalThis.fetch = async (url, options) => { sent = options.headers; return new Response('{"ok":true}', { status: 200 }) }
  const api = await vite.ssrLoadModule('/src/api.ts')
  await api.request('/dashboard')
  assert.equal(sent.Authorization, `Bearer ${token}`)
  await api.request('/health')
  assert.equal(sent.Authorization, undefined)
  let expired = false
  window.addEventListener('loanwise-session-expired', () => { expired = true })
  await manager.removeUser()
  await assert.rejects(auth.accessToken(), /session has expired/)
  assert.ok(expired)
  await auth.signOut()
  const logout = new URL(redirected)
  assert.equal(logout.pathname, '/logout')
  assert.equal(logout.searchParams.get('logout_uri'), 'http://127.0.0.1:5173/')
  assert.equal(logout.searchParams.get('client_id'), 'fixtureclient')
  console.log('OIDC fixture checks passed: PKCE/state/nonce request, bearer attachment, public health, expired session and Cognito logout URL.')
} finally { await vite.close(); globalThis.fetch = originalFetch }
for (const [mode, production, incomplete] of [['local-development', true, false], ['cognito', true, true]]) {
  vite = await server(mode, production, incomplete)
  try {
    const auth = await vite.ssrLoadModule('/src/auth.ts')
    assert.ok(auth.authConfigurationError)
    await assert.rejects(auth.accessToken())
  } finally { await vite.close() }
}
console.log('Frontend fail-closed checks passed: production development bypass and missing Cognito configuration rejected.')
