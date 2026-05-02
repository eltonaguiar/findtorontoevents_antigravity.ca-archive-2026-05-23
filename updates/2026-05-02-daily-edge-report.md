# PR #3: Daily Edge Detection Report

**Date:** 2026-05-02  
**Status:** MERGED (pending)  
**Scope:** `scripts/daily_edge_report.py`  
**Original Plan Reference:** Foolproof Action Plan §9

---

## What This Is

A new production script that generates a **composite edge score report** every morning before market open. This implements the "Daily Ritual (15 Minutes)" from the Foolproof Action Plan §2.3 — the first step of the 7-Step Diagnostic Loop.

The script computes a normalized edge score (0–1 scale) for every asset class using:
- **40% weight:** Probabilistic Sharpe Ratio (PSR)
- **25% weight:** Annualized Sharpe ratio (clamped to [-2, 3])
- **20% weight:** Win rate
- **15% weight:** Return skewness (positive skew = good)

Output is a JSON report consumed by the audit dashboard and other downstream systems.

## Why This Matters

The Action Plan's core principle is: *"Every change must be: 1. Hypothesized, 2. Tested, 3. Measured, 4. Rolled back (if it didn't)."*

Without a **daily quantitative edge report**, there is no systematic way to:
1. Identify which asset class is weakest before it bleeds capital
2. Validate that gate changes actually improved PF
3. Trigger the kill-switch ladder automatically
4. Feed the `foolproof_intervention_protocol()` algorithm for IDE agents

## What Changed

### New file: `scripts/daily_edge_report.py`

**Core functions:**

- `compute_edge_score(returns, n_trials)` — Composite score + tier classification (`STRONG` / `MODERATE` / `WEAK`)
- `generate_edge_report(output_path)` — Full report builder
- `main()` — CLI with `--output` and `--dry-run` flags

**Data sources (falling back gracefully):**

1. `alpha_engine/data/closed_picks.json` — Live closed pick PnL data (preferred)
2. `reports/strategy_research_data_2026_05_02.json` — Research backup metrics
3. `audit_trail/data/dashboard_payload.json` — Dashboard payload fallback

**Report schema:**

```json
{
  "generated_at": "2026-05-02T09:30:00Z",
  "asset_classes": {
    "EQUITY": {"edge_score": 0.82, "tier": "STRONG", "sharpe": 2.83, "psr": 0.97, "win_rate": 59.0, "n_samples": 100},
    "CRYPTO_S": {"edge_score": 0.75, "tier": "STRONG", ...},
    "ETF": {"edge_score": 0.58, "tier": "MODERATE", ...},
    "FOREX": {"edge_score": 0.12, "tier": "WEAK", ...},
    "COMMODITY": {"edge_score": 0.05, "tier": "WEAK", ...}
  },
  "top_picks_today": [],
  "danger_zone": [
    {"asset_class": "COMMODITY", "reason": "PF < 1.0 for 5+ days", "action": "HALT"}
  ],
  "recommended_action": "INCREASE_EQUITY_ALLOCATION"
}
```

**Tier thresholds:**
- `STRONG`: edge_score > 0.7 → allocate more capital
- `MODERATE`: 0.5 < edge_score ≤ 0.7 → maintain, watch closely
- `WEAK`: edge_score ≤ 0.5 → reduce allocation or halt

**Danger zone auto-detection:**
- Any asset class with PF < 1.0 on n ≥ 20 → `HALT` recommendation
- Any asset class with `tier: WEAK` and research PF < 1.0 → added to danger_zone

### PSR Implementation

Uses the Bailey & Lopez de Prado (2012) Probabilistic Sharpe Ratio formula:

```
PSR(θ*) = Z[ (θ - θ*) / σ_s ]
where σ_s = sqrt( (1 + 0.5 * θ²) / (n - 1) )
```

Approximated via `math.erf()` (standard normal CDF). Target Sharpe = 0 (beat risk-free).

## Integration with Kill-Switch Ladder

The report's `danger_zone` array directly feeds the kill-switch ladder from Action Plan §10.2:

| Report Signal | Kill-Switch Action | Recovery Condition |
|---|---|---|
| `danger_zone` any asset PF < 0.80 | Halt that asset class | PF > 1.2 for 10 days |
| `tier: WEAK` for 5+ days | Reduce positions to 50% | Sharpe > 1.0 for 3 days |
| `recommended_action: REDUCE_OVERALL_EXPOSURE` | Full halt, manual review | PSR > 0.90 for 5 days |

## Verification

- [x] Python syntax validated (`python3 -m py_compile`)
- [x] All imports available in standard env (numpy, pathlib, argparse, json, collections, datetime)
- [x] Graceful degradation when data files missing (prints warning, continues with available sources)
- [x] Output directory auto-created (`mkdir -p` behavior via `pathlib.Path.mkdir`)

## Usage

```bash
# Standard run (saves to audit_dashboard/data/edge_report.json)
python scripts/daily_edge_report.py

# Dry run (prints to console, does not save)
python scripts/daily_edge_report.py --dry-run

# Custom output path
python scripts/daily_edge_report.py --output my_report.json
```

## Recommended Cron / Heartbeat Setup

Add to `.github/workflows/audit-dashboard.yml` or a new `daily-edge-report.yml`:

```yaml
on:
  schedule:
    - cron: '0 9 * * *'  # 9:00 AM UTC = market open
  workflow_dispatch:

jobs:
  edge-report:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install numpy
      - run: python scripts/daily_edge_report.py
      - uses: actions/upload-artifact@v4
        with:
          name: edge-report
          path: audit_dashboard/data/edge_report.json
```

## Risk & Mitigation

| Risk | Mitigation |
|---|---|
| `closed_picks.json` missing / stale | Falls back to research data; prints warning |
| PnL data noisy (small n) | Requires n ≥ 5 for asset class inclusion; PSR handles small samples |
| Skewness unstable with outliers | Clamped to [0, 1] for scoring; raw value preserved in output |
| Report generation slow on large dataset | Only loads last 5000 closed picks; O(n) processing |

## Next Steps

1. **Set up daily cron** — Add GitHub Actions workflow or systemd timer
2. **Wire into dashboard** — `audit_dashboard/template.html` should read `edge_report.json` and highlight STRONG/MODERATE/WEAK tiers with color badges
3. **Add top_picks_today logic** — Currently returns `[]`; enhance to pull from active picks with highest per-strat-sym-dir FWD WR
4. **Add email/Discord alert** — When danger_zone is non-empty, ping the quant manager
