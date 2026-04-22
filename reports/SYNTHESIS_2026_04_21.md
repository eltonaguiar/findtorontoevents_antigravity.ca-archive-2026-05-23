# Performance Forensic — 2026-04-21

> **CORRECTION 2026-04-21 (after re-audit of all 3 cycle10 kill candidates):**
>
> - ~~`non_crypto_consensus`~~ **LEAVE** — unit-bug victim. True WR **51.7%** (46W/38L/5E), PF ≈1.23. See `reports/NON_CRYPTO_CONSENSUS_INVESTIGATION_2026_04_21.md`.
> - `st_fear_greed_contrarian` **KILL confirmed.** CRYPTO uses integer-percent units; the `>0.01` threshold is a no-op there. 24.6% WR is real. 154/627 wins. Cumulative –358.82%. Exit reasons: 345 EXPIRED, 260 SL_HIT, 22 TP_HIT. Ollama consensus holds.
> - ~~`cta_commodity_momentum_term`~~ **LEAVE** — unit-bug victim. COMMODITY `pnl_pct` stored as fractions (max winner 0.0287); the `>0.01` threshold only catches 4/45 rows. True WR via status enum is **37.8%** (17/45). 44/46 force-closed → TP/SL calibration issue, not dead strategy.
>
> See `reports/CYCLE10_KILL_CANDIDATES_REAUDIT_2026_04_21.md`. **Net: only 1 of the 3 cycle10 kill candidates survives re-audit.** The 9-model Ollama consensus was fed polluted metrics on 2 of 3 strategies.
>
> **Root cause:** `.planning/cycle10/results.json` used `pnl_pct > 0.01` as a WR threshold + unnormalized `sum(pnl_pct)` across mixed-unit rows. Worse: the aggregator script is not on disk (ephemeral prior-agent scratch job; no `*.py` references to its unique JSON keys anywhere in repo). There's also a **writer-side** unit bug — one SI=F pick in integer-% units while sibling rows are fractional — suggesting pnl_pct encoding isn't consistent across write paths.
>
> Other audit findings (HALT enforcement bypass, FW_WR gate bypass, LONG-bias on red BTC, quan_engine_scalp direction flip, HyroTrader SL discipline) use independent data sources (dashboard status enum, screenshot evidence, hyro_pick_performance.json) and stand.

Synthesis of parallel investigations: trace of 6 losing paper trades, pick classification (yesterday+today), HyroTrader prop-firm sim, mutation analysis, and Ollama Cloud multi-model diagnosis.

## Headline

System-wide PnL is net-negative: **3,500 closed trades, 31.1% WR, PF 0.72, –$1,134 realized**. Small recent bounce (48h +$111 at 39.3% WR). The losing paper account in the screenshot (`HIGHFWWRABV55_SCOREABOVE50_V4`) bled –$18.27 on 6 losing CRYPTO LONGs 2026-04-18 that our own data had flagged as below the filter bar — **the FW_WR/SCORE gate was not enforced at execution time**.

---

## 1. Screenshot trace — 6 losing CRYPTO LONGs (2026-04-18 04:36–07:07 UTC)

All 6 (LINK, XRP, OP, ARB, SUI, DOGE) had matching LONG picks in our dashboard. Three pieces of evidence point to the same root cause:

- **Filter bypass.** Only 4 of 16 in-window LONG source-picks on these symbols passed `fw_wr>55 AND score>50`. Yet the paper account filled all 6 anyway. The account's filter ran on stale/global stats or was overridden at execution.
- **LONG-bias leak.** 10/16 of the LONG picks came from `claude_gainer_st/st_atr_vol_breakout` on OP & ARB at `fw_wr=37.7` — well below the 55 bar. Memory flag `feedback_long_source_bias.md` already specified this source as LONG-biased and reject-on-red-BTC-4h; it wasn't enforced.
- **Reachable SHORT ignored.** `luxalgo_filters/luxalgo_confluence` emitted **SHORT** on LINK/XRP/SUI at 14:46 UTC on 4-17 that won **+2.44% / +2.31% / +3.69%**. The paper account took the opposing LONGs 10-14h later.
- **HALT alert ignored.** Same dashboard snapshot had `performance_alerts[].DAILY_LOSS CRITICAL, unrealized PnL –126.79% across 406 picks, action=HALT`. Execution proceeded.
- **Even compliant picks lost.** XRP at `fw_wr=81.8, score=70, conf=0.818` (battleground/drawdown_recovery_rsi_xrp) still lost –1.33%. SUI at `fw_wr=55.1` still lost –2.06%. Meeting the bar didn't prevent the loss — **calibration failure in the bar itself**.

