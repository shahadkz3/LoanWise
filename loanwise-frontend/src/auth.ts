import { UserManager, WebStorageStateStore, InMemoryWebStorage, Log } from 'oidc-client-ts'

Log.setLevel(Log.NONE)
export const AUTH_MODE = import.meta.env.VITE_AUTH_MODE || 'local-development'
const env = import.meta.env
const loopback = typeof window !== 'undefined' && ['127.0.0.1', 'localhost', '[::1]'].includes(window.location.hostname)
export const authConfigurationError =
  !['local-development', 'cognito'].includes(AUTH_MODE) ? 'Unsupported authentication mode.' :
  AUTH_MODE === 'local-development' && (!env.DEV || (typeof window !== 'undefined' && !loopback)) ? 'Unauthenticated mode is permitted only in loopback development. Configure Cognito.' :
  AUTH_MODE === 'cognito' && (!env.VITE_COGNITO_AUTHORITY || !env.VITE_COGNITO_CLIENT_ID || !env.VITE_COGNITO_DOMAIN || !env.VITE_AUTH_CALLBACK_URL || !env.VITE_AUTH_LOGOUT_URL) ? 'Cognito configuration is incomplete. Contact the project administrator.' : null

let manager: UserManager | undefined
export function userManager() {
  if (authConfigurationError || AUTH_MODE !== 'cognito') throw new Error(authConfigurationError || 'Cognito mode is not enabled.')
  if (!manager) {
    const authority = env.VITE_COGNITO_AUTHORITY.replace(/\/$/, '')
    const domain = env.VITE_COGNITO_DOMAIN.replace(/\/$/, '')
    const urls = [authority, domain, env.VITE_AUTH_CALLBACK_URL, env.VITE_AUTH_LOGOUT_URL].map(value => new URL(value))
    if (urls.some(url => url.protocol !== 'https:' && !(env.DEV && url.protocol === 'http:' && ['127.0.0.1', 'localhost'].includes(url.hostname)))) throw new Error('Authentication URLs must use HTTPS (loopback HTTP in development only).')
    manager = new UserManager({
      authority, client_id: env.VITE_COGNITO_CLIENT_ID,
      redirect_uri: env.VITE_AUTH_CALLBACK_URL, post_logout_redirect_uri: env.VITE_AUTH_LOGOUT_URL,
      response_type: 'code', scope: 'openid email', disablePKCE: false,
      automaticSilentRenew: false, loadUserInfo: false,
      // Tokens stay in memory. Only short-lived protocol state survives the redirect.
      userStore: new WebStorageStateStore({ store: new InMemoryWebStorage() }),
      stateStore: new WebStorageStateStore({ store: window.sessionStorage }),
      metadata: { issuer: authority, authorization_endpoint: `${domain}/oauth2/authorize`,
        token_endpoint: `${domain}/oauth2/token`, jwks_uri: `${authority}/.well-known/jwks.json`,
        end_session_endpoint: `${domain}/logout` },
    })
    manager.events.addAccessTokenExpired(() => { void manager?.removeUser(); window.dispatchEvent(new Event('loanwise-session-expired')) })
  }
  return manager
}
export async function accessToken() {
  if (authConfigurationError) throw new Error(authConfigurationError)
  if (AUTH_MODE === 'local-development') return null
  const user = await userManager().getUser()
  if (!user || user.expired) {
    window.dispatchEvent(new Event('loanwise-session-expired'))
    throw new Error('Your session has expired. Sign in again.')
  }
  return user.access_token
}
export async function signIn() {
  const nonce = crypto.randomUUID()
  await userManager().clearStaleState()
  // Library generates/verifies state, S256 PKCE and validates returned nonce.
  return userManager().signinRedirect({ nonce })
}
export async function signOut() {
  const mgr = userManager()
  await mgr.removeUser()
  // Cognito uses logout_uri rather than the standard post_logout_redirect_uri.
  const url = new URL(`${env.VITE_COGNITO_DOMAIN.replace(/\/$/, '')}/logout`)
  url.searchParams.set('client_id', env.VITE_COGNITO_CLIENT_ID)
  url.searchParams.set('logout_uri', env.VITE_AUTH_LOGOUT_URL)
  window.location.assign(url.toString())
}
