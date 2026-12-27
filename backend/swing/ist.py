"""India Standard Time and the NSE session clock.

IST is UTC+5:30 all year: India has no daylight saving, so unlike a US market
clock this needs no rules and no time zone database. The session is 9:15 to
15:30 IST, with a pre-open auction from 9:00 to 9:15.

Trading holidays are deliberately NOT hardcoded here. A hardcoded list goes
stale and invents dates nobody checked; instead `last_session` reads the real
bars and reports the last day the exchange actually printed one.
"""

import datetime

IST = datetime.timedelta(hours=5, minutes=30)
OPEN = datetime.time(9, 15)
CLOSE = datetime.time(15, 30)
PRE_OPEN = datetime.time(9, 0)


def to_ist(utc):
    """A naive UTC datetime as naive IST."""
    return utc + IST


def ist_to_utc(local):
    """A naive IST datetime as naive UTC."""
    return local - IST


def utc_now():
    return datetime.datetime.utcnow()


def ist_now():
    return to_ist(utc_now())


def ts_to_ist(ts):
    """A Yahoo epoch second as naive IST."""
    return to_ist(datetime.datetime.utcfromtimestamp(ts))


def parse_now(text):
    """`--now "2026-12-24 15:30"` (IST) -> naive UTC. Date only means 15:30."""
    text = (text or "").strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            local = datetime.datetime.strptime(text, fmt)
        except ValueError:
            continue
        if fmt == "%Y-%m-%d":
            local = local.replace(hour=15, minute=30)
        return ist_to_utc(local)
    raise ValueError('--now wants "YYYY-MM-DD" or "YYYY-MM-DD HH:MM" in IST, got %r' % text)


def is_weekend(d):
    return d.weekday() >= 5


def session_state(now_utc):
    """('pre-open'|'open'|'closed'|'weekend', ist_datetime).

    'closed' covers holidays too: a holiday looks like any other closed day.
    Only the bars can say whether a weekday actually traded.
    """
    t = to_ist(now_utc)
    if is_weekend(t.date()):
        return "weekend", t
    if t.time() < PRE_OPEN:
        return "closed", t
    if t.time() < OPEN:
        return "pre-open", t
    if t.time() <= CLOSE:
        return "open", t
    return "closed", t


def hhmm(t):
    return t.strftime("%H:%M")


def stamp(now_utc):
    """'2026-12-24 15:30 IST', for printing."""
    return to_ist(now_utc).strftime("%Y-%m-%d %H:%M IST")
