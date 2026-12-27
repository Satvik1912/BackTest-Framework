import { useEffect, useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import axios from "axios"
import { getJobs } from "../api/jobs"
import { BacktestJob } from "../types"
import PageHero from "../components/PageHero"

const POLL_INTERVAL_MS = 5000

function extractMessage(err: unknown, fallback: string): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as { message?: string } | undefined
    return data?.message ?? fallback
  }
  return fallback
}

function formatDateTime(iso?: string): string {
  if (!iso) return "—"
  try {
    return new Date(iso).toLocaleString()
  } catch {
    return iso
  }
}

function StatusBadge({ status }: { status: BacktestJob["status"] }) {
  if (status === "PENDING") {
    return <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-100 text-amber-900">PENDING</span>
  }
  if (status === "RUNNING") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
        <span className="h-2 w-2 rounded-full bg-blue-500 animate-pulse"></span>
        RUNNING
      </span>
    )
  }
  if (status === "DONE") {
    return <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-100 text-emerald-800">DONE</span>
  }
  return <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-rose-100 text-rose-800">FAILED</span>
}

export default function JobsPage() {
  const navigate = useNavigate()
  const [jobs, setJobs] = useState<BacktestJob[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  useEffect(() => {
    let mounted = true
    let timeoutId: number | undefined

    const fetch = async () => {
      try {
        const data = await getJobs()
        if (!mounted) return
        setJobs(data)
        const hasActive = data.some(
          (j) => j.status === "PENDING" || j.status === "RUNNING"
        )
        if (hasActive) {
          timeoutId = window.setTimeout(fetch, POLL_INTERVAL_MS)
        }
      } catch (err) {
        if (mounted) setError(extractMessage(err, "Failed to load jobs"))
      } finally {
        if (mounted) setLoading(false)
      }
    }
    fetch()

    return () => {
      mounted = false
      if (timeoutId) clearTimeout(timeoutId)
    }
  }, [])

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20 text-sm text-gray-500">
        Loading jobs...
      </div>
    )
  }

  if (jobs.length === 0) {
    return (
      <div className="text-center py-20">
        <div className="text-4xl mb-3">🔍</div>
        <h2 className="text-lg font-semibold text-gray-900 mb-1">No jobs yet</h2>
        <p className="text-gray-500 mb-6">Run a backtest from a strategy to see results here.</p>
        <Link
          to="/dashboard/strategies/new"
          className="btn-primary px-4 py-2 rounded-xl"
        >
          New Strategy
        </Link>
      </div>
    )
  }

  return (
    <div>
      <PageHero
        title="Backtest Jobs"
        subtitle={`${jobs.length} total. Open a finished job to see its trades and equity curve.`}
        action={
          <Link to="/dashboard/strategies/new" className="btn-gold px-5 py-2.5 rounded-xl text-sm">
            New Strategy
          </Link>
        }
      />

      {error && (
        <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="bg-white rounded-2xl border border-slate-200 overflow-x-auto shadow-lg shadow-indigo-500/5 animate-fade-up">
        <table className="w-full text-sm min-w-[720px]">
          <thead className="bg-indigo-950">
            <tr className="text-left text-xs font-semibold text-indigo-100 uppercase tracking-wider">
              <th className="px-4 py-3">Strategy</th>
              <th className="px-4 py-3">Ticker</th>
              <th className="px-4 py-3">Interval</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Submitted</th>
              <th className="px-4 py-3">Completed</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {jobs.map((job) => (
              <tr key={job.jobId} className="hover:bg-indigo-50/60 transition-colors">
                <td className="px-4 py-3 font-medium text-gray-900">
                  {job.strategyName ?? "—"}
                </td>
                <td className="px-4 py-3 text-gray-700">{job.ticker ?? "—"}</td>
                <td className="px-4 py-3 text-gray-700">{job.interval ?? "—"}</td>
                <td className="px-4 py-3">
                  <StatusBadge status={job.status} />
                </td>
                <td className="px-4 py-3 text-gray-600">{formatDateTime(job.submittedAt)}</td>
                <td className="px-4 py-3 text-gray-600">
                  {job.completedAt ? formatDateTime(job.completedAt) : "—"}
                </td>
                <td className="px-4 py-3 text-right">
                  {job.status === "DONE" && (
                    <button
                      type="button"
                      onClick={() => navigate(`/dashboard/jobs/${job.jobId}`)}
                      className="text-sm font-medium text-indigo-700 hover:text-indigo-900"
                    >
                      View Results
                    </button>
                  )}
                  {job.status === "FAILED" && (
                    <span
                      className="text-sm text-red-600 cursor-help"
                      title={job.errorMessage ?? "Unknown error"}
                    >
                      Failed (hover)
                    </span>
                  )}
                  {(job.status === "PENDING" || job.status === "RUNNING") && (
                    <span className="text-sm text-gray-400">Processing...</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
