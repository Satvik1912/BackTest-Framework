import { useEffect, useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import axios from "axios"
import { deleteStrategy, getStrategies, runBacktest } from "../api/strategies"
import { Strategy } from "../types"
import PageHero from "../components/PageHero"

function extractMessage(err: unknown, fallback: string): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as { message?: string } | undefined
    return data?.message ?? fallback
  }
  return fallback
}

type Busy = { id: string; action: "run" | "delete" } | null

export default function StrategiesListPage() {
  const navigate = useNavigate()
  const [strategies, setStrategies] = useState<Strategy[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState<Busy>(null)

  useEffect(() => {
    getStrategies()
      .then(setStrategies)
      .catch((err) => setError(extractMessage(err, "Failed to load strategies")))
      .finally(() => setLoading(false))
  }, [])

  const handleEdit = (strategy: Strategy) => {
    navigate("/dashboard/strategies/new", { state: { strategy } })
  }

  const handleRun = async (strategyId: string) => {
    setError("")
    setBusy({ id: strategyId, action: "run" })
    try {
      const job = await runBacktest(strategyId)
      navigate(`/dashboard/jobs/${job.jobId}`)
    } catch (err) {
      setError(extractMessage(err, "Failed to start backtest"))
      setBusy(null)
    }
  }

  const handleDelete = async (strategy: Strategy) => {
    const ok = window.confirm(
      `Delete strategy "${strategy.name}"?\n\nThis cannot be undone. Existing job results are kept.`
    )
    if (!ok) return
    setError("")
    setBusy({ id: strategy.id, action: "delete" })
    try {
      await deleteStrategy(strategy.id)
      setStrategies((prev) => prev.filter((s) => s.id !== strategy.id))
    } catch (err) {
      setError(extractMessage(err, "Failed to delete strategy"))
    } finally {
      setBusy(null)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="text-gray-500 text-sm">Loading strategies...</div>
      </div>
    )
  }

  if (!loading && strategies.length === 0) {
    return (
      <div className="text-center py-20">
        <div className="text-4xl mb-3">📋</div>
        <h2 className="text-lg font-semibold text-gray-900 mb-1">No strategies yet</h2>
        <p className="text-gray-500 mb-6">Build your first trading strategy to get started.</p>
        <Link
          to="/dashboard/strategies/new"
          className="btn-primary px-4 py-2 rounded-xl"
        >
          New Strategy
        </Link>
      </div>
    )
  }

  const isBusy = (id: string, action: "run" | "delete") =>
    busy?.id === id && busy.action === action

  return (
    <div>
      <PageHero
        title="Strategies"
        subtitle={`${strategies.length} saved. Edit one, or run it to see how it did on past data.`}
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

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {strategies.map((s, position) => (
          <div
            key={s.id}
            style={{ animationDelay: `${Math.min(position, 8) * 50}ms` }}
            className="relative overflow-hidden bg-white rounded-2xl border border-slate-200 p-5 pt-6 flex flex-col transition-all animate-fade-up hover:-translate-y-1 hover:shadow-xl hover:shadow-indigo-500/10"
          >
            <div aria-hidden className="absolute inset-x-0 top-0 h-1.5 bg-gradient-to-r from-sky-400 via-indigo-500 to-violet-500" />
            <h3 className="font-semibold text-gray-900">{s.name}</h3>
            <div className="text-sm text-gray-500 mt-1">
              {s.ticker} <span className="text-gray-300">•</span> {s.interval} <span className="text-gray-300">•</span> {s.period}
            </div>
            <div className="text-xs text-gray-500 mt-3">
              {s.entryConditions.length} {s.entryConditions.length === 1 ? "condition" : "conditions"} ({s.conditionLogic})
            </div>
            <div className="text-xs text-gray-500 mt-0.5">
              Created {new Date(s.createdAt).toLocaleDateString()}
            </div>
            <div className="flex gap-2 mt-4">
              <button
                type="button"
                onClick={() => handleEdit(s)}
                className="flex-1 bg-white border border-gray-300 text-gray-700 px-3 py-1.5 rounded-lg text-sm font-medium hover:bg-gray-50 transition-colors"
              >
                Edit
              </button>
              <button
                type="button"
                onClick={() => handleRun(s.id)}
                disabled={isBusy(s.id, "run")}
                className="btn-primary flex-1 px-3 py-1.5 rounded-lg text-sm"
              >
                {isBusy(s.id, "run") ? "Starting..." : "Run"}
              </button>
              <button
                type="button"
                onClick={() => handleDelete(s)}
                disabled={isBusy(s.id, "delete")}
                className="bg-rose-50 text-rose-700 border border-rose-200 px-3 py-1.5 rounded-lg text-sm font-medium hover:bg-rose-100 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                {isBusy(s.id, "delete") ? "Deleting..." : "Delete"}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
