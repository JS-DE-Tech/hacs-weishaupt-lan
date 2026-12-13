"""Read the SG local clock from a single bounded poll (#18)."""

from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

CLOCK_KEYS = (
    "sg_datum_jahr",
    "sg_datum_monat",
    "sg_datum_tag",
    "sg_uhrzeit_stunden",
    "sg_uhrzeit_minuten",
)
TIMESTAMP_KEY = "sg_device_time"
DRIFT_KEY = "sg_device_clock_drift"
CLOCK_DATA_KEYS = frozenset((*CLOCK_KEYS, TIMESTAMP_KEY, DRIFT_KEY))


def device_timestamp(values: Mapping[str, int], tz: ZoneInfo) -> datetime | None:
    """Resolve a local time only if it represents exactly one instant."""
    try:
        parts = [values[key] for key in CLOCK_KEYS]
        if any(type(value) is not int for value in parts) or not 0 <= parts[0] <= 99:
            return None
        wall = datetime(2000 + parts[0], *parts[1:])
    except (KeyError, TypeError, ValueError, OverflowError):
        return None

    # A spring gap never round-trips. An autumn fold yields two UTC instants.
    candidates = {}
    for fold in (0, 1):
        candidate = wall.replace(tzinfo=tz, fold=fold)
        utc = candidate.astimezone(timezone.utc)
        local = utc.astimezone(tz)
        if local.replace(tzinfo=None) == wall:
            candidates[utc] = local
    return next(iter(candidates.values())) if len(candidates) == 1 else None


def clock_from_poll(
    results: Mapping[str, Any],
    started: datetime,
    finished: datetime,
    timezone_name: str | None,
) -> dict[str, Any]:
    """Publish a complete fresh clock sample and signed minute-resolution drift."""
    if not timezone_name or started.utcoffset() is None or finished.utcoffset() is None:
        return {}
    try:
        # On v0.5.1 a header without payload can also parse as value_int=0.
        # All five SG clock registers must contain exactly one byte.
        if any(len(results[key]["value_hex"]) != 2 for key in CLOCK_KEYS):
            return {}
        values = {key: results[key]["value_int"] for key in CLOCK_KEYS}
        tz = ZoneInfo(timezone_name)
    except (KeyError, TypeError, ValueError, ZoneInfoNotFoundError):
        return {}

    started = started.astimezone(timezone.utc)
    finished = finished.astimezone(timezone.utc)
    elapsed = finished - started
    if not timedelta(0) <= elapsed <= timedelta(minutes=1):
        return {}
    start, end = started.astimezone(tz), finished.astimezone(tz)
    if start.date() != end.date() or start.utcoffset() != end.utcoffset():
        return {}

    timestamp = device_timestamp(values, tz)
    if timestamp is None:
        return {}
    reference = (started + elapsed / 2).replace(second=0, microsecond=0)
    drift = int((timestamp.astimezone(timezone.utc) - reference).total_seconds())
    return {
        **{key: results[key] for key in CLOCK_KEYS},
        TIMESTAMP_KEY: {"timestamp": timestamp},
        DRIFT_KEY: {"value_int": drift},
    }
