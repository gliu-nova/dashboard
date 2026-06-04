# Daily Dashboard

A clean, beautiful Python CLI tool that shows a personal daily dashboard with:

- 🌤️ **Today's weather** (free Open-Meteo)
- 📅 **Google Calendar** (today's events, optional)
- 📈 **Markets** (S&P500/SPY, VIX, top cryptos, oil, FX)
- 📊 **Economy** (inflation, unemployment, rates, yield curve, housing, PMI, claims, sentiment, retail sales, etc. via FRED)
- 🏈 **Sports** (NFL, Champions League, World Cup, ATP tennis)
- 🗓️ **Holidays & special days**
- ✅ **Tasks / Todo list**
- 📝 **Recent journal notes** (terminal + optional local web UI)

Run `daily` and get a nice overview every morning (or whenever).

## Features

- Single command `daily` (or `daily dashboard`)
- `daily note "..."` — quick journal entry for today (or bare `daily note` for editor)
- Full task management (`add`, `list`, `done`, `undo`, `remove`, `clear-done`)
- Smart first-run setup for location (optional IP-based detection with confirmation)
- `daily config set-dc` for quick Washington DC / Eastern Time
- Dashboard automatically uses your computer's local date & timezone
- **Integrations**: Google Calendar, live-ish markets/crypto, broad economy indicators (FRED), sports scores, holidays/special days
- Fully local data (JSON files in `~/.daily-dashboard/`)
- Pretty terminal UI using Rich + optional local web UI (`daily web`)
- Easy to extend (new modules in src/daily/)

## Installation (from source)

```bash
# Clone or copy this project
cd first-grok-project

# Install in editable mode (gives you the `daily` command)
pip install -e .

# (Optional) dev tools
pip install -e ".[dev]"
```

After install, `daily --help` should work from anywhere.

### Optional Web Interface

```bash
pip install "daily-dashboard[web]"
daily web
```

This starts a local server (usually at http://127.0.0.1:5000) with a simple browser UI where you can:
- See the current dashboard (weather, tasks, recent notes)
- Add journal entries
- Add and complete tasks

The web UI and the terminal `daily` command use **exactly the same data files**, so you can mix and match freely. Close the terminal window (or Ctrl+C) to stop the web server.

## Quick Start

```bash
# See the dashboard (also just `daily`)
daily dashboard

# Add a journal note (quick one-liner)
daily note "I felt great today because the project is going well."

# Or open $EDITOR for a longer / multi-line note
daily note

# Add tasks
daily task add "Finish Grok Build project"
daily task add "Write unit tests"

# List, complete, and manage tasks
daily task list
daily task done 1
daily task list --all
daily task remove 2   # or `rm`

# Setup weather (important for dashboard)
daily config auto          # Detect location via IP (with your confirmation)
# or use the new East Coast preset
daily config set-dc

# See current config
daily config

# Bonus: local web UI (optional)
pip install "daily-dashboard[web]"
daily web                  # opens http://localhost:5000 (binds to 0.0.0.0 by default for easy access)
```

The very first `daily` (before location is set) will show a helpful message instead of crashing.

## Commands

| Command                              | Description                                      |
|--------------------------------------|--------------------------------------------------|
| `daily`                              | Show the full dashboard                          |
| `daily dashboard`                    | Show weather + pending tasks + recent notes      |
| `daily note "text..."`               | Quick journal entry for today                    |
| `daily note`                         | Open $EDITOR for a longer multi-line note        |
| `daily task add "text"`              | Add a new task                                   |
| `daily task list`                    | List pending tasks (`--all` to include done)     |
| `daily task done 3`                  | Mark task #3 done                                |
| `daily task undo 3`                  | Undo / re-open task #3                           |
| `daily task remove 2` (or `rm`)      | Delete a task (with confirm)                     |
| `daily task clear-done`              | Bulk delete all completed tasks                  |
| `daily config`                       | Show current configuration                       |
| `daily config auto`                  | Auto-detect location using IP (prompts you)      |
| `daily config set-location ...`      | Manually set lat/lon/city/units                  |
| `daily config set-dc`                | Quick preset: Washington, DC + Eastern Time      |
| `daily web`                          | Start local browser UI (add notes/tasks via web) |

## Data & Privacy

All data is stored locally:

- `~/.daily-dashboard/config.json` — your location + preferences
- `~/.daily-dashboard/data.json` — tasks and journal entries

**Weather & location detection**:
- Weather uses the completely free [Open-Meteo](https://open-meteo.com/) API (no key, no account).
- Optional location detection uses [IP-API.com](https://ip-api.com/) (free, no key) — only when you run `daily config auto` and confirm.
- You can always set lat/lon manually. No data is sent unless you explicitly run weather-related commands.

## Extending

The code is deliberately modular (one file per concern):

- `src/daily/cli.py` — Click groups, argument parsing, all user commands
- `src/daily/config.py` — data directory, config load/save (lat/lon/units)
- `src/daily/store.py` — all persistence for tasks + journal (atomic JSON)
- `src/daily/weather.py` — Open-Meteo + IP geolocation + WMO emoji map
- `src/daily/dashboard.py` — Rich panels, tables, and pretty layout

To add a feature:

1. Add logic (or use existing helpers like `mark_done`) in `store.py`
2. Wire a new command under the group in `cli.py` (e.g. `@task_group.command("done")`)
3. (Optional) surface it in the dashboard or add richer output

New capabilities already added as follow-on work:
- `daily task done <id>`, `undo`, `remove` / `rm`, `clear-done`
- Bare `daily note` launches `$EDITOR` (click.edit) for long-form entries
- `task list` now renders a pretty Rich table
- Dashboard shows pending/total task counts in the title

Future ideas (still trivial to add):
- Full `journal` subcommand with list/search/delete
- Task due dates, priorities, or tags
- Daily streak / simple stats command (`daily stats`)
- Export (to markdown, CSV, etc.)
- Configurable editor or themes

All code is heavily commented.

## Integrations (new in this version)

The dashboard can now pull in many more data sources. Most are best-effort and degrade gracefully if a source is unavailable or rate-limited.

### Quick setup for popular ones

```bash
# Markets, crypto, VIX, oil, currencies (no keys, included in core)
daily   # should show Markets section

# Economic indicators (FRED - free key recommended)
# 1. Get free key: https://fred.stlouisfed.org/docs/api/api_key.html
# 2. Add to config
python -c '
import json
from pathlib import Path
p = Path.home() / ".daily-dashboard/config.json"
cfg = json.loads(p.read_text()) if p.exists() else {}
cfg["fred_api_key"] = "YOUR_KEY_HERE"
p.write_text(json.dumps(cfg, indent=2))
print("FRED key saved")
'
daily   # Economy section appears

# Holidays / special days (automatic)
# Google Calendar (optional extra)
pip install "daily-dashboard[calendar]"
daily calendar auth   # follow OAuth flow (needs client_secret.json from Google Cloud)
daily   # Calendar events for today appear
```

### Other commands
- `daily calendar status`
- Edit `~/.daily-dashboard/config.json` to toggle sections (`show_markets`, `show_sports`, etc.)

Supported highlights:
- **Markets**: SPY/S&P500, VIX, top cryptos, oil, major FX (EUR, CNY, etc.)
- **Economy**: Fed funds, unemployment, CPI, 10Y treasury, mortgage rates, yield curve, jobless claims, retail sales, consumer sentiment, housing prices, PMI proxies (via FRED + yfinance)
- **Sports**: NFL, Champions League, World Cup soccer, ATP tennis (via public ESPN endpoints)
- **Holidays/Special**: US (and some other countries) holidays + common special days (Valentine's, etc.) + weekend flag
- **Calendar**: Today's Google Calendar events (read-only)

All new data appears in additional panels on the main `daily` dashboard.

## Development

```bash
pip install -e ".[dev]"
ruff check src/
# (add pytest later)
```

## License

MIT (or whatever you choose).

---

Built as a first Grok Build project. Clean, commented, and meant to be hacked on.
