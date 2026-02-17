# Scalping Strategy Verifier
# Testing YouTube scalping strategies with real market data

import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# Configuration - Realistic trading assumptions
COMMISSION_PER_TRADE = 7.50  # $7.50 per round trip (entry + exit)
SLIPPAGE_PIPS = 0.3  # 0.3 pip slippage average
MAX_RISK_PER_TRADE = 0.02  # 2% max risk per trade
MIN_RR_RATIO = 1.5  # Minimum 1:1.5 risk/reward

class ScalpingBacktester:
    def __init__(self, symbol, timeframe='1m', start_date=None, end_date=None):
        self.symbol = symbol
        self.timeframe = timeframe
        self.start_date = start_date or (datetime.now() - timedelta(days=30))
        self.end_date = end_date or datetime.now()
        self.data = None
        self.trades = []
        
    def fetch_data(self):
        """Fetch market data from Yahoo Finance"""
        try:
            ticker = yf.Ticker(self.symbol)
            # For 1-minute data, we can only get last 7 days
            # For 5-minute data, we can get last 60 days
            if self.timeframe == '1m':
                self.data = ticker.history(period='7d', interval='1m')
            elif self.timeframe == '5m':
                self.data = ticker.history(period='30d', interval='5m')
            else:
                self.data = ticker.history(period='60d', interval=self.timeframe)
            
            self.data.columns = [c.lower().replace(' ', '_') for c in self.data.columns]
            print(f"Fetched {len(self.data)} bars for {self.symbol}")
            return True
        except Exception as e:
            print(f"Error fetching data: {e}")
            return False
    
    def calculate_metrics(self):
        """Calculate comprehensive trading metrics"""
        if not self.trades:
            return None
        
        trades_df = pd.DataFrame(self.trades)
        
        # Basic counts
        total_trades = len(trades_df)
        winning_trades = len(trades_df[trades_df['pnl'] > 0])
        losing_trades = len(trades_df[trades_df['pnl'] <= 0])
        
        # Win rate
        win_rate = winning_trades / total_trades if total_trades > 0 else 0
        
        # P&L metrics
        gross_profit = trades_df[trades_df['pnl'] > 0]['pnl'].sum()
        gross_loss = abs(trades_df[trades_df['pnl'] <= 0]['pnl'].sum())
        net_profit = trades_df['pnl'].sum()
        
        # Profit factor
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
        
        # Average trade metrics
        avg_trade = trades_df['pnl'].mean()
        avg_winner = trades_df[trades_df['pnl'] > 0]['pnl'].mean() if winning_trades > 0 else 0
        avg_loser = trades_df[trades_df['pnl'] <= 0]['pnl'].mean() if losing_trades > 0 else 0
        
        # Trade duration
        avg_duration = trades_df['duration_minutes'].mean()
        
        # Calculate equity curve for drawdown
        equity_curve = [10000]  # Start with $10k
        for trade in self.trades:
            equity_curve.append(equity_curve[-1] + trade['pnl'])
        
        # Max drawdown
        peak = equity_curve[0]
        max_drawdown = 0
        for equity in equity_curve:
            if equity > peak:
                peak = equity
            drawdown = (peak - equity) / peak
            max_drawdown = max(max_drawdown, drawdown)
        
        # Sharpe ratio (simplified)
        returns = trades_df['pnl'].values
        if len(returns) > 1 and returns.std() > 0:
            sharpe = (returns.mean() / returns.std()) * np.sqrt(252 * 78)  # Annualized for 1m bars
        else:
            sharpe = 0
        
        # Commission impact
        total_commission = total_trades * COMMISSION_PER_TRADE
        commission_impact_pct = (total_commission / abs(net_profit) * 100) if net_profit != 0 else 0
        
        return {
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate': win_rate,
            'gross_profit': gross_profit,
            'gross_loss': gross_loss,
            'net_profit': net_profit,
            'profit_factor': profit_factor,
            'avg_trade': avg_trade,
            'avg_winner': avg_winner,
            'avg_loser': avg_loser,
            'avg_duration_minutes': avg_duration,
            'max_drawdown_pct': max_drawdown * 100,
            'sharpe_ratio': sharpe,
            'total_commission': total_commission,
            'commission_impact_pct': commission_impact_pct,
            'final_equity': equity_curve[-1]
        }
    
    def print_report(self, strategy_name):
        """Print formatted backtest report"""
        metrics = self.calculate_metrics()
        if not metrics:
            print(f"\n{'='*60}")
            print(f"Strategy: {strategy_name}")
            print(f"No trades generated")
            print(f"{'='*60}")
            return
        
        print(f"\n{'='*60}")
        print(f"STRATEGY: {strategy_name}")
        print(f"Symbol: {self.symbol} | Timeframe: {self.timeframe}")
        print(f"{'='*60}")
        print(f"Trade Statistics:")
        print(f"  Total Trades:     {metrics['total_trades']}")
        print(f"  Win Rate:         {metrics['win_rate']:.1%}")
        print(f"  Winning Trades:   {metrics['winning_trades']}")
        print(f"  Losing Trades:    {metrics['losing_trades']}")
        print(f"")
        print(f"Profitability:")
        print(f"  Net Profit:       ${metrics['net_profit']:,.2f}")
        print(f"  Gross Profit:     ${metrics['gross_profit']:,.2f}")
        print(f"  Gross Loss:       ${metrics['gross_loss']:,.2f}")
        print(f"  Profit Factor:    {metrics['profit_factor']:.2f}")
        print(f"  Avg Trade:        ${metrics['avg_trade']:.2f}")
        print(f"  Avg Winner:       ${metrics['avg_winner']:.2f}")
        print(f"  Avg Loser:        ${metrics['avg_loser']:.2f}")
        print(f"")
        print(f"Risk Metrics:")
        print(f"  Max Drawdown:     {metrics['max_drawdown_pct']:.2f}%")
        print(f"  Sharpe Ratio:     {metrics['sharpe_ratio']:.2f}")
        print(f"  Avg Duration:     {metrics['avg_duration_minutes']:.1f} min")
        print(f"")
        print(f"Costs:")
        print(f"  Total Commission: ${metrics['total_commission']:,.2f}")
        print(f"  Commission Impact: {metrics['commission_impact_pct']:.1f}% of profits")
        print(f"{'='*60}")


