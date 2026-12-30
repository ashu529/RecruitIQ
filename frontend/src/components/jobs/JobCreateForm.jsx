import { useRef, useState } from 'react'
import { Loader2, PlusCircle } from 'lucide-react'

import { createJob } from '../../api/jobsApi'
import ErrorBanner from '../common/ErrorBanner'

export default function JobCreateForm({ onJobCreated }) {
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [fieldErrors, setFieldErrors] = useState({ title: '', description: '' })
  const [apiError, setApiError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const submitLockRef = useRef(false)

  function validateForm() {
    const nextErrors = { title: '', description: '' }
    const trimmedTitle = title.trim()
    const trimmedDescription = description.trim()

    if (!trimmedTitle) {
      nextErrors.title = 'Job title is required.'
    } else if (trimmedTitle.length > 255) {
      nextErrors.title = 'Job title must be 255 characters or fewer.'
    }

    if (!trimmedDescription) {
      nextErrors.description = 'Job description is required.'
    }

    setFieldErrors(nextErrors)
    return !nextErrors.title && !nextErrors.description
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (submitLockRef.current || isSubmitting) {
      return
    }

    setApiError('')
    if (!validateForm()) {
      return
    }

    submitLockRef.current = true
    setIsSubmitting(true)

    try {
      const createdJob = await createJob({
        title: title.trim(),
        description: description.trim(),
      })
      setTitle('')
      setDescription('')
      setFieldErrors({ title: '', description: '' })
      onJobCreated?.(createdJob)
    } catch (error) {
      setApiError(error?.message || 'Failed to create and analyze the job posting.')
    } finally {
      submitLockRef.current = false
      setIsSubmitting(false)
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
    >
      <div className="mb-4">
        <h2 className="text-base font-semibold text-slate-900">Create Job Posting</h2>
        <p className="mt-1 text-xs text-slate-600">
          RecruitIQ extracts structured skills and requirements once for reuse across candidates.
        </p>
      </div>

      {apiError && (
        <div className="mb-4">
          <ErrorBanner
            title="Could not create job"
            message={apiError}
            onDismiss={() => setApiError('')}
          />
        </div>
      )}

      <div className="space-y-4">
        <div>
          <label
            htmlFor="job-title-input"
            className="block text-sm font-medium text-slate-700"
          >
            Job Title <span className="text-rose-600">*</span>
          </label>
          <input
            id="job-title-input"
            name="title"
            type="text"
            maxLength={255}
            required
            disabled={isSubmitting}
            value={title}
            onChange={(e) => {
              setTitle(e.target.value)
              if (fieldErrors.title) {
                setFieldErrors((prev) => ({ ...prev, title: '' }))
              }
            }}
            placeholder="e.g. Senior Backend Engineer"
            aria-invalid={Boolean(fieldErrors.title)}
            aria-describedby={fieldErrors.title ? 'job-title-error' : undefined}
            className="mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-600 focus:ring-2 focus:ring-indigo-600/20 focus:outline-none disabled:bg-slate-50 disabled:text-slate-500"
          />
          {fieldErrors.title && (
            <p id="job-title-error" className="mt-1 text-xs text-rose-600">
              {fieldErrors.title}
            </p>
          )}
        </div>

        <div>
          <label
            htmlFor="job-description-input"
            className="block text-sm font-medium text-slate-700"
          >
            Job Description <span className="text-rose-600">*</span>
          </label>
          <textarea
            id="job-description-input"
            name="description"
            rows={6}
            required
            disabled={isSubmitting}
            value={description}
            onChange={(e) => {
              setDescription(e.target.value)
              if (fieldErrors.description) {
                setFieldErrors((prev) => ({ ...prev, description: '' }))
              }
            }}
            placeholder="Paste required skills, responsibilities, experience, and education requirements..."
            aria-invalid={Boolean(fieldErrors.description)}
            aria-describedby={
              fieldErrors.description ? 'job-description-error' : undefined
            }
            className="mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-600 focus:ring-2 focus:ring-indigo-600/20 focus:outline-none disabled:bg-slate-50 disabled:text-slate-500"
          />
          {fieldErrors.description && (
            <p id="job-description-error" className="mt-1 text-xs text-rose-600">
              {fieldErrors.description}
            </p>
          )}
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
        >
          {isSubmitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              Analyzing &amp; Creating Job...
            </>
          ) : (
            <>
              <PlusCircle className="h-4 w-4" aria-hidden="true" />
              Create Job
            </>
          )}
        </button>
      </div>
    </form>
  )
}
