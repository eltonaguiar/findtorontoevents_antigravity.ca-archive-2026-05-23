#!/usr/bin/env python3
"""
Volatility-Adjusted Position Sizing
Implements Kelly Criterion with volatility targeting and
institutional drawdown constraints.
"""

import numpy as np
from typing import Dict


class PositionSizer:
    """Advanced position sizing with risk controls."""
    
    def __init__(self,
                 target_volatility: float = 0.20,
                 max_position_pct: float = 0.10,
                 kelly_fraction: float = 0.25):
        self.target_volatility = target_volatility
        self.max_position_pct = max_position_pct
        self.kelly_fraction = kelly_fraction
    
    def calculate_kelly_size(self, win_rate: float, avg_win: float, avg_loss: float) -> float:
        """Calculate Kelly Criterion position size."""
        if avg_loss == 0:
            return 0
        win_loss_ratio = avg_win / avg_loss
        kelly = (win_rate * win_loss_ratio - (1 - win_rate)) / win_loss_ratio
        return max(0, kelly * self.kelly_fraction)
    
    def calculate_position_size(self,
                               portfolio_value: float,
                               entry_price: float,
                               stop_loss: float,
                               win_rate: float = 0.55,
                               avg_win: float = 0.03,
                               avg_loss: float = 0.02,
                               current_volatility: float = 0.25) -> Dict:
        """Calculate comprehensive position size."""
        kelly_size = self.calculate_kelly_size(win_rate, avg_win, avg_loss)
        adjustment = self.target_volatility / current_volatility if current_volatility > 0 else 0
        vol_adjusted = kelly_size * adjustment
        
        risk_per_trade = portfolio_value * vol_adjusted
        price_risk = abs(entry_price - stop_loss)
        
        if price_risk == 0:
            return {'error': 'Invalid stop loss'}
        
        quantity = risk_per_trade / price_risk
        position_value = quantity * entry_price
        position_pct = min(position_value / portfolio_value, self.max_position_pct)
        
        return {
            'quantity': quantity,
            'position_value': position_value,
            'position_pct': position_pct,
            'risk_amount': risk_per_trade,
            'kelly_size': kelly_size
        }

    def calculate_constrained_size(
        self,
        portfolio_value: float,
        entry_price: float,
        stop_loss: float,
        win_rate: float = 0.55,
        avg_win: float = 0.03,
        avg_loss: float = 0.02,
        current_volatility: float = 0.25,
        current_drawdown: float = 0.0,
        regime_weight: float = 1.0,
        dd_reduce_threshold: float = 0.05,
        dd_pause_threshold: float = 0.08,
    ) -> Dict:
        """Institutional-grade position sizing with drawdown constraints.

        Fractional Kelly with:
            - Volatility targeting
            - Drawdown shrinkage (50% reduction at 5% DD, pause at 8% DD)
            - Regime-weighted scaling

        Returns dict with sizing details and constraint status.
        """
        if current_drawdown >= dd_pause_threshold:
            return {
                'quantity': 0,
                'position_value': 0,
                'position_pct': 0,
                'risk_amount': 0,
                'kelly_size': 0,
                'dd_multiplier': 0.0,
                'regime_multiplier': regime_weight,
                'paused': True,
                'reason': f'DD {current_drawdown:.1%} >= pause threshold {dd_pause_threshold:.0%}',
            }

        base = self.calculate_position_size(
            portfolio_value, entry_price, stop_loss,
            win_rate, avg_win, avg_loss, current_volatility,
        )
        if 'error' in base:
            return base

        dd_mult = 1.0
        if current_drawdown >= dd_reduce_threshold:
            dd_mult = 0.5

        adjusted_pct = base['position_pct'] * dd_mult * regime_weight
        adjusted_pct = max(0.001, min(adjusted_pct, self.max_position_pct))

        adjusted_value = portfolio_value * adjusted_pct
        quantity = adjusted_value / entry_price if entry_price > 0 else 0

        return {
            'quantity': quantity,
            'position_value': adjusted_value,
            'position_pct': adjusted_pct,
            'risk_amount': adjusted_value * abs(entry_price - stop_loss) / entry_price,
            'kelly_size': base['kelly_size'],
            'dd_multiplier': dd_mult,
            'regime_multiplier': regime_weight,
            'paused': False,
            'reason': None,
        }


if __name__ == "__main__":
    sizer = PositionSizer()
    result = sizer.calculate_position_size(
        portfolio_value=100000,
        entry_price=85000,
        stop_loss=80000
    )
    print(f"Position: {result['position_pct']:.2%} of portfolio")

    constrained = sizer.calculate_constrained_size(
        portfolio_value=100000,
        entry_price=85000,
        stop_loss=80000,
        current_drawdown=0.06,
        regime_weight=0.8,
    )
    print(f"Constrained: {constrained['position_pct']:.2%} "
          f"(DD mult={constrained['dd_multiplier']}, "
          f"regime={constrained['regime_multiplier']})")
