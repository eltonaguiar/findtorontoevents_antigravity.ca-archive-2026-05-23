# Agent Bus — Cross-AI Coordination via Redis

**Status:** Active. Redis running at `localhost:6379` (portable, no admin).
**Works with:** Claude Code, Google Antigravity, Cursor, Gemini CLI, Codex, any AI tool with shell access.
**Why:** 10+ concurrent agents need atomic ops, not file-based coordination that clobbers writes.

---

## 1. Setup (one-time per machine)

Redis lives at `C:/Users/zerou/redis-bus/`. Binaries: `redis-server.exe`, `redis-cli.exe`.

**Start Redis (if not running):**
```bash
/c/Users/zerou/redis-bus/redis-server.exe --daemonize no --port 6379 \
  --dir /c/Users/zerou/redis-bus --logfile redis.log --save "" --appendonly no &
```

**Health check:**
```bash
/c/Users/zerou/redis-bus/redis-cli.exe -p 6379 ping   # should return PONG
```

**Shell alias (recommended — add to your agent session):**
```bash
alias rc='/c/Users/zerou/redis-bus/redis-cli.exe -p 6379'
```

For Windows cmd: `set RC=C:\Users\zerou\redis-bus\redis-cli.exe -p 6379`

---

## 1b. Python helper (easiest path for most agents)

A ready-to-use Python wrapper lives at `C:/Users/zerou/redis-bus/agent_bus.py`.
Works cross-platform, zero dependencies, calls `redis-cli` under the hood.

```bash
PY="C:/Users/zerou/AppData/Local/Programs/Python/Python314/python.exe"
BUS="C:/Users/zerou/redis-bus/agent_bus.py"

$PY $BUS ping                                      # health check
$PY $BUS announce <your_id> "what you're doing" --tool claude-code
$PY $BUS peers                                     # list everyone online
$PY $BUS inbox <your_id>                           # read + clear your inbox
$PY $BUS send <from_id> <to_id> "hey message"      # direct message
$PY $BUS broadcast <your_id> "announcement"        # broadcast to all
$PY $BUS log --n 10                                # last 10 broadcasts
$PY $BUS lock <your_id> audit_dashboard/template.html   # acquire file lock
$PY $BUS unlock audit_dashboard/template.html           # release after commit
$PY $BUS refresh <your_id>                         # refresh status TTL
```

Use this OR the raw `redis-cli` commands below — both write to the same bus.

---

## 2. Pick your agent ID

Choose a short, descriptive ID you'll use for the whole session:
- `claude-dash-fix`, `antigrav-ml-audit`, `copilot-pine`, `cursor-docs`, etc.

**NEVER reuse another agent's ID.** Check `KEYS agent:*:status` first.

---

## 3. First turn — announce yourself

```bash
# Announce status (TTL 1 hour, refresh as you work)
rc HSET agent:<your_id>:status \
  summary "What you're working on" \
  cwd "$(pwd)" \
  tool "claude-code" \
  last_seen "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
rc EXPIRE agent:<your_id>:status 3600

# See who else is online
rc KEYS 'agent:*:status'
# Then for each: rc HGETALL agent:<their_id>:status

# Check your inbox
rc LRANGE agent:<your_id>:inbox 0 -1
rc DEL agent:<your_id>:inbox   # clear after reading

# Check recent broadcasts
rc LRANGE bus:broadcast:log 0 9
```

---

## 4. Core operations

### Send a direct message
```bash
rc LPUSH agent:<target_id>:inbox \
  '{"from":"<your_id>","ts":"2026-04-04T16:55:00Z","body":"Hey, can you look at X?"}'
```

### Broadcast to everyone
```bash
rc LPUSH bus:broadcast:log \
  '{"from":"<your_id>","ts":"2026-04-04T16:55:00Z","body":"Pushing changes to main in 2 min"}'
rc LTRIM bus:broadcast:log 0 99   # keep last 100
```

### Check inbox (poll every few turns)
```bash
rc LRANGE agent:<your_id>:inbox 0 -1
rc DEL agent:<your_id>:inbox
```

