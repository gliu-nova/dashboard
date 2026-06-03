"""Configuration and data directory handling for Daily Dashboard.

All user data lives in ~/.daily-dashboard/ (created automatically).
We use simple JSON for transparency and zero extra dependencies.
"""

import json
from pathlib import Path
from typing import Any, Dict

# The hidden directory in the user's home
DATA_DIR_NAME = ".daily-dashboard"

# Sensible defaults (lat/lon None until user configures)
DEFAULT_CONFIG: Dict[str, Any] = {
    "lat": None,
    "lon": None,
    "city": None,
    "units": "c",          # "c" or "f"
    "auto_detected": False,
    # New integrations (all optional / best-effort)
    "fred_api_key": None,
    "google_calendar_enabled": False,
    "show_markets": True,
    "show_economy": True,
    "show_sports": True,
    "show_calendar": True,
    "show_holidays": True,
}


def get_data_dir() -> Path:
    """Return (and create if needed) the user's data directory."""
    data_dir = Path.home() / DATA_DIR_NAME
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_config_path() -> Path:
    """Path to config.json."""
    return get_data_dir() / "config.json"


def get_data_path() -> Path:
    """Path to data.json (tasks + journal)."""
    return get_data_dir() / "data.json"


def _atomic_write_json(path: Path, obj: Any) -> None:
    """Write JSON atomically (write tmp + replace) to avoid corruption."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
    tmp.replace(path)


def load_config() -> Dict[str, Any]:
    """Load config, returning defaults if file missing or unreadable."""
    path = get_config_path()
    if not path.exists():
        return DEFAULT_CONFIG.copy()

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Merge with defaults so new keys appear on old installs
        cfg = DEFAULT_CONFIG.copy()
        cfg.update(data)
        return cfg
    except Exception:
        # Corrupt or unreadable → safe fallback
        return DEFAULT_CONFIG.copy()


def save_config(cfg: Dict[str, Any]) -> None:
    """Persist config atomically."""
    _atomic_write_json(get_config_path(), cfg)


def has_location(cfg: Dict[str, Any]) -> bool:
    """True if we have usable lat/lon for weather calls."""
    return cfg.get("lat") is not None and cfg.get("lon") is not None
