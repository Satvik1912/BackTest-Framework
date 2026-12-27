import { useEffect, useState } from "react"
import axios from "axios"
import {
  getSwingScan,
  getSwingSetups,
  startSwingScan,
  SwingIndex,
  SwingScan,
  SwingSetup,
  SwingVerdict
} from "../api/swing"
import CountUp from "../components/CountUp"
import PageHero from "../components/PageHero"
import SwingPickCard from "../components/SwingPickCard"
import { formatDateTime } from "../lib/format"
import { fromEntry, price, signed } from "../lib/swing"

const POLL_INTERVAL_MS = 1500

const INDEXES: { key: SwingIndex; label: string }[] = [
  { key: "nifty50", label: "Nifty 50" },
  { key: "next50", label: "Nifty Next 50" },
  { key: "nifty100", label: "Nifty 100" },
  { key: "midcap150", label: "Nifty Midcap 150" },
  { key: "smallcap250", label: "Nifty Smallcap 250" },
  { key: "nifty500", label: "Nifty 500" }
]

const PICKS_SHOWN = 6

const VERDICTS: {
  key: SwingVerdict; label: string; hint: string; badge: string; card: string; ring: string; bar: string; edge: string
}[] = [
  {
    key: "BUY", label: "Buy", hint: "Entry signal on the latest close",
    badge: "bg-emerald-600 text-white", card: "from-emerald-50 to-teal-100 border-emerald-200",
    ring: "ring-emerald-500", bar: "from-emerald-400 to-teal-500", edge: "border-l-emerald-500"
  },
  {
    key: "WATCH", label: "Watch", hint: "Setting up, no entry yet",
    badge: "bg-amber-300 text-amber-950", card: "from-amber-50 to-orange-100 border-amber-200",
    ring: "ring-amber-500", bar: "from-amber-300 to-orange-400", edge: "border-l-amber-400"
  },
  {
    key: "DONT_BUY", label: "Don't buy", hint: "No entry signal",
    badge: "bg-rose-200 text-rose-900", card: "from-rose-50 to-pink-100 border-rose-200",
    ring: "ring-rose-500", bar: "from-rose-400 to-pink-500", edge: "border-l-rose-200"
  }
]

const SETUP_STYLE: Record<string, { icon: string; tile: string }> = {
  base_breakout: { icon: "🚀", tile: "from-sky-400 to-blue-600" },
  fiftytwo_week_breakout: { icon: "🏔️", tile: "from-indigo-400 to-violet-600" },
  pullback_uptrend: { icon: "🎯", tile: "from-emerald-400 to-teal-600" },
  ma_reclaim_200: { icon: "📈", tile: "from-fuchsia-400 to-purple-600" },
  vcp_squeeze: { icon: "👀", tile: "from-amber-300 to-orange-500" }
}

function extractMessage(err: unknown, fallback: string): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as { message?: string; detail?: unknown } | undefined
    if (data?.message) return data.message
    if (typeof data?.detail === "string") return data.detail
  }
  return fallback
}

