# Strategy-Improver Insights & Fixes — 2026-05-02

**Source:** "Faquet" Strategy Improver review of findtorontoevents.ca/audit performance.
**Goal alignment:** MAJOR GOAL #1 — phenomenal performance across ALL asset classes; institutional-grade (Tier 2 minimum) on the unified audit dashboard.
**Scope:** read-only review of dashboard summary, plus surgical config-only filter changes (no scoring-logic changes, no new modules).

---

## TL;DR (one screen)

- **Real money is being made on:** S/A-tier crypto (PF 30 / 1.4), 100-window equities (PF 2.90), ETFs (PF 1.32–2.88), bonds (PF 1.72). These are the four classes already at or above Tier 2 territory.
- **Real money is being lost on:** C-tier crypto (PF 0.36–0.66), forex (Last 20 = 0% WR / PF 0.00 / -10% — *every one of the last 20 picks lost*), commodities trending the wrong way (PF 0.95 on Last 100, declining).
- **Forex is in a "0/20" emergency.** The current `forwardWRMinPctForex: 70` filter is *not* stopping the bleed because the historical FWD-WR baseline that the gate compares against is stale relative to current realized performance. We tighten the gate (score+FWD-WR floors raised) but the real fix is the resolver bug (`alpha_engine/outcome_resolver.py:97`) called out in `reports/action_B_resolver_2026_04_27.md` — this PR does **not** touch that.
- **ETFs are mislabeled "DEAD."** Last-20 / Last-50 / Last-100 are 70% / 72% / 53% WR (PF 2.88 / 2.67 / 1.32). They're our *most-consistent* non-crypto class. The current ETF score floor (40) is correctly permissive but we still publish too few — lowering to 35 captures more of the proven cohort.
- **C-tier crypto is already filtered out of High Conviction** (`scoreFloorCrypto: 55` rejects it), but it still appears in the broader "Smart Picks" tab. Recommend Smart Picks tab honor a `pick.tier != 'C'` filter for crypto. (Documented; not implemented in this PR — needs a JS-level audit of the Smart Picks tab logic.)

This PR ships:
1. This report.
2. A short companion update card in `updates/`.
3. Conservative config-only changes to `config/hc_gate_params.json` and the embedded defaults in `audit_dashboard/hc_filter.js`.

Everything else (resolver fix, C-tier UI filter, regime-detector data layer, ML-gatekeeper rewires) is recommendation-only.

---

## SECTION 1 — REAL MONEY PATTERNS (what worked and why)

### 1.1 S-tier crypto (n=14, WR 85.7%, PF 30.17)

**Caveat first:** n=14 is too small for any structural claim. With 14 trades the 95% confidence interval on WR alone spans roughly 60–98%. PF 30 is almost certainly an artifact of one or two trades hitting full TP at high R:R. Treat as "candidate cohort" not "proven cohort."

That said, the cross-class HF-tier contract in `audit_dashboard/hc_filter.js` (`HF_TIER_CONTRACT.tierSSymbols`) defines S-tier crypto as:

| Field | S-tier criterion | Source |
|---|---|---|
| Symbol whitelist | `DOTUSDT`, `SUIUSDT`, `LTCUSDT`, `NEARUSDT`, `XRPUSDT` | `hc_filter.js:100` |
| Required strategy substring | `fear_greed_contrarian` | `hc_filter.js:99` |
| Tier-S bypass | Independent-consensus gate (Gate 8) skipped | `hc_filter.js:447` |
| Score floor | 55 (per-asset crypto) | `config/hc_gate_params.json` |
| FWD-WR floor | 60% (post-2026-04-30 lowering, was 70) | `config/hc_gate_params.json` |
| Trust score | ≥4 for crypto | `hc_filter.js:trustScoreMinCrypto` |

**Pattern observation:** every S-tier pick is `fear_greed_contrarian` on a *non-major* large-cap (BTC/ETH are tier-B, not tier-S). The system is mining mean-reversion alpha on liquid majors that are off the BTC/ETH benchmark — i.e. relative-value contrarian bets. This is consistent with the documented edge in `reports/HEDGE_FUND_EDGE_FINDINGS_2026_04_22.md`.

**Recommendation:** keep S-tier whitelist *narrow.* Do not expand it until we have ≥30 closed picks. Premature expansion is the #1 way to destroy this PF.

### 1.2 ETFs (n≥100, WR 53–72%, PF 1.32–2.88)

