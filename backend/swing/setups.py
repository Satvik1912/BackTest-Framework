"""Swing setups, evaluated at one bar with no knowledge of later bars.

Every setup is a function of (features, i) and may only read index i and
earlier. The scanner calls it at the last closed bar; the backtester calls the
same function at every historical bar. One code path means a backtest cannot
flatter itself with information the live scan would not have had.

A setup is a chart that matches a rule. It is not a prediction and not a buy.
"""

from . import indicators as ind

# Holding horizon this pack is built for: a few days to a few months.
MIN_HOLD_DAYS = 5
MAX_HOLD_DAYS = 90

# Entry setups, in the order the scanner reports them.
SETUPS = ("base_breakout", "fiftytwo_week_breakout", "pullback_uptrend",
          "ma_reclaim_200")

# Worth watching, never an entry: the range has gone quiet but nothing has
# broken out yet. The scanner lists these; entry and the default backtest do
# not trade them. When one breaks out, base_breakout is what fires.
WATCH = ("vcp_squeeze",)

# What a plain scan looks for.
SCANNED = SETUPS + WATCH

# Context only, never an entry. Tested alone over 15 Nifty-100 names and 5
# years it came out at -0.166 R expectancy over 38 trades: the one rule here
# that was actually negative. It still says something useful about regime, so
# the scanner reports it as a note, but nothing sizes a trade from it.
CONTEXT = ("golden_cross",)

ALL_RULES = SCANNED + CONTEXT


def align_on_dates(series, index_series):
    """Index closes lined up bar for bar with `series`.

    Where the index has no bar for one of the stock's dates (rare, but NSE and
    Yahoo do not always agree), the previous index close is carried forward so
    the lists stay the same length and indices keep matching.
    """
    by_date = {b.date: b.close for b in index_series.bars}
    out, last = [], None
    for b in series.bars:
        last = by_date.get(b.date, last)
        out.append(last)
    # lead-in before the index has any bar at all
    first = next((v for v in out if v is not None), None)
    return [first if v is None else v for v in out]


class Features(object):
    """Every indicator a setup might want, computed once per symbol.

    Indexed bar for bar with `series.bars`, so features.ema50[i] belongs to
    series.bars[i].
    """

    def __init__(self, series, index_series=None, cfg=None):
        cfg = cfg or {}
        self.series = series
        self.bars = series.bars
        c, h, l, v = series.closes, series.highs, series.lows, series.volumes
        self.closes, self.highs, self.lows, self.volumes = c, h, l, v

        self.ema20 = ind.ema(c, 20)
        self.ema50 = ind.ema(c, 50)
        self.sma50 = ind.sma(c, 50)
        self.sma200 = ind.sma(c, 200)
        self.ema200 = ind.ema(c, 200)
        self.rsi14 = ind.rsi(c, 14)
        self.atr14 = ind.atr(h, l, c, 14)
        self.atrpct = ind.atr_pct(self.atr14, c)
        self.contraction = ind.contraction(self.atrpct, 10, 50)
        self.volavg50 = ind.sma([float(x) for x in v], 50)

        base = int(cfg.get("base_days", 40))
        self.base_days = base
        self.prior_high = ind.prior_max(h, base)
        self.prior_low = ind.prior_min(l, base)
        self.high_250 = ind.prior_max(h, 250)
        self.low_250 = ind.prior_min(l, 250)

        self.ret_63 = ind.slope_pct(c, 63)
        self.ret_125 = ind.slope_pct(c, 125)

        if index_series is not None and len(index_series):
            idx = align_on_dates(series, index_series)
            self.rs_63 = ind.relative_strength(c, idx, 63)
            self.rs_125 = ind.relative_strength(c, idx, 125)
        else:
            self.rs_63 = [None] * len(c)
            self.rs_125 = [None] * len(c)

    def ready(self, i, need=200):
        """Enough history at bar i for the long averages to mean anything."""
        return i >= need and self.closes[i] is not None

    def vol_x(self, i):
        """Today's volume as a multiple of the 50-day average."""
        avg = self.volavg50[i] if i < len(self.volavg50) else None
        if not avg:
            return None
        return self.volumes[i] / avg

    def stage(self, i):
        """A rough Weinstein stage from the 200-day average and its slope.

        'up'   price above a rising 200 DMA        (stage 2, where longs live)
        'top'  price above a flat or falling 200   (stage 3, distribution)
        'down' price below a falling 200 DMA       (stage 4, avoid)
        'base' price below a flattening 200        (stage 1, basing)
        """
        if not self.ready(i) or self.sma200[i] is None:
            return None
        ma, px = self.sma200[i], self.closes[i]
        back = self.sma200[i - 20] if i >= 20 else None
        rising = back is not None and ma > back
        if px >= ma:
            return "up" if rising else "top"
        return "down" if (back is not None and ma < back) else "base"


