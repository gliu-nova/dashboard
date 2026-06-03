"""Google Calendar integration (read-only for today's events).

Requires optional deps: pip install "daily-dashboard[calendar]"

Setup:
  daily calendar auth

Then today's events will appear in the dashboard (if enabled).
Token is stored locally in ~/.daily-dashboard/google_token.json
"""

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import get_data_dir, load_config, save_config

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]
TOKEN_FILENAME = "google_token.json"

# Lazy imports so the module can be imported even without calendar extras
try:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    GOOGLE_AVAILABLE = True
except ImportError:
    GOOGLE_AVAILABLE = False


def _get_token_path() -> Path:
    return get_data_dir() / TOKEN_FILENAME


def _get_credentials() -> Optional["Credentials"]:
    """Load saved credentials or None."""
    if not GOOGLE_AVAILABLE:
        return None

    token_path = _get_token_path()
    creds = None
    if token_path.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
        except Exception:
            creds = None

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            token_path.write_text(creds.to_json())
        except Exception:
            creds = None

    return creds


def run_auth_flow() -> bool:
    """Run the OAuth consent flow for first-time setup.

    Looks for client secrets in a few common places or prompts user.
    For simplicity, we support the standard 'client_secret.json' next to the project
    or in ~/.daily-dashboard/, or the user can set GOOGLE_CLIENT_SECRET env.
    """
    if not GOOGLE_AVAILABLE:
        print("Google calendar extras not installed. Run: pip install 'daily-dashboard[calendar]'")
        return False

    token_path = _get_token_path()

    # Try to find client secrets
    possible_secrets = [
        Path.cwd() / "client_secret.json",
        get_data_dir() / "client_secret.json",
        Path.home() / ".daily-dashboard" / "client_secret.json",
    ]

    client_secrets_file = None
    for p in possible_secrets:
        if p.exists():
            client_secrets_file = str(p)
            break

    if not client_secrets_file:
        # Allow env var
        import os
        env_path = os.environ.get("GOOGLE_CLIENT_SECRET")
        if env_path and Path(env_path).exists():
            client_secrets_file = env_path

    if not client_secrets_file:
        print(
            "No client_secret.json found.\n"
            "1. Go to https://console.cloud.google.com/ → APIs & Services → Credentials\n"
            "2. Create OAuth 2.0 Client ID (Desktop app)\n"
            "3. Download the JSON as client_secret.json\n"
            "4. Place it in the current directory or ~/.daily-dashboard/client_secret.json\n"
            "Then re-run: daily calendar auth"
        )
        return False

    try:
        flow = InstalledAppFlow.from_client_secrets_file(client_secrets_file, SCOPES)
        creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json())
        print(f"✓ Google Calendar authorized. Token saved to {token_path}")
        # Mark in config
        cfg = load_config()
        cfg["google_calendar_enabled"] = True
        save_config(cfg)
        return True
    except Exception as e:
        print(f"Auth failed: {e}")
        return False


def get_today_events(max_results: int = 8) -> List[Dict[str, Any]]:
    """Fetch today's calendar events (all-day + timed)."""
    if not GOOGLE_AVAILABLE:
        return [{"error": "google calendar libraries not installed"}]

    creds = _get_credentials()
    if not creds:
        return [{"error": "not authenticated. Run: daily calendar auth"}]

    try:
        service = build("calendar", "v3", credentials=creds)

        # Today in UTC for the API
        now = datetime.utcnow()
        today_start = datetime(now.year, now.month, now.day)
        today_end = today_start + timedelta(days=1)

        events_result = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=today_start.isoformat() + "Z",
                timeMax=today_end.isoformat() + "Z",
                maxResults=max_results,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        events = events_result.get("items", [])

        formatted = []
        for event in events:
            start = event["start"].get("dateTime", event["start"].get("date"))
            end = event["end"].get("dateTime", event["end"].get("date"))
            formatted.append({
                "summary": event.get("summary", "(no title)"),
                "start": start,
                "end": end,
                "location": event.get("location"),
                "all_day": "date" in event["start"],
            })
        return formatted
    except Exception as e:
        return [{"error": str(e)}]


def is_calendar_connected() -> bool:
    """Quick check if we have valid creds."""
    if not GOOGLE_AVAILABLE:
        return False
    return _get_credentials() is not None
