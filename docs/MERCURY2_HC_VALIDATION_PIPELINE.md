# Mercury 2 — High-conviction validation pipeline (practical scope)

This doc maps **implemented** repo pieces to the broader Mercury / quant wishlist (typed contracts, stats, CI, Docker). It is not a promise to ship every research idea (Parquet feature stores, Grafana, Ray, etc.) unless separately scheduled.

## Implemented

| Area | Location | Notes |
|------|----------|------|
| Typed pick rows (Pydantic) | `tools/hf_pick_contracts.py` | Opt-in; `pip install -r tools/requirements-hf-validation.txt` |
| Z-test vs baseline, bootstrap WR CI, PF / Sortino on `pnl_pct` | `tools/hf_validation_stats.py` | Stdlib + `math` only |
| Enhanced closed-book report | `tools/validate_hf_by_asset_class.py` | `--json-out`, strategy slices, `--check-contracts` |
| **Dashboard JS parity** | `tools/dashboard_hc_rules.py` + `tools/validate_dashboard_parity.py` | Python mirror of `passesHighConvictionPick`; compares vs `classify_hf_conviction_tier` |
| **Tier significance** | `tools/tier_significance.py` | Bootstrap CI + z vs baseline; optional SciPy `ttest_1samp` |
| CI | `.github/workflows/validate-hf-asset-class.yml` | PR/path filters, nightly, artifact JSON |
| Docker | `tools/Dockerfile.hf-validation` | Slim image; mount repo to run validator |

## Detection & lifecycle (implemented)

| Tool | Purpose |
|------|---------|
| `tools/edge_decay_monitor.py` | Recent vs older-baseline WR per tier (`classify_hf_conviction_tier`); `--fail-on-alert` for CI gates |
| `tools/walk_forward_thresholds.py` | Exploratory score×trust×fwd grid + rolling OOS windows (stdlib) |
| `tools/tier_lifecycle.py` | Heuristic PROMOTE/HOLD/DEMOTE hints from aggregate tier stats |
| `validate_hf_by_asset_class.py` | Emits `sample_adequacy_warnings` when asset class or tier cells are tiny |
| `.github/workflows/edge-decay-check.yml` | Weekday schedule + artifact; optional `fail_on_alert` on manual dispatch |

## Data acquisition (non-crypto)

1. Export **all** closed equity / forex rows (not only HF), run `classify_hf_conviction_tier` on history — target **30+** equity / **20+** forex closes before trusting tier slices.
2. **Futures**: if total `n` stays tiny, treat tier labels as **unvalidated** (validator warns).
3. **ETF**: can be pooled with equity for coarse stats when strategies overlap.

## Suggested next steps (not auto-built)

- **Slack / Discord**: webhook step on `edge_decay_report.json` when `DECAYING` / `CRITICAL`.
- **Mercury 2 risk engine**: execution-time guards remain in `mercury2/risk_engine.py`; validation here is **offline** on closed picks.

## Commands

```bash
pip install -r tools/requirements-hf-validation.txt
python tools/validate_hf_by_asset_class.py
python tools/validate_hf_by_asset_class.py --json-out audit_trail/data/hf_asset_class_report.json --check-contracts
python tools/validate_dashboard_parity.py --json-out audit_trail/data/dashboard_hc_parity.json
python tools/tier_significance.py --json-out audit_trail/data/tier_significance.json
python tools/edge_decay_monitor.py --json-out audit_trail/data/edge_decay_report.json
python tools/walk_forward_thresholds.py --json-out audit_trail/data/walk_forward_report.json
python -m pytest tests/test_hf_validation_stats.py tests/test_hf_pick_contracts.py tests/test_dashboard_hc_rules.py -q
```
