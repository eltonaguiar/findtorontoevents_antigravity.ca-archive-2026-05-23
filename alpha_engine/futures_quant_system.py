"""
Quant-Style Futures Signal System
=================================
Production-ready futures trading system with regime detection,
volatility-adaptive TP/SL, and comprehensive validation.

Based on: Quant Futures Blueprint PR
Integration: alpha_engine feature pipeline
Author: Kimi Code CLI (PR Review)
Date: 2026-04-09
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Callable, Any
from enum import Enum
from abc import ABC, abstractmethod
import logging
from datetime import datetime, timezone
import json

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("futures_quant_system")


class Direction(Enum):
    LONG = 1
    SHORT = -1
    FLAT = 0


@dataclass
class FuturesBar:
    """Standardized futures bar data"""
    timestamp: pd.Timestamp
    open: float
    high: float
    low: float
    close: float
    volume: int
    open_interest: Optional[int] = None
    
    def to_dict(self) -> Dict:
        return {
            "timestamp": self.timestamp.isoformat(),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "open_interest": self.open_interest,
        }


@dataclass
class Signal:
    """Structured trading signal with full metadata"""
    timestamp: pd.Timestamp
    contract: str
    direction: Direction
    entry_price: float
    take_profit: float
    stop_loss: float
    confidence: float
    holding_period: int
    risk_reward: float
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return {
            "timestamp": self.timestamp.isoformat(),
            "contract": self.contract,
            "direction": self.direction.name,
            "entry_price": self.entry_price,
            "take_profit": self.take_profit,
            "stop_loss": self.stop_loss,
            "confidence": self.confidence,
            "holding_period": self.holding_period,
            "risk_reward": self.risk_reward,
            "metadata": self.metadata,
        }
    
    @property
    def is_valid(self) -> bool:
        """Check if signal passes basic sanity checks"""
        if self.direction == Direction.FLAT:
            return False
        if self.confidence < 0.5:
            return False
        if self.risk_reward < 1.5:
            return False
        return True


class DataFeed:
    """
    Unified data feed for futures
    Supports: yfinance, broker APIs, internal alpha_engine data
    """
    
    def __init__(self, contract: str, timeframe: str = "1h"):
        self.contract = contract
        self.timeframe = timeframe
        self.bars: List[FuturesBar] = []
        self._df_cache: Optional[pd.DataFrame] = None
    
    def load_yfinance(self, start: str, end: str) -> "DataFeed":
        """Load from Yahoo Finance (continuous contract)"""
        import yfinance as yf
        
        df = yf.download(self.contract, start=start, end=end, interval=self.timeframe)
        df = df[['Open', 'High', 'Low', 'Close', 'Volume']].dropna()
        
        for idx, row in df.iterrows():
            self.bars.append(FuturesBar(
                timestamp=pd.Timestamp(idx),
                open=float(row['Open']),
                high=float(row['High']),
                low=float(row['Low']),
                close=float(row['Close']),
                volume=int(row['Volume']),
            ))
        
        self._df_cache = None  # Invalidate cache
        logger.info(f"Loaded {len(self.bars)} bars for {self.contract}")
        return self
    
    def load_from_alpha_engine(self, df: pd.DataFrame) -> "DataFeed":
        """Load from alpha_engine internal data format"""
        required_cols = ['open', 'high', 'low', 'close', 'volume']
        if not all(c in df.columns for c in required_cols):
            raise ValueError(f"Missing required columns: {required_cols}")
        
        for idx, row in df.iterrows():
            self.bars.append(FuturesBar(
                timestamp=pd.Timestamp(idx),
                open=float(row['open']),
                high=float(row['high']),
                low=float(row['low']),
                close=float(row['close']),
                volume=int(row['volume']),
                open_interest=int(row['open_interest']) if 'open_interest' in row else None,
            ))
        
        self._df_cache = None
        return self
    
    def get_dataframe(self) -> pd.DataFrame:
        """Convert bars to pandas DataFrame"""
        if self._df_cache is not None:
            return self._df_cache
        
        records = [{
            "timestamp": b.timestamp,
            "open": b.open,
            "high": b.high,
            "low": b.low,
            "close": b.close,
            "volume": b.volume,
            "open_interest": b.open_interest,
        } for b in self.bars]
        
        df = pd.DataFrame(records)
        if not df.empty:
            df = df.set_index("timestamp").sort_index()
        
        self._df_cache = df
        return df


class FeatureEngine:
    """
    Production-grade feature engineering for futures
    Integrates with alpha_engine feature pipeline
    """
    
    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()
        self.feature_cols: List[str] = []
    
    def add_volatility_features(self) -> "FeatureEngine":
        """Realized volatility at multiple scales + vol-of-vol"""
        # Log returns
        self.df["log_ret"] = np.log(self.df["close"] / self.df["close"].shift(1))
        
        # Realized volatility (annualized)
        for window in [20, 60, 120]:
            self.df[f"rv_{window}"] = (
                self.df["log_ret"]
                .rolling(window)
                .std() * np.sqrt(252 * 24)  # for hourly bars
            )
            self.feature_cols.append(f"rv_{window}")
        
        # Vol-of-vol: is volatility itself trending?
        self.df["vol_of_vol"] = (
            self.df["rv_20"]
            .rolling(20)
            .std() / self.df["rv_20"].rolling(20).mean()
        )
        self.feature_cols.append("vol_of_vol")
        
        # Vol regime: current vol relative to long-term
        self.df["vol_regime"] = self.df["rv_20"] / self.df["rv_120"]
        self.feature_cols.append("vol_regime")
        
        return self
    
    def add_momentum_features(self) -> "FeatureEngine":
        """Multi-timeframe momentum with regime filtering"""
        for period in [12, 48, 168]:  # 12h, 48h, 1w for hourly bars
            # Price momentum
            self.df[f"mom_{period}"] = (
                self.df["close"] / self.df["close"].shift(period) - 1
            )
            self.feature_cols.append(f"mom_{period}")
            
            # Volume-adjusted momentum
            vol_mean = self.df["volume"].rolling(period).mean()
            vol_ratio = self.df["volume"] / vol_mean
            self.df[f"vol_adj_mom_{period}"] = (
                self.df[f"mom_{period}"] * vol_ratio.clip(0.5, 2.0)
            )
            self.feature_cols.append(f"vol_adj_mom_{period}")
        
        # Momentum acceleration
        self.df["mom_accel"] = self.df["mom_12"] - self.df["mom_48"]
        self.feature_cols.append("mom_accel")
        
        return self
    
    def add_mean_reversion_features(self) -> "FeatureEngine":
        """Z-score based mean reversion"""
        for window in [20, 60]:
            mean = self.df["close"].rolling(window).mean()
            std = self.df["close"].rolling(window).std()
            self.df[f"zscore_{window}"] = (self.df["close"] - mean) / std
            self.feature_cols.append(f"zscore_{window}")
        
        # Bollinger squeeze: are bands narrowing?
        mean = self.df["close"].rolling(20).mean()
        std = self.df["close"].rolling(20).std()
        bb_upper = mean + 2 * std
        bb_lower = mean - 2 * std
        self.df["bb_width"] = (bb_upper - bb_lower) / mean
        self.feature_cols.append("bb_width")
        
        return self
    
    def add_microstructure_features(self) -> "FeatureEngine":
        """Proxies for order flow and liquidity"""
        # Volume rate of change
        self.df["vol_roc"] = (
            self.df["volume"] / self.df["volume"].rolling(20).mean()
        )
        self.feature_cols.append("vol_roc")
        
        # True range and ATR
        self.df["true_range"] = np.maximum(
            self.df["high"] - self.df["low"],
            np.maximum(
                abs(self.df["high"] - self.df["close"].shift(1)),
                abs(self.df["low"] - self.df["close"].shift(1))
            )
        )
        self.df["atr_14"] = self.df["true_range"].rolling(14).mean()
        self.feature_cols.append("atr_14")
        
        # Range ratio
        self.df["range_ratio"] = (
            (self.df["high"] - self.df["low"]) / self.df["atr_14"]
        )
        self.feature_cols.append("range_ratio")
        
        return self
    
    def add_futures_specific_features(self) -> "FeatureEngine":
        """Futures-specific features (COT, term structure placeholders)"""
        # Placeholder for COT data integration
        self.df["cot_signal"] = 0  # To be populated from COT pipeline
        self.feature_cols.append("cot_signal")
        
        # Term structure proxy (if front/back month data available)
        if "front_month" in self.df.columns and "back_month" in self.df.columns:
            self.df["roll_yield"] = (
                (self.df["front_month"] - self.df["back_month"]) /
                self.df["front_month"]
            )
            self.feature_cols.append("roll_yield")
        
        return self
    
    def build(self) -> pd.DataFrame:
        """Return DataFrame with all features"""
        return self.df
    
    def get_feature_columns(self) -> List[str]:
        """Return list of feature column names"""
        return self.feature_cols


class SignalModel(ABC):
    """Abstract base class for signal models"""
    
    @abstractmethod
    def fit(self, df: pd.DataFrame, feature_cols: List[str]):
        """Train the model"""
        pass
    
    @abstractmethod
    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        """Generate predictions"""
        pass
    
    @abstractmethod
    def get_name(self) -> str:
        """Return model name"""
        pass


class RegimeSwitchingModel(SignalModel):
    """
    Rule-based regime detection:
    - High vol + trending momentum → momentum strategy
    - Low vol + range-bound → mean reversion strategy
    - Transition periods → stay flat
    """
    
    def __init__(
        self,
        vol_threshold_high: float = 1.3,
        vol_threshold_low: float = 0.7,
        momentum_threshold: float = 0.02,
        zscore_threshold: float = 2.0,
    ):
        self.vol_threshold_high = vol_threshold_high
        self.vol_threshold_low = vol_threshold_low
        self.momentum_threshold = momentum_threshold
        self.zscore_threshold = zscore_threshold
        self.name = "regime_switching"
    
    def fit(self, df: pd.DataFrame, feature_cols: List[str]):
        """Calibrate thresholds from data"""
        self.vol_threshold_high = df["vol_regime"].quantile(0.7)
        self.vol_threshold_low = df["vol_regime"].quantile(0.3)
        self.momentum_threshold = df["mom_48"].abs().quantile(0.75)
        logger.info(f"Calibrated thresholds: vol_high={self.vol_threshold_high:.3f}, "
                   f"vol_low={self.vol_threshold_low:.3f}, mom={self.momentum_threshold:.3f}")
    
    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        signals = pd.DataFrame(index=df.index)
        signals["direction"] = 0
        signals["confidence"] = 0.0
        signals["strategy"] = "flat"
        
        # Regime masks
        high_vol = df["vol_regime"] > self.vol_threshold_high
        low_vol = df["vol_regime"] < self.vol_threshold_low
        strong_mom = df["mom_48"].abs() > self.momentum_threshold
        extreme_zscore = df["zscore_20"].abs() > self.zscore_threshold
        
        # MOMENTUM REGIME
        mom_mask = high_vol & strong_mom
        signals.loc[mom_mask, "direction"] = np.sign(df.loc[mom_mask, "mom_48"])
        signals.loc[mom_mask, "confidence"] = (
            df.loc[mom_mask, "mom_48"].abs() / self.momentum_threshold * 0.7
        ).clip(0, 0.85)
        signals.loc[mom_mask, "strategy"] = "momentum"
        
        # MEAN REVERSION REGIME
        mr_mask = low_vol & extreme_zscore
        signals.loc[mr_mask, "direction"] = -np.sign(df.loc[mr_mask, "zscore_20"])
        signals.loc[mr_mask, "confidence"] = (
            df.loc[mr_mask, "zscore_20"].abs() / self.zscore_threshold * 0.6
        ).clip(0, 0.75)
        signals.loc[mr_mask, "strategy"] = "mean_reversion"
        
        return signals
    
    def get_name(self) -> str:
        return self.name


class GradientBoostedModel(SignalModel):
    """
    ML approach: predict forward return sign and magnitude
    Uses calibrated probabilities for confidence
    """
    
    def __init__(
        self,
        forward_bars: int = 12,
        threshold_long: float = 0.58,
        threshold_short: float = 0.42,
    ):
        self.forward_bars = forward_bars
        self.threshold_long = threshold_long
        self.threshold_short = threshold_short
        self.model = None
        self.feature_cols: List[str] = []
        self.name = "gradient_boosted"
    
    def fit(self, df: pd.DataFrame, feature_cols: List[str]):
        from sklearn.ensemble import GradientBoostingClassifier
        from sklearn.calibration import CalibratedClassifierCV
        
        self.feature_cols = feature_cols
        
        # Create forward return target
        df = df.copy()
        df["fwd_ret"] = df["close"].shift(-self.forward_bars) / df["close"] - 1
        df["target"] = (df["fwd_ret"] > 0).astype(int)
        
        # Drop NaN rows
        valid = df.dropna(subset=feature_cols + ["target"])
        X = valid[feature_cols].values
        y = valid["target"].values
        
        # Time-series split (never random split for time series)
        split = int(len(X) * 0.7)
        X_train, y_train = X[:split], y[:split]
        
        logger.info(f"Training GBM on {len(X_train)} samples, "
                   f"testing on {len(X) - split} samples")
        
        base_model = GradientBoostingClassifier(
            n_estimators=200,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.8,
            min_samples_leaf=50,  # Heavy regularization
        )
        
        # Calibrate probabilities
        self.model = CalibratedClassifierCV(base_model, cv=3, method="isotonic")
        self.model.fit(X_train, y_train)
        
        # Quick validation
        if len(X) > split:
            X_test = X[split:]
            y_test = y[split:]
            accuracy = self.model.score(X_test, y_test)
            logger.info(f"Test accuracy: {accuracy:.3f}")
    
    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        signals = pd.DataFrame(index=df.index)
        signals["confidence"] = 0.0
        signals["direction"] = 0
        
        valid = df.dropna(subset=self.feature_cols)
        if len(valid) == 0:
            return signals
        
        probs = self.model.predict_proba(valid[self.feature_cols].values)[:, 1]
        
        signals.loc[valid.index, "long_prob"] = probs
        signals.loc[valid.index, "direction"] = np.where(
            probs > self.threshold_long, 1,
            np.where(probs < self.threshold_short, -1, 0)
        )
        signals.loc[valid.index, "confidence"] = np.where(
            probs > self.threshold_long, probs,
            np.where(probs < self.threshold_short, 1 - probs, 0)
        )
        signals["strategy"] = "ml_gradient_boosting"
        
        return signals
    
    def get_name(self) -> str:
        return self.name


class RiskManager:
    """
    Calibrates TP/SL based on:
    1. Current realized volatility
    2. Signal confidence
    3. Expected holding period
    4. Maximum acceptable loss per trade
    """
    
    def __init__(self, max_risk_per_trade: float = 0.01):
        self.max_risk = max_risk_per_trade
    
    def calibrate_levels(
        self,
        entry_price: float,
        direction: Direction,
        confidence: float,
        current_vol: float,
        atr: float,
        holding_period_bars: int,
        strategy: str,
    ) -> tuple[float, float, float]:
        """
        Returns (take_profit, stop_loss, position_size_fraction)
        """
        # Convert annualized vol to per-bar vol
        bars_per_year = 252 * 24
        bar_vol = current_vol / np.sqrt(bars_per_year)
        
        # Expected move over holding period
        expected_move = bar_vol * np.sqrt(holding_period_bars) * entry_price
        
        # Base TP/SL multipliers by strategy type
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
        
        tp_distance = expected_move * tp_mult
        sl_distance = expected_move * sl_mult
        
        # Use ATR as floor
        sl_distance = max(sl_distance, 1.5 * atr)
        
        # Apply direction
        if direction == Direction.LONG:
            take_profit = entry_price + tp_distance
            stop_loss = entry_price - sl_distance
        else:
            take_profit = entry_price - tp_distance
            stop_loss = entry_price + sl_distance
        
        # Position sizing
        risk_fraction = self.max_risk / (sl_distance / entry_price)
        position_size = min(risk_fraction, 0.1)  # Cap at 10%
        
        return take_profit, stop_loss, position_size
    
    def generate_signal(
        self,
        timestamp: pd.Timestamp,
        contract: str,
        direction: Direction,
        entry_price: float,
        confidence: float,
        current_vol: float,
        atr: float,
        holding_period_bars: int,
        strategy: str,
    ) -> Optional[Signal]:
        """Generate complete signal with risk management"""
        
        if direction == Direction.FLAT:
            return None
        
        tp, sl, size = self.calibrate_levels(
            entry_price, direction, confidence,
            current_vol, atr, holding_period_bars, strategy
        )
        
        risk = abs(entry_price - sl)
        reward = abs(tp - entry_price)
        rr_ratio = reward / risk if risk > 0 else 0
        
        # Only take trades with R:R >= 1.5
        if rr_ratio < 1.5:
            return None
        
        return Signal(
            timestamp=timestamp,
            contract=contract,
            direction=direction,
            entry_price=entry_price,
            take_profit=tp,
            stop_loss=sl,
            confidence=confidence,
            holding_period=holding_period_bars,
            risk_reward=rr_ratio,
            metadata={
                "strategy": strategy,
                "vol_at_entry": current_vol,
                "atr_at_entry": atr,
                "position_size": size,
            }
        )


class FuturesSignalSystem:
    """
    Main futures signal system
    Integrates data, features, models, and risk management
    """
    
    def __init__(self, contract: str, timeframe: str = "1h"):
        self.contract = contract
        self.timeframe = timeframe
        self.data_feed = DataFeed(contract, timeframe)
        self.models: List[SignalModel] = []
        self.risk_mgr = RiskManager(max_risk_per_trade=0.01)
        self.feature_engine: Optional[FeatureEngine] = None
    
    def add_model(self, model: SignalModel) -> "FuturesSignalSystem":
        """Add a signal model to the ensemble"""
        self.models.append(model)
        return self
    
    def load_data(self, start: str, end: str) -> "FuturesSignalSystem":
        """Load historical data"""
        self.data_feed.load_yfinance(start, end)
        return self
    
    def engineer_features(self) -> "FuturesSignalSystem":
        """Build feature set"""
        df = self.data_feed.get_dataframe()
        self.feature_engine = FeatureEngine(df)
        self.feature_engine = (
            self.feature_engine
            .add_volatility_features()
            .add_momentum_features()
            .add_mean_reversion_features()
            .add_microstructure_features()
            .add_futures_specific_features()
        )
        return self
    
    def fit_models(self) -> "FuturesSignalSystem":
        """Train all models"""
        if self.feature_engine is None:
            raise ValueError("Must call engineer_features() first")
        
        df = self.feature_engine.build()
        feature_cols = self.feature_engine.get_feature_columns()
        
        for model in self.models:
            logger.info(f"Fitting model: {model.get_name()}")
            model.fit(df, feature_cols)
        
        return self
    
    def generate_signals(self) -> List[Signal]:
        """Generate trading signals from all models"""
        if self.feature_engine is None:
            raise ValueError("Must call engineer_features() first")
        
        df = self.feature_engine.build()
        all_signals = []
        
        for model in self.models:
            preds = model.predict(df)
            
            for idx, row in preds.iterrows():
                if row["direction"] == 0:
                    continue
                
                bar = df.loc[idx]
                direction = Direction.LONG if row["direction"] == 1 else Direction.SHORT
                
                sig = self.risk_mgr.generate_signal(
                    timestamp=idx,
                    contract=self.contract,
                    direction=direction,
                    entry_price=bar["close"],
                    confidence=row["confidence"],
                    current_vol=bar.get("rv_20", 0.2),
                    atr=bar.get("atr_14", bar["close"] * 0.01),
                    holding_period_bars=12,
                    strategy=row.get("strategy", "unknown"),
                )
                
                if sig and sig.is_valid:
                    all_signals.append(sig)
        
        # Deduplicate
        return self._deduplicate(all_signals)
    
    def _deduplicate(self, signals: List[Signal]) -> List[Signal]:
        """Remove duplicate signals within 2-bar window"""
        if not signals:
            return []
        
        signals.sort(key=lambda s: s.timestamp)
        deduped = [signals[0]]
        
        for s in signals[1:]:
            last = deduped[-1]
            time_diff = (s.timestamp - last.timestamp).total_seconds() / 3600
            if time_diff > 2 or s.direction != last.direction:
                deduped.append(s)
        
        return deduped
    
    def run_full_pipeline(self, start: str, end: str) -> List[Signal]:
        """Execute complete pipeline"""
        return (
            self.load_data(start, end)
            .engineer_features()
            .fit_models()
            .generate_signals()
        )


# Export main classes
__all__ = [
    "Direction",
    "FuturesBar",
    "Signal",
    "DataFeed",
    "FeatureEngine",
    "SignalModel",
    "RegimeSwitchingModel",
    "GradientBoostedModel",
    "RiskManager",
    "FuturesSignalSystem",
]
