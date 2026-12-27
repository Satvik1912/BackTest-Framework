"""Polite HTTP against the two free sources that actually answer.

Checked live on 2026-12-26 from a home connection:

  WORKS   query2/query1.finance.yahoo.com/v8/finance/chart/<SYM>.NS
          query2.finance.yahoo.com/v7/finance/spark?symbols=...   (batches of 20)
          nsearchives.nseindia.com/content/indices/ind_nifty100list.csv

  BLOCKED www.nseindia.com and its /api/* (403 from most networks, and the
          cookie handshake it wants does not complete without a browser), so
          the ASM/GSM surveillance lists and the official holiday master are
          not reachable here. Nothing in this pack pretends to check them.
          query2/v7/finance/quote and /v10/quoteSummary now want a crumb (401).

Ampersand tickers (M&M, M&MFIN) must be URL-encoded or they truncate the
whole spark batch and silently take their neighbours down with them.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "swing-scanner/1.0"
HOSTS = ("query2", "query1")
PAUSE = 0.35
BACKOFF = 5.0
SPARK_BATCH = 20

INDEX_CSV = "https://nsearchives.nseindia.com/content/indices/%s.csv"
INDEX_FILES = {
    "nifty50": "ind_nifty50list",
    "next50": "ind_niftynext50list",
    "nifty100": "ind_nifty100list",
    "nifty500": "ind_nifty500list",
    "midcap150": "ind_niftymidcap150list",
    "smallcap250": "ind_niftysmallcap250list",
}

# Yahoo's symbol for the NIFTY 50 index, used for relative strength.
BENCHMARK = "^NSEI"


class FetchError(Exception):
    """One plain line, never a traceback."""


class RateLimited(FetchError):
    """Yahoo is refusing requests for now. Asking for more only prolongs it."""


def _sleep(seconds):
    time.sleep(seconds)


def _open(url, timeout=25):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/json,text/csv,*/*",
        "Accept-Language": "en-IN,en;q=0.9",
    })
    return urllib.request.urlopen(req, timeout=timeout)


def get(url, timeout=25, retries=1):
    """GET with one polite retry on 429, then a host swap by the caller."""
    last = None
    for attempt in range(retries + 1):
        try:
            with _open(url, timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429 and attempt < retries:
                _sleep(BACKOFF)
                continue
            raise
        except urllib.error.URLError as e:
            raise FetchError("could not reach %s (%s)" % (_host(url), e.reason))
    raise last


def _host(url):
    try:
        return urllib.parse.urlparse(url).netloc
    except Exception:
        return url


def yahoo_symbol(symbol):
    """An NSE ticker as Yahoo spells it. Indices already carry their '^'."""
    s = (symbol or "").strip().upper()
    if not s:
        raise FetchError("empty symbol")
    if s.startswith("^") or "." in s:
        return s
    return s + ".NS"


def _chart_url(host, symbol, rng, interval, events=True):
    path = "/v8/finance/chart/" + urllib.parse.quote(symbol, safe="^")
    q = {"range": rng, "interval": interval}
    if events:
        q["events"] = "div,split"
    return "https://%s.finance.yahoo.com%s?%s" % (host, path, urllib.parse.urlencode(q))


def chart(symbol, rng="5y", interval="1d", events=True):
    """Raw chart bytes for one symbol, trying query2 then query1.

    A 404 is the symbol being gone, which happens: TATAMOTORS split into TMCV
    and TMPV. That is reported straight through, not retried.
    """
    sym = yahoo_symbol(symbol)
    err = None
    for host in HOSTS:
        url = _chart_url(host, sym, rng, interval, events)
        try:
            return get(url, retries=1)
        except urllib.error.HTTPError as e:
            err = e
            if e.code == 404:
                raise FetchError("%s: no data on Yahoo (delisted, renamed or "
                                 "demerged?)" % sym)
            if e.code in (429, 500, 502, 503, 504):
                continue
            raise FetchError("%s: HTTP %s from %s" % (sym, e.code, host))
        except FetchError:
            if host == HOSTS[-1]:
                raise
            continue
    if getattr(err, "code", None) == 429:
        raise RateLimited("%s: HTTP 429 from every Yahoo host" % sym)
    raise FetchError("%s: HTTP %s from every Yahoo host" % (sym, getattr(err, "code", "?")))


def spark(symbols, rng="1y", interval="1d"):
    """Closes for up to 20 symbols in one request.

    Returns {yahoo_symbol: {"closes": [...], "meta": {...}}}, missing symbols
    simply absent. The caller decides what an absence means.
    """
    syms = [yahoo_symbol(s) for s in symbols]
    if not syms:
        return {}
    joined = ",".join(syms)
    out = {}
    for host in HOSTS:
        url = ("https://%s.finance.yahoo.com/v7/finance/spark?symbols=%s&range=%s&interval=%s"
               % (host, urllib.parse.quote(joined, safe=","), rng, interval))
        try:
            raw = get(url, retries=1)
        except (urllib.error.HTTPError, FetchError):
            continue
        try:
            doc = json.loads(raw.decode("utf-8", "replace"))
        except ValueError:
            continue
        for res in (doc.get("spark") or {}).get("result") or []:
            resp = (res.get("response") or [None])[0]
            if not resp:
                continue
            closes = (((resp.get("indicators") or {}).get("quote") or [{}])[0]
                      .get("close") or [])
            out[res.get("symbol")] = {
                "closes": [c for c in closes if c is not None],
                "meta": resp.get("meta") or {},
                "timestamp": resp.get("timestamp") or [],
            }
        if out:
            return out
    return out


def spark_many(symbols, rng="1y", interval="1d", pause=PAUSE, progress=None):
    """spark() over every symbol, in batches, with a pause between them."""
    syms = list(symbols)
    out, failed = {}, []
    for i in range(0, len(syms), SPARK_BATCH):
        batch = syms[i:i + SPARK_BATCH]
        got = spark(batch, rng, interval)
        out.update(got)
        for s in batch:
            if yahoo_symbol(s) not in got:
                failed.append(s)
        if progress:
            progress(min(i + SPARK_BATCH, len(syms)), len(syms), len(failed))
        if i + SPARK_BATCH < len(syms):
            _sleep(pause)
    return out, failed


def index_csv(name="nifty100"):
    """An NSE index constituent list. Returns rows of dicts.

    nsearchives serves these as static files with no cookie dance, which is
    the only part of nseindia.com that answers from outside a browser.
    """
    key = (name or "").strip().lower().replace(" ", "")
    fname = INDEX_FILES.get(key)
    if not fname:
        raise FetchError("unknown index %r (try: %s)"
                         % (name, ", ".join(sorted(INDEX_FILES))))
    raw = get(INDEX_CSV % fname, timeout=30)
    return parse_index_csv(raw)


def parse_index_csv(raw):
    """Parse the Clerk-style CSV into [{symbol, name, industry, isin}]."""
    import csv
    import io
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8-sig", "replace")
    rows = []
    for r in csv.DictReader(io.StringIO(raw)):
        sym = (r.get("Symbol") or "").strip()
        if not sym:
            continue
        if (r.get("Series") or "EQ").strip().upper() not in ("EQ", ""):
            continue  # only the plain equity series is deliverable
        rows.append({
            "symbol": sym,
            "name": (r.get("Company Name") or "").strip(),
            "industry": (r.get("Industry") or "").strip() or "Unknown",
            "isin": (r.get("ISIN Code") or "").strip(),
        })
    if not rows:
        raise FetchError("that CSV had no usable rows (did nsearchives return HTML?)")
    return rows
