import { Home } from './pages/Home'
import { Brand, Icon, type IconName } from './design'
import { loadOverview, loadAbout } from './page-loaders'
import { AuthGate } from './AuthGate'
import { AUTH_MODE } from './auth'
import { useEffect, useRef, useState } from 'react'
import { BrowserRouter, Link, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { loadAssessment, loadHealth, request, loadPerformance, loadQuality } from './api'
import { PageBoundary, Resource } from './components'
import { Dashboard } from './pages/Dashboard'
import { DataQuality } from './pages/DataQuality'
import { Assessment } from './pages/Assessment'
import { Performance } from './pages/Performance'
import { About } from './pages/About'
import type { Health, ModelInfo } from './types'

const navigation: { path: string; label: string; icon: IconName }[] = [
  { path: '/dashboard', label: 'Dashboard', icon: 'grid' },
  { path: '/data-quality', label: 'Data Quality', icon: 'data' },
  { path: '/assessment', label: 'Applicant Assessment', icon: 'person' },
  { path: '/model-performance', label: 'Model Performance', icon: 'chart' },
  { path: '/about', label: 'About', icon: 'info' },
]

function Shell() {
  const location = useLocation(), main = useRef<HTMLElement>(null)
  const [menuOpen, setMenu] = useState(false), [health, setHealth] = useState<Health | null>(null), [healthFailed, setHealthFailed] = useState(false)
  const [activeModel,setActiveModel]=useState<ModelInfo | null>(null)
  useEffect(()=>{let current=true; setActiveModel(null); request<ModelInfo>('/model-info').then(value=>{if(current)setActiveModel(value)}).catch(()=>{}); return ()=>{current=false}},[location.pathname])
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
    <aside className="sidebar"><div className="brand"><Brand /><p>Loan Repayment<br />Risk Prediction</p><button className="menu-toggle" aria-expanded={menuOpen} aria-controls="primary-nav" onClick={() => setMenu(!menuOpen)}>{menuOpen ? 'Close menu' : 'Menu'}</button></div>
      <nav id="primary-nav" aria-label="Main navigation" className={menuOpen ? 'open' : ''}>{navigation.map(item => <NavLink key={item.path} to={item.path} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}><Icon name={item.icon} />{item.label}</NavLink>)}</nav>
      <div className="sidebar-note"><Link to="/">Back to homepage <Icon name="arrow" /></Link><span>Academic review support</span></div>
    </aside>
    <div className="workspace"><div className="topbar"><div className="breadcrumbs"><span>Workspace</span><span aria-hidden="true">/</span><strong>{navigation.find(item => item.path === location.pathname)?.label || 'Workspace'}</strong></div><div className="topbar-status"><span className={`connection ${health ? 'ready' : ''}`} aria-live="polite">{health ? 'API connected' : healthFailed ? 'API unavailable' : 'Checking API…'}</span><button className="status-recheck" onClick={() => setHealthAttempt(value => value + 1)} aria-label="Recheck API availability">Recheck</button>{location.pathname !== '/assessment' && <Link className="button primary" to="/assessment">Assess an application <Icon name="arrow" /></Link>}</div></div>
      <main id="main-content" ref={main} tabIndex={-1}><PageBoundary key={location.pathname}><Routes>
        <Route path="/dashboard" element={<Resource loader={loadOverview} render={data => <Dashboard {...data} />} />} />
        <Route path="/data-quality" element={<Resource loader={loadQuality} render={data => <DataQuality {...data} />} />} />
        <Route path="/assessment" element={<Resource loader={loadAssessment} render={data => <Assessment {...data} />} />} />
        <Route path="/model-performance" element={<Resource loader={loadPerformance} render={data => <Performance {...data} />} />} />
        <Route path="/about" element={<Resource loader={loadAbout} render={data => <About {...data} />} />} />
        <Route path="*" element={<div className="error-state"><h1>Page not found</h1><Link className="button primary" to="/dashboard">Go to dashboard</Link></div>} />
      </Routes></PageBoundary></main>
      <p className="benchmark-context">{activeModel ? `Active workflow: ${activeModel.dataset_version || activeModel.model_version}. ${activeModel.dataset_version === 'cleaned_v1' ? 'Cleaned data → saved model → prediction and explanation. Evaluation reuses the previously used test partition.' : 'Original-data benchmark.'}` : 'Active model information unavailable. Check the backend model configuration.'}</p>
      <footer className="workspace-footer"><span>LoanWise · Academic loan-review support prototype</span><span>{AUTH_MODE === 'local-development' ? 'Local unauthenticated development · Human review required' : 'Cognito access · Human review required'}</span></footer>
    </div>
  </div>
}
export function ApplicationRoutes() { return <Routes><Route path="/" element={<Home />} /><Route path="*" element={<AuthGate><Shell /></AuthGate>} /></Routes> }
export default function App() { return <BrowserRouter><ApplicationRoutes /></BrowserRouter> }
