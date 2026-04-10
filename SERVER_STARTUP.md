# 🚨 CRITICAL: Server Startup Instructions

## ⚠️ NEVER USE THESE COMMANDS (THEY HANG THE CLI):

```bash
python server.py                    # ❌ BLOCKS terminal
start cmd /c "python server.py"     # ❌ Also hangs
python -m uvicorn server:app        # ❌ BLOCKS terminal
```

---

## ✅ ONLY USE THIS COMMAND:

```powershell
Start-Process python -ArgumentList "server.py" -WorkingDirectory "G:\_My_Programming-2\CIVITAI-IMAGE-GRABBER"
```

### After starting, wait 3 seconds:
```powershell
sleep 3
```

### Then verify it's running:
```powershell
powershell -Command "Invoke-WebRequest -Uri 'http://localhost:8001' -UseBasicParsing | Select-Object StatusCode"
```

Expected output: `StatusCode: 200`

---

## Why Start-Process?

| Method | Result |
|--------|--------|
| `python server.py` | ❌ Blocks CLI, agent can't continue |
| `start cmd /c python server.py` | ❌ Also blocks CLI |
| **`Start-Process python -ArgumentList...`** | ✅ Starts in background, CLI stays free |

### What Start-Process Does:
1. Launches Python in a **separate process**
2. **Does not wait** for it to finish
3. Returns control to CLI **immediately**
4. Agent can continue executing commands

---

## Stopping the Server

Find the process:
```powershell
netstat -ano | findstr :8001
```

Kill by PID:
```powershell
taskkill //F //PID <PID>
```

Or kill all Python processes:
```powershell
taskkill //F //IM python.exe
```

---

## Port Configuration

- **COMFYUI-API-CHAT**: `http://localhost:8000`
- **CIVITAI-IMAGE-GRABBER**: `http://localhost:8001`

If port is already in use, find and kill the process:
```powershell
netstat -ano | findstr :8001
taskkill //F //PID <PID>
```

---

## Troubleshooting

### "Connection refused" error
- Server not started yet — wait 3 seconds after Start-Process
- Server crashed — check terminal output in spawned window

### "Port already in use"
- Another instance running — kill it first
- Check with: `netstat -ano | findstr :8001`

### Agent hangs after starting server
- **You used the wrong command!**
- Kill Python processes: `taskkill //F //IM python.exe`
- Use **Start-Process** next time

---

## Quick Reference

### Start Server (CIVITAI-IMAGE-GRABBER):
```powershell
Start-Process python -ArgumentList "server.py" -WorkingDirectory "G:\_My_Programming-2\CIVITAI-IMAGE-GRABBER"
sleep 3
powershell -Command "Invoke-WebRequest -Uri 'http://localhost:8001' -UseBasicParsing | Select-Object StatusCode"
```

### Start Server (COMFYUI-API-CHAT):
```powershell
Start-Process python -ArgumentList "server.py" -WorkingDirectory "G:\_My_Programming\COMFYUI-API-CHAT"
sleep 3
powershell -Command "Invoke-WebRequest -Uri 'http://localhost:8000' -UseBasicParsing | Select-Object StatusCode"
```

---

## Remember:

1. **ALWAYS** use `Start-Process`
2. **ALWAYS** wait 3 seconds after starting
3. **NEVER** run `python server.py` directly
4. If CLI hangs, you did it wrong — restart terminal
