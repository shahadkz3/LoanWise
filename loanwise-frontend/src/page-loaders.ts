import { loadAssessment, loadDashboard } from './api'
export async function loadOverview() {
  const [report, assessment] = await Promise.all([loadDashboard(), loadAssessment()])
  return { report, model: assessment.model }
}
export async function loadAbout() {
  const [assessment, dashboard] = await Promise.all([loadAssessment(), loadDashboard()])
  return { ...assessment, dashboard }
}