def _hit(name, i, f, level, why, extras=None):
    b = f.bars[i]
    d = {"setup": name, "date": b.date.isoformat(), "symbol": f.series.symbol,
         "close": round(b.close, 2), "trigger_level": round(level, 2) if level else None,
         "why": why, "stage": f.stage(i), "rsi14": _r(f.rsi14[i]),
         "atr14": _r(f.atr14[i]), "atr_pct": _r(f.atrpct[i]),
         "vol_x": _r(f.vol_x(i)), "rs_125": _r(f.rs_125[i]),
         "pct_from_52w_high": None, "volume": b.volume}
    hi = f.high_250[i]
    if hi:
        d["pct_from_52w_high"] = _r(ind.pct_change(b.close, hi))
    if extras:
        d.update(extras)
    return d


def _r(x, nd=2):
    return None if x is None else round(float(x), nd)


# ---------------------------------------------------------------- the setups

def base_breakout(f, i, cfg=None):
    """Closes above the highest high of the prior N days, on real volume.

    The bread-and-butter swing entry: a stock goes sideways for weeks, then
    one day it closes clean above the box. The box high is the trigger level.
    """
    cfg = cfg or {}
    if not f.ready(i) or f.prior_high[i] is None:
        return None
    lvl = f.prior_high[i]
    c = f.closes[i]
    if c <= lvl:
        return None
    vx = f.vol_x(i)
    need_vol = float(cfg.get("min_vol_x", 1.5))
    if vx is None or vx < need_vol:
        return None
    if f.stage(i) not in ("up", "top"):
        return None
    # the base must actually have been a base, not a vertical ramp into the high
    width = ind.pct_change(lvl, f.prior_low[i])
    if width is None or width > float(cfg.get("max_base_width_pct", 35)):
        return None
    return _hit("base_breakout", i, f, lvl,
                "closed %.2f%% above the %d-day high %.2f on %.1fx average volume"
                % (ind.pct_change(c, lvl), f.base_days, lvl, vx),
                {"base_width_pct": _r(width)})


def fiftytwo_week_breakout(f, i, cfg=None):
    """Closes above the prior 52-week high: a new yearly high.

    Rarer than a base breakout and usually stronger, because nobody above is
    holding a loss and waiting to get out at break-even.
    """
    cfg = cfg or {}
    if not f.ready(i, 250) or f.high_250[i] is None:
        return None
    lvl = f.high_250[i]
    c = f.closes[i]
    if c <= lvl:
        return None
    vx = f.vol_x(i)
    if vx is None or vx < float(cfg.get("min_vol_x", 1.3)):
        return None
    if f.stage(i) != "up":
        return None
    return _hit("fiftytwo_week_breakout", i, f, lvl,
                "closed at a new 52-week high, %.2f%% above the old high %.2f on %.1fx volume"
                % (ind.pct_change(c, lvl), lvl, vx))


def pullback_uptrend(f, i, cfg=None):
    """A stock in a clean uptrend that has pulled back to its 20 or 50 EMA.

    Buying a breakout means paying up; buying a pullback means waiting for the
    trend to come to you. The trigger is the high of the turn-up bar.
    """
    cfg = cfg or {}
    if not f.ready(i) or None in (f.ema20[i], f.ema50[i], f.sma200[i]):
        return None
    if f.stage(i) != "up":
        return None
    if not (f.ema20[i] > f.ema50[i] > f.sma200[i]):
        return None
    c, lo = f.closes[i], f.lows[i]
    near = float(cfg.get("pullback_atr", 0.6))
    a = f.atr14[i]
    if a is None:
        return None
    # the pullback touched the 20 or 50 EMA within `near` ATRs
    touched = min(abs(lo - f.ema20[i]), abs(lo - f.ema50[i])) <= near * a
    if not touched:
        return None
    # it has to be a real dip, not a one-day wobble. Measured: in an uptrend
    # the median dip from the 20-day high is only 3.6%, so 4% keeps the
    # deeper half and throws away the noise.
    if i < 20:
        return None
    high20 = max(f.highs[i - 20:i + 1])
    dip = ind.pct_change(lo, high20)
    if dip is None or dip > -float(cfg.get("min_dip_pct", 4.0)):
        return None
    # and the bar closed back up, in the top half of its own range
    rng = f.highs[i] - f.lows[i]
    if rng <= 0 or (c - lo) / rng < 0.5:
        return None
    if f.closes[i] <= f.closes[i - 1]:
        return None
    # the FIRST turn-up bar only: if the bar before was already up, this same
    # pullback has been reported and does not need reporting again.
    if f.closes[i - 1] > f.closes[i - 2]:
        return None
    r = f.rsi14[i]
    if r is None or r < float(cfg.get("min_rsi", 40)) or r > float(cfg.get("max_rsi", 70)):
        return None
    lvl = f.highs[i]
    return _hit("pullback_uptrend", i, f, lvl,
                "uptrend (20>50>200), pulled back to the moving average and closed "
                "strong; trigger is today's high %.2f, RSI %.0f" % (lvl, r),
                {"dip_pct": _r(dip)})


