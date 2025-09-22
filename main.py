#!/usr/bin/env python3
import re
import sys
import json
import subprocess
from datetime import datetime, date, timedelta, time
from zoneinfo import ZoneInfo

import requests
import pandas as pd

# ── CONFIG ────────────────────────────────────────────────────────────────────
PRAYER_PAGE = "https://www.islam-krakow.pl/pl/strona-glowna"
TZ = ZoneInfo("Europe/Warsaw")
CAL_NAME = "Prayer Times (Kraków)"

# If you want Telegram notifications as well, set these and flip USE_TELEGRAM=True
USE_TELEGRAM = False
TELEGRAM_BOT_TOKEN = "PUT_YOUR_BOT_TOKEN_HERE"
TELEGRAM_CHAT_ID = "PUT_YOUR_CHAT_ID_HERE"

# Which prayers to notify for (keys are normalized below)
PRAYERS_TO_USE = ["fajr", "dhuhr", "asr", "maghrib", "isha"]
EVENT_DURATION_MIN = 15   # calendar event length
# ──────────────────────────────────────────────────────────────────────────────

# Robust labels in PL/EN (edit/extend if the site wording changes)
LABELS = {
    "fajr":   [r"fajr", r"fajr?", r"fad[zż]r", r"salat[ -]?fajr"],
    "sunrise":[r"sunrise", r"wsch[oó]d"],
    "dhuhr":  [r"dhuhr", r"zuhr", r"zuhur", r"po\W?łudnie"],
    "asr":    [r"asr", r"asar"],
    "maghrib":[r"maghrib", r"magrib", r"zach[oó]d"],
    "isha":   [r"isha", r"i[sš]a", r"ʿ?[iī]sh[āa]"],
}

TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")

def normalize_label(txt: str) -> str | None:
    t = re.sub(r"\s+", " ", txt.strip().lower())
    for key, pats in LABELS.items():
        for p in pats:
            if re.search(p, t, flags=re.IGNORECASE):
                return key
    return None

def extract_from_tables(html: str) -> dict:
    """
    Try to read any HTML tables and pick the one that looks like a prayer-time table.
    Returns dict like {"fajr": "04:35", "dhuhr": "12:34", ...}
    """
    out = {}
    try:
        tables = pd.read_html(html)
    except Exception:
        tables = []

    for df in tables:
        # Standardize headers to strings
        df.columns = [str(c) for c in df.columns]
        # Search every cell for a label + time partner in same row
        for _, row in df.iterrows():
            row_strs = [str(x) for x in row.to_list()]
            # Collect times in the row
            times = [m.group(0) for cell in row_strs for m in [TIME_RE.search(str(cell))] if m]
            if not times:
                continue
            # Try to find which prayer this row is about
            row_text = " ".join(row_strs)
            key = normalize_label(row_text)
            if key and key not in out:
                out[key] = times[0]

        # If we have enough after this table, stop early
        if all(k in out for k in PRAYERS_TO_USE):
            break
    return out

def extract_from_text(html: str) -> dict:
    """
    Fallback: scan text blocks near labels for hh:mm.
    """
    out = {}
    # Break into lines to keep label/time proximity
    lines = re.split(r"[\r\n]+", re.sub(r"<[^>]+>", " ", html))
    for ln in lines:
        key = normalize_label(ln)
        if key and key not in out:
            m = TIME_RE.search(ln)
            if m:
                out[key] = m.group(0)
    return out

def fetch_today_times() -> dict:
    r = requests.get(PRAYER_PAGE, timeout=20)
    r.raise_for_status()
    html = r.text

    data = extract_from_tables(html)
    # Fill any missing from text
    if not all(k in data for k in PRAYERS_TO_USE):
        fallback = extract_from_text(html)
        for k in PRAYERS_TO_USE:
            if k not in data and k in fallback:
                data[k] = fallback[k]

    # Basic sanity: must have at least 3 prayers to proceed
    have = [k for k in PRAYERS_TO_USE if k in data]
    if len(have) < 3:
        raise RuntimeError("Could not confidently parse enough prayer times from the page.")
    return {k: data[k] for k in PRAYERS_TO_USE if k in data}

