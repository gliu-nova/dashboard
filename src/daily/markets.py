"""Market, crypto, volatility, commodities, and currency data.

Uses yfinance (no key) for equities/vol/indexes and free public APIs where possible.
All functions are best-effort and return dict with 'error' key on failure.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

import requests

try:
    import yfinance as yf
except ImportError:
    yf = None  # type: ignore


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="minutes")


def get_spy_and_vix() -> Dict[str, Any]:
    """S&P 500 (via SPY ETF) and VIX volatility index."""
    if yf is None:
        return {"error": "yfinance not installed"}

    try:
        tickers = yf.download(["SPY", "^VIX"], period="2d", progress=False)
        if tickers.empty:
            return {"error": "no data"}

        latest = tickers.iloc[-1]
        prev = tickers.iloc[-2] if len(tickers) > 1 else latest

        spy_close = latest.get(("Close", "SPY"))
        spy_price = float(spy_close) if spy_close is not None and not (isinstance(spy_close, float) and str(spy_close) == "nan") else None
        spy_prev_val = prev.get(("Close", "SPY"))
        spy_prev = float(spy_prev_val) if spy_prev_val is not None and not (isinstance(spy_prev_val, float) and str(spy_prev_val) == "nan") else spy_price

        spy_change = 0.0
        if spy_price is not None and spy_prev and spy_prev != 0:
            spy_change = ((spy_price - spy_prev) / spy_prev * 100)

        vix_val = latest.get(("Close", "^VIX"))
        vix = float(vix_val) if vix_val is not None else 0.0

        result = {"vix": round(vix, 2), "updated": _now_iso()}
        if spy_price is not None:
            result["spy"] = round(spy_price, 2)
            result["spy_change_pct"] = round(spy_change, 2)
        return result
    except Exception as e:
        return {"error": str(e)}


def get_top_cryptos(limit: int = 5) -> List[Dict[str, Any]]:
    """Top cryptos by market cap via CoinGecko (free, no key)."""
    url = (
        "https://api.coingecko.com/api/v3/coins/markets"
        f"?vs_currency=usd&order=market_cap_desc&per_page={limit}&page=1&sparkline=false"
    )
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        coins = []
        for c in data:
            coins.append({
                "symbol": c.get("symbol", "").upper(),
                "name": c.get("name"),
                "price": c.get("current_price"),
                "change_24h": c.get("price_change_percentage_24h"),
            })
        return coins
    except Exception as e:
        return [{"error": str(e)}]


def get_oil_price() -> Dict[str, Any]:
    """Crude oil (WTI) via yfinance or FRED-like free source."""
    if yf is None:
        return {"error": "yfinance not installed"}

    try:
        oil = yf.Ticker("CL=F")
        hist = oil.history(period="2d")
        if hist.empty:
            return {"error": "no oil data"}

        price = float(hist["Close"].iloc[-1])
        prev = float(hist["Close"].iloc[-2]) if len(hist) > 1 else price
        change = ((price - prev) / prev * 100) if prev else 0

        return {
            "price_usd": round(price, 2),
            "change_pct": round(change, 2),
            "updated": _now_iso(),
        }
    except Exception as e:
        return {"error": str(e)}


def get_major_currencies(base: str = "USD") -> Dict[str, Any]:
    """Major FX rates. Uses free public exchangerate API (no key)."""
    symbols = "EUR,GBP,CNY,JPY,INR,CHF,CAD,AUD"
    url = f"https://open.er-api.com/v6/latest/{base}"
    try:
        resp = requests.get(url, timeout=8)
        resp.raise_for_status()
        data = resp.json()
        rates = data.get("rates", {})
        result = {}
        for sym in symbols.split(","):
            if sym in rates:
                result[sym] = round(rates[sym], 4)
        return {
            "base": base,
            "rates": result,
            "updated": _now_iso(),
        }
    except Exception as e:
        return {"error": str(e)}


def get_market_snapshot() -> Dict[str, Any]:
    """Convenience aggregator for the dashboard."""
    snapshot: Dict[str, Any] = {
        "updated": _now_iso(),
    }

    spy_vix = get_spy_and_vix()
    if "error" not in spy_vix:
        snapshot.update(spy_vix)

    snapshot["crypto"] = get_top_cryptos(4)

    oil = get_oil_price()
    if "error" not in oil:
        snapshot["oil"] = oil

    fx = get_major_currencies()
    if "error" not in fx:
        snapshot["currencies"] = fx

    return snapshot
