"""
Local web UI for Daily Dashboard (full integrations).

Run with: `daily web` (requires `pip install "daily-dashboard[web]"` or ".[full]").

Now mirrors the terminal `daily` dashboard including:
- Weather, Tasks, Journal (with add/mark done forms)
- Today (holidays/special days)
- Google Calendar (today's events)
- Markets with graphs (SPY + VIX + Oil trend charts with axes + % change colored, 52w, crypto mini-graphs with axes, FX)
- Economy indicators + trend graphs (interest/fed, mortgage, 10Y/treasury, unemployment, inflation, consumer sentiment, retail, PMI etc; requires FRED key)
- Sports scores (NFL, soccer, ATP + WTA tennis)

Data is shared live with the CLI via the same ~/.daily-dashboard/ files.
"""

import socket
import webbrowser
from typing import Any, Dict, List, Optional

from flask import Flask, jsonify, redirect, render_template_string, request, url_for

from .config import load_config
from .dashboard import _format_date_header, _get_local_timezone
from .store import DataStore
from .weather import get_weather_for_dashboard

# Optional integrations - same as CLI
try:
    from . import calendar as cal_mod
except Exception:
    cal_mod = None

try:
    from . import economy as econ_mod
except Exception:
    econ_mod = None

try:
    from . import holidays as hol_mod
except Exception:
    hol_mod = None

try:
    from . import markets as mkt_mod
except Exception:
    mkt_mod = None

try:
    from . import sports as sports_mod
except Exception:
    sports_mod = None

app = Flask(__name__)
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0  # no caching during dev


def _is_ajax(req) -> bool:
    """Detect AJAX/fetch requests to return JSON instead of redirect."""
    if req.headers.get("X-Requested-With") == "XMLHttpRequest":
        return True
    accept = req.headers.get("Accept", "")
    if "application/json" in accept:
        return True
    if req.is_json:
        return True
    return False



def _get_dashboard_data() -> Dict[str, Any]:
    """Collect the same data the terminal dashboard uses, plus all new integrations."""
    cfg = load_config()
    store = DataStore()
    weather = get_weather_for_dashboard()
    pending = store.list_tasks(include_done=False)
    recent_journal = store.get_recent_journal(limit=8)
    all_tasks = store.list_tasks(include_done=True)
    done_count = sum(1 for t in all_tasks if t.get("done"))
    done_tasks = [t for t in all_tasks if t.get("done")]

    data = {
        "date_header": _format_date_header(),
        "timezone": _get_local_timezone(),
        "config": cfg,
        "weather": weather,
        "pending_tasks": pending,
        "recent_journal": recent_journal,
        "done_count": done_count,
        "total_tasks": len(all_tasks),
        "done_tasks": done_tasks,
    }

    # New integrations (graceful if modules or keys missing)
    if hol_mod is not None and cfg.get("show_holidays", True):
        try:
            data["holiday_info"] = hol_mod.get_holiday_info(cfg)
        except Exception:
            pass

    if cal_mod is not None and cfg.get("show_calendar", True):
        try:
            # Always attempt so the UI can show helpful message
            data["calendar_events"] = cal_mod.get_today_events(6)
        except Exception:
            pass

    if mkt_mod is not None and cfg.get("show_markets", True):
        try:
            data["market_data"] = mkt_mod.get_market_snapshot()
        except Exception:
            pass

    if econ_mod is not None and cfg.get("show_economy", True):
        try:
            data["econ_data"] = econ_mod.get_economic_snapshot(cfg)
        except Exception:
            pass

    if sports_mod is not None and cfg.get("show_sports", True):
        try:
            data["sports_data"] = sports_mod.get_sports_snapshot()
        except Exception:
            pass

    return data


# Very lightweight inline HTML + Tailwind CDN so no extra static files are needed.
BASE_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Daily Dashboard • Web</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; }
    .dashboard-card { transition: box-shadow .1s ease; }
    .dashboard-card:hover { box-shadow: 0 10px 15px -3px rgb(0 0 0 / 0.1); }
  </style>
