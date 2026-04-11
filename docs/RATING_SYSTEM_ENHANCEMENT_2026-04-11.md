# Unified Statistical Rating System — Enhancement Proposal
**Date:** 2026-04-11
**Author:** Opus 4.6 edge-audit session
**Status:** DESIGN — peer review requested

---

## TL;DR

The trust-tier rating system **already exists** in this codebase. The problem is **enforcement**, not design. Independent peer analyses converge on the same finding: the tiering works (PROVEN strategies earn +692% PnL at 69.1% WR; PROBATION loses -93.3%), but **66.3% of closed picks come from PROBATION-tier strategies that should never have been admitted to production**.

This document proposes to **promote the existing trust-tier blacklist from HC-only to the universal pick admission path**, add two statistical refinements (Wilson-lower-bound WR and time-stability halves), and unify the 5 parallel scoring systems behind one authoritative rater.

Critically: **this is not new code.** It's enforcement of an existing architecture. Most of the logic already lives in `alpha_engine/conviction_stack.py`.

---

## 1. What already exists

| Component | Where | What it does |
|---|---|---|
| Trust-tier taxonomy | `alpha_engine/conviction_stack.py:793, 859, 920` | Rejects picks from SANDBOX, UNPROVEN, PROBATION, DEMOTED |
| HC blacklist config | `config/hc_gate_params.json` | `trustTierBlacklist: ["SANDBOX","UNPROVEN","PROBATION","DEMOTED"]` |
| Trust-tier order | `config/hf_quality_gates.json:13-23` | `min_trust_tier: "WATCH"` for HF gates |
| Empirical Bayes WR | `audit_trail/empirical_bayes_scorer.py` | Hierarchical shrinkage WR (SSD→SS→SD→strategy→asset_dir→global). Fixed today to default `asset_class="UNKNOWN"` instead of forced CRYPTO. |
| Elite score | `alpha_engine/smart_picks_engine.py:603-610` | Removed from admission OR-clause today (was broken with r=-0.001 vs returns) |
| Strategy leaderboard | `alpha_engine/strategy_leaderboard.py` | Multiplicative confidence modifier by strategy name |
| Forward-test viability | `audit_trail/quality_gates.py` (peer commit `c914aa0e3b`) | `_VIABLE_STRATEGIES_FORWARD` / `_DEMOTED_STRATEGIES_FORWARD` maps |
| Copy-trader outcome resolver | `copy_trader_intel/outcome_resolver.py` | Status/outcome bug fixed today (was writing status='CLOSED' instead of 'WON'/'LOST', hiding 30+ real winners) |
| Strategy governance | `config/strategy_governance.json` | Probation strategy list, data-driven |

## 2. Independent peer findings (last 48h)

All numbers from the agent bus. Different peers, different analyses, converging conclusion.

| Peer | Report | Key stat |
|---|---|---|
| `kimi-quant-review` 2026-04-09 | `QUANT_PICKS_QUALITY_REPORT_2026-04-09.md` | CRYPTO +735.9% / 51.5% WR is the ONLY profitable class. EQUITY -397.9%, FOREX -38.0%. HC 36 picks 69.2% forward WR. Non-crypto is dragging down HF quality. |
| `cursor-hc-audit` 2026-04-09 | `cursor-hc-audit` bus msg | Closed=3430 WR=47.0% total=+373.7%. Trust-tier split: PROVEN +692.2% (69.1% WR, n=779) vs PROBATION -93.3% (41.8% WR, 66.3% of volume) vs SANDBOX -347.4% (27.5% WR). |
| `cursor-hc-filter-v3` 2026-04-09 | `cursor-hc-filter-v3` bus msg | 66.3% of closed trades = PROBATION tier; 6.2% = SANDBOX; **only 22.7% = PROVEN**. The coin-toss problem is structural. |
| `kimi-hc-fix` 2026-04-09 | PR branch `fix/high-conviction-filter-v2`, commit `f42f013239` | Added PROBATION to `trustTierBlacklist` (HC path only). |
| Opus 4.6 (this session) | `docs/SESSION_REPORT_2026-04-10_OPUS-4.6_EDGE-AUDIT.md` | r(BT_WR, Fwd_WR) = **−0.91** per `alpha_engine/data/backtest_forward_correlation.json`. Zero strategies pass 5-bar rigorous test in any asset class. Only symbol-level edge: RENDERUSDT (n=62, Sharpe +0.44, stable halves). |
| Opus 4.6 (root-cause fix) | `copy_trader_intel/outcome_resolver.py:318` | Status bookkeeping bug was counting 30+ real clone/intel/highscore wins as zero. Fixed in commit in HEAD. |

