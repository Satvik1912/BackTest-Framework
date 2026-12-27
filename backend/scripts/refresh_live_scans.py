"""Run the swing scans on this computer and save them to the live database.

Yahoo refuses price downloads from the live server, but not from a home
connection. The live site reads scans from its database, so results saved here
show up there at once. The usual 12-hour rule applies: a list saved more
recently than that is left alone.

Setup, once: create backend/.env.live (git ignores it) with one line:
    LIVE_DATABASE_URL=postgresql://user:password@host/database

Run from the backend folder:
    python scripts/refresh_live_scans.py            # every list
    python scripts/refresh_live_scans.py nifty50    # only the lists you name
"""
import os
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND / ".env.live"
# The Nifty 500 contains every other list, so once it is done the rest are
# worked out from saved prices without downloading them again.
LISTS = ("nifty500", "nifty100", "nifty50", "next50", "midcap150", "smallcap250")


def live_database_url() -> str:
    lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines() if ENV_FILE.exists() else []
    for line in lines:
        key, _, value = line.partition("=")
        if key.strip() == "LIVE_DATABASE_URL" and value.strip():
            url = value.strip().strip("\"'")
            # Hosts often hand out postgres://, which SQLAlchemy does not accept.
            return url.replace("postgres://", "postgresql://", 1)
    sys.exit(f"Add a line LIVE_DATABASE_URL=... to {ENV_FILE} first.")


def refresh(service, index: str) -> bool:
    """Scan one list. False when it failed."""
    scan = service.start_scan(index)
    if scan.status == "DONE":
        print(f"{index}: already saved, next refresh after {scan.refreshAfter}")
        return True
    shown = -1
    while scan.status == "RUNNING":
        if scan.total and scan.processed // 50 != shown:
            shown = scan.processed // 50
            print(f"{index}: {scan.processed} of {scan.total}", flush=True)
        time.sleep(1)
        scan = service.get_scan(index)
    if scan.status == "FAILED" or scan.errorMessage:
        print(f"{index}: failed. {scan.errorMessage}")
        return False
    buys = [s.symbol for s in scan.stocks if s.verdict == "BUY"]
    print(f"{index}: saved {len(scan.stocks)} stocks. Buy: {', '.join(buys) or 'none'}")
    return True


def main() -> None:
    wanted = sys.argv[1:] or LISTS
    unknown = [name for name in wanted if name not in LISTS]
    if unknown:
        sys.exit(f"Unknown list: {', '.join(unknown)}. Choose from: {', '.join(LISTS)}")

    # Must be set before the app is imported: the connection is made from it.
    os.environ["DATABASE_URL"] = live_database_url()
    sys.path.insert(0, str(BACKEND))
    from sqlalchemy.exc import SQLAlchemyError

    from services import swing_scan_service

    try:
        for index in wanted:
            if not refresh(swing_scan_service, index):
                sys.exit(1)
    except SQLAlchemyError as exc:
        # The full message can contain the connection details, so leave it out.
        sys.exit(f"The live database could not be used ({type(exc).__name__}). "
                 f"Check LIVE_DATABASE_URL: it must be the external address.")


if __name__ == "__main__":
    main()
