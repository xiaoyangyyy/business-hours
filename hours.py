"""Parse OSM-style opening hours into weekly fields."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from opening_hours import OpeningHours, State

WEEK_START = datetime(2026, 3, 2, 0, 0, 0)  # Monday, away from Christmas
DAYS = [
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
]
PH_RE = re.compile(r"(?:^|;)\s*((?:PH|SH)[^;]*)", re.IGNORECASE)
TIME_RE = re.compile(r"(\d{1,2}):(\d{2})")


def holiday_flag(raw: str) -> bool | None:
    match = PH_RE.search(raw or "")
    if not match:
        return None
    text = match.group(1)
    low = text.lower()
    if re.search(r"\b(off|closed)\b", low):
        return False
    if "24/7" in low or TIME_RE.search(text) or re.search(r"\bopen\b", low):
        return True
    return None


def _hhmm(minutes: int) -> str:
    minutes = max(0, int(minutes))
    if minutes > 24 * 60:
        extra = minutes - 24 * 60
        if extra >= 12 * 60:
            return "24:00"
        return f"{extra // 60:02d}:{extra % 60:02d}+1"
    if minutes == 24 * 60:
        return "24:00"
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _close_minutes(day_start, end) -> int:
    day_end = day_start + timedelta(days=1)
    if end <= day_end:
        return int((end - day_start).total_seconds() // 60)
    # Overnight spill into the next morning.
    if end <= day_end + timedelta(hours=12):
        return int((end - day_start).total_seconds() // 60)
    # Still open through the next day: this calendar day closes at midnight.
    return 24 * 60


def parse_hours(raw: str) -> dict | None:
    if not raw or not str(raw).strip():
        return None
    text = str(raw).strip()
    try:
        oh = OpeningHours(text)
    except Exception:
        return None

    week_end = WEEK_START + timedelta(days=7)
    try:
        intervals = list(oh.intervals(WEEK_START, week_end + timedelta(days=1)))
    except Exception:
        return None

    open_seconds = 0.0
    unknown = False
    overnight = False
    open_3am = False
    day_first = {d: None for d in DAYS}
    day_last = {d: None for d in DAYS}
    day_open_flag = {d: False for d in DAYS}

    for start, end, state, _comment in intervals:
        if state == State.UNKNOWN:
            unknown = True
            continue
        if state != State.OPEN or end <= start:
            continue
        overlap_start = max(start, WEEK_START)
        overlap_end = min(end, week_end)
        if overlap_end > overlap_start:
            open_seconds += (overlap_end - overlap_start).total_seconds()
        if end.date() > start.date():
            overnight = True

        for i, name in enumerate(DAYS):
            day_start = WEEK_START + timedelta(days=i)
            day_end = day_start + timedelta(days=1)
            # Attribute an interval to the day it starts, including overnight spill.
            if start < day_end and end > day_start and start >= day_start - timedelta(hours=12):
                if start >= day_start or (start < day_start and end > day_start and start.hour >= 12):
                    # Prefer the opening that begins on this day.
                    pass
            starts_today = day_start <= start < day_end
            spill_from_yesterday = start < day_start < end
            if starts_today:
                day_open_flag[name] = True
                start_min = start.hour * 60 + start.minute
                close_min = _close_minutes(day_start, end)
                prev = day_first[name]
                if prev is None or prev == 0 and start_min > 0:
                    day_first[name] = start_min
                elif start_min < prev:
                    day_first[name] = start_min
                if day_last[name] is None or close_min > day_last[name]:
                    day_last[name] = close_min
            elif spill_from_yesterday:
                close_min = _close_minutes(day_start, end)
                if not day_open_flag[name]:
                    day_open_flag[name] = True
                    day_first[name] = 0
                    day_last[name] = close_min
                elif day_first[name] == 0 and (day_last[name] is None or close_min > day_last[name]):
                    day_last[name] = close_min

    for i in range(7):
        t = WEEK_START + timedelta(days=i, hours=3)
        try:
            if oh.is_open(t):
                open_3am = True
                overnight = True
        except Exception:
            pass

    weekly_hours = round(max(open_seconds, 0) / 3600.0, 2)
    parsed_any = weekly_hours > 0
    out = {
        "hours_parsed": parsed_any,
        "hours_unknown": unknown,
        "weekly_hours": weekly_hours if parsed_any else None,
        "overnight": overnight if parsed_any else None,
        "open_3am": open_3am if parsed_any else None,
        "holiday_open": holiday_flag(text),
    }
    for name in DAYS:
        if not day_open_flag[name]:
            out[f"{name}_open"] = None
            out[f"{name}_close"] = None
            out[f"{name}_closed"] = True if parsed_any or not unknown else None
            continue
        out[f"{name}_open"] = _hhmm(day_first[name] or 0)
        close_min = day_last[name]
        if close_min is None:
            out[f"{name}_close"] = None
        elif close_min >= 24 * 60:
            out[f"{name}_close"] = _hhmm(close_min)
            overnight = True
        elif close_min == 24 * 60:
            out[f"{name}_close"] = "24:00"
        else:
            out[f"{name}_close"] = _hhmm(close_min)
        out[f"{name}_closed"] = False

    if weekly_hours >= 167:
        out["overnight"] = True
        out["open_3am"] = True
        out["weekly_hours"] = 168.0
        for name in DAYS:
            out[f"{name}_open"] = "00:00"
            out[f"{name}_close"] = "24:00"
            out[f"{name}_closed"] = False
    elif parsed_any:
        out["overnight"] = overnight
        out["open_3am"] = open_3am
    return out


def parse_many(values: list[str]) -> dict[str, dict | None]:
    cache: dict[str, dict | None] = {}
    for raw in values:
        if raw not in cache:
            cache[raw] = parse_hours(raw)
    return cache