export default function SwingScannerPage() {
  const [setups, setSetups] = useState<SwingSetup[]>([])
  const [index, setIndex] = useState<SwingIndex>("nifty100")
  const [scan, setScan] = useState<SwingScan | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [verdict, setVerdict] = useState<SwingVerdict | null>(null)
  const [query, setQuery] = useState("")
  const [allPicks, setAllPicks] = useState(false)
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")

  useEffect(() => {
    getSwingSetups()
      .then(setSetups)
      .catch((err) => setError(extractMessage(err, "Failed to load the strategies")))
  }, [])

  // Load the latest scan whenever the list changes.
  useEffect(() => {
    let mounted = true
    setScan(null)
    setError("")
    setNotice("")
    setAllPicks(false)
    getSwingScan(index)
      .then((data) => mounted && setScan(data))
      .catch((err) => mounted && setError(extractMessage(err, "Failed to load the last scan")))
    return () => {
      mounted = false
    }
  }, [index])

  // Poll while a scan runs. Each response is a new object, which re-arms this.
  useEffect(() => {
    if (scan?.status !== "RUNNING" || scan.index !== index) return
    let mounted = true
    const timeoutId = window.setTimeout(async () => {
      try {
        const data = await getSwingScan(index)
        if (!mounted) return
        setError("")
        setScan(data)
      } catch (err) {
        if (!mounted) return
        setError(extractMessage(err, "Lost contact with the server, retrying..."))
        setScan({ ...scan })
      }
    }, POLL_INTERVAL_MS)
    return () => {
      mounted = false
      clearTimeout(timeoutId)
    }
  }, [scan, index])

  const handleRun = async () => {
    setError("")
    setNotice("")
    setStarting(true)
    try {
      const data = await startSwingScan(index)
      setScan(data)
      if (data.status === "DONE") {
        setNotice("This list was already scanned in the last 12 hours, so the saved result is shown.")
      }
    } catch (err) {
      setError(extractMessage(err, "Failed to start the scan"))
    } finally {
      setStarting(false)
    }
  }

  const running = scan?.status === "RUNNING"
  const done = scan?.status === "DONE"
  const progress = scan && scan.total > 0 ? Math.round((scan.processed / scan.total) * 100) : 0
  const stocks = (done && scan.stocks) || []
  const shown = stocks.filter(
    (s) =>
      (!selected || s.setups.includes(selected)) &&
      (!verdict || s.verdict === verdict) &&
      `${s.symbol} ${s.name} ${s.industry}`.toLowerCase().includes(query.trim().toLowerCase())
  )
  // The list arrives sorted, so Buys come before Watches.
  const picks = stocks.filter((s) => s.verdict !== "DONT_BUY")
  const nameOf = (key: string) => setups.find((s) => s.key === key)?.name ?? key

  return (
    <div>
      <PageHero
        title="Swing Scan"
        subtitle={`Checks every stock in a Nifty list against ${setups.length || "the"} swing strategies and gives each one a verdict.`}
        action={
          <button
            type="button"
            onClick={handleRun}
            disabled={starting || running || !scan}
            className="btn-gold px-6 py-3 rounded-xl text-sm"
          >
            {starting || running ? "Scanning..." : "Run scan"}
          </button>
        }
      >
        <div role="group" aria-label="Nifty list" className="flex flex-wrap gap-2 mt-6">
          {INDEXES.map((i) => (
            <button
              key={i.key}
              type="button"
              aria-pressed={index === i.key}
              onClick={() => setIndex(i.key)}
              disabled={starting}
              className={`px-3.5 py-1.5 rounded-full text-sm font-medium border transition-colors ${
                index === i.key
                  ? "bg-white text-indigo-950 border-white"
                  : "bg-white/10 text-indigo-50 border-white/20 hover:bg-white/20"
              }`}
            >
              {i.label}
            </button>
          ))}
        </div>
      </PageHero>

      {error && (
        <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">{error}</div>
      )}
      {notice && (
        <div className="mb-4 p-3 bg-blue-50 border border-blue-200 rounded-lg text-sm text-blue-800">{notice}</div>
      )}
      {done && scan.errorMessage && (
        <div className="mb-4 p-3 bg-amber-50 border border-amber-200 rounded-lg text-sm text-amber-900">
          The refresh failed, so this is the last saved scan. {scan.errorMessage}
        </div>
      )}
      {scan?.status === "FAILED" && (
        <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
          The scan failed. {scan.errorMessage}
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3 mb-6">
        {setups.map((s, position) => {
          const active = selected === s.key
          const style = SETUP_STYLE[s.key]
          return (
            <button
              key={s.key}
              type="button"
              aria-pressed={active}
              onClick={() => setSelected(active ? null : s.key)}
              style={{ animationDelay: `${position * 60}ms` }}
              className={`flex flex-col justify-start text-left bg-white rounded-2xl border p-4 transition-all animate-fade-up hover:-translate-y-1 hover:shadow-lg hover:shadow-indigo-500/10 ${
                active ? "border-indigo-500 ring-2 ring-indigo-500" : "border-slate-200"
              }`}
            >
              <div className="flex w-full items-center justify-between gap-2">
                <span aria-hidden className={`h-9 w-9 rounded-xl bg-gradient-to-br ${style?.tile ?? "from-slate-400 to-slate-600"} flex items-center justify-center shadow`}>
                  {style?.icon ?? "📈"}
                </span>
                {done && (
                  <span className="text-xl font-bold text-indigo-700">
                    {stocks.filter((stock) => stock.setups.includes(s.key)).length}
                  </span>
                )}
              </div>
              <span className="text-sm font-semibold text-slate-900 mt-3">{s.name}</span>
              <p className="text-xs text-slate-500 mt-1">{s.description}</p>
            </button>
          )
        })}
      </div>

      {running && (
        <div className="bg-white rounded-2xl border border-indigo-100 p-6 flex items-center gap-6 shadow-lg shadow-indigo-500/5 animate-fade-up">
          <div aria-hidden className="relative h-20 w-20 shrink-0 rounded-full bg-indigo-950 overflow-hidden ring-4 ring-indigo-100">
            <div className="absolute inset-0 rounded-full animate-sweep [background:conic-gradient(from_0deg,transparent_65%,rgba(52,211,153,0.9))]" />
            <div className="absolute inset-3 rounded-full border border-emerald-300/40" />
            <div className="absolute inset-7 rounded-full border border-emerald-300/40" />
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex justify-between gap-3 text-sm text-slate-600 mb-2">
              <span className="font-semibold text-slate-900">{scan.total ? "Checking stocks..." : "Getting ready..."}</span>
              {scan.total > 0 && <span className="tabular-nums">{scan.processed} of {scan.total}</span>}
            </div>
            <div
              role="progressbar"
              aria-label="Scan progress"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={progress}
              className="h-3 bg-slate-100 rounded-full overflow-hidden"
            >
              <div
                className="h-full rounded-full bg-gradient-to-r from-indigo-500 via-fuchsia-400 to-indigo-500 bg-[length:200%_100%] animate-shimmer transition-[width] duration-700"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        </div>
      )}

      {scan?.status === "IDLE" && (
        <div className="text-center py-16 bg-white rounded-2xl border border-dashed border-indigo-200 animate-fade-up">
          <div aria-hidden className="text-4xl mb-3">📡</div>
          <h2 className="text-lg font-semibold text-gray-900 mb-1">No scan yet</h2>
          <p className="text-gray-500">Pick a list and press Run scan.</p>
        </div>
      )}

      {done && (
        <>
          <p className="text-sm text-gray-500 mb-3">
            {stocks.length} of {scan.total} stocks checked, using closing prices of {scan.asOfBar}. Finished{" "}
            {formatDateTime(scan.finishedAt ?? undefined)}.
            {scan.refreshAfter && ` Shared with everyone. New prices can be fetched after ${formatDateTime(scan.refreshAfter)}.`}
            {scan.usedSavedList && " NSE did not answer, so a saved copy of the list was used."}
          </p>

          <div className="grid grid-cols-3 gap-3 mb-4">
            {VERDICTS.map((v, position) => {
              const active = verdict === v.key
              const count = stocks.filter((s) => s.verdict === v.key).length
              return (
                <button
                  key={v.key}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setVerdict(active ? null : v.key)}
                  style={{ animationDelay: `${position * 80}ms` }}
                  className={`flex flex-col items-start justify-start text-left bg-gradient-to-br ${v.card} rounded-2xl border p-3 sm:p-5 transition-all animate-fade-up hover:-translate-y-1 hover:shadow-lg ${
                    active ? `ring-2 ${v.ring}` : ""
                  }`}
                >
                  <span className={`px-2.5 py-1 rounded-full text-xs font-bold whitespace-nowrap ${v.badge}`}>{v.label}</span>
                  <div className="text-3xl sm:text-4xl font-bold text-slate-900 mt-3 tabular-nums">
                    <CountUp value={count} />
                  </div>
                  <p className="text-xs text-slate-600">{v.hint}</p>
                  <div aria-hidden className="w-full h-1.5 mt-3 rounded-full bg-white/80 overflow-hidden">
                    <div
                      className={`h-full rounded-full bg-gradient-to-r ${v.bar}`}
                      style={{ width: `${stocks.length ? (count / stocks.length) * 100 : 0}%` }}
                    />
                  </div>
                </button>
              )
            })}
          </div>

          {picks.length > 0 && (
            <section className="mt-8 mb-8">
              <div className="flex items-end justify-between gap-3 mb-4">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">Stocks to look at</h2>
                  <p className="text-sm text-slate-500">Every Buy and Watch. The dot on each price line is the latest close.</p>
                </div>
                {picks.length > PICKS_SHOWN && (
                  <button
                    type="button"
                    onClick={() => setAllPicks(!allPicks)}
                    className="text-sm font-semibold text-indigo-700 hover:text-indigo-900 whitespace-nowrap"
                  >
                    {allPicks ? "Show fewer" : `Show all ${picks.length}`}
                  </button>
                )}
              </div>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {(allPicks ? picks : picks.slice(0, PICKS_SHOWN)).map((s, position) => (
                  <SwingPickCard
                    key={s.symbol}
                    stock={s}
                    setupNames={s.setups.map(nameOf).join(", ")}
                    delayMs={Math.min(position, 6) * 60}
                  />
                ))}
              </div>
            </section>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
            <h2 className="text-lg font-bold text-slate-900">
              All stocks <span className="text-sm font-medium text-slate-500">({shown.length})</span>
            </h2>
            <input
              type="search"
              aria-label="Search stocks"
              placeholder="Search name or industry"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="w-full sm:w-64 border border-slate-300 rounded-xl px-3.5 py-2 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          {shown.length === 0 ? (
            <div className="text-center py-16 bg-white rounded-2xl border border-slate-200">
              <h2 className="text-lg font-semibold text-gray-900 mb-1">No stocks here</h2>
              <p className="text-gray-500">No stock fits your search and filters. Clear the search, or click a selected card again.</p>
            </div>
          ) : (
            <div className="bg-white rounded-2xl border border-slate-200 overflow-x-auto shadow-lg shadow-indigo-500/5">
              <table className="w-full text-sm min-w-[1080px]">
                <thead className="bg-indigo-950">
                  <tr className="text-left text-xs font-semibold text-indigo-100 uppercase tracking-wider">
                    <th className="px-4 py-3">Stock</th>
                    <th className="px-4 py-3">Verdict</th>
                    <th className="px-4 py-3">Strategy</th>
                    <th className="px-4 py-3 text-right">Close</th>
                    <th className="px-4 py-3 text-right">Trigger</th>
                    <th className="px-4 py-3 text-right">Target</th>
                    <th className="px-4 py-3 text-right whitespace-nowrap">Stop loss</th>
                    <th className="px-4 py-3 text-right">Volume</th>
                    <th className="px-4 py-3 text-right">6m vs Nifty</th>
                    <th className="px-4 py-3">Why</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {shown.map((s) => {
                    const v = VERDICTS.find((item) => item.key === s.verdict)
                    return (
                      <tr key={s.symbol} className="hover:bg-indigo-50/60 transition-colors align-top">
                        <td className={`px-4 py-3 border-l-4 ${v?.edge}`}>
                          <div className="font-semibold text-gray-900" title={s.name}>{s.symbol}</div>
                          <div className="text-xs text-gray-500">{s.industry}</div>
                        </td>
                        <td className="px-4 py-3">
                          <span className={`px-2.5 py-1 rounded-full text-xs font-bold whitespace-nowrap ${v?.badge}`}>
                            {v?.label}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-gray-700">{s.setups.map(nameOf).join(", ") || "—"}</td>
                        <td className="px-4 py-3 text-right text-gray-900 tabular-nums">{price(s.close)}</td>
                        <td className="px-4 py-3 text-right text-gray-700 tabular-nums">{price(s.triggerLevel)}</td>
                        <td className="px-4 py-3 text-right tabular-nums">
                          <div className={s.targetPrice === null ? "text-gray-700" : "font-medium text-green-700"}>{price(s.targetPrice)}</div>
                          <div className="text-xs text-gray-500">{fromEntry(s.targetPrice, s.entryPrice)}</div>
                        </td>
                        <td className="px-4 py-3 text-right tabular-nums">
                          <div className={s.stopLoss === null ? "text-gray-700" : "font-medium text-red-700"}>{price(s.stopLoss)}</div>
                          <div className="text-xs text-gray-500">{fromEntry(s.stopLoss, s.entryPrice)}</div>
                        </td>
                        <td className="px-4 py-3 text-right text-gray-700 tabular-nums">
                          {s.volumeX === null ? "—" : `${s.volumeX.toFixed(1)}x`}
                        </td>
                        <td className={`px-4 py-3 text-right font-medium tabular-nums ${
                          s.relativeStrength === null ? "text-gray-700" : s.relativeStrength < 0 ? "text-rose-700" : "text-emerald-700"
                        }`}>
                          {signed(s.relativeStrength)}
                        </td>
                        <td className="px-4 py-3 text-xs text-gray-600 min-w-[220px]">{s.reason}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}

          {scan.failures.length > 0 && (
            <details className="mt-3 text-sm text-gray-600">
              <summary className="cursor-pointer">{scan.failures.length} could not be checked</summary>
              <ul className="mt-2 space-y-1 text-xs">
                {scan.failures.map((f) => (
                  <li key={f.symbol}><span className="font-medium">{f.symbol}</span>: {f.reason}</li>
                ))}
              </ul>
            </details>
          )}

          <p className="text-xs text-gray-500 mt-4">
            Stop loss is 2x the stock's average daily range (ATR) below the entry, and the target is twice that distance above
            it. For Buy, the entry is the latest close. For Watch, it is the trigger price, so those levels apply only if the
            stock breaks out. If you buy at a different price, work both out again. A price gap can fill below the stop.
          </p>
          <p className="text-xs text-gray-500 mt-2">
            Verdicts come from fixed chart rules on daily closes, not a forecast or investment advice. In a 5-year test of the
            buy rules on 15 large Nifty 100 stocks, about 42% of trades made money, so always plan a stop-loss.
            The rules have not been tested on midcap or smallcap stocks.
          </p>
        </>
      )}
    </div>
  )
}
