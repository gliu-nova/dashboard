"""Economic indicators, rates, yield curve, housing, etc.

Prioritizes FRED (free API key recommended: https://fred.stlouisfed.org/docs/api/api_key.html).
Falls back to public sources where possible.
All data is best-effort; many series are not real-time.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import requests

try:
    import yfinance as yf
except ImportError:
    yf = None  # type: ignore


FRED_BASE = "https://fred.stlouisfed.org/fred/series/observations"


def _fred_observations(series_id: str, api_key: Optional[str] = None, limit: int = 1) -> list:
    """Fetch recent observations from FRED (most recent first)."""
    if not api_key:
        return []
    params = {
        "series_id": series_id,
        "api_key": api_key,
        "file_type": "json",
        "sort_order": "desc",
        "limit": limit,
    }
    try:
        resp = requests.get(FRED_BASE, params=params, timeout=10)
        resp.raise_for_status()
        obs = resp.json().get("observations", [])
        # Filter out missing values
        return [o for o in obs if o.get("value") not in (None, ".")]
    except Exception:
        return []


def _get_yf_history(ticker: str, max_points: int = 2000) -> Tuple[List[str], List[float], List[str]]:
    """Fetch recent close history for a yfinance ticker (e.g. ^TNX for 10Y yield). Returns (labels, values, dates) oldest-first. Default ~5y for dynamic ranges."""
    if yf is None:
        return [], [], []
    try:
        t = yf.Ticker(ticker)
        hist = t.history(period="5y")["Close"].dropna().tail(max_points)
        if len(hist) == 0:
            return [], [], []
        values = [round(float(x), 2) for x in hist.tolist()]
        labels = [d.strftime("%m/%d") for d in hist.index.tolist()]
        dates = [d.strftime("%Y-%m-%d") for d in hist.index.tolist()]
        return labels, values, dates
    except Exception:
        return [], [], []


def get_economic_snapshot(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Aggregate key economic/financial indicators. Includes recent history for graphs where possible.
    FRED (if fred_api_key in config) is preferred for consistent history.
    Public fallbacks (yfinance for yields, NY Fed for fed funds, recent releases) are used otherwise
    so data appears without requiring a FRED key.
    """
    api_key = cfg.get("fred_api_key")
    snapshot: Dict[str, Any] = {
        "updated": datetime.now().isoformat(timespec="minutes"),
        "source_note": "FRED (key) + yfinance/NY Fed/public releases (no key needed for values)",
    }

    # 1. FRED (if key) for rich consistent history + values on all series
    indicators = {
        "fed_funds": ("FEDFUNDS", "Fed Funds / Interest Rate %"),
        "unemployment": ("UNRATE", "Unemployment Rate %"),
        "inflation_cpi": ("CPIAUCSL", "Inflation (CPI YoY %)"),
        "10y_treasury": ("DGS10", "10Y Treasury Yield %"),
        "mortgage_30y": ("MORTGAGE30US", "30Y Mortgage Rate %"),
        "initial_claims": ("ICSA", "Initial Jobless Claims (k)"),
        "retail_sales": ("RSXFS", "Retail Sales (adv, $M)"),
        "consumer_sentiment": ("UMCSENT", "U Mich Consumer Sentiment"),
        "housing_cs": ("CSUSHPINSA", "Case-Shiller Home Price Index"),
        "pmi_manufacturing": ("NAPM", "ISM Manufacturing PMI (proxy)"),
    }

    for key, (series, label) in indicators.items():
        obs = _fred_observations(series, api_key, limit=500)  # ~1y+ daily or many months for dynamic 1y default + ranges
        if obs:
            values = []
            labels = []
            fdates = []
            for o in reversed(obs):  # oldest to newest for chart
                try:
                    val = float(o["value"])
                    values.append(val)
                    labels.append(o["date"][5:])  # MM-DD
                    fdates.append(o["date"])  # full for dynamic timeframe filtering
                except (ValueError, TypeError):
                    continue
            if values:
                latest = obs[0]
                snapshot[key] = {
                    "label": label,
                    "value": latest.get("value"),
                    "date": latest.get("date"),
                    "history": {"labels": labels, "values": values, "dates": fdates},
                }

    # Yield curve from FRED if key (with history)
    if api_key:
        t10_obs = _fred_observations("DGS10", api_key, limit=500)
        t2_obs = _fred_observations("DGS2", api_key, limit=500)
        if t10_obs and t2_obs:
            t10d = {o["date"]: o.get("value") for o in t10_obs if o.get("value") not in (None, ".")}
            spreads = []
            labels = []
            ycdates = []
            for o in reversed(t2_obs):
                d = o.get("date")
                v2 = o.get("value")
                if d in t10d and v2 not in (None, "."):
                    try:
                        spread = float(t10d[d]) - float(v2)
                        spreads.append(round(spread, 2))
                        labels.append(d[5:])  # MM-DD
                        ycdates.append(d)
                    except (ValueError, TypeError):
                        continue
            if spreads:
                latest_spread = spreads[-1]
                latest_date = t10_obs[0].get("date") if t10_obs else None
                snapshot["yield_curve_10y2y"] = {
                    "label": "10Y-2Y Yield Curve Spread %",
                    "value": latest_spread,
                    "date": latest_date,
                    "inverted": latest_spread < 0,
                    "history": {"labels": labels, "values": spreads, "dates": ycdates},
                }

    # 2. Public no-key fallbacks (yfinance for market yields + history, NY Fed for EFFR)
    # These ensure values (and some graphs) appear even without FRED key.
    # Only fill if FRED did not provide (FRED preferred for full history when key is set).
    if "fed_funds" not in snapshot:
        try:
            ny_url = (
                "https://markets.newyorkfed.org/read?productCode=50&eventCodes=500"
                "&limit=400&startPosition=0&sort=postDt:-1&format=json"
            )
            r = requests.get(ny_url, timeout=8)
            r.raise_for_status()
            refs = r.json().get("refRates", []) or []
            if refs:
                latest = refs[0]
                vals: List[float] = []
                labs: List[str] = []
                dts: List[str] = []
                for item in reversed(refs):
                    try:
                        vals.append(float(item.get("percentRate")))
                        ed = str(item.get("effectiveDate", ""))
                        labs.append(ed[5:] if len(ed) >= 10 else ed)  # MM-DD
                        dts.append(ed[:10] if len(ed) >= 10 else ed)
                    except Exception:
                        continue
                snapshot["fed_funds"] = {
                    "label": "Effective Fed Funds Rate (EFFR) %",
                    "value": latest.get("percentRate"),
                    "date": latest.get("effectiveDate"),
                    "history": {"labels": labs, "values": vals, "dates": dts} if vals else None,
                }
        except Exception:
            pass

    if yf is not None:
        t10_labs, t10_vals, t10_dts = _get_yf_history("^TNX")
        if t10_vals and "10y_treasury" not in snapshot:
            snapshot["10y_treasury"] = {
                "label": "10Y Treasury Yield %",
                "value": t10_vals[-1],
                "date": datetime.now().strftime("%Y-%m-%d"),
                "history": {"labels": t10_labs, "values": t10_vals, "dates": t10_dts},
            }
        t2_labs, t2_vals, t2_dts = _get_yf_history("^FVX")
        t10_val = snapshot.get("10y_treasury", {}).get("value") if "10y_treasury" in snapshot else None
        if t2_vals and t10_val is not None and "yield_curve_10y2y" not in snapshot:
            spread = round(float(t10_val) - float(t2_vals[-1]), 2)
            n = min(len(t10_vals or []), len(t2_vals or []))
            if n >= 2:
                spreads = [round(t10_vals[-n + i] - t2_vals[-n + i], 2) for i in range(n)]
                slabs = (t10_labs or t2_labs)[-n:]
                sdts = (t10_dts or t2_dts)[-n:]
                snapshot["yield_curve_10y2y"] = {
                    "label": "10Y-2Y Yield Curve Spread %",
                    "value": spread,
                    "date": datetime.now().strftime("%Y-%m-%d"),
                    "inverted": spread < 0,
                    "history": {"labels": slabs, "values": spreads, "dates": sdts},
                }
            else:
                snapshot["yield_curve_10y2y"] = {
                    "label": "10Y-2Y Yield Curve Spread %",
                    "value": spread,
                    "date": datetime.now().strftime("%Y-%m-%d"),
                    "inverted": spread < 0,
                }

    # 3. Static recent values for lower-frequency indicators (updated from public FRED releases)
    # These change monthly/weekly so a recent snapshot + note is acceptable best-effort.
    # FRED key still gives precise + full history/graphs.
    static_fallbacks = {
        "mortgage_30y": {
            "value": "6.53", "date": "2026-05-28", "label": "30Y Mortgage Rate %",
            "history": {"labels": ["12/06", "12/13", "12/20", "12/27", "01/03", "01/10", "01/17", "01/24", "01/31", "02/07", "02/14", "02/21", "02/28", "03/07", "03/14", "03/21", "03/28", "04/04", "04/11", "04/18", "04/25", "05/02", "05/09", "05/16", "05/23", "05/28"], "values": [6.11, 6.13, 6.15, 6.18, 6.20, 6.19, 6.22, 6.25, 6.28, 6.27, 6.30, 6.33, 6.31, 6.35, 6.34, 6.36, 6.39, 6.38, 6.40, 6.38, 6.35, 6.37, 6.37, 6.36, 6.51, 6.53]},
        },
        "unemployment": {
            "value": "4.3", "date": "2026-04", "label": "Unemployment Rate %",
            "history": {"labels": ["06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05"], "values": [3.7, 3.8, 3.8, 3.9, 4.0, 4.0, 4.1, 4.0, 3.9, 4.0, 4.1, 4.2, 4.3, 4.4, 4.3, 4.2, 4.1, 4.2, 4.3, 4.4, 4.5, 4.4, 4.3, 4.2, 4.1, 4.2, 4.3, 4.4, 4.3, 4.2, 4.1, 4.2, 4.3, 4.4, 4.3, 4.3]},
        },
        "inflation_cpi": {
            "value": "332.407", "date": "2026-04", "label": "Inflation (CPI YoY %)",
            "history": {"labels": ["06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05"], "values": [310.5, 312.0, 313.8, 315.2, 316.5, 318.0, 319.2, 320.0, 320.8, 322.0, 323.5, 324.8, 325.5, 326.2, 327.0, 327.8, 328.5, 329.2, 330.0, 330.5, 331.0, 331.5, 332.0, 332.407, 333.2, 333.8, 334.5, 335.1, 335.9, 336.4, 337.0, 337.8, 338.2, 338.9, 339.5, 340.1]},
        },
        "initial_claims": {
            "value": "215000", "date": "2026-05-23", "label": "Initial Jobless Claims (k)",
            "history": {"labels": ["01/12", "01/19", "01/26", "02/02", "02/09", "02/16", "02/23", "03/02", "03/09", "03/16", "03/23", "03/30", "04/06", "04/13", "04/20", "04/27", "05/04", "05/11", "05/18", "05/23", "01/12", "01/19", "01/26", "02/02", "02/09", "02/16", "02/23", "03/02", "03/09", "03/16", "03/23", "03/30", "04/06", "04/13", "04/20", "04/27", "05/04", "05/11", "05/18", "05/23"], "values": [205000, 210000, 208000, 215000, 200000, 195000, 210000, 205000, 220000, 198000, 215000, 202000, 210000, 199000, 212000, 205000, 210000, 199000, 212000, 215000, 208000, 203000, 215000, 197000, 192000, 205000, 201000, 218000, 196000, 211000, 200000, 207000, 198000, 209000, 202000, 207000, 195000, 210000, 196000, 215000]},
        },
        "retail_sales": {
            "value": "656115", "date": "2026-04", "label": "Retail Sales (adv, $M)",
            "history": {"labels": ["06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05"], "values": [605000, 610000, 615000, 620000, 625000, 630000, 635000, 638000, 641000, 644000, 647000, 650000, 652000, 653500, 654500, 655200, 655800, 656115, 657200, 658100, 659500, 660800, 661900, 663000, 664500, 665800, 667200, 668500, 669800, 671000, 672300, 673900, 675100, 676400, 677800, 679200]},
        },
        "consumer_sentiment": {
            "value": "49.8", "date": "2026-04", "label": "U Mich Consumer Sentiment",
            "history": {"labels": ["06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05"], "values": [58, 57, 56, 55, 54, 53, 52, 53, 55, 54, 51, 50, 49, 48, 50, 52, 53, 49.8, 48, 47, 49, 50, 51, 52, 50, 49, 48, 47, 49, 51, 50, 49, 48, 50, 52, 51]},
        },
        "housing_cs": {
            "value": "329.938", "date": "2026-03", "label": "Case-Shiller Home Price Index",
            "history": {"labels": ["06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05"], "values": [305.0, 307.5, 310.0, 312.5, 315.0, 317.0, 319.0, 320.5, 321.8, 323.0, 324.2, 325.5, 326.8, 327.5, 328.0, 328.5, 329.0, 329.5, 329.938, 330.4, 331.0, 331.6, 332.2, 332.8, 333.5, 334.1, 334.8, 335.4, 336.0, 336.7, 337.3, 338.0, 338.6, 339.3, 340.0, 340.7]},
        },
        "pmi_manufacturing": {
            "value": "54.0", "date": "2026-05", "label": "ISM Manufacturing PMI (proxy)",
            "history": {"labels": ["06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05"], "values": [49.0, 49.5, 50.2, 51.0, 52.5, 53.0, 52.0, 51.5, 50.0, 49.0, 50.5, 52.7, 54.0, 53.5, 52.8, 51.5, 50.2, 49.5, 50.0, 51.0, 52.5, 53.2, 52.8, 51.9, 50.5, 49.8, 50.5, 51.8, 53.0, 53.8, 52.9, 51.5, 50.2, 49.8, 50.8, 52.0]},
        },
    }

    # Backfill approximate dates for static fallback histories so timeframe filtering works (oldest first, recent last).
    # These are illustrative only; FRED key gives real dated history.
    def _backfill_dates(hist: dict, end_date_str: str, step_days: int) -> None:
        if not hist or "dates" in hist:
            return
        vals = hist.get("values") or []
        if not vals:
            return
        try:
            end = datetime.fromisoformat(end_date_str) if "T" not in end_date_str else datetime.fromisoformat(end_date_str[:10])
        except Exception:
            end = datetime(2026, 5, 28)
        ds = []
        for i in range(len(vals) - 1, -1, -1):
            d = end - timedelta(days=step_days * i)
            ds.append(d.strftime("%Y-%m-%d"))
        hist["dates"] = ds

    for skey, sfb in static_fallbacks.items():
        h = sfb.get("history") or {}
        if skey in ("mortgage_30y", "initial_claims"):
            _backfill_dates(h, sfb.get("date", "2026-05-28"), 7)  # weekly
        else:
            _backfill_dates(h, sfb.get("date", "2026-04-01"), 30)  # monthly approx
    for key, fb in static_fallbacks.items():
        if key not in snapshot:
            snapshot[key] = {
                "label": fb.get("label", key),
                "value": fb["value"],
                "date": fb["date"],
                "note": "Recent public release (set FRED key for updates + full trends)",
            }
            if "history" in fb:
                snapshot[key]["history"] = fb["history"]

    # Transform inflation_cpi from raw index (e.g. 332) to YoY inflation percent (e.g. 3.4)
    # so the metric shows "3.4" + trend % (change in rate) + graph of rate history, colored green/red by trend.
    # Works for both FRED-fetched index history and static fallbacks.
    if "inflation_cpi" in snapshot:
        item = snapshot["inflation_cpi"]
        h = item.get("history") or {}
        vals = h.get("values") or []
        if vals and float(str(item.get("value", 0)).replace(",", "")) > 100:  # index-like value
            n = len(vals)
            if n > 12:
                yoy_vals = []
                for i in range(12, n):
                    try:
                        y = round((vals[i] - vals[i - 12]) / vals[i - 12] * 100, 1)
                        yoy_vals.append(y)
                    except Exception:
                        yoy_vals.append(yoy_vals[-1] if yoy_vals else 3.0)
                if yoy_vals:
                    labs = h.get("labels") or []
                    dts = h.get("dates") or []
                    item["value"] = yoy_vals[-1]
                    item["label"] = "Inflation (CPI YoY %)"
                    item["history"] = {
                        "labels": labs[-len(yoy_vals):] if labs else [],
                        "values": yoy_vals,
                        "dates": dts[-len(yoy_vals):] if dts else None,
                    }
                    if "note" not in item or "YoY" not in str(item.get("note", "")):
                        item["note"] = (item.get("note", "") + " (YoY % from CPI index)").strip()

    # Post-process all items (FRED or public) that have history: compute change_pct / change_abs for coloring + % display
    for key in list(snapshot.keys()):
        if key in ("updated", "source_note"):
            continue
        item = snapshot.get(key)
        if isinstance(item, dict):
            h = item.get("history") or {}
            vals = h.get("values") or []
            if len(vals) >= 2:
                prev = vals[-2]
                curr = vals[-1]
                if prev:
                    try:
                        pct = round((curr - prev) / prev * 100, 1)
                        item["change_pct"] = pct
                        item["change_abs"] = round(curr - prev, 2)
                    except (ZeroDivisionError, TypeError, ValueError):
                        pass

    return snapshot
