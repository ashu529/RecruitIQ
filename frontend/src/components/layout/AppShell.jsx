import { useCallback, useEffect, useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { Briefcase, RefreshCw, Sparkles } from 'lucide-react'

import { getBackendHealth } from '../../api/client'
import StatusBadge from '../common/StatusBadge'

export default function AppShell({ children }) {
  const [healthState, setHealthState] = useState({
    status: 'checking',
    version: null,
  })

  const checkHealth = useCallback(async () => {
    setHealthState((prev) => ({ ...prev, status: 'checking' }))
    try {
      const data = await getBackendHealth()
      setHealthState({
        status: data?.status === 'ok' ? 'healthy' : 'unhealthy',
        version: data?.version ?? null,
      })
    } catch {
      setHealthState({ status: 'unhealthy', version: null })
    }
  }, [])

  useEffect(() => {
    let active = true
    getBackendHealth()
      .then((data) => {
        if (!active) return
        setHealthState({
          status: data?.status === 'ok' ? 'healthy' : 'unhealthy',
          version: data?.version ?? null,
        })
      })
      .catch(() => {
        if (!active) return
        setHealthState({ status: 'unhealthy', version: null })
      })

    return () => {
      active = false
    }
  }, [])

  const healthLabel =
    healthState.status === 'healthy' && healthState.version
      ? `API Online v${healthState.version}`
      : undefined

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-6">
            <Link
              to="/"
              className="flex items-center gap-2.5 rounded-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
            >
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-xs">
                <Sparkles className="h-5 w-5" aria-hidden="true" />
              </span>
              <span className="flex flex-col leading-tight">
                <span className="text-base font-bold tracking-tight text-slate-900">
                  RecruitIQ
                </span>
                <span className="text-[11px] font-medium text-slate-500">
                  Recruitment Decision Support
                </span>
              </span>
            </Link>

            <nav aria-label="Primary navigation" className="flex items-center gap-1">
              <NavLink
                to="/"
                end
                className={({ isActive }) =>
                  `inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 ${
                    isActive
                      ? 'bg-indigo-50 text-indigo-700'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                  }`
                }
              >
                <Briefcase className="h-4 w-4" aria-hidden="true" />
                Jobs
              </NavLink>
            </nav>
          </div>

          <div className="flex items-center gap-2">
            <StatusBadge status={healthState.status} label={healthLabel} />
            <button
              type="button"
              onClick={checkHealth}
              disabled={healthState.status === 'checking'}
              aria-label="Refresh backend health status"
              title="Refresh backend health status"
              className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-slate-200 bg-white text-slate-600 transition hover:bg-slate-100 hover:text-slate-900 disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${
                  healthState.status === 'checking' ? 'animate-spin' : ''
                }`}
                aria-hidden="true"
              />
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
        {children}
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-2 px-4 py-4 text-xs text-slate-500 sm:flex-row sm:items-center sm:px-6 lg:px-8">
          <p>RecruitIQ – Explainable Agentic Recruitment Platform</p>
          <p>Human-in-the-loop decision support only. Final hiring decisions rest with recruiters.</p>
        </div>
      </footer>
    </div>
  )
}
