import { useEffect, useState } from "react"

const DURATION_MS = 700

/** Counts from zero to `value` when it appears or changes. */
export default function CountUp({ value }: { value: number }) {
  const [shown, setShown] = useState(0)

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setShown(value)
      return
    }
    let frame = 0
    const start = performance.now()
    const tick = (now: number) => {
      const t = Math.min(Math.max((now - start) / DURATION_MS, 0), 1)
      setShown(Math.round(value * (1 - (1 - t) ** 3)))
      if (t < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [value])

  return <>{shown}</>
}
