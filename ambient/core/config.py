"""Configuration store: JSON settings + SQLite databases for app data."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path

APP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "AmbientOS"
DATA_DIR = APP_DIR / "data"
CACHE_DIR = APP_DIR / "cache"
PLUGIN_DIR = APP_DIR / "plugins"

for _d in (APP_DIR, DATA_DIR, CACHE_DIR, PLUGIN_DIR):
    _d.mkdir(parents=True, exist_ok=True)

_CONFIG_PATH = APP_DIR / "config.json"

DEFAULTS = {
    "theme": {
        "dark": True,
        "accent": "#5B9DFF",
        "blur": 1.0,
        "rounded": 14,
        "font": "Segoe UI Variable Display",
        "wallpaper": "",
    },
    "dashboard": {
        "widgets": ["clock", "system", "weather", "tasks", "notes", "quotes", "quicklaunch", "worldclock"],
        "columns": 4,
    },
    "window_manager": {
        "snap_margin": 12,
        "animate": True,
        "anim_duration": 180,
        "auto_dock": True,
    },
    "hotkeys": {
        "launcher": "Ctrl+Space",
        "terminal": "Ctrl+Shift+T",
        "notes": "Ctrl+Shift+N",
        "ai": "Ctrl+Shift+A",
        "dashboard": "Ctrl+Shift+D",
        "screenshot": "Ctrl+Shift+S",
        "clipboard": "Ctrl+Shift+C",
    },
    "workspace": "default",
    "sidebar": {"collapsed": False, "width": 240},
    "clock": {"format": "%H:%M", "24h": True, "seconds": False},
    "weather": {"city": "", "units": "metric"},
    "music": {"volume": 0.8},
    "pomodoro": {"work": 25, "break": 5},
    "launcher": {"recent": []},
    "clipboard": {"enabled": True, "max_items": 100},
    "focus": {"ambient_sound": "", "sound_volume": 0.4},
    "window_geometry": {},
}


class Config:
    """Thread-safe JSON-backed settings store."""

    def __init__(self, path: Path = _CONFIG_PATH):
        self._path = path
        self._lock = threading.RLock()
        self._data = self._load()

    def _load(self) -> dict:
        if self._path.exists():
            try:
                loaded = json.loads(self._path.read_text(encoding="utf-8"))
                return self._merge(DEFAULTS, loaded)
            except (json.JSONDecodeError, OSError):
                pass
        return json.loads(json.dumps(DEFAULTS))

    @staticmethod
    def _merge(base: dict, override: dict) -> dict:
        out = dict(base)
        for k, v in override.items():
            if k in out and isinstance(out[k], dict) and isinstance(v, dict):
                out[k] = Config._merge(out[k], v)
            else:
                out[k] = v
        return out

    def get(self, *path: str, default=None):
        with self._lock:
            node = self._data
            for key in path:
                if not isinstance(node, dict) or key not in node:
                    return default
                node = node[key]
            return node

    def set(self, *path, value):
        with self._lock:
            node = self._data
            for key in path[:-1]:
                node = node.setdefault(key, {})
            node[path[-1]] = value
            self._save()

    def save(self):
        with self._lock:
            self._save()

    def _save(self):
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._path)


def get_db(name: str) -> sqlite3.Connection:
    """Open a named sqlite database with WAL enabled (thread-safe per name)."""
    conn = sqlite3.connect(str(DATA_DIR / f"{name}.db"), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


_connections: dict[str, sqlite3.Connection] = {}


def db(name: str) -> sqlite3.Connection:
    if name not in _connections:
        _connections[name] = get_db(name)
    return _connections[name]


def init_schema():
    notes = db("notes")
    notes.executescript(
        """
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT DEFAULT 'Untitled',
            content TEXT DEFAULT '',
            folder TEXT DEFAULT 'Inbox',
            pinned INTEGER DEFAULT 0,
            created REAL, updated REAL
        );
        CREATE TABLE IF NOT EXISTS folders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE
        );
        """
    )
    tasks = db("tasks")
    tasks.executescript(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT, done INTEGER DEFAULT 0,
            priority TEXT DEFAULT 'medium',
            due TEXT DEFAULT '',
            created REAL
        );
        """
    )
    events = db("calendar")
    events.executescript(
        """
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT, start REAL, end REAL,
            color TEXT DEFAULT '#5B9DFF',
            notes TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT, at REAL, done INTEGER DEFAULT 0
        );
        """
    )
    clip = db("clipboard")
    clip.executescript(
        """
        CREATE TABLE IF NOT EXISTS clipboard (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT DEFAULT 'text',
            content TEXT DEFAULT '',
            pinned INTEGER DEFAULT 0,
            created REAL
        );
        """
    )
    bookmarks = db("browser")
    bookmarks.executescript(
        """
        CREATE TABLE IF NOT EXISTS bookmarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT, url TEXT UNIQUE, created REAL
        );
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT, url TEXT, visited REAL
        );
        """
    )
    quotes = db("notes")
    quotes.executescript(
        """
        CREATE TABLE IF NOT EXISTS quotes (id INTEGER PRIMARY KEY, text TEXT, author TEXT);
        """
    )


config = Config()
