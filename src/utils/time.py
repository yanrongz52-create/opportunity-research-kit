"""Time utilities — ISO-8601 parsing, day bucketing, half-open windows.

Standard library only. The closed product uses per-platform native time
fields with platform-specific names; this kit normalizes everything to
ISO-8601 UTC strings on ingest.
"""
from __future__ import annotations

from datetime import datetime, timezone, timedelta


def parse_ts(ts: str) -> datetime:
    """Parse an ISO-8601 timestamp into a timezone-aware UTC datetime.

    Accepts: "2026-06-04T12:34:56Z", "2026-06-04T12:34:56+00:00",
             "2026-06-04T12:34:56" (assumed UTC).
    """
    if not ts:
        raise ValueError("empty timestamp")
    s = ts.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def day_bucket(ts: str) -> str:
    """Return YYYY-MM-DD for an ISO timestamp."""
    return parse_ts(ts).strftime("%Y-%m-%d")


def in_window(ts: str, start_iso: str, end_iso_exclusive: str) -> bool:
    """Half-open [start, end) check on ISO timestamps."""
    t = parse_ts(ts)
    s = parse_ts(start_iso)
    e = parse_ts(end_iso_exclusive)
    return s <= t < e


def day_offset(ts: str, days: int) -> str:
    """Return ISO timestamp shifted by `days`. Used for trend windows."""
    return (parse_ts(ts) + timedelta(days=days)).isoformat()


def now_utc_iso() -> str:
    """Current UTC time in ISO-8601 with Z suffix."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
