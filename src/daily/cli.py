"""
Daily Dashboard CLI entry point.

Uses Click for command structure:
- `daily` (no subcommand) and `daily dashboard` both show the rich dashboard.
- `daily note "..."` for quick journal entries (or bare `daily note` to open editor).
- `daily task ...` group for todos (add, list, done, undo, remove, clear-done).
- `daily config ...` for location setup (required for weather).

Everything is deliberately simple and well-commented so it's easy to extend.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import click
from rich import box
from rich.console import Console
from rich.table import Table

from . import __version__
from .config import load_config, save_config
from .dashboard import render_dashboard
from .store import DataStore
from .weather import (
    auto_configure_location,
    get_weather_for_dashboard,
    save_location,
)


console = Console()


@click.group(invoke_without_command=True)
@click.version_option(__version__, prog_name="daily")
@click.pass_context
def cli(ctx: click.Context) -> None:
    """
    Daily Dashboard — journal, tasks, weather, markets, economy, sports, calendar & more.

    Run `daily` by itself to see today's rich dashboard.
    """
    ctx.ensure_object(dict)

    # If the user just typed `daily` with no subcommand, show the dashboard.
    if ctx.invoked_subcommand is None:
        _show_dashboard()


def _show_dashboard() -> None:
    """Internal helper so both bare `daily` and `daily dashboard` work."""
    cfg: Dict[str, Any] = load_config()
    store = DataStore()
    weather: Optional[Dict[str, Any]] = get_weather_for_dashboard()
    pending_tasks: List[Dict[str, Any]] = store.list_tasks(include_done=False)
    all_tasks: List[Dict[str, Any]] = store.list_tasks(include_done=True)
    done_count = sum(1 for t in all_tasks if t.get("done"))
    journal: List[Dict[str, Any]] = store.get_recent_journal(limit=5)

    # Fetch integrations (best effort, modules handle missing keys/deps)
    cal_events = None
    mkt_data = None
    econ_data = None
    sports_data = None
    hol_info = None

    try:
        from . import calendar as cal_mod
        if cfg.get("show_calendar") and cal_mod.is_calendar_connected():
            cal_events = cal_mod.get_today_events(6)
    except Exception:
        pass

    try:
        from . import markets as mkt_mod
        if cfg.get("show_markets"):
            mkt_data = mkt_mod.get_market_snapshot()
    except Exception:
        pass

    try:
        from . import economy as econ_mod
        if cfg.get("show_economy"):
            econ_data = econ_mod.get_economic_snapshot(cfg)
    except Exception:
        pass

    try:
        from . import sports as sports_mod
        if cfg.get("show_sports"):
            sports_data = sports_mod.get_sports_snapshot()
    except Exception:
        pass

    try:
        from . import holidays as hol_mod
        if cfg.get("show_holidays"):
            hol_info = hol_mod.get_holiday_info(cfg)
    except Exception:
        pass

    render_dashboard(
        console=console,
        config=cfg,
        tasks=pending_tasks,
        done_count=done_count,
        total_tasks=len(all_tasks),
        journal=journal,
        weather=weather,
        calendar_events=cal_events,
        market_data=mkt_data,
        econ_data=econ_data,
        sports_data=sports_data,
        holiday_info=hol_info,
    )


@cli.command("dashboard")
def dashboard_cmd() -> None:
    """Show the full dashboard (weather, tasks, journal + markets, economy, sports, calendar, holidays if configured)."""
    _show_dashboard()


@cli.command("note")
@click.argument("text", nargs=-1, required=False)
def note_cmd(text: tuple[str, ...] | None) -> None:
    """
    Add a journal note for today.

    With text:
        daily note "I felt great today because the build went smoothly."

    Without text (opens your $EDITOR for a longer entry):
        daily note
    """
    full_text = ""
    if text:
        full_text = " ".join(text).strip()

    if not full_text:
        # No text provided on command line → open editor for multi-line note
        edited = click.edit(
            "# Write your journal entry above. Save and close the editor to submit.\n"
            "# Empty file or only comments = cancelled.\n\n"
        )
        if not edited:
            click.echo("No note entered (editor cancelled or empty).")
            return
        # Strip common editor comment lines and whitespace
        lines = []
        for line in edited.splitlines():
            if line.strip().startswith("#"):
                continue
            lines.append(line)
        full_text = "\n".join(lines).strip()

    if not full_text:
        click.echo("Note is empty after editing. Nothing saved.")
        return

    store = DataStore()
    entry = store.add_note(full_text)
    click.echo(f"✓ Note saved for {entry['date']}")


@cli.group("task")
def task_group() -> None:
    """Manage your task list: add, list, done, undo, remove, clear-done."""
    pass


@task_group.command("add")
@click.argument("text", nargs=-1, required=True)
def task_add(text: tuple[str, ...]) -> None:
    """Add a new pending task. Example: daily task add "Ship the CLI"."""
    full_text = " ".join(text).strip()
    if not full_text:
        click.echo("Error: task text cannot be empty.", err=True)
        raise click.Abort()

    store = DataStore()
    task = store.add_task(full_text)
    click.echo(f"✓ Task #{task['id']} added: {task['text']}")


@task_group.command("list")
@click.option(
    "--all", "show_all", is_flag=True, help="Show completed tasks in addition to pending ones."
)
def task_list(show_all: bool) -> None:
    """List tasks. By default only pending tasks are shown. Uses a nice table."""
    store = DataStore()
    tasks = store.list_tasks(include_done=show_all)

    if not tasks:
        msg = "No tasks found."
        if not show_all:
            msg += " (use --all to include completed tasks)"
        click.echo(msg)
        return

    # Pretty Rich output for the list command (consistent with dashboard)
    table = Table(title="Tasks", box=box.SIMPLE, show_header=True, header_style="bold")
    table.add_column("#", justify="right", style="cyan", no_wrap=True)
    table.add_column("Status", justify="center")
    table.add_column("Task")

    for t in tasks:
        status = "✓" if t.get("done") else " "
        style = "dim" if t.get("done") else ""
        table.add_row(str(t.get("id", "?")), status, t.get("text", ""), style=style)

    console.print(table)


@task_group.command("done")
@click.argument("task_id", type=int)
def task_done(task_id: int) -> None:
    """Mark a task as done. Example: daily task done 3"""
    store = DataStore()
    if store.mark_done(task_id):
        task = store.get_task(task_id)
        text = task["text"] if task else ""
        click.echo(f"✓ Task #{task_id} marked done: {text}")
    else:
        click.echo(f"Task #{task_id} not found or already done.", err=True)
        raise click.Abort()


@task_group.command("undo")
@click.argument("task_id", type=int)
def task_undo(task_id: int) -> None:
    """Undo a completed task (mark not done). Example: daily task undo 3"""
    store = DataStore()
    if store.mark_undone(task_id):
        task = store.get_task(task_id)
        text = task["text"] if task else ""
        click.echo(f"↩ Task #{task_id} marked not done: {text}")
    else:
        click.echo(f"Task #{task_id} not found or not done yet.", err=True)
        raise click.Abort()


@task_group.command("remove")
@click.argument("task_id", type=int)
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompt.")
def task_remove(task_id: int, yes: bool) -> None:
    """Permanently remove a task. (You can also just use the ID with other tools; alias 'rm' documented in --help)"""
    store = DataStore()
    task = store.get_task(task_id)
    if not task:
        click.echo(f"Task #{task_id} not found.", err=True)
        raise click.Abort()

    if not yes:
        if not click.confirm(f"Remove task #{task_id}: {task['text']} ?"):
            click.echo("Cancelled.")
            return

    if store.remove_task(task_id):
        click.echo(f"🗑 Removed task #{task_id}.")
    else:
        click.echo(f"Failed to remove #{task_id}.", err=True)
        raise click.Abort()


@task_group.command("clear-done")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompt.")
def task_clear_done(yes: bool) -> None:
    """Remove all completed tasks."""
    store = DataStore()
    count = sum(1 for t in store.list_tasks(include_done=True) if t.get("done"))
    if count == 0:
        click.echo("No completed tasks to clear.")
        return

    if not yes:
        if not click.confirm(f"Delete all {count} completed task(s)?"):
            click.echo("Cancelled.")
            return

    removed = store.clear_done_tasks()
    click.echo(f"🗑 Cleared {removed} completed task(s).")


# Support the common short alias `daily task rm 3`
task_group.add_command(task_remove, name="rm")


@cli.group("config")
def config_group() -> None:
    """View or update settings (primarily your location for weather)."""
    pass


@config_group.command("show")
def config_show() -> None:
    """Print the current configuration."""
    cfg = load_config()
    click.echo("Current configuration (~/.daily-dashboard/config.json):")
    for key, value in cfg.items():
        click.echo(f"  {key}: {value}")


@config_group.command("auto")
def config_auto() -> None:
    """
    Attempt to detect your location from your public IP address.

    This uses a free service (ip-api.com) and asks for your confirmation
    before saving anything.
    """
    click.echo("Detecting approximate location from IP (free service, no key)...")
    loc = auto_configure_location()

    if not loc or loc.get("lat") is None:
        click.echo(
            "Could not auto-detect location (offline, VPN, or rate limit).",
            err=True,
        )
        click.echo(
            "You can set it manually:\n"
            "  daily config set-location --lat 37.7749 --lon -122.4194 --city \"San Francisco\""
        )
        return

    city = loc.get("city") or "Unknown"
    region = loc.get("region") or ""
    country = loc.get("country") or ""
    click.echo(f"Detected: {city}, {region}, {country}")
    click.echo(f"  Latitude: {loc['lat']}")
    click.echo(f"  Longitude: {loc['lon']}")

    if not click.confirm("Save this as your weather location?"):
        click.echo("Cancelled. No changes made.")
        return

    save_location(loc["lat"], loc["lon"], city, units="c")
    click.echo("✓ Location saved! Run `daily` (or `daily dashboard`) to see the weather.")


@config_group.command("set-location")
@click.option("--lat", type=float, required=True, help="Latitude (e.g. 37.7749)")
@click.option("--lon", type=float, required=True, help="Longitude (e.g. -122.4194)")
@click.option("--city", default=None, help="Optional display name (e.g. 'San Francisco')")
@click.option(
    "--units",
    type=click.Choice(["c", "f"], case_sensitive=False),
    default="c",
    help="Temperature units: c (Celsius) or f (Fahrenheit)",
)
def config_set_location(lat: float, lon: float, city: Optional[str], units: str) -> None:
    """Manually set your location (required for weather to work)."""
    save_location(lat, lon, city, units)
    city_part = f" ({city})" if city else ""
    click.echo(f"✓ Location saved: {lat}, {lon}{city_part}  units={units}")
    click.echo("Run `daily` to refresh the dashboard.")


@config_group.command("set-dc")
@click.option(
    "--units",
    type=click.Choice(["c", "f"], case_sensitive=False),
    default="c",
    help="Temperature units (default Celsius)",
)
def config_set_dc(units: str) -> None:
    """Convenience: Set location to Washington, DC (Eastern Time / America/New_York)."""
    # Approx coords for Washington, DC
    save_location(38.9072, -77.0369, "Washington, DC", units)
    click.echo(f"✓ Location set to Washington, DC (Eastern Time)  units={units}")
    click.echo("Run `daily` (or `daily dashboard`) to see weather for the area.")


@config_group.command("set-fred-key")
@click.argument("api_key")
def config_set_fred_key(api_key: str) -> None:
    """Store a FRED API key (free from https://fred.stlouisfed.org/docs/api/api_key.html) for richer economy data."""
    cfg = load_config()
    cfg["fred_api_key"] = api_key.strip()
    save_config(cfg)
    click.echo("✓ FRED API key saved. Economy indicators will be richer on next `daily`.")


@cli.command("web")
@click.option("--port", default=5000, type=int, help="Port to run the local web server on.")
@click.option("--no-browser", is_flag=True, help="Do not automatically open the browser.")
@click.option(
    "--host",
    default="0.0.0.0",
    help="Host to bind to (default 0.0.0.0 for easy local access; 127.0.0.1 for strict local-only).",
)
def web_cmd(port: int, no_browser: bool, host: str) -> None:
    """Start a local web interface (browser-based dashboard + forms for notes/tasks).

    Requires Flask: pip install "daily-dashboard[web]" or ".[full]"
    The web UI and terminal CLI share the exact same data files.

    Note: Defaults to --host 0.0.0.0 (broad local access) so `daily web` works out of
    the box via http://localhost:PORT. Use --host 127.0.0.1 for local-only if preferred.
    """
    try:
        from .web import run_web
    except ImportError:
        click.secho(
            "The web UI requires Flask.\nInstall it with:  pip install 'daily-dashboard[web]'",
            fg="yellow",
            err=True,
        )
        raise click.Abort()

    run_web(port=port, open_browser=not no_browser, host=host)


@cli.group("calendar")
def calendar_group() -> None:
    """Google Calendar integration commands."""
    pass


@calendar_group.command("auth")
def calendar_auth() -> None:
    """Authenticate with Google to show today's events in the dashboard."""
    try:
        from . import calendar as cal_mod
    except ImportError:
        click.secho("Calendar support not installed. pip install 'daily-dashboard[calendar]'", fg="yellow", err=True)
        raise click.Abort()

    if cal_mod.run_auth_flow():
        click.echo("✓ Done. Run `daily` to see today's events (if any).")
    else:
        click.echo("Authentication did not complete.")


@calendar_group.command("status")
def calendar_status() -> None:
    """Check Google Calendar connection status."""
    try:
        from . import calendar as cal_mod
        connected = cal_mod.is_calendar_connected()
    except ImportError:
        connected = False

    if connected:
        click.echo("✓ Google Calendar is connected. Today's events will appear on `daily`.")
    else:
        click.echo("Not connected. Run: daily calendar auth")


# Make the group itself the callable for the console script entry point.
if __name__ == "__main__":
    cli(obj={})
