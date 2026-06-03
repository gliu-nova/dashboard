# Daily Dashboard

A clean, beautiful Python CLI tool that shows a personal daily dashboard with:

- 🌤️ **Today's weather** (powered by free Open-Meteo API, no key required)
- ✅ **Tasks / Todo list**
- 📝 **Recent journal notes**

Run `daily` and get a nice overview every morning (or whenever).

## Features

- Single command `daily` (or `daily dashboard`)
- `daily note "..."` — quick journal entry for today
- `daily task add "..."` / `daily task list`
- Smart first-run setup for location (optional IP-based detection with confirmation)
- Fully local data (JSON files in `~/.daily-dashboard/`)
- Pretty terminal UI using Rich
- Easy to extend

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
# or
daily config set-location --lat 37.7749 --lon -122.4194 --city "San Francisco"

# See current config
daily config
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
