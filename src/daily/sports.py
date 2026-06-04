"""Sports scores: NFL, soccer (Champions League / general), ATP + WTA tennis.

Uses ESPN's public (undocumented but widely used) scoreboard APIs.
No API key required. Data is best-effort and may change format.
Only shows games relevant to "today" or recent.
For tennis (atp_tennis / wta_tennis), prioritizes recent matches from the draw
(mens for ATP, womens for WTA) while keeping other available matches.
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
    """Normalize an ESPN event into a simple dict. Handles team sports + tennis (athletes + linescores for sets)."""
    comp = event.get("competitions", [{}])[0]
    teams = comp.get("competitors", []) or []
    status = comp.get("status", {}).get("type", {}).get("name", "UNKNOWN")
    # Normalize status for nicer display across sports
    if status == "STATUS_FINAL":
        status = "Final"
    elif "IN_PROGRESS" in status or "PROGRESS" in status:
        status = "Live"
    elif status == "STATUS_SCHEDULED":
        status = "Scheduled"
    elif status == "STATUS_POSTPONED":
        status = "Postponed"
    elif status.startswith("STATUS_"):
        status = status[7:].replace("_", " ").title()

    home = next((t for t in teams if t.get("homeAway") == "home"), {})
    away = next((t for t in teams if t.get("homeAway") == "away"), {})

    def _extract_name(obj: dict) -> str:
        if not obj:
            return None
        t = obj.get("team") or {}
        n = t.get("abbreviation") or t.get("shortName") or t.get("name") or t.get("displayName")
        if not n:
            a = obj.get("athlete") or {}
            n = a.get("shortName") or a.get("displayName") or a.get("fullName")
        return n

    home_name = _extract_name(home) or home.get("team", {}).get("abbreviation") or home.get("team", {}).get("name")
    away_name = _extract_name(away) or away.get("team", {}).get("abbreviation") or away.get("team", {}).get("name")

    home_score = home.get("score")
    away_score = away.get("score")

    # Tennis (and similar): extract from linescores when top-level score missing
    sets_detail = (
        comp.get("status", {}).get("type", {}).get("shortDetail", "")
        or comp.get("status", {}).get("type", {}).get("detail", "")
        or comp.get("status", {}).get("displayClock")
        or ""
    )
    ls_h = home.get("linescores", []) or []
    ls_a = away.get("linescores", []) or []
    if (home_score is None or away_score is None) and (ls_h or ls_a):
        # sets won counts (for numeric score display)
        home_score = sum(1 for s in ls_h if s.get("winner"))
        away_score = sum(1 for s in ls_a if s.get("winner"))
        if not (ls_h or ls_a):
            home_score = away_score = None
        # pretty set-by-set e.g. "6-3, 7-5"
        def _fmt_sets():
            parts = []
            n = max(len(ls_a), len(ls_h))
            for i in range(n):
                va = int(ls_a[i].get("value", 0)) if i < len(ls_a) else "?"
                vh = int(ls_h[i].get("value", 0)) if i < len(ls_h) else "?"
                parts.append(f"{va}-{vh}")
            return ", ".join(parts)
        sets_detail = _fmt_sets() or sets_detail
    # clean placeholder TBD times from data feed
    if sets_detail and ("TBD" in sets_detail.upper() or sets_detail.strip().upper() == "TBD"):
        sets_detail = ""

    # Date extraction (supports both normal events and tennis wrapped comps) for calendars / viz
    raw_date = comp.get("date") or comp.get("startDate") or event.get("date") or ""
    match_date = ""
    if raw_date:
        try:
            dt = datetime.fromisoformat(raw_date.replace("Z", "+00:00").replace("z", "+00:00"))
            match_date = dt.strftime("%Y-%m-%d")
        except Exception:
            match_date = raw_date[:10] if len(raw_date) >= 10 else raw_date

    date_display = ""
    if match_date:
        try:
            dt = datetime.strptime(match_date, "%Y-%m-%d")
            date_display = dt.strftime("%b %d")
        except Exception:
            date_display = match_date

    # Helpful flags for UI (styling + filtering recent vs upcoming)
    is_final = status in ("Final", "STATUS_FINAL") or (home_score is not None and away_score is not None and int(home_score or 0) + int(away_score or 0) > 0)
    is_live = "live" in str(status).lower() or "progress" in str(status).lower()
    is_scheduled = status == "Scheduled" or "schedule" in str(status).lower()

    return {
        "name": event.get("name", "Unknown match"),
        "status": status,
        "home": home_name,
        "away": away_name,
        "home_score": home_score,
        "away_score": away_score,
        "time": comp.get("status", {}).get("displayClock"),
        "sets": sets_detail,
        "date": match_date,
        "date_display": date_display,
        "is_final": is_final,
        "is_live": is_live,
        "is_scheduled": is_scheduled,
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


def _get_tennis_scores(league_code: str, display_name: str = "Tennis", prefer: str = "Men") -> List[Dict[str, Any]]:
    """Generic tennis fetch for ATP or WTA.
    league_code: 'atp' or 'wta'
    prefer: 'Men' or 'Women' to prioritize that gender's singles in ordering/filtering.
    Keeps other matches (e.g. the non-preferred gender in slams) to preserve "everything".
    """
    today = datetime.now().strftime("%Y%m%d")
    events = _get_scoreboard("tennis", league_code, today) or _get_scoreboard("tennis", league_code)
    parsed = []

    def _add_recent_comps(tname: str, comps: List[Dict[str, Any]], gname: str = ""):
        if not comps:
            return
        # most recent first (API lists oldest first in groupings). Scan more to surface both recent results + upcoming scheduled.
        cands = sorted(
            [c for c in comps if c],
            key=lambda c: c.get("date") or c.get("startDate") or "",
            reverse=True,
        )[:8]
        added = 0
        for c in cands:
            # wrap single comp so _parse_event can handle uniformly
            fake = {"name": tname, "competitions": [c]}
            p = _parse_event(fake)
            if gname and p.get("sets") and "-" in p.get("sets") and any(ch.isdigit() for ch in p.get("sets", "")):
                short = "".join(w[0] for w in gname.split()[:2])  # e.g. "MS" or "WS"
                p["sets"] = f"{short}: {p['sets']}"
            h = p.get("home")
            a = p.get("away")
            if (h or a) and not (str(h).strip().upper() == "TBD" and str(a).strip().upper() == "TBD"):
                parsed.append(p)
                added += 1
                if added >= 6:
                    break

    for e in events[:3]:  # top-level is often the tournament during slams
        tname = e.get("name", display_name)
        groupings = e.get("groupings", []) or []
        top_comps = e.get("competitions", []) or []
        if groupings:
            # Order preferring the requested gender's singles first.
            def _gkey(g):
                gn = g.get("grouping", {}).get("displayName", "")
                is_pref_singles = (prefer in gn) and ("Singles" in gn)
                is_pref = prefer in gn
                is_singles = "Singles" in gn
                if is_pref_singles:
                    return (0, gn)
                if is_pref:
                    return (1, gn)
                if is_singles:
                    return (2, gn)
                return (3, gn)

            for g in sorted(groupings, key=_gkey):
                gname = g.get("grouping", {}).get("displayName", "")
                # Still include non-preferred (e.g. womens in atp feed for slams) to "keep everything"
                _add_recent_comps(tname, g.get("competitions", []) or [], gname)
        if not parsed and top_comps:
            _add_recent_comps(tname, top_comps)
        if not parsed:
            # last resort, old path
            p = _parse_event(e)
            if p.get("home") or p.get("away"):
                parsed.append(p)
    return parsed[:10]


def get_atp_tennis_scores() -> List[Dict[str, Any]]:
    """ATP Tour tennis scores/schedule (focus mens singles, but keeps other matches present in feed)."""
    return _get_tennis_scores("atp", "ATP", prefer="Men")


def get_wta_tennis_scores() -> List[Dict[str, Any]]:
    """WTA Tour tennis scores/schedule (focus womens singles, but keeps other matches present in feed)."""
    return _get_tennis_scores("wta", "WTA", prefer="Women")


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

    wta = get_wta_tennis_scores()
    if wta:
        snap["wta_tennis"] = wta

    return snap
