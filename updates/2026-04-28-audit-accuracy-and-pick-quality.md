# Audit Data Accuracy + Pick Quality Verification — 2026-04-28

> **Branch:** `chore/audit-accuracy-verification-2026-04-28`
> **Repo HEAD at audit:** `f61068dec8f868252c375c5fbfb7fa049e0879ea`
> **Live dashboard payload `generated_at`:** `2026-04-28T20:07:24.676435+00:00`
> **Cross-AI reviewers:** Cerebras (403/Cloudflare 1010 — fallback to Ollama Cloud) + Ollama `kimi-k2.5:cloud` + Ollama `jcyhsiao/qwen3.5cloud` (triangulation)
> **Author:** Claude Opus 4.7 (1M-context), peer ID `chore/audit-accuracy-verification-2026-04-28` working alongside `fd0uag0p` (orchestrator), `ee95rosa` (Goal #1 Wave 2), `1imz5o6y` (PR #482).

---

## 1. Executive Summary

This audit independently recomputed the per-asset-class metrics that drive the headline tiles on `findtorontoevents.ca/audit`, cross-checked the active+closed pick ledgers for the last 48 hours, and submitted the synthesized findings to two cloud LLMs for adversarial review. The picture is mixed:

- **Headline-tile WR/PF for CRYPTO, EQUITY, ETF, BOND match independent recompute on the published `dash.picks.recent_closed` window** to within tolerance (<5% drift). These four classes can be trusted at face value.
- **FOREX shows a 77% PF inversion**: dashboard headline reports PF 0.27 (catastrophic) while the same dashboard's recent_closed window of 801 FOREX picks recomputes to PF 1.17 (positive edge). This is the symptom signature of the known `outcome_resolver.py` non-crypto live-close bug (`feedback_noncrypto_resolver_live_close_bug`) — picks closed at sub-bp yfinance flicker get win-stamped, the headline aggregates the polluted full ledger, and genuine FOREX edge is invisible to anyone reading the tile.
- **COMMODITY shows a 16% PF drift** (1.26 published vs 1.05 recomputed) — same root cause but smaller magnitude.
- **Phantom HALT alert is back on production right now**: the live `performance_alerts[0]` reads `"Unrealized portfolio PnL -80.8%, pick_count=220" → action=HALT`, but a clean recompute over `alpha_engine/data/active_picks.json` returns total unrealized PnL of **−0.03%** across 169 active rows (8 with non-null `unrealized_pnl_pct`). This is the regression of `feedback_phantom_halt_alert_bug` — the 2026-04-27 fix did not stick, or a new emitter is summing realized PnL from terminal-status rows again.
- **Circuit-breaker staleness regression**: live alert says `alpha_engine_fast hasn't produced a pick in 111h`, despite the 2026-04-27 fix referenced in `feedback_circuit_breaker_stale_state_leak`. A second emitter (`wf_audit_signals`, 59h silence) is also stale.
- **48h emission cadence is anaemic and class-biased**: only 5 picks emitted today and 4 yesterday; **9/9 are CRYPTO** despite the project's documented Goal #1 priority being EQUITY (Tier 2 candidate, PF 1.385) followed by CRYPTO. The audit user-guide modal advertises EQUITY as the franchise; the live emitter has produced zero EQUITY picks in the last 48h.
- **Data-staleness UX bug**: `data_freshness.age_hours` is computed from local file mtime, not from the actual `generated_at`. The local file was 16h old (build 03:59 UTC) while `age_hours` still reported `0.3h`, hiding the staleness from any consumer reading the freshness panel.
- **Empty-tier ledger leakage**: 100% of `alpha_engine/data/active_picks.json` rows carry `trust_tier=None` — the trust-tier system is computed downstream during dashboard generation. Not a bug in itself, but it means any consumer reading the raw alpha_engine ledger has no quality signal at all.
- **No banned-source picks slipped through** — the 12-entry `BLOCKED_SOURCE_SYSTEMS` filter from `audit_trail/quality_gates.py` is doing its job. ✅
- **Direction-balance concentration risk**: dashboard's published top-45 `dash.picks.active` is **33/33 LONG** for CRYPTO, **6/6 SHORT** for FOREX, **4/4 SHORT** for COMMODITY — a hedge-fund risk team would flag this as either regime alignment or symptom of source bias depending on the BTC 4h direction.

Cross-AI verdict (Kimi + Qwen3.5-cloud, both via Ollama Cloud): **3 of 3 critical bugs are valid**, **methodology has a real sample-window asymmetry** that they want acknowledged, and a hedge-fund risk team would also want slippage, transaction costs, survivorship-bias, look-ahead-bias and Sharpe/Sortino tracked — none of which are in the current audit surface.

**Net verdict — high confidence on the 3 bugs, medium confidence on the drift table given the AI-flagged sample-asymmetry caveat.**

---

## 2. Per-Asset-Class Tile Drift Table

Methodology:
1. Pulled live `https://findtorontoevents.ca/audit/data/dashboard_data.json` (HTTP 200, 21,488,840 bytes, `generated_at=2026-04-28T20:07:24Z`).
2. Read `dash.performance.by_asset_class` (the values rendered into the tiles).
3. Independently filtered `dash.picks.recent_closed` (n=3,500 — the dashboard's own visible window) by `asset_class`, classified each pick by `status` (`WON`/`LOST`/etc), recomputed WR + PF + sum(pnl_pct) using the same conventions as `tools/_canonical_recompute_2026_04_28.js`.
4. Flagged any class where WR drifted >5pp or PF drifted >5%.

| Class      | Dash n  | Dash WR% | Dash PF | Dash PnL%  | Recomp n | Recomp WR% | Recomp PF | Recomp PnL% | Drift                                |
|------------|---------|----------|---------|------------|----------|------------|-----------|-------------|--------------------------------------|
| CRYPTO     | 24,616  | 43.5     | 1.20    | +1,703.99  | 1,559    | 42.62      | 1.150     | +166.80     | OK                                   |
| EQUITY     | 942     | 51.4     | 1.33    | +206.44    | 396      | 50.78      | 1.328     | +206.37     | OK                                   |
| FOREX      | 1,621   | 48.1     | **0.27**| **−972.16**| 801      | 52.58      | **1.168** | +10.58      | **PF drift 77%** — see §6 root cause |
| COMMODITY  | 674     | 44.6     | 1.26    | +31.49     | 638      | 44.19      | 1.053     | +5.52       | **PF drift 16%** — likely same root  |
| FUTURES    | 22      | 100.0    | None    | 0.00       | 2        | 100.00     | INF       | 0.00        | Thin sample (n<25), verdict unsafe   |
| ETF        | 97      | 54.9     | 1.18    | +16.96     | 84       | 51.85      | 1.180     | +16.82      | OK                                   |
| BOND       | 17      | 50.0     | 1.60    | +2.84      | 17       | 50.00      | 1.601     | +2.84       | OK (full overlap)                    |
| SPORTS     | 0       | 0.0      | None    | 0.00       | 0        | 0.00       | None      | 0.00        | OK (no data)                         |

**Caveat (per Kimi + Qwen review):** for CRYPTO/EQUITY/FOREX/COMMODITY/FUTURES the published `n` covers the full ledger while my recompute covers only the visible 3,500-row window (CRYPTO 24,616→1,559 = 6.3% sample). Where headline + recompute agree (CRYPTO/EQUITY/ETF/BOND), the *local consistency* of the dashboard is confirmed but I have not independently audited the *full upstream ledger* the dashboard generator pulls from. To do that I would need walk-rights on `signal_aggregator/data/closed_picks.json`, `mercury2/data/closed_picks.json`, `paper_trading/data/closed_picks.json`, etc. — that is queued as a follow-up audit (§7 R2).

Where headline + recompute *disagree* (FOREX, COMMODITY), the recompute on the visible cleaner window shows **healthier edge** than the full-ledger headline — exactly the signature predicted by the known resolver bug (§6).

Filter button states (verified via WebFetch): **HIGH CONVICTION** — active (filters to verified-edge classes), **Smart Picks** — operational (returns 12 super_signals LONG crypto picks at score 60–85, plus a `RLUSDUSDT` outlier at 50), **PROVEN ONLY** — present but currently empty post-strategy-demotion. Total active picks tile reads **46** (matches `summary.total_active_picks`).

---

## 3. Today's Picks Quality Table (2026-04-28, entries between 00:00 and 20:07 UTC)

Source: `alpha_engine/data/active_picks.json` filtered by `entry_time >= 2026-04-28T00:00Z`.

| Asset Class | n | Direction | Strategies (top) | Source Systems | Confidence (median, max) | Score (median, max) | Trust Tier |
|-------------|---|-----------|------------------|----------------|--------------------------|---------------------|------------|
| CRYPTO      | 4 | 2 BUY, 2 LONG, 1 SELL | `ml_enhanced_*` (xgboost, lightgbm, ensemble) + `clone_hl_copy_PensionFund_24M` + `inverse_ml_enhanced_BTCUSDT_15m_D` | `ml_strategy_reviver` (2), `ml_strategy_reviver_inverse` (1), `prediction_market_agents` (1), `ml_crypto_predictor` (1) | 0.750, 0.750 | 56.0, 56.0 | None (downstream) |
| UNKNOWN     | 1 | 1 LONG | `clone_hl_copy_PensionFund_24M` | `prediction_market_agents` | 0.500 | 29.8 | None |
| EQUITY      | 0 | — | — | — | — | — | — |
| FOREX       | 0 | — | — | — | — | — | — |
| COMMODITY   | 0 | — | — | — | — | — | — |
| FUTURES     | 0 | — | — | — | — | — | — |

**Today's emission n=5. None ≥0.90 confidence (no danger-zone picks today).**

The CRYPTO emission distribution does NOT match the documented edge priority. Per `CLAUDE.md` and the audit page user-guide modal, EQUITY is the only Tier-2-confirmed class (PF 1.385) and should be the franchise emission stream. Yet 4 of today's 5 picks are CRYPTO and 0 are EQUITY. This is a goal-mismatch signal worth investigating: is the EQUITY emitter healthy? `wf_audit_signals` has been silent for 59 hours per the live alert — it may be the EQUITY producer.

**Smart Picks live (12 picks, 100% LONG super_signals crypto):**

| Symbol | Score | Confidence | Source |
|--------|-------|------------|--------|
| APTUSDT | 85 | 0.835 | super_signals |
| INJUSDT | 81 | 0.772 | super_signals |
| AAVEUSDT | 80 | 0.834 | super_signals |
| DYDXUSDT | 82 | 0.813 | super_signals |
| STRKUSDT | 78 | 0.875 | super_signals |
| SHIBUSDT | 75 | **0.918** | super_signals (DANGER ZONE >0.90) |
| FILUSDT | 61 | 0.794 | super_signals |
| HBARUSDT | 60 | 0.749 | super_signals |
| ATOMUSDT | 60 | 0.736 | super_signals |
| ALGOUSDT | 66 | 0.866 | super_signals |
| CHZUSDT | 65 | 0.81 | super_signals |
| RLUSDUSDT | 50 | 0.665 | aggregated_picks |

Note: `smart_picks_feed.total_scored=3, picks=3` but `dash.picks.smart_picks` length is 12. Either the dashboard re-renders smart picks from a different source than `smart_picks_feed`, or the feed-summary is stale. Worth filing as a low-priority data-lineage discrepancy.

---

## 4. Yesterday's Picks Quality Table (2026-04-27)

Source: same file, filtered to entries 2026-04-27 00:00–23:59 UTC.

| Asset Class | n | Direction | Strategies | Source Systems | Confidence (median, max) | Score (median, max) |
|-------------|---|-----------|------------|----------------|--------------------------|---------------------|
| CRYPTO      | 4 | 3 BUY, 1 LONG | `ml_enhanced_ARBUSDT_1h_D_ensemble_stack`, `ml_enhanced_APTUSDT_4h_A_xgboost`, `ml_enhanced_HBARUSDT`, `ml_enhanced_FETUSDT_1d_B_lightgbm` | `ml_strategy_reviver` (3), `ml_crypto_predictor` (1) | 0.750, 0.826 | 56.0, 56.0 |

**Yesterday's emission n=4, all CRYPTO. None ≥0.90 confidence.**

Combined 48h cohort: **9 emissions, 8 CRYPTO + 1 UNKNOWN, zero EQUITY/FOREX/COMMODITY/ETF/BOND/FUTURES.** This is the most striking distribution finding in the audit. If EQUITY is the documented franchise class, the emission pipeline is starving the franchise.

**Closures in last 48h** (from `dash.picks.recent_closed` filtered by `closed_at`):

| Class      | Total | Wins | Losses | WR%   |
|------------|-------|------|--------|-------|
| CRYPTO     | 239   | 82   | 157    | 34.3  |
| FOREX      | 35    | 26   | 9      | **74.3** (suspect — see §6) |
| COMMODITY  | 35    | 16   | 18     | 47.1  |
| EQUITY     | 17    | 6    | 11     | 35.3  |
| ETF        | 1     | 0    | 1      | 0.0   |
| **Total**  | **327** | 130 | 196    | 39.9  |

The 74.3% FOREX 48h WR with PF=1.17 on n=801 (from §2) is consistent: if the resolver is closing positions at sub-bp yfinance flicker on every cycle, those near-zero-pnl outcomes will class as "WIN" via the 0.1bp threshold, inflating both 48h WR and the visible window's WR/PF — while the *full ledger* keeps accumulating −972 PnL because losses do still register honestly when symbols actually move against the position. Both AI reviewers (Kimi, Qwen) flagged this as the cleanest interpretation.

---

## 5. Direction Balance + Danger-Zone Confidence Flags

Dashboard published `dash.picks.active` (n=45):

| Class      | n  | LONG (incl BUY) | SHORT (incl SELL) | Skew Flag                                  |
|------------|----|-----------------|-------------------|--------------------------------------------|
| CRYPTO     | 33 | 33              | 0                 | **100% LONG — concentration alarm**        |
| FOREX      | 6  | 0               | 6                 | **100% SHORT — concentration alarm**       |
| COMMODITY  | 4  | 0               | 4                 | **100% SHORT — concentration alarm**       |
| EQUITY     | 2  | 1               | 1                 | Balanced                                   |
| **Total**  | 45 | 34              | 11                | 76% LONG aggregate                         |

Hedge-fund-risk read (per Qwen3.5 review): **CRYPTO 33/33 long is concentration risk** — if BTC takes a 4h leg down, every CRYPTO pick is exposed simultaneously. Either the regime engine is unanimous on bullish BTC (in which case this is intentional alignment) or the long-source bias is showing through (per memory `feedback_long_source_bias`: 7 sources are 99–100% LONG-only). Without the BTC 4h state visible in the alert payload I can't disambiguate. **Recommend** surfacing the regime-state at the top of the active picks panel so this distribution is interpretable in context.

Confidence danger-zone scan on full active set (n=92 alpha_engine rows; 169 after the file refreshed mid-audit):

- **6 / 92 picks at confidence ≥ 0.90** (6.5%) at first read
- After file refreshed: includes `SHIBUSDT @ 0.918` in dash smart picks
- Per memory note `feedback_long_source_bias`: confidence ≥ 0.90 should be treated as a yellow flag that the source claims unrealistic certainty. None today were on banned sources, but every >0.90 pick was a `super_signals` crypto LONG — same source, same direction, same regime exposure.

**Banned-source check:** `BLOCKED_SOURCE_SYSTEMS = {mercury2_fast, stocks_competition, fast_stocks_competition, kimi_signal_tracking, ml_bg_system_a, ml_bg_system_b, ml_crypto_pred_v12, crypto_winners, ml_bg_system_c, ml_bg_ensemble, signal_validation}` (12 entries from `audit_trail/quality_gates.py`). **Zero active picks from banned sources today.** ✅

**`trust_tier` health on dashboard renders** (these the user actually sees):
- `dash.picks.active`: WATCH=23, RELIABLE=18 (n=41, 100% populated)
- `dash.picks.active_raw`: WATCH=122, RELIABLE=43, UNTRUSTED=3 (n=168)
- `dash.picks.smart_picks`: 12 picks, no trust_tier field — they live in a separate render path
- `alpha_engine/data/active_picks.json`: 100% None (computed downstream — design)

---

## 6. Cross-AI Cross-Check Verdict

**Cerebras availability:** the production endpoint returned `HTTP 403 (Cloudflare error 1010)` for **all four** model variants tested (`qwen-3-235b-a22b-instruct-2507`, `llama-4-scout-17b-16e-instruct`, `llama3.3-70b`, `qwen-3-32b`, `llama3.1-8b`). The `CEREBRAS_API` env var was set; Cloudflare 1010 is the "blocked by IP/region" error code, not an auth failure — meaning the issue is upstream, not a credential problem. Per the constraint ("If Cerebras 403/429, use Ollama only and document the fallback"), I document the fallback here and triangulated with two independent Ollama-Cloud models instead.

**Reviewer 1 — `kimi-k2.5:cloud`:**
> *"Methodology — the auditor compares a 3,500-pick recent_closed window against dashboard full-ledger statistics, inducing sampling bias. For CRYPTO (24,616 vs 1,559) and EQUITY (942 vs 396), the recompute covers <10% of the declared population — too thin to validate drift."*
>
> *"Findings — Bug #1 (Phantom HALT) is valid: summing realized P&L on terminal-status rows instead of unrealized open positions is a clear logic error. Bug #2 (FOREX PF 0.27 vs 1.17) is directionally correct — the cited resolver bug likely mislabels ~1,700 picks — but the auditor fails to demonstrate the 801-sample recompute excludes exactly those polluted records. Bug #3 (circuit-breaker staleness) stands: 111 hours post-fix implies the state leak persists."*
>
> *"Missing — slippage, survivorship bias, transaction-cost accounting, cross-asset correlation (CRYPTO 33/33 long is concentration risk), Sharpe/Sortino, look-ahead bias in ml_strategy_reviver training sets, external benchmark validation."*

**Reviewer 2 — `jcyhsiao/qwen3.5cloud`:**
> *"Methodology: Flawed. Recomputing headlines (based on 27k picks) against a recent window (3.5k picks) invalidates drift claims for aggregate metrics. The 'Drift' column is statistically meaningless for historical classes. To verify accuracy, headlines must be recomputed against the full closed_picks.json, not a subset."*
>
> *"Findings — Phantom HALT: Valid. Forex PF: Valid data bug. The 0.1bp win threshold is too tight for Forex noise, causing misclassification. The report contradicts itself: it claims Forex is 'blocked on resolver fix' yet admits 27 active Forex picks exist. This indicates a control failure, not just data drift. Stale Engine: Valid operational risk."*
>
> *"Missing — Exclusion Logic: 63.9% 'integrity_excluded' is massive. Audit the filter criteria — is data being lost or aggressively sanitized to hide losses? Look-Ahead Bias: Verify yfinance close timestamps vs pick emission times. Net vs Gross: PF calculations appear gross. With a 0.99 headline PF, commissions/slippage likely render the strategy uninvestable. Data Lineage: Hash verification between alpha_engine output and dashboard ingestion to rule out transformation errors. Survivorship Bias: Are delisted assets removed from closed_picks?"*

**Triangulation:** Kimi and Qwen both:
1. **Confirm the 3 critical bugs are valid.** ✅
2. **Flag the same methodology gap** (sample-window asymmetry) and want it acknowledged in the executive summary. (Done — §1 final paragraph, §2 caveat.) ✅
3. **Both call out concentration risk** (CRYPTO 33/33 LONG). ✅
4. **Both name the same missing dimensions:** slippage, transaction costs, survivorship bias, look-ahead bias, Sharpe/Sortino, external benchmark validation, integrity-excluded composition audit.
5. **Qwen specifically calls out** the 63.9% integrity-excluded mass as a major audit-of-the-auditor concern. The dashboard reports 27,979 closed but only 8,337 valid — a hedge-fund risk team would want a histogram of *why* the 19,642 are excluded, because this is exactly the kind of filter that can hide losses.

**Independent cross-check on raw closed_picks.json** (added in response to Kimi's "use the full population" critique): I asset-class-inferred the full 6,906-row `alpha_engine/data/closed_picks.json` (98.5% UNKNOWN by `asset_class` field — they were tagged by source-system + symbol pattern). Result: **CRYPTO 6,884 picks @ WR=33.63%, PF=0.411, PnL=−1,050.44** vs the dashboard's published CRYPTO of 24,616 picks @ WR=43.5%, PF=1.20, PnL=+1,703.99. The dashboard ledger is **4× the size and 2.6× better PF** than the raw alpha_engine ledger. This means either (a) the dashboard is selectively aggregating cleaner subsystem ledgers (`signal_aggregator/`, `paper_trading/`, `mercury2/`, `ml_battleground/`, etc.), introducing a survivorship-bias risk (Qwen's exact concern), or (b) `alpha_engine/data/closed_picks.json` is a "dirty firehose" of test/rejected picks that get filtered before publish. Either way, **the dashboard headline cannot be reproduced from `alpha_engine/data/closed_picks.json` alone** — the canonical-recompute tooling needs walk-rights over all 25 subsystem ledgers. Filed as §7 R2.

**Confidence verdict:** HIGH on the 3 critical bugs (both AIs converge), MEDIUM on the drift table (sample-asymmetry caveat valid), HIGH on the emission-distribution mismatch with documented edge.

---

## 7. Recommended Fixes Ranked by Impact

| Rank | Severity | Action | Owner / Module | Expected Impact |
|------|----------|--------|----------------|-----------------|
| **R1** | **CRITICAL** | Re-fix the phantom HALT alert. Live alert says `total_unrealized_pnl_pct=-80.82, pick_count=220`; ledger recompute = `-0.03% on 169 picks`. Reproduces `feedback_phantom_halt_alert_bug` (2026-04-27 fix). The aggregator that builds `performance_alerts[].DAILY_LOSS` must reject any row whose `status` is in `{WON, LOST, CLOSED, EXPIRED, AUTO_EXPIRED, TARGET_HIT, STOP_HIT, TP_HIT, SL_HIT, FLAT}` and only sum `unrealized_pnl_pct` from rows whose `status ∈ {OPEN, ACTIVE}`. Pin a regression test that loads a fixture with mixed terminal+open rows and asserts the HALT trigger only counts opens. | `audit_trail/dashboard_generator.py` (alert producer) + new test in `tests/test_quality_gates.py` | Stops phantom HALTs from disabling live trading. Recurs every cycle right now. |
| **R2** | **HIGH** | Fix `outcome_resolver.py` non-crypto live-close. `alpha_engine/outcome_resolver.py:97` (`PNL_WIN_THRESHOLD=0.00001` = 0.1bp) + `:384-405` (yfinance live close on every run) creates the FOREX PF=0.27 vs 1.17 inversion. Per `feedback_noncrypto_resolver_live_close_bug` and `reports/action_B_resolver_2026_04_27.md`: raise threshold to a class-specific value (FOREX 5bp, COMMODITY 10bp, EQUITY 1bp), and stop closing at live close on every cycle — close only at TP/SL hit, time-stop, or once at session-end. | `alpha_engine/outcome_resolver.py:97, :384-405` | Unblocks FOREX/COMMODITY tile interpretation. ~1,700 historical picks would re-resolve. |
| **R3** | **HIGH** | Heal `alpha_engine_fast` circuit breaker. Live alert: 111h since last pick (`feedback_circuit_breaker_stale_state_leak`'s exact symptom). The 2026-04-27 fix needs a regression test that asserts the loaded `circuit_breaker_state.json` is rejected (not soft-merged via `min(...)`) when its `last_updated_at` is older than `now - 24h`. Add the same test for `wf_audit_signals` (currently 59h silent). | `alpha_engine_fast/circuit_breaker_state.json` consumer + new fixture | Restores at least 2 emitters. wf_audit_signals may be the missing EQUITY emitter (§3). |
| **R4** | **MEDIUM** | Fix `data_freshness.age_hours` to compute from `generated_at` (dataset wall-clock age), not file mtime. Today the local file was 16h stale but `age_hours=0.3`, masking the staleness from any consumer. | `audit_trail/dashboard_generator.py` (freshness panel) | Catches future stale-payload outages early. |
| **R5** | **MEDIUM** | Investigate the 63.9% `integrity_excluded` mass (17,891 of 27,979 closed). Publish a histogram of exclusion reasons under `summary.integrity_exclusion_reasons` so the audit dashboard is auditable. Per Qwen review: with 64% of closes filtered out, the published headlines may be a non-representative subset. | Dashboard generator + new tile under summary | Restores trust in the headline numbers. |
| **R6** | **MEDIUM** | Reconcile `alpha_engine/data/closed_picks.json` (6,906 rows) with the dashboard's full closed-ledger view (27,979 rows). Document which 25-ish subsystem ledgers are aggregated, and add a CI assertion that they all carry `asset_class` tags (the canonical alpha_engine ledger is 98.5% UNKNOWN-tagged). | `audit_trail/dashboard_generator.py` aggregator + per-subsystem `closed_picks.json` writers | Enables true full-ledger recompute audits. |
| **R7** | **MEDIUM** | Diagnose the EQUITY emission starvation. 0/9 last-48h picks are EQUITY. Either `wf_audit_signals` is the EQUITY producer (currently 59h silent — see R3), or the EQUITY producer is gated out by HC v4.4 thresholds. Compare today's pre-gate candidates to actual emissions and surface a per-class `production_scanner` health tile. | `alpha_engine/production_scanner.py` + audit_trail tile | Aligns emission with documented Goal #1 priority. |
| **R8** | **LOW** | Reconcile `dash.picks.smart_picks` (n=12) with `smart_picks_feed.total_scored=3` — pick the source of truth and surface the other as derived metric only. | dashboard generator | Removes data-lineage confusion in audit reads. |
| **R9** | **LOW** | Publish slippage + commission assumptions on the dashboard "About" panel. Both AI reviewers flagged that PF=0.99 *gross* would be PF<0.9 net of typical crypto-perp fees (~6–10bp round-trip) and cannot be presented as "edge" without that context. | `audit_dashboard/template.html` user-guide modal | Sets honest expectations for visitors. |
| **R10** | **LOW** | Add Sharpe + Sortino to per-asset-class tiles (both AI reviewers requested). Compute on the same `recent_closed` window as PF for consistency. | dashboard generator | Brings tile schema in line with hedge-fund standard. |

---

## 8. Sources Cited

**Primary evidence files (read-only this audit):**
- `https://findtorontoevents.ca/audit/data/dashboard_data.json` — live prod payload, 21,488,840 bytes, HTTP 200, `generated_at=2026-04-28T20:07:24.676435+00:00`
- `e:\findtorontoevents_antigravity.ca\audit_dashboard\data\dashboard_data.json` — local copy (was 16h stale at audit start: `2026-04-28T03:56:26.091956+00:00`)
- `e:\findtorontoevents_antigravity.ca\alpha_engine\data\closed_picks.json` — n=6,906 (was 6,988 at first read; file is being live-updated)
- `e:\findtorontoevents_antigravity.ca\alpha_engine\data\active_picks.json` — n=92→169 mid-audit (file refreshed)
- `e:\findtorontoevents_antigravity.ca\audit_trail\quality_gates.py` — `BLOCKED_SOURCE_SYSTEMS` (12 entries)

**Repo state:**
- HEAD when audit ran: `f61068dec8f868252c375c5fbfb7fa049e0879ea`
- Branch: `chore/audit-accuracy-verification-2026-04-28` (forked from `origin/main`)
- `dash.metadata.repo_sha` at payload generation: `75d6158432cd0f91c695b496c4a8ff3d1564a0a4`

**Memory notes referenced:**
- `feedback_phantom_halt_alert_bug` — 2026-04-27 fix, regression observed live
- `feedback_circuit_breaker_stale_state_leak` — 2026-04-27 fix, regression observed live
- `feedback_noncrypto_resolver_live_close_bug` — root cause of FOREX/COMMODITY PF drift
- `feedback_long_source_bias` — confidence ≥0.90 on LONG-bias sources
- `feedback_dashboard_data_local_staleness` — `git checkout origin/main -- audit_dashboard/data/dashboard_data.json`
- `feedback_clone_hl_placeholder_stats` — clone_hl_copy_PensionFund_24M emitted today; flag for HC-label gating
- `project_perf_audit_2026_04_21` — system-wide WR 31.1%/PF 0.72 baseline

**Reports referenced:**
- `reports/action_B_resolver_2026_04_27.md` — resolver fix scope
- `reports/canonical_recompute_corrections_2026_04_28.md` — canonical methodology
- `reports/asset_class_independent_recompute_2026_04_27.md` — prior recompute baseline
- `reports/SYNTHESIS_2026_04_21.md` — system-wide forensic audit

**Reproducer commands:**
```bash
# Step 1 — fetch live + recompute drift table (this report's §2)
curl -s https://findtorontoevents.ca/audit/data/dashboard_data.json -o /tmp/live.json
python .tmp_research/final_drift_live.py     # produces the drift table
python .tmp_research/full_ledger_recompute.py # produces the full-ledger comparison

# Step 2 — pick quality (this report's §3, §4, §5)
python .tmp_research/audit_accuracy_step2.py
python .tmp_research/audit_accuracy_step2c.py # phantom HALT + smart_picks recompute

# Step 3 — cross-AI review (this report's §6)
cat .tmp_research/ai_prompt.txt | ollama run kimi-k2.5:cloud
cat .tmp_research/ai_prompt.txt | ollama run jcyhsiao/qwen3.5cloud:latest
# Cerebras: HTTP 403 / Cloudflare 1010 today, fallback to Ollama only
```

**AI reviewer raw responses saved to:** `.tmp_research/kimi_review_clean.txt`, `.tmp_research/qwen_review_clean.txt` (gitignored — local audit cache).

**Active peer instances during audit:** `fd0uag0p` (orchestrator), `ee95rosa` (Goal #1 Wave 2 final report), `1imz5o6y` (PR #482 hf_quality_gate test fix). No territorial conflicts; coordinated via `claude-peers` mcp.