</head>
<body class="bg-zinc-950 text-zinc-200">
  <div class="max-w-4xl mx-auto p-6">
    <div class="flex items-center justify-between mb-6">
      <div>
        <h1 class="text-3xl font-semibold tracking-tight">Daily Dashboard</h1>
        <p class="text-zinc-400 text-sm">{{ data.date_header }} ({{ data.timezone }})</p>
      </div>
      <div class="text-right text-sm">
        <div class="text-emerald-400">Local web UI</div>
        <div class="text-zinc-500 text-xs">Data shared with <code>daily</code> CLI</div>
      </div>
    </div>

    {% with messages = get_flashed_messages() %}
      {% if messages %}
        <div class="mb-4">
          {% for msg in messages %}
            <div class="bg-emerald-900/60 border border-emerald-700 text-emerald-200 px-4 py-2 rounded mb-2">{{ msg }}</div>
          {% endfor %}
        </div>
      {% endif %}
    {% endwith %}

    <!-- Weather -->
    <div class="bg-zinc-900 rounded-2xl p-5 mb-6 dashboard-card border border-zinc-800">
      <div class="text-xs uppercase tracking-widest text-zinc-500 mb-1">Weather</div>
      {% if data.weather and (data.weather.temp_c is not none or data.weather.temp is not none) %}
        {% set tc = data.weather.temp_c or data.weather.temp %}
        {% set tf = data.weather.temp_f or (tc * 9/5 + 32) %}
        {% set ac = data.weather.apparent_temp_c or data.weather.apparent_temp %}
        {% set af = data.weather.apparent_temp_f or (ac * 9/5 + 32 if ac else none) %}
        <div class="flex items-baseline gap-3">
          <div class="text-5xl">{{ data.weather.emoji }}</div>
          <div>
            <span class="text-4xl font-semibold">{{ tc }}°C / {{ '%.1f'|format(tf) }}°F</span>
            {% if ac %}
              <span class="text-zinc-400 text-sm ml-1">(feels {{ '%.1f'|format(ac) }}°C / {{ '%.1f'|format(af) }}°F)</span>
            {% endif %}
          </div>
        </div>
        <div class="mt-1 text-lg">{{ data.weather.desc }}</div>
        <div class="text-zinc-400 text-sm">{{ data.weather.wind_speed }} km/h wind • {{ data.config.city or ((data.weather.lat|string) + ', ' + (data.weather.lon|string)) }}</div>

        {% if data.weather.hourly %}
        <div class="mt-3">
          <div class="text-[10px] uppercase tracking-widest text-zinc-500 mb-1">Hourly forecast</div>
          <div class="flex gap-1.5 overflow-x-auto pb-1 snap-x">
            {% for h in data.weather.hourly[:8] %}
            <div class="flex-shrink-0 w-[52px] text-center bg-zinc-800/70 rounded-lg p-1 text-[10px] snap-start border border-zinc-700/50">
              <div class="text-zinc-400 font-mono">{{ h.hour_label }}</div>
              <div class="text-xl leading-none my-0.5">{{ h.emoji }}</div>
              <div class="font-semibold tabular-nums">{{ h.temp_c }}°</div>
              {% if h.precipitation_probability %}
              <div class="text-[9px] text-sky-400">{{ h.precipitation_probability }}%</div>
              {% endif %}
            </div>
            {% endfor %}
          </div>
        </div>
        {% endif %}
      {% else %}
        <div class="text-amber-400">
          No location set for weather.<br>
          <span class="text-xs">Use the terminal: <code>daily config auto</code> or <code>daily config set-dc</code></span>
        </div>
      {% endif %}
    </div>

    <!-- Today / Holidays -->
    {% if data.holiday_info and data.holiday_info.is_special %}
    <div class="bg-yellow-900/30 border border-yellow-700 rounded-2xl p-4 mb-6 dashboard-card">
      <div class="text-xs uppercase tracking-widest text-yellow-400 mb-1">Today</div>
      <div class="text-sm">
        {% if data.holiday_info.is_holiday %}
          <span class="font-medium">Holiday: {{ data.holiday_info.holiday_name }}</span>
        {% endif %}
        {% if data.holiday_info.special_days %}
          {% for d in data.holiday_info.special_days %}{{ d }}{% if not loop.last %} • {% endif %}{% endfor %}
        {% endif %}
        {% if data.holiday_info.is_weekend %}
          <span class="text-yellow-300">Weekend</span>
        {% endif %}
      </div>
    </div>
    {% endif %}

    <!-- Calendar -->
    {% if data.calendar_events %}
    <div class="bg-zinc-900 rounded-2xl p-5 mb-6 border border-zinc-800 dashboard-card">
      <div class="flex items-center justify-between mb-2">
        <div class="text-xs uppercase tracking-widest text-cyan-400">Calendar (Today)</div>
        {% if data.calendar_events and data.calendar_events[0] is mapping and 'error' in data.calendar_events[0] %}
          <span class="text-[10px] text-amber-400">Run <code>daily calendar auth</code> in terminal</span>
        {% endif %}
      </div>
      {% if data.calendar_events and not (data.calendar_events[0] is mapping and 'error' in data.calendar_events[0]) %}
        <ul class="space-y-1 text-sm">
          {% for ev in data.calendar_events[:6] %}
            {% if ev is mapping and 'error' not in ev %}
            <li class="flex gap-3 bg-zinc-950/60 px-3 py-1 rounded">
              <span class="font-mono text-xs text-zinc-400 w-16 flex-shrink-0">{{ ev.start.split('T')[-1][:5] if 'T' in ev.start else 'All day' }}</span>
              <span>{{ ev.summary }}{% if ev.location %} <span class="text-zinc-500 text-xs">• {{ ev.location }}</span>{% endif %}</span>
            </li>
            {% endif %}
          {% endfor %}
        </ul>
      {% else %}
        <p class="text-zinc-400 text-sm">No events or not connected.</p>
      {% endif %}
    </div>
    {% endif %}

    <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
      <!-- Tasks -->
      <div id="tasks-card" class="bg-zinc-900 rounded-2xl p-5 border border-zinc-800 dashboard-card">
        <div class="flex items-center justify-between mb-3">
          <div>
            <span class="font-semibold">Tasks</span>
            <span class="text-xs text-zinc-500 ml-2">(<span id="task-pending-n">{{ data.pending_tasks|length }}</span> pending / <span id="task-total-n">{{ data.total_tasks }}</span> total)</span>
          </div>
          <a href="#add-task" class="text-xs px-2 py-1 bg-zinc-800 hover:bg-zinc-700 rounded">+ Add</a>
        </div>

        <ul id="pending-tasks-list" class="space-y-1 text-sm">
          {% for t in data.pending_tasks %}
            <li class="flex items-center gap-2 bg-zinc-950/60 px-3 py-1.5 rounded-lg" data-task-id="{{ t.id }}">
              <form method="post" action="{{ url_for('mark_done', task_id=t.id) }}" class="mark-done-form flex-1 flex items-center gap-2">
                <button type="submit" class="text-emerald-400 hover:text-emerald-300" title="Mark done">☐</button>
                <span class="flex-1">{{ t.text }}</span>
              </form>
              <form method="post" action="{{ url_for('delete_task', task_id=t.id) }}" class="delete-task-form">
                <button type="submit" class="text-red-400 hover:text-red-300" title="Delete">🗑</button>
              </form>
            </li>
          {% endfor %}
        </ul>
        <p id="no-pending-msg" class="text-zinc-400 text-sm {% if data.pending_tasks %}hidden{% endif %}">No pending tasks. Nice!</p>

        <div id="done-header" class="mt-3 text-xs text-zinc-400 {% if not data.done_tasks %}hidden{% endif %}">Completed (<span id="done-count">{{ data.done_tasks|length }}</span>)</div>
        <ul id="done-tasks-list" class="space-y-1 text-sm {% if not data.done_tasks %}hidden{% endif %}">
          {% for t in data.done_tasks %}
            <li class="flex items-center gap-2 bg-zinc-950/60 px-3 py-1.5 rounded-lg text-zinc-400" data-task-id="{{ t.id }}">
              <form method="post" action="{{ url_for('mark_undo', task_id=t.id) }}" class="mark-undo-form flex items-center">
                <button type="submit" class="text-emerald-400 hover:text-emerald-300" title="Undo">✓</button>
              </form>
              <span class="flex-1 line-through">{{ t.text }}</span>
              <form method="post" action="{{ url_for('delete_task', task_id=t.id) }}" class="delete-task-form">
                <button type="submit" class="text-red-400 hover:text-red-300" title="Delete">🗑</button>
              </form>
            </li>
          {% endfor %}
        </ul>

        <form id="add-task" method="post" action="{{ url_for('add_task') }}" class="mt-4 flex gap-2">
          <input name="text" placeholder="New task..." class="flex-1 bg-zinc-950 border border-zinc-700 focus:border-zinc-500 rounded px-3 py-1.5 text-sm outline-none" required>
          <button type="submit" class="px-4 py-1.5 bg-emerald-600 hover:bg-emerald-500 rounded text-sm font-medium">Add</button>
        </form>
      </div>

      <!-- Journal -->
      <div id="journal-card" class="bg-zinc-900 rounded-2xl p-5 border border-zinc-800 dashboard-card">
        <div class="font-semibold mb-3">Recent Journal</div>

        <div id="journal-entries" class="space-y-3 text-sm max-h-[320px] overflow-auto pr-1">
          {% for entry in data.recent_journal %}
            <div class="journal-entry bg-zinc-950/60 rounded-lg px-3 py-2 flex justify-between items-start" data-note-id="{{ entry.id }}">
              <div class="flex-1 min-w-0">
                <div class="text-[10px] text-zinc-500">{{ entry.date }}</div>
                <div class="whitespace-pre-wrap">{{ entry.text }}</div>
              </div>
              <form method="post" action="{{ url_for('delete_note', note_id=entry.id) }}" class="delete-note-form ml-2 flex-shrink-0">
                <button type="submit" class="text-red-400 hover:text-red-300 text-xs" title="Delete">🗑</button>
              </form>
            </div>
          {% endfor %}
        </div>
        <p id="no-journal-msg" class="text-zinc-400 text-sm {% if data.recent_journal %}hidden{% endif %}">No entries yet.</p>

        <form id="add-note" method="post" action="{{ url_for('add_note') }}" class="mt-4">
          <textarea name="text" rows="3" placeholder="Write a journal entry..." 
                    class="w-full bg-zinc-950 border border-zinc-700 focus:border-zinc-500 rounded px-3 py-2 text-sm outline-none" required></textarea>
          <button type="submit" class="mt-2 w-full py-1.5 bg-indigo-600 hover:bg-indigo-500 rounded text-sm font-medium">Save Note</button>
        </form>
        <p class="text-[10px] text-zinc-500 mt-1">You can also use <code>daily note</code> in the terminal (or bare <code>daily note</code> to open your editor).</p>
      </div>
    </div>

    <!-- Markets, Economy, Sports (full width below) -->
    <div class="mt-6 space-y-6">

      <!-- Markets - Google-like rich cards -->
      {% if data.market_data and 'error' not in data.market_data %}
      <div class="bg-zinc-900 rounded-2xl p-5 border border-zinc-800 dashboard-card">
        <div class="text-xs uppercase tracking-widest text-emerald-400 mb-3">Markets</div>
        <!-- Dynamic timeframe selector (affects all charts like Google Finance) -->
        <div class="mb-2 flex flex-wrap items-center gap-1 text-[10px]">
          <span class="text-zinc-500 mr-1">Timeframe:</span>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-xs" data-range="1">1D</button>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-xs" data-range="5">5D</button>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-xs" data-range="21">1M</button>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-xs" data-range="126">6M</button>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-emerald-600 text-xs" data-range="252">1Y</button>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-xs" data-range="1260">5Y</button>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-xs" data-range="99999">MAX</button>
        </div>

        <!-- SPY detailed like Google -->
        {% if data.market_data.spy %}
        <div class="mb-4 pb-3 border-b border-zinc-700">
          <div class="flex items-baseline gap-2">
            <span class="font-bold text-lg">SPY</span>
            <span class="text-2xl font-semibold">{{ data.market_data.spy }}</span>
            {% set ch = data.market_data.spy_change_pct or 0 %}
            {% set ch_abs = data.market_data.spy_change_abs or 0 %}
            <span class="text-sm font-medium {{ 'text-emerald-400' if ch >= 0 else 'text-red-400' }}">
              {{ '+' if ch >= 0 else '' }}{{ ch_abs }} ({{ '+' if ch >= 0 else '' }}{{ ch }}%)
            </span>
          </div>
          {% if data.market_data.spy_52w_low and data.market_data.spy_52w_high %}
          <div class="text-xs text-zinc-400 mt-0.5">52 Week Range: {{ data.market_data.spy_52w_low }} – {{ data.market_data.spy_52w_high }}</div>
          {% endif %}
          {% if data.market_data.spy_sparkline %}
          <div class="font-mono text-xs text-emerald-300 mt-1">Trend: {{ data.market_data.spy_sparkline }}</div>
          {% endif %}
          <!-- SPY Chart (compact but larger for granular y-axis) -->
          <canvas id="spyChart" class="mt-1" style="max-height: 155px; width: 100%; display: block;"></canvas>
        </div>
        {% endif %}

        <!-- Compact VIX and Oil charts -->
        <div class="grid grid-cols-2 gap-3 mt-2">
          {% if data.market_data.vix_trend %}
          <div>
            <div class="flex justify-between text-xs">
              <span class="text-zinc-400">VIX</span>
              {% set vch = data.market_data.vix_change_pct or 0 %}
              <span class="font-mono {{ 'text-emerald-300' if vch >= 0 else 'text-red-300' }}">{{ data.market_data.vix }}</span>
              <span class="text-xs {{ 'text-emerald-400' if vch >= 0 else 'text-red-400' }}">
                {{ '+' if vch >= 0 else '' }}{{ vch | round(1) }}%
              </span>
            </div>
            <canvas id="vixChart" style="max-height: 115px; width: 100%; display: block;"></canvas>
          </div>
          {% endif %}
          {% if data.market_data.oil and data.market_data.oil.trend %}
          <div>
            <div class="flex justify-between text-xs">
              <span class="text-zinc-400">Oil</span>
              {% set och = data.market_data.oil.change_pct or 0 %}
              <span class="font-mono {{ 'text-emerald-300' if och >= 0 else 'text-red-300' }}">${{ data.market_data.oil.price_usd }}</span>
              <span class="text-xs {{ 'text-emerald-400' if och >= 0 else 'text-red-400' }}">
                {{ '+' if och >= 0 else '' }}{{ och | round(1) }}%
              </span>
            </div>
            <canvas id="oilChart" style="max-height: 115px; width: 100%; display: block;"></canvas>
          </div>
          {% endif %}
        </div>

        <div class="grid grid-cols-2 md:grid-cols-4 gap-x-4 gap-y-2 text-sm">
          {% if data.market_data.vix %}
          <div>
            <span class="text-zinc-400">VIX</span><br>
            {% set vch = data.market_data.vix_change_pct or 0 %}
            <span class="font-semibold text-lg {{ 'text-emerald-300' if vch >= 0 else 'text-red-300' }}">{{ data.market_data.vix }}</span>
            <span class="text-xs {{ 'text-emerald-400' if vch >= 0 else 'text-red-400' }}">
              {{ '+' if vch >= 0 else '' }}{{ vch | round(1) }}%
            </span>
          </div>
          {% endif %}

          {% if data.market_data.oil and data.market_data.oil.price_usd %}
          <div>
            <span class="text-zinc-400">Oil (WTI)</span><br>
            {% set och = data.market_data.oil.change_pct or 0 %}
            <span class="font-semibold {{ 'text-emerald-300' if och >= 0 else 'text-red-300' }}">${{ data.market_data.oil.price_usd }}</span>
            <span class="text-xs {{ 'text-emerald-400' if och >= 0 else 'text-red-400' }}">
              {{ '+' if och >= 0 else '' }}{{ och }}%
            </span>
            {% if data.market_data.oil['52w_low'] %}
            <div class="text-[10px] text-zinc-500">52w: ${{ data.market_data.oil['52w_low'] }} - ${{ data.market_data.oil['52w_high'] }}</div>
            {% endif %}
          </div>
          {% endif %}

          {% if data.market_data.crypto %}
          <div class="col-span-2 md:col-span-2">
            <span class="text-zinc-400">Crypto (top)</span><br>
            {% for c in data.market_data.crypto[:4] %}
              {% if c.price %}
              <div class="flex items-center gap-1 mb-0.5">
                <span class="font-medium text-xs">{{ c.symbol }} {{ c.price_fmt or c.price }}</span>
                {% set cch = c.change_24h or 0 %}
                <span class="text-xs {{ 'text-emerald-400' if cch >= 0 else 'text-red-400' }}">
                  {{ '+' if cch >= 0 else '' }}{{ cch | round(1) }}%
                </span>
              </div>
              {% if c.sparkline and c.sparkline|length > 1 %}
              <canvas id="crypto-chart-{{ loop.index }}" style="max-height: 82px; width: 100%; display: block; margin-bottom: 2px;"></canvas>
              {% endif %}
              {% endif %}
            {% endfor %}
          </div>
          {% endif %}

          {% if data.market_data.currencies and data.market_data.currencies.rates %}
          <div class="col-span-2 md:col-span-4 text-xs text-zinc-400 mt-1 pt-2 border-t border-zinc-700">
            FX Rates (USD): 
            {% for sym, rate in data.market_data.currencies.rates.items() %}
              <span class="font-mono">{{ sym }}:{{ rate }}</span>{% if not loop.last %} · {% endif %}
            {% endfor %}
          </div>
          {% endif %}
        </div>
      </div>
      {% endif %}

      <!-- Economy -->
      {% if data.econ_data %}
      <div class="bg-zinc-900 rounded-2xl p-5 border border-zinc-800 dashboard-card">
        <div class="text-xs uppercase tracking-widest text-fuchsia-400 mb-2">Economy (recent)</div>
        <!-- Dynamic timeframe selector (affects all charts like Google Finance) -->
        <div class="mb-2 flex flex-wrap items-center gap-1 text-[10px]">
          <span class="text-zinc-500 mr-1">Timeframe:</span>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-xs" data-range="1">1D</button>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-xs" data-range="5">5D</button>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-xs" data-range="21">1M</button>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-xs" data-range="126">6M</button>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-emerald-600 text-xs" data-range="252">1Y</button>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-xs" data-range="1260">5Y</button>
          <button type="button" class="range-btn px-1.5 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-xs" data-range="99999">MAX</button>
        </div>
        <div class="grid grid-cols-2 md:grid-cols-3 gap-x-4 gap-y-1 text-sm">
          {% set econ_keys = [
            ('fed_funds', 'Interest/Fed Funds Rate'),
            ('unemployment', 'Unemployment Rate'),
            ('inflation_cpi', 'Inflation (CPI YoY %)'),
            ('10y_treasury', '10Y Treasury Yield'),
            ('mortgage_30y', '30Y Mortgage Rate'),
            ('yield_curve_10y2y', 'Yield Curve 10Y-2Y'),
            ('initial_claims', 'Initial Jobless Claims'),
            ('consumer_sentiment', 'Consumer Sentiment'),
            ('retail_sales', 'Retail Sales'),
            ('pmi_manufacturing', 'PMI Manufacturing'),
            ('housing_cs', 'Housing Prices (Case-Shiller)')
          ] %}
          {% for key, label in econ_keys %}
            {% if data.econ_data and data.econ_data[key] %}
              {% set it = data.econ_data[key] %}
              {% set ch = it.change_pct | default(0) %}
              <div>
                {{ label }}:
                <span class="font-medium {{ 'text-emerald-400' if ch >= 0 else 'text-red-400' }}">{{ it.value }}</span>
                {% if it.change_pct is defined %}
                  <span class="text-xs {{ 'text-emerald-400' if ch >= 0 else 'text-red-400' }}">
                    {{ '+' if ch >= 0 else '' }}{{ ch | round(1) }}%
                  </span>
                {% endif %}
              </div>
            {% else %}
              <div>{{ label }}: <span class="text-zinc-500">N/A</span></div>
            {% endif %}
          {% endfor %}
        </div>

        <!-- Economy trend graphs (small, with axes) -->
        <div class="mt-3">
          <div class="text-xs uppercase tracking-widest text-fuchsia-300 mb-1">Recent Trends (FRED history)</div>
          <div class="grid grid-cols-2 md:grid-cols-3 gap-3">
            {% for key, short_label in [('fed_funds', 'Interest Rate'), ('mortgage_30y', 'Mortgage'), ('10y_treasury', '10Y Treasury'), ('unemployment', 'Unemployment'), ('inflation_cpi', 'Inflation YoY'), ('consumer_sentiment', 'Cons. Sentiment'), ('retail_sales', 'Retail Sales'), ('pmi_manufacturing', 'PMI Mfg'), ('initial_claims', 'Jobless Claims'), ('housing_cs', 'Housing Prices'), ('yield_curve_10y2y', 'Yield Curve')] %}
              {% if data.econ_data[key] and data.econ_data[key].history %}
              <div class="bg-zinc-950/60 rounded p-1.5">
                <div class="text-[10px] text-zinc-400">{{ short_label }}</div>
                <canvas id="econ-{{ key }}" style="max-height: 118px; width: 100%; display: block;"></canvas>
              </div>
              {% endif %}
            {% endfor %}
          </div>
        </div>

        <p class="text-[10px] text-zinc-500 mt-2">Source: FRED + public (set <code>fred_api_key</code> in config for more). Graphs for key rates when history available.</p>
      </div>
      {% endif %}

      <!-- Sports -->
      {% if data.sports_data %}
      <div class="bg-zinc-900 rounded-2xl p-5 border border-zinc-800 dashboard-card">
        <div class="flex items-center justify-between mb-3">
          <div class="flex items-center gap-2">
            <span class="text-base">🏅</span>
            <div class="text-sm font-semibold tracking-wide text-red-400">Sports</div>
          </div>
          <div class="text-[10px] text-zinc-500">Recent results + upcoming schedule</div>
        </div>

        {% set league_meta = {
          'nfl': {'icon': '🏈', 'label': 'NFL'},
          'champions_league': {'icon': '⚽', 'label': 'Champions League'},
          'world_cup': {'icon': '🌍', 'label': 'World Cup'},
          'atp_tennis': {'icon': '🎾', 'label': 'ATP Tennis'},
          'wta_tennis': {'icon': '🎾', 'label': 'WTA Tennis'}
        } %}

        <div class="space-y-4">
          {% for league in ['nfl', 'champions_league', 'world_cup', 'atp_tennis', 'wta_tennis'] %}
            {% set games = data.sports_data.get(league, []) %}
            {% if games %}
              {% set meta = league_meta.get(league, {'icon':'🏅', 'label': league|upper}) %}
              {% set mx = 6 if league == 'atp_tennis' else 3 if league == 'wta_tennis' else 2 %}
              <div>
                <div class="flex items-center gap-2 mb-1.5">
                  <span class="text-lg leading-none">{{ meta.icon }}</span>
                  <span class="text-xs uppercase tracking-[1px] font-semibold text-zinc-200">{{ meta.label }}</span>
                  {% if league == 'atp_tennis' %}<span class="text-[10px] text-emerald-400/70">• men's focus + recent</span>{% endif %}
                  {% if league == 'wta_tennis' %}<span class="text-[10px] text-pink-400/70">• women's singles + recent</span>{% endif %}
                </div>
                <div class="space-y-1">
                  {% for g in games[:mx] %}
                    {% if g is mapping and 'error' not in g %}
                      {% set has_score = g.home_score is not none %}
                      <div class="flex items-center gap-3 rounded-lg bg-zinc-950/60 px-3 py-1.5 text-sm hover:bg-zinc-950 transition-colors">
                        <!-- Date badge for calendar-like viz -->
                        <div class="flex-shrink-0 w-12 text-center">
                          {% if g.date_display %}
                            <span class="inline-block font-mono text-[10px] px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-300">{{ g.date_display }}</span>
                          {% else %}
                            <span class="text-[10px] text-zinc-500">—</span>
                          {% endif %}
                        </div>

                        <!-- Match -->
                        <div class="flex-1 min-w-0 font-medium text-zinc-100 truncate">
                          {{ g.away or '?' }} <span class="text-zinc-500">@</span> {{ g.home or '?' }}
                          {% if g.sets and has_score %}
                            <span class="ml-1 text-[10px] text-zinc-400 align-middle">{{ g.sets }}</span>
                          {% endif %}
                        </div>

                        <!-- Score or status pill -->
                        <div>
                          {% if has_score %}
                            <span class="font-semibold tabular-nums {% if g.is_final %}text-emerald-400{% else %}text-zinc-200{% endif %}">
                              {{ g.away_score }}-{{ g.home_score }}
                            </span>
                          {% else %}
                            {% set st = (g.status or '') | lower %}
                            {% if g.is_scheduled or 'schedule' in st %}
                              <span class="px-2 py-0.5 rounded-full text-[10px] bg-amber-400/10 text-amber-400 border border-amber-400/30">Scheduled</span>
                            {% elif g.is_live or 'live' in st or 'progress' in st %}
                              <span class="px-2 py-0.5 rounded-full text-[10px] bg-red-400/10 text-red-400 border border-red-400/30 animate-pulse">Live</span>
                            {% elif g.is_final or 'final' in st or 'retired' in st %}
                              <span class="px-2 py-0.5 rounded-full text-[10px] bg-emerald-400/10 text-emerald-400 border border-emerald-400/30">Final</span>
                            {% else %}
                              <span class="px-2 py-0.5 rounded-full text-[10px] bg-zinc-400/10 text-zinc-400">{{ g.status or '—' }}</span>
                            {% endif %}
                          {% endif %}
                          {% if g.sets and not has_score %}
                            <span class="ml-2 text-[10px] text-zinc-400">{{ g.sets }}</span>
                          {% endif %}
                        </div>
                      </div>
                    {% endif %}
                  {% endfor %}
                </div>
              </div>
            {% endif %}
          {% endfor %}
        </div>

        {% if data.sports_data.note %}
          <p class="text-[10px] text-zinc-500 mt-3">{{ data.sports_data.note }}</p>
        {% endif %}
      </div>
      {% endif %}

    </div>

    <div class="mt-8 text-center text-xs text-zinc-500">
      This is a local web UI (127.0.0.1). Close the terminal server to stop it.<br>
      All data is still in <code>~/.daily-dashboard/</code> and usable from the CLI.<br>
      <span class="text-emerald-400">Now includes Markets • Economy • Sports • Calendar • Holidays (same as <code>daily</code> terminal)</span>
    </div>
  </div>