def ma_reclaim_200(f, i, cfg=None):
    """Closes back above the 200-day average after being under it.

    A turn attempt, not a trend yet. Slower and more forgiving than a
    breakout, and it fails more often, so it wants a wider stop.
    """
    cfg = cfg or {}
    if not f.ready(i) or f.sma200[i] is None or f.sma200[i - 1] is None:
        return None
    was_below = f.closes[i - 1] < f.sma200[i - 1]
    now_above = f.closes[i] > f.sma200[i]
    if not (was_below and now_above):
        return None
    back = int(cfg.get("reclaim_lookback", 20))
    if any(f.closes[j] is not None and f.sma200[j] is not None and f.closes[j] > f.sma200[j]
           for j in range(max(0, i - back), i - 1)):
        return None
    vx = f.vol_x(i)
    if vx is None or vx < float(cfg.get("min_vol_x", 1.2)):
        return None
    return _hit("ma_reclaim_200", i, f, f.highs[i],
                "closed above the 200-day average %.2f after %d days below it, on %.1fx volume"
                % (f.sma200[i], back, vx))


def vcp_squeeze(f, i, cfg=None):
    """Volatility contraction near the highs: coiling before a move.

    This is a watch signal, not an entry. The range has gone quiet while the
    stock sits near its highs; the trigger level is the recent box high, and
    the entry happens when it actually breaks.
    """
    cfg = cfg or {}
    if not f.ready(i) or f.contraction[i] is None or f.high_250[i] is None:
        return None
    if f.stage(i) != "up":
        return None
    # Measured over 13,804 Nifty-100 bars: contraction p5 is 0.833 and p10 is
    # 0.867, so 0.88 picks out roughly the tightest tenth. A lower number
    # (0.70) never fires at all.
    if f.contraction[i] > float(cfg.get("max_contraction", 0.88)):
        return None
    from_high = ind.pct_change(f.closes[i], f.high_250[i])
    if from_high is None or from_high < -float(cfg.get("max_below_high_pct", 10)):
        return None
    lvl = f.prior_high[i]
    if lvl is None or f.closes[i] > lvl:
        return None  # already broken out: that is base_breakout's job
    return _hit("vcp_squeeze", i, f, lvl,
                "range contracted to %.2f of its own average while sitting %.1f%% from "
                "the 52-week high; watching the %d-day high %.2f"
                % (f.contraction[i], from_high, f.base_days, lvl),
                {"contraction": _r(f.contraction[i], 3)})


def golden_cross(f, i, cfg=None):
    """The 50-day average crosses above the 200-day.

    The slowest signal here and the least precise, but it marks a change of
    regime, so it is useful as context for the faster setups.
    """
    cfg = cfg or {}
    if not f.ready(i) or None in (f.sma50[i], f.sma200[i], f.sma50[i - 1], f.sma200[i - 1]):
        return None
    if not (f.sma50[i - 1] <= f.sma200[i - 1] and f.sma50[i] > f.sma200[i]):
        return None
    return _hit("golden_cross", i, f, f.highs[i],
                "the 50-day average crossed above the 200-day (%.2f vs %.2f)"
                % (f.sma50[i], f.sma200[i]))


FUNCS = {
    "base_breakout": base_breakout,
    "fiftytwo_week_breakout": fiftytwo_week_breakout,
    "pullback_uptrend": pullback_uptrend,
    "ma_reclaim_200": ma_reclaim_200,
    "vcp_squeeze": vcp_squeeze,
    "golden_cross": golden_cross,
}


def evaluate(f, i, which=None, cfg=None):
    """Every setup that fires at bar i, in SETUPS order."""
    names = which or SETUPS
    out = []
    for name in names:
        fn = FUNCS.get(name)
        if fn is None:
            continue
        try:
            hit = fn(f, i, cfg)
        except (TypeError, ValueError, ZeroDivisionError):
            hit = None
        if hit:
            out.append(hit)
    return out


def liquid(f, i, min_price=100.0, min_turnover_cr=5.0):
    """A tradeable-size filter, in rupees.

    Turnover (price x volume) matters more than volume alone: 10 lakh shares
    of a 20-rupee stock is not the same market as 10 lakh of a 3,000-rupee
    one. Measured in crore rupees a day, averaged over 50 days.
    """
    if not f.ready(i, 50) or f.volavg50[i] is None:
        return False, None
    px = f.closes[i]
    if px < min_price:
        return False, 0.0
    turnover_cr = px * f.volavg50[i] / 1e7
    return turnover_cr >= min_turnover_cr, turnover_cr
