"""
Live Paper Trading for Futures with ML Integration
==================================================
Real-time paper trading with XGBoost model, risk management,
and Redis bus integration for fleet coordination.

Features:
- Live data streaming (yfinance or broker API)
- XGBoost model inference
- Portfolio-wide risk controls
- Slack/email alerting
- Redis bus integration
"""

import asyncio
import json
import logging
import subprocess
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Optional, Dict, List, Callable, Any
from enum import Enum
import numpy as np
import pandas as pd

from .futures_quant_system import (
    Direction, FuturesBar, Signal, DataFeed, 
    FeatureEngine, RiskManager
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("futures_live_paper")


class AlertLevel(Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class Alert:
    """Alert message for notifications"""
    level: AlertLevel
    timestamp: str
    message: str
    metric_value: Optional[float] = None
    threshold: Optional[float] = None


class SlackNotifier:
    """Slack webhook integration for alerts"""
    
    def __init__(self, webhook_url: Optional[str] = None):
        self.webhook_url = webhook_url
        self.enabled = webhook_url is not None
    
    def send_alert(self, alert: Alert):
        """Send alert to Slack"""
        if not self.enabled:
            logger.info(f"[SLACK DISABLED] {alert.level.value}: {alert.message}")
            return
        
        try:
            import requests
            
            color = {
                AlertLevel.INFO: "#36a64f",
                AlertLevel.WARNING: "#ff9900",
                AlertLevel.CRITICAL: "#ff0000",
            }.get(alert.level, "#cccccc")
            
            payload = {
                "attachments": [{
                    "color": color,
                    "title": f"Futures Paper Trading Alert: {alert.level.value.upper()}",
                    "text": alert.message,
                    "fields": [],
                    "footer": "alpha_engine futures",
                    "ts": int(datetime.now().timestamp()),
                }]
            }
            
            if alert.metric_value is not None:
                payload["attachments"][0]["fields"].append({
                    "title": "Current Value",
                    "value": f"{alert.metric_value:.4f}",
                    "short": True,
                })
            
            if alert.threshold is not None:
                payload["attachments"][0]["fields"].append({
                    "title": "Threshold",
                    "value": f"{alert.threshold:.4f}",
                    "short": True,
                })
            
            response = requests.post(
                self.webhook_url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=10,
            )
            
            if response.status_code == 200:
                logger.info(f"Alert sent to Slack: {alert.message[:50]}...")
            else:
                logger.error(f"Failed to send Slack alert: {response.status_code}")
                
        except Exception as e:
            logger.error(f"Slack notification error: {e}")


class XGBoostLiveModel:
    """
    Live XGBoost model for real-time inference
    """
    
    def __init__(self, model_path: Optional[str] = None):
        self.model = None
        self.model_path = model_path
        self.feature_cols: List[str] = []
        self.threshold_long = 0.58
        self.threshold_short = 0.42
        
        if model_path:
            self.load_model(model_path)
    
    def load_model(self, path: str):
        """Load pre-trained XGBoost model"""
        try:
            import xgboost as xgb
            import pickle
            
            with open(path, 'rb') as f:
                data = pickle.load(f)
                self.model = data['model']
                self.feature_cols = data['feature_cols']
                self.threshold_long = data.get('threshold_long', 0.58)
                self.threshold_short = data.get('threshold_short', 0.42)
            
            logger.info(f"Loaded XGBoost model from {path}")
            logger.info(f"Features: {len(self.feature_cols)}")
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            raise
    
    def predict(self, features: np.ndarray) -> Dict[str, Any]:
        """
        Make prediction on feature vector
        
        Returns:
            {
                'direction': 1, -1, or 0,
                'confidence': float,
                'long_prob': float,
                'strategy': 'xgboost_live'
            }
        """
        if self.model is None:
            return {'direction': 0, 'confidence': 0, 'long_prob': 0.5, 'strategy': 'none'}
        
        # Reshape if needed
        if features.ndim == 1:
            features = features.reshape(1, -1)
        
        # Predict probability
        prob = self.model.predict_proba(features)[0, 1]
        
        # Determine direction
        if prob > self.threshold_long:
            direction = 1
            confidence = prob
        elif prob < self.threshold_short:
            direction = -1
            confidence = 1 - prob
        else:
            direction = 0
            confidence = 0
        
        return {
            'direction': direction,
            'confidence': confidence,
            'long_prob': prob,
            'strategy': 'xgboost_live',
        }
    
    def train_and_save(
        self,
        df: pd.DataFrame,
        feature_cols: List[str],
        model_path: str,
    ):
        """Train model and save to disk"""
        import xgboost as xgb
        import pickle
        
        # Create forward return target
        df = df.copy()
        df['fwd_ret'] = df['close'].shift(-12) / df['close'] - 1  # 12-bar forward
        df['target'] = (df['fwd_ret'] > 0).astype(int)
        
        # Drop NaN
        valid = df.dropna(subset=feature_cols + ['target'])
        X = valid[feature_cols].values
        y = valid['target'].values
        
        # Time-series split
        split = int(len(X) * 0.8)
        X_train, y_train = X[:split], y[:split]
        
        logger.info(f"Training XGBoost on {len(X_train)} samples...")
        
        model = xgb.XGBClassifier(
            n_estimators=100,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            min_child_weight=50,
            objective='binary:logistic',
            eval_metric='logloss',
        )
        
        model.fit(X_train, y_train)
        
        # Save
        data = {
            'model': model,
            'feature_cols': feature_cols,
            'threshold_long': self.threshold_long,
            'threshold_short': self.threshold_short,
            'trained_at': datetime.now(timezone.utc).isoformat(),
        }
        
        with open(model_path, 'wb') as f:
            pickle.dump(data, f)
        
        logger.info(f"Model saved to {model_path}")
        self.model = model
        self.feature_cols = feature_cols


class PortfolioRiskManager:
    """
    Portfolio-wide risk controls for multiple futures contracts
    """
    
    def __init__(
        self,
        initial_capital: float = 100_000,
        max_position_pct: float = 0.10,  # Max 10% per position
        max_correlated_exposure: float = 0.20,  # Max 20% in correlated assets
        daily_loss_limit: float = 0.02,  # Stop trading after 2% daily loss
        max_drawdown_limit: float = 0.10,  # Hard stop at 10% DD
    ):
        self.initial_capital = initial_capital
        self.current_equity = initial_capital
        self.peak_equity = initial_capital
        self.max_position_pct = max_position_pct
        self.max_correlated_exposure = max_correlated_exposure
        self.daily_loss_limit = daily_loss_limit
        self.max_drawdown_limit = max_drawdown_limit
        
        self.positions: Dict[str, Dict] = {}  # symbol -> position info
        self.daily_pnl = 0
        self.last_reset_date = datetime.now().date()
        self.trading_enabled = True
        
        # Correlation groups (futures that move together)
        self.correlation_groups = {
            'equity_indices': ['ES=F', 'MES=F', 'NQ=F', 'MNQ=F', 'YM=F', 'MYM=F'],
            'rates': ['ZN=F', 'ZB=F', 'ZF=F'],
            'commodities': ['CL=F', 'GC=F', 'SI=F'],
        }
    
    def update_equity(self, new_equity: float):
        """Update equity and check risk limits"""
        old_equity = self.current_equity
        self.current_equity = new_equity
        self.peak_equity = max(self.peak_equity, new_equity)
        
        # Daily P&L tracking
        daily_change = (new_equity - old_equity) / old_equity
        self.daily_pnl += daily_change
        
        # Reset daily P&L if new day
        today = datetime.now().date()
        if today != self.last_reset_date:
            self.daily_pnl = 0
            self.last_reset_date = today
            self.trading_enabled = True  # Re-enable on new day
        
        # Check limits
        alerts = []
        
        # Daily loss limit
        if self.daily_pnl <= -self.daily_loss_limit:
            self.trading_enabled = False
            alerts.append(Alert(
                level=AlertLevel.CRITICAL,
                timestamp=datetime.now(timezone.utc).isoformat(),
                message=f"Daily loss limit hit: {self.daily_pnl:.2%}. Trading disabled.",
                metric_value=self.daily_pnl,
                threshold=-self.daily_loss_limit,
            ))
        
        # Max drawdown
        drawdown = (self.peak_equity - self.current_equity) / self.peak_equity
        if drawdown >= self.max_drawdown_limit:
            self.trading_enabled = False
            alerts.append(Alert(
                level=AlertLevel.CRITICAL,
                timestamp=datetime.now(timezone.utc).isoformat(),
                message=f"Max drawdown limit hit: {drawdown:.2%}. Trading disabled.",
                metric_value=drawdown,
                threshold=self.max_drawdown_limit,
            ))
        
        return alerts
    
    def can_open_position(self, symbol: str, direction: Direction, size: float) -> bool:
        """Check if new position can be opened"""
        if not self.trading_enabled:
            return False
        
        # Position size limit
        position_value = size * self.current_equity
        if position_value / self.current_equity > self.max_position_pct:
            return False
        
        # Correlated exposure check
        for group_name, symbols in self.correlation_groups.items():
            if symbol in symbols:
                # Calculate current exposure in this group
                group_exposure = sum(
                    self.positions[s]['size'] * self.current_equity
                    for s in symbols if s in self.positions
                )
                new_exposure = group_exposure + position_value
                if new_exposure / self.current_equity > self.max_correlated_exposure:
                    return False
        
        return True
    
    def add_position(self, symbol: str, direction: Direction, size: float, entry_price: float):
        """Record new position"""
        self.positions[symbol] = {
            'direction': direction.name,
            'size': size,
            'entry_price': entry_price,
            'entry_time': datetime.now(timezone.utc).isoformat(),
        }
    
    def remove_position(self, symbol: str):
        """Remove closed position"""
        if symbol in self.positions:
            del self.positions[symbol]


class FuturesPaperTrader:
    """
    Live paper trading engine for futures
    Integrates XGBoost, risk management, and Redis bus
    """
    
    def __init__(
        self,
        symbols: List[str],
        model: Optional[XGBoostLiveModel] = None,
        initial_capital: float = 100_000,
        portfolio_id: str = "FUTURES_PAPER_ML",
        redis_bus: bool = True,
        slack_webhook: Optional[str] = None,
    ):
        self.symbols = symbols
        self.model = model
        self.initial_capital = initial_capital
        self.portfolio_id = portfolio_id
        
        # Portfolio tracking
        self.equity = initial_capital
        self.peak_equity = initial_capital
        self.trades: List[Dict] = []
        self.open_positions: Dict[str, Signal] = {}
        
        # Risk management
        self.portfolio_risk = PortfolioRiskManager(initial_capital)
        self.signal_risk = RiskManager(max_risk_per_trade=0.01)
        
        # Notifications
        self.slack = SlackNotifier(slack_webhook)
        
        # Redis bus
        self.redis_bus = redis_bus
        self.redis_available = False
        if redis_bus:
            self._init_redis()
        
        # Feature cache for live inference
        self.price_history: Dict[str, List[FuturesBar]] = {s: [] for s in symbols}
        self.max_history = 200  # Keep 200 bars for feature calc
    
    def _init_redis(self):
        """Initialize Redis connection"""
        try:
            result = subprocess.run(
                ["C:/Users/zerou/redis-bus/redis-cli.exe", "-p", "6379", "ping"],
                capture_output=True, text=True, timeout=5
            )
            self.redis_available = result.returncode == 0
            if self.redis_available:
                logger.info("Redis bus connected")
        except Exception as e:
            logger.warning(f"Redis not available: {e}")
    
    def _broadcast_to_redis(self, message: Dict):
        """Broadcast message to alpha_engine_bus"""
        if not self.redis_available:
            return
        
        try:
            cmd = [
                "C:/Users/zerou/redis-bus/redis-cli.exe", "-p", "6379",
                "PUBLISH", "alpha_engine_bus", json.dumps(message)
            ]
            subprocess.run(cmd, capture_output=True, timeout=5)
        except Exception as e:
            logger.error(f"Redis broadcast error: {e}")
    
    async def on_bar(self, symbol: str, bar: FuturesBar):
        """
        Process new bar data
        Called by the live data feed
        """
        # Update price history
        self.price_history[symbol].append(bar)
        if len(self.price_history[symbol]) > self.max_history:
            self.price_history[symbol].pop(0)
        
        # Need enough history for features
        if len(self.price_history[symbol]) < 50:
            return
        
        # Check for exits on existing position
        if symbol in self.open_positions:
            await self._check_exit(symbol, bar)
        
        # Generate new signal if no position
        elif self.model is not None:
            await self._generate_signal(symbol, bar)
    
    async def _check_exit(self, symbol: str, bar: FuturesBar):
        """Check if position should be closed"""
        position = self.open_positions[symbol]
        
        exit_price = None
        exit_reason = None
        
        if position.direction == Direction.LONG:
            if bar.high >= position.take_profit:
                exit_price = position.take_profit
                exit_reason = "TP"
            elif bar.low <= position.stop_loss:
                exit_price = position.stop_loss
                exit_reason = "SL"
        else:  # SHORT
            if bar.low <= position.take_profit:
                exit_price = position.take_profit
                exit_reason = "TP"
            elif bar.high >= position.stop_loss:
                exit_price = position.stop_loss
                exit_reason = "SL"
        
        if exit_price:
            await self._close_position(symbol, exit_price, exit_reason, bar)
    
    async def _close_position(
        self, 
        symbol: str, 
        exit_price: float, 
        exit_reason: str,
        bar: FuturesBar
    ):
        """Close position and record P&L"""
        position = self.open_positions[symbol]
        
        # Calculate P&L
        if position.direction == Direction.LONG:
            points = exit_price - position.entry_price
        else:
            points = position.entry_price - exit_price
        
        # Assume 1 contract for simplicity (position sizing done at entry)
        pnl = points * 50  # ES multiplier
        
        # Update equity
        self.equity += pnl
        self.peak_equity = max(self.peak_equity, self.equity)
        
        # Record trade
        trade = {
            'trade_id': f"{self.portfolio_id}_{symbol}_{int(datetime.now().timestamp())}",
            'symbol': symbol,
            'direction': position.direction.name,
            'entry_price': position.entry_price,
            'exit_price': exit_price,
            'exit_reason': exit_reason,
            'pnl': pnl,
            'equity': self.equity,
            'entry_time': position.timestamp.isoformat(),
            'exit_time': bar.timestamp.isoformat(),
        }
        self.trades.append(trade)
        
        # Remove from open positions
        del self.open_positions[symbol]
        self.portfolio_risk.remove_position(symbol)
        
        # Update portfolio risk
        alerts = self.portfolio_risk.update_equity(self.equity)
        for alert in alerts:
            self.slack.send_alert(alert)
        
        # Broadcast to Redis
        self._broadcast_to_redis({
            'type': 'paper_trade_exit',
            'portfolio_id': self.portfolio_id,
            'trade': trade,
        })
        
        # Alert if significant
        if abs(pnl) > self.initial_capital * 0.01:  # >1% of capital
            self.slack.send_alert(Alert(
                level=AlertLevel.INFO if pnl > 0 else AlertLevel.WARNING,
                timestamp=datetime.now(timezone.utc).isoformat(),
                message=f"{'Win' if pnl > 0 else 'Loss'} on {symbol}: ${pnl:.2f} ({exit_reason})",
                metric_value=pnl,
            ))
        
        logger.info(f"Closed {symbol} | {exit_reason} | PnL: ${pnl:.2f}")
    
    async def _generate_signal(self, symbol: str, bar: FuturesBar):
        """Generate and execute new trading signal"""
        # Build feature vector
        features = self._calculate_features(symbol)
        if features is None:
            return
        
        # Get prediction from model
        prediction = self.model.predict(features)
        
        if prediction['direction'] == 0:
            return
        
        # Create signal with risk management
        direction = Direction.LONG if prediction['direction'] == 1 else Direction.SHORT
        
        # Get ATR for position sizing
        atr = self._get_atr(symbol)
        current_vol = self._get_current_vol(symbol)
        
        signal = self.signal_risk.generate_signal(
            timestamp=bar.timestamp,
            contract=symbol,
            direction=direction,
            entry_price=bar.close,
            confidence=prediction['confidence'],
            current_vol=current_vol,
            atr=atr,
            holding_period_bars=12,
            strategy=prediction['strategy'],
        )
        
        if signal is None or not signal.is_valid:
            return
        
        # Check portfolio risk limits
        position_size = signal.metadata.get('position_size', 0.01)
        if not self.portfolio_risk.can_open_position(symbol, direction, position_size):
            return
        
        # Execute paper trade
        self.open_positions[symbol] = signal
        self.portfolio_risk.add_position(symbol, direction, position_size, bar.close)
        
        # Broadcast entry
        self._broadcast_to_redis({
            'type': 'paper_trade_entry',
            'portfolio_id': self.portfolio_id,
            'signal': signal.to_dict(),
        })
        
        logger.info(f"Entered {symbol} | {direction.name} | Confidence: {signal.confidence:.2f}")
    
    def _calculate_features(self, symbol: str) -> Optional[np.ndarray]:
        """Calculate feature vector from price history"""
        bars = self.price_history[symbol]
        if len(bars) < 50:
            return None
        
        # Build DataFrame
        df = pd.DataFrame([{
            'open': b.open,
            'high': b.high,
            'low': b.low,
            'close': b.close,
            'volume': b.volume,
        } for b in bars])
        
        # Apply feature engineering
        engine = FeatureEngine(df)
        engine = (
            engine.add_volatility_features()
            .add_momentum_features()
            .add_mean_reversion_features()
            .add_microstructure_features()
        )
        
        df_features = engine.build()
        feature_cols = engine.get_feature_columns()
        
        # Get latest feature vector
        latest = df_features[feature_cols].iloc[-1].values
        
        # Check for NaN
        if np.isnan(latest).any():
            return None
        
        return latest
    
    def _get_atr(self, symbol: str) -> float:
        """Get current ATR"""
        bars = self.price_history[symbol]
        if len(bars) < 14:
            return bars[-1].close * 0.01
        
        highs = [b.high for b in bars[-14:]]
        lows = [b.low for b in bars[-14:]]
        return np.mean([h - l for h, l in zip(highs, lows)])
    
    def _get_current_vol(self, symbol: str) -> float:
        """Get current volatility estimate"""
        bars = self.price_history[symbol]
        if len(bars) < 20:
            return 0.2  # Default 20% annualized
        
        closes = [b.close for b in bars[-20:]]
        returns = np.diff(closes) / closes[:-1]
        return np.std(returns) * np.sqrt(252 * 24)  # Annualized
    
    def get_portfolio_summary(self) -> Dict:
        """Get current portfolio state"""
        closed_trades = [t for t in self.trades]
        
        if not closed_trades:
            return {
                'portfolio_id': self.portfolio_id,
                'equity': self.equity,
                'total_return_pct': 0,
                'open_positions': len(self.open_positions),
            }
        
        wins = [t for t in closed_trades if t['pnl'] > 0]
        total_pnl = sum(t['pnl'] for t in closed_trades)
        
        return {
            'portfolio_id': self.portfolio_id,
            'initial_capital': self.initial_capital,
            'equity': self.equity,
            'peak_equity': self.peak_equity,
            'drawdown_pct': (self.peak_equity - self.equity) / self.peak_equity * 100,
            'total_return_pct': (self.equity - self.initial_capital) / self.initial_capital * 100,
            'total_trades': len(closed_trades),
            'win_rate': len(wins) / len(closed_trades) * 100 if closed_trades else 0,
            'avg_pnl': total_pnl / len(closed_trades) if closed_trades else 0,
            'open_positions': len(self.open_positions),
            'open_symbols': list(self.open_positions.keys()),
            'trading_enabled': self.portfolio_risk.trading_enabled,
        }


# Export
__all__ = [
    "AlertLevel",
    "Alert",
    "SlackNotifier",
    "XGBoostLiveModel",
    "PortfolioRiskManager",
    "FuturesPaperTrader",
]