## 2. Yesterday + today picks (2026-04-20 & 2026-04-21)

94 picks total (16 + 78), 14 HIGH-CONVICTION (HC: `confidence≥0.85 OR elite_grade=A OR kelly_tier=HIGH`).

| Set | n resolved | WR | PF | Total PnL% | Avg/pick |
|---|---:|---:|---:|---:|---:|
| FULL | 43 | 44.2% | 0.71 | –7.28% | –0.17% |
| **HC only** | 4 | **75%** | **4.50** | **+2.13%** | **+0.53%** |

HC edge = **+0.70pp per pick**. Small n but direction is clean. Contrast with the "super signals at 0.99 confidence → 17–23% WR symbols" pattern from dashboard — that's historical confidence pollution. **On fresh picks, HC gate is adding value; on the full history, confidence is anti-signal.** Two different populations — likely because HC picks on fresh signals use `kelly_tier` + `elite_grade` whereas the dashboard super-signals use raw `confidence`.

**Source system breakdown (04-20 + 04-21):**
- Best: `regime_terminal` 3/3 solid (+$2.74 — all EQUITY/FX: IONQ, MSFT, NZDUSD)
- Worst: `forex_copy_trader` 2 bad / 1 solid on 9 picks (–$4.25 — PL=F, USDCHF=X SL, ZW=F SL)
- Dragger: `ml_enhanced_DYDXUSDT_15m_D` 2/2 bad (–$4.47)
- Concentration: `multi_asset_copytrader` 29/78 today = 37% in one source

**Asset class by class (today+yesterday):**
- COMMODITY: **0/4 WR, –$3.96** — probation candidate
- CRYPTO: 44.8% WR, –$3.95 (43% of volume, dragging)
- EQUITY: 67% WR, +$2.42 (bright spot, small n)
- FX: 1/1 loser (USDCHF=X SL hit)

## 3. HyroTrader prop-firm simulation (458 CRYPTO trades, 30d)

**Verdict:**
- **Phase 1 PASS** at 0.25%, 0.5%, 1%, and 2% risk *if you stop at graduation*
- **Hold-through-window FAILURES** at all ≥0.5% risk tiers:
  - 2% risk dies 2026-03-31 (daily DD breach)
  - 1% risk dies 2026-04-13 (daily DD breach)
  - 0.5% risk dies 2026-04-17 (trailing DD breach, –7.62% day from 14-loss cluster)
- **Phase 2 trivially PASSES** at all risks
- **The killer is SL discipline: 51.7% of loss trades overshoot stop by >1.5R** (many TRX rows show raw_R of –25 to –38). On live fills with slippage this is unrecoverable.

