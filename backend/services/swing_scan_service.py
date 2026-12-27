"""Runs the swing setups over a Nifty list, in a background thread.

The latest finished scan of each list is saved in the database and shared by all
users. It is reused for 12 hours; the next scan after that replaces it. Only one
scan runs at a time to stay polite to Yahoo.
"""
from __future__ import annotations

import math
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from db import SessionLocal
from dtos.swing_dto import SwingFailureDTO, SwingScanDTO, SwingSetupDTO, SwingStockDTO
from repositories import swing_repository
from services import swing_price_store
from swing import bars, fetch, setups

FETCH_WORKERS = 4
MIN_BARS = 260
MIN_PRICE = 100.0
MIN_TURNOVER_CR = 5.0
# The exit plan the setups were backtested with: stop 2 ATR below the entry,
# target at twice the risk. A stop closer than 1% is inside daily noise.
STOP_ATR = 2.0
TARGET_R = 2.0
MIN_RISK_PCT = 1.0

LISTS_DIR = Path(__file__).resolve().parent.parent / "swing" / "lists"

SETUP_INFO = {
    "base_breakout": (
        "Base breakout",
        "Closed above its 40-day high on at least 1.5x normal volume.",
    ),
    "fiftytwo_week_breakout": (
        "52-week breakout",
        "Closed at a new 52-week high in an uptrend, on at least 1.3x normal volume.",
    ),
    "pullback_uptrend": (
        "Pullback in uptrend",
        "Dipped to its 20 or 50-day average in an uptrend, then closed back up.",
    ),
    "ma_reclaim_200": (
        "200-day reclaim",
        "Closed back above its 200-day average after weeks below it.",
    ),
    "vcp_squeeze": (
        "VCP squeeze",
        "Gone quiet near its 52-week high. Watch only: it has not broken out yet.",
    ),
}

VERDICT_ORDER = {"BUY": 0, "WATCH": 1, "DONT_BUY": 2}

# Why a stock with no matching setup is not a buy, by trend stage.
NO_SETUP_REASON = {
    "up": "In an uptrend, but no entry signal on the latest close.",
    "top": "Above its 200-day average, but that average is not rising. No entry signal.",
    "down": "In a downtrend: below a falling 200-day average.",
    "base": "Below its 200-day average. No entry signal.",
}

_lock = threading.Lock()
_run_lock = threading.Lock()
# Scans that are running, or whose last run failed. Finished ones are saved.
_live: dict[str, SwingScanDTO] = {}


def list_setups() -> list[SwingSetupDTO]:
    return [
        SwingSetupDTO(
            key=key,
            name=SETUP_INFO[key][0],
            description=SETUP_INFO[key][1],
            watchOnly=key in setups.WATCH,
        )
        for key in setups.SCANNED
    ]


def get_scan(index: str) -> SwingScanDTO:
    with _lock:
        live = _live.get(index)
        live = live.model_copy(deep=True) if live else None
    if live and live.status != "FAILED":
        return live
    saved = _load_saved(index)
    if saved and live:
        saved.errorMessage = live.errorMessage
    return saved or live or SwingScanDTO(index=index)


def start_scan(index: str) -> SwingScanDTO:
    """Start a scan, or return the one already running or saved recently."""
    saved = _load_saved(index)
    with _lock:
        live = _live.get(index)
        if live and live.status == "RUNNING":
            return live.model_copy(deep=True)
        if saved and _is_fresh(saved):
            return saved
        scan = SwingScanDTO(index=index, status="RUNNING")
        _live[index] = scan
        snapshot = scan.model_copy(deep=True)
    threading.Thread(target=_run, args=(scan,), name=f"swing-{index}", daemon=True).start()
    return snapshot


# ---------- private ----------


def _load_saved(index: str) -> SwingScanDTO | None:
    with SessionLocal() as db:
        row = swing_repository.find_scan(db, index)
    try:
        return SwingScanDTO.model_validate(row.result) if row else None
    except ValidationError:
        return None  # saved by an older version of the app: scan again


def _is_fresh(scan: SwingScanDTO) -> bool:
    if not scan.refreshAfter or any(f.retryable for f in scan.failures):
        return False
    return datetime.now(tz=timezone.utc) < datetime.fromisoformat(scan.refreshAfter)


def _run(scan: SwingScanDTO) -> None:
    try:
        with _run_lock:
            _scan_list(scan)
            if scan.status == "DONE":
                _save(scan)
    except fetch.RateLimited:
        _finish(scan, "FAILED", (
            "Yahoo Finance is refusing requests for now because it received too many. "
            "Prices downloaded so far are saved, so wait a while and run the scan again: "
            "it will carry on from there."
        ))
    except Exception as exc:  # noqa: BLE001 — a scan must never stay RUNNING
        _finish(scan, "FAILED", str(exc))


