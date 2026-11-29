import { Component, useEffect, useState, type ReactNode, type ErrorInfo } from 'react'
import { Link } from 'react-router-dom'
import type { Statistic } from './types'
import { Icon, type IconName } from './design'

export const number = (value: number) => new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 }).format(value)
export const percent = (value: number, digits = 2) => `${value.toFixed(digits)}%`
export const fraction = (value: number) => value.toFixed(4)

export function Heading({ eyebrow, title, children, action }: { eyebrow: string; title: string; children: ReactNode; action?: ReactNode }) {
  return <header className="page-heading"><div><p className="eyebrow">{eyebrow}</p><h1>{title}</h1><p className="lede">{children}</p></div>{action && <div className="heading-action">{action}</div>}</header>
}
export function Card({ title, subtitle, children, className = '' }: { title?: string; subtitle?: string; children: ReactNode; className?: string }) {
  return <section className={`card ${className}`}>{title && <div className="card-heading"><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>}{children}</section>
}
export function Notice({ children, tone = 'info' }: { children: ReactNode; tone?: 'info' | 'warning' | 'error' }) {
  return <div className={`notice ${tone}`}>{children}</div>
}
export function StatCard({ title, value, detail, accent = false, icon = 'layers' }: { title: string; value: string; detail: string; accent?: boolean; icon?: IconName }) {
  return <section className={`stat-card ${accent ? 'accent' : ''}`}><span className="icon-tile"><Icon name={icon} /></span><div><strong>{value}</strong><p>{title}</p><span>{detail}</span></div></section>
}
export function SourceNote({ generated, children }: { generated?: string; children: ReactNode }) {
  return <p className="source-note">{children}{generated && <> · Report generated {new Date(generated).toLocaleString('en-GB', { timeZone: 'Asia/Dubai' })} (Dubai)</>}</p>
}
export function TechnicalDetails({ children, label }: { children: ReactNode; label?: string }) {
  return <details className="technical-details"><summary aria-label={label}>Technical details</summary><div className="technical-content">{children}</div></details>
}
export function Denominator({ stat }: { stat: Statistic }) {
  return <span>Denominator: {number(stat.denominator.value)} {stat.denominator.unit.replaceAll('_', ' ')}.</span>
}
export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty-state"><h3>No results available</h3><p>{children}</p></div>
}
export function Resource<T>({ loader, render }: { loader: () => Promise<T>; render: (data: T) => ReactNode }) {
  const [state, setState] = useState<{ data?: T; error?: string; loading: boolean }>({ loading: true })
  const [attempt, retry] = useState(0)
  useEffect(() => {
    let current = true
    setState({ loading: true })
    loader().then(data => { if (current) setState({ data, loading: false }) })
      .catch((error: unknown) => { if (current) setState({ error: error instanceof Error ? error.message : 'Information is unavailable. Retry after checking the backend.', loading: false }) })
    return () => { current = false }
  }, [loader, attempt])
  if (state.loading) return <div className="load-state" role="status"><span className="loader" />Loading…</div>
  if (state.error) return <section className="error-state" role="alert"><h1>Information is unavailable</h1><p>{state.error}</p><button className="button primary" onClick={() => retry(attempt + 1)}>Try again</button></section>
  if (state.data === undefined) return <Empty>The API did not provide a result. Check the backend and refresh.</Empty>
  return render(state.data)
}
export class PageBoundary extends Component<{ children: ReactNode }, { error: boolean }> {
  state = { error: false }
  static getDerivedStateFromError() { return { error: true } }
  componentDidCatch(_error: Error, _info: ErrorInfo) { /* Do not log submitted values or application state. */ }
  render() {
    if (this.state.error) return <div className="error-state" role="alert"><h1>This page could not be displayed</h1><p>Check the API response and refresh. Your submitted inputs are not saved.</p><button className="button" onClick={() => window.location.reload()}>Refresh page</button></div>
    return this.props.children
  }
}
export function AssessmentLink() { return <Link className="button primary" to="/assessment">Assess an application</Link> }