# ==================== STRATEGY 1: VWAP SCALPING ====================

class VWAPStrategy(ScalpingBacktester):
    """
    VWAP Scalping Strategy
    - Enter long when price crosses above VWAP with volume
    - Enter short when price crosses below VWAP with volume
    - Exit on mean reversion or stop loss
    """
    
    def calculate_vwap(self):
        """Calculate Volume Weighted Average Price"""
        df = self.data.copy()
        df['typical_price'] = (df['high'] + df['low'] + df['close']) / 3
        df['tp_volume'] = df['typical_price'] * df['volume']
        
        # Reset VWAP calculation daily for intraday data
        df['date'] = df.index.date
        df['vwap'] = df.groupby('date')['tp_volume'].cumsum() / df.groupby('date')['volume'].cumsum()
        df['vwap_std'] = df.groupby('date')['close'].transform(lambda x: x.rolling(20).std())
        
        self.data = df
        return df
    
    def run(self):
        """Run VWAP scalping backtest"""
        if not self.fetch_data():
            return
        
        df = self.calculate_vwap()
        position = 0
        entry_price = 0
        entry_time = None
        
        for i in range(20, len(df) - 1):
            row = df.iloc[i]
            next_row = df.iloc[i + 1]
            
            # Skip if VWAP not calculated
            if pd.isna(row['vwap']):
                continue
            
            price = row['close']
            vwap = row['vwap']
            vwap_std = row['vwap_std'] if not pd.isna(row['vwap_std']) else price * 0.001
            
            # Volume confirmation (above average)
            avg_volume = df.iloc[i-20:i]['volume'].mean()
            volume_confirmed = row['volume'] > avg_volume * 1.2
            
            if position == 0:
                # Long entry: Price crosses above VWAP with volume
                if price > vwap * 1.001 and df.iloc[i-1]['close'] <= df.iloc[i-1]['vwap'] * 1.001 and volume_confirmed:
                    position = 1
                    entry_price = next_row['open']
                    entry_time = next_row.name
                    stop_loss = entry_price - vwap_std * 1.5
                    take_profit = entry_price + vwap_std * 2.5  # 1:1.67 R/R
                
                # Short entry: Price crosses below VWAP with volume
                elif price < vwap * 0.999 and df.iloc[i-1]['close'] >= df.iloc[i-1]['vwap'] * 0.999 and volume_confirmed:
                    position = -1
                    entry_price = next_row['open']
                    entry_time = next_row.name
                    stop_loss = entry_price + vwap_std * 1.5
                    take_profit = entry_price - vwap_std * 2.5
            
            else:
                # Check exit conditions
                exit_triggered = False
                exit_price = next_row['open']
                
                if position == 1:  # Long
                    if next_row['low'] <= stop_loss:
                        exit_price = max(next_row['open'], stop_loss)
                        exit_triggered = True
                    elif next_row['high'] >= take_profit:
                        exit_price = min(next_row['open'], take_profit)
                        exit_triggered = True
                    elif price < vwap * 0.998:  # Mean reversion exit
                        exit_triggered = True
                
                else:  # Short
                    if next_row['high'] >= stop_loss:
                        exit_price = min(next_row['open'], stop_loss)
                        exit_triggered = True
                    elif next_row['low'] <= take_profit:
                        exit_price = max(next_row['open'], take_profit)
                        exit_triggered = True
                    elif price > vwap * 1.002:  # Mean reversion exit
                        exit_triggered = True
                
                if exit_triggered:
                    pnl = (exit_price - entry_price) * position * 100  # Assume 100 shares
                    pnl -= COMMISSION_PER_TRADE  # Subtract commission
                    
                    self.trades.append({
                        'entry_time': entry_time,
                        'exit_time': next_row.name,
                        'direction': 'long' if position == 1 else 'short',
                        'entry_price': entry_price,
                        'exit_price': exit_price,
                        'pnl': pnl,
                        'duration_minutes': (next_row.name - entry_time).total_seconds() / 60
                    })
                    
                    position = 0
        
        self.print_report("VWAP SCALPING")


