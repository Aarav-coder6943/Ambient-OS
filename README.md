# Ambient OS

A premium, fullscreen desktop command center for Windows — built with Python and PySide6.
It is not a replacement for Windows; it's a beautiful productivity workspace that floats
above your desktop with glass windows, a Raycast-style launcher, and a fully customizable
dashboard.


## Screenshots

![Ambient OS - Iron Man style HUD mirror](docs/screenshots/hud_mirror.png)

## Quick start

```
pip install -r requirements.txt
python main.py        (or double-click run.bat)
```

Press **Ctrl + Space** anywhere to open the launcher.

## Features

| Area | What you get |
| --- | --- |
| Shell | Fullscreen frameless glass surface, acrylic blur, generated ambient wallpaper |
| Launcher | Ctrl+Space — apps, files, folders, commands, calculator, clipboard, notes, bookmarks |
| Window manager | Floating windows: drag, resize, snap to edges, half/quarter docking, positions remembered |
| Sidebar | Collapsible glass nav: Home, Files, Calendar, Music, Tasks, AI, Terminal, Settings |
| Dashboard | Clock, world clock, system rings, weather, tasks, notes, quotes, quick launch |
| Files | Tabs-less modern explorer: favorites, search, image/code/video preview, context menu |
| Notes | Markdown editor with live preview, folders, pin, autosave, backlinks via search |
| Tasks | Prioritized todo list with open/done views |
| Calendar | Month view + daily agenda, reminders |
| Music | Folder-based library, album art, queue, shuffle, volume, mini controls |
| Terminal | Embedded PowerShell with tabs and command history |
| AI panel | Chat + actions (summarize, rewrite, grammar, explain code, keywords). Uses local Ollama automatically when running, else built-in text tools |
| Clipboard | History, search, pin, images, code snippets |
| System monitor | Live pyqtgraph graphs: CPU, GPU, VRAM, RAM, network, disk |
| Browser | Embedded QtWebEngine browser with bookmarks + history (if available) |
| Webcam | Floating PiP with face detection and background blur (OpenCV) |
| Focus mode | Fullscreen Pomodoro timer with generated ambient rain/white/brown noise |
| Screenshot | Ctrl+Shift+S — area capture overlay |
| Color picker | Fullscreen magnifier; click to copy HEX/RGB/HSL |
| Settings | Theme, accent colors, wallpaper, fonts, dashboard widgets, hotkeys, workspaces |

## Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| Ctrl+Space | Launcher |
| Ctrl+Shift+T | Terminal |
| Ctrl+Shift+N | Notes |
| Ctrl+Shift+A | AI assistant |
| Ctrl+Shift+D | Dashboard |
| Ctrl+Shift+S | Screenshot area |
| Ctrl+Shift+C | Clipboard |
| Esc | Close overlays |
| Space / Enter | Start / pause focus timer |
| Alt+drag | Drag a window from anywhere |
| Double-click title bar | Maximize / restore |

All shortcuts are remappable in Settings → Keyboard.

## Architecture

```
main.py                     entry point, app registry, services wiring
ambient/
  core/                     config (JSON + SQLite), theme tokens + QSS, global
                            hotkeys (RegisterHotKey), DWM acrylic effects, signal bus
  ui/                       shell (fullscreen), floating windows + snap manager,
                            sidebar, launcher, dashboard widgets, toasts
  apps/                     files, notes, tasks, calendar, calculator, terminal,
                            music, ai, clipboard, monitor, settings, browser,
                            camera, focus mode
  services/                 system monitor (psutil + NVML), weather (Open-Meteo),
                            clipboard history, AI engine (Ollama + local tools),
                            screenshot, color picker
```

Everything is isolated into modules and communicates through the event bus
(`ambient/core/events.py`), so features can be added or removed independently.

## Notes

- State lives in `%APPDATA%\AmbientOS` (config.json + SQLite databases).
- The AI panel uses a **local Ollama server** automatically if one is running
  (`ollama pull llama3.2`); otherwise it falls back to built-in offline tools.
- QtWebEngine (browser) requires the full PySide6 addons package.
- Exit from the launcher ("Quit Ambient") or close the process.

---

**About the author:** I'm Aarav, a 15-year-old developer, and this project is one of my self-taught experiments. Found a bug or have an idea? Open an issue — I'd love to hear it.