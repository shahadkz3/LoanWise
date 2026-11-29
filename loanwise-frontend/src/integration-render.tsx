import { Home } from './pages/Home'
import { ApplicationRoutes } from './App'
export { assessmentSteps, stepFields, validateStep, stepForField } from './assessment-steps'
// Node/Vite verification entry only; not imported by the browser application.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { loadAssessment, loadDashboard, loadPerformance, loadQuality, request, ApiError } from './api'
import { Dashboard } from './pages/Dashboard'
import { DataQuality } from './pages/DataQuality'
import { Assessment, AssessmentResult } from './pages/Assessment'
import type { Prediction, DashboardData, QualityData, Envelope } from './types'
import { Performance } from './pages/Performance'
import { About } from './pages/About'
import { makePayload } from './form'
import demo from './data/demo.json'

export { loadAssessment, loadDashboard, loadPerformance, loadQuality, request, ApiError, makePayload, demo }
export function renderHomepage() { return renderToStaticMarkup(<MemoryRouter><Home /></MemoryRouter>) }
export function renderRoute(path: string) { return renderToStaticMarkup(<MemoryRouter initialEntries={[path]}><ApplicationRoutes /></MemoryRouter>) }
export function renderAssessmentResult(result: Prediction) { return renderToStaticMarkup(<AssessmentResult result={result} />) }
export async function renderActualPages() {
  const [dashboard, quality, assessment, performance] = await Promise.all([loadDashboard(), loadQuality(), loadAssessment(), loadPerformance()])
  const render = (component: React.ReactNode) => renderToStaticMarkup(<MemoryRouter>{component}</MemoryRouter>)
  return {
    html: {
      '/dashboard': render(<Dashboard report={dashboard} model={assessment.model} />),
      '/data-quality': render(<DataQuality {...quality} />),
      '/assessment': render(<Assessment {...assessment} />),
      '/model-performance': render(<Performance {...performance} />),
      '/about': render(<About {...assessment} dashboard={dashboard} />),
    },
    dashboard, quality, assessment, performance,
  }
}

export function renderDataQuality(dashboard: Envelope<DashboardData>, quality: Envelope<QualityData>) { return renderToStaticMarkup(<MemoryRouter><DataQuality dashboard={dashboard} quality={quality} /></MemoryRouter>) }
