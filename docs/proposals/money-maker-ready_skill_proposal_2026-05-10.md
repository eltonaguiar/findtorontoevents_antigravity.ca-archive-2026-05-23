---
name: money-maker-ready
description: PROPOSAL — Audit findtorontoevents.ca/audit + /audit/hyrotrader + ejaguiar1_stocks + ejaguiar1_backtests for production-grade real-money readiness. Per-asset-class statistical-edge hunt with cross-source correlation, external-data integration suggestions, dashboard UI/filter audit, and ranked Best-Possible-Action recommendations. Aliases - mmready, money-maker, edge-hunt, real-money-audit, edge-by-class
status: PROPOSAL — not yet shipped to .claude/skills/
---

# Money-Maker-Ready Audit Skill — Proposal

**Author:** Windows-side Claude Code, 2026-05-10
**Status:** PROPOSAL — review + iterate before shipping to `.claude/skills/money-maker-ready/SKILL.md`
**Why:** Project owner wants `/audit` ready for real-money use ("hedge-fund level picks per asset class, people spend their REAL money"). Current verdict: NO class ready, 6 systems are Tier-2 candidates. Need a repeatable skill that turns this 1-shot investigation into a re-runnable, evolving evaluation.

## Trigger phrases

User invokes via:
- `/money-maker-ready`
- "is /audit ready for real money?"
- "find edge per asset class"
- "money maker audit"
- "edge hunt"
- "what's our best statistical edge?"
- "should we go live with X asset class?"

## Hard rule (enforced throughout the skill)

**Every performance claim must be labeled `(asset_class | n | timeframe)`.** Reject any claim missing any of these. Cite source path + line number from actual data files (`audit_dashboard/data/dashboard_data.json::path.to.field`).

## Inputs (the skill reads, never invents)

| Source | What | Status to verify |
|---|---|---|
| `audit_dashboard/data/dashboard_data.json` | Canonical post-resolver-v2 dashboard data, 18.8MB, hourly auto-refreshed | `::generated_at` not stale (>2h = stale) |
| `docs/PERFORMANCE_CHARTER.md` | Tier 1/2/3 thresholds, KPI definitions | v1.0 2026-04-28 = canonical |
| `TESTING_PROTOCOL.MD` | Layered test stack L0-L9, rehab pipeline | audit dated 2026-04-04 — re-check |
| `docs/MUTATION_THREE_AXIS_PROTOCOL.md` | Symbol/direction/timeframe split before kill | required reading before BLOCKED edits |
| `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` | Investigation ladder | required reading before BLOCKED edits |
| `audit_trail/quality_gates.py::BLOCKED_ASSET_STRATEGY_PAIRS` | Current per-class strategy blocks | live |
| `alpha_engine/config.py::BLACKLISTED_STRATEGIES` | Per-strategy blocks at pick-intake | live |
| `audit_dashboard/template.html` | Real dashboard HTML — UI/filter buttons | DO NOT edit `audit_dashboard/index.html` (auto-generated) |
| `audit_dashboard/template.html` (hyrotrader section) | hyrotrader-specific tabs/filters | locate `hyrotrader` mentions |
| `mysql.50webs.com::ejaguiar1_stocks` | Live primary DB | needs `DB_STOCKS_PASSWORD` from `live-monitor/api/.env` |
| `mysql.50webs.com::ejaguiar1_backtests` | Backtest history DB | needs `DB_BACKTESTS_PASSWORD` |
| `audit_dashboard/data/dashboard_data.json::walkforward.by_class` | Walk-forward OOS per class | freshness check |
| `audit_dashboard/data/dashboard_data.json::fwd_vs_bt_divergence.rows` | Backtest-overfit detector | live |
| `audit_dashboard/data/dashboard_data.json::hf_stats` | Sharpe/MDD/Calmar per class | check freshness — was 2.5wk stale on first inspection |

## Output structure (deterministic)

The skill produces ONE markdown file at `reports/money_maker_ready_<UTC>.md` with these sections in this order:

