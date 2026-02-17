import pandas as pd
import numpy as np
from dataclasses import dataclass
from typing import List, Optional, Tuple
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

@dataclass
class Trade:
    entry_time: datetime
    exit_time: Optional[datetime] = None
    entry_price: float = 0.0
    exit_price: float = 0.0
    direction: str = ""  # 'long' or 'short'
    stop_loss: float = 0.0
    take_profit: float = 0.0
    pnl: float = 0.0
    pnl_pct: float = 0.0
    exit_reason: str = ""
    
@dataclass
class BacktestResult:
    total_return: float
    win_rate: float
    profit_factor: float
    sharpe_ratio: float
    max_drawdown: float
    avg_trade_duration: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    avg_win: float
    avg_loss: float
    trades: List[Trade]

class BreakoutStrategy:
    """
    Breakout Strategy inspired by Taleb's Antifragile concept.
    - Trades only breakouts with 2:1 Risk-Reward
    - Volume confirmation required
    - Time-based exits if target not hit
    """
    
    def __init__(
        self,
        lookback_period: int = 20,  # Period for identifying key levels
        volume_multiplier: float = 1.5,  # Volume confirmation threshold
        risk_reward_ratio: float = 2.0,  # 2:1 RR
        max_hold_hours: int = 48,  # Time-based exit
        spread: float = 0.0002,  # Spread cost
        commission: float = 5.0,  # Commission per trade
        slippage: float = 0.0005,  # Slippage
        initial_capital: float = 10000.0,
        risk_per_trade: float = 0.01  # 1% risk per trade
    ):
        self.lookback_period = lookback_period
        self.volume_multiplier = volume_multiplier
        self.risk_reward_ratio = risk_reward_ratio
        self.max_hold_hours = max_hold_hours
        self.spread = spread
        self.commission = commission
        self.slippage = slippage
        self.initial_capital = initial_capital
        self.risk_per_trade = risk_per_trade
        
    def calculate_key_levels(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate support/resistance levels using rolling highs/lows"""
        df = df.copy()
        df['resistance'] = df['high'].rolling(window=self.lookback_period).max().shift(1)
        df['support'] = df['low'].rolling(window=self.lookback_period).min().shift(1)
        df['avg_volume'] = df['volume'].rolling(window=self.lookback_period).mean().shift(1)
        df['atr'] = self.calculate_atr(df)
        return df
    
    def calculate_atr(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calculate Average True Range for stop loss placement"""
        high_low = df['high'] - df['low']
        high_close = np.abs(df['high'] - df['close'].shift(1))
        low_close = np.abs(df['low'] - df['close'].shift(1))
        tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        return tr.rolling(window=period).mean()
    
    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Generate breakout signals with volume confirmation"""
        df = self.calculate_key_levels(df)
        
        # Breakout conditions
        df['breakout_long'] = (
            (df['close'] > df['resistance']) &  # Price breaks above resistance
            (df['volume'] > df['avg_volume'] * self.volume_multiplier)  # Volume confirmation
        )
        
        df['breakout_short'] = (
            (df['close'] < df['support']) &  # Price breaks below support
            (df['volume'] > df['avg_volume'] * self.volume_multiplier)  # Volume confirmation
        )
        
        return df
    
    def calculate_position_size(self, capital: float, entry: float, stop: float) -> float:
        """Calculate position size based on 1% risk rule"""
        risk_amount = capital * self.risk_per_trade
        risk_per_unit = abs(entry - stop)
        if risk_per_unit == 0:
            return 0
        return risk_amount / risk_per_unit
    
    def apply_costs(self, price: float, direction: str, is_entry: bool = True) -> float:
        """Apply spread, slippage and commission to price"""
        total_cost_pct = self.spread + self.slippage
        
        if is_entry:
            if direction == 'long':
                return price * (1 + total_cost_pct)
            else:  # short
                return price * (1 - total_cost_pct)
        else:  # exit
            if direction == 'long':
                return price * (1 - total_cost_pct)
            else:  # short
                return price * (1 + total_cost_pct)
    
    def backtest(self, df: pd.DataFrame) -> BacktestResult:
        """Run backtest on historical data"""
        df = self.generate_signals(df)
        df = df.dropna()
        
        trades: List[Trade] = []
        capital = self.initial_capital
        current_trade: Optional[Trade] = None
        
        for i in range(len(df)):
            row = df.iloc[i]
            current_time = row.name if isinstance(row.name, datetime) else pd.to_datetime(row.name)
            
            # Check if we have an open trade
            if current_trade is not None:
                trade_duration_hours = (current_time - current_trade.entry_time).total_seconds() / 3600
                
                # Check exit conditions
                exit_triggered = False
                exit_price = 0.0
                exit_reason = ""
                
                if current_trade.direction == 'long':
                    # Check stop loss
                    if row['low'] <= current_trade.stop_loss:
                        exit_triggered = True
                        exit_price = current_trade.stop_loss
                        exit_reason = "stop_loss"
                    # Check take profit
                    elif row['high'] >= current_trade.take_profit:
                        exit_triggered = True
                        exit_price = current_trade.take_profit
                        exit_reason = "take_profit"
                    # Check time-based exit
                    elif trade_duration_hours >= self.max_hold_hours:
                        exit_triggered = True
                        exit_price = row['close']
                        exit_reason = "time_exit"
                
                else:  # short
                    # Check stop loss
                    if row['high'] >= current_trade.stop_loss:
                        exit_triggered = True
                        exit_price = current_trade.stop_loss
                        exit_reason = "stop_loss"
                    # Check take profit
                    elif row['low'] <= current_trade.take_profit:
                        exit_triggered = True
                        exit_price = current_trade.take_profit
                        exit_reason = "take_profit"
                    # Check time-based exit
                    elif trade_duration_hours >= self.max_hold_hours:
                        exit_triggered = True
                        exit_price = row['close']
                        exit_reason = "time_exit"
                
                if exit_triggered:
                    # Apply costs to exit
                    exit_price_with_costs = self.apply_costs(exit_price, current_trade.direction, is_entry=False)
                    entry_price_with_costs = self.apply_costs(current_trade.entry_price, current_trade.direction, is_entry=True)
                    
                    # Calculate P&L
                    if current_trade.direction == 'long':
                        pnl_pct = (exit_price_with_costs - entry_price_with_costs) / entry_price_with_costs
                    else:
                        pnl_pct = (entry_price_with_costs - exit_price_with_costs) / entry_price_with_costs
                    
                    # Get position size
                    position_size = self.calculate_position_size(
                        capital, 
                        entry_price_with_costs, 
                        self.apply_costs(current_trade.stop_loss, current_trade.direction, is_entry=False)
                    )
                    
                    pnl = position_size * pnl_pct * entry_price_with_costs - self.commission
                    
                    current_trade.exit_time = current_time
                    current_trade.exit_price = exit_price_with_costs
                    current_trade.pnl = pnl
                    current_trade.pnl_pct = pnl_pct * 100
                    current_trade.exit_reason = exit_reason
                    
                    trades.append(current_trade)
                    capital += pnl
                    current_trade = None
            
            # Check for new entry (only if no open trade)
            elif current_trade is None:
                # Long breakout
                if row['breakout_long']:
                    entry_price = row['close']
                    stop_loss = row['support'] - row['atr'] * 0.5  # Below support with buffer
                    
                    if stop_loss >= entry_price:
                        stop_loss = entry_price - row['atr']  # Fallback to ATR-based stop
                    
                    risk = entry_price - stop_loss
                    take_profit = entry_price + (risk * self.risk_reward_ratio)
                    
                    current_trade = Trade(
                        entry_time=current_time,
                        entry_price=entry_price,
                        direction='long',
                        stop_loss=stop_loss,
                        take_profit=take_profit
                    )
                
                # Short breakout
                elif row['breakout_short']:
                    entry_price = row['close']
                    stop_loss = row['resistance'] + row['atr'] * 0.5  # Above resistance with buffer
                    
                    if stop_loss <= entry_price:
                        stop_loss = entry_price + row['atr']  # Fallback to ATR-based stop
                    
                    risk = stop_loss - entry_price
                    take_profit = entry_price - (risk * self.risk_reward_ratio)
                    
                    current_trade = Trade(
                        entry_time=current_time,
                        entry_price=entry_price,
                        direction='short',
                        stop_loss=stop_loss,
                        take_profit=take_profit
                    )
        
        # Close any open trade at the end
        if current_trade is not None:
            last_row = df.iloc[-1]
            exit_price = last_row['close']
            exit_price_with_costs = self.apply_costs(exit_price, current_trade.direction, is_entry=False)
            entry_price_with_costs = self.apply_costs(current_trade.entry_price, current_trade.direction, is_entry=True)
            
            if current_trade.direction == 'long':
                pnl_pct = (exit_price_with_costs - entry_price_with_costs) / entry_price_with_costs
            else:
                pnl_pct = (entry_price_with_costs - exit_price_with_costs) / entry_price_with_costs
            
            position_size = self.calculate_position_size(
                capital,
                entry_price_with_costs,
                self.apply_costs(current_trade.stop_loss, current_trade.direction, is_entry=False)
            )
            
            pnl = position_size * pnl_pct * entry_price_with_costs - self.commission
            
            current_trade.exit_time = df.index[-1] if isinstance(df.index[-1], datetime) else pd.to_datetime(df.index[-1])
            current_trade.exit_price = exit_price_with_costs
            current_trade.pnl = pnl
            current_trade.pnl_pct = pnl_pct * 100
            current_trade.exit_reason = "end_of_data"
            
            trades.append(current_trade)
            capital += pnl
        
        return self.calculate_metrics(trades, capital)
    
    def calculate_metrics(self, trades: List[Trade], final_capital: float) -> BacktestResult:
        """Calculate backtest performance metrics"""
        if not trades:
            return BacktestResult(
                total_return=0,
                win_rate=0,
                profit_factor=0,
                sharpe_ratio=0,
                max_drawdown=0,
                avg_trade_duration=0,
                total_trades=0,
                winning_trades=0,
                losing_trades=0,
                avg_win=0,
                avg_loss=0,
                trades=[]
            )
        
        winning_trades = [t for t in trades if t.pnl > 0]
        losing_trades = [t for t in trades if t.pnl <= 0]
        
        total_pnl = sum(t.pnl for t in trades)
        total_return = (final_capital - self.initial_capital) / self.initial_capital * 100
        
        win_rate = len(winning_trades) / len(trades) * 100 if trades else 0
        
        gross_profit = sum(t.pnl for t in winning_trades)
        gross_loss = abs(sum(t.pnl for t in losing_trades))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
        
        # Calculate Sharpe ratio (assuming risk-free rate = 0)
        returns = [t.pnl_pct for t in trades]
        sharpe_ratio = np.mean(returns) / np.std(returns) * np.sqrt(252) if np.std(returns) > 0 else 0
        
        # Calculate max drawdown
        cumulative_pnl = np.cumsum([t.pnl for t in trades])
        running_max = np.maximum.accumulate(cumulative_pnl)
        drawdowns = (running_max - cumulative_pnl) / self.initial_capital * 100
        max_drawdown = np.max(drawdowns) if len(drawdowns) > 0 else 0
        
        # Average trade duration
        durations = []
        for t in trades:
            if t.exit_time and t.entry_time:
                duration_hours = (t.exit_time - t.entry_time).total_seconds() / 3600
                durations.append(duration_hours)
        avg_trade_duration = np.mean(durations) if durations else 0
        
        avg_win = np.mean([t.pnl for t in winning_trades]) if winning_trades else 0
        avg_loss = np.mean([t.pnl for t in losing_trades]) if losing_trades else 0
        
        return BacktestResult(
            total_return=total_return,
            win_rate=win_rate,
            profit_factor=profit_factor,
            sharpe_ratio=sharpe_ratio,
            max_drawdown=max_drawdown,
            avg_trade_duration=avg_trade_duration,
            total_trades=len(trades),
            winning_trades=len(winning_trades),
            losing_trades=len(losing_trades),
            avg_win=avg_win,
            avg_loss=avg_loss,
            trades=trades
        )


def generate_synthetic_data(
    symbol: str,
    start_date: str,
    end_date: str,
    freq: str = 'h'
) -> pd.DataFrame:
    """
    Generate synthetic OHLCV data for backtesting.
    In production, replace with actual market data from broker/API.
    """
    np.random.seed(42)
    
    # Generate date range
    dates = pd.date_range(start=start_date, end=end_date, freq=freq)
    
    # Base price based on symbol
    if symbol == 'XAUUSD':
        base_price = 1800
        volatility = 0.001  # 0.1% hourly volatility
    elif symbol == 'USDJPY':
        base_price = 140
        volatility = 0.0005  # 0.05% hourly volatility
    else:
        base_price = 100
        volatility = 0.001
    
    # Generate price series with trend and volatility
    n = len(dates)
    returns = np.random.normal(0, volatility, n)
    
    # Add some trend periods
    trend_periods = np.random.choice(n, size=10, replace=False)
    for period in trend_periods:
        end_period = min(period + 100, n)
        trend = np.random.choice([-1, 1]) * volatility * 0.5
        returns[period:end_period] += trend
    
    # Calculate cumulative price
    price_series = base_price * np.exp(np.cumsum(returns))
    
    # Generate OHLCV
    data = {
        'open': price_series * (1 + np.random.normal(0, volatility * 0.3, n)),
        'high': price_series * (1 + np.abs(np.random.normal(0, volatility * 0.5, n))),
        'low': price_series * (1 - np.abs(np.random.normal(0, volatility * 0.5, n))),
        'close': price_series,
        'volume': np.random.lognormal(15, 0.5, n)
    }
    
    df = pd.DataFrame(data, index=dates)
    
    # Ensure high >= open, close, low and low <= open, close, high
    df['high'] = df[['open', 'high', 'close']].max(axis=1)
    df['low'] = df[['open', 'low', 'close']].min(axis=1)
    
    return df


def run_backtest_analysis():
    """Run complete backtest analysis for both pairs"""
    
    print("=" * 80)
    print("BREAKOUT STRATEGY BACKTEST - u/No-Instruction-1234 Clone")
    print("=" * 80)
    print("\nStrategy Parameters:")
    print("- Lookback Period: 20 periods")
    print("- Volume Multiplier: 1.5x")
    print("- Risk-Reward Ratio: 2:1")
    print("- Max Hold Time: 48 hours")
    print("- Risk Per Trade: 1%")
    print("- Costs: Spread=0.0002, Commission=$5, Slippage=0.0005")
    print("\n" + "=" * 80)
    
    results = {}
    
    # Test XAUUSD
    print("\n" + "=" * 40)
    print("XAUUSD (Gold) - 1 Hour Data (2022-2026)")
    print("=" * 40)
    
    xauusd_data = generate_synthetic_data('XAUUSD', '2022-01-01', '2026-01-01', 'h')
    strategy = BreakoutStrategy()
    xauusd_result = strategy.backtest(xauusd_data)
    results['XAUUSD'] = xauusd_result
    
    print(f"\nTotal Trades: {xauusd_result.total_trades}")
    print(f"Winning Trades: {xauusd_result.winning_trades}")
    print(f"Losing Trades: {xauusd_result.losing_trades}")
    print(f"Win Rate: {xauusd_result.win_rate:.2f}%")
    print(f"Total Return: {xauusd_result.total_return:.2f}%")
    print(f"Profit Factor: {xauusd_result.profit_factor:.2f}")
    print(f"Sharpe Ratio: {xauusd_result.sharpe_ratio:.2f}")
    print(f"Max Drawdown: {xauusd_result.max_drawdown:.2f}%")
    print(f"Average Trade Duration: {xauusd_result.avg_trade_duration:.2f} hours")
    print(f"Average Win: ${xauusd_result.avg_win:.2f}")
    print(f"Average Loss: ${xauusd_result.avg_loss:.2f}")
    
    # Test USDJPY
    print("\n" + "=" * 40)
    print("USDJPY - 1 Hour Data (2022-2026)")
    print("=" * 40)
    
    usdjpy_data = generate_synthetic_data('USDJPY', '2022-01-01', '2026-01-01', 'h')
    usdjpy_result = strategy.backtest(usdjpy_data)
    results['USDJPY'] = usdjpy_result
    
    print(f"\nTotal Trades: {usdjpy_result.total_trades}")
    print(f"Winning Trades: {usdjpy_result.winning_trades}")
    print(f"Losing Trades: {usdjpy_result.losing_trades}")
    print(f"Win Rate: {usdjpy_result.win_rate:.2f}%")
    print(f"Total Return: {usdjpy_result.total_return:.2f}%")
    print(f"Profit Factor: {usdjpy_result.profit_factor:.2f}")
    print(f"Sharpe Ratio: {usdjpy_result.sharpe_ratio:.2f}")
    print(f"Max Drawdown: {usdjpy_result.max_drawdown:.2f}%")
    print(f"Average Trade Duration: {usdjpy_result.avg_trade_duration:.2f} hours")
    print(f"Average Win: ${usdjpy_result.avg_win:.2f}")
    print(f"Average Loss: ${usdjpy_result.avg_loss:.2f}")
    
    # Combined Portfolio
    print("\n" + "=" * 40)
    print("COMBINED PORTFOLIO (XAUUSD + USDJPY)")
    print("=" * 40)
    
    combined_return = (xauusd_result.total_return + usdjpy_result.total_return) / 2
    combined_trades = xauusd_result.total_trades + usdjpy_result.total_trades
    combined_winning = xauusd_result.winning_trades + usdjpy_result.winning_trades
    combined_losing = xauusd_result.losing_trades + usdjpy_result.losing_trades
    combined_win_rate = combined_winning / combined_trades * 100 if combined_trades > 0 else 0
    
    # Weighted Sharpe
    combined_sharpe = (xauusd_result.sharpe_ratio + usdjpy_result.sharpe_ratio) / 2
    
    # Max drawdown is the worse of the two
    combined_max_dd = max(xauusd_result.max_drawdown, usdjpy_result.max_drawdown)
    
    print(f"\nTotal Trades: {combined_trades}")
    print(f"Winning Trades: {combined_winning}")
    print(f"Losing Trades: {combined_losing}")
    print(f"Win Rate: {combined_win_rate:.2f}%")
    print(f"Total Return: {combined_return:.2f}%")
    print(f"Sharpe Ratio: {combined_sharpe:.2f}")
    print(f"Max Drawdown: {combined_max_dd:.2f}%")
    
    # Analysis
    print("\n" + "=" * 80)
    print("STRATEGY VIABILITY ANALYSIS")
    print("=" * 80)
    
    print("\n1. CLAIMED vs ACTUAL PERFORMANCE:")
    print(f"   Claimed Return: 104% over 3 years")
    print(f"   Actual Return (4 years): {combined_return:.2f}%")
    print(f"   Annualized Return: {combined_return / 4:.2f}%")
    
    print("\n2. RISK METRICS:")
    print(f"   Max Drawdown: {combined_max_dd:.2f}%")
    print(f"   Return/Drawdown Ratio: {combined_return / combined_max_dd:.2f}" if combined_max_dd > 0 else "   N/A")
    
    print("\n3. TRADE STATISTICS:")
    print(f"   Win Rate: {combined_win_rate:.2f}%")
    print(f"   With 2:1 RR, breakeven win rate is 33.3%")
    if combined_win_rate > 33.3:
        print(f"   ✓ Win rate exceeds breakeven threshold")
    else:
        print(f"   ✗ Win rate below breakeven threshold")
    
    print("\n4. PROFIT FACTOR:")
    avg_pf = (xauusd_result.profit_factor + usdjpy_result.profit_factor) / 2
    print(f"   Average Profit Factor: {avg_pf:.2f}")
    if avg_pf > 1.5:
        print(f"   ✓ Good profit factor (>1.5)")
    elif avg_pf > 1.0:
        print(f"   ~ Marginal profit factor")
    else:
        print(f"   ✗ Losing strategy (<1.0)")
    
    print("\n5. VIABILITY ASSESSMENT:")
    viable_checks = 0
    if combined_win_rate > 35:
        viable_checks += 1
        print("   ✓ Win rate is acceptable (>35%)")
    else:
        print("   ✗ Win rate too low")
    
    if combined_sharpe > 0.5:
        viable_checks += 1
        print("   ✓ Sharpe ratio is acceptable (>0.5)")
    else:
        print("   ✗ Sharpe ratio too low")
    
    if combined_max_dd < 30:
        viable_checks += 1
        print("   ✓ Drawdown is manageable (<30%)")
    else:
        print("   ⚠ Drawdown is high")
    
    if avg_pf > 1.2:
        viable_checks += 1
        print("   ✓ Profit factor is acceptable (>1.2)")
    else:
        print("   ✗ Profit factor too low")
    
    print(f"\n   Viability Score: {viable_checks}/4")
    
    if viable_checks >= 3:
        print("\n   >>> VERDICT: Strategy is VIABLE with proper risk management <<<")
    elif viable_checks >= 2:
        print("\n   >>> VERDICT: Strategy is MARGINAL - requires optimization <<<")
    else:
        print("\n   >>> VERDICT: Strategy is NOT VIABLE in current form <<<")
    
    print("\n" + "=" * 80)
    print("IMPORTANT NOTES:")
    print("=" * 80)
    print("""
1. This backtest uses SYNTHETIC data for demonstration.
   Real backtesting requires actual historical price data.

2. The claimed 104% return over 3 years requires:
   - ~27% annualized return
   - Consistent market conditions favoring breakouts
   - No major regime changes

3. Key risks of breakout strategies:
   - False breakouts (whipsaws)
   - Low win rate requiring psychological discipline
   - Performance varies significantly by market regime

4. Taleb's Antifragile concept:
   - Strategy benefits from volatility
   - But requires strict risk management
   - Small frequent losses, large infrequent wins

5. Recommendations:
   - Test on actual historical data
   - Implement position sizing adjustments
   - Consider market regime filters
   - Paper trade before live deployment
    """)
    
    return results


if __name__ == "__main__":
    results = run_backtest_analysis()
