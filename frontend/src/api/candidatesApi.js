import { apiClient, normalizeApiError } from './client'

export async function uploadCandidates(jobId, files) {
  const formData = new FormData()
  for (const file of files) {
    formData.append('files', file)
  }

  try {
    const response = await apiClient.post(`/jobs/${jobId}/candidates`, formData, {
      timeout: 120000,
    })
    return response.data
  } catch (error) {
    throw normalizeApiError(error)
  }
}

export async function listJobCandidates(jobId, { skip = 0, limit = 20 } = {}) {
  try {
    const response = await apiClient.get(`/jobs/${jobId}/candidates`, {
      params: { skip, limit },
    })
    return response.data
  } catch (error) {
    throw normalizeApiError(error)
  }
}

export async function getCandidateDetail(candidateId) {
  try {
    const response = await apiClient.get(`/candidates/${candidateId}`)
    return response.data
  } catch (error) {
    throw normalizeApiError(error)
  }
}

export async function deleteCandidate(candidateId) {
  try {
    await apiClient.delete(`/candidates/${candidateId}`)
  } catch (error) {
    throw normalizeApiError(error)
  }
}
