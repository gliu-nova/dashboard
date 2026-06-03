"""Beautiful dashboard rendering using Rich.

This module is intentionally pure-presentation. All data loading
happens in the caller (cli.py) so the renderer stays easy to test
or reuse.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

# Optional integrations (import here so dashboard can render even if some extras missing)
try:
    from . import calendar as cal_mod
except Exception:
    cal_mod = None  # type: ignore

try:
    from . import economy as econ_mod
except Exception:
    econ_mod = None  # type: ignore

try:
    from . import holidays as hol_mod
except Exception:
    hol_mod = None  # type: ignore

try:
    from . import markets as mkt_mod
except Exception:
    mkt_mod = None  # type: ignore

try:
    from . import sports as sports_mod
except Exception:
    sports_mod = None  # type: ignore


def _format_date_header() -> str:
    """E.g. 'Wednesday, June 4, 2026'."""
    return date.today().strftime("%A, %B %d, %Y")


def _get_local_timezone() -> str:
    """Return a human-friendly local timezone name (e.g. 'America/New_York' or 'EDT')."""
    try:
        tz = datetime.now().astimezone().tzinfo
        # tzname() can give 'EDT' etc., str(tz) often gives the IANA name
        name = getattr(tz, "key", None) or str(tz) or "Local"
        # Clean up common cases
        if name.startswith("tzlocal."):
            name = "Local"
        return name
    except Exception:
        return "Local"


def render_dashboard(
    console: Optional[Console] = None,
    config: Optional[Dict[str, Any]] = None,
    tasks: Optional[List[Dict[str, Any]]] = None,
    journal: Optional[List[Dict[str, Any]]] = None,
    weather: Optional[Dict[str, Any]] = None,
    done_count: int = 0,
    total_tasks: int = 0,
    # New integration data (all optional)
    calendar_events: Optional[List[Dict[str, Any]]] = None,
    market_data: Optional[Dict[str, Any]] = None,
    econ_data: Optional[Dict[str, Any]] = None,
    sports_data: Optional[Dict[str, Any]] = None,
    holiday_info: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Render the full daily dashboard to the terminal.

    All arguments are optional so you can call it for quick demos.
    In normal use, cli.py passes the live data.
    """
    console = console or Console()
    today_str = _format_date_header()
    tz_name = _get_local_timezone()

    # Header
    header = Text()
    header.append("Daily Dashboard", style="bold cyan")
    header.append(f"  —  {today_str}", style="dim")
    header.append(f"  ({tz_name})", style="dim cyan")
    console.print(header)
    console.print()

    # --- WEATHER ---
    if weather and weather.get("temp") is not None:
        unit_sym = "°F" if weather.get("units") == "f" else "°C"
        temp = weather["temp"]
        app = weather.get("apparent_temp")
        feels = f" (feels like {app}{unit_sym})" if app is not None else ""
        wind = weather.get("wind_speed")
        wind_part = f"  •  {wind} km/h wind" if wind is not None else ""

        city = config.get("city") if config else None
        loc = city or f"{weather.get('lat', '?'):.2f}, {weather.get('lon', '?'):.2f}"

        weather_content = (
            f"{weather.get('emoji', '🌡️')}  "
            f"[bold]{temp}{unit_sym}{feels}[/bold]\n"
            f"{weather.get('desc', 'Current conditions')}{wind_part}\n"
            f"[dim]{loc}[/dim]"
        )
        console.print(
            Panel(
                weather_content,
                title="[bold blue]Weather[/bold blue]",
                border_style="blue",
                box=box.ROUNDED,
                padding=(0, 1),
            )
        )
    else:
        hint = (
            "Run [bold cyan]daily config auto[/] (recommended) or\n"
            "[bold cyan]daily config set-dc[/] for Washington DC / Eastern Time\n"
            "or [bold cyan]daily config set-location --lat ... --lon ...[/]"
        )
        console.print(
            Panel(
                f"[yellow]Location not set — weather unavailable[/yellow]\n{hint}",
                title="[bold yellow]Weather[/bold yellow]",
                border_style="yellow",
                box=box.ROUNDED,
            )
        )

    console.print()

    # --- TASKS ---
    pending = tasks or []
    if total_tasks > 0:
        task_title = f"[bold green]Tasks[/bold green]  [dim]({len(pending)} pending / {total_tasks} total)[/dim]"
    else:
        task_title = "[bold green]Tasks[/bold green]"

    if pending:
        task_table = Table(
            box=box.SIMPLE,
            show_header=True,
            header_style="bold",
            padding=(0, 1),
        )
        task_table.add_column("#", justify="right", style="cyan", no_wrap=True)
        task_table.add_column("Task", style="white")
        for t in pending:
            task_table.add_row(str(t.get("id", "?")), t.get("text", ""))
        console.print(
            Panel(
                task_table,
                title=task_title,
                border_style="green",
                box=box.ROUNDED,
                padding=(0, 0),
            )
        )
    else:
        console.print(
            Panel(
                "[green]No pending tasks. Great job![/green]\n"
                "Add one with [bold]daily task add \"Ship the feature\"[/]",
                title=task_title,
                border_style="green",
                box=box.ROUNDED,
            )
        )

    console.print()

    # --- JOURNAL ---
    recent = journal or []
    if recent:
        journal_table = Table(
            box=box.SIMPLE,
            show_header=False,
            padding=(0, 1),
        )
        journal_table.add_column("Date", style="dim", no_wrap=True)
        journal_table.add_column("Note")
        for entry in recent:
            txt = (entry.get("text", "") or "").splitlines()[0].strip()
            if len(txt) > 70:
                txt = txt[:67] + "..."
            if "\n" in (entry.get("text", "") or ""):
                txt += "  [+more]"
            journal_table.add_row(entry.get("date", ""), txt)
        console.print(
            Panel(
                journal_table,
                title="[bold magenta]Recent Journal[/bold magenta]",
                border_style="magenta",
                box=box.ROUNDED,
                padding=(0, 0),
            )
        )
    else:
        console.print(
            Panel(
                "No entries yet.\n"
                "Capture a thought with [bold]daily note \"Today was...\"[/]",
                title="[bold magenta]Journal[/bold magenta]",
                border_style="magenta",
                box=box.ROUNDED,
            )
        )

    console.print()

    # --- HOLIDAYS / SPECIAL DAY ---
    cfg = config or {}
    if cfg.get("show_holidays", True) and hol_mod is not None:
        hinfo = holiday_info or hol_mod.get_holiday_info(cfg)
        if hinfo.get("is_special"):
            parts = []
            if hinfo.get("is_holiday"):
                parts.append(f"Holiday: {hinfo.get('holiday_name')}")
            if hinfo.get("special_days"):
                parts.append(" | ".join(hinfo["special_days"]))
            if hinfo.get("is_weekend"):
                parts.append("Weekend")
            content = " • ".join(parts) or "Special day"
            console.print(
                Panel(content, title="[bold yellow]Today[/bold yellow]", border_style="yellow", box=box.ROUNDED)
            )
            console.print()

    # --- GOOGLE CALENDAR ---
    if cfg.get("show_calendar", True) and cal_mod is not None:
        events = calendar_events
        if events is None:
            events = cal_mod.get_today_events(6) if cal_mod.is_calendar_connected() else None

        if events and not (len(events) == 1 and "error" in events[0]):
            cal_table = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
            cal_table.add_column("Time", style="dim")
            cal_table.add_column("Event")
            for ev in events:
                if "error" in ev:
                    continue
                start = ev.get("start", "")
                if "T" in start:
                    start = start.split("T")[1][:5]
                elif ev.get("all_day"):
                    start = "All day"
                cal_table.add_row(start, ev.get("summary", ""))
            console.print(
                Panel(cal_table, title="[bold cyan]Calendar (Today)[/bold cyan]", border_style="cyan", box=box.ROUNDED)
            )
            console.print()
        elif cfg.get("google_calendar_enabled"):
            console.print(
                Panel(
                    "Run [bold]daily calendar auth[/] to connect Google Calendar",
                    title="[bold cyan]Calendar[/bold cyan]",
                    border_style="cyan",
                    box=box.ROUNDED,
                )
            )
            console.print()

    # --- MARKETS ---
    if cfg.get("show_markets", True) and mkt_mod is not None:
        mdata = market_data or mkt_mod.get_market_snapshot()
        if mdata and "error" not in mdata:
            mkt_lines = []
            if mdata.get("spy"):
                ch = mdata.get("spy_change_pct", 0)
                ch_str = f"{'+' if ch >= 0 else ''}{ch}%"
                mkt_lines.append(f"SPY: {mdata['spy']} ({ch_str})")
            if mdata.get("vix"):
                mkt_lines.append(f"VIX: {mdata['vix']}")
            if mdata.get("oil", {}).get("price_usd"):
                mkt_lines.append(f"Oil: ${mdata['oil']['price_usd']}")
            if mdata.get("crypto"):
                crypto_str = ", ".join(
                    f"{c['symbol']}:{c['price']}" for c in mdata["crypto"][:3] if "price" in c
                )
                if crypto_str:
                    mkt_lines.append(f"Crypto: {crypto_str}")

            if mkt_lines:
                console.print(
                    Panel(
                        "\n".join(mkt_lines),
                        title="[bold green]Markets[/bold green]",
                        border_style="green",
                        box=box.ROUNDED,
                    )
                )
                console.print()

    # --- ECONOMY SNAPSHOT ---
    if cfg.get("show_economy", True) and econ_mod is not None:
        edata = econ_data or econ_mod.get_economic_snapshot(cfg)
        if edata:
            econ_lines = []
            for key in ["fed_funds", "unemployment", "inflation_cpi", "10y_treasury", "mortgage_30y", "yield_curve_10y2y"]:
                item = edata.get(key)
                if item:
                    val = item.get("value")
                    econ_lines.append(f"{item.get('label', key)}: {val}")
            if econ_lines:
                console.print(
                    Panel(
                        "\n".join(econ_lines[:6]),
                        title="[bold magenta]Economy (recent)[/bold magenta]",
                        border_style="magenta",
                        box=box.ROUNDED,
                    )
                )
                console.print()

    # --- SPORTS ---
    if cfg.get("show_sports", True) and sports_mod is not None:
        sdata = sports_data or sports_mod.get_sports_snapshot()
        if sdata:
            sport_lines = []
            for league in ("nfl", "champions_league", "world_cup", "atp_tennis"):
                games = sdata.get(league, [])
                for g in games[:2]:
                    if "error" in g:
                        continue
                    score = f"{g.get('away_score', '?')}-{g.get('home_score', '?')}" if g.get("home_score") else g.get("status", "")
                    sport_lines.append(f"{league.upper()}: {g.get('away')} @ {g.get('home')} {score}")
            if sport_lines:
                console.print(
                    Panel(
                        "\n".join(sport_lines[:5]),
                        title="[bold red]Sports[/bold red]",
                        border_style="red",
                        box=box.ROUNDED,
                    )
                )
                console.print()

    console.print("[dim]Tip: run [bold]daily --help[/bold] to see all commands[/dim]")
