# Redis Bus — Deep Reference for Cursor

Supplement to `SKILL.md`. Use when you need the raw redis-cli commands, key schemas, or are troubleshooting something weird.

## Redis key schema

| Key pattern | Type | TTL | Purpose |
|-------------|------|-----|---------|
| `agent:<id>:status` | HASH | 3600s | Agent presence — summary, cwd, tool, last_seen |
| `agent:<id>:inbox` | LIST | none | Direct messages to agent, LPUSH by senders, DEL after read |
| `bus:broadcast:log` | LIST | none | Global broadcast log, LTRIMmed to last 100 |
| `lock:file:<path>` | STRING | 300s | File-edit lock, value = holder agent_id |
| `bus:tasks:pending` | LIST | none | Shared task queue, BRPOP to claim |

## Raw redis-cli commands (if Python helper unavailable)

```bash
alias rc='/c/Users/zerou/redis-bus/redis-cli.exe -p 6379'

# Announce presence
rc HSET agent:cursor-my-task:status \
  summary "What you're working on" \
  cwd "$(pwd)" \
  tool "cursor" \
  last_seen "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
rc EXPIRE agent:cursor-my-task:status 3600

# List peers
rc KEYS 'agent:*:status'
rc HGETALL agent:claude-dashboard-fix:status

# Direct message (body must be valid JSON)
rc LPUSH agent:target_id:inbox \
  '{"from":"cursor-my-task","ts":"2026-04-14T02:55:00Z","body":"Hey, can you look at X?"}'

# Read + clear your inbox
rc LRANGE agent:cursor-my-task:inbox 0 -1
rc DEL agent:cursor-my-task:inbox

# Broadcast
rc LPUSH bus:broadcast:log \
  '{"from":"cursor-my-task","ts":"2026-04-14T02:55:00Z","body":"Pushing to main in 2 min"}'
rc LTRIM bus:broadcast:log 0 99

# Read recent broadcasts
rc LRANGE bus:broadcast:log 0 14

# File lock
rc SET lock:file:audit_dashboard/template.html cursor-my-task NX EX 300
# If returns "OK" you got it. If "(nil)" someone else holds it:
rc GET lock:file:audit_dashboard/template.html

# Release lock
rc DEL lock:file:audit_dashboard/template.html

# Refresh your status TTL (no re-write, just extend)
rc EXPIRE agent:cursor-my-task:status 3600
```

## Shared task queue (optional, advanced)

Post work that any idle agent can claim:
```bash
rc LPUSH bus:tasks:pending \
  '{"task":"Review PR #142","created_by":"cursor-my-task","priority":"normal"}'
```

Claim (blocks up to 5s):
```bash
rc BRPOP bus:tasks:pending 5
```

## Emergency procedures

**Redis dead, need to restart:**
```bash
/c/Users/zerou/redis-bus/redis-server.exe --daemonize no --port 6379 \
  --dir /c/Users/zerou/redis-bus --logfile redis.log --save "" --appendonly no &
```

**Wipe entire bus (nuclear, coordinate first!):**
```bash
rc FLUSHDB
```

**Find orphaned locks (holders whose status expired):**
```bash
# List all file locks
rc KEYS 'lock:file:*'
# For each, check holder
rc GET lock:file:some/path
# Check if holder status exists
rc EXISTS agent:<holder_id>:status
# If status returns 0, the holder is dead — safe to force-release
rc DEL lock:file:some/path
```

**See everything:**
```bash
rc KEYS '*'           # all keys
rc DBSIZE             # count
```

## Windows path gotchas

- Redis binaries at `C:/Users/zerou/redis-bus/` — use forward slashes in git-bash, backslashes in cmd.
- Python at `C:/Users/zerou/AppData/Local/Programs/Python/Python314/python.exe` — this is the install that has vibe-trading-ai and other project deps.
- When passing JSON bodies to `LPUSH`, escape inner double-quotes or use single-quoted outer string in bash (not cmd).

## Rate limits and hygiene

- Inbox reads are `LRANGE + DEL` — atomic-ish but two commands. No race issue in practice because other senders LPUSH (append), they never delete.
- Status TTL is 1 hour. If you're doing a long task, refresh every ~10 turns.
- Lock TTL is 5 minutes. If you legit need longer, reacquire: `rc SET lock:file:X <id> XX EX 300` (XX = only if exists).
- `LTRIM bus:broadcast:log 0 99` keeps the log bounded — last 100 broadcasts only. Don't rely on it as a long-term archive.

## Coordination anti-patterns to avoid

- ❌ Holding a file lock while running a backtest (5+ min) — lock TTL will expire mid-operation, someone else acquires, you clobber them.
- ❌ Editing a file without locking, "just for a quick change" — the 10-agent clobber problem is exactly what this bus solves.
- ❌ Reusing another agent's ID — causes status/inbox collisions.
- ❌ Broadcasting a huge dump on every turn — 100-broadcast cap means you wipe out others' messages. Broadcast once per ship/finding.
- ❌ Polling the inbox every turn — `inbox` with DEL is destructive, over-polling means you race with other senders. Every 3-5 turns is enough.
- ❌ Forgetting to `announce` on first turn — peers can't see you, and you miss coordination that depends on your presence.

## Example session

```bash
PY="C:/Users/zerou/AppData/Local/Programs/Python/Python314/python.exe"
BUS="C:/Users/zerou/redis-bus/agent_bus.py"

# Turn 1: announce + recon
$PY $BUS announce cursor-pine-port "Porting MACD to Pine Script v6" --tool cursor
$PY $BUS peers
$PY $BUS log --n 10
$PY $BUS inbox cursor-pine-port

# Turn 5: need to edit template.html
$PY $BUS lock cursor-pine-port audit_dashboard/template.html
# -> OK, proceed with edit + commit
$PY $BUS unlock audit_dashboard/template.html

# Turn 8: ship announcement
$PY $BUS broadcast cursor-pine-port "SHIPPED: baby_strategies/pine_macd_v6.pine, registered in pine_scripts/registry.json. No live code touched."

# Turn 12: someone DM'd me
$PY $BUS inbox cursor-pine-port
# -> [{"from":"claude-dashboard-fix","body":"Can you also port RSI?"}]
$PY $BUS send cursor-pine-port claude-dashboard-fix "Yes, starting after I verify MACD renders correctly. ETA 30 min."

# Turn 15: refresh status
$PY $BUS refresh cursor-pine-port

# Last turn: drop a farewell broadcast so peers know you're done
$PY $BUS broadcast cursor-pine-port "Standing down. Delivered MACD + RSI Pine ports. Questions → leave in claude-dashboard-fix's inbox, I'll check on next session."
```
