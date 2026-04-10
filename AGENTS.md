# AGENTS.md — Coding Agent Guidelines

## Project Overview

**CIVITAI-IMAGE-GRABBER** — FastAPI web UI for bulk downloading images from CivitAI.
Stack: Python 3.10+, FastAPI, plain JS frontend (no framework), SQLite tracking database.

---

## Running the Server

**⚠️ CRITICAL: NEVER run `python server.py` directly — it will BLOCK the CLI and hang the agent!**

### ✅ CORRECT way to start server (non-blocking):

```powershell
Start-Process python -ArgumentList "server.py" -WorkingDirectory "G:\_My_Programming-2\CIVITAI-IMAGE-GRABBER"
```

**After starting, ALWAYS wait 3 seconds before checking:**
```powershell
sleep 3 && powershell -Command "Invoke-WebRequest -Uri 'http://localhost:8001' -UseBasicParsing | Select-Object StatusCode"
```

### ❌ WRONG (will hang CLI):
```bash
python server.py              # BLOCKS terminal
start cmd /c "python server.py"  # Also hangs
```

### Why Start-Process?
- Launches server in separate background process
- Keeps CLI free for agent commands
- Prevents terminal blocking

Server starts at `http://localhost:8001` (port 8000 reserved for COMFYUI-API-CHAT).

### Install dependencies:
```bash
pip install -r requirements.txt
```

---

## Build / Lint / Test Commands

```bash
# Check for syntax errors
python -m py_compile server.py
python -c "import server"

# Syntax-check the whole project
python -m compileall . -q

# Quick API smoke test (server must be running)
curl -s http://localhost:8001/api/history | python -m json.tool
curl -s http://localhost:8001/api/stats | python -m json.tool
```

---

## Environment Variables

Create `.env` file (optional):
```
CIVITAI_API_KEY=your_api_key_here
```

---

## Project Structure

```
G:\_My_Programming-2\CIVITAI-IMAGE-GRABBER\
├── server.py              # FastAPI app — all endpoints, SSE streaming
├── civit_image_downloader.py  # Core downloader with callbacks
├── static\
│   ├── index.html         # Web UI
│   ├── style.css          # Dark theme
│   └── app.js             # Plain JS for SSE streaming
├── requirements.txt
└── tracking_database.sqlite  # SQLite DB (auto-created)
```

---

## Code Style Guidelines

### Python

- **Python 3.10+** — use `X | Y` union syntax
- **Async everywhere** — all endpoints and download logic are `async`
- **Type hints** on all function signatures
- **f-strings** preferred over `.format()` or `%`
- **Path handling** — use `pathlib.Path`, not `os.path.join`
- **Error handling** — catch specific exceptions; never bare `except:`

### JavaScript (static/app.js)

- Plain ES2020+, no framework, no bundler
- State lives in the `state` object
- `async/await` for all fetch calls
- SSE streaming via `EventSource`
- No inline styles in JS — toggle CSS classes instead

---

## API Endpoints

- `POST /api/download` — Start download job
- `GET /api/jobs/{job_id}/stream` — SSE progress streaming
- `GET /api/jobs` — List all jobs
- `GET /api/history` — Download history from SQLite
- `GET /api/stats` — Download statistics
- `DELETE /api/history/{image_id}` — Delete history entry

---

## Architecture

### Adding a new endpoint

1. Add route in `server.py`
2. Use `BackgroundTasks` for long-running operations
3. Stream progress via SSE using `StreamingResponse`
4. Update `static/app.js` to handle new endpoint

### Callback System

`CivitaiDownloader` accepts two callbacks:
- `log_callback(message: str)` — for logging to web UI
- `progress_callback(downloaded: int, skipped: int, total: int)` — for progress updates

Example:
```python
downloader = CivitaiDownloader(args)
downloader.log_callback = lambda msg: print(msg)
downloader.progress_callback = lambda d, s, t: update_progress(d, s, t)
```

---

## Known Issues / Watch Out For

- **CLI mode still works** — original `civit_image_downloader.py` can run standalone
- **Database locking** — SQLite doesn't support high concurrency; use single connection
- **Large downloads** — progress updates every 500ms to avoid overwhelming SSE
- **Port conflict** — runs on 8001 to avoid conflict with COMFYUI-API-CHAT (8000)

---

## Committing Changes

Only create commits when requested by the user. Follow conventional commit format:
- `feat:` — new feature
- `fix:` — bug fix
- `docs:` — documentation changes
- `refactor:` — code refactoring

Example:
```bash
git add .
git commit -m "feat: add new download mode"
```
