# Drift-Aware Scoring Demo -- 2026-04-22

Read-only demonstration of `alpha_engine.drift_aware_scoring` on `universal_resolved_picks.json`. Recent window = last 7 days; historical = older. Min sample 30 per side per source.

## 1. Per-source drift severity (KS test on PnL distributions)

| Source | n_recent | n_hist | mean_recent | mean_historical | Severity |
|--------|----------|--------|-------------|-----------------|----------|
| `copy_trader_intel` | 248 | 39 | -0.304% | -0.054% | urgent_retrain |
| `copy_trader_highscore` | 242 | 48 | -0.277% | +0.351% | urgent_retrain |
| `alpha_engine` | 147 | 262 | -0.770% | -0.418% | retrain |
| `dna_winner_picks` | 73 | 293 | -0.002% | +0.450% | monitor |
| `kimi_signal_tracking` | 61 | 363 | +2.484% | -0.377% | urgent_retrain |
| `aggregated_picks` | 54 | 222 | +1.092% | +0.494% | retrain |
| `quan_engine` | 254 | 732 | +1.619% | +1.634% | _none_ |
| `ml_crypto_pred` | 217 | 439 | -0.753% | -0.667% | _none_ |
| `luxalgo_filters` | 68 | 205 | +0.851% | +0.375% | _none_ |
| `stocks_competition` | 43 | 33 | +0.047% | -0.334% | _none_ |

## 2. format_drift_alert output (structured payloads)

6 source(s) crossed the monitor threshold. Below are the structured alert payloads -- caller pipes these to log/Discord/no-op as appropriate.

```json
{
  "severity": "urgent_retrain",
  "tag": "[URGENT]",
  "action": "halt_picks_pending_retrain",
  "timestamp": "2026-04-22T05:26:20.770279+00:00",
  "summary": "source=copy_trader_intel: mean shifted -0.054% -> -0.304% (n_recent=248, n_hist=39)",
  "drifted_features": [
    "pnl_pct"
  ]
}
```

```json
{
  "severity": "urgent_retrain",
  "tag": "[URGENT]",
  "action": "halt_picks_pending_retrain",
  "timestamp": "2026-04-22T05:26:20.770309+00:00",
  "summary": "source=copy_trader_highscore: mean shifted +0.351% -> -0.277% (n_recent=242, n_hist=48)",
  "drifted_features": [
    "pnl_pct"
  ]
}
```

```json
{
  "severity": "retrain",
  "tag": "[retrain]",
  "action": "schedule_retrain",
  "timestamp": "2026-04-22T05:26:20.770320+00:00",
  "summary": "source=alpha_engine: mean shifted -0.418% -> -0.770% (n_recent=147, n_hist=262)",
  "drifted_features": [
    "pnl_pct"
  ]
}
```

```json
{
  "severity": "monitor",
  "tag": "[watch]",
  "action": "watch_next_window",
  "timestamp": "2026-04-22T05:26:20.770328+00:00",
  "summary": "source=dna_winner_picks: mean shifted +0.450% -> -0.002% (n_recent=73, n_hist=293)",
  "drifted_features": [
    "pnl_pct"
  ]
}
```

```json
{
  "severity": "urgent_retrain",
  "tag": "[URGENT]",
  "action": "halt_picks_pending_retrain",
  "timestamp": "2026-04-22T05:26:20.770333+00:00",
  "summary": "source=kimi_signal_tracking: mean shifted -0.377% -> +2.484% (n_recent=61, n_hist=363)",
  "drifted_features": [
    "pnl_pct"
  ]
}
```

```json
{
  "severity": "retrain",
  "tag": "[retrain]",
  "action": "schedule_retrain",
  "timestamp": "2026-04-22T05:26:20.770338+00:00",
  "summary": "source=aggregated_picks: mean shifted +0.494% -> +1.092% (n_recent=54, n_hist=222)",
  "drifted_features": [
    "pnl_pct"
  ]
}
```

## 3. apply_drift_conservatism worked example

Sample candidate pick (would normally come from an active scanner). Applying conservatism for each severity level shows how `confidence` and `position_size_multiplier` would shrink under drift. Original dict is never mutated -- always returns a copy.

**Input:**
```json
{
  "symbol": "BTCUSDT",
  "strategy": "demo",
  "direction": "LONG",
  "confidence": 0.85,
  "score": 65
}
```

**After apply_drift_conservatism:**

| Severity | confidence | position_size_multiplier | drift_warning |
|----------|-----------|--------------------------|---------------|
| `none` | 0.850 | 1.0 | False |
| `monitor` | 0.850 | 1.0 | False |
| `retrain` | 0.595 | 0.7 | True |
| `urgent_retrain` | 0.425 | 0.5 | True |

## 4. Wiring suggestion (one paragraph)

Run this demo nightly via cron, log the alert payloads, and let scoring callers optionally consult the most-recent severity per source: `from alpha_engine.drift_aware_scoring import apply_drift_conservatism; pick = apply_drift_conservatism(pick, current_severity_for(pick['source_system']))`. Wire to Discord when traffic resumes; until then, log-only. Do NOT auto-block picks based on drift alone -- combine with the feature stability audit's HIGH-stability evidence per project memory rule 'Confidence != Edge'.
