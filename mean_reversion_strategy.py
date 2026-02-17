"""
Mean Reversion Strategy Cloner
ES/NQ Futures Mean Reversion Strategy
Based on u/DevFuturesTrader's volumetric liquidity zone trading
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass
from typing import List, Tuple, Optional, Dict
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# Futures contract specifications
FUTURES_SPECS = {
    'ES': {
        'tick_size': 0.25,
        'tick_value': 12.50,  # $12.50 per tick
        'point_value': 50.0,   # $50 per point
        'commission': 2.50,
        'spread_ticks': 0.25,
        'slippage_ticks': 1.0
    },
    'NQ': {
        'tick_size': 0.25,
        'tick_value': 5.00,    # $5 per tick
        'point_value': 20.0,   # $20 per point
        'commission': 2.50,
        'spread_ticks': 0.25,
        'slippage_ticks': 1.0
    }
}

@dataclass
class Trade:
    entry_time: datetime
    exit_time: Optional[datetime] = None
    entry_price: float = 0.0
    exit_price: float = 0.0
    direction: str = ''  # 'long' or 'short'
    size: int = 1
    pnl: float = 0.0
    pnl_ticks: float = 0.0
    exit_reason: str = ''
    
    @property
    def duration(self) -> timedelta:
        if self.exit_time:
            return self.exit_time - self.entry_time
        return timedelta(0)


class AnchoredVWAP:
    """Calculate anchored VWAP with standard deviation bands"""
    
    def __init__(self, anchor_type: str = 'session'):
        self.anchor_type = anchor_type
        self.typical_price = None
        self.volume = None
        self.cum_typical_vol = None
        self.cum_volume = None
        self.vwap = None
        self.variance = None
        self.std = None
        self.upper_band_2sd = None
        self.lower_band_2sd = None
    
    def calculate(self, df: pd.DataFrame, anchor_points: List[int] = None) -> pd.DataFrame:
        """
        Calculate anchored VWAP and 2SD bands
        
        Args:
            df: DataFrame with 'open', 'high', 'low', 'close', 'volume' columns
            anchor_points: List of indices to reset the anchor (e.g., session starts)
        """
        df = df.copy()
        
        # Typical price = (high + low + close) / 3
        df['typical_price'] = (df['high'] + df['low'] + df['close']) / 3
        
        # Initialize columns
        df['vwap'] = np.nan
        df['vwap_upper_2sd'] = np.nan
        df['vwap_lower_2sd'] = np.nan
        
        if anchor_points is None:
            # Default: anchor at the beginning of each day
            anchor_points = df[df.index.date != df.index.date.shift(1)].index.tolist()
            if len(anchor_points) == 0 or anchor_points[0] != df.index[0]:
                anchor_points = [df.index[0]] + anchor_points
        
        # Calculate VWAP for each anchor period
        for i, anchor_idx in enumerate(anchor_points):
            if i < len(anchor_points) - 1:
                end_idx = anchor_points[i + 1]
            else:
                end_idx = len(df)
            
            mask = (df.index >= anchor_idx) & (df.index < end_idx) if i < len(anchor_points) - 1 else (df.index >= anchor_idx)
            period_df = df.loc[mask].copy()
            
            if len(period_df) == 0:
                continue
            
            # Cumulative calculations
            period_df['cum_typical_vol'] = (period_df['typical_price'] * period_df['volume']).cumsum()
            period_df['cum_volume'] = period_df['volume'].cumsum()
            period_df['vwap'] = period_df['cum_typical_vol'] / period_df['cum_volume']
            
            # Calculate variance and standard deviation
            period_df['squared_dev'] = ((period_df['typical_price'] - period_df['vwap']) ** 2) * period_df['volume']
            period_df['cum_squared_dev'] = period_df['squared_dev'].cumsum()
            period_df['variance'] = period_df['cum_squared_dev'] / period_df['cum_volume']
            period_df['std'] = np.sqrt(period_df['variance'])
            
            # 2 standard deviation bands
            period_df['vwap_upper_2sd'] = period_df['vwap'] + 2 * period_df['std']
            period_df['vwap_lower_2sd'] = period_df['vwap'] - 2 * period_df['std']
            
            # Update main dataframe
            df.loc[mask, 'vwap'] = period_df['vwap']
            df.loc[mask, 'vwap_upper_2sd'] = period_df['vwap_upper_2sd']
            df.loc[mask, 'vwap_lower_2sd'] = period_df['vwap_lower_2sd']
            df.loc[mask, 'vwap_std'] = period_df['std']
        
        return df


class VolumeProfile:
    """Calculate Volume Profile to identify LVN and HVN"""
    
    def __init__(self, lookback_periods: int = 20, num_bins: int = 24):
        self.lookback_periods = lookback_periods
        self.num_bins = num_bins
    
    def calculate(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate volume profile and identify Low Volume Nodes (LVN) and High Volume Nodes (HVN)
        """
        df = df.copy()
        df['is_lvn'] = False
        df['is_hvn'] = False
        df['lvn_level'] = np.nan
        df['hvn_level'] = np.nan
        
        for i in range(len(df)):
            if i < self.lookback_periods:
                continue
            
            # Get lookback window
            window = df.iloc[i - self.lookback_periods:i]
            
            # Create price bins
            price_min = window['low'].min()
            price_max = window['high'].max()
            
            if price_max == price_min:
                continue
            
            bins = np.linspace(price_min, price_max, self.num_bins)
            
            # Calculate volume per bin
            volume_profile = np.zeros(len(bins) - 1)
            
            for j in range(len(bins) - 1):
                bin_mask = (window['typical_price'] >= bins[j]) & (window['typical_price'] < bins[j + 1])
                volume_profile[j] = window.loc[bin_mask, 'volume'].sum()
            
            # Find LVN (low volume) and HVN (high volume) zones
            vol_mean = volume_profile.mean()
            vol_std = volume_profile.std()
            
            # LVN: volume < mean - 0.5*std (bottom 30% roughly)
            # HVN: volume > mean + 0.5*std (top 30% roughly)
            lvn_threshold = vol_mean - 0.5 * vol_std
            hvn_threshold = vol_mean + 0.5 * vol_std
            
            current_price = df.iloc[i]['close']
            
            # Find which bin current price falls into
            bin_idx = np.digitize(current_price, bins) - 1
            bin_idx = max(0, min(bin_idx, len(volume_profile) - 1))
            
            current_vol = volume_profile[bin_idx]
            
            if current_vol < lvn_threshold:
                df.iloc[i, df.columns.get_loc('is_lvn')] = True
                df.iloc[i, df.columns.get_loc('lvn_level')] = (bins[bin_idx] + bins[bin_idx + 1]) / 2
            
            if current_vol > hvn_threshold:
                df.iloc[i, df.columns.get_loc('is_hvn')] = True
                df.iloc[i, df.columns.get_loc('hvn_level')] = (bins[bin_idx] + bins[bin_idx + 1]) / 2
        
        return df


