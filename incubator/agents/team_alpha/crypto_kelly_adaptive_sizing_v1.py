"""
Kelly Criterion Adaptive Sizing Strategy (Baby Strat)
=====================================================

A RISK MANAGEMENT overlay that dynamically adjusts position sizes based on 
recent win rate and edge using the Kelly Criterion formula.

This is NOT a standalone strategy - it's a position sizing layer that can be 
wrapped around ANY base strategy. We use RSI mean reversion as the demo base.

Kelly Criterion Theory:
-----------------------
Developed by John Larry Kelly Jr. (1956), the Kelly Criterion calculates the 
optimal fraction of a bankroll to bet given:
- W = Probability of win (win rate)
- B = Average win / Average loss (edge ratio)

Kelly Formula: f* = (W * B - (1 - W)) / B

Where f* is the optimal fraction of capital to risk per trade.

Why This Outperforms Fixed Sizing:
----------------------------------
1. Dynamically reduces size during drawdowns (preserves capital)
2. Increases size during winning streaks (compounds edge)
3. Mathematical optimal for maximizing log-utility of wealth
4. No existing Baby Strat uses Kelly criterion for position sizing

Implementation Notes:
--------------------
- Full Kelly is too aggressive (high volatility), we use Half-Kelly
- Recent regime detection (< 30% or > 70% win rate) adjusts sizing further
- Position size multiplier ranges from 0.25x to 2.0x base size
- Simulated trade history used for demo (replace with real backtest data)

Author: Baby Strat AI Agent (Team Alpha)
Date: 2026-02-26
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from collections import deque


@dataclass
class Signal:
    """A trading signal with Kelly-adjusted position sizing."""
    symbol: str           # e.g., "BTCUSDT"
    direction: str        # "BUY" or "SELL"
    confidence: float     # 0.0 to 1.0 (base signal confidence)
    entry_price: float    # Suggested entry
    take_profit: float    # Target price
    stop_loss: float      # Stop price
    reason: str           # Why this signal
    position_size_mult: float = 1.0  # Kelly-adjusted size multiplier
    kelly_fraction: float = 0.0      # Raw Kelly percentage


@dataclass
class TradeRecord:
    """Records a simulated trade outcome for Kelly calculation."""
    entry_price: float
    exit_price: float
    direction: str  # "BUY" or "SELL"
    pnl_pct: float  # Profit/loss percentage
    is_win: bool
    timestamp: datetime = field(default_factory=datetime.now)


class KellyAdaptiveSizingStrategy:
    """
    Kelly Criterion Adaptive Position Sizing Strategy
    
    Base Strategy: RSI Mean Reversion
    Overlay: Kelly Criterion position sizing
    
    This demonstrates how Kelly sizing can be applied to ANY base strategy.
    The RSI logic generates signals, Kelly sizing determines position size.
    
    Key Parameters:
    - base_rsi_period: RSI lookback for signal generation
    - kelly_lookback: Number of trades to calculate Kelly (default 20)
    - recent_lookback: Short-term regime detection window (default 5)
    - kelly_fraction: 0.5 = Half-Kelly, 1.0 = Full Kelly
    - max_kelly_mult: Maximum position size multiplier (2.0x)
    - min_kelly_mult: Minimum position size multiplier (0.25x)
    """
    
    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize strategy with Kelly sizing parameters.
        
        Args:
            params: Dict with strategy parameters
        """
        self.params = params or {}
        
        # Base strategy parameters (RSI Mean Reversion)
        self.base_rsi_period = self.params.get('base_rsi_period', 14)
        self.base_oversold = self.params.get('base_oversold', 30)
        self.base_overbought = self.params.get('base_overbought', 70)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)
        
        # Kelly Criterion parameters
        self.kelly_lookback = self.params.get('kelly_lookback', 20)
        self.recent_lookback = self.params.get('recent_lookback', 5)
        self.kelly_fraction = self.params.get('kelly_fraction', 0.5)  # Half-Kelly
        self.max_kelly_mult = self.params.get('max_kelly_mult', 2.0)
        self.min_kelly_mult = self.params.get('min_kelly_mult', 0.25)
        
        # Regime adjustment thresholds
        self.poor_performance_threshold = self.params.get('poor_performance_threshold', 0.30)
        self.strong_performance_threshold = self.params.get('strong_performance_threshold', 0.70)
        
        # Trade history for Kelly calculation
        # In production, this comes from actual backtest/forward test results
        self.trade_history: deque = deque(maxlen=self.kelly_lookback)
        self._initialize_simulated_history()
    
    def _initialize_simulated_history(self):
        """
        Initialize with simulated trade history for demonstration.
        
        In production, this would be populated from actual backtest results.
        We simulate a 55% win rate with 1.5:1 reward/risk as baseline.
        """
        np.random.seed(42)
        
        # Simulate realistic trade history
        # 55% win rate, avg win = 2.5%, avg loss = 1.8%
        for i in range(self.kelly_lookback):
            is_win = np.random.random() < 0.55
            if is_win:
                pnl = np.random.uniform(0.015, 0.040)  # 1.5% to 4.0% win
            else:
                pnl = np.random.uniform(-0.030, -0.005)  # -3.0% to -0.5% loss
            
            self.trade_history.append(TradeRecord(
                entry_price=50000,
                exit_price=50000 * (1 + pnl),
                direction="BUY",
                pnl_pct=pnl,
                is_win=is_win
            ))
    
    def generate_signals(
        self,
        data: pd.DataFrame,
        symbol: str = "BTCUSDT"
    ) -> List[Signal]:
        """
        Main method - generates signals with Kelly-adjusted position sizing.
        
        Args:
            data: DataFrame with columns [open, high, low, close, volume]
            symbol: Trading pair being analyzed
            
        Returns:
            List of Signal objects with position_size_mult field populated
        """
        min_bars_needed = max(self.base_rsi_period + 10, self.kelly_lookback)
        if len(data) < min_bars_needed:
            return []  # Not enough data
        
        # Calculate base indicators
        rsi = self._calculate_rsi(data['close'], self.base_rsi_period)
        atr = self._calculate_atr(data, self.atr_period)
        
        current_price = data['close'].iloc[-1]
        current_rsi = rsi.iloc[-1]
        current_atr = atr.iloc[-1]
        
        signals = []
        
        # Check for oversold (buy signal)
        if current_rsi < self.base_oversold:
            direction = "BUY"
            base_confidence = (self.base_oversold - current_rsi) / self.base_oversold
            base_confidence = min(base_confidence, 0.95)
            
            tp = current_price + (current_atr * self.tp_atr_mult)
            sl = current_price - (current_atr * self.sl_atr_mult)
            
            # Calculate Kelly-adjusted position sizing
            kelly_pct, position_mult = self._calculate_kelly_position_size()
            
            # Adjust confidence by position multiplier
            # Higher position size = higher conviction
            adjusted_confidence = min(0.99, base_confidence * (0.8 + 0.2 * position_mult))
            
            signals.append(Signal(
                symbol=symbol,
                direction=direction,
                confidence=round(adjusted_confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2),
                stop_loss=round(sl, 2),
                reason=f"RSI oversold ({current_rsi:.1f}) + Kelly size {position_mult:.2f}x",
                position_size_mult=round(position_mult, 2),
                kelly_fraction=round(kelly_pct, 4)
            ))
        
        # Check for overbought (sell signal)
        elif current_rsi > self.base_overbought:
            direction = "SELL"
            base_confidence = (current_rsi - self.base_overbought) / (100 - self.base_overbought)
            base_confidence = min(base_confidence, 0.95)
            
            tp = current_price - (current_atr * self.tp_atr_mult)
            sl = current_price + (current_atr * self.sl_atr_mult)
            
            # Calculate Kelly-adjusted position sizing
            kelly_pct, position_mult = self._calculate_kelly_position_size()
            
            # Adjust confidence by position multiplier
            adjusted_confidence = min(0.99, base_confidence * (0.8 + 0.2 * position_mult))
            
            signals.append(Signal(
                symbol=symbol,
                direction=direction,
                confidence=round(adjusted_confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2),
                stop_loss=round(sl, 2),
                reason=f"RSI overbought ({current_rsi:.1f}) + Kelly size {position_mult:.2f}x",
                position_size_mult=round(position_mult, 2),
                kelly_fraction=round(kelly_pct, 4)
            ))
        
        return signals
    
    def _calculate_kelly_position_size(self) -> Tuple[float, float]:
        """
        Calculate Kelly Criterion position size multiplier.
        
        Kelly Formula: f* = (W × B - (1 - W)) / B
        Where:
        - W = Win rate (probability of winning)
        - B = Average win / Average loss (edge ratio, "odds")
        
        Position Sizing Logic:
        1. Calculate raw Kelly percentage
        2. Apply Kelly fraction (Half-Kelly = 0.5 for safety)
        3. Apply regime adjustment based on recent performance
        4. Clamp between min and max multipliers
        
        Returns:
            Tuple of (raw_kelly_fraction, position_size_multiplier)
        """
        if len(self.trade_history) < 5:
            # Not enough history, use minimum size
            return 0.0, self.min_kelly_mult
        
        # Calculate win rate (W)
        wins = sum(1 for t in self.trade_history if t.is_win)
        total_trades = len(self.trade_history)
        win_rate = wins / total_trades if total_trades > 0 else 0.5
        
        # Calculate edge ratio (B) = avg_win / avg_loss
        winning_trades = [t.pnl_pct for t in self.trade_history if t.is_win and t.pnl_pct > 0]
        losing_trades = [abs(t.pnl_pct) for t in self.trade_history if not t.is_win and t.pnl_pct < 0]
        
        if not winning_trades or not losing_trades:
            # Can't calculate edge, use conservative size
            return 0.0, self.min_kelly_mult
        
        avg_win = np.mean(winning_trades)
        avg_loss = np.mean(losing_trades)
        
        if avg_loss == 0:
            edge_ratio = 1.0
        else:
            edge_ratio = avg_win / avg_loss
        
        # Kelly Criterion Formula: f* = (W × B - (1 - W)) / B
        # This gives the optimal fraction of bankroll to bet
        if edge_ratio > 0:
            kelly_fraction = (win_rate * edge_ratio - (1 - win_rate)) / edge_ratio
        else:
            kelly_fraction = 0.0
        
        # Clamp Kelly fraction to reasonable bounds
        kelly_fraction = max(0.0, min(kelly_fraction, 1.0))
        
        # Apply Kelly fraction multiplier (Half-Kelly for safety)
        # Full Kelly is mathematically optimal but too volatile in practice
        adjusted_kelly = kelly_fraction * self.kelly_fraction
        
        # Regime Adjustment: Check recent performance
        recent_trades = list(self.trade_history)[-self.recent_lookback:]
        recent_wins = sum(1 for t in recent_trades if t.is_win)
        recent_win_rate = recent_wins / len(recent_trades) if recent_trades else 0.5
        
        # Regime-based sizing adjustments
        if recent_win_rate < self.poor_performance_threshold:
            # Poor recent performance - reduce to quarter-Kelly
            # This preserves capital during drawdowns
            regime_multiplier = 0.5  # Quarter-Kelly (0.5 * 0.5 = 0.25)
            regime_note = "poor_regime"
        elif recent_win_rate > self.strong_performance_threshold:
            # Strong recent performance - allow up to full Kelly
            # This compounds gains during winning streaks
            regime_multiplier = 2.0  # Full Kelly (0.5 * 2.0 = 1.0)
            regime_note = "strong_regime"
        else:
            # Normal regime - use standard Half-Kelly
            regime_multiplier = 1.0
            regime_note = "normal_regime"
        
        # Calculate final position multiplier
        # Map Kelly fraction (0-1) to position multiplier range (min to max)
        base_position_mult = adjusted_kelly * regime_multiplier * 2.0
        
        # Clamp to min/max bounds
        position_mult = max(self.min_kelly_mult, min(base_position_mult, self.max_kelly_mult))
        
        return kelly_fraction, position_mult
    
    def update_trade_result(self, pnl_pct: float, direction: str = "BUY"):
        """
        Update trade history with a new result.
        
        Call this after each completed trade to update Kelly calculations.
        
        Args:
            pnl_pct: Profit/loss percentage (e.g., 0.025 for 2.5% profit)
            direction: Trade direction ("BUY" or "SELL")
        """
        is_win = pnl_pct > 0
        
        self.trade_history.append(TradeRecord(
            entry_price=0,  # Not used for Kelly calc
            exit_price=0,
            direction=direction,
            pnl_pct=pnl_pct,
            is_win=is_win
        ))
    
    def get_kelly_stats(self) -> Dict:
        """
        Get current Kelly calculation statistics.
        
        Returns:
            Dict with win rate, edge ratio, Kelly fraction, etc.
        """
        if len(self.trade_history) < 5:
            return {"error": "Insufficient trade history"}
        
        wins = sum(1 for t in self.trade_history if t.is_win)
        total = len(self.trade_history)
        
        winning_trades = [t.pnl_pct for t in self.trade_history if t.is_win and t.pnl_pct > 0]
        losing_trades = [abs(t.pnl_pct) for t in self.trade_history if not t.is_win and t.pnl_pct < 0]
        
        avg_win = np.mean(winning_trades) if winning_trades else 0
        avg_loss = np.mean(losing_trades) if losing_trades else 0
        edge = avg_win / avg_loss if avg_loss > 0 else 0
        
        kelly_pct, pos_mult = self._calculate_kelly_position_size()
        
        return {
            "total_trades": total,
            "wins": wins,
            "win_rate": wins / total,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "edge_ratio": edge,
            "raw_kelly_fraction": kelly_pct,
            "kelly_fraction_used": self.kelly_fraction,
            "position_multiplier": pos_mult,
            "recent_win_rate": sum(1 for t in list(self.trade_history)[-self.recent_lookback:] if t.is_win) / self.recent_lookback
        }
    
    def _calculate_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        """Calculate Relative Strength Index."""
        delta = prices.diff()
        gains = delta.where(delta > 0, 0)
        losses = (-delta.where(delta < 0, 0))
        avg_gains = gains.rolling(window=period, min_periods=1).mean()
        avg_losses = losses.rolling(window=period, min_periods=1).mean()
        rs = avg_gains / avg_losses
        rsi = 100 - (100 / (1 + rs))
        return rsi
    
    def _calculate_atr(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calculate Average True Range."""
        high = data['high']
        low = data['low']
        close = data['close']
        
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period, min_periods=1).mean()
        
        return atr


if __name__ == "__main__":
    """
    Test the Kelly Criterion Adaptive Sizing Strategy with synthetic data.
    
    This test demonstrates:
    1. Base RSI signals being generated
    2. Kelly fraction being calculated from trade history
    3. Position size multipliers adjusting based on performance
    4. Regime detection affecting sizing
    """
    np.random.seed(42)
    
    print("=" * 70)
    print("Kelly Criterion Adaptive Sizing Strategy - Test Run")
    print("=" * 70)
    print("\n[STRATEGY OVERVIEW]")
    print("-" * 70)
    print("Base Strategy: RSI Mean Reversion")
    print("Overlay: Kelly Criterion Position Sizing")
    print("Kelly Formula: f* = (W × B - (1 - W)) / B")
    print("  where W = win rate, B = avg_win / avg_loss")
    print("-" * 70)
    
    # Create synthetic OHLCV data with RSI extremes to trigger signals
    n = 100
    
    # Create price series that will have RSI oversold at the end
    # Sharp decline to create oversold condition
    returns = np.random.normal(0.001, 0.02, n-20)  # Normal returns
    returns = np.concatenate([returns, np.linspace(0.00, -0.05, 10), np.linspace(-0.05, -0.08, 10)])  # Sharp drop
    prices = 50000 * np.exp(np.cumsum(returns))
    
    sample_data = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, 0.001, n)),
        'high': prices * (1 + abs(np.random.normal(0, 0.01, n))),
        'low': prices * (1 - abs(np.random.normal(0, 0.01, n))),
        'close': prices,
        'volume': np.random.uniform(100, 1000, n)
    })
    
    # Initialize strategy
    strategy = KellyAdaptiveSizingStrategy()
    
    # Print initial Kelly stats
    print("\n[INITIAL KELLY STATISTICS (Simulated History)]")
    print("-" * 70)
    stats = strategy.get_kelly_stats()
    print(f"  Total Trades in History: {stats['total_trades']}")
    print(f"  Win Rate: {stats['win_rate']:.1%}")
    print(f"  Average Win: {stats['avg_win']:.2%}")
    print(f"  Average Loss: {stats['avg_loss']:.2%}")
    print(f"  Edge Ratio (B): {stats['edge_ratio']:.2f}")
    print(f"  Raw Kelly Fraction: {stats['raw_kelly_fraction']:.2%}")
    print(f"  Position Multiplier: {stats['position_multiplier']:.2f}x")
    print(f"  Recent Win Rate: {stats['recent_win_rate']:.1%}")
    
    # Generate signals
    signals = strategy.generate_signals(sample_data, symbol="BTCUSDT")
    
    print(f"\n{'=' * 70}")
    print(f"SIGNAL GENERATION RESULTS")
    print(f"{'=' * 70}")
    print(f"Generated {len(signals)} signal(s) from {len(sample_data)} bars")
    
    for sig in signals:
        print(f"\n[SIGNAL DETECTED]")
        print(f"   Symbol: {sig.symbol}")
        print(f"   Direction: {sig.direction}")
        print(f"   Confidence: {sig.confidence:.1%}")
        print(f"   Entry Price: ${sig.entry_price:,.2f}")
        print(f"   Take Profit: ${sig.take_profit:,.2f}")
        print(f"   Stop Loss: ${sig.stop_loss:,.2f}")
        print(f"   Kelly Fraction: {sig.kelly_fraction:.2%}")
        print(f"   Position Size: {sig.position_size_mult:.2f}x base")
        print(f"   Reason: {sig.reason}")
    
    if not signals:
        print("\n[!] No signal generated in this run (RSI not extreme enough)")
    
    # Demonstrate Kelly calculation with different win rate scenarios
    print(f"\n{'=' * 70}")
    print("KELLY CRITERION SCENARIO ANALYSIS")
    print(f"{'=' * 70}")
    print("\nHow position sizing changes with performance:\n")
    
    scenarios = [
        ("Poor Performance (30% win rate)", 6, 14),   # 6 wins in last 20
        ("Average Performance (50% win rate)", 10, 10), # 10 wins in last 20
        ("Strong Performance (70% win rate)", 14, 6),  # 14 wins in last 20
    ]
    
    for name, wins, losses in scenarios:
        # Clear and repopulate trade history
        strategy.trade_history.clear()
        
        # Add winning trades
        for _ in range(wins):
            strategy.trade_history.append(TradeRecord(
                entry_price=50000, exit_price=51500,
                direction="BUY", pnl_pct=0.03, is_win=True
            ))
        # Add losing trades
        for _ in range(losses):
            strategy.trade_history.append(TradeRecord(
                entry_price=50000, exit_price=49100,
                direction="BUY", pnl_pct=-0.018, is_win=False
            ))
        
        kelly_pct, pos_mult = strategy._calculate_kelly_position_size()
        recent_wr = wins / (wins + losses)
        
        print(f"  {name}:")
        print(f"    Win Rate: {recent_wr:.0%}")
        print(f"    Kelly Fraction: {kelly_pct:.2%}")
        print(f"    Position Multiplier: {pos_mult:.2f}x")
        print()
    
    # Demonstrate regime adjustment
    print(f"{'=' * 70}")
    print("REGIME ADJUSTMENT DEMONSTRATION")
    print(f"{'=' * 70}")
    print("\nRecent 5-trade performance affects sizing:\n")
    
    # Clear history with baseline 50% win rate
    strategy.trade_history.clear()
    for i in range(20):
        is_win = i % 2 == 0
        strategy.trade_history.append(TradeRecord(
            entry_price=50000,
            exit_price=51500 if is_win else 49100,
            direction="BUY",
            pnl_pct=0.03 if is_win else -0.018,
            is_win=is_win
        ))
    
    regime_scenarios = [
        ("Poor Recent (1/5 wins = 20%)", [False, False, True, False, False], 0.5),
        ("Neutral Recent (3/5 wins = 60%)", [True, False, True, False, True], 1.0),
        ("Strong Recent (4/5 wins = 80%)", [True, True, True, False, True], 2.0),
    ]
    
    for name, recent_results, expected_mult in regime_scenarios:
        # Replace last 5 trades
        for i, is_win in enumerate(recent_results):
            idx = len(strategy.trade_history) - 5 + i
            strategy.trade_history[idx] = TradeRecord(
                entry_price=50000,
                exit_price=51500 if is_win else 49100,
                direction="BUY",
                pnl_pct=0.03 if is_win else -0.018,
                is_win=is_win
            )
        
        kelly_pct, pos_mult = strategy._calculate_kelly_position_size()
        print(f"  {name}:")
        print(f"    Position Multiplier: {pos_mult:.2f}x (regime adj: {expected_mult}x)")
        print()
    
    print(f"{'=' * 70}")
    print("KEY TAKEAWAYS")
    print(f"{'=' * 70}")
    print("""
1. Kelly Criterion maximizes long-term growth by sizing based on edge
2. Half-Kelly reduces volatility while maintaining most of the growth
3. Regime adjustment further protects capital during drawdowns
4. This overlay can be applied to ANY base strategy (not just RSI)
5. Position sizing is often more important than entry timing!
    """)
    print(f"{'=' * 70}")
