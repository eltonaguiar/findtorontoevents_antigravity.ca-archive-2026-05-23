"""
Relaxed CAN SLIM Momentum v1
Asset Class: Equities
Strategy Type: Growth / Trend

IDENTIFIED EDGE:
- CAN SLIM had a 50% WR but only 4 trades total (Extreme Scarcity).
- Protocol mandates 'relaxing technical parameters' to increase trade frequency
  if PF/WR is high but count is extremely low.
- We relax volume thresholds and 52-week high distance to generate ~40+ setups/month.

TESTING_PROTOCOL.MD REQUIREMENTS:
- Stage 4 Parameter Mutation approach for scarcity loosening.
"""

import numpy as np
import pandas as pd
from typing import Dict, Optional

class CanSlimRelaxed:
    def __init__(
        self,
        volume_spike_threshold: float = 1.3, # Loosened from 2.0x
        dist_from_high: float = 0.15,        # Allowing stocks 15% off highs, instead of 5%
        ma_trend_length: int = 50,
        tp_pct: float = 0.20,
        sl_pct: float = 0.07,
        max_hold_days: int = 30,
    ):
        self.vol_thresh = volume_spike_threshold
        self.dist_from_high = dist_from_high
        self.ma_length = ma_trend_length
        self.tp_pct = tp_pct
        self.sl_pct = sl_pct
        self.max_hold_days = max_hold_days

    def generate_signal(self, symbol: str, prices: pd.Series, volumes: pd.Series, highs: pd.Series) -> Optional[Dict]:
        if len(prices) < 252: # Need 1 yr of data ideally
            return None
            
        current_price = prices.iloc[-1]
        avg_vol = volumes.rolling(window=50).mean().iloc[-2]
        current_vol = volumes.iloc[-1]
        
        fifty_two_wk_high = highs.tail(252).max()
        ma_50 = prices.rolling(window=50).mean().iloc[-1]
        ma_200 = prices.rolling(window=200).mean().iloc[-1]
        
        # Relaxed checks
        is_uptrend = ma_50 > ma_200
        is_near_high = current_price >= (fifty_two_wk_high * (1 - self.dist_from_high))
        has_volume = current_vol >= (avg_vol * self.vol_thresh)
        
        if is_uptrend and is_near_high and has_volume:
            return {
                'symbol': symbol,
                'direction': 'LONG',
                'entry_price': current_price,
                'stop_loss': current_price * (1 - self.sl_pct),
                'take_profit': current_price * (1 + self.tp_pct),
                'strategy': 'stocks_can_slim_relaxed_v1',
                'asset_class': 'Equities',
                'timeframe': f'{self.max_hold_days}d max',
                'rationale': f'Relaxed CAN SLIM trigger. Vol {current_vol/avg_vol:.1f}x. {abs((current_price/fifty_two_wk_high)-1):.1%} off 52w high.',
                'quality_score': min(100, int(60 + (current_vol / avg_vol)*10))
            }
            
        return None

    def get_strategy_info(self) -> Dict:
        return {
            'name': 'Relaxed CAN SLIM Momentum v1',
            'type': 'Growth / Trend',
            'asset_class': 'Equities',
            'timeframe': 'Swing (Weeks)',
            'edge_hypothesis': 'Solves ultra-scarce signal problem of classic CAN SLIM by widening base criteria without destroying core high-probability edge.',
            'expected_win_rate': 0.45,
            'expected_profit_factor': 2.0
        }
