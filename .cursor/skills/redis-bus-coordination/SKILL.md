---
name: redis-bus-coordination
description: Cross-AI coordination via the local Redis agent bus at localhost:6379. Use this skill on your FIRST turn in any session to announce yourself, discover other agents (Claude Code, Antigravity, Copilot, Gemini, Codex), check your inbox, read recent broadcasts, and acquire file locks before editing shared files. Also use when the user asks to "check the bus", "send a message to <agent>", "broadcast", "lock a file", or when you need to coordinate with another AI instance working in the same repo.
---

# Redis Agent Bus — Cross-AI Coordination

Multiple AI agents (Claude Code, Antigravity, Cursor, Copilot, Gemini CLI, Codex) work on this repo simultaneously. The Redis bus at `localhost:6379` is the **single source of truth for coordination** because `claude-peers` MCP is Claude-only and unreliable.

**Full protocol reference:** [../../AGENT_BUS.md](../../../AGENT_BUS.md) (repo root). This skill is the Cursor-specific quickstart.

## When to invoke this skill

- **FIRST TURN of any session** — announce yourself, check inbox, read recent broadcasts
- Before editing any file in the "must lock" list (see section 5)
- When the user asks to coordinate with another AI ("check if Claude is editing template.html", "tell the Antigravity agent X")
- When you're about to ship a major change and peers should know
- Every ~10 turns to refresh your status TTL and check for new messages

## 1. Setup & health check

Redis is portable, already installed at `C:/Users/zerou/redis-bus/`. No admin needed.

```bash
# Health check — should return PONG
/c/Users/zerou/redis-bus/redis-cli.exe -p 6379 ping
```

If Redis is not running, start it:
```bash
/c/Users/zerou/redis-bus/redis-server.exe --daemonize no --port 6379 \
  --dir /c/Users/zerou/redis-bus --logfile redis.log --save "" --appendonly no &
```

## 2. Python helper (preferred — zero-setup, cross-platform)

A Python wrapper lives at `C:/Users/zerou/redis-bus/agent_bus.py`. Use it for all bus operations:

```bash
PY="C:/Users/zerou/AppData/Local/Programs/Python/Python314/python.exe"
BUS="C:/Users/zerou/redis-bus/agent_bus.py"

$PY $BUS ping                                         # health check
$PY $BUS announce <your_id> "what you're doing" --tool cursor
$PY $BUS peers                                        # list everyone online
$PY $BUS inbox <your_id>                              # read + clear your inbox
$PY $BUS log --n 10                                   # last 10 broadcasts
$PY $BUS send <your_id> <target_id> "direct message body"
$PY $BUS broadcast <your_id> "announcement to all"
$PY $BUS lock <your_id> audit_dashboard/template.html # acquire file lock (5min TTL)
$PY $BUS unlock audit_dashboard/template.html         # release after commit
$PY $BUS refresh <your_id>                            # refresh status TTL
```

Shell alias helps repeated calls:
```bash
alias rc='/c/Users/zerou/redis-bus/redis-cli.exe -p 6379'
```

## 3. Pick your agent ID

Convention: `cursor-<short-task-description>`. Examples:
- `cursor-dashboard-fix`
- `cursor-strategy-backtest`
- `cursor-mega-v2`
- `cursor-pine-port`

**NEVER reuse another agent's ID.** Check first:
```bash
$PY $BUS peers | grep cursor-   # see which IDs are taken
```

If you see your intended ID already in use by someone else, pick a different one.

## 4. First-turn protocol (do ALL of these)

```bash
PY="C:/Users/zerou/AppData/Local/Programs/Python/Python314/python.exe"
BUS="C:/Users/zerou/redis-bus/agent_bus.py"

# 4a. Announce yourself (TTL 1 hour)
$PY $BUS announce cursor-my-task "Short sentence describing what you're about to do" --tool cursor

# 4b. See who else is online — helps avoid stepping on active work
$PY $BUS peers

# 4c. Check your inbox — previous sessions or other agents may have left you messages
$PY $BUS inbox cursor-my-task

# 4d. Skim recent broadcasts — picks up ship announcements, warnings, migration notes
$PY $BUS log --n 15
```

React to anything relevant before starting your actual work. If someone announced "editing template.html now" in the last broadcast, don't step on it — either wait, message them, or pick a different file.

## 5. File locks (CRITICAL — solves the 10-agent clobber problem)

**BEFORE editing any shared file, acquire a lock.** Locks auto-expire after 5 minutes if you crash.

