# _quick_monitor.py stub + Windows task diagnosis — 2026-04-21 22:00 UTC

## What I did

Created `_quick_monitor.py` at repo root as a minimal stdlib-only heartbeat stub (gitignored per `/_*.py` rule). The file prints a single UTC timestamp line and exits 0.

## Why it didn't fully resolve the error

The Windows Scheduled Task `SmartPicksMonitor` runs:

```
cmd /c cd /d E:\findtorontoevents_antigravity.ca && .venv312\Scripts\python.exe _quick_monitor.py >> alpha_engine\data\monitor_log.txt 2>&1
```

**Two things were broken:**

1. `_quick_monitor.py` missing at repo root — **FIXED** (stub created, gitignored)
2. `.venv312\Scripts\python.exe` missing — **NOT FIXED** (venv was never created on this machine, or was deleted)

With only #1 fixed, the error message changed from `can't open file '_quick_monitor.py'` (observed historically in `alpha_engine/data/monitor_log.txt:23-24` per peer `aehct8hx`'s punch list) to `The system cannot find the path specified.` (current — cmd can't find the python exe).

Peer last reported "Trivial stub fix, 3 min" — that was accurate for the historical state, but the task's interpreter reference has since drifted to a missing venv.

## Task state (verified 2026-04-21 21:59 local)

- TaskName: `SmartPicksMonitor`
- TaskPath: `\` (user-level, not a Microsoft subpath)
- State: Ready
- LastRun: 2026-04-21 21:59:38
- LastResult: 1 (failure)
- NextRun: 2026-04-21 22:05:00 (every hour)

## Three fix options (pick one)

### Option A — Update the task's python path (recommended)

Point `.venv312\Scripts\python.exe` → `C:\Users\zerou\AppData\Local\Programs\Python\Python314\python.exe`. PowerShell one-liner:

```powershell
$t = Get-ScheduledTask -TaskName "SmartPicksMonitor"
$newAction = New-ScheduledTaskAction -Execute "cmd" -Argument '/c cd /d E:\findtorontoevents_antigravity.ca && "C:\Users\zerou\AppData\Local\Programs\Python\Python314\python.exe" _quick_monitor.py >> alpha_engine\data\monitor_log.txt 2>&1'
Set-ScheduledTask -TaskName "SmartPicksMonitor" -Action $newAction
```

Safe + reversible + my stub uses only stdlib so 3.14 is fine. Fixes the hourly error permanently.

### Option B — Recreate the `.venv312` virtualenv

```powershell
cd E:\findtorontoevents_antigravity.ca
py -3.12 -m venv .venv312
.\.venv312\Scripts\activate
pip install -r requirements.txt   # if the real monitor later needs deps
```

Heavy. Only needed if you plan to restore the original monitor logic beyond the heartbeat stub.

### Option C — Disable the task

```powershell
Disable-ScheduledTask -TaskName "SmartPicksMonitor"
```

Loses the hourly heartbeat but stops the log noise permanently if you don't care about the monitor.

## Why I didn't auto-execute

Scheduled task modification is system-level and persists across reboots — arguably outside the scope of "ship this week" (integration code). One `Set-ScheduledTask` in PowerShell fixes it; I wanted explicit authorization first.

## Revert plan (for Option A)

```powershell
$action = New-ScheduledTaskAction -Execute "cmd" -Argument '/c cd /d E:\findtorontoevents_antigravity.ca && .venv312\Scripts\python.exe _quick_monitor.py >> alpha_engine\data\monitor_log.txt 2>&1'
Set-ScheduledTask -TaskName "SmartPicksMonitor" -Action $action
```
