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
- **After merging any sports-PR to main, run `tools/deploy_sports_files.sh`** before declaring done. 50webs has no shell — files don't reach production until somebody FTP-uploads them. The script diffs git HEAD against prod, uploads only the changes, and runs smoke tests pre+post. **Two production outages this session came from skipping this step** (PR #399 squash → conflict markers; PR #415 merge → missing require_once). The hourly `sports-smoke-and-e2e.yml` deploy-guard catches drift after the fact, but the helper is the proactive gate.

## API Failover Rule (ALWAYS)
Never use a single Binance API endpoint. Always use 3+ fallback chain:
Binance mirrors (api, api1, api2, api3) → CoinGecko → KuCoin → CryptoCompare

## Wire-Up Rule (integration modules)

**New integration modules must include at least one caller in the production pick-generation or scoring path — or be explicitly labeled opt-in with a wiring plan.**

Applies to:
- `alpha_engine/*_integration.py`
- `alpha_engine/*_agent.py`, `alpha_engine/fingpt_*.py`, adapters for external libs
- `tools/*_bridge.py`, `tools/*_integration.py`
- Any new file importing `mlfinlab`, `skfolio`, `skforecast`, `flaml`, `pyod`, `interpret`, `feature_engine`, `imbalanced`, `vectorbt`, `bt`, `finrl`, `fingpt`, or similar hedge-fund library

Before opening a PR, you must be able to answer yes to at least ONE of these:
1. **Wired**: `grep -rln "from alpha_engine\.<new_module>\|import <new_module>" audit_trail/ alpha_engine/ tools/` returns at least one file in the production pick/score path (`calculate_smart_score`, `passes_active_gate`, `passes_smart_gate`, `score_pick`, `smart_picks_engine`, `production_scanner`, `dashboard_generator`).
2. **Opt-in sidecar**: PR title/body explicitly says "opt-in" or "sidecar", the module does not change production behavior, AND the PR body contains a `## Wiring Plan` section naming the target caller file + function + expected PR/date for the wire-up.

Breadth-only PRs ("module importable + tests pass, no callers") are closed with a pointer to the wiring plan. Reference: `reports/HEDGE_LIBS_LEVERAGE_AUDIT_2026_04_22.md` (measured 20/21 orphan rate that triggered this rule).

Rationale: breadth-over-depth contributions — where peers claim "integration complete" because a module imports + tests pass — created a 20/21 orphan rate on the hedge-fund library integrations built 2026-04-21/22. None were improving live picks quality because none had production callers. This rule forces the last mile.

## Key Commands
- **Strategy demotion:** Do not expand `BLOCKED_SOURCE_SYSTEMS` without **`docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md`** and **`docs/MUTATION_THREE_AXIS_PROTOCOL.md`** (export closed CSV → `python tools/mutation_analysis.py`). See `TESTING_PROTOCOL.MD` §7.
- **TradingView MCP / paper picks:** `docs/TRADINGVIEW_MCP_GUIDE.md` (tools, CDP, CLI). Mandatory TP/SL and account flows: `.claude/skills/tv-paper-trade/SKILL.md`.
- **Windows:** Never `python /tmp/check_active_picks.py` — use `python alpha_engine/check_active_picks.py` from repo root, or run `tools/install_check_active_picks_shim.ps1` once if a tool hardcodes `/tmp/`.
- `py_compile` for syntax checks (never run generators locally)
- `gh run list --branch main` to check GitHub Actions status
- `gh run rerun --failed <id>` to rerun failed jobs
