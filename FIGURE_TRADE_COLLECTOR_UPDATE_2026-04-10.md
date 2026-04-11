# Figure Trade Collector Update

## Status

Implemented a new multi-source collector at `scripts/figure_trade_collector.py`.

## What It Does

- Collects politician/public-figure trade disclosures from Capitol Trades.
- Collects insider trade disclosures from OpenInsider.
- Uses SEC EDGAR as enrichment and fallback when ticker/CIK mapping is available.
- Uses Scrapling as an optional fetch fallback when direct requests or HTML parsing are brittle.
- Normalizes output into a single schema and writes JSON and CSV from the CLI.

## Validation

- Editor diagnostics: clean.
- Python compile check: passed.
- Smoke test: passed with `--target ticker:DJT`.

## Smoke Test Output

- JSON: `tools/data/figure_trade_collector_smoketest.json`
- CSV: `tools/data/figure_trade_collector_smoketest.csv`
- Result observed: 1 normalized OpenInsider record for DJT.

## Notes

- This was added as a standalone script in `scripts/` to match existing insider/congress tracker patterns and avoid coupling it into ranking or dashboard code prematurely.
- Capitol Trades and OpenInsider are public HTML sources, so the parser is intentionally layered and tolerant.

## Suggested Follow-Ups

1. Add a `run_all.py` entrypoint or flag.
2. Add conviction scoring/ranking on top of normalized records.
3. Add response caching to reduce fragility and repeated network cost.