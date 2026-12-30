import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, UserCheck } from 'lucide-react'

import EmptyState from '../components/common/EmptyState'

export default function CandidateDetailPage() {
  const { candidateId } = useParams()

  return (
    <section aria-labelledby="candidate-detail-heading" className="space-y-6">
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
        <p className="text-sm text-slate-600">
          Candidate ID: <span className="font-mono text-slate-800">{candidateId}</span>
        </p>
      </div>

      <EmptyState
        icon={UserCheck}
        title="Candidate Detail ready for Phase 8.4"
        description="Explainable score breakdowns, qualitative evaluation, interview questions, and recruitment reports will appear here."
      />
    </section>
  )
}
