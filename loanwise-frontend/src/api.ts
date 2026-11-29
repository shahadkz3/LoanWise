import { accessToken } from './auth'
import type { DashboardData, Envelope, FeatureContract, FieldError, Health, ModelInfo, Performance, QualityData } from './types'

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(message: string, public status = 0, public fields: FieldError[] = []) { super(message) }
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 15000)
  const cancel = () => controller.abort()
  options.signal?.addEventListener('abort', cancel, { once: true })
  try {
    const token = path === '/health' ? null : await accessToken()
    const response = await fetch(`${API_BASE}${path}`, {
      ...options, signal: controller.signal, credentials: 'omit', cache: 'no-store',
      headers: { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...options.headers, ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    })
    const body = await response.json().catch(() => null)
    if (!response.ok) {
      if (response.status === 401) { window.dispatchEvent(new Event('loanwise-session-expired')); throw new ApiError('Your session is missing or expired. Sign in again.', 401) }
      if (response.status === 403) throw new ApiError('This session does not have access to this resource.', 403)
      if (response.status === 422) throw new ApiError('Please correct the highlighted inputs and try again.', 422, body?.detail instanceof Array ? body.detail : [])
      const code = body?.detail?.code
      const message = code === 'MODEL_UNAVAILABLE' || code === 'INFERENCE_UNAVAILABLE'
        ? 'The frozen model is unavailable. Check the backend model artifacts and model information, then refresh this page.'
        : code === 'REPORT_UNAVAILABLE'
          ? 'The required report is unavailable. Generate the local API reports if needed, then restart the backend and retry.'
          : 'The API could not provide this information. Check the backend terminal and retry.'
      throw new ApiError(message, response.status)
    }
    if (body === null) throw new ApiError('The API returned an empty response. Check the backend and retry.')
    return body as T
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (error instanceof Error && /session|Cognito|authentication|Unauthenticated/.test(error.message)) throw new ApiError(error.message, 401)
    throw new ApiError('Cannot reach the local API. Start the FastAPI backend on 127.0.0.1:8000, check VITE_API_BASE_URL, and retry.')
  } finally {
    clearTimeout(timer)
    options.signal?.removeEventListener('abort', cancel)
  }
}

function available<T extends { status: string }>(value: T): T {
  if (value.status !== 'available' && value.status !== 'ready' && value.status !== 'unavailable') {
    throw new ApiError('The API response has an unsupported state. Check the saved reports and retry.')
  }
  return value
}
export async function loadDashboard() {
  const value = available(await request<Envelope<DashboardData>>('/dashboard'))
  if (!value.data?.statistics?.row_count || !Array.isArray(value.data.target_distribution)) throw new ApiError('Dashboard data is incomplete. Check the backend report artifacts.')
  return value
}
export async function loadQuality() {
  const [dashboard, quality] = await Promise.all([loadDashboard(), request<Envelope<QualityData>>('/data-quality')])
  if (!quality.data?.stage_2 || !quality.data?.stage_3) throw new ApiError('Data-quality reports are incomplete. Check the backend report artifacts.')
  return { dashboard, quality: available(quality) }
}
export async function loadAssessment() {
  const [contract, model] = await Promise.all([request<FeatureContract>('/feature-schema'), request<ModelInfo>('/model-info')])
  if (!Array.isArray(contract.schema?.features) || !Array.isArray(model.selected_features)) throw new ApiError('The input schema is unavailable. Check backend configuration and retry.')
  return { contract, model }
}
export async function loadPerformance() {
  const [performance, model] = await Promise.all([request<Performance>('/model-performance'), request<ModelInfo>('/model-info')])
  if (!performance.final_test?.metrics || !Array.isArray(performance.validation?.comparisons_at_0_5)) throw new ApiError('Performance reports are incomplete. Check backend report artifacts.')
  return { performance: available(performance), model }
}
export const loadHealth = () => request<Health>('/health')
