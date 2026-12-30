import { AlertCircle, CheckCircle2, X } from 'lucide-react'

export default function BatchResultBanner({ result, onDismiss }) {
  if (!result) return null

  const {
    total_resumes = 0,
    successful_count = 0,
    failed_count = 0,
    failures = [],
  } = result

  const hasFailures = failed_count > 0 || failures.length > 0
  const hasSuccess = successful_count > 0

  const containerClasses =
    hasFailures && !hasSuccess
      ? 'border-rose-200 bg-rose-50 text-rose-900'
      : hasFailures
        ? 'border-amber-200 bg-amber-50 text-amber-900'
        : 'border-emerald-200 bg-emerald-50 text-emerald-900'

  return (
    <div
      role="status"
      aria-live="polite"
      className={`rounded-xl border px-4 py-3.5 text-sm ${containerClasses}`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          {hasFailures ? (
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          ) : (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          )}
          <div>
            <p className="font-semibold">
              Batch Evaluation Complete: {successful_count} of {total_resumes} succeeded
              {failed_count > 0 ? `, ${failed_count} failed` : ''}
            </p>
            {failures.length > 0 && (
              <ul className="mt-2 space-y-1 text-xs">
                {failures.map((item, idx) => (
                  <li key={`${item.filename}-${idx}`}>
                    <span className="font-semibold">{item.filename}:</span> {item.error}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {onDismiss && (
          <button
            type="button"
            onClick={onDismiss}
            aria-label="Dismiss batch summary"
            className="rounded-md p-1 opacity-75 transition hover:opacity-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
      </div>
    </div>
  )
}
