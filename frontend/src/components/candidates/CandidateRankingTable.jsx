import { Link } from 'react-router-dom'
import { AlertTriangle, ArrowRight, CheckCircle2, HelpCircle, Users } from 'lucide-react'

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

export default function CandidateRankingTable({ candidates }) {
  if (!Array.isArray(candidates) || candidates.length === 0) {
    return (
      <EmptyState
        icon={Users}
        title="No candidates evaluated yet"
        description="Upload 1 to 5 PDF resumes to run deterministic scoring, qualitative evaluation, and interview question generation."
      />
    )
  }

  return (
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
                Details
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

              return (
                <tr
                  key={candidate.id}
                  className="transition hover:bg-slate-50/80"
                >
                  <td className="px-4 py-3.5 align-top">
                    <p className="font-semibold text-slate-900">
                      {candidate.full_name || candidate.resume_filename}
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
                    <Link
                      to={`/candidates/${candidate.id}`}
                      className="inline-flex items-center gap-1 rounded-md px-2.5 py-1.5 text-xs font-semibold text-indigo-600 transition hover:bg-indigo-50 hover:text-indigo-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
                    >
                      Inspect
                      <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </Link>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