def _scan_list(scan: SwingScanDTO) -> None:
    members, used_saved = _load_members(scan.index)
    with _lock:
        scan.total = len(members)
        scan.usedSavedList = used_saved

    try:
        benchmark = swing_price_store.load(fetch.BENCHMARK)
    except fetch.RateLimited:
        raise
    except (bars.BarsError, fetch.FetchError):
        benchmark = None  # relative strength is blank, the setups still work

    with ThreadPoolExecutor(max_workers=FETCH_WORKERS, thread_name_prefix="swing-fetch") as pool:
        futures = {pool.submit(_scan_symbol, m, benchmark): m for m in members}
        for future in as_completed(futures):
            symbol = futures[future]["symbol"]
            try:
                stock = future.result()
            except fetch.RateLimited:
                pool.shutdown(wait=False, cancel_futures=True)
                raise
            except Exception as exc:  # noqa: BLE001 — isolate one bad symbol
                with _lock:
                    scan.processed += 1
                    scan.failures.append(SwingFailureDTO(
                        symbol=symbol, reason=str(exc),
                        retryable=not isinstance(exc, bars.BarsError),
                    ))
                continue
            with _lock:
                scan.processed += 1
                scan.stocks.append(stock)

    with _lock:
        scan.asOfBar = max((s.barDate for s in scan.stocks), default=None)
        for stock in scan.stocks:
            # A signal on an old price is not a signal on the latest close.
            if stock.verdict == "BUY" and stock.barDate < scan.asOfBar:
                stock.verdict = "WATCH"
                stock.entryPrice = stock.stopLoss = stock.targetPrice = None
                stock.reason = f"Signal is from {stock.barDate}; newer prices are missing. {stock.reason}"
        # Buys first, then most traded; the symbol keeps ties in a stable order.
        scan.stocks.sort(key=lambda s: (VERDICT_ORDER[s.verdict], -(s.turnoverCr or 0), s.symbol))
        scan.failures.sort(key=lambda f: f.symbol)
        all_failed = len(scan.failures) == scan.total
        reason = scan.failures[0].reason if scan.failures else "The list was empty"
    if all_failed:
        _finish(scan, "FAILED", f"No stock could be loaded. First error: {reason}")
    else:
        _finish(scan, "DONE")


def _finish(scan: SwingScanDTO, status: str, error: str | None = None) -> None:
    finished = datetime.now(tz=timezone.utc)
    with _lock:
        scan.status = status
        scan.errorMessage = error
        scan.finishedAt = finished.isoformat()
        if status == "DONE":
            scan.refreshAfter = (finished + swing_price_store.KEEP_FOR).isoformat()


def _save(scan: SwingScanDTO) -> None:
    """Replace the saved scan of this list; from then on it is read from there."""
    with SessionLocal() as db:
        swing_repository.upsert_scan(
            db, scan.index, scan.model_dump(mode="json"), datetime.fromisoformat(scan.finishedAt)
        )
    with _lock:
        _live.pop(scan.index, None)


def _load_members(index: str) -> tuple[list[dict], bool]:
    try:
        return fetch.index_csv(index), False
    except Exception:  # noqa: BLE001 — NSE often refuses cloud servers
        saved = LISTS_DIR / f"{fetch.INDEX_FILES[index]}.csv"
        return fetch.parse_index_csv(saved.read_bytes()), True


def _scan_symbol(member: dict, benchmark) -> SwingStockDTO:
    series = swing_price_store.load(member["symbol"])
    if len(series) < MIN_BARS:
        raise bars.BarsError(f"only {len(series)} days of price history")
    features = setups.Features(series, benchmark)
    i = len(series) - 1
    tradeable, turnover = setups.liquid(features, i, MIN_PRICE, MIN_TURNOVER_CR)
    hits = setups.evaluate(features, i, setups.SCANNED) if tradeable else []
    verdict, reason, trigger = _verdict(features, i, tradeable, hits)
    entry = {"BUY": series.last.close, "WATCH": trigger}.get(verdict)
    stop, target = _exit_plan(entry, features.atr14[i])
    volume_x, strength = features.vol_x(i), features.rs_125[i]
    return SwingStockDTO(
        symbol=member["symbol"],
        name=member["name"] or member["symbol"],
        industry=member["industry"],
        verdict=verdict,
        reason=reason,
        setups=[hit["setup"] for hit in hits],
        barDate=series.last.date.isoformat(),
        close=round(series.last.close, 2),
        triggerLevel=trigger,
        entryPrice=None if stop is None else round(entry, 2),
        stopLoss=stop,
        targetPrice=target,
        volumeX=None if volume_x is None else round(volume_x, 2),
        relativeStrength=None if strength is None else round(strength, 2),
        turnoverCr=round(turnover, 1) if turnover else None,
    )


def _exit_plan(entry: float | None, atr: float | None) -> tuple[float | None, float | None]:
    """(stop, target), both rounded away from the entry to the paisa."""
    if not entry or not atr:
        return None, None
    stop = math.floor((entry - STOP_ATR * atr) * 100) / 100
    risk = entry - stop
    if stop <= 0 or risk / entry * 100 < MIN_RISK_PCT:
        return None, None
    return stop, math.ceil(round((entry + TARGET_R * risk) * 100, 6)) / 100


def _verdict(features, i: int, tradeable: bool, hits: list[dict]) -> tuple[str, str, float | None]:
    """(verdict, reason, trigger level). Only an entry setup can make a BUY."""
    if not tradeable:
        if features.closes[i] < MIN_PRICE:
            return "DONT_BUY", f"Price is under \u20b9{MIN_PRICE:.0f}, below the scan's minimum.", None
        return "DONT_BUY", "Too thinly traded to enter and exit easily.", None
    entries = [hit for hit in hits if hit["setup"] not in setups.WATCH]
    matched = entries or hits
    if not matched:
        return "DONT_BUY", NO_SETUP_REASON.get(features.stage(i), "No entry signal."), None
    reason = "; ".join(hit["why"] for hit in matched)
    return "BUY" if entries else "WATCH", reason[0].upper() + reason[1:], matched[0]["trigger_level"]
