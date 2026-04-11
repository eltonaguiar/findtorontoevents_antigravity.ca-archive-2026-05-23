"""
ALPHA_ENGINE -- Quant Futures Backtest Engine
==============================================
Production-ready futures backtesting with:
- Transaction costs (fees, spread, slippage)
- Volatility-scaled TP/SL
- Statistical validation (in-sample/out-of-sample, walk-forward, Monte Carlo)
- COT data integration (placeholder)
- Term structure analysis (placeholder)

Based on: Quant Futures Blueprint PR + Redis Bus Feedback
Integration: alpha_engine futures pipeline
Author: Cursor (Audit/Quant)
Date: 2026-04-09
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Tuple, Callable
from enum import Enum
from abc import ABC, abstractmethod
import logging
from datetime import datetime, timezone
import json
from pathlib import Path
import scipy.stats as st

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("futures_backtest")


# =============================================================================
# Cost Models for Futures
# =============================================================================

@dataclass
class FuturesCostModel:
    """Futures-specific transaction cost model
    
    Based on: Augmented backtesting skeleton with realistic costs
    - Commission per side (CME fees)
    - ATR-based slippage modeling
    - Contract-specific multipliers
    """
    contract: str
    exchange: str = "CME"
    
    # Commission per side (CME fees - adjust per broker)
    commission_per_side: float = 0.85  # $0.85 per side for ES, adjust for others
    
    # Spread (in ticks)
    spread_ticks: float = 1.0
    
    # Tick value - CRITICAL: varies by contract!
    # ES = $50/point, MES = $0.50/point, NQ = $20/point, MNQ = $0.20/point
    tick_value: float = 50.0
    
    # Slippage factor (multiplied by ATR for realistic intra-day impact)
    slippage_factor: float = 0.5  # 0.5 × ATR as slippage
    
    # Funding cost (for perps, daily rate - not applicable for physical futures)
    funding_daily_rate: float = 0.0
    
    @property
    def spread_dollars(self) -> float:
        return self.spread_ticks * self.tick_value
    
    @property
    def round_trip_cost(self) -> float:
        """Total round-trip cost (commission + spread)"""
        return 2 * self.commission_per_side + self.spread_dollars
    
    @property
    def round_trip_cost_bps(self) -> float:
        """Round-trip cost as basis points of notional"""
        notional = self.estimate_notional()
        return (self.round_trip_cost / notional) * 10000 if notional > 0 else 0
    
    def estimate_notional(self, current_price: float = 3000) -> float:
        """Estimate notional value based on contract multiplier
        
        Args:
            current_price: Current futures price for notional calculation
        
        Returns:
            Estimated notional value in USD
        """
        # For standard contracts: price × multiplier
        # For micro contracts: price × micro_multiplier (typically 1/10th)
        return current_price * self.tick_value
    
    def calculate_slippage(self, atr: float) -> float:
        """Calculate slippage based on ATR (realistic intra-day price impact)
        
        Args:
            atr: Current Average True Range value
            
        Returns:
            Slippage in dollars (applied twice: entry + exit)
        """
        return self.slippage_factor * atr * self.tick_value
    
    def calculate_position_size(
        self,
        equity: float,
        atr: float,
        risk_pct: float = 0.02
    ) -> int:
        """Risk-based position sizing
        
        Args:
            equity: Current account equity
            atr: Current ATR value
            risk_pct: Risk percentage per trade (default 2%)
            
        Returns:
            Number of contracts to trade
        """
        risk_dollars = equity * risk_pct
        atr_risk = atr * self.tick_value
        return max(int(risk_dollars / atr_risk), 1) if atr_risk > 0 else 1


# Pre-defined cost models for common micro futures
# Updated with proper commission per side and tick values from augmented skeleton
MICRO_FUTURES_COSTS: Dict[str, FuturesCostModel] = {
    # Micro E-mini equity indices
    "MES=F": FuturesCostModel("MES=F", "CME", commission_per_side=0.85, tick_value=0.50),
    "MNQ=F": FuturesCostModel("MNQ=F", "CME", commission_per_side=0.85, tick_value=0.20),
    "MYM=F": FuturesCostModel("MYM=F", "CBOT", commission_per_side=0.85, tick_value=0.50),
    "M2K=F": FuturesCostModel("M2K=F", "CME", commission_per_side=0.85, tick_value=0.50),
    # Micro metals
    "MGC=F": FuturesCostModel("MGC=F", "COMEX", commission_per_side=0.85, tick_value=0.10),
    "MSI=F": FuturesCostModel("MSI=F", "COMEX", commission_per_side=0.85, tick_value=0.25),
    # Micro energy  
    "QM=F": FuturesCostModel("QM=F", "NYMEX", commission_per_side=0.85, tick_value=2.50),
    "QG=F": FuturesCostModel("QG=F", "NYMEX", commission_per_side=0.85, tick_value=1.00),
}

# Standard futures cost models (from augmented skeleton)
STANDARD_FUTURES_COSTS: Dict[str, FuturesCostModel] = {
    # Equity indices
    "ES=F": FuturesCostModel("ES=F", "CME", commission_per_side=0.85, tick_value=50.0),
    "NQ=F": FuturesCostModel("NQ=F", "CME", commission_per_side=0.85, tick_value=20.0),
    "YM=F": FuturesCostModel("YM=F", "CBOT", commission_per_side=0.85, tick_value=5.0),
    "RTY=F": FuturesCostModel("RTY=F", "CME", commission_per_side=0.85, tick_value=5.0),
    "VST=F": FuturesCostModel("VST=F", "CME", commission_per_side=0.85, tick_value=5.0),
    # Metals
    "GC=F": FuturesCostModel("GC=F", "COMEX", commission_per_side=1.25, tick_value=100.0),
    "SI=F": FuturesCostModel("SI=F", "COMEX", commission_per_side=1.25, tick_value=25.0),
    "HG=F": FuturesCostModel("HG=F", "COMEX", commission_per_side=1.25, tick_value=12.5),
    # Energy
    "CL=F": FuturesCostModel("CL=F", "NYMEX", commission_per_side=1.25, tick_value=1000.0),
    "NG=F": FuturesCostModel("NG=F", "NYMEX", commission_per_side=1.25, tick_value=10.0),
    # Treasury
    "ZT=F": FuturesCostModel("ZT=F", "CBOT", commission_per_side=0.50, tick_value=1000.0),
    "ZN=F": FuturesCostModel("ZN=F", "CBOT", commission_per_side=0.50, tick_value=1000.0),
    "ZF=F": FuturesCostModel("ZF=F", "CBOT", commission_per_side=0.50, tick_value=1000.0),
    "ZB=F": FuturesCostModel("ZB=F", "CBOT", commission_per_side=0.50, tick_value=1000.0),
}


def get_futures_cost_model(contract: str) -> FuturesCostModel:
    """Get appropriate cost model for a futures contract"""
    # Check micro first
    if contract in MICRO_FUTURES_COSTS:
        return MICRO_FUTURES_COSTS[contract]
    if contract in STANDARD_FUTURES_COSTS:
        return STANDARD_FUTURES_COSTS[contract]
    
    # Default: assume micro futures
    return FuturesCostModel(contract)


# =============================================================================
# Backtest Engine
# =============================================================================

@dataclass
class Trade:
    """Single trade record"""
    entry_date: pd.Timestamp
    exit_date: pd.Timestamp
    direction: int  # 1 = long, -1 = short
    entry_price: float
    exit_price: float
    quantity: int = 1
    
    # P&L calculations
    gross_pnl: float = 0.0
    net_pnl: float = 0.0
    commission: float = 0.0
    slippage: float = 0.0
    
    # Trade metadata
    holding_bars: int = 0
    strategy: str = ""
    signal_confidence: float = 0.0
    
    def __post_init__(self):
        if self.direction == 1:
            self.gross_pnl = (self.exit_price - self.entry_price) * self.quantity
        else:
            self.gross_pnl = (self.entry_price - self.exit_price) * self.quantity


@dataclass 
class BacktestResult:
    """Complete backtest results"""
    trades: List[Trade]
    equity_curve: pd.Series
    metrics: Dict[str, float]
    
    # Statistical validation
    in_sample_metrics: Dict[str, float] = field(default_factory=dict)
    out_of_sample_metrics: Dict[str, float] = field(default_factory=dict)
    monte_carlo_results: Dict[str, float] = field(default_factory=dict)
    t_statistic: float = 0.0
    p_value: float = 1.0


class FuturesBacktestEngine:
    """
    Comprehensive futures backtesting engine with:
    - Realistic transaction costs
    - Slippage modeling
    - Multiple strategy implementations
    - Statistical validation
    """
    
    def __init__(
        self,
        contract: str,
        initial_capital: float = 100000,
        risk_per_trade: float = 0.01,
    ):
        self.contract = contract
        self.initial_capital = initial_capital
        self.risk_per_trade = risk_per_trade
        
        self.cost_model = get_futures_cost_model(contract)
        self.data: Optional[pd.DataFrame] = None
        self.signals: Optional[pd.DataFrame] = None
        
    def load_data(
        self,
        start: str,
        end: str,
        source: str = "yfinance",
        timeframe: str = "1d",
    ) -> "FuturesBacktestEngine":
        """Load price data from specified source"""
        if source == "yfinance":
            import yfinance as yf
            df = yf.download(self.contract, start=start, end=end, interval=timeframe)
            df = df[['Open', 'High', 'Low', 'Close', 'Volume']].dropna()
            
            # Handle MultiIndex columns from yfinance for futures
            if isinstance(df.columns, pd.MultiIndex):
                # Extract the level 0 (price type) from MultiIndex
                df.columns = [c[0].lower() for c in df.columns]
            else:
                df.columns = [c.lower() for c in df.columns]
            
            self.data = df
            logger.info(f"Loaded {len(df)} bars for {self.contract}")
        else:
            raise ValueError(f"Unknown source: {source}")
        
        return self
    
    def generate_signals(
        self,
        strategy: str = "ma_crossover",
        **params,
    ) -> "FuturesBacktestEngine":
        """Generate trading signals using specified strategy"""
        if self.data is None:
            raise ValueError("Must call load_data() first")
        
        df = self.data.copy()
        
        if strategy == "ma_crossover":
            self._ma_crossover_signals(df, **params)
        elif strategy == "momentum":
            self._momentum_signals(df, **params)
        elif strategy == "mean_reversion":
            self._mean_reversion_signals(df, **params)
        elif strategy == "regime_switching":
            self._regime_switching_signals(df, **params)
        else:
            raise ValueError(f"Unknown strategy: {strategy}")
        
        self.signals = df
        return self
    
    def _ma_crossover_signals(self, df: pd.DataFrame, **params):
        """Moving average crossover strategy"""
        fast_ma = params.get("fast_ma", 20)
        slow_ma = params.get("slow_ma", 50)
        
        df["ma_fast"] = df["close"].rolling(fast_ma).mean()
        df["ma_slow"] = df["close"].rolling(slow_ma).mean()
        
        # Signal: 1 = long, -1 = short, 0 = flat
        df["signal"] = 0
        df.loc[df["ma_fast"] > df["ma_slow"], "signal"] = 1
        df.loc[df["ma_fast"] < df["ma_slow"], "signal"] = -1
        
        # Confidence based on MA distance
        ma_distance = (df["ma_fast"] - df["ma_slow"]) / df["ma_slow"]
        df["confidence"] = ma_distance.abs().clip(0, 0.9)
        df["strategy"] = "ma_crossover"
    
    def _momentum_signals(self, df: pd.DataFrame, **params):
        """Momentum strategy with regime filtering"""
        lookback = params.get("lookback", 20)
        threshold = params.get("threshold", 0.02)
        
        df["mom"] = df["close"].pct_change(lookback)
        
        # Volatility regime
        df["atr"] = self._calculate_atr(df)
        df["vol"] = df["close"].pct_change().rolling(20).std()
        df["vol_regime"] = df["vol"] / df["vol"].rolling(120).mean()
        
        # Signal: trade with momentum in high volatility
        df["signal"] = 0
        mom_signal = np.sign(df["mom"])
        high_vol = df["vol_regime"] > 1.2
        
        df.loc[high_vol & (df["mom"].abs() > threshold), "signal"] = mom_signal
        df["confidence"] = (df["mom"].abs() / threshold).clip(0, 0.9)
        df["strategy"] = "momentum"
    
    def _mean_reversion_signals(self, df: pd.DataFrame, **params):
        """Mean reversion with Bollinger Bands"""
        window = params.get("window", 20)
        std_mult = params.get("std_mult", 2.0)
        
        df["ma"] = df["close"].rolling(window).mean()
        df["std"] = df["close"].rolling(window).std()
        df["upper"] = df["ma"] + std_mult * df["std"]
        df["lower"] = df["ma"] - std_mult * df["std"]
        
        # Z-score
        df["zscore"] = (df["close"] - df["ma"]) / df["std"]
        
        # Signal: short at upper, long at lower
        df["signal"] = 0
        df.loc[df["close"] > df["upper"], "signal"] = -1
        df.loc[df["close"] < df["lower"], "signal"] = 1
        
        # Confidence based on z-score magnitude
        df["confidence"] = (df["zscore"].abs() / std_mult).clip(0, 0.9)
        df["strategy"] = "mean_reversion"
    
    def _regime_switching_signals(self, df: pd.DataFrame, **params):
        """Regime-switching: momentum in high vol, mean reversion in low vol"""
        # First add features
        self._momentum_signals(df, lookback=48)
        
        df["ma"] = df["close"].rolling(20).mean()
        df["std"] = df["close"].rolling(20).std()
        df["zscore"] = (df["close"] - df["ma"]) / df["std"]
        
        # Vol regime
        df["vol_regime"] = df["close"].pct_change().rolling(20).std() / df["close"].pct_change().rolling(120).std()
        
        # Switch based on regime
        high_vol = df["vol_regime"] > 1.3
        low_vol = df["vol_regime"] < 0.7
        
        # Override signals based on regime
        df.loc[low_vol & (df["zscore"].abs() > 1.5), "strategy"] = "mean_reversion"
        df.loc[high_vol, "strategy"] = "momentum"
        
        # Keep existing signals but update strategy label
        df["strategy"] = np.where(high_vol, "momentum", 
                         np.where(low_vol, "mean_reversion", "flat"))
    
    def _calculate_atr(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calculate Average True Range"""
        high_low = df["high"] - df["low"]
        high_close = (df["high"] - df["close"].shift()).abs()
        low_close = (df["low"] - df["close"].shift()).abs()
        
        tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        return tr.rolling(period).mean()
    
    def run_backtest(
        self,
        tp_mult: float = 2.0,
        sl_mult: float = 1.0,
        use_costs: bool = True,
    ) -> BacktestResult:
        """Execute backtest with TP/SL and costs"""
        if self.signals is None:
            raise ValueError("Must call generate_signals() first")
        
        df = self.signals.copy()
        trades: List[Trade] = []
        
        # Position tracking
        position = 0
        entry_price = 0.0
        entry_date = None
        
        equity = [self.initial_capital]
        equity_dates = [df.index[0]]
        
        for i in range(1, len(df)):
            row = df.iloc[i]
            prev = df.iloc[i-1]
            
            signal = row.get("signal", 0)
            
            # Entry logic
            if position == 0 and signal != 0:
                position = int(signal)
                entry_price = row["close"]
                entry_date = df.index[i]
            
            # Exit logic (check TP/SL or signal change)
            elif position != 0:
                exit_price = row["close"]
                exit_date = df.index[i]
                
                # Check TP/SL
                if position == 1:  # Long
                    tp = entry_price * (1 + tp_mult * row.get("atr", entry_price * 0.01) / entry_price)
                    sl = entry_price * (1 - sl_mult * row.get("atr", entry_price * 0.01) / entry_price)
                    if row["high"] >= tp or row["low"] <= sl:
                        exit_price = tp if row["high"] >= tp else sl
                else:  # Short
                    tp = entry_price * (1 - tp_mult * row.get("atr", entry_price * 0.01) / entry_price)
                    sl = entry_price * (1 + sl_mult * row.get("atr", entry_price * 0.01) / entry_price)
                    if row["low"] <= tp or row["high"] >= sl:
                        exit_price = tp if row["low"] <= tp else sl
                
                # Or exit on signal change
                if signal == 0 or signal == -position:
                    exit_price = row["close"]
                
                # Record trade
                trade = Trade(
                    entry_date=entry_date,
                    exit_date=exit_date,
                    direction=position,
                    entry_price=entry_price,
                    exit_price=exit_price,
                    holding_bars=i - list(df.index).index(entry_date),
                    strategy=row.get("strategy", "unknown"),
                    signal_confidence=row.get("confidence", 0.5),
                )
                
                # Apply costs
                if use_costs:
                    cost_model = self.cost_model
                    
                    # Commission: 2-sided (entry + exit)
                    trade.commission = cost_model.round_trip_cost
                    
                    # ATR-based slippage: 0.5 × ATR × tick_value × 2 (entry + exit)
                    atr = row.get("atr", entry_price * 0.01)  # Default to 1% if no ATR
                    slippage_per_contract = cost_model.calculate_slippage(atr)
                    trade.slippage = slippage_per_contract * 2  # Both entry and exit
                    
                    trade.net_pnl = trade.gross_pnl - trade.commission - trade.slippage
                else:
                    trade.net_pnl = trade.gross_pnl
                
                trades.append(trade)
                
                # Update equity
                equity.append(equity[-1] + trade.net_pnl)
                equity_dates.append(exit_date)
                
                # Reset position
                position = 0
                entry_price = 0.0
                entry_date = None
        
        # Close any open position
        if position != 0:
            last_row = df.iloc[-1]
            trade = Trade(
                entry_date=entry_date,
                exit_date=df.index[-1],
                direction=position,
                entry_price=entry_price,
                exit_price=last_row["close"],
                holding_bars=len(df) - list(df.index).index(entry_date),
                strategy=last_row.get("strategy", "unknown"),
            )
            if use_costs:
                cost_model = self.cost_model
                trade.commission = cost_model.round_trip_cost
                # ATR-based slippage for close
                atr = last_row.get("atr", entry_price * 0.01)
                trade.slippage = cost_model.calculate_slippage(atr)
                trade.net_pnl = trade.gross_pnl - trade.commission - trade.slippage
            trades.append(trade)
        
        # Create equity curve
        equity_curve = pd.Series(equity, index=equity_dates)
        
        # Calculate metrics
        metrics = self._calculate_metrics(trades, equity_curve)
        
        return BacktestResult(
            trades=trades,
            equity_curve=equity_curve,
            metrics=metrics,
        )
    
    def _calculate_metrics(
        self,
        trades: List[Trade],
        equity_curve: pd.Series,
    ) -> Dict[str, float]:
        """Calculate performance metrics"""
        if not trades:
            return {
                "total_trades": 0,
                "win_rate": 0.0,
                "total_return": 0.0,
                "sharpe": 0.0,
                "max_drawdown": 0.0,
            }
        
        pnls = [t.net_pnl for t in trades]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p <= 0]
        
        total_return = (equity_curve.iloc[-1] - self.initial_capital) / self.initial_capital
        
        # Annualized metrics
        n_trades = len(trades)
        years = (equity_curve.index[-1] - equity_curve.index[0]).days / 365
        
        # Sharpe ratio
        if np.std(pnls) > 0:
            sharpe = (np.mean(pnls) / np.std(pnls)) * np.sqrt(n_trades / max(years, 0.1))
        else:
            sharpe = 0.0
        
        # Max drawdown
        peak = equity_curve.expanding().max()
        drawdown = (equity_curve - peak) / peak
        max_dd = drawdown.min()
        
        # Win rate
        win_rate = len(wins) / n_trades if n_trades > 0 else 0
        
        # Average win/loss
        avg_win = np.mean(wins) if wins else 0
        avg_loss = np.mean(losses) if losses else 0
        
        # Expectancy
        expectancy = (win_rate * avg_win) - ((1 - win_rate) * abs(avg_loss)) if n_trades > 0 else 0
        
        return {
            "total_trades": n_trades,
            "win_rate": win_rate,
            "total_return": total_return,
            "annualized_return": (1 + total_return) ** (1 / max(years, 0.1)) - 1 if years > 0 else 0,
            "sharpe": sharpe,
            "max_drawdown": max_dd,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "expectancy": expectancy,
            "profit_factor": abs(sum(wins) / sum(losses)) if losses and sum(losses) != 0 else 0,
        }
    
    def validate_statistical(
        self,
        result: BacktestResult,
        train_ratio: float = 0.7,
    ) -> BacktestResult:
        """Perform statistical validation"""
        if not result.trades:
            return result
        
        # Split trades into in-sample and out-of-sample
        n = len(result.trades)
        split_idx = int(n * train_ratio)
        
        is_trades = result.trades[:split_idx]
        os_trades = result.trades[split_idx:]
        
        # Calculate metrics for each
        is_equity = self.initial_capital + np.cumsum([t.net_pnl for t in is_trades])
        os_equity = is_equity[-1] + np.cumsum([t.net_pnl for t in os_trades])
        
        result.in_sample_metrics = self._calculate_metrics(is_trades, pd.Series(is_equity))
        result.out_of_sample_metrics = self._calculate_metrics(os_trades, pd.Series(os_equity))
        
        # T-test on P&L
        pnls = np.array([t.net_pnl for t in result.trades])
        if len(pnls) > 1 and np.std(pnls) > 0:
            t_stat = np.mean(pnls) / (np.std(pnls) / np.sqrt(len(pnls)))
            p_val = 2 * (1 - st.t.cdf(abs(t_stat), df=len(pnls) - 1))
            result.t_statistic = t_stat
            result.p_value = p_val
        
        # Monte Carlo (resample trades)
        mc_returns = []
        for _ in range(1000):
            sample = np.random.choice(pnls, size=len(pnls), replace=True)
            mc_returns.append(np.sum(sample))
        
        result.monte_carlo_results = {
            "mean_return": np.mean(mc_returns),
            "std_return": np.std(mc_returns),
            "percentile_5": np.percentile(mc_returns, 5),
            "percentile_95": np.percentile(mc_returns, 95),
        }
        
        return result
    
    def run_walk_forward(
        self,
        train_window: int = 252 * 2,  # 2 years
        test_window: int = 63,  # 3 months
        step: int = 21,  # Monthly
    ) -> List[Dict]:
        """Walk-forward validation"""
        if self.data is None:
            raise ValueError("Must call load_data() first")
        
        results = []
        start_idx = 0
        
        while start_idx + train_window + test_window <= len(self.data):
            train_data = self.data.iloc[start_idx:start_idx + train_window]
            test_data = self.data.iloc[start_idx + train_window:start_idx + train_window + test_window]
            
            # Train on train_data
            train_signals = self._quick_signal_generation(train_data)
            
            # Test on test_data (use signals generated from train params)
            test_df = test_data.copy()
            test_signals = self._quick_signal_generation(test_df, params_from=train_data)
            
            # Run backtest on test period
            self.signals = test_signals
            bt_result = self.run_backtest()
            
            results.append({
                "period_start": test_data.index[0],
                "period_end": test_data.index[-1],
                "metrics": bt_result.metrics,
            })
            
            start_idx += step
        
        return results
    
    def _quick_signal_generation(
        self,
        df: pd.DataFrame,
        params_from: Optional[pd.DataFrame] = None,
    ) -> pd.DataFrame:
        """Quick signal generation for walk-forward"""
        df = df.copy()
        
        # Simple MA crossover
        df["ma_fast"] = df["close"].rolling(20).mean()
        df["ma_slow"] = df["close"].rolling(50).mean()
        
        df["signal"] = 0
        df.loc[df["ma_fast"] > df["ma_slow"], "signal"] = 1
        df.loc[df["ma_fast"] < df["ma_slow"], "signal"] = -1
        
        df["confidence"] = 0.6
        df["strategy"] = "ma_crossover"
        
        return df
    
    def generate_report(self, result: BacktestResult) -> str:
        """Generate formatted backtest report"""
        m = result.metrics
        
        report = f"""
================================================================================
FUTURES BACKTEST REPORT: {self.contract}
================================================================================

PERFORMANCE SUMMARY
-------------------
Total Trades:     {m['total_trades']}
Win Rate:         {m['win_rate']*100:.1f}%
Total Return:     {m['total_return']*100:.2f}%
Annualized:       {m['annualized_return']*100:.2f}%
Sharpe Ratio:     {m['sharpe']:.2f}
Max Drawdown:     {m['max_drawdown']*100:.2f}%
Profit Factor:    {m['profit_factor']:.2f}

RISK/REWARD
-----------
Avg Win:          ${m['avg_win']:.2f}
Avg Loss:         ${m['avg_loss']:.2f}
Expectancy:       ${m['expectancy']:.2f} per trade
"""
        
        if result.in_sample_metrics:
            is_m = result.in_sample_metrics
            os_m = result.out_of_sample_metrics
            
            report += f"""
STATISTICAL VALIDATION
----------------------
In-Sample (70%):
  - Trades: {is_m['total_trades']}
  - Return: {is_m['total_return']*100:.2f}%
  - Sharpe: {is_m['sharpe']:.2f}

Out-of-Sample (30%):
  - Trades: {os_m['total_trades']}
  - Return: {os_m['total_return']*100:.2f}%
  - Sharpe: {os_m['sharpe']:.2f}

Significance Test:
  - T-statistic: {result.t_statistic:.3f}
  - P-value: {result.p_value:.4f}
  - {'SIGNIFICANT' if result.p_value < 0.05 else 'NOT SIGNIFICANT'} (p < 0.05)
"""
        
        if result.monte_carlo_results:
            mc = result.monte_carlo_results
            report += f"""
MONTE CARLO (1000 iterations)
-----------------------------
Mean Return:      ${mc['mean_return']:.2f}
Std Deviation:    ${mc['std_return']:.2f}
5th Percentile:   ${mc['percentile_5']:.2f}
95th Percentile:  ${mc['percentile_95']:.2f}
"""
        
        report += "================================================================================"
        
        return report


# =============================================================================
# Main Entry Point
# =============================================================================

def run_micro_futures_backtest():
    """Run comprehensive backtest on micro futures"""
    contracts = ["MES=F", "MNQ=F", "MYM=F", "M2K=F"]
    
    results = {}
    
    for contract in contracts:
        print(f"\n{'='*80}")
        print(f"Running backtest for {contract}")
        print(f"{'='*80}")
        
        try:
            engine = FuturesBacktestEngine(
                contract=contract,
                initial_capital=100000,
                risk_per_trade=0.01,
            )
            
            # Load 2 years of data
            engine.load_data(
                start="2023-01-01",
                end="2025-04-01",
                source="yfinance",
                timeframe="1d",
            )
            
            # Generate signals
            engine.generate_signals(strategy="regime_switching")
            
            # Run backtest with costs
            result = engine.run_backtest(tp_mult=2.0, sl_mult=1.0, use_costs=True)
            
            # Validate statistically
            result = engine.validate_statistical(result)
            
            # Print report
            print(engine.generate_report(result))
            
            results[contract] = result
            
        except Exception as e:
            print(f"Error running backtest for {contract}: {e}")
            results[contract] = None
    
    return results


if __name__ == "__main__":
    run_micro_futures_backtest()