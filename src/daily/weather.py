"""Weather fetching using the free Open-Meteo API (no key required).

Also provides optional IP-based geolocation via ip-api.com (also free, no key)
for first-run convenience. Both are used only when the user explicitly
runs dashboard or config commands.

See: https://open-meteo.com/en/docs
"""

from typing import Any, Dict, Optional, Tuple

import requests

from .config import has_location, load_config, save_config

# WMO weather interpretation codes (https://open-meteo.com/en/docs)
# We map the important ones to friendly text + emoji.
WEATHER_CODE_MAP: Dict[int, Tuple[str, str]] = {
    0: ("Clear sky", "☀️"),
    1: ("Mainly clear", "🌤️"),
    2: ("Partly cloudy", "⛅"),
    3: ("Overcast", "☁️"),
    45: ("Fog", "🌫️"),
    48: ("Depositing rime fog", "🌫️"),
    51: ("Light drizzle", "🌦️"),
    53: ("Moderate drizzle", "🌦️"),
    55: ("Dense drizzle", "🌧️"),
    56: ("Light freezing drizzle", "🌧️❄️"),
    57: ("Dense freezing drizzle", "🌧️❄️"),
    61: ("Slight rain", "🌧️"),
    63: ("Moderate rain", "🌧️"),
    65: ("Heavy rain", "🌧️"),
    66: ("Light freezing rain", "🌧️❄️"),
    67: ("Heavy freezing rain", "🌧️❄️"),
    71: ("Slight snowfall", "❄️"),
    73: ("Moderate snowfall", "❄️"),
    75: ("Heavy snowfall", "❄️"),
    77: ("Snow grains", "❄️"),
    80: ("Slight rain showers", "🌦️"),
    81: ("Moderate rain showers", "🌧️"),
    82: ("Violent rain showers", "🌧️"),
    85: ("Slight snow showers", "🌨️"),
    86: ("Heavy snow showers", "🌨️"),
    95: ("Thunderstorm", "⛈️"),
    96: ("Thunderstorm with slight hail", "⛈️"),
    99: ("Thunderstorm with heavy hail", "⛈️"),
}


def get_weather_description(code: int) -> Tuple[str, str]:
    """Return (human description, emoji) for a WMO weather code."""
    if code in WEATHER_CODE_MAP:
        return WEATHER_CODE_MAP[code]

    # Fallbacks for ranges not explicitly listed
    if 1 <= code <= 3:
        # Already covered above, but defensive
        return WEATHER_CODE_MAP.get(code, ("Cloudy", "☁️"))
    if 51 <= code <= 55:
        return ("Drizzle", "🌦️")
    if 61 <= code <= 65:
        return ("Rain", "🌧️")
    if 71 <= code <= 75:
        return ("Snow", "❄️")
    if 80 <= code <= 82:
        return ("Rain showers", "🌧️")
    if 85 <= code <= 86:
        return ("Snow showers", "🌨️")
    if code >= 95:
        return ("Thunderstorm", "⛈️")
    return (f"Code {code}", "🌡️")


def get_location_from_ip() -> Optional[Dict[str, Any]]:
    """Best-effort IP geolocation. Returns None on any failure (no net, etc)."""
    try:
        # ip-api.com is free, no key, JSON. Rate limited but fine for CLI use.
        resp = requests.get("http://ip-api.com/json/", timeout=8)
        resp.raise_for_status()
        data = resp.json()
        if data.get("status") != "success":
            return None
        return {
            "lat": data.get("lat"),
            "lon": data.get("lon"),
            "city": data.get("city"),
            "region": data.get("regionName"),
            "country": data.get("country"),
        }
    except Exception:
        return None


def fetch_current_weather(
    lat: float, lon: float, units: str = "c"
) -> Optional[Dict[str, Any]]:
    """Fetch current conditions from Open-Meteo. Returns None on failure."""
    temp_unit = "fahrenheit" if units.lower().startswith("f") else "celsius"

    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m"
        f"&temperature_unit={temp_unit}"
        "&wind_speed_unit=kmh"
        "&timezone=auto"
    )

    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        payload = resp.json()
        current = payload.get("current", {})

        code = int(current.get("weather_code", -1))
        desc, emoji = get_weather_description(code)

        result = {
            "lat": lat,
            "lon": lon,
            "temp": current.get("temperature_2m"),
            "apparent_temp": current.get("apparent_temperature"),
            "wind_speed": current.get("wind_speed_10m"),
            "weather_code": code,
            "desc": desc,
            "emoji": emoji,
            "units": "f" if temp_unit == "fahrenheit" else "c",
            "time": current.get("time"),  # ISO string from the API
        }
        return result
    except Exception:
        # Network error, timeout, bad JSON, etc. → caller decides what to show
        return None


def get_weather_for_dashboard() -> Optional[Dict[str, Any]]:
    """Convenience: load config and fetch if location is known."""
    cfg = load_config()
    if not has_location(cfg):
        return None
    return fetch_current_weather(
        float(cfg["lat"]), float(cfg["lon"]), cfg.get("units", "c")
    )


def auto_configure_location() -> Optional[Dict[str, Any]]:
    """
    Try IP geolocation, return the candidate dict if successful.
    Does NOT save — caller (CLI) should confirm with user first.
    """
    loc = get_location_from_ip()
    if not loc or loc.get("lat") is None:
        return None
    return loc


def save_location(lat: float, lon: float, city: Optional[str] = None, units: str = "c") -> Dict[str, Any]:
    """Update and persist location in config. Returns the new config dict."""
    cfg = load_config()
    cfg["lat"] = float(lat)
    cfg["lon"] = float(lon)
    if city:
        cfg["city"] = city
    cfg["units"] = "f" if units.lower().startswith("f") else "c"
    cfg["auto_detected"] = False  # user may have overridden
    save_config(cfg)
    return cfg