<script>
document.addEventListener('DOMContentLoaded', function() {
  const fullData = {{ data | tojson | default('{}') }};
  const mdata = fullData.market_data || {};
  // Registry for dynamic timeframe switching (stores full data + chart instance per canvas id)
  const chartRegistry = {};

  function getNiceStep(minv, maxv, targetTicks = 12) {
    minv = Number(minv); maxv = Number(maxv);
    if (!isFinite(minv) || !isFinite(maxv) || maxv <= minv) return 1;
    let range = maxv - minv;
    let step = range / targetTicks;
    const pow10 = Math.pow(10, Math.floor(Math.log10(step || 1)));
    let mant = step / pow10;
    let nf = 1;
    if (mant <= 1.5) nf = 1;
    else if (mant <= 3) nf = 2;
    else if (mant <= 7) nf = 5;
    else nf = 10;
    step = nf * pow10;
    if (range < 1) step = Math.max(0.01, step / 2);
    else if (range < 5) step = Math.max(0.1, Math.min(step, range / 5));
    return step;
  }
  function getDataMinMax(vals) {
    if (!vals || !vals.length) return [0, 1];
    let mn = Infinity, mx = -Infinity;
    for (let i=0; i<vals.length; i++) {
      const v = Number(vals[i]);
      if (v < mn) mn = v;
      if (v > mx) mx = v;
    }
    return [mn, mx];
  }

  if (mdata && mdata.spy_trend && mdata.spy_trend.length > 1) {
    const ctx = document.getElementById('spyChart');
    if (ctx) {
      const labels = mdata.spy_labels || mdata.spy_trend.map((_, i) => '');
      const spyVals = mdata.spy_trend;
      const spyMm = getDataMinMax(spyVals);
      const spyStep = (spyVals.length > 1) ? getNiceStep(spyMm[0], spyMm[1], 18) : null;
      const spyChartInst = new Chart(ctx, {
        type: 'line',
        data: {
          labels: labels,
          datasets: [{
            label: 'SPY Trend',
            data: mdata.spy_trend,
            borderColor: '#10b981',
            borderWidth: 2,
            fill: false,
            tension: 0.2,
            pointRadius: 0
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            x: { display: true, ticks: { font: {size: 10}, color: '#64748b', maxRotation: 45, autoSkip: true }, grid: {display: false, color: '#27272a'} },
            y: { 
              display: true, 
              beginAtZero: false,
              grace: '8%',
              ticks: { font: {size: 10}, color: '#64748b', maxTicksLimit: 30, precision: 0, stepSize: spyStep || undefined }, 
              grid: {color: '#27272a'} 
            }
          },
          plugins: { 
            legend: {display: false},
            tooltip: { callbacks: { label: (ctx) => '$' + ctx.raw.toFixed(2) } }
          }
        }
      });
      chartRegistry['spyChart'] = { fullLabels: labels, fullValues: mdata.spy_trend, fullDates: mdata.spy_dates || [], chart: spyChartInst };
    }
  }

  // VIX small chart with axes
  if (mdata && mdata.vix_trend && mdata.vix_trend.length > 1) {
    const ctx = document.getElementById('vixChart');
    if (ctx) {
      const labels = mdata.vix_labels || mdata.vix_trend.map((_, i) => '');
      const vixUp = (mdata.vix_change_pct || 0) >= 0;
      const vixColor = vixUp ? '#10b981' : '#ef4444';
      const vixVals = mdata.vix_trend;
      const vixMm = getDataMinMax(vixVals);
      const vixStep = (vixVals.length > 1) ? getNiceStep(vixMm[0], vixMm[1], 16) : null;
      const vixChartInst = new Chart(ctx, {
        type: 'line',
        data: {
          labels: labels,
          datasets: [{
            data: mdata.vix_trend,
            borderColor: vixColor,
            borderWidth: 1.5,
            fill: false,
            tension: 0.2,
            pointRadius: 0
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            x: { display: true, ticks: { font: {size: 10}, color: '#64748b', maxRotation: 45, autoSkip: true }, grid: {display: false} },
            y: { 
              display: true, 
              beginAtZero: false,
              grace: '8%',
              ticks: { font: {size: 10}, color: '#64748b', maxTicksLimit: 30, precision: 2, stepSize: vixStep || undefined }, 
              grid: {display: false, color: '#27272a'} 
            }
          },
          plugins: { legend: {display:false}, tooltip: {enabled: true, callbacks: { label: (c) => c.raw.toFixed(2) } } }
        }
      });
      chartRegistry['vixChart'] = { fullLabels: labels, fullValues: mdata.vix_trend, fullDates: mdata.vix_dates || [], chart: vixChartInst };
    }
  }

  // Oil small chart with axes
  if (mdata && mdata.oil && mdata.oil.trend && mdata.oil.trend.length > 1) {
    const ctx = document.getElementById('oilChart');
    if (ctx) {
      const labels = mdata.oil.labels || mdata.oil.trend.map((_, i) => '');
      const oilUp = (mdata.oil.change_pct || 0) >= 0;
      const oilColor = oilUp ? '#10b981' : '#ef4444';
      const oilVals = mdata.oil.trend;
      const oilMm = getDataMinMax(oilVals);
      const oilStep = (oilVals.length > 1) ? getNiceStep(oilMm[0], oilMm[1], 14) : null;
      const oilChartInst = new Chart(ctx, {
        type: 'line',
        data: {
          labels: labels,
          datasets: [{
            data: mdata.oil.trend,
            borderColor: oilColor,
            borderWidth: 1.5,
            fill: false,
            tension: 0.2,
            pointRadius: 0
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            x: { display: true, ticks: { font: {size: 10}, color: '#64748b', maxRotation: 45, autoSkip: true }, grid: {display: false} },
            y: { 
              display: true, 
              beginAtZero: false,
              grace: '8%',
              ticks: { font: {size: 10}, color: '#64748b', maxTicksLimit: 30, precision: 2, stepSize: oilStep || undefined }, 
              grid: {display: false, color: '#27272a'} 
            }
          },
          plugins: { legend: {display:false}, tooltip: {enabled: true, callbacks: { label: (c) => '$' + c.raw.toFixed(2) } } }
        }
      });
      chartRegistry['oilChart'] = { fullLabels: labels, fullValues: mdata.oil.trend, fullDates: (mdata.oil && mdata.oil.dates) || [], chart: oilChartInst };
    }
  }

  // Economy trend charts (small with axes)
  const econChartKeys = ['fed_funds', 'mortgage_30y', '10y_treasury', 'unemployment', 'inflation_cpi', 'consumer_sentiment', 'retail_sales', 'pmi_manufacturing', 'initial_claims', 'housing_cs', 'yield_curve_10y2y'];
  econChartKeys.forEach(key => {
    const canvas = document.getElementById('econ-' + key);
    if (!canvas || !fullData.econ_data || !fullData.econ_data[key] || !fullData.econ_data[key].history) return;
    const h = fullData.econ_data[key].history;
    const vals = h.values || [];
    const chg = (fullData.econ_data[key] || {}).change_pct;
    const isUp = vals.length > 1 ? (Number(vals[vals.length-1]) >= Number(vals[0])) : ((chg || 0) >= 0);
    const econColor = isUp ? '#10b981' : '#ef4444';
    let yScale = { 
      display: true, 
      beginAtZero: false,
      grace: '8%',
      ticks: { font: {size: 10}, color: '#64748b', maxTicksLimit: 20, precision: 2, padding: 2 }, 
      grid: {display: false, color: '#27272a'} 
    };
    if (['fed_funds', '10y_treasury', 'yield_curve_10y2y', 'mortgage_30y'].includes(key)) {
      // Fine-grained for rates/yields so small changes are visible; high limit + taller canvas
      yScale.ticks.stepSize = key === 'mortgage_30y' ? 0.025 : 0.01;
      yScale.ticks.maxTicksLimit = 22;
      yScale.ticks.precision = 2;
    } else if (['unemployment', 'pmi_manufacturing'].includes(key)) {
      yScale.ticks.stepSize = 0.1;
      yScale.ticks.maxTicksLimit = 18;
    } else if (key === 'inflation_cpi') {
      yScale.ticks.stepSize = 0.5;
      yScale.ticks.maxTicksLimit = 10;
    } else if (key === 'consumer_sentiment') {
      yScale.ticks.stepSize = 0.5;
      yScale.ticks.maxTicksLimit = 18;
    } else if (['retail_sales', 'initial_claims', 'housing_cs'].includes(key)) {
      yScale.ticks.maxTicksLimit = 16;
      yScale.ticks.precision = 0;
    } else {
      yScale.ticks.maxTicksLimit = 18;
    }
    const econChartInst = new Chart(canvas, {
      type: 'line',
      data: {
        labels: h.labels,
        datasets: [{
          data: h.values,
          borderColor: econColor,
          borderWidth: 1.5,
          fill: false,
          tension: 0.2,
          pointRadius: 0
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: { display: true, ticks: { font: {size: 10}, color: '#64748b', maxRotation: 45, autoSkip: true }, grid: {display: false} },
          y: yScale
        },
        plugins: { legend: {display:false}, tooltip: {enabled: true} }
      }
    });
    chartRegistry['econ-' + key] = { fullLabels: h.labels, fullValues: h.values, fullDates: (h.dates || []), chart: econChartInst };
  });

  // Crypto mini charts with color (green/red based on 24h change)
  if (mdata && mdata.crypto) {
    mdata.crypto.slice(0,4).forEach((c, idx) => {
      if (!c || (!c.sparkline && !c.labels) || (c.sparkline && c.sparkline.length < 2)) return;
      const canvas = document.getElementById('crypto-chart-' + (idx+1));
      if (!canvas) return;
      const isUp = (c.change_24h || 0) >= 0;
      const color = isUp ? '#10b981' : '#ef4444';
      const cLabels = c.labels || c.sparkline.map((_, i) => '-' + (c.sparkline.length - 1 - i));
      const cValues = c.sparkline || [];
      const cMm = getDataMinMax(cValues);
      const cStep = (cValues.length > 1) ? getNiceStep(cMm[0], cMm[1], 8) : null;
      const cryptoChartInst = new Chart(canvas, {
        type: 'line',
        data: {
          labels: cLabels,
          datasets: [{
            data: cValues,
            borderColor: color,
            borderWidth: 1.5,
            fill: false,
            tension: 0.3,
            pointRadius: 0
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            x: { display: true, ticks: { font: {size: 8}, color: '#64748b' }, grid: {display: false} },
            y: { 
              display: true, 
              beginAtZero: false,
              grace: '8%',
              ticks: { font: {size: 9}, color: '#64748b', maxTicksLimit: 22, precision: (cStep && cStep >= 5 ? 0 : 2), stepSize: cStep || undefined }, 
              grid: {display: false} 
            }
          },
          plugins: { legend: {display:false}, tooltip: {enabled: true, callbacks: { label: (c) => c.raw } } }
        }
      });
      chartRegistry['crypto-chart-' + (idx+1)] = { fullLabels: cLabels, fullValues: cValues, fullDates: (c.dates || []), chart: cryptoChartInst };
    });
  }

  // --- Dynamic timeframe switching (like Google Finance SPY) ---
  // Date-aware filtering (using full YYYY-MM-DD) so ALL series (incl. monthly econ) get meaningful calendar windows.
  // Falls back to point count if no dates. Recomputes y granularity after slice for VIX/oil/crypto/SPY.
  function applyTimeRange(rangePoints) {
    const rp = rangePoints || 252;
    let cutoff = '1900-01-01';
    let daysBack = null;
    if (rp >= 99999) {
      cutoff = '1900-01-01';
    } else if (rp <= 1) { daysBack = 1; }
    else if (rp <= 5) { daysBack = 5; }
    else if (rp <= 21) { daysBack = 30; }
    else if (rp <= 126) { daysBack = 180; }
    else if (rp <= 252) { daysBack = 365; }
    else if (rp <= 1260) { daysBack = 365 * 5; }
    else { daysBack = rp; }
    if (daysBack) {
      const cd = new Date();
      cd.setDate(cd.getDate() - daysBack);
      cutoff = cd.toISOString().slice(0, 10);
    }
    Object.keys(chartRegistry).forEach(cid => {
      const entry = chartRegistry[cid];
      if (!entry || !entry.chart) return;
      const fullL = entry.fullLabels || [];
      const fullV = entry.fullValues || [];
      const fullD = entry.fullDates || [];
      let subL, subV;
      if (fullD.length === fullV.length && fullD.length > 0) {
        subL = [];
        subV = [];
        for (let i = 0; i < fullD.length; i++) {
          if (fullD[i] >= cutoff) {
            subL.push(fullL[i]);
            subV.push(fullV[i]);
          }
        }
        if (subV.length < 2 && fullV.length >= 2) {
          subL = fullL.slice(-2);
          subV = fullV.slice(-2);
        }
      } else {
        const n = Math.min(rp, fullL.length);
        subL = fullL.slice(-n);
        subV = fullV.slice(-n);
      }
      const ch = entry.chart;
      ch.data.labels = subL;
      ch.data.datasets[0].data = subV;
      // Re-apply granular y ticks based on *current* subrange (so short windows stay readable)
      if (subV.length > 1 && (cid === 'vixChart' || cid === 'oilChart' || cid === 'spyChart' || cid.startsWith('crypto-chart'))) {
        const subMm = getDataMinMax(subV);
        const tgt = (cid.startsWith('crypto') ? 8 : 14);
        const nstep = getNiceStep(subMm[0], subMm[1], tgt);
        const tks = (ch.options.scales.y && ch.options.scales.y.ticks) || {};
        if (nstep > 0) {
          tks.stepSize = nstep;
          tks.precision = (nstep < 1 ? 2 : (nstep >= 10 ? 0 : 1));
        }
      }
      // Recolor economy trend lines based on net trend over the *visible window* (end vs start of sub data)
      if (cid.startsWith('econ-')) {
        const subVals = subV;
        const up = subVals.length > 1 ? (Number(subVals[subVals.length-1]) >= Number(subVals[0])) : true;
        ch.data.datasets[0].borderColor = up ? '#10b981' : '#ef4444';
      }
      ch.update();
    });
  }

  // Wire up all range buttons (global effect on markets + economy charts)
  const rangeButtons = document.querySelectorAll('.range-btn');
  rangeButtons.forEach(btn => {
    btn.addEventListener('click', function() {
      const rp = parseInt(btn.dataset.range) || 252;
      rangeButtons.forEach(b => b.classList.remove('bg-emerald-600'));
      btn.classList.add('bg-emerald-600');
      applyTimeRange(rp);
    });
  });

  // Default to 1Y view (252 trading days) on load
  applyTimeRange(252);

  // --- Seamless actions (AJAX deletes/adds/marks for no full page reload) ---
  function escapeHtml(str) {
    if (!str) return '';
    return String(str).replace(/[&<>"']/g, function(m) {
      return ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]);
    });
  }

  function updateTaskCounts(pendingDelta, totalDelta) {
    const pEl = document.getElementById('task-pending-n');
    const tEl = document.getElementById('task-total-n');
    if (pEl) {
      const cur = parseInt(pEl.textContent || '0', 10) || 0;
      pEl.textContent = Math.max(0, cur + pendingDelta);
    }
    if (tEl) {
      const cur = parseInt(tEl.textContent || '0', 10) || 0;
      tEl.textContent = Math.max(0, cur + totalDelta);
    }
  }

  function updateEmptyStates() {
    const pUl = document.getElementById('pending-tasks-list');
    const pMsg = document.getElementById('no-pending-msg');
    if (pUl && pMsg) {
      const has = pUl.querySelectorAll('li').length > 0;
      pUl.style.display = has ? '' : 'none';
      pMsg.style.display = has ? 'none' : '';
    }
    const jEnt = document.getElementById('journal-entries');
    const jMsg = document.getElementById('no-journal-msg');
    if (jEnt && jMsg) {
      const has = jEnt.querySelectorAll('.journal-entry').length > 0;
      jEnt.style.display = has ? '' : 'none';
      jMsg.style.display = has ? 'none' : '';
    }
    updateDoneHeaderVisibility();
  }

  function updateDoneHeaderVisibility() {
    const header = document.getElementById('done-header');
    const ul = document.getElementById('done-tasks-list');
    const dc = document.getElementById('done-count');
    const count = ul ? ul.querySelectorAll('li').length : 0;
    if (dc) dc.textContent = count;
    if (header && ul) {
      if (count > 0) {
        header.classList.remove('hidden');
        ul.classList.remove('hidden');
      } else {
        header.classList.add('hidden');
        ul.classList.add('hidden');
      }
    }
  }

  function addToPendingList(id, text) {
    const ul = document.getElementById('pending-tasks-list');
    if (!ul) return;
    ul.style.display = '';
    const html = '<li class="flex items-center gap-2 bg-zinc-950/60 px-3 py-1.5 rounded-lg" data-task-id="' + id + '">' +
      '<form method="post" action="/task/' + id + '/done" class="mark-done-form flex-1 flex items-center gap-2">' +
      '<button type="submit" class="text-emerald-400 hover:text-emerald-300" title="Mark done">☐</button>' +
      '<span class="flex-1">' + escapeHtml(text) + '</span>' +
      '</form>' +
      '<form method="post" action="/task/' + id + '/delete" class="delete-task-form">' +
      '<button type="submit" class="text-red-400 hover:text-red-300" title="Delete">🗑</button>' +
      '</form>' +
      '</li>';
    ul.insertAdjacentHTML('beforeend', html);
  }

  function addToDoneList(id, text) {
    let ul = document.getElementById('done-tasks-list');
    const header = document.getElementById('done-header');
    if (!ul) {
      // create on first if missing (should not happen)
      ul = document.createElement('ul');
      ul.id = 'done-tasks-list';
      ul.className = 'space-y-1 text-sm';
      const tasksCard = document.getElementById('tasks-card');
      if (tasksCard) tasksCard.appendChild(ul);
    }
    if (header) header.classList.remove('hidden');
    ul.classList.remove('hidden');
    ul.style.display = '';
    const html = '<li class="flex items-center gap-2 bg-zinc-950/60 px-3 py-1.5 rounded-lg text-zinc-400" data-task-id="' + id + '">' +
      '<form method="post" action="/task/' + id + '/undo" class="mark-undo-form flex items-center">' +
      '<button type="submit" class="text-emerald-400 hover:text-emerald-300" title="Undo">✓</button>' +
      '</form>' +
      '<span class="flex-1 line-through">' + escapeHtml(text) + '</span>' +
      '<form method="post" action="/task/' + id + '/delete" class="delete-task-form">' +
      '<button type="submit" class="text-red-400 hover:text-red-300" title="Delete">🗑</button>' +
      '</form>' +
      '</li>';
    ul.insertAdjacentHTML('beforeend', html);
  }

  async function handleTaskAction(form) {
    const url = form.action;
    const li = form.closest('li');
    const isDelete = url.indexOf('/delete') !== -1;
    const isDone = url.indexOf('/done') !== -1;
    const isUndo = url.indexOf('/undo') !== -1;
    const btn = form.querySelector('button');
    if (btn) btn.disabled = true;
    try {
      const res = await fetch(url, { method: 'POST', headers: { 'X-Requested-With': 'XMLHttpRequest' } });
      if (!res.ok) throw new Error('bad response');
      // success
      if (isDelete && li) {
        const inPending = !!li.closest('#pending-tasks-list');
        li.style.transition = 'opacity 0.12s ease';
        li.style.opacity = '0';
        setTimeout(() => {
          li.remove();
          if (inPending) {
            updateTaskCounts(-1, -1);
          } else {
            updateTaskCounts(0, -1);
            const dcEl = document.getElementById('done-count');
            if (dcEl) dcEl.textContent = Math.max(0, (parseInt(dcEl.textContent||'0',10)||0) - 1);
          }
          updateEmptyStates();
        }, 120);
      } else if (isDone && li) {
        const txt = (li.querySelector('span.flex-1') || {}).textContent || '';
        const tid = li.dataset.taskId;
        li.remove();
        updateTaskCounts(-1, 0);
        addToDoneList(tid, txt);
        updateEmptyStates();
      } else if (isUndo && li) {
        const txt = (li.querySelector('span.line-through') || {}).textContent || '';
        const tid = li.dataset.taskId;
        li.remove();
        updateTaskCounts(1, 0);
        addToPendingList(tid, txt);
        updateEmptyStates();
      }
    } catch (e) {
      // fallback to classic submit
      form.submit();
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function handleAddTask(form) {
    const fd = new FormData(form);
    const btn = form.querySelector('button[type="submit"]');
    if (btn) btn.disabled = true;
    try {
      const res = await fetch(form.action, { method: 'POST', body: fd, headers: { 'X-Requested-With': 'XMLHttpRequest' } });
      if (!res.ok) throw new Error('add failed');
      const data = await res.json().catch(() => null);
      if (data && data.task) {
        addToPendingList(data.task.id, data.task.text);
        updateTaskCounts(1, 1);
        updateEmptyStates();
        form.reset();
      }
    } catch (e) {
      form.submit();
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function handleDeleteNote(form) {
    const url = form.action;
    const entry = form.closest('.journal-entry') || form.closest('div[data-note-id]');
    const btn = form.querySelector('button');
    if (btn) btn.disabled = true;
    try {
      const res = await fetch(url, { method: 'POST', headers: { 'X-Requested-With': 'XMLHttpRequest' } });
      if (!res.ok) throw new Error('del failed');
      if (entry) {
        entry.style.transition = 'opacity 0.12s ease';
        entry.style.opacity = '0';
        setTimeout(() => {
          entry.remove();
          updateEmptyStates();
        }, 120);
      }
    } catch (e) {
      form.submit();
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function handleAddNote(form) {
    const fd = new FormData(form);
    const btn = form.querySelector('button[type="submit"]');
    if (btn) btn.disabled = true;
    try {
      const res = await fetch(form.action, { method: 'POST', body: fd, headers: { 'X-Requested-With': 'XMLHttpRequest' } });
      if (!res.ok) throw new Error('add failed');
      const data = await res.json().catch(() => null);
      if (data && data.note) {
        const entDiv = document.getElementById('journal-entries');
        if (entDiv) {
          entDiv.style.display = '';
          const html = '<div class="journal-entry bg-zinc-950/60 rounded-lg px-3 py-2 flex justify-between items-start" data-note-id="' + data.note.id + '">' +
            '<div class="flex-1 min-w-0">' +
            '<div class="text-[10px] text-zinc-500">' + (data.note.date || '') + '</div>' +
            '<div class="whitespace-pre-wrap">' + escapeHtml(data.note.text) + '</div>' +
            '</div>' +
            '<form method="post" action="/note/' + data.note.id + '/delete" class="delete-note-form ml-2 flex-shrink-0">' +
            '<button type="submit" class="text-red-400 hover:text-red-300 text-xs" title="Delete">🗑</button>' +
            '</form>' +
            '</div>';
          entDiv.insertAdjacentHTML('afterbegin', html);
        }
        const jMsg = document.getElementById('no-journal-msg');
        if (jMsg) jMsg.style.display = 'none';
        form.reset();
        updateEmptyStates();
      }
    } catch (e) {
      form.submit();
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function setupSeamlessActions() {
    updateEmptyStates();
    const tasksCard = document.getElementById('tasks-card');
    if (tasksCard) {
      tasksCard.addEventListener('submit', function(e) {
        const form = e.target;
        if (!form || form.nodeName !== 'FORM') return;
        if (form.matches('.mark-done-form, .mark-undo-form, .delete-task-form')) {
          e.preventDefault();
          handleTaskAction(form).catch(function(err){ console.error(err); form.submit(); });
        } else if (form.id === 'add-task') {
          e.preventDefault();
          handleAddTask(form).catch(function(err){ console.error(err); form.submit(); });
        }
      });
    }
    const journalCard = document.getElementById('journal-card');
    if (journalCard) {
      journalCard.addEventListener('submit', function(e) {
        const form = e.target;
        if (!form || form.nodeName !== 'FORM') return;
        if (form.matches('.delete-note-form')) {
          e.preventDefault();
          handleDeleteNote(form).catch(function(err){ console.error(err); form.submit(); });
        } else if (form.id === 'add-note') {
          e.preventDefault();
          handleAddNote(form).catch(function(err){ console.error(err); form.submit(); });
        }
      });
    }
  }

  setupSeamlessActions();
});
</script>

</body>
</html>
"""


@app.route("/")
def index():
    data = _get_dashboard_data()
    # We pass a simple flash mechanism via query params for this minimal UI
    flash = request.args.get("flash")
    flashes = [flash] if flash else []
    return render_template_string(BASE_TEMPLATE, data=data, get_flashed_messages=lambda: flashes)


@app.route("/note", methods=["POST"])
def add_note():
    text = request.form.get("text", "").strip()
    if text:
        store = DataStore()
        entry = store.add_note(text)
        if _is_ajax(request):
            return jsonify({"success": True, "note": {"id": entry["id"], "date": entry["date"], "text": entry["text"]}})
        return redirect(url_for("index", flash="Note saved!"))
    if _is_ajax(request):
        return jsonify({"success": False, "error": "empty"}), 400
    return redirect(url_for("index"))


@app.route("/task", methods=["POST"])
def add_task():
    text = request.form.get("text", "").strip()
    if text:
        store = DataStore()
        task = store.add_task(text)
        if _is_ajax(request):
            return jsonify({"success": True, "task": {"id": task["id"], "text": task["text"], "done": task.get("done", False)}})
        return redirect(url_for("index", flash="Task added!"))
    if _is_ajax(request):
        return jsonify({"success": False, "error": "empty"}), 400
    return redirect(url_for("index"))


@app.route("/task/<int:task_id>/done", methods=["POST"])
def mark_done(task_id: int):
    store = DataStore()
    store.mark_done(task_id)
    if _is_ajax(request):
        return jsonify({"success": True, "id": task_id, "done": True})
    return redirect(url_for("index", flash=f"Task #{task_id} marked done."))

@app.route("/task/<int:task_id>/undo", methods=["POST"])
def mark_undo(task_id: int):
    store = DataStore()
    store.mark_undone(task_id)
    if _is_ajax(request):
        return jsonify({"success": True, "id": task_id, "done": False})
    return redirect(url_for("index", flash=f"Task #{task_id} marked not done."))

@app.route("/task/<int:task_id>/delete", methods=["POST"])
def delete_task(task_id: int):
    store = DataStore()
    store.remove_task(task_id)
    if _is_ajax(request):
        return jsonify({"success": True, "id": task_id, "action": "delete"})
    return redirect(url_for("index", flash=f"Task #{task_id} deleted."))

@app.route("/note/<int:note_id>/delete", methods=["POST"])
def delete_note(note_id: int):
    store = DataStore()
    store.remove_journal(note_id)
    if _is_ajax(request):
        return jsonify({"success": True, "id": note_id, "action": "delete"})
    return redirect(url_for("index", flash=f"Note #{note_id} deleted."))


def _find_available_port(start_port: int = 5000, max_attempts: int = 20, host: str = "0.0.0.0") -> int:
    """Find a free port starting from start_port."""
    for p in range(start_port, start_port + max_attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind((host, p))
                return p
            except OSError:
                continue
    raise OSError(f"Could not find an available port after {max_attempts} attempts starting from {start_port}.")

def run_web(port: int = 5000, open_browser: bool = True, host: str = "0.0.0.0") -> None:
    """Start the Flask development server.

    Binds to the given host (default 0.0.0.0 for convenient local browser access).
    Use host="127.0.0.1" only if you want stricter local-only binding.
    Automatically picks a free port if needed.
    """
    try:
        actual_port = _find_available_port(port, host=host)
    except OSError as e:
        print(f"Error finding port: {e}")
        return

    if actual_port != port:
        print(f"Port {port} in use, using {actual_port} instead.")

    port = actual_port
    url = f"http://localhost:{port}"
    alt_url = f"http://127.0.0.1:{port}"

    print(f"Starting Daily Dashboard web UI on port {port} (bound to {host})...")
    print(f"  Open in browser: {url}")
    if host != "0.0.0.0":
        print(f"  (If issues, also try: {alt_url})")
    print("Press Ctrl+C to stop the server.")

    if open_browser:
        # Open after a tiny delay so the server has started
        import threading
        def _open():
            import time
            time.sleep(0.8)
            try:
                webbrowser.open(url)
            except Exception:
                pass
        threading.Thread(target=_open, daemon=True).start()

    app.run(host=host, port=port, debug=False, use_reloader=False)
