"""Sports scores: NFL, soccer (Champions League / general), ATP tennis.

Uses ESPN's public (undocumented but widely used) scoreboard APIs.
No API key required. Data is best-effort and may change format.
Only shows games relevant to "today" or recent.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List

import requests

ESPN_BASE = "https://site.api.espn.com/apis/site/v2/sports"


def _get_scoreboard(sport: str, league: str, date: str = None) -> List[Dict[str, Any]]:
    """Fetch scoreboard for a league. date in YYYYMMDD optional."""
    url = f"{ESPN_BASE}/{sport}/{league}/scoreboard"
    params = {}
    if date:
        params["dates"] = date
    try:
        resp = requests.get(url, params=params, timeout=8)
        resp.raise_for_status()
        events = resp.json().get("events", [])
        return events
    except Exception:
        return []


def _parse_event(event: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize an ESPN event into a simple dict."""
    comp = event.get("competitions", [{}])[0]
    teams = comp.get("competitors", [])
    status = comp.get("status", {}).get("type", {}).get("name", "UNKNOWN")

    home = next((t for t in teams if t.get("homeAway") == "home"), {})
    away = next((t for t in teams if t.get("homeAway") == "away"), {})

    home_score = home.get("score")
    away_score = away.get("score")

    return {
        "name": event.get("name", "Unknown match"),
        "status": status,
        "home": home.get("team", {}).get("abbreviation") or home.get("team", {}).get("name"),
        "away": away.get("team", {}).get("abbreviation") or away.get("team", {}).get("name"),
        "home_score": home_score,
        "away_score": away_score,
        "time": comp.get("status", {}).get("displayClock"),
    }


def get_nfl_scores() -> List[Dict[str, Any]]:
    """NFL games for today / recent."""
    today = datetime.now().strftime("%Y%m%d")
    events = _get_scoreboard("football", "nfl", today) or _get_scoreboard("football", "nfl")
    return [_parse_event(e) for e in events[:6]]  # limit


def get_champions_league_scores() -> List[Dict[str, Any]]:
    """UEFA Champions League (soccer)."""
    today = datetime.now().strftime("%Y%m%d")
    # League code for UCL is 'uefa.champions'
    events = _get_scoreboard("soccer", "uefa.champions", today) or _get_scoreboard("soccer", "uefa.champions")
    return [_parse_event(e) for e in events[:5]]


def get_world_cup_scores() -> List[Dict[str, Any]]:
    """FIFA World Cup (when in season; otherwise recent or qualifiers)."""
    today = datetime.now().strftime("%Y%m%d")
    events = _get_scoreboard("soccer", "fifa.world", today) or _get_scoreboard("soccer", "fifa.world")
    return [_parse_event(e) for e in events[:5]]


def get_atp_tennis_scores() -> List[Dict[str, Any]]:
    """ATP Tour tennis scores/schedule."""
    today = datetime.now().strftime("%Y%m%d")
    # atp is the tour
    events = _get_scoreboard("tennis", "atp", today) or _get_scoreboard("tennis", "atp")
    parsed = []
    for e in events[:6]:
        p = _parse_event(e)
        # Tennis often has sets
        comp = e.get("competitions", [{}])[0]
        p["sets"] = comp.get("status", {}).get("type", {}).get("detail", "")
        parsed.append(p)
    return parsed


def get_sports_snapshot() -> Dict[str, Any]:
    """Aggregator for dashboard."""
    snap: Dict[str, Any] = {
        "updated": datetime.now().isoformat(timespec="minutes"),
        "note": "Scores via public ESPN endpoints (may be delayed or limited outside season).",
    }

    nfl = get_nfl_scores()
    if nfl:
        snap["nfl"] = nfl

    cl = get_champions_league_scores()
    if cl:
        snap["champions_league"] = cl

    wc = get_world_cup_scores()
    if wc:
        snap["world_cup"] = wc

    atp = get_atp_tennis_scores()
    if atp:
        snap["atp_tennis"] = atp

    return snap
