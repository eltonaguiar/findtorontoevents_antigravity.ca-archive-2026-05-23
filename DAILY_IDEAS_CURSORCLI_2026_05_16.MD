# Daily Ideas - Cursor CLI - 2026-05-16

## Session Focus

Goal #1: prove a statistically usable edge per asset class for `/audit`, with strict no-placeholder evidence and real sizing discipline.

## Chat Log

- User asked whether Graphify or AgentMemory is better for cross-PC session memory while censoring secrets.
- Recommendation: use AgentMemory-style shared session memory for cross-PC continuity; use Graphify for codebase navigation and relationship queries. Secret censoring belongs in the memory write/sync layer, not in the code graph.
- User then asked to continue the asset-class edge work toward real-money-grade filters.
- Loaded current audit evidence from `audit_dashboard/data/dashboard_data.json` and strategy evidence from `alpha_engine/data/strategy_performance.json`.
- Inventory found `audit_dashboard` has the verdict-grade payload; `audit_hyrotrader` has no JSON/CSV files in this repo snapshot.
- Wrote a strict weekly report and a reusable strict JSON generator.

## Findings

- Freshness preflight passed: dashboard payload generated at `2026-05-16T04:04:25.838063+00:00`.
- `EQUITY` is the only current class clearing the strict filter gate:
  - n=425
  - WR=51.5%
  - PF=1.56
  - expectancy=0.90
  - OOS WR=62.2%
  - worst fold WR=42.5%
  - preferred strategy label: `Classic Momentum`
- `COMMODITY` has excellent headline stats but remains research-only because concentration is flagged around `CT=F` and readiness sizing is blocked.
- `ETF` is research-only because PF=1.32 is below the 1.5 Tier 2 threshold.
- `CRYPTO` is research-only class-wide because WR=46.5%, PF=1.31, readiness sizing is blocked, and worst-fold behavior is weak.
- `FOREX`, `BOND`, and `FUTURES` are not sizeable under the strict gate.
- Quarter-Kelly on class stats gave `EQUITY` $462.50 per $10k account, but the performance charter swing cap limits operational size to $100 per $10k account.
- Current `dashboard_data.json` reports `picks.active` as 0, so the correct live action is cash unless a fresh open pick appears matching the strict filter.

## Files Created

- `reports/weekly_filter_strict_20260516T051032Z.md`
- `reports/strict_filters_latest.json`
- `tools/filter_generator.py`
- `updates/2026-05-16-strict-filter-generator.md`

## Verification

```powershell
python -m py_compile tools/filter_generator.py
python tools/filter_generator.py --asset-class EQUITY
python tools/filter_generator.py --output reports/strict_filters_latest.json
python -c "import json; from pathlib import Path; p=Path('reports/strict_filters_latest.json'); d=json.loads(p.read_text(encoding='utf-8')); verdicts={x['asset_class']:x['verdict'] for x in d['filters']}; assert verdicts.get('EQUITY') == 'FILTER_READY_SMALL_SIZE'; assert all(v == 'RESEARCH_ONLY' for k,v in verdicts.items() if k != 'EQUITY'); print(verdicts)"
```

Result: only `EQUITY` passed; every other class remained `RESEARCH_ONLY`.