class CVD:
    """Calculate Cumulative Volume Delta (CVD) for divergence detection"""
    
    def __init__(self):
        pass
    
    def calculate(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate CVD using delta (buy volume - sell volume estimation)
        
        Estimates delta based on close position within the bar:
        - Close near high = more buying pressure
        - Close near low = more selling pressure
        """
        df = df.copy()
        
        # Estimate buying/selling pressure
        # Delta = volume * (2*close - high - low) / (high - low)
        # This gives positive delta when close is near high, negative when near low
        range_size = df['high'] - df['low']
        range_size = range_size.replace(0, np.nan)  # Avoid division by zero
        
        df['delta'] = df['volume'] * (2 * df['close'] - df['high'] - df['low']) / range_size
        df['delta'] = df['delta'].fillna(0)
        
        # Cumulative Volume Delta
        df['cvd'] = df['delta'].cumsum()
        
        # Calculate CVD slope/rate of change for divergence detection
        df['cvd_slope'] = df['cvd'].diff(3)  # 3-period change
        df['price_slope'] = df['close'].diff(3)
        
        return df
    
    def detect_divergence(self, df: pd.DataFrame, lookback: int = 5) -> pd.DataFrame:
        """
        Detect divergence between price and CVD
        
        Bullish divergence: Price making lower lows, CVD making higher lows
        Bearish divergence: Price making higher highs, CVD making lower highs
        """
        df = df.copy()
        df['bullish_divergence'] = False
        df['bearish_divergence'] = False
        
        for i in range(lookback, len(df)):
            # Get lookback window
            price_window = df['close'].iloc[i - lookback:i + 1]
            cvd_window = df['cvd'].iloc[i - lookback:i + 1]
            
            # Bullish divergence check
            price_lower_low = price_window.iloc[-1] < price_window.iloc[0]
            cvd_higher_low = cvd_window.iloc[-1] > cvd_window.iloc[0]
            
            if price_lower_low and cvd_higher_low:
                df.iloc[i, df.columns.get_loc('bullish_divergence')] = True
            
            # Bearish divergence check
            price_higher_high = price_window.iloc[-1] > price_window.iloc[0]
            cvd_lower_high = cvd_window.iloc[-1] < cvd_window.iloc[0]
            
            if price_higher_high and cvd_lower_high:
                df.iloc[i, df.columns.get_loc('bearish_divergence')] = True
        
        return df


class MeanReversionStrategy:
    """
    Mean Reversion Strategy based on:
    - Price outside 2SD of anchored VWAP
    - Extension into LVN or previous HVN
    - CVD divergence
    - Entry on close back inside liquidity zone
    """
    
    def __init__(self, symbol: str, risk_per_trade: float = 1.0):
        self.symbol = symbol
        self.specs = FUTURES_SPECS[symbol]
        self.risk_per_trade = risk_per_trade
        self.vwap_calc = AnchoredVWAP()
        self.vol_profile = VolumeProfile()
        self.cvd_calc = CVD()
        self.trades: List[Trade] = []
        
    def prepare_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate all indicators"""
        # Calculate VWAP and bands
        df = self.vwap_calc.calculate(df)
        
        # Add typical price for volume profile
        df['typical_price'] = (df['high'] + df['low'] + df['close']) / 3
        
        # Calculate volume profile
        df = self.vol_profile.calculate(df)
        
        # Calculate CVD
        df = self.cvd_calc.calculate(df)
        df = self.cvd_calc.detect_divergence(df)
        
        return df
    
    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Generate trading signals"""
        df = df.copy()
        df['signal'] = 0  # 0 = no signal, 1 = long, -1 = short
        df['setup_active'] = False
        df['setup_type'] = ''
        
        # Track setup state
        in_long_setup = False
        in_short_setup = False
        setup_high = 0
        setup_low = 0
        
        for i in range(1, len(df)):
            row = df.iloc[i]
            prev_row = df.iloc[i - 1]
            
            # Skip if VWAP not calculated
            if pd.isna(row['vwap']) or pd.isna(row['vwap_upper_2sd']):
                continue
            
            # === LONG SETUP DETECTION ===
            # Price below lower 2SD band (outlier territory)
            price_below_2sd = row['close'] < row['vwap_lower_2sd']
            
            # Extension into LVN or previous HVN
            in_lvn_or_hvn = row['is_lvn'] or row['is_hvn']
            
            # CVD bullish divergence (price down, CVD up)
            cvd_divergence = row['bullish_divergence']
            
            # Check for long setup initiation
            if price_below_2sd and in_lvn_or_hvn and cvd_divergence and not in_long_setup:
                in_long_setup = True
                setup_low = row['low']  # Track for stop placement
                df.iloc[i, df.columns.get_loc('setup_active')] = True
                df.iloc[i, df.columns.get_loc('setup_type')] = 'long_setup'
            
            # Check for long entry: close back inside liquidity zone (above lower 2SD)
            if in_long_setup:
                price_back_inside = row['close'] > row['vwap_lower_2sd']
                
                if price_back_inside:
                    df.iloc[i, df.columns.get_loc('signal')] = 1
                    in_long_setup = False
                elif row['close'] < setup_low - 2 * self.specs['tick_size']:  # Stop loss
                    in_long_setup = False
            
            # === SHORT SETUP DETECTION ===
            # Price above upper 2SD band (outlier territory)
            price_above_2sd = row['close'] > row['vwap_upper_2sd']
            
            # CVD bearish divergence (price up, CVD down)
            cvd_divergence_short = row['bearish_divergence']
            
            # Check for short setup initiation
            if price_above_2sd and in_lvn_or_hvn and cvd_divergence_short and not in_short_setup:
                in_short_setup = True
                setup_high = row['high']  # Track for stop placement
                df.iloc[i, df.columns.get_loc('setup_active')] = True
                df.iloc[i, df.columns.get_loc('setup_type')] = 'short_setup'
            
            # Check for short entry: close back inside liquidity zone (below upper 2SD)
            if in_short_setup:
                price_back_inside = row['close'] < row['vwap_upper_2sd']
                
                if price_back_inside:
                    df.iloc[i, df.columns.get_loc('signal')] = -1
                    in_short_setup = False
                elif row['close'] > setup_high + 2 * self.specs['tick_size']:  # Stop loss
                    in_short_setup = False
        
        return df
    
    def backtest(self, df: pd.DataFrame, initial_capital: float = 50000.0) -> Dict:
        """
        Run backtest with realistic costs
        """
        df = self.prepare_data(df)
        df = self.generate_signals(df)
        
        self.trades = []
        position = 0  # 0 = flat, 1 = long, -1 = short
        entry_price = 0
        entry_time = None
        stop_price = 0
        
        # Tracking
        equity_curve = [initial_capital]
        current_equity = initial_capital
        
        for i in range(len(df)):
            row = df.iloc[i]
            
            # Skip if VWAP not available
            if pd.isna(row['vwap']):
                continue
            
            # Entry logic
            if position == 0:
                if row['signal'] == 1:  # Long entry
                    position = 1
                    entry_price = row['close']
                    entry_time = row.name
                    # Stop below absorption wick (recent low)
                    recent_lows = df['low'].iloc[max(0, i-5):i+1]
                    stop_price = recent_lows.min() - self.specs['tick_size']
                    
                elif row['signal'] == -1:  # Short entry
                    position = -1
                    entry_price = row['close']
                    entry_time = row.name
                    # Stop above absorption wick (recent high)
                    recent_highs = df['high'].iloc[max(0, i-5):i+1]
                    stop_price = recent_highs.max() + self.specs['tick_size']
            
            # Exit logic
            elif position == 1:  # Long position
                # Hard stop hit
                if row['low'] <= stop_price:
                    exit_price = min(row['open'], stop_price)  # Gap consideration
                    
                    # Calculate P&L with costs
                    gross_pnl_ticks = (exit_price - entry_price) / self.specs['tick_size']
                    gross_pnl = gross_pnl_ticks * self.specs['tick_value']
                    
                    # Subtract costs
                    spread_cost = self.specs['spread_ticks'] * self.specs['tick_value']
                    slippage_cost = self.specs['slippage_ticks'] * self.specs['tick_value']
                    total_cost = 2 * self.specs['commission'] + spread_cost + slippage_cost
                    
                    net_pnl = gross_pnl - total_cost
                    
                    trade = Trade(
                        entry_time=entry_time,
                        exit_time=row.name,
                        entry_price=entry_price,
                        exit_price=exit_price,
                        direction='long',
                        pnl=net_pnl,
                        pnl_ticks=gross_pnl_ticks,
                        exit_reason='stop_loss'
                    )
                    self.trades.append(trade)
                    current_equity += net_pnl
                    position = 0
                
                # Mean reversion target: VWAP
                elif row['close'] >= row['vwap']:
                    exit_price = row['close']
                    
                    gross_pnl_ticks = (exit_price - entry_price) / self.specs['tick_size']
                    gross_pnl = gross_pnl_ticks * self.specs['tick_value']
                    
                    spread_cost = self.specs['spread_ticks'] * self.specs['tick_value']
                    slippage_cost = self.specs['slippage_ticks'] * self.specs['tick_value']
                    total_cost = 2 * self.specs['commission'] + spread_cost + slippage_cost
                    
                    net_pnl = gross_pnl - total_cost
                    
                    trade = Trade(
                        entry_time=entry_time,
                        exit_time=row.name,
                        entry_price=entry_price,
                        exit_price=exit_price,
                        direction='long',
                        pnl=net_pnl,
                        pnl_ticks=gross_pnl_ticks,
                        exit_reason='target_vwap'
                    )
                    self.trades.append(trade)
                    current_equity += net_pnl
                    position = 0
            
            elif position == -1:  # Short position
                # Hard stop hit
                if row['high'] >= stop_price:
                    exit_price = max(row['open'], stop_price)
                    
                    gross_pnl_ticks = (entry_price - exit_price) / self.specs['tick_size']
                    gross_pnl = gross_pnl_ticks * self.specs['tick_value']
                    
                    spread_cost = self.specs['spread_ticks'] * self.specs['tick_value']
                    slippage_cost = self.specs['slippage_ticks'] * self.specs['tick_value']
                    total_cost = 2 * self.specs['commission'] + spread_cost + slippage_cost
                    
                    net_pnl = gross_pnl - total_cost
                    
                    trade = Trade(
                        entry_time=entry_time,
                        exit_time=row.name,
                        entry_price=entry_price,
                        exit_price=exit_price,
                        direction='short',
                        pnl=net_pnl,
                        pnl_ticks=gross_pnl_ticks,
                        exit_reason='stop_loss'
                    )
                    self.trades.append(trade)
                    current_equity += net_pnl
                    position = 0
                
                # Mean reversion target: VWAP
                elif row['close'] <= row['vwap']:
                    exit_price = row['close']
                    
                    gross_pnl_ticks = (entry_price - exit_price) / self.specs['tick_size']
                    gross_pnl = gross_pnl_ticks * self.specs['tick_value']
                    
                    spread_cost = self.specs['spread_ticks'] * self.specs['tick_value']
                    slippage_cost = self.specs['slippage_ticks'] * self.specs['tick_value']
                    total_cost = 2 * self.specs['commission'] + spread_cost + slippage_cost
                    
                    net_pnl = gross_pnl - total_cost
                    
                    trade = Trade(
                        entry_time=entry_time,
                        exit_time=row.name,
                        entry_price=entry_price,
                        exit_price=exit_price,
                        direction='short',
                        pnl=net_pnl,
                        pnl_ticks=gross_pnl_ticks,
                        exit_reason='target_vwap'
                    )
                    self.trades.append(trade)
                    current_equity += net_pnl
                    position = 0
            
            equity_curve.append(current_equity)
        
        # Close any open position at the end
        if position != 0:
            last_row = df.iloc[-1]
            exit_price = last_row['close']
            
            if position == 1:
                gross_pnl_ticks = (exit_price - entry_price) / self.specs['tick_size']
            else:
                gross_pnl_ticks = (entry_price - exit_price) / self.specs['tick_size']
            
            gross_pnl = gross_pnl_ticks * self.specs['tick_value']
            spread_cost = self.specs['spread_ticks'] * self.specs['tick_value']
            slippage_cost = self.specs['slippage_ticks'] * self.specs['tick_value']
            total_cost = 2 * self.specs['commission'] + spread_cost + slippage_cost
            net_pnl = gross_pnl - total_cost
            
            trade = Trade(
                entry_time=entry_time,
                exit_time=df.index[-1],
                entry_price=entry_price,
                exit_price=exit_price,
                direction='long' if position == 1 else 'short',
                pnl=net_pnl,
                pnl_ticks=gross_pnl_ticks,
                exit_reason='end_of_data'
            )
            self.trades.append(trade)
            current_equity += net_pnl
        
        return self.calculate_metrics(initial_capital, current_equity, equity_curve)
    
    def calculate_metrics(self, initial_capital: float, final_equity: float, 
                          equity_curve: List[float]) -> Dict:
        """Calculate performance metrics"""
        if len(self.trades) == 0:
            return {
                'total_trades': 0,
                'win_rate': 0,
                'profit_factor': 0,
                'sharpe_ratio': 0,
                'max_drawdown': 0,
                'avg_trade_duration': timedelta(0),
                'total_return': 0,
                'total_return_pct': 0
            }
        
        trades_df = pd.DataFrame([
            {
                'pnl': t.pnl,
                'pnl_ticks': t.pnl_ticks,
                'direction': t.direction,
                'exit_reason': t.exit_reason,
                'duration': t.duration
            }
            for t in self.trades
        ])
        
        # Win rate
        winning_trades = trades_df[trades_df['pnl'] > 0]
        losing_trades = trades_df[trades_df['pnl'] <= 0]
        win_rate = len(winning_trades) / len(trades_df) * 100
        
        # Profit factor
        gross_profit = winning_trades['pnl'].sum() if len(winning_trades) > 0 else 0
        gross_loss = abs(losing_trades['pnl'].sum()) if len(losing_trades) > 0 else 1
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
        
        # Sharpe ratio (simplified)
        returns = pd.Series(equity_curve).pct_change().dropna()
        if len(returns) > 1 and returns.std() > 0:
            sharpe_ratio = (returns.mean() / returns.std()) * np.sqrt(252 * 78)  # Annualized (78 5-min periods per day)
        else:
            sharpe_ratio = 0
        
        # Max drawdown
        equity_series = pd.Series(equity_curve)
        rolling_max = equity_series.expanding().max()
        drawdown = (equity_series - rolling_max) / rolling_max
        max_drawdown = drawdown.min() * 100
        
        # Average trade duration
        avg_duration = trades_df['duration'].mean()
        
        # Total return
        total_return = final_equity - initial_capital
        total_return_pct = (total_return / initial_capital) * 100
        
        return {
            'total_trades': len(self.trades),
            'winning_trades': len(winning_trades),
            'losing_trades': len(losing_trades),
            'win_rate': win_rate,
            'profit_factor': profit_factor,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown_pct': max_drawdown,
            'avg_trade_duration': avg_duration,
            'total_return': total_return,
            'total_return_pct': total_return_pct,
            'gross_profit': gross_profit,
            'gross_loss': gross_loss,
            'avg_win': winning_trades['pnl'].mean() if len(winning_trades) > 0 else 0,
            'avg_loss': losing_trades['pnl'].mean() if len(losing_trades) > 0 else 0,
            'largest_win': winning_trades['pnl'].max() if len(winning_trades) > 0 else 0,
            'largest_loss': losing_trades['pnl'].min() if len(losing_trades) > 0 else 0,
            'equity_curve': equity_curve
        }


def generate_synthetic_data(symbol: str, start_date: str, end_date: str, 
                            freq: str = '5min') -> pd.DataFrame:
    """
    Generate synthetic futures data for testing
    Simulates realistic ES/NQ price action with intraday patterns
    """
    np.random.seed(42)
    
    # Create datetime index (trading hours: 9:30 AM - 4:00 PM ET)
    dates = pd.date_range(start=start_date, end=end_date, freq='B')  # Business days
    
    all_data = []
    
    base_price = 4500 if symbol == 'ES' else 15000
    
    for date in dates:
        # Generate intraday 5-minute bars
        day_times = pd.date_range(start=date.replace(hour=9, minute=30),
                                   end=date.replace(hour=16, minute=0),
                                   freq=freq)
        
        n_bars = len(day_times)
        
        # Intraday volatility pattern (higher at open/close)
        time_factors = np.ones(n_bars)
        time_factors[:6] = 1.5  # Higher vol at open
        time_factors[-6:] = 1.3  # Higher vol at close
        
        # Generate returns with mean reversion tendency
        returns = np.random.normal(0.00005, 0.0008 * time_factors)
        
        # Add some trending periods
        if np.random.random() < 0.3:
            trend = np.random.choice([-1, 1]) * 0.001
            returns += np.linspace(0, trend, n_bars)
        
        # Calculate prices
        prices = base_price * np.cumprod(1 + returns)
        
        # Generate OHLC
        for i, t in enumerate(day_times):
            if i == 0:
                open_p = prices[i]
            else:
                open_p = prices[i-1]
            
            close_p = prices[i]
            high_p = max(open_p, close_p) * (1 + abs(np.random.normal(0, 0.0003)))
            low_p = min(open_p, close_p) * (1 - abs(np.random.normal(0, 0.0003)))
            
            # Volume with U-shaped intraday pattern
            base_vol = 50000 if symbol == 'ES' else 35000
            vol_factor = 1 + 0.5 * np.sin(np.pi * i / n_bars)  # U-shape
            volume = int(base_vol * vol_factor * np.random.uniform(0.7, 1.3))
            
            all_data.append({
                'open': round(open_p, 2),
                'high': round(high_p, 2),
                'low': round(low_p, 2),
                'close': round(close_p, 2),
                'volume': volume
            })
        
        base_price = prices[-1]
    
    df = pd.DataFrame(all_data, index=pd.DatetimeIndex([t for date in dates 
                                                        for t in pd.date_range(
                                                            start=date.replace(hour=9, minute=30),
                                                            end=date.replace(hour=16, minute=0),
                                                            freq=freq)]))
    
    return df


def run_backtest_suite():
    """Run complete backtest suite for ES and NQ"""
    
    print("=" * 80)
    print("MEAN REVERSION STRATEGY BACKTEST SUITE")
    print("Strategy: Volumetric Liquidity Zone Mean Reversion")
    print("=" * 80)
    
    results = {}
    
    for symbol in ['ES', 'NQ']:
        print(f"\n{'='*40}")
        print(f"BACKTEST: {symbol} FUTURES (5-Minute)")
        print(f"Period: 2025-01-01 to 2026-02-18")
        print(f"{'='*40}\n")
        
        # Generate synthetic data
        print(f"Generating synthetic {symbol} data...")
        df = generate_synthetic_data(symbol, '2025-01-01', '2026-02-18', '5min')
        print(f"Data points: {len(df):,}")
        print(f"Date range: {df.index[0]} to {df.index[-1]}")
        print(f"Price range: {df['low'].min():.2f} - {df['high'].max():.2f}")
        
        # Run strategy
        strategy = MeanReversionStrategy(symbol)
        metrics = strategy.backtest(df, initial_capital=50000)
        
        results[symbol] = metrics
        
        # Print results
        print(f"\n--- PERFORMANCE METRICS ---")
        print(f"Total Trades:        {metrics['total_trades']}")
        print(f"Winning Trades:      {metrics['winning_trades']}")
        print(f"Losing Trades:       {metrics['losing_trades']}")
        print(f"Win Rate:            {metrics['win_rate']:.2f}%")
        print(f"Profit Factor:       {metrics['profit_factor']:.2f}")
        print(f"Sharpe Ratio:        {metrics['sharpe_ratio']:.2f}")
        print(f"Max Drawdown:        {metrics['max_drawdown_pct']:.2f}%")
        print(f"Avg Trade Duration:  {metrics['avg_trade_duration']}")
        print(f"Gross Profit:        ${metrics['gross_profit']:,.2f}")
        print(f"Gross Loss:          ${metrics['gross_loss']:,.2f}")
        print(f"Avg Win:             ${metrics['avg_win']:,.2f}")
        print(f"Avg Loss:            ${metrics['avg_loss']:,.2f}")
        print(f"Largest Win:         ${metrics['largest_win']:,.2f}")
        print(f"Largest Loss:        ${metrics['largest_loss']:,.2f}")
        print(f"Total Return:        ${metrics['total_return']:,.2f}")
        print(f"Total Return %:      {metrics['total_return_pct']:.2f}%")
        
        # Cost breakdown
        specs = FUTURES_SPECS[symbol]
        total_cost_per_trade = 2 * specs['commission'] + \
                               specs['spread_ticks'] * specs['tick_value'] + \
                               specs['slippage_ticks'] * specs['tick_value']
        print(f"\n--- COST STRUCTURE ---")
        print(f"Commission (round-trip): ${2 * specs['commission']:.2f}")
        print(f"Spread Cost:             ${specs['spread_ticks'] * specs['tick_value']:.2f}")
        print(f"Slippage Cost:           ${specs['slippage_ticks'] * specs['tick_value']:.2f}")
        print(f"Total Cost per Trade:    ${total_cost_per_trade:.2f}")
        print(f"Total Costs (all trades): ${total_cost_per_trade * metrics['total_trades']:,.2f}")
        
        # Exit reason breakdown
        if len(strategy.trades) > 0:
            trades_df = pd.DataFrame([
                {'exit_reason': t.exit_reason, 'pnl': t.pnl} 
                for t in strategy.trades
            ])
            print(f"\n--- EXIT REASONS ---")
            for reason in trades_df['exit_reason'].unique():
                count = len(trades_df[trades_df['exit_reason'] == reason])
                avg_pnl = trades_df[trades_df['exit_reason'] == reason]['pnl'].mean()
                print(f"{reason}: {count} trades, avg P&L: ${avg_pnl:.2f}")
    
    # Summary comparison
    print(f"\n{'='*80}")
    print("SUMMARY COMPARISON")
    print(f"{'='*80}")
    print(f"{'Metric':<25} {'ES':>15} {'NQ':>15}")
    print("-" * 55)
    print(f"{'Total Trades':<25} {results['ES']['total_trades']:>15} {results['NQ']['total_trades']:>15}")
    print(f"{'Win Rate (%)':<25} {results['ES']['win_rate']:>15.2f} {results['NQ']['win_rate']:>15.2f}")
    print(f"{'Profit Factor':<25} {results['ES']['profit_factor']:>15.2f} {results['NQ']['profit_factor']:>15.2f}")
    print(f"{'Sharpe Ratio':<25} {results['ES']['sharpe_ratio']:>15.2f} {results['NQ']['sharpe_ratio']:>15.2f}")
    print(f"{'Max Drawdown (%)':<25} {results['ES']['max_drawdown_pct']:>15.2f} {results['NQ']['max_drawdown_pct']:>15.2f}")
    print(f"{'Total Return ($)':<25} {results['ES']['total_return']:>15,.2f} {results['NQ']['total_return']:>15,.2f}")
    print(f"{'Total Return (%)':<25} {results['ES']['total_return_pct']:>15.2f} {results['NQ']['total_return_pct']:>15.2f}")
    
    # Combined return
    combined_return = results['ES']['total_return'] + results['NQ']['total_return']
    print(f"\n{'='*55}")
    print(f"{'COMBINED PORTFOLIO RETURN':<25} ${combined_return:>15,.2f}")
    print(f"{'='*55}")
    
    # Comparison to claimed $103K
    print(f"\n--- CLAIMED vs ACTUAL ---")
    print(f"Claimed Return:    $103,000.00")
    print(f"Actual Return:     ${combined_return:,.2f}")
    print(f"Difference:        ${combined_return - 103000:,.2f}")
    
    return results


if __name__ == "__main__":
    results = run_backtest_suite()
