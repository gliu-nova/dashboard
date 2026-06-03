"""Economic indicators, rates, yield curve, housing, etc.

Prioritizes FRED (free API key recommended: https://fred.stlouisfed.org/docs/api/api_key.html).
Falls back to yfinance or public sources where possible.
All data is best-effort; many series are not real-time.
"""

from datetime import datetime
from typing import Any, Dict, Optional

import requests

try:
    import yfinance as yf
except ImportError:
    yf = None  # type: ignore


FRED_BASE = "https://fred.stlouisfed.org/fred/series/observations"


def _fred_latest(series_id: str, api_key: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Fetch most recent observation from FRED."""
    if not api_key:
        return None
    params = {
        "series_id": series_id,
        "api_key": api_key,
        "file_type": "json",
        "sort_order": "desc",
        "limit": 1,
    }
    try:
        resp = requests.get(FRED_BASE, params=params, timeout=10)
        resp.raise_for_status()
        obs = resp.json().get("observations", [])
        if not obs:
            return None
        latest = obs[0]
        return {
            "value": latest.get("value"),
            "date": latest.get("date"),
            "series_id": series_id,
        }
    except Exception:
        return None


def get_economic_snapshot(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Aggregate key economic/financial indicators."""
    api_key = cfg.get("fred_api_key")
    snapshot: Dict[str, Any] = {
        "updated": datetime.now().isoformat(timespec="minutes"),
        "source_note": "FRED + public APIs (some data delayed)",
    }

    # Core rates & indicators (FRED)
    indicators = {
        "fed_funds": ("FEDFUNDS", "Fed Funds Rate %"),
        "unemployment": ("UNRATE", "Unemployment Rate %"),
        "inflation_cpi": ("CPIAUCSL", "CPI (inflation proxy)"),
        "10y_treasury": ("DGS10", "10Y Treasury Yield %"),
        "mortgage_30y": ("MORTGAGE30US", "30Y Mortgage Rate %"),
        "initial_claims": ("ICSA", "Initial Jobless Claims (k)"),
        "retail_sales": ("RSXFS", "Retail Sales (adv, $M)"),
        "consumer_sentiment": ("UMCSENT", "U Mich Consumer Sentiment"),
        "housing_cs": ("CSUSHPINSA", "Case-Shiller Home Price Index"),
    }

    for key, (series, label) in indicators.items():
        data = _fred_latest(series, api_key)
        if data and data.get("value") not in (None, "."):
            snapshot[key] = {
                "label": label,
                "value": data["value"],
                "date": data["date"],
            }

    # Yield curve (10y - 2y) - compute if possible
    t10 = _fred_latest("DGS10", api_key)
    t2 = _fred_latest("DGS2", api_key)
    if t10 and t2 and t10.get("value") and t2.get("value"):
        try:
            spread = float(t10["value"]) - float(t2["value"])
            snapshot["yield_curve_10y2y"] = {
                "label": "10Y-2Y Yield Curve Spread %",
                "value": round(spread, 2),
                "date": t10["date"],
                "inverted": spread < 0,
            }
        except Exception:
            pass

    # PMI - use ISM proxies (or note that full PMI often paid)
    # FRED has some, e.g. "ISM" series or use yf for rough.
    pmi_m = _fred_latest("NAPM", api_key)  # old NAPM/ISM mfg
    if pmi_m:
        snapshot["pmi_manufacturing"] = {
            "label": "ISM Manufacturing PMI (proxy)",
            "value": pmi_m["value"],
            "date": pmi_m["date"],
        }

    # VIX / oil via yfinance if available (already in markets, but duplicate here for completeness)
    if yf is not None:
        try:
            vix = yf.Ticker("^VIX").history(period="1d")
            if not vix.empty:
                snapshot["vix"] = {"value": round(float(vix["Close"].iloc[-1]), 2), "label": "VIX Volatility"}
        except Exception:
            pass

    return snapshot
