#!/usr/bin/env python3
"""
Institutional Quant-Level Risk-Adjusted Scoring Engine
Factor-based: alpha decay, beta adjustment, liquidity scaling, vol clustering, Kelly sizing.
"""
from __future__ import annotations
import math
from typing import Any, Dict

def institutional_scoring_engine(base_score, asset_metadata, market_context):
    norm_score = min(1.0, max(0.0, base_score / 100.0))
    current_time = market_context.get('current_time', 0)
    signal_time = asset_metadata.get('signal_timestamp', current_time)
    half_life = asset_metadata.get('half_life', 12)
    time_delta_hours = max(0, (current_time - signal_time) / 3600)
    decay_factor = max(0.1, math.exp(-0.693 * time_delta_hours / half_life) if half_life > 0 and time_delta_hours > 0 else 1.0)
    beta = asset_metadata.get('beta', 1.0)
    market_return = market_context.get('market_return', 0.0)
    beta_adjusted = max(0.0, norm_score - (beta * market_return))
    vol_24h = asset_metadata.get('volume_24h', 1_000_000)
    mcap = asset_metadata.get('market_cap', 10_000_000)
    liquidity_score = min(1.0, max(0.3, math.log1p(vol_24h) / math.log1p(mcap))) if vol_24h > 0 and mcap > 0 else 0.5
    vol_penalties = {'stable': 1.0, 'decreasing': 1.05, 'increasing': 0.75, 'extreme': 0.50}
    vol_penalty = vol_penalties.get(asset_metadata.get('vol_trend', 'stable'), 0.85)
    hf_score = beta_adjusted * decay_factor * liquidity_score * vol_penalty
    hf_score_100 = min(100.0, hf_score * 100)
    win_rate = asset_metadata.get('historical_win_rate', 0.5)
    edge = max(0.001, hf_score)
    kelly_raw = (win_rate - (1.0 - win_rate) / edge) if edge > 0 else 0
    kelly_size = max(0.0, min(0.05, kelly_raw * 0.5))
    return {
        'final_score': round(hf_score_100, 2),
        'recommended_size_pct': round(kelly_size * 100, 2),
        'is_institutional_grade': hf_score_100 > 65,
        'breakdown': {'decay': round(decay_factor, 4), 'beta_adj': round(beta_adjusted, 4), 'liquidity': round(liquidity_score, 4), 'vol_penalty': vol_penalty},
    }
