# External Tool Bridges Update

## What Was Broken

- The existing OpenBB adapter in `data_providers/openbb_provider.py` was written against stale assumptions:
  - it told users to install `openbb-terminal` instead of the current `openbb` package
  - it defaulted crypto history to a `binance` provider that is not part of the current OpenBB crypto history docs path
  - it called `obb.news.search`, which does not match the current documented `obb.news.company` route
- The platform handoff tooling already exported Freqtrade, Jesse, and LEAN artifacts, but had no concrete Hummingbot seed payload.
- The local external-stack gap review still marked OpenBB/Hummingbot as effectively missing even though the repo now has adapter/export code.

## What I Changed

- Replaced `data_providers/openbb_provider.py` with a smaller, testable adapter that:
  - supports injected fake clients for tests
  - uses current OpenBB package/import expectations
  - normalizes OHLCV, quote, company news, and SEC/company-fact snapshots
  - keeps local technical-indicator calculation lightweight and dependency-safe
- Updated `data_providers/__init__.py` to export `OpenBBDataProvider` and `get_openbb_provider`.
- Extended `tools/platform_signal_exports.py` with a new Hummingbot export:
  - writes `tools/data/platform_exports/hummingbot_candidates.json`
  - includes `trading_pair`, `direction`, `confidence`, entry/TP/SL, and computed risk/reward
- Updated `tools/external_stack_gap_review.py` so the generated report reflects the actual repo state.
- Updated `tools/install_trading_tools.py` to install `openbb` instead of `openbb-terminal`, and removed the misleading one-line FinGPT install assumption.
- Updated `tools/migrate_to_openbb.py` examples to match the current OpenBB adapter behavior.

## Verification

- Ran unit tests:
  - `python -m pytest tests/test_external_tool_bridges.py`
  - Result: `3 passed`
- Regenerated external-tool artifacts:
  - `python tools/platform_signal_exports.py`
  - `python tools/external_stack_gap_review.py`
- Verified generated outputs:
  - `tools/data/platform_exports/export_summary.json`
  - `tools/data/platform_exports/hummingbot_candidates.json`
  - `tools/data/external_stack_gap_review.json`

## Outcome

- Repo now has concrete bridge coverage for:
  - OpenBB adapter layer
  - Freqtrade exports
  - Jesse exports
  - LEAN seed exports
  - Hummingbot controller candidates
  - vectorbt signal bridge
- FinGPT, FinRL, NautilusTrader, and AlphaCartel remain research/next-step items rather than immediate production integrations.
