import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowLeft,
  BriefcaseBusiness,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  HelpCircle,
  Mail,
  MessageSquareText,
  Phone,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  UserRound,
} from 'lucide-react'

import { getCandidateDetail } from '../api/candidatesApi'
import EmptyState from '../components/common/EmptyState'
import ErrorBanner from '../components/common/ErrorBanner'
import StatusBadge from '../components/common/StatusBadge'

function formatScore(score) {
  if (typeof score !== 'number' || !Number.isFinite(score)) return 'Not available'
  return `${score.toFixed(1)} / 100`
}

function formatPercent(value) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return 'Not available'
  return `${value}%`
}

function formatCriterionName(name) {
  if (typeof name !== 'string' || !name) return 'Criterion'
  return name
    .split('_')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ')
}

function DetailCard({ title, icon: Icon, children, className = '' }) {
  return (
    <section
      className={`rounded-xl border border-slate-200 bg-white p-5 shadow-xs sm:p-6 ${className}`}
    >
      <div className="mb-5 flex items-center gap-2.5">
        <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
          <Icon className="h-4.5 w-4.5" aria-hidden="true" />
        </span>
        <h2 className="text-base font-semibold text-slate-900">{title}</h2>
      </div>
      {children}
    </section>
  )
}

function TextList({ items, emptyMessage = 'None listed.' }) {
  if (!Array.isArray(items) || items.length === 0) {
    return <p className="text-sm text-slate-500">{emptyMessage}</p>
  }

  return (
    <ul className="space-y-2">
      {items.map((item, index) => (
        <li key={`${item}-${index}`} className="flex items-start gap-2 text-sm text-slate-700">
          <span
            className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-400"
            aria-hidden="true"
          />
          <span>{item}</span>
        </li>
      ))}
    </ul>
  )
}

function FieldValue({ label, children }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs font-medium text-slate-500">{label}</dt>
      <dd className="mt-1 break-words text-sm font-medium text-slate-800">
        {children || 'Not provided'}
      </dd>
    </div>
  )
}

