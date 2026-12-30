import { apiClient, normalizeApiError } from './client'

export async function createJob({ title, description }) {
  try {
    const response = await apiClient.post('/jobs', { title, description }, { timeout: 60000 })
    return response.data
  } catch (error) {
    throw normalizeApiError(error)
  }
}

export async function listJobs({ skip = 0, limit = 20 } = {}) {
  try {
    const response = await apiClient.get('/jobs', { params: { skip, limit } })
    return response.data
  } catch (error) {
    throw normalizeApiError(error)
  }
}

export async function getJob(jobId) {
  try {
    const response = await apiClient.get(`/jobs/${jobId}`)
    return response.data
  } catch (error) {
    throw normalizeApiError(error)
  }
}
