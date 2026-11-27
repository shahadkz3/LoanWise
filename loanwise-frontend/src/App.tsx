import { useEffect, useRef, useState } from 'react'
import { BrowserRouter, Link, Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { API_BASE, loadAssessment, loadDashboard, loadHealth, loadPerformance, loadQuality } from './api'
import { PageBoundary, Resource } from './components'
import { Dashboard } from './pages/Dashboard'
import { DataQuality } from './pages/DataQuality'
import { Assessment } from './pages/Assessment'
import { Performance } from './pages/Performance'
import { About } from './pages/About'
import type { Health } from './types'

const navigation = [
  { path: '/dashboard', label: 'Dashboard', icon: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z' },
  { path: '/data-quality', label: 'Data Quality', icon: 'M4 4h16v16H4z M8 8h8 M8 12h5 M8 16h8' },
  { path: '/assessment', label: 'Applicant Assessment', icon: 'M8 7a4 4 0 1 0 8 0a4 4 0 1 0-8 0 M4 21v-3a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v3' },
  { path: '/model-performance', label: 'Model Performance', icon: 'M4 3v17h17 M8 16v-5 M13 16V7 M18 16V4' },
  { path: '/about', label: 'About the Project', icon: 'M12 8v1 M12 12v5 M12 2a10 10 0 1 0 0 20a10 10 0 1 0 0-20' },
]

function Shell() {
  const location = useLocation(), main = useRef<HTMLElement>(null)
  const [menuOpen, setMenu] = useState(false), [health, setHealth] = useState<Health | null>(null), [healthFailed, setHealthFailed] = useState(false)
  const [healthAttempt, setHealthAttempt] = useState(0)
  useEffect(() => { let current = true; setHealth(null); setHealthFailed(false); loadHealth().then(data => { if (current) setHealth(data) }).catch(() => { if (current) setHealthFailed(true) }); return () => { current = false } }, [healthAttempt, location.pathname])
  useEffect(() => {
    setMenu(false)
    document.title = `${navigation.find(item => item.path === location.pathname)?.label || 'Workspace'} | LoanWise`
    main.current?.focus({ preventScroll: true })
    window.scrollTo(0, 0)
  }, [location.pathname])
  return <div className="app-shell">
    <a className="skip-link" href="#main-content">Skip to content</a>
    <aside className="sidebar"><div className="brand"><Link to="/dashboard" aria-label="LoanWise dashboard"><span>Loan<span className="brand-accent">Wise</span></span><small>Loan review research</small></Link><button className="menu-toggle" aria-expanded={menuOpen} aria-controls="primary-nav" onClick={() => setMenu(!menuOpen)}>{menuOpen ? 'Close menu' : 'Menu'}</button></div>
      <nav id="primary-nav" aria-label="Main navigation" className={menuOpen ? 'open' : ''}><p className="nav-caption">WORKSPACE</p>{navigation.map(item => <NavLink key={item.path} to={item.path} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={item.icon} /></svg>{item.label}</NavLink>)}</nav>
      <div className="sidebar-note"><strong>Research workspace</strong><span>Academic prototype · Local only</span></div>
    </aside>
    <div className="workspace"><div className="topbar"><div><span className="workspace-title">Loan repayment risk</span><span className="topbar-divider" /><span className="muted">Research workspace</span></div><div className="topbar-status"><span className={`connection ${health ? (health.model.ready ? 'ready' : 'caution') : ''}`} aria-live="polite">{health ? (health.model.ready ? 'API connected · model ready' : 'API connected · model unavailable') : healthFailed ? 'API unavailable' : 'Checking API…'}</span><button className="status-recheck" onClick={() => setHealthAttempt(value => value + 1)} aria-label="Recheck API and model availability">Recheck</button><a className="api-link" href={`${API_BASE}/docs`} target="_blank" rel="noreferrer">API docs</a></div></div>
      <main id="main-content" ref={main} tabIndex={-1}><PageBoundary key={location.pathname}><Routes>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<Resource loader={loadDashboard} render={report => <Dashboard report={report} />} />} />
        <Route path="/data-quality" element={<Resource loader={loadQuality} render={data => <DataQuality {...data} />} />} />
        <Route path="/assessment" element={<Resource loader={loadAssessment} render={data => <Assessment {...data} />} />} />
        <Route path="/model-performance" element={<Resource loader={loadPerformance} render={data => <Performance {...data} />} />} />
        <Route path="/about" element={<Resource loader={loadAssessment} render={data => <About {...data} />} />} />
        <Route path="*" element={<div className="error-state"><h1>Page not found</h1><Link className="button primary" to="/dashboard">Go to dashboard</Link></div>} />
      </Routes></PageBoundary></main>
      <footer className="workspace-footer"><span>LoanWise · Academic loan-review support prototype</span><span>Local & unauthenticated · Human review required</span></footer>
    </div>
  </div>
}
export default function App() { return <BrowserRouter><Shell /></BrowserRouter> }
