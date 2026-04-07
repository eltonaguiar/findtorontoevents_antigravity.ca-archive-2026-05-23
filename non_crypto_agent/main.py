#!/usr/bin/env python3
"""
Non-crypto agent entrypoint.

Fetches forex/equity/commodity data, runs the dedicated non-crypto strategy
set, scores candidates with the elite scorer, then curates a paper-trade-only
list of higher-quality picks.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import yfinance as yf


ROOT = Path(__file__).resolve().parent
ALPHA_ENGINE = ROOT.parent / "alpha_engine"
sys.path.insert(0, str(ALPHA_ENGINE))

from commodities_strategies import (  # noqa: E402
    agricultural_spread,
    gold_safe_haven,
    metals_mean_reversion,
    oil_inventory_momentum,
    seasonal_momentum,
)
from config import COMMODITY_SYMBOLS, EQUITY_SYMBOLS, ETF_SYMBOLS, FOREX_SYMBOLS, FUTURES_SYMBOLS  # noqa: E402
from elite_scorer import compute_elite_score  # noqa: E402
from equity_strategies import (  # noqa: E402
    intermarket_risk_on,
    meme_social_velocity,
    momentum_factor_12m,
    penny_volume_breakout,
    quality_value_composite,
    support_resistance_bounce,
)
from etf_strategies import (  # noqa: E402
    etf_dual_momentum,
    etf_risk_parity_rotation,
    etf_sector_momentum,
    etf_trend_following,
)
from forex_strategies import (  # noqa: E402
    asian_range_breakout,
    carry_trade,
    connors_rsi2_forex,
    cot_positioning_forex,
    cross_sectional_momentum_forex,
    london_session_breakout,
    mean_reversion_200d,
    orb_breakout,
)
from futures_strategies import (  # noqa: E402
    futures_connors_rsi2,
    futures_cross_asset_momentum,
    futures_tsmom,
    futures_vol_regime_breakout,
)


NON_CRYPTO_SYMBOLS = {**EQUITY_SYMBOLS, **FOREX_SYMBOLS, **COMMODITY_SYMBOLS, **ETF_SYMBOLS, **FUTURES_SYMBOLS}


def _pick_direction(pick: dict) -> str:
    raw = str(pick.get("signal_type") or pick.get("direction") or "BUY").upper()
    return "SHORT" if raw in {"SELL", "SHORT"} else "LONG"


def _quality_rank(pick: dict) -> tuple[float, float, float]:
    return (
        float(pick.get("elite_score", 0) or 0),
        float(pick.get("confidence", 0) or 0),
        float(pick.get("risk_reward", 0) or 0),
    )


def _min_rr_for_pick(pick: dict) -> float:
    category = str(pick.get("category", "")).lower()
    if category == "forex":
        return 1.0
    if category in {"commodity", "futures", "bond"}:
        return 1.15
    return 1.20


def fetch_data(symbols: dict[str, dict], period: str = "1y") -> dict[str, pd.DataFrame]:
    """Fetch OHLCV data for non-crypto symbols."""
    data: dict[str, pd.DataFrame] = {}
    for sym in symbols:
        try:
            ticker = yf.Ticker(sym)
            df = ticker.history(period=period)
            if not df.empty:
                data[sym] = df
        except Exception:
            continue
    return data


def generate_picks(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Run all non-crypto strategies."""
    picks: list[dict] = []

    picks += momentum_factor_12m(data)
    picks += penny_volume_breakout(data)
    picks += meme_social_velocity(data)
    picks += quality_value_composite(data)
    picks += intermarket_risk_on(data)
    picks += support_resistance_bounce(data)

    picks += carry_trade(data)
    picks += asian_range_breakout(data)
    picks += orb_breakout(data)
    picks += connors_rsi2_forex(data)
    picks += cross_sectional_momentum_forex(data)
    picks += cot_positioning_forex(data)
    picks += london_session_breakout(data)
    picks += mean_reversion_200d(data)

    picks += seasonal_momentum(data)
    picks += gold_safe_haven(data)
    picks += oil_inventory_momentum(data)
    picks += metals_mean_reversion(data)
    picks += agricultural_spread(data)

    # ETF strategies (new — previously had no dedicated scanner, only 12 trades)
    picks += etf_dual_momentum(data)
    picks += etf_sector_momentum(data)
    picks += etf_risk_parity_rotation(data)
    picks += etf_trend_following(data)

    # Futures strategies (new — previously had only 3 trades, no dedicated strategies)
    picks += futures_tsmom(data)
    picks += futures_connors_rsi2(data)
    picks += futures_cross_asset_momentum(data)
    picks += futures_vol_regime_breakout(data)

    return picks


def curate_quality_picks(picks: list[dict]) -> tuple[list[dict], dict]:
    """Keep only paper-trade-worthy non-crypto picks and remove conflicts."""
    filtered: list[dict] = []
    rejected = {
        "low_confidence": 0,
        "low_rr": 0,
        "low_elite": 0,
        "direction_conflicts": 0,
        "duplicates": 0,
    }

    for pick in picks:
        confidence = float(pick.get("confidence", 0) or 0)
        rr = float(pick.get("risk_reward", 0) or 0)
        elite = float(pick.get("elite_score", 0) or 0)
        if confidence < 0.60:
            rejected["low_confidence"] += 1
            continue
        if rr < _min_rr_for_pick(pick):
            rejected["low_rr"] += 1
            continue
        if elite < 55:
            rejected["low_elite"] += 1
            continue
        pick["paper_trade"] = True
        filtered.append(pick)

    grouped: dict[str, list[dict]] = {}
    for pick in filtered:
        grouped.setdefault(str(pick.get("symbol", "")), []).append(pick)

    curated: list[dict] = []
    for group in grouped.values():
        directions = {_pick_direction(pick) for pick in group}
        if len(directions) > 1:
            rejected["direction_conflicts"] += len(group)
            continue
        group.sort(key=_quality_rank, reverse=True)
        curated.append(group[0])
        rejected["duplicates"] += max(0, len(group) - 1)

    curated.sort(key=_quality_rank, reverse=True)
    return curated, rejected


def main() -> int:
    output_path = ROOT / "picks.json"

    print("Fetching non-crypto data...")
    data = fetch_data(NON_CRYPTO_SYMBOLS)
    print(f"Data for {len(data)} symbols.")

    print("Generating picks...")
    picks = generate_picks(data)

    print("Scoring with elite_scorer...")
    for pick in picks:
        pick.update(compute_elite_score(pick))

    quality_picks, rejected = curate_quality_picks(picks)
    output = {
        "timestamp": pd.Timestamp.now().isoformat(),
        "total_raw_picks": len(picks),
        "quality_picks": len(quality_picks),
        "rejected_counts": rejected,
        "picks": quality_picks,
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, default=str)

    print(f"Generated {len(quality_picks)} quality non-crypto picks -> {output_path.name}")
    print("Top 5 by elite_score:")
    for pick in quality_picks[:5]:
        print(
            f"  {pick['symbol']} {pick['signal_type']} "
            f"({pick['confidence']:.2f} conf, {pick['elite_score']:.0f} elite)"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
