# 2026-04-30 — Empirical findings from `tools/asset_class_edge_audit.py`

First production run of the audit script merged in PR #541. Pool: 3,500 closed
rows, 173 raw active. Source: `audit_dashboard/data/dashboard_data.json`.
Full dump in `reports/ASSET_CLASS_AUDIT_RUN_2026_04_30.md`.

## Top-line by class (closed pool)

| Class | n | WR | PF | Sum PnL% |
|---|---:|---:|---:|---:|
| CRYPTO | 1524 | 40.5% | 1.042 | +51.6 |
| FOREX | 786 | 50.9% | 1.559 | +15.9 |
| COMMODITY | 660 | 42.7% | 0.970 | -4.0 |
| EQUITY | 422 | 50.0% | 1.256 | +176.4 |
| ETF | 83 | 51.8% | 1.131 | +12.9 |
| BOND | 20 | 50.0% | 1.720 | +3.4 |

EQUITY is the dollar leader (+$176). FOREX the highest-PF class with material n.
COMMODITY barely sub-1.0 PF — entirely propped up by the COT pocket below.

## 30-day slumps (regression watch)

| Class | 30d WR | 30d PF | 250d WR | 250d PF |
|---|---:|---:|---:|---:|
| CRYPTO | 40.0% | 0.701 | 43.6% | 1.074 |
| EQUITY | 33.3% | 0.865 | 48.4% | 1.147 |
| ETF | 36.7% | 0.456 | 51.8% | 1.131 |

CRYPTO/EQUITY/ETF all degraded sharply in the 30-row window. ETF -$21 on n=30 is
the worst short-window damage. **Action:** before any HC-floor loosening on
these classes, root-cause the 30-row hits — the kill_list / banned-source filter
landed in #541 should be re-evaluated with a fresh run after kill_list expiry
sweeps.

## 30-day hot zones

| Class | 30d WR | 30d PF | 30d Sum PnL |
|---|---:|---:|---:|
| FOREX | 60.0% | 2.474 | +$1.0 |
| COMMODITY | 43.3% | 1.820 | +$13.7 |

Most of COMMODITY's recent +$13.7 is the COT SHORT pocket (see below) — kill
that, the class drags.

## Strongest strategy pockets (n>=12, PF>1)

| Class | Strategy | Dir | n | WR | PF | Sum PnL |
|---|---|---|---:|---:|---:|---:|
| COMMODITY | cftc_cot_commercial_signal | SHORT | 24 | 66.7% | 2.99 | +30.4 |
| EQUITY | rs-breakout-scout | LONG | 18 | 77.8% | 6.70 | +46.5 |
| FOREX | cta_cross_asset_tsmom | SHORT | 26 | 69.2% | 9.60 | +3.5 |
| CRYPTO | claude_ml_moderate_mut | LONG | 39 | 59.0% | 2.31 | +31.5 |
| EQUITY | Breakout Momentum | LONG | 38 | 57.9% | 1.53 | +31.1 |
| EQUITY | Bollinger MR | LONG | 58 | 44.8% | 1.31 | +25.1 |
| FOREX | non_crypto_consensus | SHORT | 84 | 58.3% | 1.53 | +0.0 |
| FOREX | forex_rsi2_mean_reversion | LONG | 219 | 48.9% | 1.40 | +2.9 |

`cftc_cot_commercial_signal` SHORT is the smoking-gun pocket — currently
scaffolded in PR #526 default-off. Production wire-in is the highest-EV pending
work item.

`rs-breakout-scout` is the EQUITY heavyweight per dollar/n/PF; promote it in HC.

## Score predictors (rank-tertile cuts)

`trust_score` is monotonic across **every** asset class with n>=83:

| Class | low WR | mid WR | high WR |
|---|---:|---:|---:|
| EQUITY | 37.1% | 48.9% | 63.8% |
| ETF | 25.9% | 57.1% | 71.4% |
| FOREX | 42.7% | 51.1% | 58.8% |
| CRYPTO | 29.9% | 39.6% | 52.0% |
| COMMODITY | 42.7% | 36.8% | 48.6% (non-monotonic mid) |

