"""Beautiful dashboard rendering using Rich.

This module is intentionally pure-presentation. All data loading
happens in the caller (cli.py) so the renderer stays easy to test
or reuse.
"""

from datetime import date
from typing import Any, Dict, List, Optional

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text


def _format_date_header() -> str:
    """E.g. 'Wednesday, June 4, 2026'."""
    return date.today().strftime("%A, %B %d, %Y")


def render_dashboard(
    console: Optional[Console] = None,
    config: Optional[Dict[str, Any]] = None,
    tasks: Optional[List[Dict[str, Any]]] = None,
    journal: Optional[List[Dict[str, Any]]] = None,
    weather: Optional[Dict[str, Any]] = None,
    done_count: int = 0,
    total_tasks: int = 0,
) -> None:
    """
    Render the full daily dashboard to the terminal.

    All arguments are optional so you can call it for quick demos.
    In normal use, cli.py passes the live data.
    """
    console = console or Console()
    today_str = _format_date_header()

    # Header
    header = Text()
    header.append("Daily Dashboard", style="bold cyan")
    header.append(f"  —  {today_str}", style="dim")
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
            "[bold cyan]daily config set-location --lat 37.77 --lon -122.42 --city \"SF\"[/]"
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
    console.print("[dim]Tip: run [bold]daily --help[/bold] to see all commands[/dim]")
