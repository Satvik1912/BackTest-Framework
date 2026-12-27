"""Daily price history for the swing scan, saved in the database.

A stock is downloaded at most once per KEEP_FOR and shared by every list and
every user. Without this, a few scans in a row are enough for Yahoo to start
refusing requests (HTTP 429).
"""
from __future__ import annotations

import gzip
import threading
import time
from datetime import datetime, timedelta, timezone

from db import SessionLocal
from repositories import swing_repository
from swing import bars, fetch

KEEP_FOR = timedelta(hours=12)
# Seconds between downloads, across all threads.
MIN_GAP = 0.25

_gap_lock = threading.Lock()
_next_slot = 0.0


def load(symbol: str) -> bars.Series:
    """Five years of closed daily bars, downloaded only if the saved copy is old."""
    name = fetch.yahoo_symbol(symbol)
    with SessionLocal() as db:
        saved = swing_repository.find_price(db, name)
    if saved and datetime.now(tz=timezone.utc) - saved.fetched_at < KEEP_FOR:
        return _parse(gzip.decompress(saved.chart_gz), name, saved.fetched_at)

    _wait_for_slot()
    fetched_at = datetime.now(tz=timezone.utc)
    raw = fetch.chart(symbol, "5y", "1d")
    series = _parse(raw, name, fetched_at)  # raises on a bad reply, so only good ones are saved
    with SessionLocal() as db:
        swing_repository.upsert_price(db, name, gzip.compress(raw), fetched_at)
    return series


# ---------- private ----------


def _parse(raw: bytes, name: str, fetched_at: datetime) -> bars.Series:
    # Judged by the download time, not the time now: a bar saved while the
    # market was open stays unfinished even when it is read after the close.
    moment = fetched_at.astimezone(timezone.utc).replace(tzinfo=None)
    return bars.drop_unclosed(bars.parse_chart(raw, name), moment)


def _wait_for_slot() -> None:
    global _next_slot
    with _gap_lock:
        slot = max(time.monotonic(), _next_slot)
        _next_slot = slot + MIN_GAP
    time.sleep(max(0.0, slot - time.monotonic()))
