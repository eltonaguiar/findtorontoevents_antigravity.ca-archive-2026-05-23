"""UEPS pick runner — emits a fresh batch of US Equity Picks for the dashboard.

Production caller for the UEPS sidecar modules (Phases 5-9). Wires:
  * alpha_engine.value_screener.ValueScreener
  * alpha_engine.short_side_screener.ShortSideScreener
  * alpha_engine.value_screener_runner (build_screener_inputs / providers)

This satisfies CLAUDE.md Wire-Up Rule for the dashboard surface — the JSON it
writes is fetched client-side by audit_dashboard/template.html into the
``#ueps-section-mount`` div (added in commit 8a9e7e8a2b).

OUTPUT: ``audit_dashboard/data/ueps_picks.json`` — the canonical artifact the
dashboard fetches at runtime. Schema:

    {
      "generated_at":   <iso8601 utc>,
      "universe_size":  <int>,
      "long_picks":     [<long_term_value pick dict>, ...],
      "swing_picks":    [<swing pick dict>, ...],
      "short_picks":    [<short pick dict>, ...],
      "summary":        {"n_long": int, "n_short": int, "n_swing": int},
    }

Why a separate path from ``alpha_engine/data/active_picks.json``:
  - active_picks.json is the live execution ledger (the existing pipeline
    writes/reads it). UEPS picks live there for paper-tracking but the
    dashboard renderer needs a SCOPED artifact so it doesn't have to
    pick-type-filter the entire active book.
  - Hourly audit-dashboard.yml regenerates index.html from active_picks.json
    via dashboard_generator.py; UEPS picks therefore still flow into the
    main pipeline. ueps_picks.json is the *additional* dashboard-scoped feed.

This script is invoked by ``.github/workflows/ueps-pick-runner.yml`` every 4h
during US market hours.

Per CLAUDE.md "Never run dashboard generators locally": this script does NOT
overwrite any HTML — it only writes a JSON artifact that the dashboard
fetches client-side.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Inline-comment wiring intent: import the existing UEPS modules + the
# value_screener_runner orchestrator so we re-use its provider abstractions.
from alpha_engine.dividend_history_fetcher import DividendHistoryFetcher
from alpha_engine.earnings_calendar_fetcher import EarningsCalendarFetcher
from alpha_engine.fundamentals_fetcher import FundamentalsFetcher
from alpha_engine.short_side_screener import ShortSideScreener
from alpha_engine.value_screener import ValueScreener
from alpha_engine.value_screener_runner import (
    DEFAULT_UNIVERSE,
    build_screener_inputs,
    fetch_market_caps_via_yfinance,
    fetch_prices_via_yfinance,
)

logger = logging.getLogger(__name__)

UEPS_PICKS_PATH = Path("audit_dashboard/data/ueps_picks.json")


def _price_provider_factory():
    """Return a per-ticker price provider that lazy-loads yfinance once."""
    cache: dict[str, float | None] = {}

    def provider(ticker: str) -> float | None:
        if ticker in cache:
            return cache[ticker]
        prices = fetch_prices_via_yfinance([ticker])
        cache[ticker] = prices.get(ticker)
        return cache[ticker]

    return provider


def run_screeners(
    universe: list[str],
    *,
    top_n_long: int = 30,
    top_n_short: int = 20,
) -> dict[str, Any]:
    """Run value + short-side screeners over `universe`, return picks payload."""
    fundamentals = FundamentalsFetcher()
    earnings = EarningsCalendarFetcher()
    dividends = DividendHistoryFetcher()
    price_provider = _price_provider_factory()

    logger.info("Fetching market caps for %d tickers…", len(universe))
    market_caps = fetch_market_caps_via_yfinance(universe)

    logger.info("Building screener inputs…")
    inputs = build_screener_inputs(
        universe, fundamentals, earnings, dividends,
        price_provider, market_caps,
    )
    logger.info("Built %d screener inputs (filtered from %d universe).",
                len(inputs), len(universe))

    long_screener = ValueScreener(
        fundamentals_fetcher=fundamentals,
        earnings_fetcher=earnings,
        dividends_fetcher=dividends,
    )
    long_picks = long_screener.screen_universe(inputs, top_n=top_n_long)

    short_screener = ShortSideScreener(fundamentals_fetcher=fundamentals)
    short_records = [(inp.ticker, inp.fundamentals, None) for inp in inputs]
    short_picks = short_screener.screen_universe(short_records, top_n=top_n_short)

    # Swing picks deferred — swing_screener requires OHLCV windows that the
    # production scanner already maintains. Plumbing that in is a follow-up
    # PR; for now we emit an empty swing list so the dashboard tab renders
    # the empty-state placeholder rather than crashing.
    swing_picks: list[dict[str, Any]] = []

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "universe_size": len(universe),
        "filtered_universe_size": len(inputs),
        "long_picks": long_picks,
        "swing_picks": swing_picks,
        "short_picks": short_picks,
        "summary": {
            "n_long": len(long_picks),
            "n_short": len(short_picks),
            "n_swing": len(swing_picks),
        },
    }


def write_payload(payload: dict[str, Any], path: Path = UEPS_PICKS_PATH) -> None:
    """Persist the payload as JSON at the dashboard-fetched path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, default=str), encoding="utf-8"
    )
    logger.info("Wrote %s (long=%d short=%d swing=%d)", path,
                payload["summary"]["n_long"],
                payload["summary"]["n_short"],
                payload["summary"]["n_swing"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--universe", nargs="*", default=None,
                        help="Override universe (default: S&P 100 baseline)")
    parser.add_argument("--top-long", type=int, default=30)
    parser.add_argument("--top-short", type=int, default=20)
    parser.add_argument("--output", type=Path, default=UEPS_PICKS_PATH)
    parser.add_argument("--dry-run", action="store_true",
                        help="Run screeners but do not write the JSON")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    universe = args.universe or list(DEFAULT_UNIVERSE)
    payload = run_screeners(
        universe, top_n_long=args.top_long, top_n_short=args.top_short
    )

    if args.dry_run:
        logger.info("Dry run — not writing payload to %s", args.output)
    else:
        write_payload(payload, args.output)

    print(json.dumps(payload["summary"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
