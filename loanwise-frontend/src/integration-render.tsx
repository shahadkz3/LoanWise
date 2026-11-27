// Node/Vite verification entry only; not imported by the browser application.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { loadAssessment, loadDashboard, loadPerformance, loadQuality, request, ApiError } from './api'
import { Dashboard } from './pages/Dashboard'
import { DataQuality } from './pages/DataQuality'
import { Assessment, AssessmentResult } from './pages/Assessment'
import type { Prediction } from './types'
import { Performance } from './pages/Performance'
import { About } from './pages/About'
import { makePayload } from './form'
import demo from './data/demo.json'

export { loadAssessment, loadDashboard, loadPerformance, loadQuality, request, ApiError, makePayload, demo }
export function renderAssessmentResult(result: Prediction) { return renderToStaticMarkup(<AssessmentResult result={result} />) }
export async function renderActualPages() {
  const [dashboard, quality, assessment, performance] = await Promise.all([loadDashboard(), loadQuality(), loadAssessment(), loadPerformance()])
  const render = (component: React.ReactNode) => renderToStaticMarkup(<MemoryRouter>{component}</MemoryRouter>)
  return {
    html: {
      '/dashboard': render(<Dashboard report={dashboard} />),
      '/data-quality': render(<DataQuality {...quality} />),
      '/assessment': render(<Assessment {...assessment} />),
      '/model-performance': render(<Performance {...performance} />),
      '/about': render(<About {...assessment} />),
    },
    dashboard, quality, assessment, performance,
  }
}
