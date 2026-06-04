"""Beautiful dashboard rendering using Rich.

This module is intentionally pure-presentation. All data loading
happens in the caller (cli.py) so the renderer stays easy to test
or reuse.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from rich import box
from rich.console import Console, Group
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
    if weather and (weather.get("temp_c") is not None or weather.get("temp") is not None):
        # Support both old (single unit) and new (dual) format
        temp_c = weather.get("temp_c") or weather.get("temp")
        temp_f = weather.get("temp_f") or (round(temp_c * 9/5 + 32, 1) if temp_c else None)
        app_c = weather.get("apparent_temp_c") or weather.get("apparent_temp")
        app_f = weather.get("apparent_temp_f") or (round(app_c * 9/5 + 32, 1) if app_c else None)

        wind = weather.get("wind_speed")
        wind_part = f"  •  {wind} km/h wind" if wind is not None else ""

        city = config.get("city") if config else None
        loc = city or f"{weather.get('lat', '?'):.2f}, {weather.get('lon', '?'):.2f}"

        feels = f" (feels {app_c}°C / {app_f}°F)" if app_c is not None else ""

        # Build dynamic hourly like Google (temp + precip at points in the day)
        hourly = weather.get("hourly") or []
        hourly_content = ""
        if hourly:
            parts = []
            for h in hourly[:6]:
                pp = h.get("precipitation_probability") or 0
                p = f" {pp}%" if pp else ""
                parts.append(f"{h['hour_label']} {h['emoji']} {h['temp_c']}°{p}")
            hourly_content = "\n[dim]Hourly:[/dim] " + "   ".join(parts)

        weather_content = (
            f"{weather.get('emoji', '🌡️')}  "
            f"[bold]{temp_c}°C / {temp_f}°F{feels}[/bold]\n"
            f"{weather.get('desc', 'Current conditions')}{wind_part}\n"
            f"[dim]{loc}[/dim]"
            + hourly_content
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
            mkt_text = Text()

            # SPY - google style
            if mdata.get("spy"):
                ch_pct = mdata.get("spy_change_pct", 0)
                ch_abs = mdata.get("spy_change_abs", 0)
                color = "green" if ch_pct >= 0 else "red"
                mkt_text.append("SPY ", style="bold")
                mkt_text.append(f"{mdata['spy']}", style="bold")
                mkt_text.append(f"  {ch_abs:+.2f} ({ch_pct:+.2f}%)", style=color)
                if mdata.get("spy_52w_low") and mdata.get("spy_52w_high"):
                    mkt_text.append(f"\n52w: {mdata['spy_52w_low']} - {mdata['spy_52w_high']}")
                if mdata.get("spy_sparkline"):
                    mkt_text.append(f"\nTrend: {mdata['spy_sparkline']}")
                mkt_text.append("\n")

            if mdata.get("vix"):
                mkt_text.append(f"VIX: {mdata['vix']}")
                if mdata.get("vix_change_pct") is not None:
                    ch = mdata["vix_change_pct"]
                    color = "green" if ch >= 0 else "red"
                    mkt_text.append(f"  {ch:+.1f}%", style=color)
                if mdata.get("vix_sparkline"):
                    mkt_text.append(f"  {mdata['vix_sparkline']}")
                mkt_text.append("\n")

            if mdata.get("oil"):
                oil = mdata["oil"]
                ch = oil.get("change_pct", 0)
                color = "green" if ch >= 0 else "red"
                mkt_text.append("Oil: ", style="bold")
                mkt_text.append(f"${oil.get('price_usd')}", style="bold")
                if oil.get("change_pct") is not None:
                    mkt_text.append(f"  {oil.get('change_pct'):+.1f}%", style=color)
                if oil.get("52w_low") and oil.get("52w_high"):
                    mkt_text.append(f"\n52w: ${oil['52w_low']} - ${oil['52w_high']}")
                if oil.get("sparkline"):
                    mkt_text.append(f"\nTrend: {oil['sparkline']}")
                mkt_text.append("\n")

            if mdata.get("crypto"):
                mkt_text.append("Crypto: ")
                for i, c in enumerate(mdata["crypto"][:4]):
                    if "price" in c:
                        ch = c.get("change_24h", 0) or 0
                        color = "green" if ch >= 0 else "red"
                        price_str = c.get('price_fmt') or c.get('price')
                        mkt_text.append(f"{c['symbol']} {price_str}", style="bold")
                        mkt_text.append(f" ({ch:+.1f}%)", style=color)
                        if i < 3:
                            mkt_text.append("  ")
                mkt_text.append("\n")

            if mdata.get("currencies") and mdata["currencies"].get("rates"):
                rates = mdata["currencies"]["rates"]
                mkt_text.append("FX (vs USD): " + "  ".join(f"{k}:{v}" for k,v in list(rates.items())[:6]))

            if mkt_text.plain.strip():
                console.print(
                    Panel(
                        mkt_text,
                        title="[bold green]Markets[/bold green]",
                        border_style="green",
                        box=box.ROUNDED,
                        padding=(0, 1),
                    )
                )
                console.print()

    # --- ECONOMY SNAPSHOT ---
    if cfg.get("show_economy", True) and econ_mod is not None:
        edata = econ_data or econ_mod.get_economic_snapshot(cfg)
        if edata:
            econ_text = Text()
            spark_func = getattr(mkt_mod, 'make_sparkline', None) if mkt_mod else None
            econ_display = [
                ("fed_funds", "Interest/Fed Funds Rate"),
                ("unemployment", "Unemployment Rate"),
                ("inflation_cpi", "Inflation (CPI YoY %)"),
                ("10y_treasury", "10Y Treasury Yield"),
                ("mortgage_30y", "30Y Mortgage Rate"),
                ("yield_curve_10y2y", "Yield Curve 10Y-2Y"),
                ("initial_claims", "Initial Jobless Claims"),
                ("consumer_sentiment", "Consumer Sentiment"),
                ("retail_sales", "Retail Sales"),
                ("pmi_manufacturing", "PMI Manufacturing"),
                ("housing_cs", "Housing Prices (Case-Shiller)")
            ]
            for key, label in econ_display:
                item = edata.get(key) if edata else None
                if item:
                    val = item.get("value")
                    econ_text.append(f"{label}: {val}")
                    ch = item.get("change_pct")
                    if ch is not None:
                        color = "green" if ch >= 0 else "red"
                        econ_text.append(f"  {ch:+.1f}%", style=color)
                    if item.get("history") and item["history"].get("values") and spark_func:
                        hist_vals = item["history"]["values"][-30:]  # ~1-2mo for visual, full 1y+ in web UI
                        econ_text.append(f"  {spark_func(hist_vals, 6)}")
                    econ_text.append("\n")
            if not econ_text.plain.strip():
                econ_text.append("N/A (use `daily config set-fred-key YOURKEY` for live data + trends)\n")
            if econ_text.plain.strip():
                console.print(
                    Panel(
                        econ_text,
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
            table = Table(
                show_header=False,
                box=box.SIMPLE,
                padding=(0, 1),
                expand=True,
                border_style="red",
            )
            table.add_column("League", style="bold red", width=13, no_wrap=True)
            table.add_column("Match", overflow="fold")
            table.add_column("Score / Status", justify="right", overflow="fold")
            table.add_column("When", style="dim cyan", justify="right", width=9)

            league_icons = {
                "nfl": "🏈",
                "champions_league": "⚽",
                "world_cup": "🌍",
                "atp_tennis": "🎾",
                "wta_tennis": "🎾",
            }
            max_per = {"atp_tennis": 6, "wta_tennis": 3, "default": 2}

            for league in ("nfl", "champions_league", "world_cup", "atp_tennis", "wta_tennis"):
                games = sdata.get(league, []) or []
                mx = max_per.get(league, max_per["default"])
                for g in games[:mx]:
                    if "error" in g:
                        continue
                    icon = league_icons.get(league, "🏅")
                    lname = league.upper().replace("_", " ")
                    away = g.get("away") or "?"
                    home = g.get("home") or "?"
                    match_str = f"{away} @ {home}"

                    # score/status with color
                    has_score = g.get("home_score") is not None
                    if has_score:
                        base = f"{g.get('away_score')}-{g.get('home_score')}"
                        # only append sets/score-detail if this looks like a completed tennis or real result (avoid schedule times that land in sets for future games)
                        if g.get("sets") and (g.get("is_final") or (int(g.get("away_score") or 0) + int(g.get("home_score") or 0) > 0)):
                            sets_short = g["sets"].split(": ", 1)[-1] if ": " in g["sets"] else g["sets"]
                            base = f"{base} ({sets_short})"
                    else:
                        base = g.get("status", "") or "—"

                    st = str(g.get("status", "")).lower()
                    if g.get("is_final") or "final" in st or "retired" in st:
                        score_cell = Text(base, style="green")
                    elif g.get("is_live") or "live" in st or "progress" in st:
                        score_cell = Text(base, style="red")
                    else:
                        score_cell = Text(base, style="yellow")

                    when = g.get("date_display") or ""
                    if not when and g.get("time"):
                        when = str(g.get("time"))[:10]
                    # fallback for tennis schedule times that landed in sets
                    if not when and g.get("sets") and not has_score:
                        when = str(g.get("sets"))[:12]

                    table.add_row(f"{icon} {lname}", match_str, score_cell, when)

            if table.row_count > 0:
                console.print(
                    Panel(
                        table,
                        title="[bold red]Sports[/bold red]",
                        border_style="red",
                        box=box.ROUNDED,
                        subtitle="[dim]recent + upcoming • via ESPN[/dim]",
                    )
                )
                console.print()

    console.print("[dim]Tip: run [bold]daily --help[/bold] to see all commands[/dim]")