```
# Money-Maker-Ready Audit — <UTC>

## 0. Freshness preflight
[fail-fast if dashboard_data.json::generated_at older than 2h]

## 1. Per-class baseline (verdict-grade)
[asset_class_health table; tier vs charter]

## 2. Walk-forward verification (per class, OOS)
[walkforward.by_class table; consistency, decay, oos_sharpe]

## 3. Cumulative-since-inception system winners (Tier-2-MDD-verified)
[systems where PF>=1.5, WR>=50, MDD<=20, n>=100; per (asset_class | n | timeframe)]

## 4. System draggers (negative PnL contribution)
[bottom 10 systems by pnl_pct; flag PF<0.5 OR -100 PnL% as kill candidates]

## 5. Backtest-overfit detector flags
[fwd_vs_bt_divergence.rows; group by system family; recommend surgical quarantine]

## 6. Drift state
[hf_stats::concept_drift; auto-pause-recommend if D > 0.10]

## 7. UI/Filter audit
[Smart Picks tab vs filter behavior; High-Conviction button audit]

## 8. External data integrations to consider for more edge
[ranked list with expected-impact estimate]

## 9. Top statistical edges per asset class
[per (CRYPTO/EQUITY/COMMODITY/ETF/FOREX/BOND): symbol+strategy+source combos that meet stat-sig + Tier-2 thresholds]

## 10. Best-Possible-Action ranked recommendations
[priority P0-P5 with expected impact, effort, risk]

## 11. Verifiable claims log
[reproducible commands + git SHAs]
```

## Step-by-step skill workflow

### Step 1 — Freshness preflight (FAIL-FAST)

```bash
python -c "
import json, time
from pathlib import Path
from datetime import datetime, timezone
p = Path('audit_dashboard/data/dashboard_data.json')
d = json.loads(p.read_text(encoding='utf-8'))
gen = datetime.fromisoformat(d['generated_at'].replace('Z','+00:00').rstrip('Z'))
age_h = (datetime.now(timezone.utc) - gen).total_seconds()/3600
if age_h > 2:
    print(f'STALE: {age_h:.1f}h old; aborting per Money-Maker-Ready protocol')
    exit(1)
print(f'OK: dashboard_data.json {age_h:.1f}h old')
"
```

If stale: surface to user, ask whether to proceed anyway or wait for next refresh cycle (every hour via `chore(audit-dashboard): refresh payload [skip ci]` cron).

### Step 2 — Per-class baseline

Read `dashboard_data.json::performance.asset_class_health`. For each class produce:

| Class | n | WR | PF | MDD (if available) | sample_tier | Tier vs charter |
|---|---|---|---|---|---|---|

Tier mapping (per `docs/PERFORMANCE_CHARTER.md`):
- Tier 1: PF≥2.0, WR≥55%, MDD≤10%, n≥200
- Tier 2: PF≥1.5, WR≥50%, MDD≤20%, n≥100
- Tier 3: PF≥1.2, WR≥45%, MDD≤25%, n≥100
- Below: <1.2 PF OR <45% WR OR >25% MDD OR n<100

### Step 3 — Walk-forward verification

Read `dashboard_data.json::walkforward.by_class` AND `walkforward.generated_at`. Per-class table: folds, oos_wr, oos_wr_std, oos_sharpe, decay, consistency, worst-best WR. Flag classes missing from `by_class` (currently COMMODITY + BOND).

Verify: positive decay = strategy improves OOS (good); negative decay = backtest overfit. Consistency <80% = unstable.

### Step 4 — Cumulative system winners

Filter `dashboard_data.json::systems` for systems where:
- `profit_factor >= 1.5`
- `win_rate >= 50`
- `max_drawdown <= 20`
- `closed_picks >= 100`

Output table with columns: name | asset_classes (multi) | closed_picks | win_rate | profit_factor | max_drawdown | last_signal | live_status (active/monitoring/dead).

Mark as DEAD any system where `last_signal_at` > 30 days ago — flag for INACTIVE list.

### Step 5 — System draggers

Filter for systems where `total_pnl_pct < -50` OR `profit_factor < 0.5`. Output table sorted by most negative PnL. Recommend per `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` — investigation gate before BLOCK.

### Step 6 — Backtest-overfit detector

Read `dashboard_data.json::fwd_vs_bt_divergence.rows`. Group by `system` field. For each system family with ≥3 flagged strategies, recommend SURGICAL quarantine (per-strategy add to `BLOCKED_ASSET_STRATEGY_PAIRS`), NOT system-wide block. Reference: `reports/baby_strats_overfit_quarantine_proposal_2026_05_10.md` as template.

### Step 7 — Drift state

Read `dashboard_data.json::hf_stats.concept_drift`. If `drift_alert: True`:
- Surface KS_D + critical
- Compute `D / critical` ratio (>5 = severe)
- Recommend auto-pause sizing if D > 0.10

Standard hedge-fund response: pause new sizing, investigate distribution shift cause, re-train or re-validate before resume.

### Step 8 — UI / Filter audit

Read `audit_dashboard/template.html`. Locate:
- "Smart Picks" tab → grep `id="tab-smart"` or similar
- "High-Conviction" button → grep `data-filter="high_conviction"` or similar
- Filter chips: "All", "Today", "Active", per-asset-class chips

