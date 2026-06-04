"""Market, crypto, volatility, commodities, and currency data.

Uses yfinance (no key) for equities/vol/indexes and free public APIs where possible.
All functions are best-effort and return dict with 'error' key on failure.
Rich data includes price, change (colored in UI), 52w range, and trend data for graphs/sparklines.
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


def make_sparkline(prices: List[float], width: int = 12) -> str:
    """Simple unicode sparkline for terminal."""
    if not prices or len(prices) < 2:
        return "▁" * width
    min_p = min(prices)
    max_p = max(prices)
    if max_p == min_p:
        return "▁" * width
    blocks = "▁▂▃▄▅▆▇█"
    res = []
    step = (max_p - min_p) / (len(blocks) - 1) if len(blocks) > 1 else 1
    for p in prices[-width:]:
        idx = int((p - min_p) / step) if step > 0 else 0
        idx = max(0, min(len(blocks) - 1, idx))
        res.append(blocks[idx])
    return "".join(res)


def get_spy_and_vix() -> Dict[str, Any]:
    """S&P 500 (via SPY ETF) and VIX. Google-like: price, $/% change (colored), 52w high/low, trend sparkline + history for charts."""
    if yf is None:
        return {"error": "yfinance not installed"}

    try:
        # SPY rich data
        spy_t = yf.Ticker("SPY")
        spy_info = spy_t.info or {}
        hist = spy_t.history(period="5y")
        spy_df = hist["Close"].dropna()
        spy_trend = [float(x) for x in spy_df.tolist()]
        spy_labels = [d.strftime('%m/%d') for d in spy_df.index.tolist()]
        spy_dates = [d.strftime('%Y-%m-%d') for d in spy_df.index.tolist()]
        spy_price = spy_trend[-1] if spy_trend else 0.0
        spy_prev = spy_trend[-2] if len(spy_trend) > 1 else spy_price
        spy_change_pct = ((spy_price - spy_prev) / spy_prev * 100) if spy_prev else 0.0
        spy_change_abs = spy_price - spy_prev if spy_prev else 0.0

        low = spy_info.get("fiftyTwoWeekLow")
        high = spy_info.get("fiftyTwoWeekHigh")

        # VIX with trend
        vix_t = yf.Ticker("^VIX")
        vix_hist = vix_t.history(period="5y")
        vix_df = vix_hist["Close"].dropna()
        vix_trend = [float(x) for x in vix_df.tolist()]
        vix_labels = [d.strftime('%m/%d') for d in vix_df.index.tolist()]
        vix_dates = [d.strftime('%Y-%m-%d') for d in vix_df.index.tolist()]
        vix_price = vix_trend[-1] if vix_trend else 0.0
        vix_prev = vix_trend[-2] if len(vix_trend) > 1 else vix_price
        vix_change_pct = ((vix_price - vix_prev) / vix_prev * 100) if vix_prev else 0.0
        vix_change_abs = vix_price - vix_prev if vix_prev else 0.0

        result = {
            "spy": round(spy_price, 2),
            "spy_change_pct": round(spy_change_pct, 2),
            "spy_change_abs": round(spy_change_abs, 2),
            "spy_52w_low": round(low, 2) if low else None,
            "spy_52w_high": round(high, 2) if high else None,
            "spy_trend": spy_trend,
            "spy_labels": spy_labels,
            "spy_dates": spy_dates,
            "spy_sparkline": make_sparkline(spy_trend),
            "vix": round(vix_price, 2),
            "vix_trend": vix_trend,
            "vix_labels": vix_labels,
            "vix_dates": vix_dates,
            "vix_sparkline": make_sparkline(vix_trend, 8),
            "vix_change_pct": round(vix_change_pct, 2),
            "vix_change_abs": round(vix_change_abs, 2),
            "updated": _now_iso(),
        }
        return result
    except Exception as e:
        return {"error": str(e)}


def get_top_cryptos(limit: int = 5) -> List[Dict[str, Any]]:
    """Top cryptos by market cap via CoinGecko (free, no key)."""
    url = (
        "https://api.coingecko.com/api/v3/coins/markets"
        f"?vs_currency=usd&order=market_cap_desc&per_page={limit}&page=1&sparkline=true"
    )
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        coins = []
        for c in data:
            spark = c.get("sparkline_in_7d", {}).get("price", []) or []
            # take last 10 points for mini chart (but we'll override with full 5y for dynamic trends)
            spark_mini = spark[-10:] if len(spark) > 10 else spark
            price = c.get("current_price")
            coin = {
                "symbol": c.get("symbol", "").upper(),
                "name": c.get("name"),
                "price": price,
                "price_fmt": f"${price:,.0f}" if price is not None else price,
                "change_24h": c.get("price_change_percentage_24h"),
                "sparkline": spark_mini,
            }
            # Fetch full ~5y history using yfinance (reliable for major cryptos like BTC-USD) for dynamic timeframes
            try:
                yf_ticker = f"{coin['symbol']}-USD"
                yf_h = yf.Ticker(yf_ticker).history(period="5y")["Close"].dropna()
                if len(yf_h) > 10:
                    full_vals = [float(x) for x in yf_h.tolist()]
                    full_labs = [d.strftime('%m/%d') for d in yf_h.index.tolist()]
                    full_dts = [d.strftime('%Y-%m-%d') for d in yf_h.index.tolist()]
                    coin["sparkline"] = full_vals
                    coin["labels"] = full_labs
                    coin["dates"] = full_dts
            except Exception:
                pass
            # Also try coingecko chart as backup (may rate limit)
            try:
                cid = c.get("id")
                if cid and (not coin.get("labels") or len(coin.get("sparkline", [])) < 100):
                    h_url = f"https://api.coingecko.com/api/v3/coins/{cid}/market_chart?vs_currency=usd&days=1825&interval=daily"
                    hr = requests.get(h_url, timeout=10, headers={"User-Agent": "daily-dashboard/0.1"})
                    hr.raise_for_status()
                    hdata = hr.json()
                    prices = hdata.get("prices", []) or []
                    if prices:
                        full_vals = [float(p[1]) for p in prices]
                        full_labs = []
                        full_dts = []
                        for p in prices:
                            try:
                                dt = datetime.fromtimestamp(int(p[0]) / 1000)
                                full_labs.append(dt.strftime("%m/%d"))
                                full_dts.append(dt.strftime("%Y-%m-%d"))
                            except Exception:
                                full_labs.append("")
                                full_dts.append("")
                        coin["sparkline"] = full_vals
                        coin["labels"] = full_labs
                        coin["dates"] = full_dts
            except Exception:
                pass  # keep whatever we have (mini or yf)
            coins.append(coin)
        return coins
    except Exception as e:
        # Fallback to yfinance for major cryptos if CoinGecko fails (e.g. rate limit)
        fallback = []
        for sym in ["BTC", "ETH", "USDT", "BNB"]:
            try:
                t = yf.Ticker(f"{sym}-USD")
                hist = t.history(period="5y")["Close"].dropna()
                if len(hist) > 1:
                    price = float(hist.iloc[-1])
                    prev = float(hist.iloc[-2]) if len(hist) > 1 else price
                    ch = ((price - prev) / prev * 100) if prev else 0
                    full_vals = [float(x) for x in hist.tolist()]
                    full_labs = [d.strftime('%m/%d') for d in hist.index.tolist()]
                    full_dts = [d.strftime('%Y-%m-%d') for d in hist.index.tolist()]
                    fallback.append({
                        "symbol": sym,
                        "name": sym,
                        "price": price,
                        "price_fmt": f"${price:,.0f}" if price else price,
                        "change_24h": round(ch, 1),
                        "sparkline": full_vals,
                        "labels": full_labs,
                        "dates": full_dts,
                    })
            except Exception:
                pass
        if fallback:
            return fallback
        return [{"error": str(e)}]


def get_oil_price() -> Dict[str, Any]:
    """Crude oil (WTI). Google-like: price, change, 52w range, trend."""
    if yf is None:
        return {"error": "yfinance not installed"}

    try:
        oil = yf.Ticker("CL=F")
        info = oil.info or {}
        hist = oil.history(period="5y")
        oil_df = hist["Close"].dropna()
        oil_trend = [float(x) for x in oil_df.tolist()]
        oil_labels = [d.strftime('%m/%d') for d in oil_df.index.tolist()]
        oil_dates = [d.strftime('%Y-%m-%d') for d in oil_df.index.tolist()]
        price = oil_trend[-1] if oil_trend else 0.0
        prev = oil_trend[-2] if len(oil_trend) > 1 else price
        change = ((price - prev) / prev * 100) if prev else 0

        low = info.get("fiftyTwoWeekLow")
        high = info.get("fiftyTwoWeekHigh")

        return {
            "price_usd": round(price, 2),
            "change_pct": round(change, 2),
            "change_abs": round(price - prev, 2) if prev else 0,
            "52w_low": round(low, 2) if low else None,
            "52w_high": round(high, 2) if high else None,
            "trend": oil_trend,
            "labels": oil_labels,
            "dates": oil_dates,
            "sparkline": make_sparkline(oil_trend, 8),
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
    """Convenience aggregator for the dashboard. Includes rich data for google-like display."""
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