def to_dt(tstr: str) -> datetime:
    hh, mm = map(int, tstr.split(":"))
    today = date.today()
    return datetime(today.year, today.month, today.day, hh, mm, tzinfo=TZ)

def applescript_calendar(prayers: dict):
    """
    Create/refresh today's events with 0-minute alert in an iCloud calendar named CAL_NAME.
    We delete any existing events in that calendar for *today* first (idempotent daily run).
    """
    # Build an AppleScript that:
    # 1) Creates the calendar if needed
    # 2) Deletes today's events in that calendar
    # 3) Adds new events + alert at event time (display alarm, 0 minutes)
    today = date.today()
    day_start = datetime(today.year, today.month, today.day, 0, 0, tzinfo=TZ)
    day_end = day_start + timedelta(days=1)

    # AppleScript date strings expect system locale; pass via ISO and parse using 'date' isn't great.
    # Instead, we pass epoch seconds and use 'date (theDateSeconds as integer)' with 'current date' math.
    def epoch(d: datetime) -> int:
        return int(d.timestamp())

    events_js = []
    for key, tstr in prayers.items():
        if key not in PRAYERS_TO_USE:
            continue
        start_dt = to_dt(tstr)
        end_dt = start_dt + timedelta(minutes=EVENT_DURATION_MIN)
        title = {
            "fajr": "Fajr",
            "dhuhr": "Dhuhr",
            "asr": "Asr",
            "maghrib": "Maghrib",
            "isha": "Isha"
        }.get(key, key.capitalize())
        # Pack as JSON string to avoid quoting headaches
        events_js.append({
            "title": title,
            "start": epoch(start_dt),
            "end": epoch(end_dt)
        })

    payload = json.dumps(events_js)

    osa = f'''
set theEvents to {payload}
set calName to "{CAL_NAME}"

tell application "Calendar"
    if not (exists calendar calName) then
        make new calendar with properties {{name:calName}}
    end if
    set theCal to calendar calName

    -- delete today's old events
    set dayStart to (date ((do shell script "python3 - <<'PY'\nfrom datetime import datetime, timedelta, timezone\nimport sys\nprint(int({int(day_start.timestamp())}))\nPY")) as integer)
    set dayEnd to (date ((do shell script "python3 - <<'PY'\nfrom datetime import datetime, timedelta, timezone\nimport sys\nprint(int({int(day_end.timestamp())}))\nPY")) as integer)

    set oldEvents to (every event of theCal whose start date ≥ dayStart and start date < dayEnd)
    repeat with e in oldEvents
        delete e
    end repeat

    -- create today’s events with an alert at time 0
    repeat with ev in theEvents
        set tTitle to (title of ev) as string
        set tStart to (date (start of ev)) -- epoch seconds
        set tEnd to (date (end of ev))

        set newEv to make new event at end of theCal with properties ¬
            {{summary:tTitle, start date:tStart, end date:tEnd, allday event:false}}
        tell newEv
            make new display alarm at end with properties {{trigger interval:0}}
        end tell
    end repeat
end tell
'''
    proc = subprocess.run(["osascript", "-e", osa], capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"AppleScript Calendar error: {proc.stderr.strip()}")

def notify_telegram(prayers: dict):
    if not USE_TELEGRAM:
        return
    import time as _time
    base = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    for key, tstr in prayers.items():
        title = key.capitalize()
        text = f"🕌 {title} today at {tstr} (Europe/Warsaw)"
        try:
            requests.post(base, data={"chat_id": TELEGRAM_CHAT_ID, "text": text}, timeout=10)
        except Exception:
            pass
        # be gentle
        _time.sleep(0.4)

def main():
    times = fetch_today_times()
    applescript_calendar(times)
    notify_telegram(times)
    print("Prayer times scheduled:", times)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(1)