# Crypto signal confluence analysis

**Generated:** 2026-03-28  
**Data source:** `audit_trail/data/dashboard_payload.json`  
**Payload timestamp (UTC):** `2026-03-28T22:23:38.572787+00:00`

> **Snapshot note:** Tables and counts below match this payload cut. `dashboard_payload.json` is refreshed by your audit pipeline; for **live** numbers run `python tools/analyze_crypto_signal_window.py --hours 3`.

## Executive summary

This report analyzes **resolved crypto picks** (`asset_class == CRYPTO`) whose **`closed_at`** falls in the **3 hours before** the payload’s `generated_at`. The goal is to relate **win rate** to **agreement count**, **composite score**, and (where present) **RSI** and **volume_ratio**.

| Metric | Value |
|--------|------:|
| Trades in window | 52 |
| Wins (TP) | 28 |
| Losses (SL) | 24 |
| **Win rate** | **53.8%** |

For comparison, **all crypto closes in the prior 24h** in the same payload: **773** trades, **~60.0%** win rate (463W / 309L, 1 other).

## Metadata gaps (actionable)

| Field | Finding |
|-------|---------|
| `rsi_at_entry` | Missing on **51/52** rows in the 3h window — correlation with RSI **not** estimable from this slice. |
| `volume_ratio` | Missing on **51/52** rows — no volume edge measurable here. |
| `confluence_score` | Often null; analysis used **`score`** as the practical confluence proxy where confluence was absent. |

**Implication:** Outcome attribution should **persist RSI and volume_ratio at entry (and optionally at close)** on every resolved row so future windows can reuse the same methodology without sparse buckets.

## Win rate by `agreement_count` (3h window)

Buckets aggregate the integer `agreement_count` from each closed pick.

| Bucket | Wins | Losses | Win rate |
|--------|-----:|-------:|---------:|
| 0 | 5 | 1 | **83.3%** |
| 1–2 | 4 | 8 | 33.3% |
| 3–4 | 5 | 13 | **27.8%** |
| 5+ | 14 | 2 | **87.5%** |

**Pattern:** A **polar** pattern — strongest results at **0** and **5+** agreeing systems; **weakest** in the **mid** bands (especially **3–4**). This is **window-specific** (small *n*); validate on rolling windows before hard-coding production filters.

## Score vs outcome (3h window)

Using `score` where present:

| Cohort | Mean `score` | *n* |
|--------|---------------:|----:|
| Winners | **46.3** | 28 |
| Losers | **39.7** | 24 |

**Pattern:** ~**6.6** point higher mean score on wins — consistent with using score as a **soft gate** (e.g. avoid trades well below the loser mean until other confluence is extreme).

## Top strategy + symbol combinations (3h window)

Pairs with at least two closed trades and perfect or near-perfect win rates:

| Strategy | Symbol | Record | Win rate |
|----------|--------|--------|----------|
| `vwap_deviation_reversion_eth_v1` | ETHUSDT | 3W / 0L | 100% |
| `vwap_deviation_reversion_sol_v1` | SOLUSDT | 2W / 0L | 100% |
| `crypto_kalman_trend_residual_reversion_v1` | BTCUSDT | 2W / 0L | 100% |
| `st_fear_greed_contrarian` | SUIUSDT | 2W / 0L | 100% |
| `claude_gainer_1h` | AERO | 2W / 0L (pair); 3W / 0L strategy total | 100% |
| `funding_momentum` | BTCUSDT | 5W / 1L | 83.3% |

**Caution:** Several cells are **very small *n***; use for **hypothesis generation** and **monitoring**, not position sizing alone.

## Cross-check: longer horizon (last 3 days)

From `reports/crypto_golden_criteria_report.md` (dashboard cohort, not identical to this script):

- **Trust tier `PROVEN`:** 58.8% WR (345 trades).
- **Track WR bucket 60+:** 70.7% WR (273 trades).
- **Score bucket 55–69:** 58.8% WR (194 trades).

Use these as **orthogonal** filters when `trust_tier` and track fields are populated.

## Recommendations

1. **Data:** Backfill and require `rsi_at_entry` and `volume_ratio` on resolution paths so confluence studies are statistically usable.
2. **Research:** Run **rolling** 3h/24h reports (see tool below) and test whether the **0 vs 5+ vs mid** agreement pattern holds; avoid a one-window overfit.
3. **Risk:** Treat **agreement_count 3–4** as a **higher scrutiny** band in this window; combine with score and trust tier before auto-execution.
4. **Monitoring:** Track **mean score gap** (win vs loss) weekly; a collapsing gap may indicate regime change.

---

## Enhancements shipped with this report

The following repository changes support **repeatable** analysis and **documentation** of the methodology.

| Item | Purpose |
|------|---------|
| `tools/analyze_crypto_signal_window.py` | CLI: load `dashboard_payload.json`, filter crypto closes by `closed_at`, print agreement/score/pair summaries; optional `--json`. |
| This file (`reports/crypto_signal_confluence_analysis_2026-03-28.md`) | Human-readable findings, gaps, and cross-references. |

### How to re-run

From repo root (requires local `audit_trail/data/dashboard_payload.json`, typically produced by your audit/dashboard pipeline):

```bash
python tools/analyze_crypto_signal_window.py --hours 3
python tools/analyze_crypto_signal_window.py --hours 24
python tools/analyze_crypto_signal_window.py --hours 3 --json
```

### `closed_at` parsing

The tool normalizes timestamps that end in `EST` / `EDT` to fixed offsets for parsing, in addition to ISO `Z` timestamps.

---

## Raw JSON summary (machine-readable)

```json
{
  "summary": {
    "analysis_period": "last 3 hours (UTC) before payload generated_at",
    "payload_generated_at": "2026-03-28T22:23:38.572787+00:00",
    "total_signals": 52,
    "win_rate": "53.8%"
  },
  "high_performers": [
    "vwap_deviation_reversion_eth_v1 + ETHUSDT — 100% (3W/0L)",
    "funding_momentum + BTCUSDT — 83.3% (5W/1L)"
  ],
  "confluencemetricinsights": {
    "signal_agreement": "Polar effect: agreement 0 and 5+ strongest; 3–4 weakest in-window.",
    "rsi": "Sparse in 3h window; not usable for correlation.",
    "volume": "Sparse; not usable for correlation.",
    "other_metrics": "Mean score ~6.6 higher on wins vs losses."
  }
}
```