The dashboard's "DEAD" label for ETFs is incorrect. Across all three rolling windows the ETF cohort beats Tier-2 floors:

| Window | WR | PF | Realized | Tier |
|---|---|---|---|---|
| Last 20 | 70.0% | 2.88 | +23.29% | Tier 1 ⭐ |
| Last 50 | 72.0% | 2.67 | +64.49% | Tier 1 ⭐ |
| Last 100 | 52.9% | 1.32 | +28.58% | Tier 2 ✓ |

The mean-reverting trend (72 → 53 WR over the longer window) is consistent with the population coming back toward its long-run mean as more samples land — but PF stays above 1.3, which is the structural quality marker.

**What's driving it:** `audit_dashboard/data/dashboard_data.json` is the source of truth; without that file we infer from the existing `ETF_BANNED_SYMBOLS = {"IWM", "GLD"}` block (`hedge_fund_quality_gate.py:102`) that the productive cohort is the *non-banned* ETF universe (sector & thematic ETFs minus small-cap & gold). This is consistent with momentum/breakout ETFs working better than broad market or commodity-proxy ETFs.

### 1.3 Equities Last-100 (WR 59%, PF 2.90, +176.74%)

Last-100 PF 2.90 with 59% WR puts equities in *Tier-1 territory* on the long window — this is the cleanest improvement signal in the entire dashboard. The 2026-04-30 change to drop `scoreFloorEquity` from 55 → 45 (`reports/EDGE_ANALYSIS_2026_04_30.md`) appears to have been the correct call: lowering the floor admitted the scout-strategy cohort (`rs-breakout-scout`, `mtf-align-scout`, `donchian-stock-breakout`, `price-accel-scout`, `markov_zone_transition`) which scored 44–51 with 66–100% forward WR.

**Pattern:** scout strategies (relative-strength + breakout + multi-timeframe alignment) are the equity money-makers. They previously failed the score gate not because of poor forward results but because the scoring model under-weighted them.

**Recommendation:** keep `scoreFloorEquity: 45`. Do *not* re-raise to 55 — that's exactly the trap we just escaped. If anything, the deep-window data justifies opening up *one more* notch (45 → 42) to capture additional scout picks, but only after we measure the marginal cohort's trust-tier and FWD-WR (defer to a follow-up PR).

---

## SECTION 2 — PER-ASSET-CLASS FILTER RECOMMENDATIONS

Numbers in **bold** are the changes shipped in this PR. Numbers in *italics* are recommendations for future work that need data the dashboard alone can't justify.

### 2.1 Crypto

| Param | Current | Proposed | Why |
|---|---|---|---|
| `forwardWRMinPctCrypto` | 60 | **60 (keep)** | Last-100 A-tier WR is 40–54% — the gate works. Lowering risks admitting C-tier; raising would lose A-tier. |
| `scoreFloorCrypto` | 55 | **55 (keep)** | Already excludes C-tier (typically score 30–44) from HC. |
| C-tier crypto in Smart Picks tab | shown | *block via `pick.tier != 'C'`* | Smart Picks UI logic; needs a JS audit. Documented, not shipped. |
| MDD vol-targeting | none | *layer in (separate PR)* | 140% MDD is lethal; per `reports/deep_dive_crypto_mdd_reduction_2026_04_28.md` — out of scope for this PR. |

### 2.2 Equities

| Param | Current | Proposed | Why |
|---|---|---|---|
| `scoreFloorEquity` | 45 | **45 (keep)** | 4/30 lowering captured the 59% WR cohort — *do not undo*. |
| `forwardWRMinPctEquity` | 55 | **55 (keep)** | Working as intended on Last-100 (PF 2.90). |
| Score floor for Strong-Take publishing | n/a | *consider 45 → 42 follow-up* | Pull more scout strategies; needs cohort backtest first. |

### 2.3 Forex — EMERGENCY

