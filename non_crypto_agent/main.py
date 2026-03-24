#!/usr/bin/env python3
"""
Non-Crypto Agent Main - Generates high-quality Forex/Equity/Commodities picks daily.
Runs enhanced strategies, applies elite scoring, filters RR>1.5 & conf>0.6.
Outputs picks.json for integration.
"""

import json
import sys
from pathlib import Path

import yfinance as yf
import pandas as pd

# Add alpha_engine to path
sys.path.insert(0, str(Path(__file__).parent.parent / "alpha_engine"))
from config import EQUITY_SYMBOLS, FOREX_SYMBOLS, COMMODITY_SYMBOLS
from equity_strategies import (
    momentum_factor_12m, penny_volume_breakout, meme_social_velocity,
    quality_value_composite, intermarket_risk_on, support_resistance_bounce
)
from forex_strategies import (
    carry_trade, asian_range_breakout, orb_breakout, connors_rsi2_forex,
    cross_sectional_momentum_forex, cot_positioning_forex
)
from commodities_strategies import (
    seasonal_momentum, gold_safe_haven, oil_inventory_momentum,
    metals_mean_reversion, agricultural_spread
)
from elite_scorer import compute_elite_score

NON_CRYPTO_SYMBOLS = {**EQUITY_SYMBOLS, **FOREX_SYMBOLS, **COMMODITY_SYMBOLS}

def fetch_data(symbols: dict[str, dict], period: str = "1y") -> dict[str, pd.DataFrame]:
    """Fetch OHLCV data for non-crypto symbols."""
    data = {}
    for sym in symbols:
        try:
            ticker = yf.Ticker(sym)
            df = ticker.history(period=period)
            if not df.empty:
                data[sym] = df
        except Exception:
            pass
    return data

def generate_picks(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Run all non-crypto strategies."""
    picks = []
    
    # Equity
    picks += momentum_factor_12m(data)
    picks += penny_volume_breakout(data)
    picks += meme_social_velocity(data)
    picks += quality_value_composite(data)
    picks += intermarket_risk_on(data)
    picks += support_resistance_bounce(data)
    
    # Forex
    picks += carry_trade(data)
    picks += asian_range_breakout(data)
    picks += orb_breakout(data)
    picks += connors_rsi2_forex(data)
    picks += cross_sectional_momentum_forex(data)
    picks += cot_positioning_forex(data)
    
    # Commodities
    picks += seasonal_momentum(data)
    picks += gold_safe_haven(data)
    picks += oil_inventory_momentum(data)
    picks += metals_mean_reversion(data)
    picks += agricultural_spread(data)
    
    return picks

if __name__ == "__main__":
    print("Fetching non-crypto data...")
    data = fetch_data(NON_CRYPTO_SYMBOLS)
    print(f"Data for {len(data)} symbols.")
    
    print("Generating picks...")
    picks = generate_picks(data)
    
    print("Scoring with elite_scorer...")
    for pick in picks:
        pick["elite_score"] = compute_elite_score(pick)
    
    # Filter quality
    quality_picks = [p for p in picks if p["confidence"] >= 0.6 and p.get("risk_reward", 0) >= 1.5]
    
    output = {
        "timestamp": pd.Timestamp.now().isoformat(),
        "total_picks": len(picks),
        "quality_picks": len(quality_picks),
        "picks": quality_picks
    }
    
    with open("picks.json", "w") as f:
        json.dump(output, f, indent=2, default=str)
    
    print(f"Generated {len(quality_picks)} quality non-crypto picks → picks.json")
    print("Top 5 by elite_score:")
    top5 = sorted(quality_picks, key=lambda p: p.get("elite_score", 0), reverse=True)[:5]
    for p in top5:
        print(f"  {p[\\"symbol\\"]} {p[\\"signal_type\\"]} ({p[\\"confidence\\"]:.2f} conf, {p[\\"elite_score\\"]:.0f} elite)")