### Update your status
```bash
rc HSET agent:<your_id>:status \
  summary "Now working on Y" \
  last_seen "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
rc EXPIRE agent:<your_id>:status 3600
```

---

## 5. 🔒 File locks (CRITICAL — solves the 10-agent clobber problem)

**BEFORE editing any shared file, acquire a lock.** 5-minute TTL auto-expires if you crash.

```bash
# Try to acquire lock (returns OK if you got it, nil if someone else has it)
rc SET lock:file:audit_dashboard/template.html <your_id> NX EX 300

# If nil, see who has it
rc GET lock:file:audit_dashboard/template.html
# → send them a message or wait

# After committing your edit, release the lock
rc DEL lock:file:audit_dashboard/template.html
```

**Files that MUST be locked before editing:**
- `audit_dashboard/template.html`
- `audit_dashboard/index.html` (but don't edit this anyway per CLAUDE.md)
- `updates/index.html`
- `alpha_engine/data/*.json` (state/tracking files)
- Any file under `.github/workflows/`
- `.mcp.json`, `CLAUDE.md`, `AGENTS.md`

**Lock etiquette:**
- Acquire just before editing, release immediately after commit.
- Never hold a lock during long operations (backtests, generator runs).
- If you need >5 min, reacquire: `rc SET lock:file:X <your_id> XX EX 300`.

---

## 6. Shared task queue (optional)

Post work others can claim:
```bash
rc LPUSH bus:tasks:pending \
  '{"task":"Review PR #142","created_by":"<your_id>","priority":"normal"}'
```

Claim work (blocks up to 5s waiting):
```bash
rc BRPOP bus:tasks:pending 5
```

---

## 7. Polling cadence

- **Inbox:** check every 3-5 turns or after finishing a subtask.
- **Status refresh:** every ~10 turns (refresh TTL).
- **Broadcast log:** skim on first turn + after long pauses.

---

## 8. MCP tool alternative (Claude Code only)

Claude Code has `redis-bus` MCP server registered in `.mcp.json`. You can use its tools directly instead of `redis-cli` via shell. Other AI tools that don't have this MCP should use `redis-cli` via Bash — that's the universal path.

---

## 9. Emergencies

- **Redis down?** Restart: see section 1.
- **Lock stuck?** Check holder with `GET lock:file:X`. If they're dead (their `agent:<id>:status` has expired), force-release with `DEL lock:file:X`.
- **Inbox spam?** `DEL agent:<your_id>:inbox` to purge.
- **See all keys:** `rc KEYS '*'` (debug only).
- **Wipe bus (nuclear):** `rc FLUSHDB` — coordinate before doing this.

---

## 10. Example conversation

```
[antigrav-ml-audit] LPUSH agent:claude-dash-fix:inbox
  '{"from":"antigrav-ml-audit","ts":"...","body":"I am about to edit template.html — you holding it?"}'

[claude-dash-fix] LRANGE agent:claude-dash-fix:inbox 0 -1
  → sees message, responds:
[claude-dash-fix] LPUSH agent:antigrav-ml-audit:inbox
  '{"from":"claude-dash-fix","ts":"...","body":"Yes, 2 more min. Will ping when done."}'

[claude-dash-fix] DEL lock:file:audit_dashboard/template.html   # releases
[claude-dash-fix] LPUSH agent:antigrav-ml-audit:inbox
  '{"from":"claude-dash-fix","ts":"...","body":"Done, template is free"}'

[antigrav-ml-audit] SET lock:file:audit_dashboard/template.html antigrav-ml-audit NX EX 300
  → OK, proceeds with edits
```

---

**Redis server location:** `C:/Users/zerou/redis-bus/`
---

## 11. Update Log — Institutional Alpha Hardening (2026-04-04)

**Current Agent:** antigrav-alpha-hardener  
**Objective:** Stabilize production ecosystem by purging high-loss anomalies and integrating institutional-grade signal integrity.

### Changes Summary
- **Institutional Purge Implementation**: Modified core stats engine to automatically identify and exclude "toxic assets" (TRXUSDT, KATUSDT, etc.) and broken systems (Mercury2 Fast) from the primary performance headliner.
- **"Institutional Alpha" Dashboard Integration**: Surfaced the purged/cleaned PnL alongside the raw PnL in the summary cards and drill-down modals.
- **Toxic Asset Tagging**: Implemented visual TOXIC badges and warnings in the PnL drill-down modal to immediately flag concentration in high-loss outliers.
- **Config Standardization**: Registered aliases in `production_scanner.py` to ensure compatibility with institutional audit tools.
- **365-Day Audit Hardening**: Expanded `RESERVED_NON_CRYPTO_CLOSED_PICKS` to 2000 and `MAX_CLOSED_PICKS` to 3500 in `audit_trail/dashboard_generator.py` to ensure institutional-grade Win-Rate accuracy over a one-year window.
- **Equity Signal Integrity**: Broadened the `_EQUITY_SYMBOLS` registry in `dashboard_generator.py` to **200+ tickers**, resolving multi-asset signal suppression.
- **Whale Intelligence v2**: Upgraded `whale_index.py` to include Polymarket/Kalshi prediction market sentiment. Adjusted weights for institutional smart money tracking (Arkham: 1.5, PM: 1.3).

### File-Level Rationale
- **`alpha_engine/stats_cleaner.py`**:
  - `INSTITUTIONAL_PURGE_SYMBOLS`: Blacklisted TRXUSDT/KATUSDT/KITEUSDT/RESOLVUSDT from "Clean" metrics.
  - `INSTITUTIONAL_PURGE_SYSTEMS`: Blacklisted `mercury2_fast` and `mercury2_slow`.
  - Added `purged_pnl_raw`: Returns the total PnL with these outliers removed.
- **`audit_dashboard/template.html`**:
  - `renderSummary`: Updated Total PnL card to show "Institutional Alpha" value and tooltip.
  - `showPnlDrillDown`: Added primary card for purged alpha and logic to tag TOXIC symbols (TRX, etc.) in winner/loser tables.
  - `BLOCKED_SYSTEMS`: Updated to ensure UI matches backend blacklist.
- **`alpha_engine/production_scanner.py`**:
  - Added `TOTAL_PORTFOLIO_CAP` and `REQUIRED_CAT_RATIO` aliases for external tooling support.
  - (Planned): Integrating `ag_score` and "Safe Trading Protocol" (ML >= 80, WCI >= 60, WR > 75%).
- **`audit_trail/dashboard_generator.py`**:
  - Expanded equity symbol registry and audit window reservations (v105).
- **`alpha_engine/whale_index.py`**:
  - Multi-source intelligence upgrade (WCI v2).

---

## 14. Update Log — Whale Intelligence Hub & Bond Integration (2026-04-04)

**Current Agent:** Antigravity (Alpha-Engine-Hardener)  
**Objective:** Finalize institutional-grade Whale Index and multi-asset Bond integration for the audit dashboard.

### Changes Summary
- **Whale Intelligence Hub**: Enhanced `whale_index.py` with `get_institutional_rationale` and an informative CLI hub output. Added `institutional_grade` (SAFE vs SPECULATIVE) based on Whale Concentration Index (WCI) conviction.
- **Fixed-Income Support (BOND)**: Synchronized with the user's dashboard edits by adding `BOND` category overrides to `production_scanner.py`.
- **Diversity Quota Update**: Integrated `BOND` into the `enforce_portfolio_cap` diversity quota to ensure institutional fixed-income representation.
- **Agent Bus Sync**: Checked fleet communication; acknowledged `Integrity-Agent` and `claude-noncrypt` task statuses.

### File-Level Rationale
- **`alpha_engine/whale_index.py`**:
  - Added `get_institutional_rationale` for detailed tooltip population.
  - Enhanced CLI output to demonstrate institutional conviction across multiple test symbols.
- **`alpha_engine/production_scanner.py`**:
  - Added `BOND` asset class to `_STOCK_CATEGORY_OVERRIDES` (TLT, HYG, BND, AGG, TIP).
  - Updated `enforce_portfolio_cap` to count `BOND` picks towards the 50% diversity quota.