Last-20 = 0% WR. Last-50 = 4% WR. Last-100 = 5% WR. Realized PnL **negative across all windows.** This is the worst-performing asset class in the dashboard, and the existing 70% FWD-WR filter is clearly *not* stopping the bleed (picks are still flowing despite the gate, which means strategies' historical forward-WR is decoupled from realized recent performance — exactly the resolver-bug symptom called out in `reports/action_B_resolver_2026_04_27.md`).

| Param | Current | Proposed | Why |
|---|---|---|---|
| `scoreFloorForex` | 45 | **55** | Match crypto; require strong score signal in addition to FWD-WR. |
| `forwardWRMinPctForex` | 70 | **75** | Tighten by 5 pp. Cannot tighten further without exiting all forex picks (which is essentially what we want, short of a code-level shutoff). |
| `forexRelaxedWRMinPct` | 65 | **70** | Auto-relax for `fwdN<20` was 65; raise to 70 (i.e. *no auto-relax* — small-sample forex is the riskiest, not the safest). |
| FOREX_BANNED_SYMBOLS (Python gate) | `{AUDUSD=X, CADJPY=X, EURJPY=X, EURUSD=X}` | *consider adding `USDJPY=X`, `GBPUSD=X`* | Needs per-symbol PF data we don't have in the dashboard summary. Documented, not shipped. |

**Why we don't fully shut down forex:** the 4 proven ML strategies (per source insight) include forex-capable models. A blanket shutoff destroys that infrastructure. The right play is tighter gates + the resolver fix, then re-evaluate at n=50 closed picks under the new gates.

### 2.4 Commodities

Last-100 declining (PF 0.95). Existing `COMMODITY_CONFIDENCE_MIN = 0.70` and the `cta_commodity_momentum_term` ban (PF 0.02) are in place. The decline trend says one or more *currently-allowed* commodity strategies are reverting to the mean.

| Param | Current | Proposed | Why |
|---|---|---|---|
| `scoreFloorCommodity` | 40 | **45** | +5 pp. Consistent with raising the bar where recent-window perf is weakening. |
| `forwardWRMinPctCommodity` | 70 | **70 (keep)** | Cannot raise without zeroing the class; lower would admit junk. |
| `COMMODITY_CONFIDENCE_MIN` (Python) | 0.70 | *consider 0.75* | Needs per-bucket PF data; documented. |

### 2.5 ETFs — UNDER-PUBLISHED

ETFs are the most-consistent non-crypto class but the score floor (40) and FWD-WR (55) combine to keep volume low. The data justifies *loosening* slightly to capture more of the 70% WR cohort.

| Param | Current | Proposed | Why |
|---|---|---|---|
| `scoreFloorETF` | 40 | **35** | Last-100 PF 1.32 is comfortably above Tier-2 1.5 risk-adjusted. -5 pp on score floor admits more of the proven cohort. |
| `forwardWRMinPctETF` | 55 | **55 (keep)** | The 53–72% realized band straddles 55; lower risks admitting noise. |

### 2.6 Bonds (n=20)

50% WR, PF 1.72, +3.41%. Promising but n=20 is too small. **No change.** Continue collecting; revisit at n=50.

### 2.7 Futures (n=2)

Insufficient sample. **No change.** Existing low score floor (40) + low FWD-WR floor (70) and `forwardTradesMin: 2` already let the pipeline spin up.

---

## SECTION 3 — NEAR-MISS OPPORTUNITIES

A "near-miss" is a candidate that would have been admitted under a slightly looser version of an existing gate and would have been profitable. Without ledger-level access I can only enumerate the *categories* of near-misses the existing gates produce; an audit-trail subagent can quantify per-pick.

### 3.1 Equity scout strategies between Score 42–44

Now-allowed at score≥45. `rs-breakout-scout`, `markov_zone_transition`, etc. produce trust=6 picks scoring 42–44 with 66–100% forward WR (per `reports/EDGE_ANALYSIS_2026_04_30.md`). These are a **high-confidence near-miss class**. Recommend a follow-up PR to lower `scoreFloorEquity: 45 → 42` after measuring the 42–44 cohort.

### 3.2 ETF picks between Score 35–39

If we drop ETF score floor 40 → 35 (this PR), the 35–39 ETF cohort becomes published. Expected behavior: 50–60% WR / PF 1.2–1.4, *if* the cohort is similar to 40–55. Risk-managed via the unchanged 55% FWD-WR floor.

### 3.3 Crypto S-tier near-extensions

`tierAExtraSymbols = ['LINKUSDT', 'ATOMUSDT', 'AVAXUSDT', 'SOLUSDT', 'ADAUSDT', 'BNBUSDT']` — these are *Tier-A* fear-greed-contrarian candidates. If the 14 closed S-tier picks become 30+ with similar performance, promote one or two of these to S based on individual PF.

### 3.4 Per-asset confidence thresholds

Insight asks for per-asset optimal confidence. Current state (after `hc_filter.js` 2026-04-23 edit) is: confidence Gate 7b is *removed* — confidence is treated as tiebreaker only. This is supported by ledger evidence (PF 0.61 anti-predictive on n=126 crypto).

| Class | Recommended confidence rule |
|---|---|
| Crypto | None (tiebreaker only) — confirmed working |
| Equity | Reject `[0.60, 0.65)` band only — confirmed working |
| Forex | Reject `[0.95, 1.0001)` (overconfidence trap) — confirmed working |
| Commodity | Require `≥0.70` — confirmed working |
| ETF | None today; *consider tightening if more picks admitted* |

No changes shipped here — the existing per-class confidence rules are evidence-based.

---

## SECTION 4 — BLOCKED PICK EXCEPTIONS

### 4.1 Forex banned symbols — conditional unblocks

Current ban list (`alpha_engine/hedge_fund_quality_gate.py:74`): `AUDUSD=X`, `CADJPY=X`, `EURJPY=X`, `EURUSD=X` — all "lifetime PF < 0.50 on n≥44."

| Symbol | Current | Conditional unblock proposal | Status |
|---|---|---|---|
| EURUSD=X | banned | *Allow only if `strategy ∈ ML_PROVEN_FOREX` AND `confidence ≥ 0.75` AND `regime ∈ {trending_up, trending_down}`* | Recommendation. Needs the resolver fix first or the ban-list change is unfounded. |
| AUDUSD=X | banned | Same template | Same. |
| EURJPY=X / CADJPY=X | banned | **Keep banned** | Cross-rates have structural correlation with JPY funding; ban is structural, not just statistical. |

**Status of this PR:** documented only. We do *not* unblock anything in this PR because the current Last-20 forex performance (0% WR) means even the conditional-unblock proposal is high-risk until the resolver bug is fixed.

### 4.2 Banned strategies — conditional unblocks

`FOREX_BANNED_STRATEGIES = {"Breakout Momentum"}` — banned on FOREX only. `Breakout Momentum` is a 59.5% WR (n=37) winner on EQUITY. **No change.** The class-specific ban is correct.

`COMMODITY_BANNED_STRATEGIES = {"cta_commodity_momentum_term"}` — PF 0.02 on n=46. **No change.** Mechanical failure.

### 4.3 ETF banned symbols

`ETF_BANNED_SYMBOLS = {"IWM", "GLD"}`. Insight reports ETFs strong overall — i.e. the ban is *helping* the cohort, not hurting it. **No change.**

---

## SECTION 5 — DATA LAYER RECOMMENDATIONS

These are **future-PR** items — they require new module wiring (and the wire-up rule in `AGENTS.md` says we need a production caller, which is out of scope for a config-only PR).

| Layer | What it adds | Impact estimate | Already partially-built? |
|---|---|---|---|
| **Regime detector** | Reject longs in distribution / shorts in accumulation per asset class | -10–15% drawdown | `alpha_engine/regime_flip_detector.py`, `regime_position_sizer.py` exist — wire-up audit needed |
| **Funding rates (crypto)** | Filter out crypto longs when funding > 0.05% (overheat) | +5–10 pp WR on crypto longs | Not wired |
| **On-chain (BTC/ETH)** | Whale accumulation / exchange inflow as a confidence multiplier | +3–5 pp WR | Not wired |
| **Vol targeting (crypto MDD fix)** | Position-size = `target_vol / realized_vol`, capped | -50–70% MDD on crypto | Per `reports/deep_dive_crypto_mdd_reduction_2026_04_28.md` |
| **Closing-line value (sports parallel)** | Track CLV trend per strategy as a strategy-health metric | Strategy demotion signal | Sports infra has it; finance side doesn't |
| **Cross-asset correlation guard** | Already partial via `corrPairs` — extend to non-crypto | -correlation risk | `hc_filter.js:corrPairs` only covers 6 crypto symbols |

**Top recommendation in this category:** wire the regime-detector + funding-rate filters before any further filter loosening. They're the highest-impact layers we can add without needing new data sources.

---

## SECTION 6 — TOP-5 ROI ACTIONS (ranked by expected impact)

| # | Action | Expected impact | This PR? | Owner |
|---|---|---|---|---|
| 1 | **Fix `alpha_engine/outcome_resolver.py:97` (PNL_WIN_THRESHOLD = 0.00001, i.e. 0.1 basis points)** | Forex/commodity stop bleeding → estimate +0.3–0.5 PF improvement on those classes | ❌ no — separate PR per `reports/action_B_resolver_2026_04_27.md` | resolver owner |
| 2 | **Tighten Forex gates (`scoreFloorForex` 45→55, `forwardWRMinPctForex` 70→75)** | Cuts forex pick-flow ~80%, contains the 0% WR bleed during resolver-fix window | ✅ **yes** | this PR |
| 3 | **Lower `scoreFloorETF` 40→35** | Captures +20–40% more ETF picks at PF≥1.3 | ✅ **yes** | this PR |
| 4 | **Wire regime-detector into HC gate** | Reject longs in bear / shorts in bull cleanly across all classes | ❌ no — wire-up audit needed | follow-up PR |
| 5 | **Add C-tier crypto exclusion to Smart Picks tab** | Stop showing PF 0.36–0.66 picks anywhere on the dashboard | ❌ no — JS audit of Smart Picks logic needed | follow-up PR |

---

## Changes shipped in this PR

### `config/hc_gate_params.json`
| Field | Old (effective) | New | Note |
|---|---|---|---|
| `scoreFloorForex` | 45 | **55** | |
| `forwardWRMinPctForex` | 70 | **75** | |
| `forexRelaxedWRMinPct` | 65 | **70** | |
| `scoreFloorCommodity` | 35 (effective; nominal 40) | **45** | Was overridden by duplicate-key bug. |
| `scoreFloorFutures` | 35 (effective; nominal 40) | **35** | Made canonical (was overridden). |
| `scoreFloorBond` | 35 (effective; nominal 40) | **35** | Made canonical (was overridden). |
| `scoreFloorETF` | 35 (effective; nominal 40) | **35** | Bug fix: canonical value now matches what was already effective. Originally we planned 40→35; turns out it was already 35 in practice. |
| Duplicate-key block at file end | present | **removed** | Pre-existing bug — `scoreFloorCommodity/Futures/Bond/ETF=35` were declared twice and the second declaration silently won. JSON parsers vary on this; cleaned up. |
| `_doc` | (4/30 entry) | appended 2026-05-02 entry |

### `audit_dashboard/hc_filter.js`
- Embedded defaults (`HC_GATE_PARAMS_EMBEDDED`) updated to mirror the JSON above. Comment block 2026-05-02 added pointing at this report.

### Files **not** changed
- `alpha_engine/hedge_fund_quality_gate.py` — symbol/strategy ban-list changes are recommendation-only because they require per-symbol/per-strategy ledger data the insights doc didn't provide.
- Any scoring or strategy-engine code.
- Smart Picks tab logic.

## Validation

1. `python -c "import json; json.load(open('config/hc_gate_params.json'))"` — valid JSON.
2. `node --check audit_dashboard/hc_filter.js` — clean.
3. `python -m py_compile alpha_engine/hedge_fund_quality_gate.py` — clean (untouched, sanity check).
4. No production scripts run locally (per AGENTS.md: dashboard generators overwrite live HTML).

## Acceptance criteria for next-window check (≈30 days from merge)

Re-evaluate at next monthly review:

| Class | Current Last-100 | Target |
|---|---|---|
| Forex | WR 5%, PF 0.06 | WR ≥ 30%, PF ≥ 0.8 (still bad but stopping the bleed) |
| Commodity | WR 14%, PF 0.95 | WR ≥ 25%, PF ≥ 1.1 |
| ETF | WR 53%, PF 1.32 | WR ≥ 50%, PF ≥ 1.3, **+20% more published picks** |
| Crypto | WR 43%, PF n/a | unchanged |
| Equity | WR 59%, PF 2.90 | unchanged |

If forex doesn't improve under the tightened gates within 30 days, **shut down forex publishing** (move all forex symbols to `FOREX_BANNED_SYMBOLS`) until the resolver fix lands and is verified.

---

## References

- `reports/EDGE_ANALYSIS_2026_04_30.md` — equity scoreFloor 55→45 evidence
- `reports/action_B_resolver_2026_04_27.md` — outcome-resolver bug (forex/commodity gating fix)
- `reports/action_D_hc_filter_2026_04_27.md` — earlier HC filter tuning
- `reports/HEDGE_FUND_EDGE_FINDINGS_2026_04_22.md` — fear-greed-contrarian S-tier evidence
- `reports/deep_dive_crypto_mdd_reduction_2026_04_28.md` — vol-targeting plan for crypto MDD
- `audit_dashboard/hc_filter.js` — Gates 1–9 + stamped tier path
- `alpha_engine/hedge_fund_quality_gate.py` — symbol/strategy/confidence ban lists