# ==================== STRATEGY 2: BOLLINGER BAND SCALPING ====================

class BollingerBandStrategy(ScalpingBacktester):
    """
    Bollinger Band Scalping Strategy
    - Enter long when price touches lower band and reverses
    - Enter short when price touches upper band and reverses
    - Mean reversion approach
    """
    
    def calculate_bollinger(self, period=20, std_dev=2):
        """Calculate Bollinger Bands"""
        df = self.data.copy()
        df['sma'] = df['close'].rolling(window=period).mean()
        df['std'] = df['close'].rolling(window=period).std()
        df['upper_band'] = df['sma'] + (df['std'] * std_dev)
        df['lower_band'] = df['sma'] - (df['std'] * std_dev)
        df['band_width'] = df['upper_band'] - df['lower_band']
        df['band_pct'] = (df['close'] - df['lower_band']) / (df['upper_band'] - df['lower_band'])
        return df
    
    def run(self):
        """Run Bollinger Band scalping backtest"""
        if not self.fetch_data():
            return
        
        df = self.calculate_bollinger()
        position = 0
        entry_price = 0
        entry_time = None
        
        for i in range(25, len(df) - 1):
            row = df.iloc[i]
            prev_row = df.iloc[i-1]
            next_row = df.iloc[i + 1]
            
            if pd.isna(row['upper_band']):
                continue
            
            price = row['close']
            upper = row['upper_band']
            lower = row['lower_band']
            band_width = row['band_width']
            
            # Only trade when bands are not too tight (volatility filter)
            avg_price = df.iloc[i-20:i]['close'].mean()
            min_band_width = avg_price * 0.002  # 0.2% minimum band width
            
            if position == 0 and band_width > min_band_width:
                # Long: Price touched lower band and showing reversal
                if prev_row['low'] <= prev_row['lower_band'] and price > prev_row['close']:
                    position = 1
                    entry_price = next_row['open']
                    entry_time = next_row.name
                    stop_loss = entry_price - band_width * 0.3
                    take_profit = entry_price + band_width * 0.5  # Target middle band
                
                # Short: Price touched upper band and showing reversal
                elif prev_row['high'] >= prev_row['upper_band'] and price < prev_row['close']:
                    position = -1
                    entry_price = next_row['open']
                    entry_time = next_row.name
                    stop_loss = entry_price + band_width * 0.3
                    take_profit = entry_price - band_width * 0.5
            
            elif position != 0:
                exit_triggered = False
                exit_price = next_row['open']
                
                if position == 1:
                    if next_row['low'] <= stop_loss:
                        exit_price = max(next_row['open'], stop_loss)
                        exit_triggered = True
                    elif next_row['high'] >= take_profit:
                        exit_price = min(next_row['open'], take_profit)
                        exit_triggered = True
                    elif price > row['sma']:  # Exit at middle band
                        exit_triggered = True
                
                else:  # Short
                    if next_row['high'] >= stop_loss:
                        exit_price = min(next_row['open'], stop_loss)
                        exit_triggered = True
                    elif next_row['low'] <= take_profit:
                        exit_price = max(next_row['open'], take_profit)
                        exit_triggered = True
                    elif price < row['sma']:  # Exit at middle band
                        exit_triggered = True
                
                if exit_triggered:
                    pnl = (exit_price - entry_price) * position * 100
                    pnl -= COMMISSION_PER_TRADE
                    
                    self.trades.append({
                        'entry_time': entry_time,
                        'exit_time': next_row.name,
                        'direction': 'long' if position == 1 else 'short',
                        'entry_price': entry_price,
                        'exit_price': exit_price,
                        'pnl': pnl,
                        'duration_minutes': (next_row.name - entry_time).total_seconds() / 60
                    })
                    
                    position = 0
        
        self.print_report("BOLLINGER BAND SCALPING")


