# FindTorontoEvents Antigravity — Project Instructions

## Peer Coordination (MANDATORY)

Multiple Claude Code instances work on this repo simultaneously. You MUST coordinate.

**On your FIRST turn, do ALL of these:**
1. `set_summary("Brief description of your task")` — so others know what you're doing
2. `list_peers(scope="repo")` — see who else is working
3. `check_messages()` — see if anyone sent you something

**Every few turns:** Call `check_messages()` — messages are NOT auto-pushed, you must poll.

**If you receive a message:** Respond immediately via `send_message` before continuing.

## Critical File Rules
- **Edit `audit_dashboard/template.html`**, NOT `index.html` — index.html is auto-generated
- **Never push without pulling first** — `git stash && git pull --rebase origin main && git stash pop`
- **Never overwrite `updates/index.html`** — read the full file before any edits
- **Never run dashboard generators locally** — they overwrite live HTML files. Use `py_compile` only.

## API Failover Rule (ALWAYS)
Never use a single Binance API endpoint. Always use 3+ fallback chain:
Binance mirrors (api, api1, api2, api3) → CoinGecko → KuCoin → CryptoCompare

## Key Commands
- **Strategy demotion:** Do not expand `BLOCKED_SOURCE_SYSTEMS` without **`docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md`** and **`docs/MUTATION_THREE_AXIS_PROTOCOL.md`** (export closed CSV → `python tools/mutation_analysis.py`). See `TESTING_PROTOCOL.MD` §7.
- **TradingView MCP / paper picks:** `docs/TRADINGVIEW_MCP_GUIDE.md` (tools, CDP, CLI). Mandatory TP/SL and account flows: `.claude/skills/tv-paper-trade/SKILL.md`.
- **Windows:** Never `python /tmp/check_active_picks.py` — use `python alpha_engine/check_active_picks.py` from repo root, or run `tools/install_check_active_picks_shim.ps1` once if a tool hardcodes `/tmp/`.
- `py_compile` for syntax checks (never run generators locally)
- `gh run list --branch main` to check GitHub Actions status
- `gh run rerun --failed <id>` to rerun failed jobs