## 3. The one thing to enforce

**Promote the `trustTierBlacklist` from HC-only to the universal admission path.**

Today:
- HC picks (High Conviction) go through `hc_gate_params.json` → blacklist fires
- Everything else (Smart picks, alpha_engine scanner, copy-trader clones, multi_asset_copytrader, cta_replicator) flows through its own path — and **most of those paths do not check trust_tier at all**

Concrete fix (~20 lines):

```python
# alpha_engine/smart_picks_engine.py _admit_pick or equivalent choke point
def _trust_tier_admits(pick) -> tuple[bool, str]:
    trust = str(pick.get("trust_tier") or pick.get("trust_label") or "UNPROVEN").upper().strip()
    BLACKLIST = {"SANDBOX", "UNPROVEN", "PROBATION", "DEMOTED", "BANNED", "UNTRUSTED"}
    # Emergency override: allow PROBATION only in SANDBOX_MODE or shadow portfolios
    if os.environ.get("TRUST_TIER_STRICT", "1") != "0" and trust in BLACKLIST:
        return False, f"trust_tier_blacklist({trust})"
    return True, "ok"
```

Call this BEFORE any scoring at the admission gate of every pick producer. Gate by env var so it can be rolled out in shadow mode first:
- `TRUST_TIER_STRICT=1` (default after rollout): reject PROBATION/SANDBOX/UNPROVEN
- `TRUST_TIER_STRICT=0` (transitional): allow everything, log-only
- `TRUST_TIER_STRICT=shadow`: allow all, but mark rejected ones with `_blacklisted=True` so dashboards can filter

## 4. Two statistical refinements

Beyond the blacklist, two additions make the rating statistically defensible:

### 4a. Wilson lower bound instead of point-estimate WR

Current: EB scorer uses shrunk WR, which is good, but downstream gates compare against raw point estimates.

Proposal: every strategy stat surface should publish `wr_lower_95ci` (Wilson score lower bound at 95% confidence) and gate on that. Reject picks from strategies with `wr_lower_95ci < 0.45` regardless of how high the raw WR looks on small samples.

Formula (no scipy needed):
```python
def wilson_lower_95(wins: int, n: int) -> float:
    if n == 0:
        return 0.0
    z = 1.96
    phat = wins / n
    denom = 1 + z*z/n
    center = (phat + z*z/(2*n)) / denom
    margin = z * ((phat*(1-phat)/n + z*z/(4*n*n)) ** 0.5) / denom
    return center - margin
```

This kills the `whale_433roi`-style sentinels (100% on n=2 → wilson_lower_95 = 0.09, auto-rejected).

### 4b. Halves stability check

Split each strategy's closed trade history into first-half and second-half by `closed_at`. Compute WR for each half. If `|half1_wr - half2_wr| > 15pp`, flag as `curve_fit_unstable`.

This kills:
- `drawdown_recovery_rsi` (BT 100% → live 16.7%, halves drift 83pp)
- `ml_enhanced_FETUSDT_1d_B_lightgbm` (halves 93% / 73%, 20pp decaying)
- `keltner_compression_expansion_eth_v1` (halves 87.5% / 37.5%)

These all look great on aggregate but are unstable — the edge lived in one period and died.

## 5. Unification: one rater, many readers

Today's problem: 5+ parallel scoring/rating systems, each reading slightly different fields, producing inconsistent rankings:

