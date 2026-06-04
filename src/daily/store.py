"""Persistent storage for tasks and journal entries.

Data lives in a single human-readable JSON file:
    ~/.daily-dashboard/data.json

Schema (v1):
{
  "tasks": [
    {"id": 1, "text": "...", "done": false, "created": "2026-06-03T10:22:00"}
  ],
  "journal": [
    {"id": 1, "date": "2026-06-03", "text": "...", "ts": "2026-06-03T10:22:00"}
  ]
}

All writes are atomic. IDs are simple incrementing integers.
"""

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import get_data_path, _atomic_write_json


def _now_iso() -> str:
    """Current local time as ISO string (minute precision is plenty)."""
    return datetime.now().isoformat(timespec="minutes")


def _today_iso() -> str:
    return date.today().isoformat()


class DataStore:
    """Simple file-backed store for the dashboard data."""

    def __init__(self, data_path: Optional[Path] = None):
        self.data_path = data_path or get_data_path()
        self._data: Dict[str, Any] = {"tasks": [], "journal": []}
        self._load()

    def _load(self) -> None:
        if not self.data_path.exists():
            self._data = {"tasks": [], "journal": []}
            self._save()
            return

        try:
            with open(self.data_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            # Be defensive
            self._data = {
                "tasks": loaded.get("tasks", []),
                "journal": loaded.get("journal", []),
            }
        except Exception:
            # Corrupt file → start fresh rather than crash user
            self._data = {"tasks": [], "journal": []}
            self._save()

    def _save(self) -> None:
        _atomic_write_json(self.data_path, self._data)

    # --- Journal ---

    def add_note(self, text: str) -> Dict[str, Any]:
        """Append a journal entry for today. Returns the created entry."""
        if not text or not text.strip():
            raise ValueError("Note text cannot be empty")

        entry = {
            "id": self._next_journal_id(),
            "date": _today_iso(),
            "text": text.strip(),
            "ts": _now_iso(),
        }
        self._data["journal"].append(entry)
        self._save()
        return entry

    def get_recent_journal(self, limit: int = 5) -> List[Dict[str, Any]]:
        """Return the most recent journal entries (newest first)."""
        entries = sorted(
            self._data.get("journal", []),
            key=lambda e: e.get("ts", ""),
            reverse=True,
        )
        return entries[:limit]

    def _next_journal_id(self) -> int:
        ids = [e.get("id", 0) for e in self._data.get("journal", [])]
        return (max(ids) + 1) if ids else 1

    # --- Tasks ---

    def add_task(self, text: str) -> Dict[str, Any]:
        """Create a new pending task. Returns the created task."""
        if not text or not text.strip():
            raise ValueError("Task text cannot be empty")

        task = {
            "id": self._next_task_id(),
            "text": text.strip(),
            "done": False,
            "created": _now_iso(),
        }
        self._data["tasks"].append(task)
        self._save()
        return task

    def list_tasks(self, include_done: bool = False) -> List[Dict[str, Any]]:
        """Return tasks, optionally including completed ones."""
        tasks = self._data.get("tasks", [])
        if include_done:
            return sorted(tasks, key=lambda t: t.get("id", 0))
        return sorted(
            [t for t in tasks if not t.get("done", False)],
            key=lambda t: t.get("id", 0),
        )

    def _next_task_id(self) -> int:
        ids = [t.get("id", 0) for t in self._data.get("tasks", [])]
        return (max(ids) + 1) if ids else 1

    # --- Task management (full CRUD for easy CLI wiring) ---

    def get_task(self, task_id: int) -> Optional[Dict[str, Any]]:
        """Return a task by ID or None."""
        for t in self._data.get("tasks", []):
            if t.get("id") == task_id:
                return t
        return None

    def mark_done(self, task_id: int) -> bool:
        """Mark a task done. Returns True if found and was not already done."""
        task = self.get_task(task_id)
        if task and not task.get("done", False):
            task["done"] = True
            self._save()
            return True
        return False

    def mark_undone(self, task_id: int) -> bool:
        """Mark a task not done (undo). Returns True if found and was done."""
        task = self.get_task(task_id)
        if task and task.get("done", False):
            task["done"] = False
            self._save()
            return True
        return False

    def remove_task(self, task_id: int) -> bool:
        """Delete a task by ID. Returns True if a task was removed."""
        tasks = self._data.get("tasks", [])
        for i, t in enumerate(tasks):
            if t.get("id") == task_id:
                tasks.pop(i)
                self._save()
                return True
        return False

    def clear_done_tasks(self) -> int:
        """Remove all completed tasks. Returns count of tasks removed."""
        before = len(self._data.get("tasks", []))
        self._data["tasks"] = [t for t in self._data.get("tasks", []) if not t.get("done", False)]
        removed = before - len(self._data["tasks"])
        if removed > 0:
            self._save()
        return removed

    def remove_journal(self, journal_id: int) -> bool:
        """Delete a journal entry by ID. Returns True if removed."""
        journals = self._data.get("journal", [])
        for i, j in enumerate(journals):
            if j.get("id") == journal_id:
                journals.pop(i)
                self._save()
                return True
        return False