For each, verify:
1. Does the JavaScript filter logic match the user-facing label?
2. Does the filter exclude based on actual `dashboard_data.json` field, or hardcoded?
3. Is "High-Conviction" defined consistently with `confidence_recalibrator` if present (memory: confidence may be inverted across all classes)?

Output: list of UI/filter mismatches between label and code behavior.

### Step 9 — External data integrations to consider

Curated list. The skill should evaluate each against current gaps:

| Library / data source | Asset class fit | Expected impact | Integration effort | Current gap |
|---|---|---|---|---|
| **VectorBT** (polakowo) | Crypto + HFT | 50-100x faster vectorized backtests | Low-Med | Slow backtest iteration |
| **Riskfolio-Lib** (dcajasn) | All (esp. Hyro/Prop) | CVaR/HRP risk budgeting | Low | Risk-cap audit gap (per Phase 8 baseline doc) |
| **pandas-ta** (twopirllc) | All | 130+ indicators | Very Low | Manual indicator code in alpha_engine |
| **Freqtrade** (freqtrade) | Crypto live | Hyperopt + live execution | Med | Live exec layer |
| **FinRL** (AI4Finance) | Crypto adaptive | RL regime switching | High | Regime adaptation |
| **QuantStats** (ranaroussi) | Reporting | Pro perf reports | Very Low | Audit report polish |
| **PyPortfolioOpt** (robertmartin8) | Stocks | Black-Litterman, HRP | Low | Multi-asset portfolio opt |
| **CoinGecko Pro API** | Crypto | Mirror exchange data + on-chain | Low | Already in failover chain per CLAUDE.md |
| **Polymarket API** | Cross-asset sentiment | Real-money prediction-market signal | Med | Already wired (`prediction_market_consensus.py`) |
| **Kalshi API** | Cross-asset (US-regulated) | Pairwise consensus with Polymarket | Med | Sidecar: `pm_consensus_overlay.py` (peer work) |
| **FRED data (St. Louis Fed)** | Macro | Yield curves, VIX, DXY | Low | `fred_data_fetcher.py` exists, need `FRED_API_KEY` secret |
| **Glassnode / Coinglass** | On-chain | Whale flows, funding rates | Med | Some integration; widen |

### Step 10 — Top statistical edges per asset class

For each class with sufficient data (n≥100), output the TOP-N (N=5) `(symbol, strategy, source_system)` triples where:
- `n >= 8` (per existing TESTING_PROTOCOL Layer 2.5 stat-sig gate)
- `WR >= 52%` (above coin-flip threshold)
- `PF >= 1.5` (Tier 2 PF floor)

If DB credentials available, run live SQL (3 queries from `reports/PRODUCTION_READINESS_SWARM_VERDICT_2026-05-09.md`). Otherwise pull from `dashboard_data.json::cross_strategy_permutations` or `cross_system_permutations`.

Output template per class:
```
### CRYPTO top 5 edges
| Rank | (symbol | strategy | source_system) | n | WR % | PF | Avg PnL % | timeframe |
```

### Step 11 — Best-Possible-Action ranked recommendations

Final output: P0-P5 ranked list with format:

```
| Priority | Action | Asset class impact | Effort (hr) | Risk | Reversibility | Expected lift |
```

Standard P0-P5 starter kit (refined per current state):
- P0: Quarantine confirmed draggers (kimi_signal_tracking, baby_strats:crypto_soc_*)
- P0: Verify multi_asset_cot PF 19.19 via DB query (data integrity)
- P1: Drift auto-pause logic (KS D > 0.10)
- P1: Mark dead systems INACTIVE (e.g. ml_crypto_pred_v12, last_signal >30d)
- P2: Add walk-forward for COMMODITY + BOND (currently absent from by_class)
- P2: Scale ETF emitter to n≥200 (best OOS per walk-forward)
- P3: Integrate Riskfolio-Lib for risk-cap layer
- P3: UI/filter consistency fixes
- P4: External data wires (FRED, Kalshi)
- P5: Pilot paper-trade real-time variance test

## Output destination + persistence

```bash
TS=$(date -u +%Y%m%dT%H%M%SZ)
OUT="reports/money_maker_ready_${TS}.md"
# write report
# git add + commit (DON'T auto-push — let user decide)
git add "$OUT"
git commit -m "audit(money-maker-ready): per-class edge audit ${TS}"
```

## Hard constraints (refuse if violated)