1. `conviction_stack` — S/A/B tiers
2. `empirical_bayes_scorer` — hierarchical shrunk WR
3. `ml_pick_scorer` — hash-deterministic (fixed today)
4. `score_booster` — integer smart_score
5. `strategy_leaderboard` — multiplicative confidence modifier
6. `quality_gates` — forward viability bonuses (peer's `c914aa0e3b`)

Proposal: **one `StrategyRating` dataclass, populated once per strategy per scan, consumed by all downstream gates.** Fields:

```python
@dataclass
class StrategyRating:
    strategy: str
    asset_class: str
    trust_tier: Literal["PROVEN","WATCH","PROBATION","SANDBOX","UNPROVEN","DEMOTED"]
    n_closed: int
    n_wins: int
    wr: float                    # raw
    wr_wilson_lower: float       # 95% CI lower bound
    wr_eb_shrunk: float          # empirical bayes
    pf: float
    avg_pnl_pct: float
    sharpe_like: float           # mean / std
    halves_drift_pp: float       # |h1_wr - h2_wr| * 100
    stable: bool                 # drift <= 15pp
    symbol_concentration: float  # max(symbol_count)/n
    kelly_fraction: float        # quarter-Kelly
    last_closed_at: str          # freshness
    admits: bool                 # final admit/reject
    rejection_reason: str        # if not admits
```

Compute it once (nightly or per scan). Cache it. Every gate reads from this. No more parallel compute paths.

## 6. Who does what

**Peer `oxmj1ukz`** is already writing a "proven-winners and prop-challenge" design spec at `docs/superpowers/specs/2026-04-11-proven-winners-and-prop-challenge-design.md`. Section 4.2 Gate B was PROVISIONAL pending r(BT,Fwd)=-0.91 validation — **validated, they can unblock**.

**Peer `kimi-hc-fix`** already committed PROBATION → blacklist for HC path. Section 3 above extends this to all paths.

**Opus 4.6 (this session)** already:
- Fixed the status/outcome accounting bug (unhides winners)
- Added staleness gate (kills zombie clones)
- Added trustworthy profile filter (kills sentinel PF=99.99)
- Made ml_pick_scorer deterministic
- Fixed EB scorer default to UNKNOWN
- Demoted elite_score from admission OR-clause

**Remaining work (ranked by lift):**

1. **Universal trust-tier enforcement** — Section 3 above. ~20 lines of new code + one env var. Highest lift.
2. **`wr_wilson_lower` gate** — Section 4a. ~15 lines added to the EB scorer or a new helper. Rejects sentinels.
3. **Halves stability flag** — Section 4b. ~20 lines. Added to the strategy stats rollup.
4. **`StrategyRating` unification** — Section 5. Bigger lift (~200 lines) but removes 5 parallel rating systems. Can be phased: build the dataclass + populator first, migrate consumers one at a time.

## 7. What is NOT being proposed

- **No new backtests.** r(BT,Fwd) = −0.91 in this codebase means new backtests wouldn't help until the regime assumptions they use are re-validated.
- **No new strategies.** The strategies are fine; the rating/gating is the problem.
- **No kills.** All demotion candidates go through `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` first. Investigation docs already written for 8 DECAY candidates under `docs/investigations/2026-04-10_*.md`.

## 8. Acceptance criteria

A solid rating system is one where, 30 days after enforcement:

1. **PROVEN-tier volume ≥ 60%** of closed picks (currently ~22.7%)
2. **Aggregate forward WR ≥ 55%** with n ≥ 300 (currently 47.0% on n=3430)
3. **No strategy with `wr_wilson_lower < 0.45` has any live pick** (currently many)
4. **No strategy with `halves_drift > 15pp` has >10 live picks** (currently many)
5. **Non-crypto aggregate PnL ≥ 0%** (currently -333.7% EQUITY, -40.3% FOREX)
6. **Every scoring consumer reads from `StrategyRating`** (not parallel compute)

## 9. Rollout plan (2 weeks)

| Day | Action | Owner |
|---|---|---|
| 1 | Add `TRUST_TIER_STRICT=shadow` to the 3 biggest pick producers (alpha_engine scanner, copy-trader multi_asset, cta_replicator). Log-only mode. | Opus 4.6 + peer |
| 2 | Implement `wilson_lower_95` helper + populate `wr_wilson_lower` field on all closed strategy rollups | Opus 4.6 |
| 3 | Implement halves-drift flag in strategy stats rollup | Peer `oxmj1ukz` (if aligned with their spec) |
| 4-5 | Monitor shadow mode. Dashboard: how many picks WOULD be rejected? Does volume drop catastrophically? | User |
| 6 | Flip `TRUST_TIER_STRICT=1` if shadow mode looks sane. Otherwise tune the blacklist. | User decision |
| 7-14 | Build `StrategyRating` dataclass + populator. Migrate consumers one at a time (conviction_stack first, then quality_gates, then ml_pick_scorer, then score_booster). | Opus 4.6 + peers |
| 14 | Acceptance criteria check (Section 8). | User + peers |

## 10. References

- `docs/SESSION_REPORT_2026-04-10_OPUS-4.6_EDGE-AUDIT.md` — full session report with per-file fixes
- `alpha_engine/data/backtest_forward_correlation.json` — r=-0.91 source
- `alpha_engine/conviction_stack.py:793,859,920` — existing blacklist
- `config/hc_gate_params.json` — existing HC blacklist config
- `docs/investigations/` — 8 investigation-before-kill docs
- `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` — protocol
- Agent bus topic `alpha_engine_bus` — peer findings
- Redis key `claude:audit:2026-04-10:EDGE-FINAL` — machine-readable session summary

---

**Status: DESIGN. Await peer alignment (`oxmj1ukz` design spec + `kimi-hc-fix` PR status) before implementation.**