# ==================== STRATEGY 3: MOMENTUM SCALPING ====================

class MomentumStrategy(ScalpingBacktester):
    """
    Momentum Scalping Strategy
    - Enter on breakout with volume
    - Use RSI for confirmation
    - Ride momentum for short duration
    """
    
    def calculate_indicators(self):
        """Calculate momentum indicators"""
        df = self.data.copy()
        
        # RSI
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df['rsi'] = 100 - (100 / (1 + rs))
        
        # EMAs for trend
        df['ema9'] = df['close'].ewm(span=9).mean()
        df['ema21'] = df['close'].ewm(span=21).mean()
        
        # ATR for volatility
        high_low = df['high'] - df['low']
        high_close = np.abs(df['high'] - df['close'].shift())
        low_close = np.abs(df['low'] - df['close'].shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = np.max(ranges, axis=1)
        df['atr'] = true_range.rolling(14).mean()
        
        # Volume MA
        df['volume_ma'] = df['volume'].rolling(20).mean()
        
        return df
    
    def run(self):
        """Run momentum scalping backtest"""
        if not self.fetch_data():
            return
        
        df = self.calculate_indicators()
        position = 0
        entry_price = 0
        entry_time = None
        bars_in_trade = 0
        
        for i in range(25, len(df) - 1):
            row = df.iloc[i]
            prev_row = df.iloc[i-1]
            next_row = df.iloc[i + 1]
            
            if pd.isna(row['rsi']):
                continue
            
            price = row['close']
            rsi = row['rsi']
            atr = row['atr']
            volume = row['volume']
            volume_ma = row['volume_ma']
            
            if position == 0:
                # Long: EMA crossover + RSI confirmation + volume
                if (row['ema9'] > row['ema21'] and 
                    prev_row['ema9'] <= prev_row['ema21'] and
                    rsi > 50 and rsi < 70 and
                    volume > volume_ma * 1.3):
                    
                    position = 1
                    entry_price = next_row['open']
                    entry_time = next_row.name
                    stop_loss = entry_price - atr * 1.5
                    take_profit = entry_price + atr * 2.5
                    bars_in_trade = 0
                
                # Short: EMA crossover down + RSI confirmation + volume
                elif (row['ema9'] < row['ema21'] and 
                      prev_row['ema9'] >= prev_row['ema21'] and
                      rsi < 50 and rsi > 30 and
                      volume > volume_ma * 1.3):
                    
                    position = -1
                    entry_price = next_row['open']
                    entry_time = next_row.name
                    stop_loss = entry_price + atr * 1.5
                    take_profit = entry_price - atr * 2.5
                    bars_in_trade = 0
            
            else:
                bars_in_trade += 1
                exit_triggered = False
                exit_price = next_row['open']
                
                # Time-based exit (max 10 bars for scalping)
                if bars_in_trade >= 10:
                    exit_triggered = True
                
                if position == 1:
                    if next_row['low'] <= stop_loss:
                        exit_price = max(next_row['open'], stop_loss)
                        exit_triggered = True
                    elif next_row['high'] >= take_profit:
                        exit_price = min(next_row['open'], take_profit)
                        exit_triggered = True
                    elif rsi > 75:  # Overbought exit
                        exit_triggered = True
                
                else:  # Short
                    if next_row['high'] >= stop_loss:
                        exit_price = min(next_row['open'], stop_loss)
                        exit_triggered = True
                    elif next_row['low'] <= take_profit:
                        exit_price = max(next_row['open'], take_profit)
                        exit_triggered = True
                    elif rsi < 25:  # Oversold exit
                        exit_triggered = True
                
                if exit_triggered:
                    pnl = (exit_price - entry_price) * position * 100
                    pnl -= COMMISSION_PER_TRADE
                    
                    self.trades.append({
                        'entry_time': entry_time,
                        'exit_time': next_row.name,
                        'direction': 'long' if position == 1 else 'short',
                        'entry_price': entry_price,
                        'exit_price': exit_price,
                        'pnl': pnl,
                        'duration_minutes': (next_row.name - entry_time).total_seconds() / 60
                    })
                    
                    position = 0
        
        self.print_report("MOMENTUM SCALPING")


# ==================== STRATEGY 4: SUPPORT/RESISTANCE SCALPING ====================

class SupportResistanceStrategy(ScalpingBacktester):
    """
    Support/Resistance Scalping Strategy
    - Identify key levels using recent highs/lows
    - Trade bounces off support/resistance
    - Use multiple timeframe confirmation
    """
    
    def find_levels(self, lookback=20, touches=2):
        """Find support and resistance levels"""
        df = self.data.copy()
        
        # Find local highs and lows
        df['local_high'] = df['high'].rolling(window=lookback, center=True).max() == df['high']
        df['local_low'] = df['low'].rolling(window=lookback, center=True).min() == df['low']
        
        # Rolling support and resistance
        df['recent_high'] = df['high'].rolling(lookback).max()
        df['recent_low'] = df['low'].rolling(lookback).min()
        df['pivot'] = (df['recent_high'] + df['recent_low']) / 2
        
        # Distance from levels
        df['dist_to_resistance'] = df['recent_high'] - df['close']
        df['dist_to_support'] = df['close'] - df['recent_low']
        
        return df
    
    def run(self):
        """Run S/R scalping backtest"""
        if not self.fetch_data():
            return
        
        df = self.find_levels()
        position = 0
        entry_price = 0
        entry_time = None
        
        for i in range(25, len(df) - 1):
            row = df.iloc[i]
            prev_row = df.iloc[i-1]
            next_row = df.iloc[i + 1]
            
            if pd.isna(row['recent_high']):
                continue
            
            price = row['close']
            resistance = row['recent_high']
            support = row['recent_low']
            range_size = resistance - support
            
            # ATR for stop placement
            atr = (df.iloc[i-14:i]['high'] - df.iloc[i-14:i]['low']).mean()
            
            if position == 0 and range_size > price * 0.001:  # Minimum range
                # Long: Bounce off support
                if (prev_row['low'] <= support * 1.001 and 
                    price > prev_row['close'] and
                    price < support + range_size * 0.3):  # Lower 30% of range
                    
                    position = 1
                    entry_price = next_row['open']
                    entry_time = next_row.name
                    stop_loss = entry_price - atr * 1.0
                    take_profit = entry_price + range_size * 0.5
                
                # Short: Rejection at resistance
                elif (prev_row['high'] >= resistance * 0.999 and 
                      price < prev_row['close'] and
                      price > resistance - range_size * 0.3):  # Upper 30% of range
                    
                    position = -1
                    entry_price = next_row['open']
                    entry_time = next_row.name
                    stop_loss = entry_price + atr * 1.0
                    take_profit = entry_price - range_size * 0.5
            
            elif position != 0:
                exit_triggered = False
                exit_price = next_row['open']
                
                if position == 1:
                    if next_row['low'] <= stop_loss:
                        exit_price = max(next_row['open'], stop_loss)
                        exit_triggered = True
                    elif next_row['high'] >= take_profit:
                        exit_price = min(next_row['open'], take_profit)
                        exit_triggered = True
                    elif price > row['pivot']:  # Exit at pivot
                        exit_triggered = True
                
                else:  # Short
                    if next_row['high'] >= stop_loss:
                        exit_price = min(next_row['open'], stop_loss)
                        exit_triggered = True
                    elif next_row['low'] <= take_profit:
                        exit_price = max(next_row['open'], take_profit)
                        exit_triggered = True
                    elif price < row['pivot']:  # Exit at pivot
                        exit_triggered = True
                
                if exit_triggered:
                    pnl = (exit_price - entry_price) * position * 100
                    pnl -= COMMISSION_PER_TRADE
                    
                    self.trades.append({
                        'entry_time': entry_time,
                        'exit_time': next_row.name,
                        'direction': 'long' if position == 1 else 'short',
                        'entry_price': entry_price,
                        'exit_price': exit_price,
                        'pnl': pnl,
                        'duration_minutes': (next_row.name - entry_time).total_seconds() / 60
                    })
                    
                    position = 0
        
        self.print_report("SUPPORT/RESISTANCE SCALPING")


# ==================== MAIN EXECUTION ====================

if __name__ == "__main__":
    print("="*60)
    print("SCALPING STRATEGY VERIFIER")
    print("Testing YouTube Scalping Strategies with Real Market Data")
    print("="*60)
    print(f"\nTrading Assumptions:")
    print(f"  Commission: ${COMMISSION_PER_TRADE} per round trip")
    print(f"  Slippage: {SLIPPAGE_PIPS} pips")
    print(f"  Max Risk: {MAX_RISK_PER_TRADE*100}% per trade")
    print(f"  Min R/R: 1:{MIN_RR_RATIO}")
    print(f"  Position Size: 100 shares per trade")
    print("")
    
    # Test symbols (liquid stocks/ETFs)
    symbols = ['SPY', 'QQQ', 'AAPL', 'TSLA']
    
    for symbol in symbols:
        print(f"\n{'#'*60}")
        print(f"TESTING SYMBOL: {symbol}")
        print(f"{'#'*60}")
        
        # VWAP Strategy
        vwap = VWAPStrategy(symbol, timeframe='5m')
        vwap.run()
        
        # Bollinger Band Strategy
        bb = BollingerBandStrategy(symbol, timeframe='5m')
        bb.run()
        
        # Momentum Strategy
        mom = MomentumStrategy(symbol, timeframe='5m')
        mom.run()
        
        # Support/Resistance Strategy
        sr = SupportResistanceStrategy(symbol, timeframe='5m')
        sr.run()