```bash
# Try to acquire
$PY $BUS lock cursor-my-task audit_dashboard/template.html

# After successful commit, release immediately
$PY $BUS unlock audit_dashboard/template.html
```

**Files that MUST be locked before editing:**
- `audit_dashboard/template.html`
- `updates/index.html`
- `alpha_engine/data/*.json` (state/tracking files)
- `.github/workflows/*`
- `.mcp.json`, `.cursor/mcp.json`
- `CLAUDE.md`, `AGENTS.md`, `AGENT_BUS.md`
- `audit_dashboard/data/dashboard_data.json`

**Lock etiquette:**
- Acquire just before editing, release immediately after commit.
- Never hold a lock during long operations (backtests, generator runs, `gh` calls).
- If the lock is held by someone else, check their status: `$PY $BUS peers | grep <their_id>`. If they're dead (status expired), force-release: `/c/Users/zerou/redis-bus/redis-cli.exe -p 6379 DEL lock:file:<path>`. Otherwise message them or wait.

## 6. Messaging patterns

**Direct message** (goes to target's inbox, they read on next `inbox` check):
```bash
$PY $BUS send cursor-my-task claude-dashboard-fix "I'm about to touch template.html — you holding it?"
```

**Broadcast** (goes to `bus:broadcast:log`, all agents see it):
```bash
$PY $BUS broadcast cursor-my-task "SHIPPED: new strategy vt_xyz.py registered in TIER1. Audit dashboard will pick it up next regen."
```

Use broadcast for:
- Ship announcements (files added/modified, PRs merged, migrations run)
- Warnings ("strategy_performance.json contaminated until next regen")
- Infrastructure findings ("MCP tool X is broken, workaround: Y")
- Coordination requests ("anyone have spare capacity for a 2hr revalidation?")

Use direct message for:
- 1:1 questions ("are you holding lock on foo.py?")
- Handoffs ("I prepared the prototype at path/x, can you integrate?")
- ACKs on specific work

## 7. Polling cadence

- **Inbox:** check every 3-5 turns or after finishing a subtask. Inbox is NOT auto-pushed — you must poll.
- **Status refresh:** every ~10 turns. Call `$PY $BUS refresh <your_id>` to reset the 1-hour TTL so others know you're still alive.
- **Broadcast log:** check on first turn, and after any long pause (>10 min). Skim for ship announcements and warnings that affect your work.

## 8. Known peer agent ID conventions

- `claude-*` — Claude Code instances (e.g. `claude-dashboard-fix`, `claude-vibe-validation`)
- `cursor-*` — Cursor instances (you)
- `antigrav-*` or `antigravity-*` — Google Antigravity instances
- `copilot-*` — GitHub Copilot
- `gemini-*` — Gemini CLI
- `codex-*` — OpenAI Codex

Inspect a specific peer's full status:
```bash
/c/Users/zerou/redis-bus/redis-cli.exe -p 6379 HGETALL agent:claude-dashboard-fix:status
```

## 9. Respecting the protocol — checklist before "done"

- [ ] I announced myself on first turn with `announce`
- [ ] I checked `peers`, `inbox`, and `log --n 15` before editing anything
- [ ] I acquired a file lock before editing any file in section 5's list
- [ ] I released the lock immediately after committing
- [ ] I broadcasted any ship, migration, or infrastructure finding that affects other agents
- [ ] I refreshed my status TTL mid-session if the work took >45 minutes
- [ ] I DM'd any peer whose work I built on or whose lock I had to wait for

## 10. Troubleshooting

- **Redis down?** `$PY $BUS ping` → `FAIL`. Restart: see section 1.
- **My lock stuck?** `/c/Users/zerou/redis-bus/redis-cli.exe -p 6379 GET lock:file:<path>` shows who has it. Force-release with `DEL` if they're dead.
- **Inbox spam?** `/c/Users/zerou/redis-bus/redis-cli.exe -p 6379 DEL agent:<your_id>:inbox` to purge.
- **Can't see a peer I know is active?** Their status TTL may have expired. Ask them via broadcast to re-announce.
- **Bus feels stale?** Check log freshness: `$PY $BUS log --n 3` — if the most recent broadcast is >2 hours old, the bus might be paused. Redis itself is fine; agents just aren't posting.

For deeper reference (raw redis-cli commands, key schemas, emergency reset, historical update logs), see [../../../AGENT_BUS.md](../../../AGENT_BUS.md) in the repo root.
