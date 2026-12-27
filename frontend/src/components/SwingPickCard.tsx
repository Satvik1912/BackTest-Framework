import { SwingStock } from "../api/swing"
import { fromEntry, price } from "../lib/swing"

const STYLE = {
  BUY: { bar: "from-emerald-400 to-teal-500", badge: "bg-emerald-600 text-white", label: "Buy", glow: "hover:shadow-emerald-500/20" },
  WATCH: { bar: "from-amber-300 to-orange-400", badge: "bg-amber-300 text-amber-950", label: "Watch", glow: "hover:shadow-amber-500/20" }
}

/** One Buy or Watch stock, with its stop, entry and target on a price line. */
export default function SwingPickCard({ stock, setupNames, delayMs }: {
  stock: SwingStock
  setupNames: string
  delayMs: number
}) {
  const style = stock.verdict === "BUY" ? STYLE.BUY : STYLE.WATCH
  const { entryPrice: entry, stopLoss: stop, targetPrice: target } = stock
  const at = (value: number, low: number, high: number) =>
    Math.min(100, Math.max(0, ((value - low) / (high - low)) * 100))

  return (
    <article
      style={{ animationDelay: `${delayMs}ms` }}
      className={`bg-white rounded-2xl border border-slate-200 overflow-hidden transition-all hover:-translate-y-1 hover:shadow-xl animate-fade-up ${style.glow}`}
    >
      <div className={`h-1.5 bg-gradient-to-r ${style.bar}`} />
      <div className="p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 className="font-bold text-slate-900">{stock.symbol}</h3>
            <p className="text-xs text-slate-500 truncate">{stock.name}</p>
          </div>
          <span className={`px-2.5 py-1 rounded-full text-xs font-bold ${style.badge}`}>{style.label}</span>
        </div>
        <div className="flex items-end justify-between gap-3 mt-3">
          <span className="text-2xl font-bold text-slate-900 tabular-nums">{price(stock.close)}</span>
          <span className="text-xs font-medium text-indigo-700 text-right">{setupNames}</span>
        </div>

        {entry !== null && stop !== null && target !== null && (
          <>
            <div className="relative mt-5 h-2 rounded-full bg-emerald-400">
              <div className="absolute inset-y-0 left-0 rounded-l-full bg-rose-400" style={{ width: `${at(entry, stop, target)}%` }} />
              <span
                title={`Latest close ${price(stock.close)}`}
                className="absolute top-1/2 h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full bg-white border-4 border-slate-900 shadow"
                style={{ left: `${at(stock.close, stop, target)}%` }}
              />
            </div>
            {/* The target is twice the risk, so the entry sits a third of the way along. */}
            <dl className="grid grid-cols-[20%_27%_1fr] mt-3 text-xs tabular-nums">
              <div>
                <dt className="text-slate-500">Stop loss</dt>
                <dd className="font-semibold text-rose-700">{price(stop)}</dd>
                <dd className="text-slate-500">{fromEntry(stop, entry)}</dd>
              </div>
              <div className="text-center">
                <dt className="text-slate-500">{stock.verdict === "BUY" ? "Entry" : "Entry if above"}</dt>
                <dd className="font-semibold text-slate-900">{price(entry)}</dd>
              </div>
              <div className="text-right">
                <dt className="text-slate-500">Target</dt>
                <dd className="font-semibold text-emerald-700">{price(target)}</dd>
                <dd className="text-slate-500">{fromEntry(target, entry)}</dd>
              </div>
            </dl>
          </>
        )}
      </div>
    </article>
  )
}