function ScoreStatus({ status }) {
  const statusContent = {
    scored: {
      icon: CheckCircle2,
      text: 'Scored',
      description: 'Available candidate data was scored against applicable criteria.',
      iconClass: 'text-emerald-600',
    },
    needs_review: {
      icon: AlertTriangle,
      text: 'Needs review',
      description: 'Some candidate details need human verification.',
      iconClass: 'text-amber-600',
    },
    insufficient_data: {
      icon: HelpCircle,
      text: 'Insufficient data',
      description: 'There is not enough verifiable data to produce a score.',
      iconClass: 'text-slate-500',
    },
  }[status]

  if (!statusContent) {
    return <p className="text-sm text-slate-500">Scoring status not available.</p>
  }

  const Icon = statusContent.icon
  return (
    <div className="mt-3 flex items-start gap-2">
      <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${statusContent.iconClass}`} aria-hidden="true" />
      <div>
        <StatusBadge status={status} />
        <p className="mt-1 text-xs text-slate-600">{statusContent.description}</p>
      </div>
    </div>
  )
}

function ScoringBreakdown({ breakdown }) {
  if (!breakdown) {
    return <p className="text-sm text-slate-500">Scoring breakdown not available.</p>
  }

  const criteria = Array.isArray(breakdown.criteria) ? breakdown.criteria : []
  const activeWeight = breakdown.active_weight_total
  const evaluatedWeight = breakdown.evaluated_weight_total
  const coverage =
    typeof activeWeight === 'number' &&
    activeWeight > 0 &&
    typeof evaluatedWeight === 'number'
      ? Math.min(100, Math.max(0, (evaluatedWeight / activeWeight) * 100))
      : 0

  return (
    <div className="space-y-5">
      <div>
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <p className="text-sm font-medium text-slate-700">Evaluated weight coverage</p>
          <p className="text-sm font-semibold tabular-nums text-slate-900">
            {formatPercent(evaluatedWeight)}{' '}
            <span className="font-normal text-slate-500">
              of {formatPercent(activeWeight)} applicable weight
            </span>
          </p>
        </div>
        <div
          className="mt-2 h-2 overflow-hidden rounded-full bg-slate-100"
          role="progressbar"
          aria-label="Evaluated weight coverage"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={coverage}
        >
          <div
            className="h-full rounded-full bg-indigo-600 transition-all"
            style={{ width: `${coverage}%` }}
          />
        </div>
      </div>

      {criteria.length > 0 ? (
        <div className="divide-y divide-slate-100 rounded-lg border border-slate-200">
          {criteria.map((criterion, index) => (
            <article key={`${criterion.name}-${index}`} className="space-y-3 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-slate-900">
                  {formatCriterionName(criterion.name)}
                </h3>
                <StatusBadge status={criterion.status} />
              </div>
              <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
                <div>
                  <dt className="text-xs text-slate-500">Raw score</dt>
                  <dd className="mt-1 font-medium text-slate-800">
                    {typeof criterion.raw_score === 'number'
                      ? formatPercent(criterion.raw_score * 100)
                      : 'Not available'}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Weighted score</dt>
                  <dd className="mt-1 font-medium text-slate-800">
                    {typeof criterion.weighted_score === 'number'
                      ? formatPercent(criterion.weighted_score)
                      : 'Not available'}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Configured weight</dt>
                  <dd className="mt-1 font-medium text-slate-800">
                    {formatPercent(criterion.configured_weight)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Effective weight</dt>
                  <dd className="mt-1 font-medium text-slate-800">
                    {formatPercent(criterion.effective_weight)}
                  </dd>
                </div>
              </dl>
              <p className="text-sm leading-6 text-slate-600">{criterion.details || 'No details provided.'}</p>
              {criterion.requires_human_review && (
                <p className="inline-flex items-center gap-1.5 text-xs font-medium text-amber-800">
                  <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                  Human verification required
                </p>
              )}
            </article>
          ))}
        </div>
      ) : (
        <p className="text-sm text-slate-500">No criterion-level scoring details are available.</p>
      )}

      {Array.isArray(breakdown.missing_data_notes) && breakdown.missing_data_notes.length > 0 && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <h3 className="text-sm font-semibold text-amber-900">Missing data notes</h3>
          <ul className="mt-2 space-y-1.5 text-sm text-amber-900">
            {breakdown.missing_data_notes.map((note, index) => (
              <li key={`${note}-${index}`}>{note}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

function CandidateDetailSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading candidate details">
      <div className="h-44 animate-pulse rounded-xl border border-slate-200 bg-white" />
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="h-72 animate-pulse rounded-xl border border-slate-200 bg-white" />
        <div className="h-72 animate-pulse rounded-xl border border-slate-200 bg-white" />
      </div>
    </div>
  )
}

export default function CandidateDetailPage() {
  const { candidateId } = useParams()
  const [detailState, setDetailState] = useState({
    requestKey: null,
    candidate: null,
    error: '',
    notFound: false,
  })
  const [retryCount, setRetryCount] = useState(0)
  const requestKey = `${candidateId}:${retryCount}`

  useEffect(() => {
    let active = true

    getCandidateDetail(candidateId)
      .then((data) => {
        if (!active) return
        setDetailState({ requestKey, candidate: data, error: '', notFound: false })
      })
      .catch((error) => {
        if (!active) return
        if (error?.status === 404) {
          setDetailState({ requestKey, candidate: null, error: '', notFound: true })
          return
        }
        setDetailState({
          requestKey,
          candidate: null,
          error: error?.message || 'Unable to load candidate details.',
          notFound: false,
        })
      })

    return () => {
      active = false
    }
  }, [candidateId, requestKey])

  const isLoading = detailState.requestKey !== requestKey
  const candidate = isLoading ? null : detailState.candidate
  const loadError = isLoading ? '' : detailState.error
  const isNotFound = !isLoading && detailState.notFound
  const evaluation = candidate?.evaluation
  const match = candidate?.candidate_match
  const report = candidate?.recruitment_report
  const questions = candidate?.interview_questions
  const breakdown = candidate?.score_breakdown

  return (
    <section aria-labelledby="candidate-detail-heading" className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-2">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-indigo-600 hover:text-indigo-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to Jobs
          </Link>
          <h1
            id="candidate-detail-heading"
            className="text-2xl font-bold tracking-tight text-slate-900"
          >
            Candidate Evaluation
          </h1>
          {candidateId && (
            <p className="text-sm text-slate-600">
              Candidate ID: <span className="font-mono text-slate-800">{candidateId}</span>
            </p>
          )}
        </div>
        {candidate && !isLoading && (
          <button
            type="button"
            onClick={() => setRetryCount((count) => count + 1)}
            className="inline-flex items-center gap-1.5 self-start rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-xs transition hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </button>
        )}
      </div>

      {isLoading ? (
        <CandidateDetailSkeleton />
      ) : isNotFound ? (
        <EmptyState
          icon={UserRound}
          title="Candidate not found"
          description="This candidate may have been removed or the ID may be incorrect."
          action={
            <Link
              to="/"
              className="inline-flex items-center rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-semibold text-white transition hover:bg-indigo-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
            >
              Return to Jobs
            </Link>
          }
        />
      ) : loadError ? (
        <ErrorBanner
          title="Could not load candidate details"
          message={loadError}
          onRetry={() => setRetryCount((count) => count + 1)}
        />
      ) : candidate ? (
        <>
          <div className="grid gap-6 xl:grid-cols-12">
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs sm:p-6 xl:col-span-7">
              <div className="flex flex-col gap-5 sm:flex-row sm:items-start">
                <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
                  <UserRound className="h-7 w-7" aria-hidden="true" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-semibold tracking-wide text-indigo-600 uppercase">
                    Candidate profile
                  </p>
                  <h2 className="mt-1 break-words text-xl font-bold text-slate-900">
                    {candidate.full_name || 'Name not provided'}
                  </h2>
                  <dl className="mt-5 grid gap-x-6 gap-y-4 sm:grid-cols-2">
                    <FieldValue label="Email">
                      {candidate.email ? (
                        <a className="text-indigo-700 hover:underline" href={`mailto:${candidate.email}`}>
                          <span className="inline-flex items-center gap-1.5">
                            <Mail className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                            {candidate.email}
                          </span>
                        </a>
                      ) : null}
                    </FieldValue>
                    <FieldValue label="Phone">
                      {candidate.phone ? (
                        <a className="text-indigo-700 hover:underline" href={`tel:${candidate.phone}`}>
                          <span className="inline-flex items-center gap-1.5">
                            <Phone className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                            {candidate.phone}
                          </span>
                        </a>
                      ) : null}
                    </FieldValue>
                    <FieldValue label="Resume">
                      {candidate.resume_filename ? (
                        <span className="inline-flex items-center gap-1.5">
                          <FileText className="h-3.5 w-3.5 shrink-0 text-slate-500" aria-hidden="true" />
                          {candidate.resume_filename}
                        </span>
                      ) : null}
                    </FieldValue>
                    <FieldValue label="Experience">
                      {typeof candidate.experience_years === 'number'
                        ? `${candidate.experience_years} years`
                        : null}
                    </FieldValue>
                  </dl>
                </div>
              </div>
            </section>

            <section className="rounded-xl border border-indigo-100 bg-gradient-to-br from-indigo-50 to-white p-5 shadow-xs sm:p-6 xl:col-span-5">
              <div className="flex items-center gap-2 text-sm font-semibold text-indigo-900">
                <Sparkles className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                Deterministic fit score
              </div>
              <p className="mt-3 text-3xl font-bold tracking-tight text-slate-900 tabular-nums">
                {formatScore(candidate.score)}
              </p>
              <ScoreStatus status={breakdown?.status} />
              {Array.isArray(breakdown?.missing_data_notes) &&
                breakdown.missing_data_notes.length > 0 && (
                  <p className="mt-3 text-xs text-slate-600">
                    {breakdown.missing_data_notes.length} missing-data{' '}
                    {breakdown.missing_data_notes.length === 1 ? 'note' : 'notes'} in the breakdown.
                  </p>
                )}
            </section>
          </div>

          <div className="grid gap-6 xl:grid-cols-12 xl:items-start">
            <div className="space-y-6 xl:col-span-7">
              <DetailCard title="Scoring breakdown" icon={ClipboardCheck}>
                <ScoringBreakdown breakdown={breakdown} />
              </DetailCard>

              <DetailCard title="Candidate evaluation" icon={BriefcaseBusiness}>
                {evaluation ? (
                  <div className="space-y-5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-slate-800">Recommendation</h3>
                      {evaluation.recommendation ? (
                        <StatusBadge status={evaluation.recommendation} />
                      ) : (
                        <span className="text-sm text-slate-500">Not available</span>
                      )}
                    </div>
                    <p className="text-sm leading-6 text-slate-700">
                      {evaluation.overall_assessment || 'Overall assessment not available.'}
                    </p>
                    <div className="grid gap-5 sm:grid-cols-2">
                      <div>
                        <h3 className="mb-2 text-sm font-semibold text-slate-800">Strengths</h3>
                        <TextList items={evaluation.strengths} />
                      </div>
                      <div>
                        <h3 className="mb-2 text-sm font-semibold text-slate-800">Weaknesses</h3>
                        <TextList items={evaluation.weaknesses} />
                      </div>
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-slate-500">Candidate evaluation not available.</p>
                )}
              </DetailCard>

              <DetailCard title="Candidate matching evidence" icon={CheckCircle2}>
                {match ? (
                  <div className="space-y-5">
                    <div className="grid gap-5 sm:grid-cols-2">
                      <div>
                        <h3 className="mb-2 text-sm font-semibold text-slate-800">
                          Matching required skills
                        </h3>
                        <TextList items={match.matching_required_skills} />
                      </div>
                      <div>
                        <h3 className="mb-2 text-sm font-semibold text-slate-800">
                          Matching preferred skills
                        </h3>
                        <TextList items={match.matching_preferred_skills} />
                      </div>
                      <div>
                        <h3 className="mb-2 text-sm font-semibold text-slate-800">
                          Missing required skills
                        </h3>
                        <TextList items={match.missing_required_skills} />
                      </div>
                      <div>
                        <h3 className="mb-2 text-sm font-semibold text-slate-800">Gaps</h3>
                        <TextList items={match.gaps} />
                      </div>
                    </div>
                    <div className="border-t border-slate-100 pt-4">
                      <h3 className="mb-2 text-sm font-semibold text-slate-800">
                        Supporting evidence
                      </h3>
                      <TextList items={match.matching_evidence} />
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-slate-500">Candidate matching evidence not available.</p>
                )}
              </DetailCard>
            </div>

            <div className="space-y-6 xl:col-span-5">
              <DetailCard title="Interview questions" icon={MessageSquareText}>
                {questions ? (
                  <div className="space-y-5">
                    <div>
                      <h3 className="mb-2 text-sm font-semibold text-slate-800">Technical</h3>
                      <TextList items={questions.technical_questions} emptyMessage="No technical questions available." />
                    </div>
                    <div className="border-t border-slate-100 pt-4">
                      <h3 className="mb-2 text-sm font-semibold text-slate-800">HR</h3>
                      <TextList items={questions.hr_questions} emptyMessage="No HR questions available." />
                    </div>
                    <div className="border-t border-slate-100 pt-4">
                      <h3 className="mb-2 text-sm font-semibold text-slate-800">Projects</h3>
                      <TextList items={questions.project_questions} emptyMessage="No project questions available." />
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-slate-500">Interview questions not available.</p>
                )}
              </DetailCard>

              <DetailCard title="Recruitment report" icon={FileText}>
                {report ? (
                  <div className="space-y-5">
                    <div>
                      {report.job_title && (
                        <p className="text-xs font-medium text-slate-500">{report.job_title}</p>
                      )}
                      <p className="mt-1 text-sm leading-6 text-slate-700">
                        {report.executive_summary || 'Executive summary not available.'}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-slate-800">Recommendation</h3>
                      {report.evaluation_recommendation ? (
                        <StatusBadge status={report.evaluation_recommendation} />
                      ) : (
                        <span className="text-sm text-slate-500">Not available</span>
                      )}
                    </div>
                    <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-1">
                      <div>
                        <h3 className="mb-2 text-sm font-semibold text-slate-800">Strengths</h3>
                        <TextList items={report.key_strengths} />
                      </div>
                      <div>
                        <h3 className="mb-2 text-sm font-semibold text-slate-800">Identified gaps</h3>
                        <TextList items={report.identified_gaps} />
                      </div>
                    </div>
                    <div className="border-t border-slate-100 pt-4">
                      <h3 className="mb-2 text-sm font-semibold text-slate-800">Recruiter notes</h3>
                      <TextList items={report.recruiter_notes} />
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-slate-500">Recruitment report not available.</p>
                )}
              </DetailCard>
            </div>
          </div>

          <aside className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
            <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
            <p>
              <span className="font-semibold">Human decision support:</span> RecruitIQ scores and
              recommendations are intended to support human review. They do not automatically
              hire or reject candidates.
            </p>
          </aside>
        </>
      ) : null}
    </section>
  )
}
