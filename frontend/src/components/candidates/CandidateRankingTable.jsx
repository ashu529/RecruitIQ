import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  HelpCircle,
  Trash2,
  Users,
} from 'lucide-react'

import EmptyState from '../common/EmptyState'
import StatusBadge from '../common/StatusBadge'

function formatScore(score) {
  if (score === null || score === undefined) return 'N/A'
  return Number(score).toFixed(1)
}

function formatCoverage(breakdown) {
  if (!breakdown) return 'Not available'
  const evaluated = breakdown.evaluated_weight_total ?? 0
  const active = breakdown.active_weight_total ?? 0
  return `${evaluated}% / ${active}%`
}

function ReviewIndicator({ breakdown }) {
  const status = breakdown?.status
  const notesCount = Array.isArray(breakdown?.missing_data_notes)
    ? breakdown.missing_data_notes.length
    : 0

  if (status === 'needs_review') {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-800">
        <AlertTriangle className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
        Human review required{notesCount > 0 ? ` (${notesCount})` : ''}
      </span>
    )
  }

  if (status === 'insufficient_data') {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-700">
        <HelpCircle className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
        Insufficient data
      </span>
    )
  }

  if (status === 'scored') {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
        All criteria verified
      </span>
    )
  }

  return <span className="text-xs text-slate-500">Pending</span>
}

export default function CandidateRankingTable({
  candidates,
  onDeleteCandidate,
  deletingCandidateId = null,
}) {
  const [candidateToDelete, setCandidateToDelete] = useState(null)

  const isDeletingSelected =
    candidateToDelete !== null && deletingCandidateId === candidateToDelete.id

  useEffect(() => {
    if (!candidateToDelete || isDeletingSelected) return

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        setCandidateToDelete(null)
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [candidateToDelete, isDeletingSelected])

  async function handleConfirmDelete() {
    if (!candidateToDelete || !onDeleteCandidate || isDeletingSelected) return
    await onDeleteCandidate(candidateToDelete)
    setCandidateToDelete(null)
  }

  if (!Array.isArray(candidates) || candidates.length === 0) {
    return (
      <EmptyState
        icon={Users}
        title="No candidates evaluated yet"
        description="Upload 1 to 5 PDF resumes to run deterministic scoring, qualitative evaluation, and interview question generation."
      />
    )
  }

  const pendingCandidateName =
    candidateToDelete?.full_name || candidateToDelete?.resume_filename || 'this candidate'

  return (
    <>
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold tracking-wide text-slate-600 uppercase">
              <tr>
                <th scope="col" className="px-4 py-3">
                  Candidate
                </th>
                <th scope="col" className="px-4 py-3">
                  Score &amp; Status
                </th>
                <th scope="col" className="px-4 py-3">
                  Weight Coverage
                </th>
                <th scope="col" className="px-4 py-3">
                  Recommendation
                </th>
                <th scope="col" className="px-4 py-3">
                  Review Check
                </th>
                <th scope="col" className="px-4 py-3 text-right">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {candidates.map((candidate) => {
                const breakdown = candidate.score_breakdown
                const scoringStatus = breakdown?.status || 'insufficient_data'
                const recommendation =
                  candidate.evaluation?.recommendation ||
                  candidate.recruitment_report?.evaluation_recommendation ||
                  null
                const displayName = candidate.full_name || candidate.resume_filename

                return (
                  <tr
                    key={candidate.id}
                    className="transition hover:bg-slate-50/80"
                  >
                    <td className="px-4 py-3.5 align-top">
                      <p className="font-semibold text-slate-900">
                        {displayName}
                      </p>
                      {candidate.full_name && (
                        <p className="mt-0.5 text-xs text-slate-500">
                          {candidate.resume_filename}
                        </p>
                      )}
                    </td>

                    <td className="px-4 py-3.5 align-top">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-slate-900 tabular-nums">
                          {formatScore(candidate.score)}
                        </span>
                        <StatusBadge status={scoringStatus} />
                      </div>
                    </td>

                    <td className="px-4 py-3.5 align-top text-xs font-medium text-slate-700 tabular-nums">
                      {formatCoverage(breakdown)}
                    </td>

                    <td className="px-4 py-3.5 align-top">
                      {recommendation ? (
                        <StatusBadge status={recommendation} />
                      ) : (
                        <span className="text-xs text-slate-500">See detail view</span>
                      )}
                    </td>

                    <td className="px-4 py-3.5 align-top">
                      <ReviewIndicator breakdown={breakdown} />
                    </td>

                    <td className="px-4 py-3.5 text-right align-top">
                      <div className="inline-flex items-center justify-end gap-1">
                        <Link
                          to={`/candidates/${candidate.id}`}
                          className="inline-flex items-center gap-1 rounded-md px-2.5 py-1.5 text-xs font-semibold text-indigo-600 transition hover:bg-indigo-50 hover:text-indigo-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
                        >
                          Inspect
                          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                        </Link>
                        {onDeleteCandidate && (
                          <button
                            type="button"
                            onClick={() => setCandidateToDelete(candidate)}
                            disabled={Boolean(deletingCandidateId)}
                            aria-label={`Delete ${displayName}`}
                            title={`Delete ${displayName}`}
                            className="inline-flex items-center rounded-md p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-700 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rose-600"
                          >
                            <Trash2 className="h-4 w-4" aria-hidden="true" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>

      {candidateToDelete && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-candidate-dialog-title"
          aria-describedby="delete-candidate-dialog-description"
        >
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-rose-100 text-rose-600">
                <AlertTriangle className="h-5 w-5" aria-hidden="true" />
              </div>
              <div className="space-y-1.5">
                <h3
                  id="delete-candidate-dialog-title"
                  className="text-base font-semibold text-slate-900"
                >
                  Delete candidate
                </h3>
                <p
                  id="delete-candidate-dialog-description"
                  className="text-sm text-slate-600"
                >
                  Are you sure you want to delete{' '}
                  <span className="font-semibold text-slate-900">
                    {pendingCandidateName}
                  </span>
                  ? This action is permanent and cannot be undone.
                </p>
              </div>
            </div>

            <div className="mt-6 flex items-center justify-end gap-2.5">
              <button
                type="button"
                onClick={() => setCandidateToDelete(null)}
                disabled={isDeletingSelected}
                className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                disabled={isDeletingSelected}
                className="rounded-lg bg-rose-600 px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-rose-700 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rose-600"
              >
                {isDeletingSelected ? 'Deleting...' : 'Delete permanently'}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