**What'd unblock it:**
1. Hard-cap to **0.5% risk per trade, 3 trades/day max** (matches `playbook.risk_per_trade_pct_account: 0.50` in config)
2. Blacklist: TRXUSDT entirely, `ml_enhanced_INJUSDT_15m_D_ensemble_stack`, `ml_enhanced_JTOUSDT_1d_B_lightgbm` (biggest drainers)
3. **Enforce actual SL on execution** (the 51.7% overshoot rate means stops aren't being fired or slippage is unbounded)
4. Kill-switch after 2 daily losses
5. Counterfactual: excluding just TRX + INJ, Phase 1 runs +33.2% peak instead of +21.2%

## 4. Mutation analysis (3-axis, closed picks)

Direction flips found — strategies that are systematically better one side than the other:
- `quan_engine_scalp` (4,713 trades CRYPTO): LONG 28.5% WR / **SHORT 50.4% WR** — 22pp spread. **Flip to SHORT-only or add regime-gate.**
- `quan_engine_swing` (109 trades): LONG 26% / **SHORT 60%** — 34pp but n=5 SHORT (weak signal)

Symbol allowlist candidates:
- `quan_engine`: BNB 51.7% / TRX 50% / XRP 50% (keep) vs MATIC 0% / ONDO 22% / SOL 27% (blocklist)
- `rapid_fire`: ENJ 100% (n=7) vs UUSDT 0% (n=27) / ESPUSDT 0% (n=5) — blocklist UUSDT/ESPUSDT immediately

## 5. Ollama Cloud multi-model diagnosis — Batch 1 (4/5 models)

Models that responded: `gpt-oss:120b-cloud`, `deepseek-v3.1:671b-cloud`, `qwen3-coder:480b-cloud`, `glm-4.6:cloud`. **`kimi-k2-thinking:cloud` hit a 500 Internal Server Error** (retry batch running). Full responses archived in `reports/_ollama_responses_2026_04_21/*.md`.

### Consensus (all 4 models agree)

1. **Stop-loss discipline is a top-2 fix.** The 51.7% >1.5R SL overshoot rate from HyroTrader is the single most-cited root cause. Prescription converges on: hard 1.2–1.5R cap + auto-cancel on breach. Expected lift +3–7pp.
2. **Kill `non_crypto_consensus` immediately** (0% WR, 88 trades, no economic impact). No dissent. Easy kill.
3. **BTC 4h regime gate for the 7 LONG-only sources** (luxalgo, dna_winner, ml_enhanced_* variants). Trigger specifics differ — RSI<35 (gpt-oss, glm-4.6), EMA-200 slope<0 + ATR>2% (deepseek), 20-period SMA cross (qwen3-coder) — but the shape is identical: zero-weight LONG-only sources in red BTC, keep short-capable and EQUITY live. Expected lift +4–6pp crypto-specific.
4. **Confidence paradox = stale historical pollution + fresh signals still work.** Unanimous diagnosis. Fix: daily rolling recalibration (30d window), Bayesian posterior with decay (λ=0.9 or α=0.15), cap at 0.95 for symbols with historic WR<30%.
5. **Surgical fixes, not rebuild.** All 4 flag EQUITY's 67% WR as the bright spot worth preserving; architectural rebuild would discard working code. Only defaulted-to-rebuild if 60-day milestones miss.

### Contrarian takes (worth flagging)

- **`gpt-oss:120b`** keeps COMMODITY at full weight ("neutral, no change") — *disagrees* with the other 3 models and our own recon (0/4 WR yesterday+today). Treat as minority view; commodity probation is warranted.
- **`deepseek-v3.1:671b`** ranks stop-loss execution as the *standalone* #1 fix — "even a 50% WR strategy fails with poor risk control". Others bundle it with other fixes; deepseek argues it's sequenced first.
- **`glm-4.6`** advocates full termination of `st_fear_greed_contrarian` rather than demote-to-SHORT-only. Rationale: "signal is fundamentally flawed" (backtest artifact). Others propose stepwise demotion first.
- **`qwen3-coder:480b`** is the only model that explicitly addresses the `multi_asset_copytrader` 37% concentration risk ("monitor oversubscription risk"). Worth adding to fix list.

### Consensus 30-60-90 recovery plan

| Horizon | WR target | Action items (agreed by ≥3 models) |
|---|---:|---|
| **30 days** | ≥38% | Kill `non_crypto_consensus`; demote/kill `st_fear_greed_contrarian`; enforce 1.5R SL cap; activate BTC 4h regime gate |
| **60 days** | ≥42%, PF ≥1.0 | Deploy daily confidence recalibration; blocklist symbols (EURJPY, HG=F, AVAXUSDT, MATICUSDT, TRXUSDT, UUSDT, ESPUSDT); launch SHORT-only crypto scalp cloned from quan_engine_scalp SHORT |
| **90 days** | ≥45%, PF ≥1.2 | Rebalance risk: 50% equity / 30% commodity (filtered) / 20% vetted crypto; retire any source with 90d WR<30% |

### Batch 2 (5/6 additional models)

Successes: `kimi-k2.5:cloud`, `cogito-2.1:671b-cloud`, `deepseek-v3.2:cloud`, `glm-5:cloud`, `minimax-m2:cloud`. **`kimi-k2:1t-cloud` also hit a 500 error — both kimi-family (k2 non-thinking + k2-thinking) are failing; k2.5 works. That's likely a real API issue on those two model endpoints, not usage-limit.**

**Total responses: 9/11 models succeeded. Consensus hardened:**

| Agreement | Count | Position |
|---|---:|---|
| Stop-loss enforcement is top-2 fix | 9/9 | Hard 1.0–1.5R cap + auto-cancel on >1.2R slippage |
| Kill `non_crypto_consensus` | 9/9 | Dead signal, 0% WR, no dissent |
| Kill or demote `st_fear_greed_contrarian` | 9/9 | 5 models say kill outright; 4 say demote-to-SHORT with symbol filter |
| Surgical, not rebuild | 9/9 | EQUITY 67% WR is the preserved bright spot |
| BTC 4h regime gate for 7 LONG-only sources | 9/9 | All zero-weight when red |
| Confidence = stale historical pollution | 9/9 | Rolling 7-30d recalibration, cap at 0.35-0.95 |

**New concrete ideas from batch 2:**

- **`glm-5` forensic math**: At 31.1% WR + PF 0.72, avg_win/avg_loss = **1.59R**, per-trade expectancy = **–0.19R**. The 51.7% SL overshoot worsens the denominator — every R over 1.5 is "pure cost." This is the mathematical proof the system can't break even at current risk posture without either ≥45% WR or stop discipline.
- **`glm-5` HALT hardcode**: The April 17 `DAILY_LOSS CRITICAL, action=HALT` alert sat in the dashboard while execution took 6 more losing LONGs. **Hardcode HALT into the execution engine** — not just a flag — before anything else. Read-side enforcement is the primary attack surface.
- **`deepseek-v3.2` edge_score formula**: `edge_score = WR_30d × (1 − max_drawdown_30d)`, accept only edge_score > 0.3. Concrete single-number gate.
- **`minimax-m2` WR-lift arithmetic**: Killing `st_fear_greed_contrarian` alone lifts system WR from 31.1% → ~32.5% (+1.4pp), just from removing 627 toxic trades at 24.6%. Easy baseline floor.
- **`kimi-k2.5` exchange-level stops**: Don't rely on in-code stop logic — push stops to the exchange API (`stopLoss` parameter), reject fills with projected slippage >0.3R. This bypasses the "ignored stop" class of failure entirely.

**Contrarian takes (minority views)**:

- **Ramp vs hard-switch** on regime transitions: `glm-4.6` says hard-switch ("thrashing better than bleeding"); `deepseek-v3.2`, `minimax-m2` say 4-hour linear ramp. Unresolved — A/B worth testing.
- **SMA period** for BTC 4h gate: 7 models say 20-period, `cogito-2.1` says 50-period, `deepseek-v3.1` wants EMA-200 + ATR filter. Bias: 20-period SMA is the plurality.
- **st_fear_greed_contrarian** treatment: `gpt-oss` + `qwen3-coder` + `cogito-2.1` advocate stepwise demote-to-SHORT-only with symbol allowlist; `glm-4.6` + `glm-5` + `kimi-k2.5` + `minimax-m2` + `deepseek-v3.1` + `deepseek-v3.2` say kill outright (6:3 kill majority).

---

## Consensus next actions (pre-Ollama)

From the 4 completed investigations, these actions are supported by multiple axes of evidence:

| # | Action | Supported by | Risk |
|---|---|---|---|
| 1 | **Enforce FW_WR≥55 AND SCORE≥50 gate at execution time** (not just at pick-generation) | Screenshot trace — 12/16 picks bypassed this bar | Low, gate already defined |
| 2 | **Reject `claude_gainer_st` LONGs when BTC 4h is red** | Screenshot trace + memory `feedback_long_source_bias.md` | Low |
| 3 | **Honor `action=HALT` from performance_alerts** — pause execution, not just flag | Screenshot trace (HALT alert active during –$18 bleed) | Low |
| 4 | **Flip `quan_engine_scalp` to SHORT-only (or add regime gate)** | Mutation analysis — 22pp direction spread over 4,713 trades | Medium — requires MUTATION_THREE_AXIS_PROTOCOL sign-off per CLAUDE.md |
| 5 | **Blocklist MATICUSDT, UUSDT, ESPUSDT, TRXUSDT** across applicable systems | Mutation analysis + HyroTrader sim | Low |
| 6 | **Put COMMODITY asset class on 24h probation** | Yesterday+today = 0/4 WR | Low |
| 7 | **HyroTrader: drop to 0.5% risk/trade + enforce SL + 2-daily-loss kill switch** | Prop-firm sim — passes Phase 1 cleanly at 0.5%, blows up at ≥1% | Medium — config change, not code |

The confidence-calibration paradox (same field is anti-signal historically but positive-edge on fresh picks) is the key open question for Ollama to diagnose.

---

## Final prioritized action list (9-model + 4-agent consensus)

These are ranked by agreement strength × expected WR impact × implementation speed. Every item is cited to at least two independent axes of evidence.

### Tier 1 — this week (near-unanimous, low-risk)

1. **Hardcode HALT into execution engine.** If `performance_alerts[].action=HALT` is present, execution engine must refuse to fill until cleared. Evidence: screenshot trace (April 17 HALT ignored + 6 losing fills) + glm-5 explicit callout. Difficulty: low. Expected lift: prevents the worst-case day.
2. ~~**Kill `non_crypto_consensus`.**~~ **STRUCK** — true WR 51.7%, PF ≈1.23 (cycle10 unit-bug victim). Do NOT blocklist. Investigation: `reports/NON_CRYPTO_CONSENSUS_INVESTIGATION_2026_04_21.md`.
2a. **Kill `st_fear_greed_contrarian`** (KILL survives re-audit). 24.6% WR on 627 CRYPTO LONG trades is real (CRYPTO uses integer-% units, threshold bug doesn't apply). Exit breakdown: 345 EXPIRED, 260 SL_HIT, 22 TP_HIT. Cumulative –358.82%. Evidence: cycle10 (validated) + dashboard status enum + 9/9 Ollama. Difficulty: trivial. Expected lift: +1.4pp system WR per minimax arithmetic.
2b. ~~**Kill `cta_commodity_momentum_term`.**~~ **STRUCK** — true WR 37.8% (not 8.7%). COMMODITY `pnl_pct` stored as fractions. The real issue is 44/46 force-closed trades → TP/SL calibration wrong, not strategy broken. Do NOT blocklist; re-calibrate TP/SL for fractional-unit asset classes.
3. **Kill or demote `st_fear_greed_contrarian` to SHORT-only + symbol allowlist.** 6/9 models say kill outright; 3/9 say stepwise demote. Evidence: 627 trades @ 24.6% WR = –$358.82. Difficulty: trivial. Expected lift: +1.4pp (minimax arithmetic confirmed).
4. **Enforce FW_WR≥55 AND SCORE≥50 at execution, not just at pick-generation.** Evidence: screenshot trace (12/16 picks bypassed), calibration failure (picks that met bar still lost), **exec-path verification 2026-04-21** (grep confirmed `dashboard_hc_rules` has zero imports from `paper_trading/` or `alpha_engine/` — HC gate runs at dashboard-render time only; peer's fresh FOREX calibration at commit `4c7e67d438` tunes the dashboard gate, not the paper exec gate, so this fix is still needed regardless). Difficulty: low (gate logic exists in `tools/dashboard_hc_rules.py`, needs re-wiring to `paper_trading/portfolio_manager.py:116`).
5. **Reject `claude_gainer_st` LONGs when BTC 4h is red.** Evidence: memory rule `feedback_long_source_bias.md` + screenshot trace (10/16 offending LONGs came from this source). Difficulty: low.
6. **Blocklist symbols:** MATICUSDT, UUSDT, ESPUSDT, TRXUSDT, EURJPY, HG=F, AVAXUSDT, ONDOUSDT. Evidence: mutation_analysis + Ollama consensus + HyroTrader sim (TRXUSDT = $1,200 drainer alone). Difficulty: trivial.

### Tier 2 — next 2 weeks (strong evidence, medium work)

7. **BTC 4h regime gate on 7 LONG-only sources.** Trigger: BTC 4h close <20-period SMA with 0.5% hysteresis, 2-bar confirmation. Zero weight on luxalgo/dna_winner/ml_enhanced_*. Reallocate freed capital to EQUITY (bright spot) and `quan_engine_scalp` SHORT. Evidence: 9/9 Ollama + memory rule + trace evidence. Difficulty: medium.
8. **Flip `quan_engine_scalp` to SHORT-priority sizing.** Data: 4,368 LONG trades @ 28.5% WR vs 345 SHORT @ 50.4% WR, 22pp spread — the dominant CRYPTO strategy is inverted. Evidence: mutation_analysis 3-axis output. Difficulty: medium (blocked by MUTATION_THREE_AXIS_PROTOCOL sign-off per CLAUDE.md).
9. **Hard SL cap at 1.5R with exchange-level stops (not soft in-code).** Evidence: HyroTrader 51.7% SL overshoot rate + kimi-k2.5 + 9/9 Ollama. Difficulty: medium — requires execution-engine changes.
10. **HyroTrader: drop to 0.5% risk/trade, 3 trades/day max, kill-switch after 2 daily losses.** Evidence: prop-firm simulation — passes Phase 1 cleanly at 0.5%, blows up at ≥1% risk. Difficulty: config change only.

### Tier 3 — next month (higher-risk fixes)

11. **Confidence recalibration.** Replace static `confidence` with rolling 7–30d recalibration + decay (λ=0.9 or α=0.15). Cap at 0.95 for symbols with historic WR<30%. Add deepseek-v3.2's `edge_score = WR_30d × (1 − max_drawdown_30d)`, accept only >0.3. Evidence: 9/9 Ollama, full history vs fresh picks divergence. Difficulty: medium-high (model/pipeline work).
12. **Close the 166-strategy metrics tracking gap.** Can't govern what you can't measure. Evidence: cycle10 results shows 166 strategies missing from signal-producer output.
13. **Cap `multi_asset_copytrader` concentration at ≤20%** of daily picks. Currently 37% (29 of 78 today) — single-source drawdown risk. Evidence: yesterday+today classification + qwen3-coder callout.
14. **Put COMMODITY asset class on 24h probation** pending WR>35%. Evidence: 0/4 WR yesterday+today, cta_commodity_momentum_term 8.7% WR. Only gpt-oss dissented (minority).

### What I did NOT recommend (and why)

- **Full rebuild.** 9/9 Ollama models + our own recon agree: EQUITY 67% WR + recent HC gate +0.70pp/pick edge + 48h bounce (+$111) prove alpha exists. Surgical fixes are the unanimous call.
- **Abandoning the confidence field.** Fresh HC picks are positive-edge (+0.53%/pick). The field works on current data; it's historical pollution, not architectural failure. Recalibrate, don't discard.
- **Demoting all LONG sources globally.** Only LONG-only-during-red-BTC is the issue. LONG-capable sources in green regimes stay live.
