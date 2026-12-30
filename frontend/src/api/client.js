import axios from 'axios'

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.trim() || 'http://127.0.0.1:8000'

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    Accept: 'application/json',
  },
})

export function normalizeApiError(error) {
  if (axios.isAxiosError(error)) {
    const status = error.response?.status ?? null
    const detail = error.response?.data?.detail

    if (typeof detail === 'string' && detail.trim()) {
      return { message: detail.trim(), status }
    }

    if (Array.isArray(detail) && detail.length > 0) {
      const firstIssue = detail[0]
      const msg =
        typeof firstIssue?.msg === 'string'
          ? firstIssue.msg
          : 'Request validation failed.'
      return { message: msg, status }
    }

    if (error.code === 'ECONNABORTED') {
      return {
        message: 'The request timed out. Please try again.',
        status,
      }
    }

    if (!error.response) {
      return {
        message: 'Unable to reach the RecruitIQ backend service.',
        status: null,
      }
    }

    return {
      message: error.message || 'An unexpected API error occurred.',
      status,
    }
  }

  return {
    message:
      error instanceof Error
        ? error.message
        : 'An unexpected error occurred.',
    status: null,
  }
}

export async function getBackendHealth() {
  try {
    const response = await apiClient.get('/health', { timeout: 5000 })
    return response.data
  } catch (error) {
    throw normalizeApiError(error)
  }
}
