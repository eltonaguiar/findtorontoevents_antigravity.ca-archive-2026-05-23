"""
ALPHA_ENGINE -- Live-Paper Trading Environment
===============================================
Real-time futures paper trading with:
- Real-time data streaming (yfinance fallback)
- Feature engineering on live data
- Signal generation and execution
- Risk management and position sizing
- P&L monitoring and alerting

Based on: Quant Futures Blueprint (Section 3: Live-Paper Trading)
Integration: alpha_engine futures pipeline + Redis bus for fleet coordination
Author: Cursor (Audit/Quant)
Date: 2026-04-09
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Callable, Any
from datetime import datetime, timezone
import logging
import json
from pathlib import Path
import time
import threading
from enum import Enum

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("live_paper_futures")


# =============================================================================
# Position and Order Types
# =============================================================================

class PositionStatus(Enum):
    FLAT = "flat"
    LONG = "long"
    SHORT = "short"


@dataclass
class Position:
    """Current position state"""
    contract: str
    direction: PositionStatus
    entry_price: float
    quantity: int
    entry_time: datetime
    tp: Optional[float] = None
    sl: Optional[float] = None
    
    @property
    def notional(self) -> float:
        return self.entry_price * self.quantity
    
    def current_pnl(self, current_price: float) -> float:
        if self.direction == PositionStatus.LONG:
            return (current_price - self.entry_price) * self.quantity
        elif self.direction == PositionStatus.SHORT:
            return (self.entry_price - current_price) * self.quantity
        return 0.0


@dataclass
class PaperOrder:
    """Paper trade order"""
    order_id: str
    contract: str
    direction: str  # "BUY" or "SELL"
    quantity: int
    order_type: str  # "MARKET" or "LIMIT"
    limit_price: Optional[float] = None
    tp: Optional[float] = None
    sl: Optional[float] = None
    status: str = "pending"  # pending, filled, cancelled
    fill_price: Optional[float] = None
    fill_time: Optional[datetime] = None
    commission: float = 0.0
    slippage: float = 0.0


# =============================================================================
# Real-Time Data Feed
# =============================================================================

class RealTimeDataFeed:
    """
    Real-time data feed for futures.
    In production, connect to CME/ICE feeds or broker APIs.
    For now, uses polling with yfinance as fallback.
    """
    
    def __init__(
        self,
        contracts: List[str],
        interval_seconds: int = 60,
    ):
        self.contracts = contracts
        self.interval_seconds = interval_seconds
        self.running = False
        self._thread: Optional[threading.Thread] = None
        self._latest_bars: Dict[str, pd.DataFrame] = {}
        self._callbacks: List[Callable] = []
        
    def start(self):
        """Start the data feed"""
        self.running = True
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()
        logger.info(f"Started real-time data feed for {len(self.contracts)} contracts")
    
    def stop(self):
        """Stop the data feed"""
        self.running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("Stopped real-time data feed")
    
    def add_callback(self, callback: Callable):
        """Add callback for new bar events"""
        self._callbacks.append(callback)
    
    def _poll_loop(self):
        """Poll for new data"""
        import yfinance as yf
        
        while self.running:
            try:
                for contract in self.contracts:
                    # Get latest data
                    ticker = yf.Ticker(contract)
                    hist = ticker.history(period="5d", interval="1h")
                    
                    if hist is not None and len(hist) > 0:
                        self._latest_bars[contract] = hist
                
                # Notify callbacks
                for callback in self._callbacks:
                    try:
                        callback(self._latest_bars)
                    except Exception as e:
                        logger.error(f"Callback error: {e}")
                        
            except Exception as e:
                logger.error(f"Data feed error: {e}")
            
            time.sleep(self.interval_seconds)
    
    def get_latest_bar(self, contract: str) -> Optional[pd.Series]:
        """Get latest bar for a contract"""
        if contract in self._latest_bars:
            df = self._latest_bars[contract]
            if len(df) > 0:
                return df.iloc[-1]
        return None
    
    def get_dataframe(self, contract: str) -> Optional[pd.DataFrame]:
        """Get full DataFrame for a contract"""
        return self._latest_bars.get(contract)


# =============================================================================
# Feature Engineering (Live)
# =============================================================================

class LiveFeatureEngine:
    """
    Real-time feature engineering for live trading.
    Same features as backtest but computed on rolling window.
    """
    
    def __init__(self, lookback_bars: int = 200):
        self.lookback_bars = lookback_bars
        self._price_history: Dict[str, List[float]] = {}
        self._volume_history: Dict[str, List[float]] = {}
        self._high_history: Dict[str, List[float]] = {}
        self._low_history: Dict[str, List[float]] = {}
    
    def update(self, contract: str, bar: pd.Series) -> Dict[str, float]:
        """Update with new bar and return current features"""
        # Initialize if needed
        if contract not in self._price_history:
            self._price_history[contract] = []
            self._volume_history[contract] = []
            self._high_history[contract] = []
            self._low_history[contract] = []
        
        # Add new bar
        self._price_history[contract].append(float(bar['Close']))
        self._volume_history[contract].append(int(bar['Volume']))
        self._high_history[contract].append(float(bar['High']))
        self._low_history[contract].append(float(bar['Low']))
        
        # Trim to lookback
        max_len = self.lookback_bars
        self._price_history[contract] = self._price_history[contract][-max_len:]
        self._volume_history[contract] = self._volume_history[contract][-max_len:]
        self._high_history[contract] = self._high_history[contract][-max_len:]
        self._low_history[contract] = self._low_history[contract][-max_len:]
        
        return self._compute_features(contract)
    
    def _compute_features(self, contract: str) -> Dict[str, float]:
        """Compute features from history"""
        prices = np.array(self._price_history[contract])
        volumes = np.array(self._volume_history[contract])
        highs = np.array(self._high_history[contract])
        lows = np.array(self._low_history[contract])
        
        if len(prices) < 20:
            return {}
        
        features = {}
        
        # Price
        current_price = prices[-1]
        features['close'] = current_price
        
        # Returns
        if len(prices) > 1:
            ret = np.diff(prices) / prices[:-1]
            features['log_ret'] = ret[-1] if len(ret) > 0 else 0
        
        # Moving averages
        for window in [20, 50]:
            if len(prices) >= window:
                ma = np.mean(prices[-window:])
                features[f'ma_{window}'] = ma
                features[f'price_vs_ma_{window}'] = (current_price - ma) / ma if ma > 0 else 0
        
        # Volatility
        if len(prices) >= 20:
            rv = np.std(prices[-20:]) * np.sqrt(252 * 24)  # Annualized hourly
            features['rv_20'] = rv
        
        # Momentum
        for period in [12, 48]:
            if len(prices) >= period:
                mom = (prices[-1] / prices[-period] - 1) if prices[-period] > 0 else 0
                features[f'mom_{period}'] = mom
        
        # ATR
        if len(highs) >= 14 and len(lows) >= 14:
            tr = np.maximum(
                highs[-14:] - lows[-14:],
                np.maximum(
                    np.abs(highs[-14:] - prices[-15:-1]),
                    np.abs(lows[-14:] - prices[-15:-1])
                )
            )
            features['atr_14'] = np.mean(tr)
        
        # Volume
        if len(volumes) >= 20:
            features['vol_roc'] = volumes[-1] / np.mean(volumes[-20:])
        
        # Z-score
        if len(prices) >= 20:
            mean = np.mean(prices[-20:])
            std = np.std(prices[-20:])
            if std > 0:
                features['zscore_20'] = (current_price - mean) / std
        
        return features


# =============================================================================
# Risk Manager (Live)
# =============================================================================

class LiveRiskManager:
    """
    Real-time risk management.
    Calibrates TP/SL based on current volatility.
    """
    
    def __init__(
        self,
        max_risk_per_trade: float = 0.01,  # 1% of equity
        max_daily_loss: float = 0.03,       # 3% daily stop
        max_positions: int = 3,
    ):
        self.max_risk = max_risk_per_trade
        self.max_daily_loss = max_daily_loss
        self.max_positions = max_positions
        
        self.daily_pnl = 0.0
        self.equity = 100000.0  # Starting equity
        self.peak_equity = 100000.0
        
    def can_open_position(self) -> bool:
        """Check if we can open a new position"""
        # Check daily loss limit
        dd_pct = (self.peak_equity - self.equity) / self.peak_equity
        if dd_pct > self.max_daily_loss:
            logger.warning(f"Daily loss limit hit: {dd_pct*100:.1f}%")
            return False
        return True
    
    def calibrate_tp_sl(
        self,
        entry_price: float,
        direction: int,
        atr: float,
        confidence: float,
        strategy: str,
    ) -> tuple[Optional[float], Optional[float]]:
        """Calibrate TP/SL based on volatility and confidence"""
        
        if strategy == "momentum":
            tp_mult = 2.0
            sl_mult = 1.0
        elif strategy == "mean_reversion":
            tp_mult = 1.0
            sl_mult = 1.5
        else:
            tp_mult = 1.5
            sl_mult = 1.2
        
        # Adjust for confidence
        confidence_adj = max(0.5, confidence)
        tp_mult *= confidence_adj
        sl_mult /= confidence_adj
        
        # ATR-based
        tp_distance = atr * tp_mult
        sl_distance = max(atr * sl_mult, entry_price * 0.01)  # 1% floor
        
        if direction == 1:  # Long
            tp = entry_price + tp_distance
            sl = entry_price - sl_distance
        else:  # Short
            tp = entry_price - tp_distance
            sl = entry_price + sl_distance
        
        return tp, sl
    
    def calculate_position_size(
        self,
        entry_price: float,
        sl_distance: float,
        tick_value: float,
    ) -> int:
        """Calculate position size based on risk"""
        risk_dollars = self.equity * self.max_risk
        contracts = int(risk_dollars / (sl_distance * tick_value))
        return max(contracts, 1)
    
    def update_equity(self, pnl: float):
        """Update equity after trade"""
        self.daily_pnl += pnl
        self.equity += pnl
        self.peak_equity = max(self.peak_equity, self.equity)
    
    def reset_daily(self):
        """Reset daily tracking"""
        self.daily_pnl = 0.0


# =============================================================================
# Live-Paper Trading Engine
# =============================================================================

class LivePaperTradingEngine:
    """
    Main live-paper trading engine.
    Combines data feed, feature engineering, signal generation, and risk management.
    """
    
    def __init__(
        self,
        contracts: List[str],
        initial_equity: float = 100000,
    ):
        self.contracts = contracts
        self.initial_equity = initial_equity
        
        # Components
        self.data_feed = RealTimeDataFeed(contracts)
        self.feature_engine = LiveFeatureEngine()
        self.risk_manager = LiveRiskManager(max_risk_per_trade=0.01)
        
        # State
        self.positions: Dict[str, Position] = {}
        self.orders: List[PaperOrder] = []
        self.trade_history: List[Dict] = []
        self.running = False
        
        # Callbacks
        self._on_fill_callbacks: List[Callable] = []
        self._on_signal_callbacks: List[Callable] = []
    
    def start(self):
        """Start the trading engine"""
        self.running = True
        self.data_feed.add_callback(self._on_new_bar)
        self.data_feed.start()
        logger.info(f"Started live-paper trading engine for {len(self.contracts)} contracts")
    
    def stop(self):
        """Stop the trading engine"""
        self.running = False
        self.data_feed.stop()
        logger.info("Stopped live-paper trading engine")
    
    def add_fill_callback(self, callback: Callable):
        """Add callback for order fills"""
        self._on_fill_callbacks.append(callback)
    
    def add_signal_callback(self, callback: Callable):
        """Add callback for generated signals"""
        self._on_signal_callbacks.append(callback)
    
    def _on_new_bar(self, bars: Dict[str, pd.DataFrame]):
        """Handle new bar data"""
        for contract, df in bars.items():
            if len(df) == 0:
                continue
            
            bar = df.iloc[-1]
            
            # Update features
            features = self.feature_engine.update(contract, bar)
            
            if not features:
                continue
            
            # Check existing position
            if contract in self.positions:
                self._check_exit(contract, bar, features)
            else:
                # Generate entry signal
                self._check_entry(contract, bar, features)
    
    def _check_entry(
        self,
        contract: str,
        bar: pd.Series,
        features: Dict[str, float],
    ):
        """Check for entry signal"""
        if not self.risk_manager.can_open_position():
            return
        
        # Simple MA crossover for demo
        ma20 = features.get('ma_20')
        ma50 = features.get('ma_50')
        
        if ma20 is None or ma50 is None:
            return
        
        # Generate signal
        if ma20 > ma50:
            direction = 1  # Long
        elif ma20 < ma50:
            direction = -1  # Short
        else:
            return
        
        # Calculate TP/SL
        atr = features.get('atr_14', bar['Close'] * 0.01)
        tp, sl = self.risk_manager.calibrate_tp_sl(
            entry_price=bar['Close'],
            direction=direction,
            atr=atr,
            confidence=0.6,
            strategy="momentum",
        )
        
        # Create paper order
        order = PaperOrder(
            order_id=f"{contract}_{datetime.now().timestamp()}",
            contract=contract,
            direction="BUY" if direction == 1 else "SELL",
            quantity=1,
            order_type="MARKET",
            tp=tp,
            sl=sl,
            status="filled",
            fill_price=bar['Close'],
            fill_time=datetime.now(timezone.utc),
        )
        
        # Apply costs (simulate)
        from alpha_engine.futures_backtest_engine import get_futures_cost_model
        cost_model = get_futures_cost_model(contract)
        order.commission = cost_model.round_trip_cost
        slippage = cost_model.calculate_slippage(atr)
        order.slippage = slippage
        
        # Update position
        self.positions[contract] = Position(
            contract=contract,
            direction=PositionStatus.LONG if direction == 1 else PositionStatus.SHORT,
            entry_price=order.fill_price,
            quantity=order.quantity,
            entry_time=order.fill_time,
            tp=tp,
            sl=sl,
        )
        
        self.orders.append(order)
        
        # Log signal
        logger.info(f"Paper {'BUY' if direction == 1 else 'SELL'} {contract} @ {order.fill_price}")
        
        # Callbacks
        for callback in self._on_signal_callbacks:
            try:
                callback(order)
            except Exception as e:
                logger.error(f"Signal callback error: {e}")
    
    def _check_exit(
        self,
        contract: str,
        bar: pd.Series,
        features: Dict[str, float],
    ):
        """Check for exit signal"""
        position = self.positions[contract]
        current_price = bar['Close']
        
        exited = False
        exit_reason = "unknown"
        
        # Check TP/SL
        if position.tp is not None:
            if position.direction == PositionStatus.LONG and current_price >= position.tp:
                exited = True
                exit_reason = "tp"
            elif position.direction == PositionStatus.SHORT and current_price <= position.tp:
                exited = True
                exit_reason = "tp"
        
        if position.sl is not None and not exited:
            if position.direction == PositionStatus.LONG and current_price <= position.sl:
                exited = True
                exit_reason = "sl"
            elif position.direction == PositionStatus.SHORT and current_price >= position.sl:
                exited = True
                exit_reason = "sl"
        
        # Check signal change (MA crossover)
        ma20 = features.get('ma_20')
        ma50 = features.get('ma_50')
        
        if ma20 is not None and ma50 is not None:
            if position.direction == PositionStatus.LONG and ma20 < ma50:
                exited = True
                exit_reason = "signal_change"
            elif position.direction == PositionStatus.SHORT and ma20 > ma50:
                exited = True
                exit_reason = "signal_change"
        
        if exited:
            self._close_position(contract, current_price, exit_reason)
    
    def _close_position(
        self,
        contract: str,
        exit_price: float,
        exit_reason: str,
    ):
        """Close a position"""
        position = self.contracts[contract] if contract in self.contracts else None
        
        # Calculate P&L
        pnl = position.current_pnl(exit_price) if position else 0
        
        # Apply costs
        from alpha_engine.futures_backtest_engine import get_futures_cost_model
        cost_model = get_futures_cost_model(contract)
        commission = cost_model.round_trip_cost
        atr = self.feature_engine._price_history.get(contract, [exit_price])[-1] * 0.01
        slippage = cost_model.calculate_slippage(atr)
        
        net_pnl = pnl - commission - slippage
        
        # Update risk manager
        self.risk_manager.update_equity(net_pnl)
        
        # Record trade
        trade_record = {
            "contract": contract,
            "direction": position.direction.value if position else "unknown",
            "entry_price": position.entry_price if position else 0,
            "exit_price": exit_price,
            "quantity": position.quantity if position else 0,
            "pnl": pnl,
            "net_pnl": net_pnl,
            "commission": commission,
            "slippage": slippage,
            "exit_reason": exit_reason,
            "entry_time": position.entry_time.isoformat() if position else None,
            "exit_time": datetime.now(timezone.utc).isoformat(),
        }
        self.trade_history.append(trade_record)
        
        logger.info(f"Closed {contract} @ {exit_price}, P&L: ${net_pnl:.2f}")
        
        # Remove position
        del self.positions[contract]
        
        # Callbacks
        for callback in self._on_fill_callbacks:
            try:
                callback(trade_record)
            except Exception as e:
                logger.error(f"Fill callback error: {e}")
    
    def get_status(self) -> Dict:
        """Get current engine status"""
        total_pnl = sum(t['net_pnl'] for t in self.trade_history)
        
        return {
            "running": self.running,
            "equity": self.risk_manager.equity,
            "total_pnl": total_pnl,
            "daily_pnl": self.risk_manager.daily_pnl,
            "open_positions": len(self.positions),
            "total_trades": len(self.trade_history),
            "positions": {
                c: {
                    "direction": p.direction.value,
                    "entry_price": p.entry_price,
                    "quantity": p.quantity,
                    "unrealized_pnl": p.current_pnl(
                        self.data_feed.get_latest_bar(c)['Close'] 
                        if c in self.data_feed._latest_bars else p.entry_price
                    ),
                }
                for c, p in self.positions.items()
            },
        }
    
    def export_trade_history(self, filepath: str):
        """Export trade history to JSON"""
        with open(filepath, 'w') as f:
            json.dump(self.trade_history, f, indent=2)
        logger.info(f"Exported {len(self.trade_history)} trades to {filepath}")


# =============================================================================
# Redis Bus Integration (for fleet coordination)
# =============================================================================

class FuturesLivePaperBus:
    """
    Redis bus integration for fleet coordination.
    Broadcasts live paper trading signals to other agents.
    """
    
    def __init__(self):
        self.redis_available = False
        try:
            import redis
            self.redis_client = redis.Redis(host='localhost', port=6379, decode_responses=True)
            self.redis_client.ping()
            self.redis_available = True
            logger.info("Redis bus connected for live-paper trading")
        except Exception as e:
            logger.warning(f"Redis not available: {e}")
    
    def broadcast_signal(self, trade_record: Dict):
        """Broadcast trade signal to fleet"""
        if not self.redis_available:
            return
        
        try:
            import redis
            import json
            
            message = {
                "type": "futures_live_paper_signal",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "data": trade_record,
            }
            
            self.redis_client.publish("bus:futures:live_paper", json.dumps(message))
            logger.debug(f"Broadcast signal: {trade_record.get('contract')}")
        except Exception as e:
            logger.error(f"Failed to broadcast signal: {e}")
    
    def broadcast_status(self, status: Dict):
        """Broadcast engine status"""
        if not self.redis_available:
            return
        
        try:
            import redis
            import json
            
            message = {
                "type": "futures_live_paper_status",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "data": status,
            }
            
            self.redis_client.publish("bus:futures:status", json.dumps(message))
        except Exception as e:
            logger.error(f"Failed to broadcast status: {e}")


# =============================================================================
# Main Entry Point
# =============================================================================

def run_live_paper_demo():
    """Run a demo of the live-paper trading engine"""
    contracts = ["MES=F", "MNQ=F", "MYM=F"]
    
    engine = LivePaperTradingEngine(contracts, initial_equity=100000)
    bus = FuturesLivePaperBus()
    
    # Add callbacks
    engine.add_fill_callback(lambda t: bus.broadcast_signal(t))
    engine.add_signal_callback(lambda o: bus.broadcast_status(engine.get_status()))
    
    # Start
    print("Starting live-paper trading demo...")
    print("Press Ctrl+C to stop")
    
    try:
        engine.start()
        
        # Run for 60 seconds then stop (demo)
        # In production, this would run continuously
        import time
        time.sleep(60)
        
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        engine.stop()
    
    # Print results
    status = engine.get_status()
    print(f"\n=== Live-Paper Trading Results ===")
    print(f"Total Trades: {status['total_trades']}")
    print(f"Open Positions: {status['open_positions']}")
    print(f"Total P&L: ${status['total_pnl']:.2f}")
    print(f"Equity: ${status['equity']:.2f}")
    
    # Export history
    engine.export_trade_history("live_paper_trades.json")
    
    return status


if __name__ == "__main__":
    run_live_paper_demo()