- ❌ NEVER run `audit_trail/dashboard_generator.py` locally (overwrites live HTML per CLAUDE.md)
- ❌ NEVER edit `audit_dashboard/index.html` (auto-generated)
- ❌ NEVER auto-add to `BLOCKED_ASSET_STRATEGY_PAIRS` or `BLACKLISTED_STRATEGIES` without explicit user approval
- ❌ NEVER claim performance numbers without `(asset_class | n | timeframe)` triple
- ❌ NEVER trust per-engine swarm-fabricated file contents — verify with grep/ls before acting
- ❌ NEVER hardcode credentials in committed code (use `live-monitor/api/.env` or env vars)

## Cross-skill integration

This skill consumes outputs from:
- `check-gh-actions` (verify CI pipeline health before trusting auto-refresh)
- `homepage-perf-audit` (sister skill for the consumer-facing homepage)

This skill produces inputs for:
- `swarm-second-opinion` (multi-engine review of the audit findings)
- `swarm-pr-review` (when audit recommends a code change)

## Companion subagents

When the skill needs deep investigation:
- Spawn `cavecrew-investigator` to locate specific code paths (e.g. "where is `passes_smart_gate` called?")
- Spawn `pr-reviewer` if recommending a PR-level change
- Spawn 4-5 engine swarm via `swarm-run.py` for second opinion on Best-Possible-Action ranking

## Failure modes the skill must handle

| Mode | Detection | Response |
|---|---|---|
| Dashboard data >2h stale | freshness preflight | abort, surface, ask wait/proceed |
| MySQL unreachable | timeout on DB query | fall back to `dashboard_data.json` aggregates + flag |
| Walkforward absent for class | empty `by_class[CLASS]` | mark "UNVERIFIED — walk-forward missing" not "WORKING" |
| Drift alert TRUE | `concept_drift.drift_alert` | emit P1 recommendation, do NOT proceed to "ready for real money" verdict |
| Hermes peer in shared `.git` | files appear modified mid-run | snapshot working tree before/after, never auto-commit peer changes |

## Versioning

Skill version 0.1 (proposal). After first real run, capture lessons learned + refine to v0.2. Track at `docs/proposals/money-maker-ready_skill_proposal_2026-05-10.md` until shipped to `.claude/skills/money-maker-ready/SKILL.md`.

## Acceptance criteria for shipping (v1.0)

1. Skill runs end-to-end in <5 min on cold cache
2. Output report has all 11 sections populated
3. ≥1 fabrication-flag triggered (proves verifier works)
4. Best-Possible-Action P0 list survives 4-engine swarm review
5. UI/filter audit catches at least 1 mismatch (proves it's not just a checklist)

## Open design questions (decide before shipping)

1. Should the skill ALSO write live updates to `findtorontoevents.ca/audit` if recommendations are approved? Probably not — separation of audit vs execution.
2. Should this skill auto-trigger on CRON (e.g. weekly) or only on user invoke? Recommend invoke-only at first.
3. How to handle the hyrotrader vs main-/audit split? Hyrotrader is `findtorontoevents.ca/audit/hyrotrader` — likely separate JSON data file. Need to grep `template.html` for hyrotrader-specific data field references.
4. Should we add an "EXTERNAL DATA INTEGRATIONS" tab to the dashboard itself? Out of scope for the skill but worth a separate proposal.

## Appendix: Reference data sources verified during proposal authoring

| Source | Path | Status |
|---|---|---|
| Verdict-grade per-class | `audit_dashboard/data/dashboard_data.json::performance.asset_class_health` | ✓ live |
| Walk-forward by class | `audit_dashboard/data/dashboard_data.json::walkforward.by_class` | ✓ generated_at within 2h |
| Backtest-overfit | `audit_dashboard/data/dashboard_data.json::fwd_vs_bt_divergence.rows` | ✓ 12 strategies flagged |
| HF metrics (drift) | `audit_dashboard/data/dashboard_data.json::hf_stats` | ⚠ generated_at 2.5wk stale (per session investigation) |
| System list | `audit_dashboard/data/dashboard_data.json::systems` | ✓ 131 systems |
| Tier thresholds | `docs/PERFORMANCE_CHARTER.md` v1.0 | ✓ canonical 2026-04-28 |
| BLOCKED list | `audit_trail/quality_gates.py:1499 BLOCKED_ASSET_STRATEGY_PAIRS` | ✓ live |
| Blacklist | `alpha_engine/config.py BLACKLISTED_STRATEGIES` | ✓ live (12 entries post-Hermes Tier 3) |
| Live dashboard HTML | `audit_dashboard/template.html` | ✓ 1.2MB real |

---

**Next step:** review this proposal + iterate. When approved, ship to `.claude/skills/money-maker-ready/SKILL.md` and run end-to-end on current state to produce v1 baseline report at `reports/money_maker_ready_<UTC>.md`.
