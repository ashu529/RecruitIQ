import {
  Award,
  Briefcase,
  CheckCircle2,
  Clock,
  GraduationCap,
  ListChecks,
} from 'lucide-react'

function SkillTagList({ items, variant = 'required', emptyLabel = 'None specified' }) {
  if (!Array.isArray(items) || items.length === 0) {
    return <p className="text-xs text-slate-500">{emptyLabel}</p>
  }

  const tagClasses =
    variant === 'required'
      ? 'bg-indigo-50 text-indigo-700 ring-indigo-200'
      : 'bg-slate-100 text-slate-700 ring-slate-200'

  return (
    <ul className="flex flex-wrap gap-1.5">
      {items.map((skill, idx) => (
        <li
          key={`${skill}-${idx}`}
          className={`inline-flex items-center rounded-md px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${tagClasses}`}
        >
          {skill}
        </li>
      ))}
    </ul>
  )
}

export default function JobAnalysisCard({ analysis, titleFallback }) {
  if (!analysis) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-600">
        Structured job analysis is not available for this posting yet.
      </div>
    )
  }

  const displayTitle = analysis.job_title || titleFallback || 'Untitled Role'
  const experienceText =
    analysis.minimum_experience_years !== null &&
    analysis.minimum_experience_years !== undefined
      ? `${analysis.minimum_experience_years} ${
          analysis.minimum_experience_years === 1 ? 'year' : 'years'
        } minimum`
      : 'Not specified'

  return (
    <article className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
        <div>
          <p className="text-xs font-semibold tracking-wide text-indigo-600 uppercase">
            Extracted Job Requirements
          </p>
          <h3 className="mt-1 text-lg font-semibold text-slate-900">
            {displayTitle}
          </h3>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {analysis.seniority_level && (
            <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">
              <Briefcase className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
              {analysis.seniority_level}
            </span>
          )}
          {analysis.employment_type && (
            <span className="inline-flex items-center rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">
              {analysis.employment_type}
            </span>
          )}
        </div>
      </div>

      {analysis.job_summary && (
        <p className="mt-4 text-sm leading-relaxed text-slate-700">
          {analysis.job_summary}
        </p>
      )}

      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <div>
          <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-slate-700 uppercase">
            <CheckCircle2 className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />
            Required Skills
          </h4>
          <SkillTagList items={analysis.required_skills} variant="required" />
        </div>

        <div>
          <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-slate-700 uppercase">
            <CheckCircle2 className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
            Preferred Skills
          </h4>
          <SkillTagList items={analysis.preferred_skills} variant="preferred" />
        </div>

        <div>
          <h4 className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-slate-700 uppercase">
            <Clock className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
            Experience Requirement
          </h4>
          <p className="text-sm font-medium text-slate-800">{experienceText}</p>
        </div>

        <div>
          <h4 className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-slate-700 uppercase">
            <GraduationCap className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
            Education Requirements
          </h4>
          {Array.isArray(analysis.education_requirements) &&
          analysis.education_requirements.length > 0 ? (
            <ul className="list-disc space-y-1 pl-4 text-sm text-slate-700">
              {analysis.education_requirements.map((item, idx) => (
                <li key={`${item}-${idx}`}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-500">Not specified</p>
          )}
        </div>
      </div>

      {Array.isArray(analysis.certifications) && analysis.certifications.length > 0 && (
        <div className="mt-4 border-t border-slate-100 pt-4">
          <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-slate-700 uppercase">
            <Award className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
            Certifications
          </h4>
          <SkillTagList items={analysis.certifications} variant="preferred" />
        </div>
      )}

      {Array.isArray(analysis.responsibilities) && analysis.responsibilities.length > 0 && (
        <div className="mt-4 border-t border-slate-100 pt-4">
          <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-slate-700 uppercase">
            <ListChecks className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
            Key Responsibilities
          </h4>
          <ul className="list-disc space-y-1 pl-4 text-sm text-slate-700">
            {analysis.responsibilities.map((item, idx) => (
              <li key={`${item}-${idx}`}>{item}</li>
            ))}
          </ul>
        </div>
      )}
    </article>
  )
}
