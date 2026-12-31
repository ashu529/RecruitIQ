import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Calendar, CheckCircle2, RefreshCw, X } from 'lucide-react'

import {
  deleteCandidate,
  listJobCandidates,
  uploadCandidates,
} from '../api/candidatesApi'
import { getJob } from '../api/jobsApi'
import BatchResultBanner from '../components/candidates/BatchResultBanner'
import CandidateRankingTable from '../components/candidates/CandidateRankingTable'
import ResumeUploadZone from '../components/candidates/ResumeUploadZone'
import ErrorBanner from '../components/common/ErrorBanner'
import JobAnalysisCard from '../components/jobs/JobAnalysisCard'

function formatDate(isoString) {
  if (!isoString) return 'Unknown date'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return 'Unknown date'
  return date.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

export default function JobWorkspacePage() {
  const { jobId } = useParams()

  const [job, setJob] = useState(null)
  const [candidates, setCandidates] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState('')

  const [isUploading, setIsUploading] = useState(false)
  const [uploadError, setUploadError] = useState('')
  const [batchResult, setBatchResult] = useState(null)

  const [deletingCandidateId, setDeletingCandidateId] = useState(null)
  const [deleteError, setDeleteError] = useState('')
  const [deleteSuccess, setDeleteSuccess] = useState('')

  const refreshWorkspace = useCallback(async () => {
    setIsLoading(true)
    setLoadError('')
    try {
      const [jobData, candidatesData] = await Promise.all([
        getJob(jobId),
        listJobCandidates(jobId, { skip: 0, limit: 100 }),
      ])
      setJob(jobData)
      setCandidates(Array.isArray(candidatesData) ? candidatesData : [])
    } catch (error) {
      setLoadError(error?.message || 'Unable to load job workspace.')
    } finally {
      setIsLoading(false)
    }
  }, [jobId])

  useEffect(() => {
    let active = true
    Promise.all([
      getJob(jobId),
      listJobCandidates(jobId, { skip: 0, limit: 100 }),
    ])
      .then(([jobData, candidatesData]) => {
        if (!active) return
        setJob(jobData)
        setCandidates(Array.isArray(candidatesData) ? candidatesData : [])
        setLoadError('')
      })
      .catch((error) => {
        if (!active) return
        setLoadError(error?.message || 'Unable to load job workspace.')
      })
      .finally(() => {
        if (!active) return
        setIsLoading(false)
      })

    return () => {
      active = false
    }
  }, [jobId])

  async function handleUpload(files) {
    setIsUploading(true)
    setUploadError('')
    setBatchResult(null)
    setDeleteError('')
    setDeleteSuccess('')
    try {
      const result = await uploadCandidates(jobId, files)
      setBatchResult(result)
      if (result?.successful_count > 0) {
        const refreshed = await listJobCandidates(jobId, { skip: 0, limit: 100 })
        setCandidates(Array.isArray(refreshed) ? refreshed : [])
      }
      return true
    } catch (error) {
      setUploadError(error?.message || 'Failed to upload and evaluate resumes.')
      return false
    } finally {
      setIsUploading(false)
    }
  }

  async function handleDeleteCandidate(candidate) {
    setDeletingCandidateId(candidate.id)
    setDeleteError('')
    setDeleteSuccess('')
    try {
      await deleteCandidate(candidate.id)
      const refreshed = await listJobCandidates(jobId, { skip: 0, limit: 100 })
      setCandidates(Array.isArray(refreshed) ? refreshed : [])
      const displayName = candidate.full_name || candidate.resume_filename || 'Candidate'
      setDeleteSuccess(`Deleted ${displayName}.`)
    } catch (error) {
      setDeleteError(error?.message || 'Failed to delete candidate.')
    } finally {
      setDeletingCandidateId(null)
    }
  }

  return (
    <section aria-labelledby="job-workspace-heading" className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1.5">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-indigo-600 hover:text-indigo-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to Jobs
          </Link>
          <h1
            id="job-workspace-heading"
            className="text-2xl font-bold tracking-tight text-slate-900"
          >
            {job?.title || 'Job Workspace'}
          </h1>
          {job?.created_at && (
            <p className="inline-flex items-center gap-1.5 text-xs text-slate-500">
              <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
              Created {formatDate(job.created_at)}
            </p>
          )}
        </div>

        <button
          type="button"
          onClick={refreshWorkspace}
          disabled={isLoading || isUploading}
          className="inline-flex items-center gap-1.5 self-start rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-xs transition hover:bg-slate-50 disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin' : ''}`}
            aria-hidden="true"
          />
          Refresh
        </button>
      </div>

      {loadError && (
        <ErrorBanner
          title="Could not load job workspace"
          message={loadError}
          onRetry={refreshWorkspace}
        />
      )}

      {isLoading ? (
        <div className="grid gap-6 lg:grid-cols-12" aria-busy="true" aria-label="Loading job workspace">
          <div className="h-72 animate-pulse rounded-xl border border-slate-200 bg-white lg:col-span-5" />
          <div className="h-72 animate-pulse rounded-xl border border-slate-200 bg-white lg:col-span-7" />
        </div>
      ) : (
        job && (
          <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
            <div className="space-y-6 lg:col-span-5">
              <JobAnalysisCard analysis={job.analysis} titleFallback={job.title} />
              <ResumeUploadZone
                onUpload={handleUpload}
                isUploading={isUploading}
                disabled={!job.analysis}
              />
              {!job.analysis && (
                <ErrorBanner
                  title="Job analysis unavailable"
                  message="This job posting does not have a structured analysis yet, so resume evaluation is disabled."
                />
              )}
            </div>

            <div className="space-y-4 lg:col-span-7">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">
                  Ranked Candidates
                </h2>
                <span className="text-xs font-medium text-slate-500">
                  {candidates.length}{' '}
                  {candidates.length === 1 ? 'candidate' : 'candidates'}
                </span>
              </div>

              {uploadError && (
                <ErrorBanner
                  title="Resume evaluation failed"
                  message={uploadError}
                  onDismiss={() => setUploadError('')}
                />
              )}

              <BatchResultBanner
                result={batchResult}
                onDismiss={() => setBatchResult(null)}
              />

              {deleteError && (
                <ErrorBanner
                  title="Could not delete candidate"
                  message={deleteError}
                  onDismiss={() => setDeleteError('')}
                />
              )}

              {deleteSuccess && (
                <div
                  role="status"
                  aria-live="polite"
                  className="flex items-center justify-between gap-3 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900"
                >
                  <div className="flex items-center gap-2.5">
                    <CheckCircle2
                      className="h-4 w-4 shrink-0 text-emerald-600"
                      aria-hidden="true"
                    />
                    <p className="font-medium">{deleteSuccess}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setDeleteSuccess('')}
                    aria-label="Dismiss notification"
                    className="rounded-md p-1 text-emerald-700 transition hover:bg-emerald-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
                  >
                    <X className="h-4 w-4" aria-hidden="true" />
                  </button>
                </div>
              )}

              <CandidateRankingTable
                candidates={candidates}
                onDeleteCandidate={handleDeleteCandidate}
                deletingCandidateId={deletingCandidateId}
              />
            </div>
          </div>
        )
      )}
    </section>
  )
}
