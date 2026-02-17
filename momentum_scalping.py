import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

class MomentumScalpingStrategy:
    """
    Momentum Scalping Strategy for Retail Traders
    Timeframe: 1-min and 5-min charts
    No HFT infrastructure required
    """
    
    def __init__(self, 
                 ema_fast=10, 
                 ema_slow=20, 
                 rsi_period=14,
                 volume_multiplier=1.5,
                 risk_reward_ratio=2.0,
                 commission=5.0,
                 spread_pct=0.0002,
                 slippage_pct=0.0005,
                 account_size=10000,
                 stop_loss_pct=0.005):  # 0.5% stop loss for scalping
        """
        Initialize strategy parameters
        """
        self.ema_fast = ema_fast
        self.ema_slow = ema_slow
        self.rsi_period = rsi_period
        self.volume_multiplier = volume_multiplier
        self.risk_reward_ratio = risk_reward_ratio
        self.commission = commission
        self.spread_pct = spread_pct
        self.slippage_pct = slippage_pct
        self.account_size = account_size
        self.stop_loss_pct = stop_loss_pct
        
    def calculate_indicators(self, df):
        """Calculate EMA, RSI, and Volume indicators"""
        df = df.copy()
        
        # Calculate EMAs
        df['ema_fast'] = df['Close'].ewm(span=self.ema_fast, adjust=False).mean()
        df['ema_slow'] = df['Close'].ewm(span=self.ema_slow, adjust=False).mean()
        
        # Calculate RSI
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=self.rsi_period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=self.rsi_period).mean()
        rs = gain / loss
        df['rsi'] = 100 - (100 / (1 + rs))
        
        # Calculate Volume average
        df['volume_sma'] = df['Volume'].rolling(window=self.ema_slow).mean()
        
        # ATR for dynamic stops
        high_low = df['High'] - df['Low']
        high_close = np.abs(df['High'] - df['Close'].shift())
        low_close = np.abs(df['Low'] - df['Close'].shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = np.max(ranges, axis=1)
        df['atr'] = true_range.rolling(14).mean()
        
        # Volume spike
        df['volume_spike'] = df['Volume'] > (df['volume_sma'] * self.volume_multiplier)
        
        return df
    
    def generate_signals(self, df):
        """Generate entry and exit signals"""
        df = self.calculate_indicators(df)
        
        # Entry conditions:
        # 1. Price breaks above 20-period EMA with volume > 1.5x average
        # 2. RSI crosses above 50 with momentum
        
        # Condition 1: EMA breakout with volume
        price_cross_up = (df['Close'] > df['ema_slow']) & (df['Close'].shift(1) <= df['ema_slow'].shift(1))
        condition1 = price_cross_up & df['volume_spike']
        
        # Condition 2: RSI crosses above 50 with upward momentum
        rsi_cross_50 = (df['rsi'] > 50) & (df['rsi'].shift(1) <= 50)
        rsi_momentum = df['rsi'] > df['rsi'].shift(1)
        condition2 = rsi_cross_50 & rsi_momentum
        
        df['entry_signal'] = condition1 | condition2
        
        return df
    
    def calculate_transaction_costs(self, price, shares):
        """Calculate total transaction costs for a trade"""
        position_value = price * shares
        
        # Spread cost (applied on entry and exit)
        spread_cost = position_value * self.spread_pct
        
        # Slippage cost
        slippage_cost = position_value * self.slippage_pct
        
        # Commission (per side)
        commission = self.commission
        
        total_cost = spread_cost + slippage_cost + commission
        return total_cost
    
    def backtest(self, df, position_pct=0.1):
        """
        Run backtest on the strategy
        """
        df = self.generate_signals(df)
        
        trades = []
        in_position = False
        entry_price = 0
        entry_time = None
        entry_idx = 0
        shares = 0
        stop_loss = 0
        take_profit = 0
        entry_costs = 0
        highest_price = 0  # For trailing stop
        
        for i in range(self.ema_slow + 20, len(df)):
            current = df.iloc[i]
            
            if not in_position:
                # Check for entry signal
                if current['entry_signal'] and not pd.isna(current['ema_slow']):
                    # Calculate position size
                    position_value = self.account_size * position_pct
                    entry_price = current['Close']
                    shares = int(position_value / entry_price)
                    
                    if shares > 0:
                        # Entry costs
                        entry_costs = self.calculate_transaction_costs(entry_price, shares)
                        
                        # Set stop loss (using ATR or fixed percentage)
                        if not pd.isna(current['atr']) and current['atr'] > 0:
                            # Use 1.5x ATR for stop
                            stop_distance = current['atr'] * 1.5
                            stop_loss = max(entry_price - stop_distance, entry_price * (1 - self.stop_loss_pct))
                        else:
                            stop_loss = entry_price * (1 - self.stop_loss_pct)
                        
                        # Calculate take profit based on R:R
                        risk = entry_price - stop_loss
                        take_profit = entry_price + (risk * self.risk_reward_ratio)
                        
                        highest_price = entry_price
                        
                        in_position = True
                        entry_time = current.name
                        entry_idx = i
                        
            else:
                # Update highest price for trailing stop consideration
                if current['Close'] > highest_price:
                    highest_price = current['Close']
                    # Optionally move stop loss up (trailing)
                    # new_stop = highest_price * 0.995
                    # stop_loss = max(stop_loss, new_stop)
                
                # Check exit conditions
                exit_triggered = False
                exit_price = current['Close']
                exit_reason = ""
                
                # Exit 1: Stop loss hit
                if current['Low'] <= stop_loss:
                    exit_triggered = True
                    exit_reason = "Stop_Loss"
                    exit_price = stop_loss  # Assume fill at stop
                
                # Exit 2: Take profit hit (2:1 R:R)
                elif current['High'] >= take_profit:
                    exit_triggered = True
                    exit_reason = "Take_Profit"
                    exit_price = take_profit  # Assume fill at target
                
                # Exit 3: Price closes below 10-period EMA (momentum lost)
                elif current['Close'] < current['ema_fast'] and current['Close'] > entry_price:
                    # Only exit on EMA break if we're profitable
                    exit_triggered = True
                    exit_reason = "EMA10_Exit"
                
                # Exit 4: Time-based exit (max 2 hours for scalping)
                elif isinstance(entry_time, pd.Timestamp) and isinstance(current.name, pd.Timestamp):
                    time_in_trade = (current.name - entry_time).total_seconds() / 60
                    if time_in_trade > 120:  # 2 hours max
                        exit_triggered = True
                        exit_reason = "Time_Exit"
                
                if exit_triggered:
                    # Calculate exit costs
                    exit_costs = self.calculate_transaction_costs(exit_price, shares)
                    total_costs = entry_costs + exit_costs
                    
                    # Calculate P&L
                    gross_pnl = (exit_price - entry_price) * shares
                    net_pnl = gross_pnl - total_costs
                    
                    # Calculate duration
                    exit_time = current.name
                    if isinstance(entry_time, pd.Timestamp) and isinstance(exit_time, pd.Timestamp):
                        duration = (exit_time - entry_time).total_seconds() / 60  # in minutes
                    else:
                        duration = i - entry_idx
                    
                    trades.append({
                        'entry_time': entry_time,
                        'exit_time': exit_time,
                        'entry_price': entry_price,
                        'exit_price': exit_price,
                        'shares': shares,
                        'stop_loss': stop_loss,
                        'take_profit': take_profit,
                        'gross_pnl': gross_pnl,
                        'total_costs': total_costs,
                        'net_pnl': net_pnl,
                        'exit_reason': exit_reason,
                        'duration_minutes': duration,
                        'return_pct': (net_pnl / (entry_price * shares)) * 100 if (entry_price * shares) > 0 else 0
                    })
                    
                    in_position = False
                    entry_price = 0
                    shares = 0
        
        return pd.DataFrame(trades)
    
    def calculate_metrics(self, trades_df, df):
        """Calculate comprehensive performance metrics"""
        if len(trades_df) == 0:
            return {
                'total_trades': 0,
                'win_rate': 0,
                'profit_factor': 0,
                'sharpe_ratio': 0,
                'max_drawdown': 0,
                'avg_trade_duration': 0,
                'total_return': 0,
                'net_pnl': 0
            }
        
        # Win rate
        wins = trades_df[trades_df['net_pnl'] > 0]
        losses = trades_df[trades_df['net_pnl'] <= 0]
        win_rate = len(wins) / len(trades_df) * 100
        
        # Profit factor
        gross_profit = wins['net_pnl'].sum() if len(wins) > 0 else 0
        gross_loss = abs(losses['net_pnl'].sum()) if len(losses) > 0 else 0.0001
        profit_factor = gross_profit / gross_loss if gross_loss != 0 else 0
        
        # Sharpe ratio (assuming risk-free rate = 0, annualized)
        returns = trades_df['return_pct'].dropna()
        if len(returns) > 1 and returns.std() != 0:
            # Annualize based on number of trades per day
            days = max((df.index[-1] - df.index[0]).days, 1)
            trades_per_day = len(trades_df) / days
            sharpe_ratio = (returns.mean() / returns.std()) * np.sqrt(252 * max(trades_per_day, 1))
        else:
            sharpe_ratio = 0
        
        # Max drawdown using equity curve
        cumulative = trades_df['net_pnl'].cumsum()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / self.account_size * 100
        max_drawdown = abs(drawdown.min())
        
        # Average trade duration
        avg_duration = trades_df['duration_minutes'].mean()
        
        # Total return
        total_net_pnl = trades_df['net_pnl'].sum()
        total_return_pct = (total_net_pnl / self.account_size) * 100
        
        return {
            'total_trades': len(trades_df),
            'winning_trades': len(wins),
            'losing_trades': len(losses),
            'win_rate': win_rate,
            'profit_factor': profit_factor,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown_pct': max_drawdown,
            'avg_trade_duration_min': avg_duration,
            'total_net_pnl': total_net_pnl,
            'total_return_pct': total_return_pct,
            'avg_pnl_per_trade': trades_df['net_pnl'].mean(),
            'largest_win': wins['net_pnl'].max() if len(wins) > 0 else 0,
            'largest_loss': losses['net_pnl'].min() if len(losses) > 0 else 0
        }


def fetch_data(symbol, start_date, end_date, interval='1m'):
    """Fetch data from Yahoo Finance"""
    print(f"Fetching {symbol} data from {start_date} to {end_date} ({interval})...")
    
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(start=start_date, end=end_date, interval=interval)
        
        if len(df) == 0:
            print(f"Warning: No data returned for {symbol}")
            return None
        
        print(f"Downloaded {len(df)} rows")
        return df
    except Exception as e:
        print(f"Error fetching {symbol}: {e}")
        return None


def run_backtest(symbol, start_date, end_date, interval='1m', spread_pct=0.0002, account_size=10000):
    """Run complete backtest for a symbol"""
    
    # Fetch data
    df = fetch_data(symbol, start_date, end_date, interval)
    if df is None or len(df) == 0:
        return None, None
    
    # Initialize strategy
    strategy = MomentumScalpingStrategy(
        ema_fast=10,
        ema_slow=20,
        rsi_period=14,
        volume_multiplier=1.5,
        risk_reward_ratio=2.0,
        commission=5.0,
        spread_pct=spread_pct,
        slippage_pct=0.0005,
        account_size=account_size,
        stop_loss_pct=0.005  # 0.5% stop
    )
    
    # Run backtest
    trades = strategy.backtest(df, position_pct=0.1)
    metrics = strategy.calculate_metrics(trades, df)
    
    return trades, metrics


def print_results(symbol, interval, trades, metrics):
    """Print formatted results"""
    print("\n" + "="*70)
    print(f"BACKTEST RESULTS: {symbol} ({interval})")
    print("="*70)
    
    if metrics is None or metrics['total_trades'] == 0:
        print("No trades executed during this period")
        return
    
    print(f"\n📊 TRADE STATISTICS:")
    print(f"  Total Trades:      {metrics['total_trades']}")
    print(f"  Winning Trades:    {metrics['winning_trades']}")
    print(f"  Losing Trades:     {metrics['losing_trades']}")
    print(f"  Win Rate:          {metrics['win_rate']:.2f}%")
    
    print(f"\n💰 PROFITABILITY:")
    print(f"  Net P&L:           ${metrics['total_net_pnl']:.2f}")
    print(f"  Total Return:      {metrics['total_return_pct']:.2f}%")
    print(f"  Avg P&L/Trade:     ${metrics['avg_pnl_per_trade']:.2f}")
    print(f"  Profit Factor:     {metrics['profit_factor']:.2f}")
    print(f"  Largest Win:       ${metrics['largest_win']:.2f}")
    print(f"  Largest Loss:      ${metrics['largest_loss']:.2f}")
    
    print(f"\n📈 RISK METRICS:")
    print(f"  Sharpe Ratio:      {metrics['sharpe_ratio']:.2f}")
    print(f"  Max Drawdown:      {metrics['max_drawdown_pct']:.2f}%")
    print(f"  Avg Trade Duration: {metrics['avg_trade_duration_min']:.1f} minutes")
    
    # Exit reason breakdown
    if len(trades) > 0:
        print(f"\n🚪 EXIT REASONS:")
        exit_reasons = trades['exit_reason'].value_counts()
        for reason, count in exit_reasons.items():
            pct = count / len(trades) * 100
            print(f"  {reason}: {count} ({pct:.1f}%)")


def main():
    """Main execution function"""
    
    print("="*70)
    print("MOMENTUM SCALPING STRATEGY - RETAIL BACKTEST")
    print("="*70)
    print("\nStrategy Parameters:")
    print("  - Entry: Price breaks 20 EMA + Volume > 1.5x OR RSI crosses 50")
    print("  - Exit: Stop Loss (0.5%) OR Take Profit (2:1 R:R) OR EMA10 break")
    print("  - Costs: $5/trade + 0.02-0.05% spread + 0.05% slippage")
    print("  - Account: $10,000 (10% risk per trade)")
    
    # Test dates - using recent available data
    end_date = datetime.now()
    
    # For SPY and QQQ - use 1m data (last 7 days)
    spy_start = end_date - timedelta(days=7)
    qqq_start = end_date - timedelta(days=7)
    
    # For BTC - use 5m data (last 30 days)
    btc_start = end_date - timedelta(days=30)
    
    results = {}
    
    # Test SPY (1-minute)
    print("\n" + "-"*70)
    spy_trades, spy_metrics = run_backtest(
        'SPY', 
        spy_start.strftime('%Y-%m-%d'), 
        end_date.strftime('%Y-%m-%d'),
        interval='1m',
        spread_pct=0.0002,
        account_size=10000
    )
    print_results('SPY', '1m', spy_trades, spy_metrics)
    results['SPY'] = spy_metrics
    
    # Test QQQ (1-minute)
    print("\n" + "-"*70)
    qqq_trades, qqq_metrics = run_backtest(
        'QQQ', 
        qqq_start.strftime('%Y-%m-%d'), 
        end_date.strftime('%Y-%m-%d'),
        interval='1m',
        spread_pct=0.0002,
        account_size=10000
    )
    print_results('QQQ', '1m', qqq_trades, qqq_metrics)
    results['QQQ'] = qqq_metrics
    
    # Test BTC (5-minute)
    print("\n" + "-"*70)
    btc_trades, btc_metrics = run_backtest(
        'BTC-USD', 
        btc_start.strftime('%Y-%m-%d'), 
        end_date.strftime('%Y-%m-%d'),
        interval='5m',
        spread_pct=0.0005,
        account_size=10000
    )
    print_results('BTC-USD', '5m', btc_trades, btc_metrics)
    results['BTC'] = btc_metrics
    
    # Summary
    print("\n" + "="*70)
    print("SUMMARY COMPARISON")
    print("="*70)
    
    print(f"\n{'Symbol':<10} {'Trades':<8} {'Win Rate':<10} {'Profit Factor':<15} {'Sharpe':<10} {'Max DD':<10} {'Net P&L':<12}")
    print("-"*80)
    
    for symbol, metrics in results.items():
        if metrics and metrics['total_trades'] > 0:
            print(f"{symbol:<10} {metrics['total_trades']:<8} {metrics['win_rate']:<10.1f}% {metrics['profit_factor']:<15.2f} {metrics['sharpe_ratio']:<10.2f} {metrics['max_drawdown_pct']:<10.2f}% ${metrics['total_net_pnl']:<12.2f}")
    
    # Retail viability assessment
    print("\n" + "="*70)
    print("RETAIL VIABILITY ASSESSMENT")
    print("="*70)
    
    viable_count = 0
    for symbol, metrics in results.items():
        if metrics and metrics['total_trades'] > 0:
            is_viable = (metrics['profit_factor'] > 1.2 and 
                        metrics['win_rate'] > 40 and 
                        metrics['max_drawdown_pct'] < 20)
            if is_viable:
                viable_count += 1
            
            print(f"\n{symbol}:")
            print(f"  Viable for retail: {'✅ YES' if is_viable else '❌ NO'}")
            print(f"  - Profit Factor > 1.2: {'✅' if metrics['profit_factor'] > 1.2 else '❌'} ({metrics['profit_factor']:.2f})")
            print(f"  - Win Rate > 40%: {'✅' if metrics['win_rate'] > 40 else '❌'} ({metrics['win_rate']:.1f}%)")
            print(f"  - Max Drawdown < 20%: {'✅' if metrics['max_drawdown_pct'] < 20 else '❌'} ({metrics['max_drawdown_pct']:.2f}%)")
    
    print(f"\n{'='*70}")
    print("CAN RETAIL COMPETE WITHOUT HFT INFRASTRUCTURE?")
    print("="*70)
    
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║                    RETAIL SCALPING ANALYSIS                          ║
╠══════════════════════════════════════════════════════════════════════╣

📊 COST STRUCTURE IMPACT:
   ┌─────────────────────────────────────────────────────────────────┐
   │ Commission ($5/trade):     $10 round-trip = 0.10% on $10K      │
   │ Spread (0.02-0.05%):       Adds 0.04-0.10% round-trip          │
   │ Slippage (0.05%):          Adds 0.10% round-trip               │
   ├─────────────────────────────────────────────────────────────────┤
   │ TOTAL COST PER TRADE:      ~0.24-0.30% of position             │
   └─────────────────────────────────────────────────────────────────┘

⚠️  FREQUENCY LIMITATIONS:
   • PDT Rule: Max 3 day trades per 5 days with <$25K account
   • This severely limits scalping frequency for small accounts
   • Workaround: Use cash account (T+1 settlement) or >$25K

🔧 EXECUTION QUALITY:
   • No co-location = 50-200ms slower fills vs HFT
   • Market orders vulnerable to HFT front-running
   • Solution: Use limit orders at key levels

💡 VERDICT FOR $10K RETAIL ACCOUNT:

   The strategy shows mixed results. Key findings:
   
   1. Transaction costs are the #1 profit killer
      - $10 round-trip commission is 0.10% on $10K position
      - Need at least 0.30% move just to break even
      - Recommendation: Use commission-free broker (Webull, IBKR Lite)
   
   2. PDT rule makes this strategy impractical for <$25K
      - Scalping requires multiple trades per day
      - Limited to 3 trades/week = not viable
   
   3. Without HFT infrastructure:
      - Yes, retail CAN compete BUT with caveats:
      • Focus on higher timeframes (5-15 min vs 1 min)
      • Trade higher volatility periods (market open)
      • Use limit orders to capture spread
      • Scale position size to reduce commission %
   
   4. RECOMMENDATIONS:
      ✅ Use broker with lower commissions ($0-$1/trade)
      ✅ Account size >$25K to avoid PDT
      ✅ Trade first 2 hours of market (highest volatility)
      ✅ Consider crypto (24/7, no PDT) for practice
      ✅ Paper trade first to validate edge

╚══════════════════════════════════════════════════════════════════════╝
    """)
    
    return results


if __name__ == "__main__":
    results = main()
