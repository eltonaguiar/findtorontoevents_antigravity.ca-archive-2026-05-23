"""
ETF Fading Reversion Strategy v1
Asset Class: ETFs
Strategy Type: Volatility Fading / Mean Reversion

IDENTIFIED EDGE:
- The 'ETF Masters' strategy experienced only 6.02% WR (false breakout trap).
- ETFs are baskets of stocks and inherently resist prolonged momentum, often reverting to their VWAP/SMA.
- The inverse approach dictates fading extreme opening gaps and over-extensions.

TESTING_PROTOCOL.MD REQUIREMENTS:
- Stage 2 & 3 Rehabilitation hybrid (inverse/regime target)
- High trade count, low correlation to standard trend systems.
"""

import numpy as np
import pandas as pd
from typing import Dict, Optional

class ETFFadingReversion:
    def __init__(
        self,
        gap_threshold: float = 0.015,  # 1.5% gap
        tp_pct: float = 0.02,
        sl_pct: float = 0.015,
        max_hold_days: int = 3,
    ):
        self.gap_threshold = gap_threshold
        self.tp_pct = tp_pct
        self.sl_pct = sl_pct
        self.max_hold_days = max_hold_days

    def generate_signal(self, symbol: str, df: pd.DataFrame) -> Optional[Dict]:
        if len(df) < 5:
            return None
            
        prev_close = df['close'].iloc[-2]
        curr_open = df['open'].iloc[-1]
        curr_price = df['close'].iloc[-1]
        
        gap_pct = (curr_open - prev_close) / prev_close
        
        # Fade the extreme positive gaps (Short setup)
        if gap_pct > self.gap_threshold:
            return {
                'symbol': symbol,
                'direction': 'SHORT',
                'entry_price': curr_price,
                'stop_loss': curr_price * (1 + self.sl_pct),
                'take_profit': curr_price * (1 - self.tp_pct),
                'strategy': 'etf_fading_reversion_v1',
                'asset_class': 'ETFs',
                'gap_size': gap_pct,
                'timeframe': f'{self.max_hold_days}d max',
                'rationale': f'Fading ETF extreme upside gap of {gap_pct:.2%}',
                'quality_score': min(100, int(gap_pct * 1000 + 40))
            }
            
        # Fade the extreme negative gaps (Long setup)
        elif gap_pct < -self.gap_threshold:
            return {
                'symbol': symbol,
                'direction': 'LONG',
                'entry_price': curr_price,
                'stop_loss': curr_price * (1 - self.sl_pct),
                'take_profit': curr_price * (1 + self.tp_pct),
                'strategy': 'etf_fading_reversion_v1',
                'asset_class': 'ETFs',
                'gap_size': gap_pct,
                'timeframe': f'{self.max_hold_days}d max',
                'rationale': f'Fading ETF extreme downside gap of {gap_pct:.2%}',
                'quality_score': min(100, int(abs(gap_pct) * 1000 + 40))
            }
            
        return None

    def get_strategy_info(self) -> Dict:
        return {
            'name': 'ETF Fading Reversion v1',
            'type': 'Mean Reversion',
            'asset_class': 'ETFs',
            'timeframe': 'Swing (Days)',
            'edge_hypothesis': 'ETFs resist momentum; fading extreme gaps isolates mean reversions in high-diversity baskets.',
            'expected_win_rate': 0.60,
            'expected_profit_factor': 1.5
        }
