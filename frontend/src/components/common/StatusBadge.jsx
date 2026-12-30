const STATUS_VARIANTS = {
  scored: {
    label: 'Verified',
    classes: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  },
  needs_review: {
    label: 'Needs Review',
    classes: 'bg-amber-50 text-amber-800 ring-amber-200',
  },
  insufficient_data: {
    label: 'Insufficient Data',
    classes: 'bg-slate-100 text-slate-700 ring-slate-200',
  },
  'Strong Match': {
    label: 'Strong Match',
    classes: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  },
  'Potential Match': {
    label: 'Potential Match',
    classes: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  },
  'Weak Match': {
    label: 'Weak Match',
    classes: 'bg-rose-50 text-rose-700 ring-rose-200',
  },
  healthy: {
    label: 'API Online',
    classes: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  },
  unhealthy: {
    label: 'API Offline',
    classes: 'bg-rose-50 text-rose-700 ring-rose-200',
  },
  checking: {
    label: 'Checking API',
    classes: 'bg-slate-100 text-slate-600 ring-slate-200',
  },
}

export default function StatusBadge({ status, label, className = '' }) {
  const variant = STATUS_VARIANTS[status] || {
    label: status || 'Unknown',
    classes: 'bg-slate-100 text-slate-700 ring-slate-200',
  }

  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${variant.classes} ${className}`}
    >
      {label || variant.label}
    </span>
  )
}
