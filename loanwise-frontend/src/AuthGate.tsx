import { useNavigate } from 'react-router-dom'
import { useEffect, useState, type ReactNode } from 'react'
import { AUTH_MODE, authConfigurationError, signIn, signOut, userManager } from './auth'

// Single promise survives React StrictMode effect replay; callback is consumed once.
let callback: Promise<unknown> | undefined
export function AuthGate({ children }: { children: ReactNode }) {
  const navigate = useNavigate()
  const [ready, setReady] = useState(false), [message, setMessage] = useState('Checking session…')
  useEffect(() => {
    if (authConfigurationError || AUTH_MODE !== 'cognito') return
    let current = true
    const expired = () => { setReady(false); setMessage('Your session has expired. Sign in again.') }
    window.addEventListener('loanwise-session-expired', expired)
    async function initialize() {
      try {
        const mgr = userManager()
        if (window.location.pathname === new URL(import.meta.env.VITE_AUTH_CALLBACK_URL).pathname) {
          callback ??= mgr.signinRedirectCallback()
          try { await callback } finally { navigate('/dashboard', { replace: true }) }
        }
        const user = await mgr.getUser()
        if (current) { setReady(Boolean(user && !user.expired)); setMessage('Sign in to access LoanWise.') }
      } catch { if (current) setMessage('Sign-in could not be completed. Try signing in again. No session was accepted.') }
    }
    void initialize()
    return () => { current = false; window.removeEventListener('loanwise-session-expired', expired) }
  }, [navigate])
  if (authConfigurationError) return <main className="error-state"><h1>Authentication configuration required</h1><p>{authConfigurationError}</p></main>
  if (AUTH_MODE === 'local-development') return <>{children}</>
  const actionError = () => { setMessage('The authentication service could not be reached. Check configuration and try again.') }
  if (!ready) return <main className="error-state"><h1>LoanWise sign-in</h1><p role="status">{message}</p><button className="button primary" onClick={() => { void signIn().catch(actionError) }}>Sign in with Cognito</button></main>
  return <><div className="auth-session"><span>Authenticated reviewer session</span><button className="button secondary" onClick={() => { setReady(false); setMessage('Signing out…'); void signOut().catch(actionError) }}>Sign out</button></div>{children}</>
}