`strat_fwd_wr` is the single strongest per-class predictor:

| Class | low WR | high WR | spread |
|---|---:|---:|---:|
| EQUITY | 26.4% | 72.3% | 45.9pp |
| ETF | 22.2% | 78.6% | 56.4pp |
| CRYPTO | 27.4% | 53.0% | 25.6pp |
| FOREX | 42.4% | 59.9% | 17.5pp |

`confidence` is **inverted** on ETF and **partially inverted** on CRYPTO:

| Class | low conf WR | mid WR | high WR |
|---|---:|---:|---:|
| ETF | 77.8% (PF 2.84) | 17.9% (PF 0.27) | 60.7% (PF 1.32) |
| CRYPTO | 44.5% | 40.6% (PF 1.32, +$100) | 36.4% (PF 0.92, -$43) |
| EQUITY | 50.7% (PF 1.42) | 41.1% (PF 0.93) | 58.2% (PF 1.46) |

ETF's "low-confidence-wins" pattern is the most extreme: 77.8% WR on the bottom
tertile vs 17.9% in the middle. **Action:** for ETF ranking, INVERT
`confidence`; for CRYPTO, weight it neutrally or negatively above the median.

## Active mix vs closed-pocket health

| Class | Active raw | Top active strategy (n) | Closed pocket health |
|---|---:|---|---|
| CRYPTO | 118 | enhanced_ml_A_xgboost (24) | NOT in top closed pockets — needs n>=12 close-out check |
| EQUITY | 25 | regime_terminal (9) | NOT in top pockets either |
| FOREX | 14 | non_crypto_consensus (7) | matches top pocket (n=84/58.3%/PF 1.53) |
| COMMODITY | 7 | non_crypto_consensus (4), cftc_cot (3) | COT in top pocket; non_crypto_consensus mixed |

The CRYPTO active book is heavily concentrated in `enhanced_ml_A_xgboost`
(24/118 = 20%) but that strategy isn't in the top closed pockets — likely
because closed n is below the 12-row floor or PnL is negative. **Action:**
re-run audit with a min-n-of-1 view filtered to active-book strategies to
verify whether the live concentration matches realized edge.

## UEPS / PEAD status

- `ueps_picks.generated_at`: 2026-04-30T01:25 UTC
- `ueps summary`: 30 long_picks, 0 swing, 0 short
- `active long_term_value` rows: **0** — UEPS picks not flowing into the active
  ledger. Cron emits the JSON but downstream sync still missing.
- `active PEAD-like` rows: **0**; closed PEAD-like rows: 8 (`post-earnings-rev-scout`).

Two production gaps still open:

1. **UEPS active sync** — JSON exists, ledger empty.
2. **PEAD live wiring** — 8 closed rows from `post-earnings-rev-scout` proves
   the strategy can run; no active rows means the cron isn't fired during
   market hours, OR the resolver isn't tagging them PEAD-like.

## Recommended next moves (highest-EV first)

1. **Wire `cftc_cot_commercial_signal` SHORT to production** (PR #526 default-on
   for COMMODITY only). Single-pocket EV: PF 2.99, WR 66.7%, n=24, +$30.4.
2. **ETF confidence INVERT in HC-gate** (low-conf → boost; high-conf → demote).
   77.8% vs 17.9% spread on n=27/28.
3. **Promote `rs-breakout-scout`** in EQUITY HC (n=18, 77.8% WR, PF 6.70).
4. **Investigate CRYPTO `enhanced_ml_A_xgboost`** — 20% of active book, missing
   from top closed pockets.
5. **UEPS active-ledger sync** — JSON-to-ledger bridge missing; JSON is fresh.
6. **PEAD live cron** — `post-earnings-rev-scout` exists in closed pool but
   produces zero active rows.

Out of scope here, queued for later: HMM regime live-wire, FOREX A/B threshold
renegotiation (PR #531 verdict was REJECTED on unachievable PF>5 bar).
