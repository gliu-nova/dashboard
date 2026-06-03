"""Holiday and special day detection.

Uses the 'holidays' package (now a core dep) for accurate country-specific holidays.
Falls back gracefully.
"""

from datetime import date
from typing import Any, Dict, List, Optional

import holidays

# Map common country names/cities to holiday country codes
COUNTRY_MAP = {
    "us": "US",
    "usa": "US",
    "united states": "US",
    "washington": "US",
    "dc": "US",
    "new york": "US",
    "san francisco": "US",
    "uk": "UK",
    "united kingdom": "UK",
    "london": "UK",
    "eu": "EU",
    "europe": "EU",
    "germany": "DE",
    "france": "FR",
    "china": "CN",
    "beijing": "CN",
    "japan": "JP",
    "tokyo": "JP",
    "canada": "CA",
    "toronto": "CA",
}


def get_country_from_config(cfg: Dict[str, Any]) -> str:
    """Best effort to pick a holidays country code from config city or lat/lon heuristics."""
    city = (cfg.get("city") or "").lower()
    for key, code in COUNTRY_MAP.items():
        if key in city:
            return code

    # Very rough lat/lon heuristics (Northern hemisphere bias)
    lat = cfg.get("lat")
    if lat is not None:
        if 30 < lat < 50 and -130 < (cfg.get("lon") or 0) < -60:
            return "US"
        if 50 < lat < 60 and -10 < (cfg.get("lon") or 0) < 2:
            return "UK"

    return "US"  # default


def get_holiday_info(cfg: Optional[Dict[str, Any]] = None, target_date: Optional[date] = None) -> Dict[str, Any]:
    """Return info about whether target_date (default today) is a holiday/special day."""
    if target_date is None:
        target_date = date.today()

    country = "US"
    if cfg:
        country = get_country_from_config(cfg)

    try:
        country_holidays = holidays.country_holidays(country, years=target_date.year)
        holiday_name = country_holidays.get(target_date)
    except Exception:
        holiday_name = None

    info: Dict[str, Any] = {
        "date": target_date.isoformat(),
        "country": country,
        "is_holiday": bool(holiday_name),
        "holiday_name": holiday_name,
        "is_weekend": target_date.weekday() >= 5,
    }

    # Add some "special day" heuristics (US-centric examples, easy to extend)
    special_days = []
    if target_date.month == 1 and target_date.day == 1:
        special_days.append("New Year's Day")
    if target_date.month == 2 and target_date.day == 14:
        special_days.append("Valentine's Day")
    if target_date.month == 7 and target_date.day == 4:
        special_days.append("Independence Day (US)")
    if target_date.month == 10 and target_date.day == 31:
        special_days.append("Halloween")
    if target_date.month == 12 and target_date.day == 25:
        special_days.append("Christmas")
    if target_date.month == 12 and target_date.day == 31:
        special_days.append("New Year's Eve")

    info["special_days"] = special_days
    info["is_special"] = bool(special_days or info["is_holiday"] or info["is_weekend"])

    return info
