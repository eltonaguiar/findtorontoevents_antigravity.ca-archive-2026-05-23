# Synthesis: 6 parallel what-if analyses on `/audit` picks — 2026-04-23

Six different agents (Cursor, Google Antigravity, Claude Code, Roo Code/Deepseek, GitHub Copilot, MiniMax M2.7 via Freebuff, Grok Code Fast via Kilo — counting 6 + my own) produced parallel analyses answering "if we had traded yesterday's `/audit` picks, which AC wins, and what's the IDEAL filter — especially for BOND/ETF currently marked no-validated-edge."

This synthesis ranks each agent's contribution by axis, calls out factual errors, and recommends the merge order.

---

## 1. Axis map — who answered what

| Agent | Primary axis | Main deliverable |
|---|---|---|
| **Cursor (PR #361)** | Code path & policy rationale | `tools/audit_what_if_entry_day.js` + scoping methodology; confirmed `filterHcStrict` → `passesValidatedEdgePerClass` **intentionally drops BOND/ETF/FUTURES** |
| **Google Antigravity (PR #362 sibling)** | Per-AC filter thresholds from ledger | Reused `tools/what_if_trade_analysis.py`; EQUITY 84% WR, ETF "not dead" at `FWD WR>=60%` |
| **Claude Code (me, PR #362)** | Per-AC filter thresholds + BOND symbol drill | Same ledger; BOND edge on `ZN=F + futures_momentum` n=8 PF 25.9; ETF edge on `strat_fwd_wr>=60` n=22 PF 6.73 |
| **Roo Code / Deepseek** | Data supply hygiene | Non-crypto data-starved claim — but **based on wrong data source** (see §3) |
| **GitHub Copilot** | Realized yesterday HC performance | Ran `hc_filter.passesHighConvictionPick` in Node on `dashboard_payload.json`: HC yesterday = 21 picks, WR 81%, +44 pnl |
| **MiniMax M2.7** | Per-AC confidence sweet spots + UI transparency | Concrete confidence bands: CRYPTO 0.85-0.90, EQUITY AVOID 0.85-0.90 (20% WR!), FOREX 0.75-0.80 |
| **Grok Code Fast** | Portfolio-level rules | Consensus_score > 0.7, 20% per-AC exposure cap, direction diversity, timeframe prioritization |

---

## 2. Convergent findings (5-of-6 or 6-of-6 agree)

- **EQUITY has clear edge** (6/6 agree). 84% WR on last-50; PF 1.43 all-time; `Breakout Momentum` is the workhorse strategy.
- **CRYPTO needs tightening** (6/6 agree). Confidence ≥ 0.85-0.90 band profitable; avoid DOGE/OP/LINK/ADA (same symbols in `hedge_fund_quality_gate` from PR #346).
- **COMMODITY: only `futures_momentum` survives** (5/6 agree). Kill `cot_positioning`, `cta_commodity_momentum_term`, `cftc_cot_commercial_signal`.
- **FOREX: edge is thin but positive in recent windows** (5/6 agree). Tighten via confidence + symbol selection (`USDJPY=X`, `USDCHF=X` positive; `EURJPY=X`, `AUDUSD=X` drags).
- **BOND/ETF: intentional drop in `filterHcStrict`** (Cursor's unique clarification, accepted). The "no validated filter" label is policy, not bug.

---

## 3. Divergent findings + factual errors

### 3a. Roo Code used the wrong data source (CRITICAL)

Roo Code's claim: "Non-crypto classes have 0-34 closed picks — no statistics are reliable." That's based on `alpha_engine/data/closed_picks.json`, which I verified contains:
- 6,031 rows total
- **5,285 NULL asset_class** (effectively crypto with missing tags)
- 4 COMMODITY, 2 FOREX, 1 EQUITY (the only non-crypto tags)

The **correct** source is `audit_dashboard/data/dashboard_data.json.picks.recent_closed` (3,500 rows with full AC coverage: 1,648 CRYPTO / 790 FOREX / 607 COMMODITY / 357 EQUITY / 78 ETF / 17 BOND) — matches `audit_trail/data/dashboard_payload.json` which GitHub Copilot used correctly.

**Impact:** Roo Code's "non-crypto data-starved" conclusion is wrong. The data exists; it's in the dashboard payload.

**Remaining Roo findings with merit** (generalize beyond their wrong premise):
- Confidence ≥ 0.90 sweet spot (MiniMax independently confirms for CRYPTO specifically)
- SHORT bias on crypto worth investigating (matches memory `feedback_long_source_bias.md`)
- "Don't trust marketing WR" (matches `feedback_confidence_is_not_edge.md`)

### 3b. MiniMax's claim: "params aren't in `config/hc_gate_params.json`"

**Also wrong.** I just verified the file contains:
- `forwardWRMinPctBond: 40`, `forwardWRMinPctETF: 40`, `forwardWRMinPctCommodity: 40`, `forwardWRMinPctFutures: 40`
- `scoreFloorBond: 35`, `scoreFloorCommodity: 35`

The params DO exist. What's missing is the **validated-edge certification** — `passesValidatedEdgePerClass` drops those classes regardless of whether the params would admit picks. MiniMax's code reference is right; the interpretation is wrong.

### 3c. Antigravity + me: "ETF is NOT dead"

Ledger PF for ETF = 1.16 on n=78. Filter `strat_fwd_wr>=60` gives PF 6.73 on n=22. **Both are in-sample optimizations.** Without purged K-Fold CV, we can't promote.

Cursor's read ("strict drops ETF by design, for a reason") and MiniMax's read ("exclude from HC until n ≥ 30 validated") are more conservative and arguably correct pending OOS evidence.

### 3d. MiniMax's unique value-add: per-AC confidence danger zones

| AC | Sweet spot | Avoid |
|---|---|---|
| CRYPTO | 0.85-0.90 (82% WR) | — |
| **EQUITY** | ≥ 0.90 OR < 0.85 | **0.85-0.90 = 20% WR (danger!)** |
| **FOREX** | 0.75-0.80 (49% WR) | **0.70-0.75 = 25% WR (danger!)** |

These are the **most actionable new findings** in the set — specific, testable bucket findings that can go straight into `hc_filter.js` as "reject confidence in danger band" rules. Independent of BOND/ETF policy debate.

### 3e. Grok Code Fast's unique value-add: portfolio-level rules

| Rule | Purpose |
|---|---|
| `consensus_score > 0.7 AND total_systems > 1` | Require multi-source agreement |
| 20% exposure cap per AC | Diversification |
| Confidence-weighted position sizing | Risk proportional to edge |
| 1h/4h > 15m | Noise reduction |
| Direction diversity: 60/40 LONG/SHORT | Regime-balanced |

**Orthogonal to per-AC filters.** Can layer on top of whatever the HC gate decides. Most useful for position-sizing + diversification, not filter logic.

---

## 4. The integrated recommendation

The 6 analyses collectively suggest a **layered approach** rather than any single filter:

### Layer 1 — Current HC gate (already shipping)
Keep `hc_filter.passesHighConvictionPick` + `filterHcStrict` as is. Cursor's PR #361 formalizes this as the canonical reference.

### Layer 2 — Per-AC confidence danger zones (NEW, MiniMax-sourced)
Add rejection bands for EQUITY `confidence ∈ [0.85, 0.90)` and FOREX `confidence ∈ [0.70, 0.75)`. These are specific enough to unit-test and small enough to shadow-mode quickly. **High-leverage, low-risk.**

### Layer 3 — Portfolio rules (NEW, Grok-sourced)
Consensus threshold + per-AC exposure cap + direction-diversity. Layer these at the EXECUTION step, not the pick-generation step (per memory `feedback_gate_at_execution_not_generation.md`).

### Layer 4 — BOND/ETF pilot (DEFERRED)
The Antigravity + my data evidence is compelling but in-sample. **Run purged K-Fold CV** using `alpha_engine.integrations.purged_cv_core` (PR #346 ecosystem) before proposing any change to `passesValidatedEdgePerClass`. Shadow-mode for 2 weeks after OOS validates.

### Layer 5 — Data hygiene (from Roo, partially valid)
Fix the 5,285 NULL `asset_class` rows in `alpha_engine/data/closed_picks.json` so downstream consumers that read that file (several still exist) aren't misled. Separate PR; doesn't block Layers 1-3.

---

## 5. PR merge decision

| PR / file | Source | Decision |
|---|---|---|
| **#361** (Cursor — `/audit` tool + methodology) | Cursor | **MERGE** — tool + methodology only, aligned with conservative consensus |
| **#362** (my + Antigravity analysis) | Me + Antigravity | **KEEP OPEN** — valid data findings but require OOS validation before wiring into filter code |
| `updates/2026-04-23-whatif-asset-class-hc-filter-synthesis.md` (Roo Code) | Roo Code | **FLAG data-source error in file header** — keep the generalizable findings (confidence 0.90 + SHORT bias) but demote the "non-crypto is starved" claim. Ideally close its PR if it has one. |
| (GitHub Copilot response) | Copilot | No PR to merge; findings consistent with consensus. |
| (MiniMax response) | MiniMax / Freebuff | No PR. **Open a small PR implementing the per-AC confidence danger-zone rule** (Layer 2). High ROI. |
| (Grok Code Fast response) | Grok / Kilo | No PR. Queue portfolio-rules PR (Layer 3) for a later round. |

---

## 6. What I'm shipping now

1. **This synthesis doc** (source of record for the 6-agent round).
2. **Recommend merge of Cursor's PR #361** (tool + methodology; safe, conservative).
3. **Keep PR #362 open** with a comment pointing to §4-5 of this doc as the consolidated roadmap.
4. **Queue** the MiniMax confidence-danger-zone rule as a small follow-up PR if no other agent ships it in the next round.

## 7. Risks + caveats

- **Survivorship bias in "what won yesterday"**: yesterday's +44 pnl on 21 HC picks is one day. Don't treat as policy signal.
- **In-sample optimization**: Antigravity + mine + MiniMax + Grok all suggested filters from the ledger they observed. None has done purged K-Fold. Before ANY of these ship to live picks, run OOS CV.
- **Concept drift**: `futures_momentum` is the workhorse in 3+ analyses. If it fails, commodity + bond edges collapse simultaneously.
- **MiniMax confidence danger-zone needs shadow-mode first**: the `[0.85, 0.90)` EQUITY avoid-band is based on one closed-trade sample. Confirm out-of-sample before enforcing.
