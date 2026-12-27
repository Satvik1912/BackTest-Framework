"""Yahoo chart payloads -> a clean daily series.

Yahoo is free and unofficial. It lags, it rate-limits, it renames symbols and
it leaves holes in the arrays. Everything here is about turning that into bars
you can compute on, or a plain refusal that says what went wrong.
"""

import gzip
import json
import os

from . import ist


class BarsError(Exception):
    """One plain line for the user, never a traceback."""


class Bar(object):
    __slots__ = ("date", "open", "high", "low", "close", "adjclose", "volume")

    def __init__(self, date, o, h, l, c, adj, v):
        self.date = date
        self.open = o
        self.high = h
        self.low = l
        self.close = c
        self.adjclose = adj
        self.volume = v

    def __repr__(self):
        return "Bar(%s C=%.2f V=%d)" % (self.date, self.close, self.volume)

    def as_dict(self):
        return {"date": self.date.isoformat(), "open": self.open, "high": self.high,
                "low": self.low, "close": self.close, "adjclose": self.adjclose,
                "volume": self.volume}


class Series(object):
    """Bars for one symbol, oldest first, plus whatever the meta told us."""

    def __init__(self, symbol, bars, meta=None, splits=()):
        self.symbol = symbol
        self.bars = bars
        self.meta = meta or {}
        self.splits = list(splits)

    def __len__(self):
        return len(self.bars)

    def __getitem__(self, i):
        return self.bars[i]

    @property
    def closes(self):
        return [b.close for b in self.bars]

    @property
    def highs(self):
        return [b.high for b in self.bars]

    @property
    def lows(self):
        return [b.low for b in self.bars]

    @property
    def volumes(self):
        return [b.volume for b in self.bars]

    @property
    def last(self):
        return self.bars[-1] if self.bars else None

    @property
    def currency(self):
        return self.meta.get("currency")

    def fifty_two_week(self):
        """Yahoo's own 52-week high/low when it gave them, else computed."""
        hi = self.meta.get("fiftyTwoWeekHigh")
        lo = self.meta.get("fiftyTwoWeekLow")
        if hi is None or lo is None:
            tail = self.bars[-250:]
            if not tail:
                return None, None
            hi = max(b.high for b in tail) if hi is None else hi
            lo = min(b.low for b in tail) if lo is None else lo
        return hi, lo

    def upto(self, day):
        """The series as it looked at the close of `day`: no lookahead."""
        return Series(self.symbol, [b for b in self.bars if b.date <= day],
                      self.meta, self.splits)

    def index_of(self, day):
        for i, b in enumerate(self.bars):
            if b.date == day:
                return i
        return None


def _num(x):
    """Yahoo sends floats, ints, nulls and occasionally strings."""
    if x is None:
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    if v != v or v in (float("inf"), float("-inf")):
        return None
    return v


def parse_chart(payload, symbol=""):
    """A v8 chart response (text, bytes or dict) -> Series.

    Raises BarsError with Yahoo's own words when the symbol is gone. Indian
    tickers get renamed and demerged often (TATAMOTORS became TMCV and TMPV),
    so "symbol may be delisted" is a normal thing to report, not a crash.
    """
    if isinstance(payload, (bytes, bytearray)):
        payload = payload.decode("utf-8", "replace")
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError as e:
            raise BarsError("%s: the chart reply was not JSON (%s)" % (symbol or "?", e))

    chart = (payload or {}).get("chart") or {}
    err = chart.get("error")
    if err:
        raise BarsError("%s: %s" % (symbol or "?", err.get("description") or err.get("code")))
    results = chart.get("result")
    if not results:
        raise BarsError("%s: the chart reply had no data" % (symbol or "?"))

    res = results[0]
    meta = res.get("meta") or {}
    sym = symbol or meta.get("symbol") or "?"
    stamps = res.get("timestamp") or []
    quote = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    adjlist = ((res.get("indicators") or {}).get("adjclose") or [{}])[0].get("adjclose") or []

    o, h, l, c, v = (quote.get(k) or [] for k in ("open", "high", "low", "close", "volume"))

    bars = []
    for i, ts in enumerate(stamps):
        co = _num(c[i] if i < len(c) else None)
        if co is None:
            continue  # a hole in the series: a halt, or Yahoo being Yahoo
        oo = _num(o[i] if i < len(o) else None)
        hh = _num(h[i] if i < len(h) else None)
        ll = _num(l[i] if i < len(l) else None)
        vv = _num(v[i] if i < len(v) else None)
        adj = _num(adjlist[i] if i < len(adjlist) else None)
        bars.append(Bar(ist.ts_to_ist(ts).date(),
                        oo if oo is not None else co,
                        hh if hh is not None else co,
                        ll if ll is not None else co,
                        co,
                        adj if adj is not None else co,
                        int(vv or 0)))

    if not bars:
        raise BarsError("%s: the chart had timestamps but no usable closes" % sym)

    bars.sort(key=lambda b: b.date)
    deduped = []
    for b in bars:
        if deduped and deduped[-1].date == b.date:
            deduped[-1] = b  # a live in-progress bar supersedes the stale one
        else:
            deduped.append(b)

    splits = sorted(((res.get("events") or {}).get("splits") or {}).values(),
                    key=lambda s: s.get("date", 0))
    return Series(sym, deduped, meta, splits)


def drop_unclosed(series, now_utc):
    """Remove today's bar while the session is still running.

    A swing signal computed on a half-formed daily bar is a lie: its close is
    just wherever the price happens to sit right now. Before 15:30 IST,
    today's bar is not a bar yet.
    """
    if not series.bars:
        return series
    state, t = ist.session_state(now_utc)
    if series.bars[-1].date == t.date() and state in ("pre-open", "open"):
        return Series(series.symbol, series.bars[:-1], series.meta, series.splits)
    return series


def last_session(series):
    """The last day this symbol actually printed a bar."""
    return series.bars[-1].date if series.bars else None


def read_file(path):
    """A saved chart, .json or .json.gz."""
    if not os.path.exists(path):
        raise BarsError("no such file: %s" % path)
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rb") as fh:
        return fh.read()


def fixture_name(symbol):
    """Filesystem-safe stem for a Yahoo symbol ('M&M.NS' -> 'M_AND_M.NS')."""
    return symbol.replace("&", "_AND_").replace("^", "")


def load_offline(folder, symbol, interval="1d"):
    """Read a saved chart for `symbol` out of `folder`.

    Accepts <SYM>.json, <SYM>-5y-1d.json and the .gz forms, so a folder of
    captured fixtures works without renaming anything.
    """
    if os.path.isfile(folder):
        return parse_chart(read_file(folder), symbol)
    stem = fixture_name(symbol)
    tries = []
    for base in (stem, stem.replace(".NS", "")):
        tries += ["%s.json" % base, "%s.json.gz" % base,
                  "%s-5y-%s.json" % (base, interval), "%s-5y-%s.json.gz" % (base, interval)]
    for name in tries:
        p = os.path.join(folder, name)
        if os.path.exists(p):
            return parse_chart(read_file(p), symbol)
    raise BarsError("%s: no saved chart in %s (looked for %s)" % (symbol, folder, tries[0]))
