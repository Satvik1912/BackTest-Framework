"""The indicator math, on plain lists of floats.

Every function returns a list the same length as its input, with None for the
bars where there is not enough history yet. That keeps indices lined up with
the bars, so `ema50[i]` always belongs to `bars[i]` and a short series can
never silently shift a signal by a bar.

RSI and ATR use Wilder's smoothing, which is what every Indian charting
platform (and TradingView's default) shows.
"""


def _clean(values):
    return [None if v is None else float(v) for v in values]


def sma(values, n):
    """Simple moving average."""
    values = _clean(values)
    out = [None] * len(values)
    if n <= 0:
        return out
    total = 0.0
    for i, v in enumerate(values):
        if v is None:
            return out  # a hole invalidates everything after it; caller drops holes first
        total += v
        if i >= n:
            total -= values[i - n]
        if i >= n - 1:
            out[i] = total / n
    return out


def ema(values, n):
    """Exponential moving average, seeded with the first n-bar SMA."""
    values = _clean(values)
    out = [None] * len(values)
    if n <= 0 or len(values) < n:
        return out
    k = 2.0 / (n + 1.0)
    seed = sum(values[:n]) / n
    out[n - 1] = seed
    prev = seed
    for i in range(n, len(values)):
        prev = (values[i] - prev) * k + prev
        out[i] = prev
    return out


def wilder(values, n):
    """Wilder's smoothing (an EMA with k = 1/n), seeded with the n-bar mean."""
    out = [None] * len(values)
    if n <= 0 or len(values) < n:
        return out
    seed = sum(values[:n]) / float(n)
    out[n - 1] = seed
    prev = seed
    for i in range(n, len(values)):
        prev = prev + (values[i] - prev) / float(n)
        out[i] = prev
    return out


def rsi(closes, n=14):
    """Wilder's RSI. 100 when there is no down move at all in the window."""
    closes = _clean(closes)
    out = [None] * len(closes)
    if len(closes) <= n:
        return out
    gains, losses = [], []
    for i in range(1, len(closes)):
        ch = closes[i] - closes[i - 1]
        gains.append(max(ch, 0.0))
        losses.append(max(-ch, 0.0))
    ag = wilder(gains, n)
    al = wilder(losses, n)
    for i in range(len(gains)):
        if ag[i] is None or al[i] is None:
            continue
        if al[i] == 0:
            out[i + 1] = 100.0
        else:
            rs = ag[i] / al[i]
            out[i + 1] = 100.0 - (100.0 / (1.0 + rs))
    return out


def true_range(highs, lows, closes):
    """TR[0] is just the first bar's range: there is no previous close."""
    out = [highs[0] - lows[0]]
    for i in range(1, len(closes)):
        pc = closes[i - 1]
        out.append(max(highs[i] - lows[i], abs(highs[i] - pc), abs(lows[i] - pc)))
    return out


def atr(highs, lows, closes, n=14):
    """Wilder's ATR, in rupees a share."""
    if not closes:
        return []
    tr = true_range(_clean(highs), _clean(lows), _clean(closes))
    return wilder(tr, n)


def rolling_max(values, n):
    """The highest value of the last n bars, inclusive."""
    values = _clean(values)
    out = [None] * len(values)
    for i in range(len(values)):
        if i >= n - 1:
            out[i] = max(values[i - n + 1:i + 1])
    return out


def rolling_min(values, n):
    values = _clean(values)
    out = [None] * len(values)
    for i in range(len(values)):
        if i >= n - 1:
            out[i] = min(values[i - n + 1:i + 1])
    return out


def prior_max(values, n):
    """The highest of the n bars BEFORE each bar, excluding the bar itself.

    This is the one to compare a breakout close against: including the bar in
    its own range makes every bar its own high and nothing ever breaks out.
    """
    rm = rolling_max(values, n)
    return [None] + rm[:-1]


def prior_min(values, n):
    rm = rolling_min(values, n)
    return [None] + rm[:-1]


def pct_change(a, b):
    """(a - b) / b as a percentage, None-safe."""
    if a is None or b in (None, 0):
        return None
    return (a - b) / b * 100.0


def slope_pct(values, n):
    """Percent change over the last n bars, per bar position."""
    values = _clean(values)
    out = [None] * len(values)
    for i in range(len(values)):
        if i >= n and values[i - n] not in (None, 0) and values[i] is not None:
            out[i] = (values[i] - values[i - n]) / values[i - n] * 100.0
    return out


def relative_strength(closes, index_closes, n):
    """Stock's n-bar return minus the index's, in percentage points.

    Positive means it outran the index over that window. Both lists must be
    aligned bar for bar; `align_on_dates` in setups.py does that.
    """
    s = slope_pct(closes, n)
    m = slope_pct(index_closes, n)
    out = [None] * len(closes)
    for i in range(min(len(s), len(m))):
        if s[i] is not None and m[i] is not None:
            out[i] = s[i] - m[i]
    return out


def atr_pct(atr_values, closes):
    """ATR as a percent of price: comparable across a 500 and a 5,000 stock."""
    out = [None] * len(closes)
    for i in range(len(closes)):
        a, c = atr_values[i], closes[i]
        if a is not None and c:
            out[i] = a / c * 100.0
    return out


def contraction(atr_pct_values, short=10, long=50):
    """How much tighter the recent range is than the medium-term one.

    Below 1.0 means the stock is coiling: the classic pre-breakout tell that
    Minervini calls volatility contraction. Returns short_avg / long_avg.
    """
    out = [None] * len(atr_pct_values)
    for i in range(len(atr_pct_values)):
        if i < long:
            continue
        s = [v for v in atr_pct_values[i - short + 1:i + 1] if v is not None]
        l = [v for v in atr_pct_values[i - long + 1:i + 1] if v is not None]
        if len(s) == short and len(l) == long and sum(l):
            out[i] = (sum(s) / short) / (sum(l) / long)
    return out


def swing_low(lows, i, lookback=10):
    """The lowest low of the `lookback` bars up to and including bar i."""
    start = max(0, i - lookback + 1)
    window = [v for v in lows[start:i + 1] if v is not None]
    return min(window) if window else None
