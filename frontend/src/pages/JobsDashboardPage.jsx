import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, Briefcase, Calendar, RefreshCw } from 'lucide-react'

import { listJobs } from '../api/jobsApi'
import EmptyState from '../components/common/EmptyState'
import ErrorBanner from '../components/common/ErrorBanner'
import JobAnalysisCard from '../components/jobs/JobAnalysisCard'
import JobCreateForm from '../components/jobs/JobCreateForm'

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

export default function JobsDashboardPage() {
  const navigate = useNavigate()
  const [jobs, setJobs] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [latestCreatedJob, setLatestCreatedJob] = useState(null)

  const fetchJobs = useCallback(async () => {
    setIsLoading(true)
    setLoadError('')
    try {
      const data = await listJobs({ skip: 0, limit: 50 })
      setJobs(Array.isArray(data) ? data : [])
    } catch (error) {
      setLoadError(error?.message || 'Unable to load job postings.')
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    listJobs({ skip: 0, limit: 50 })
      .then((data) => {
        if (!active) return
        setJobs(Array.isArray(data) ? data : [])
        setLoadError('')
      })
      .catch((error) => {
        if (!active) return
        setLoadError(error?.message || 'Unable to load job postings.')
      })
      .finally(() => {
        if (!active) return
        setIsLoading(false)
      })

    return () => {
      active = false
    }
  }, [])

  function handleJobCreated(newJob) {
    setLatestCreatedJob(newJob)
    setJobs((prev) => [newJob, ...prev.filter((item) => item.id !== newJob.id)])
  }

  return (
    <section aria-labelledby="jobs-dashboard-heading" className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1
            id="jobs-dashboard-heading"
            className="text-2xl font-bold tracking-tight text-slate-900"
          >
            Jobs Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Create job postings, inspect structured requirements, and evaluate candidates.
          </p>
        </div>

        <button
          type="button"
          onClick={fetchJobs}
          disabled={isLoading}
          className="inline-flex items-center gap-1.5 self-start rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-xs transition hover:bg-slate-50 disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin' : ''}`}
            aria-hidden="true"
          />
          Refresh Jobs
        </button>
      </div>

      <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
        <div className="space-y-6 lg:col-span-5">
          <JobCreateForm onJobCreated={handleJobCreated} />

          {latestCreatedJob && (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold tracking-wide text-emerald-700 uppercase">
                  Job Created &amp; Analyzed
                </p>
                <Link
                  to={`/jobs/${latestCreatedJob.id}`}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
                >
                  Open Job Workspace
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </div>
              <JobAnalysisCard
                analysis={latestCreatedJob.analysis}
                titleFallback={latestCreatedJob.title}
              />
            </div>
          )}
        </div>

        <div className="space-y-4 lg:col-span-7">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">
              Active Job Postings
            </h2>
            {!isLoading && !loadError && (
              <span className="text-xs font-medium text-slate-500">
                {jobs.length} {jobs.length === 1 ? 'job' : 'jobs'}
              </span>
            )}
          </div>

          {loadError && (
            <ErrorBanner
              title="Failed to load jobs"
              message={loadError}
              onRetry={fetchJobs}
            />
          )}

          {isLoading ? (
            <div className="space-y-3" aria-busy="true" aria-label="Loading jobs">
              {[0, 1, 2].map((item) => (
                <div
                  key={item}
                  className="animate-pulse rounded-xl border border-slate-200 bg-white p-5"
                >
                  <div className="h-5 w-1/2 rounded bg-slate-200" />
                  <div className="mt-2 h-3.5 w-1/4 rounded bg-slate-100" />
                  <div className="mt-4 flex gap-2">
                    <div className="h-6 w-16 rounded bg-slate-100" />
                    <div className="h-6 w-20 rounded bg-slate-100" />
                    <div className="h-6 w-14 rounded bg-slate-100" />
                  </div>
                </div>
              ))}
            </div>
          ) : !loadError && jobs.length === 0 ? (
            <EmptyState
              icon={Briefcase}
              title="No job postings yet"
              description="Use the Create Job form to analyze a job description and start evaluating candidate resumes."
            />
          ) : (
            <ul className="space-y-3">
              {jobs.map((job) => {
                const skills = Array.isArray(job.required_skills)
                  ? job.required_skills
                  : []
                const visibleSkills = skills.slice(0, 6)
                const remainingSkills = skills.length - visibleSkills.length

                return (
                  <li key={job.id}>
                    <button
                      type="button"
                      onClick={() => navigate(`/jobs/${job.id}`)}
                      className="group w-full rounded-xl border border-slate-200 bg-white p-5 text-left shadow-xs transition hover:border-indigo-300 hover:shadow-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
                    >
                      <div className="flex items-start justify-between gap-4">
                        <div>
                          <h3 className="text-base font-semibold text-slate-900 group-hover:text-indigo-700">
                            {job.title}
                          </h3>
                          <p className="mt-1 inline-flex items-center gap-1.5 text-xs text-slate-500">
                            <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                            Created {formatDate(job.created_at)}
                          </p>
                        </div>
                        <span className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 group-hover:translate-x-0.5 transition-transform">
                          Open
                          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                        </span>
                      </div>

                      {visibleSkills.length > 0 ? (
                        <div className="mt-3.5 flex flex-wrap gap-1.5">
                          {visibleSkills.map((skill, idx) => (
                            <span
                              key={`${job.id}-${skill}-${idx}`}
                              className="inline-flex items-center rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700"
                            >
                              {skill}
                            </span>
                          ))}
                          {remainingSkills > 0 && (
                            <span className="inline-flex items-center rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                              +{remainingSkills} more
                            </span>
                          )}
                        </div>
                      ) : (
                        <p className="mt-3 text-xs text-slate-500">
                          No required skills extracted
                        </p>
                      )}
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      </div>
    </section>
  )
}
