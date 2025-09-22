# Prayer Times (Kraków) — iCloud Calendar Alerts

Fetch today’s prayer times from **[islam-krakow.pl](https://www.islam-krakow.pl/pl/strona-glowna)** and auto‑create iCloud Calendar events with alerts that notify you on **both Mac and iPhone**.

> Timezone: Europe/Warsaw. Runs daily on macOS via `launchd`.

---

## Features
- Scrapes today’s prayer times directly from the Kraków Islamic Center homepage.
- Creates/refreshes iCloud Calendar events for Fajr, Dhuhr, Asr, Maghrib, Isha.
- Alerts fire exactly at each prayer time on **Mac and iPhone** (thanks to iCloud).
- Optional Telegram push summary (toggle in script).

---

## Project Structure
```
prayer-times-krakow/
├─ daily_prayer_times.py            # main script
├─ requirements.txt                 # Python deps
├─ launchd/
│  └─ com.you.prayers.plist         # LaunchAgent (copied/symlinked to ~/Library/LaunchAgents/)
└─ README.md
```

---

## Prerequisites
- macOS (to run the daily job and create iCloud Calendar events)
- Python 3.9+ (for `zoneinfo`)
- iCloud Calendar enabled on both Mac & iPhone (same Apple ID)

---

## Install

1) **Clone & deps**
```bash
python3 -m venv .venv && source .venv/bin/activate   # optional but recommended
python3 -m pip install -r requirements.txt
```

2) **Configure script** (`daily_prayer_times.py`)
- (Optional) Toggle Telegram by setting `USE_TELEGRAM=True` and filling `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
- Adjust `PRAYERS_TO_USE` and `EVENT_DURATION_MIN` if you like.

3) **Test run once**
```bash
python3 daily_prayer_times.py
```
You should see a new **“Prayer Times (Kraków)”** calendar with today’s events on your Mac. If prompted, grant Calendar access.

---

## Set up the daily job (launchd)

The LaunchAgent must be present in `~/Library/LaunchAgents/` to run on your Mac account.

1) **Edit the sample plist** at `launchd/com.you.prayers.plist`:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.you.prayers</string>

  <!-- Run at 06:00 every day (Warsaw time). Change as you like. -->
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>6</integer>
    <key>Minute</key><integer>0</integer>
  </dict>

  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/python3</string>
    <string>/Users/yourname/path/to/prayer-times-krakow/daily_prayer_times.py</string>
  </array>

  <key>StandardOutPath</key><string>/tmp/prayers.out</string>
  <key>StandardErrorPath</key><string>/tmp/prayers.err</string>
  <key>RunAtLoad</key><true/>
</dict>
</plist>
```

2) **Deploy it** to LaunchAgents (copy or symlink):
```bash
mkdir -p ~/Library/LaunchAgents
cp launchd/com.you.prayers.plist ~/Library/LaunchAgents/com.you.prayers.plist
# or keep a live link so updates sync automatically:
# ln -s "$PWD/launchd/com.you.prayers.plist" ~/Library/LaunchAgents/com.you.prayers.plist
```

3) **Load it**:
```bash
launchctl unload ~/Library/LaunchAgents/com.you.prayers.plist 2>/dev/null || true
launchctl load  ~/Library/LaunchAgents/com.you.prayers.plist
```

That’s it—your Mac will run the script every morning at the time you configured and populate today’s events.

> **Notes**
> - `launchd` runs while your Mac user is logged in and the Mac is awake. If the Mac is asleep at the scheduled time, the job will run when it wakes.
> - Ensure the calendar is created under **iCloud** (not “On My Mac”). If needed, delete the local one and re-run.

---

## How notifications reach your iPhone
Events are created in an **iCloud Calendar** named **“Prayer Times (Kraków)”** with an alert at the event time (0‑minute display alarm). iCloud syncs these to your iPhone; Calendar notifications appear there automatically.

---

## Optional: Telegram push
1. Create a bot with **@BotFather** → get **bot token**.
2. Start a chat with your bot, send any message.
3. Visit `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` and copy your `chat.id`.
4. In `daily_prayer_times.py`, set:
```python
USE_TELEGRAM = True
TELEGRAM_BOT_TOKEN = "..."
TELEGRAM_CHAT_ID = "..."
```
When the script runs in the morning, it will send you a summary message.

---

## Customization
- **Run time**: edit `Hour`/`Minute` in the plist.
- **Event length**: `EVENT_DURATION_MIN` in the script (default 15 min).
- **Prayers included**: `PRAYERS_TO_USE` list.
- **Calendar name**: `CAL_NAME` in the script.

---

## Troubleshooting
- **No events created**: check `/tmp/prayers.err` for errors; ensure you granted Calendar permission.
- **Times missing/changed on the site**: update `LABELS` patterns in the script to match any new wording.
- **Not on iPhone**: in the Mac Calendar app, make sure the calendar appears under **iCloud** and is enabled on iPhone (Settings → Calendar → Accounts → iCloud).
- **Run now**: `launchctl kickstart -k gui/$UID/com.you.prayers` (on newer macOS) or run the script manually.

---

## Uninstall
```bash
launchctl unload ~/Library/LaunchAgents/com.you.prayers.plist
rm -f ~/Library/LaunchAgents/com.you.prayers.plist
# (optional) remove the calendar from Calendar.app
```

---

## Requirements
See `requirements.txt`:
```
pandas>=2.0.0
requests>=2.31.0
lxml>=4.9.0
beautifulsoup4>=4.12.0
```

---

## License
Add a license of your choice (MIT is a good default for personal projects).

---

## Acknowledgments
Prayer time source: [Islamic Cultural Centre in Kraków](https://www.islam-krakow.pl/pl/strona-glowna).

