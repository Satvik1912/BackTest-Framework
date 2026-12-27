export function price(value: number | null): string {
  if (value === null) return "—"
  return `₹${value.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export function signed(value: number | null): string {
  if (value === null) return "—"
  return `${value > 0 ? "+" : ""}${value.toFixed(1)}%`
}

/** How far a price level is from the entry, e.g. "+7.4%". */
export function fromEntry(level: number | null, entry: number | null): string {
  if (level === null || entry === null) return ""
  return signed(((level - entry) / entry) * 100)
}
