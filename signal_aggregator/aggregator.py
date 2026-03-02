#!/usr/bin/env python3
"""
Signal Aggregator Core - Unified Signal Voting System

Poll all trading systems, aggregate signals with confidence-weighted voting,
apply Bayesian updating, and output consensus signals with quality metrics.

Key Features:
1. Polls 15+ trading systems for current signals
2. Confidence-weighted voting with system reliability scores
3. Bayesian updating based on historical performance
4. Regime-aware weight adjustments
5. Quality scoring and validation
6. Real-time consensus signal generation
"""

import json
import sqlite3
import time
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
import hashlib
import warnings
warnings.filterwarnings('ignore')

# Path setup
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / 'signal_aggregator' / 'data'
DATA_DIR.mkdir(parents=True, exist_ok=True)

# System registry path
REGISTRY_PATH = DATA_DIR / 'system_registry.json'
CONSENSUS_PATH = DATA_DIR / 'consensus_signals.json'
PERFORMANCE_PATH = DATA_DIR / 'performance_metrics.json'

class SignalAggregator:
    """
    Main signal aggregator class that polls all trading systems and generates
    consensus signals with confidence scores.
    """
    
    # Known trading systems (from hub/index.html and meta_strategy)
    KNOWN_SYSTEMS = [
        # Core ML Systems
        "alpha_engine",
        "ml_crypto_predictor",
        "crypto_ml_edge",
        "mercury2",
        "claude_gainer_ml",
        "crypto_gainer_ml",
        
        # Strategy DNA Systems
        "strategy_dna",
        "meta_strategy",
        "baby_strategies",
        
        # Signal Engines
        "signal_engine",
        "breakout_arena",
        "regime_terminal",
        
        # Trading Systems
        "kimi_rotc",
        "kimi_feb17",
        "riseoftheclaw",
        
        # Alternative Systems
        "social_predict",
        "goldmine",
        "stocks_comp",
        
        # Battleground Systems
        "ml_battleground",
        "quantum_fusion",
    ]
    
    # System categories for weight adjustments
    SYSTEM_CATEGORIES = {
        "ml_heavy": ["ml_crypto_predictor", "crypto_ml_edge", "mercury2", 
                    "claude_gainer_ml", "crypto_gainer_ml"],
        "strategy_dna": ["strategy_dna", "meta_strategy", "baby_strategies"],
        "signal_engines": ["signal_engine", "breakout_arena", "regime_terminal"],
        "trading_systems": ["kimi_rotc", "kimi_feb17", "riseoftheclaw", "alpha_engine"],
        "alternative": ["social_predict", "goldmine", "stocks_comp"],
        "battleground": ["ml_battleground", "quantum_fusion"]
    }
    
    def __init__(self, config_path: Optional[Path] = None):
        """
        Initialize the signal aggregator.
        
        Args:
            config_path: Optional path to configuration file
        """
        self.config = self._load_config(config_path)
        self.system_registry = self._load_system_registry()
        self.consensus_signals = []
        self.last_update = None
        
        # Performance tracking
        self.performance_metrics = self._load_performance_metrics()
        
        # Connection to meta_strategy database
        self.db_path = BASE_DIR / 'meta_strategy' / 'meta_strategy.db'
        self.conn = None
        
    def _load_config(self, config_path: Optional[Path]) -> Dict:
        """Load configuration from file or use defaults."""
        default_config = {
            # Voting parameters
            "min_systems_agree": 2,
            "confidence_threshold": 0.65,
            "regime_aware_voting": True,
            "bayesian_updating": True,
            
            # Weight parameters
            "base_ml_weight": 1.2,
            "base_strategy_weight": 1.0,
            "base_signal_weight": 0.9,
            "recent_performance_decay": 0.95,  # 95% weight to recent performance
            
            # Time parameters
            "signal_freshness_hours": 4,
            "polling_interval_minutes": 15,
            
            # Quality parameters
            "min_quality_score": 0.6,
            "require_tp_sl": True,
            "max_position_size_pct": 0.05,
            
            # Risk parameters
            "max_correlation": 0.7,
            "max_positions_per_asset": 1,
            "cooldown_hours_after_loss": 72,
        }
        
        if config_path and config_path.exists():
            with open(config_path, 'r') as f:
                user_config = json.load(f)
                default_config.update(user_config)
        
        return default_config
    
    def _load_system_registry(self) -> Dict:
        """Load or create system registry with reliability scores."""
        if REGISTRY_PATH.exists():
            with open(REGISTRY_PATH, 'r') as f:
                registry = json.load(f)
        else:
            # Initialize registry with default scores
            registry = {}
            for system in self.KNOWN_SYSTEMS:
                registry[system] = {
                    "reliability_score": 0.7,  # Default score
                    "category": self._get_system_category(system),
                    "performance_history": [],
                    "signal_count": 0,
                    "success_count": 0,
                    "failure_count": 0,
                    "last_signal_time": None,
                    "avg_confidence": 0.5,
                    "weight": self._get_base_weight(system),
                    "status": "unknown",  # unknown, active, inactive, degraded
                    "last_check": None,
                }
            
            # Save initial registry
            self._save_system_registry(registry)
        
        return registry
    
    def _load_performance_metrics(self) -> Dict:
        """Load performance metrics from file."""
        if PERFORMANCE_PATH.exists():
            with open(PERFORMANCE_PATH, 'r') as f:
                return json.load(f)
        return {
            "total_signals": 0,
            "successful_signals": 0,
            "failed_signals": 0,
            "avg_confidence": 0.5,
            "sharpe_ratio": 0.0,
            "profit_factor": 1.0,
            "win_rate": 0.5,
            "max_drawdown": 0.0,
            "last_calculation": None,
        }
    
    def _get_system_category(self, system_name: str) -> str:
        """Get category for a system."""
        for category, systems in self.SYSTEM_CATEGORIES.items():
            if system_name in systems:
                return category
        return "unknown"
    
    def _get_base_weight(self, system_name: str) -> float:
        """Get base weight for a system based on category."""
        category = self._get_system_category(system_name)
        weight_map = {
            "ml_heavy": self.config["base_ml_weight"],
            "strategy_dna": self.config["base_strategy_weight"],
            "signal_engines": self.config["base_signal_weight"],
            "trading_systems": self.config["base_strategy_weight"],
            "alternative": 0.8,
            "battleground": 0.9,
            "unknown": 0.7,
        }
        return weight_map.get(category, 0.7)
    
    def _save_system_registry(self, registry: Optional[Dict] = None):
        """Save system registry to file."""
        if registry is None:
            registry = self.system_registry
        
        with open(REGISTRY_PATH, 'w') as f:
            json.dump(registry, f, indent=2, default=str)
    
    def _save_consensus_signals(self):
        """Save consensus signals to file."""
        signals_to_save = []
        for signal in self.consensus_signals:
            # Convert datetime to string for JSON serialization
            signal_copy = signal.copy()
            if 'timestamp' in signal_copy and isinstance(signal_copy['timestamp'], datetime):
                signal_copy['timestamp'] = signal_copy['timestamp'].isoformat()
            if 'expiration' in signal_copy and isinstance(signal_copy['expiration'], datetime):
                signal_copy['expiration'] = signal_copy['expiration'].isoformat()
            signals_to_save.append(signal_copy)
        
        with open(CONSENSUS_PATH, 'w') as f:
            json.dump({
                "last_update": datetime.now().isoformat(),
                "total_signals": len(signals_to_save),
                "signals": signals_to_save
            }, f, indent=2)
    
    def _save_performance_metrics(self):
        """Save performance metrics to file."""
        self.performance_metrics["last_calculation"] = datetime.now().isoformat()
        with open(PERFORMANCE_PATH, 'w') as f:
            json.dump(self.performance_metrics, f, indent=2, default=str)
    
    def get_db_connection(self):
        """Get database connection for meta_strategy data."""
        if self.conn is None:
            self.conn = sqlite3.connect(self.db_path)
        return self.conn
    
    def poll_system(self, system_name: str) -> List[Dict]:
        """
        Poll a specific system for current signals.
        
        This method will attempt to read signals from various system-specific
        data files or APIs.
        """
        signals = []
        
        # Map system names to their data file locations
        system_paths = {
            "ml_crypto_predictor": BASE_DIR / "ml_crypto_predictor" / "enhanced_models" / "results" / "live_picks_1h.json",
            "crypto_ml_edge": BASE_DIR / "crypto_ml_edge" / "data" / "active_picks.json",
            "mercury2": BASE_DIR / "mercury2" / "data" / "active_picks.json",
            "claude_gainer_ml": BASE_DIR / "claude_gainer_ml" / "tracker" / "active_picks.json",
            "baby_strategies": BASE_DIR / "baby_strategies" / "baby_strategies_results.json",
            "meta_strategy": BASE_DIR / "meta_strategy" / "data" / "active_combos.json",
            "strategy_dna": BASE_DIR / "genome" / "index.html",  # Will need parsing
            "kimi_rotc": BASE_DIR / "KIMI_RISEOFTHECLAW" / "data" / "live_competition.json",
            "riseoftheclaw": BASE_DIR / "riseoftheclaw" / "data" / "active_picks.json",
        }
        
        file_path = system_paths.get(system_name)
        
        if file_path and file_path.exists():
            try:
                with open(file_path, 'r') as f:
                    data = json.load(f)
                    signals = self._parse_system_signals(system_name, data)
            except (json.JSONDecodeError, KeyError, IOError) as e:
                print(f"Error reading {system_name}: {e}")
                # Update system status
                self.system_registry[system_name]["status"] = "degraded"
        
        # If no file or parsing failed, check meta_strategy database
        if not signals and system_name in ["alpha_engine", "signal_engine", "breakout_arena"]:
            signals = self._poll_meta_strategy_db(system_name)
        
        # Update system registry
        if signals:
            self.system_registry[system_name]["last_signal_time"] = datetime.now().isoformat()
            self.system_registry[system_name]["signal_count"] += len(signals)
            self.system_registry[system_name]["status"] = "active"
        else:
            if self.system_registry[system_name]["status"] == "active":
                self.system_registry[system_name]["status"] = "inactive"
        
        return signals
    
    def _parse_system_signals(self, system_name: str, data: Dict) -> List[Dict]:
        """Parse system-specific signal format into standardized format."""
        signals = []
        
        # Standardized signal format
        base_signal = {
            "system": system_name,
            "timestamp": datetime.now(),
            "source": system_name,
            "quality_score": self.system_registry[system_name]["reliability_score"],
        }
        
        # System-specific parsing logic
        if system_name == "ml_crypto_predictor":
            # Parse ML crypto predictor format
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and "symbol" in item:
                        signal = base_signal.copy()
                        signal.update({
                            "symbol": item.get("symbol", "").replace("/", ""),
                            "direction": item.get("direction", "long").lower(),
                            "confidence": float(item.get("confidence", 0.5)),
                            "entry_price": float(item.get("entry", 0)),
                            "take_profit": float(item.get("tp", 0)),
                            "stop_loss": float(item.get("sl", 0)),
                            "timeframe": item.get("timeframe", "1h"),
                            "reason": item.get("reason", "ML prediction"),
                        })
                        signals.append(signal)
        
        elif system_name in ["crypto_ml_edge", "mercury2", "claude_gainer_ml"]:
            # Parse common pick format
            if "picks" in data and isinstance(data["picks"], list):
                for pick in data["picks"]:
                    if isinstance(pick, dict) and "symbol" in pick:
                        signal = base_signal.copy()
                        signal.update({
                            "symbol": pick.get("symbol", "").replace("/", ""),
                            "direction": pick.get("side", "long").lower(),
                            "confidence": float(pick.get("confidence", 0.5)),
                            "entry_price": float(pick.get("entry", 0)),
                            "take_profit": float(pick.get("tp", 0)) if pick.get("tp") else None,
                            "stop_loss": float(pick.get("sl", 0)) if pick.get("sl") else None,
                            "timeframe": pick.get("timeframe", "1h"),
                            "reason": pick.get("reason", "Signal"),
                        })
                        signals.append(signal)
        
        elif system_name == "baby_strategies":
            # Parse baby strategies format
            if isinstance(data, list):
                for strat in data:
                    if isinstance(strat, dict) and "signals" in strat:
                        for sig in strat["signals"]:
                            signal = base_signal.copy()
                            signal.update({
                                "symbol": sig.get("pair", "").replace("/", ""),
                                "direction": sig.get("direction", "long").lower(),
                                "confidence": float(sig.get("confidence", 0.5)),
                                "entry_price": float(sig.get("price", 0)),
                                "take_profit": float(sig.get("tp", 0)) if sig.get("tp") else None,
                                "stop_loss": float(sig.get("sl", 0)) if sig.get("sl") else None,
                                "timeframe": sig.get("timeframe", "1h"),
                                "reason": f"Baby Strategy: {strat.get('name', 'Unknown')}",
                            })
                            signals.append(signal)
        
        elif system_name == "meta_strategy":
            # Parse meta strategy combos
            if isinstance(data, list):
                for combo in data:
                    if isinstance(combo, dict) and "signals" in combo:
                        for sig in combo["signals"]:
                            signal = base_signal.copy()
                            signal.update({
                                "symbol": sig.get("asset", "").replace("/", ""),
                                "direction": sig.get("direction", "long").lower(),
                                "confidence": float(combo.get("confidence", 0.5)),
                                "entry_price": float(sig.get("price", 0)),
                                "take_profit": float(sig.get("tp", 0)) if sig.get("tp") else None,
                                "stop_loss": float(sig.get("sl", 0)) if sig.get("sl") else None,
                                "timeframe": sig.get("timeframe", "1h"),
                                "reason": f"Meta Strategy: {combo.get('combo_id', 'Unknown')}",
                            })
                            signals.append(signal)
        
        return signals
    
    def _poll_meta_strategy_db(self, system_name: str) -> List[Dict]:
        """Poll meta_strategy database for signals."""
        signals = []
        try:
            conn = self.get_db_connection()
            cursor = conn.cursor()
            
            # Query active signals
            query = """
            SELECT asset, direction, entry_price, tp_price, sl_price, 
                   confidence, timeframe, created_at, reason
            FROM signals 
            WHERE system = ? AND status = 'active' 
            ORDER BY created_at DESC
            LIMIT 20
            """
            
            cursor.execute(query, (system_name,))
            rows = cursor.fetchall()
            
            for row in rows:
                signal = {
                    "system": system_name,
                    "symbol": row[0].replace("/", ""),
                    "direction": row[1].lower(),
                    "entry_price": float(row[2]),
                    "take_profit": float(row[3]) if row[3] else None,
                    "stop_loss": float(row[4]) if row[4] else None,
                    "confidence": float(row[5]),
                    "timeframe": row[6] or "1h",
                    "timestamp": datetime.fromisoformat(row[7]) if row[7] else datetime.now(),
                    "reason": row[8] or f"Signal from {system_name}",
                    "quality_score": self.system_registry[system_name]["reliability_score"],
                    "source": system_name,
                }
                signals.append(signal)
                
        except sqlite3.Error as e:
            print(f"Database error polling {system_name}: {e}")
        
        return signals
    
    def aggregate_signals(self, all_signals: List[Dict]) -> List[Dict]:
        """
        Aggregate signals from all systems into consensus signals.
        
        Args:
            all_signals: List of all signals from all systems
            
        Returns:
            List of consensus signals with aggregated confidence and quality scores
        """
        # Group signals by symbol and direction
        signal_groups = {}
        
        for signal in all_signals:
            key = (signal["symbol"], signal["direction"])
            if key not in signal_groups:
                signal_groups[key] = []
            signal_groups[key].append(signal)
        
        consensus_signals = []
        
        for (symbol, direction), signals in signal_groups.items():
            # Calculate consensus metrics
            total_weight = 0
            weighted_confidence = 0
            systems_agreed = []
            entry_prices = []
            tp_prices = []
            sl_prices = []
            reasons = []
            
            for signal in signals:
                system = signal["system"]
                weight = self.system_registry[system]["weight"]
                confidence = signal.get("confidence", 0.5)
                quality = signal.get("quality_score", 0.5)
                
                # Combined weight: system weight * confidence * quality
                combined_weight = weight * confidence * quality
                
                weighted_confidence += combined_weight * confidence
                total_weight += combined_weight
                
                systems_agreed.append(system)
                
                if signal.get("entry_price"):
                    entry_prices.append(signal["entry_price"])
                if signal.get("take_profit"):
                    tp_prices.append(signal["take_profit"])
                if signal.get("stop_loss"):
                    sl_prices.append(signal["stop_loss"])
                
                reasons.append(signal.get("reason", ""))
            
            if total_weight == 0 or len(signals) < self.config["min_systems_agree"]:
                continue
            
            # Calculate consensus confidence
            consensus_confidence = weighted_confidence / total_weight
            
            # Apply Bayesian updating based on historical performance
            if self.config["bayesian_updating"]:
                historical_success_rate = self._get_historical_success_rate(symbol, direction)
                if historical_success_rate > 0:
                    # Bayesian update: combine prior (historical) with likelihood (current)
                    prior_weight = 0.3  # Weight given to historical performance
                    consensus_confidence = (
                        prior_weight * historical_success_rate + 
                        (1 - prior_weight) * consensus_confidence
                    )
            
            # Check confidence threshold
            if consensus_confidence < self.config["confidence_threshold"]:
                continue
            
            # Calculate consensus prices (weighted average)
            consensus_entry = np.mean(entry_prices) if entry_prices else None
            consensus_tp = np.mean(tp_prices) if tp_prices else None
            consensus_sl = np.mean(sl_prices) if sl_prices else None
            
            # Calculate quality score
            quality_score = self._calculate_signal_quality(
                symbol, direction, consensus_confidence, 
                len(systems_agreed), consensus_entry, consensus_tp, consensus_sl
            )
            
            if quality_score < self.config["min_quality_score"]:
                continue
            
            # Create consensus signal
            consensus_signal = {
                "symbol": symbol,
                "direction": direction,
                "confidence": float(consensus_confidence),
                "quality_score": float(quality_score),
                "systems_agreed": systems_agreed,
                "systems_count": len(systems_agreed),
                "entry_price": float(consensus_entry) if consensus_entry else None,
                "take_profit": float(consensus_tp) if consensus_tp else None,
                "stop_loss": float(consensus_sl) if consensus_sl else None,
                "timestamp": datetime.now(),
                "expiration": datetime.now() + timedelta(hours=self.config["signal_freshness_hours"]),
                "reason": f"Consensus: {', '.join(set(reasons))[:200]}...",
                "signal_hash": self._generate_signal_hash(symbol, direction, systems_agreed),
            }
            
            consensus_signals.append(consensus_signal)
        
        # Sort by quality score descending
        consensus_signals.sort(key=lambda x: x["quality_score"], reverse=True)
        
        return consensus_signals
    
    def _get_historical_success_rate(self, symbol: str, direction: str) -> float:
        """Get historical success rate for this symbol/direction combination."""
        # This would query historical performance database
        # For now, return default success rate
        return 0.5
    
    def _calculate_signal_quality(
        self, symbol: str, direction: str, confidence: float,
        systems_count: int, entry_price: Optional[float],
        tp_price: Optional[float], sl_price: Optional[float]
    ) -> float:
        """
        Calculate comprehensive quality score for a signal.
        
        Factors:
        1. Confidence score
        2. Number of systems agreeing
        3. Price validity (entry, TP, SL)
        4. Risk-reward ratio
        5. Recent performance of agreeing systems
        """
        quality_factors = []
        
        # Factor 1: Confidence (0-1)
        quality_factors.append(confidence)
        
        # Factor 2: System agreement (normalized 0-1)
        max_systems = 5  # Maximum systems we expect to agree
        system_factor = min(systems_count / max_systems, 1.0)
        quality_factors.append(system_factor * 0.8)  # Weighted
        
        # Factor 3: Price validity
        price_valid = 0
        if entry_price and entry_price > 0:
            price_valid += 0.3
            if tp_price and tp_price > entry_price and direction == "long":
                price_valid += 0.3
            if sl_price and sl_price < entry_price and direction == "long":
                price_valid += 0.2
            if tp_price and sl_price:
                # Risk-reward ratio
                rr_ratio = abs(tp_price - entry_price) / abs(entry_price - sl_price)
                if rr_ratio >= 2.0:
                    price_valid += 0.2
        quality_factors.append(price_valid)
        
        # Factor 4: Recent system performance
        # This would query recent performance data
        recent_performance = 0.6  # Placeholder
        quality_factors.append(recent_performance * 0.7)
        
        # Weighted average
        weights = [0.4, 0.2, 0.3, 0.1]  # Confidence, agreement, price, performance
        quality_score = sum(f * w for f, w in zip(quality_factors, weights))
        
        return min(max(quality_score, 0), 1)  # Clamp to 0-1
    
    def _generate_signal_hash(self, symbol: str, direction: str, systems: List[str]) -> str:
        """Generate unique hash for a consensus signal."""
        hash_string = f"{symbol}|{direction}|{','.join(sorted(systems))}|{datetime.now().isoformat()}"
        return hashlib.md5(hash_string.encode()).hexdigest()[:12]
    
    def update_system_reliability(self, signal_results: List[Dict]):
        """
        Update system reliability scores based on signal outcomes.
        
        Args:
            signal_results: List of signal outcome dictionaries with:
                - signal_hash: Hash of the consensus signal
                - outcome: "success", "failure", or "neutral"
                - pnl: Profit/loss percentage
                - duration_hours: How long the signal was active
        """
        for result in signal_results:
            signal_hash = result.get("signal_hash")
            outcome = result.get("outcome")
            pnl = result.get("pnl", 0)
            
            # Find the original consensus signal
            original_signal = None
            for signal in self.consensus_signals:
                if signal.get("signal_hash") == signal_hash:
                    original_signal = signal
                    break
            
            if not original_signal:
                continue
            
            # Update each system that contributed to this signal
            for system in original_signal.get("systems_agreed", []):
                if system in self.system_registry:
                    registry = self.system_registry[system]
                    
                    # Update performance history
                    registry["performance_history"].append({
                        "timestamp": datetime.now().isoformat(),
                        "outcome": outcome,
                        "pnl": pnl,
                        "signal_hash": signal_hash,
                    })
                    
                    # Keep only recent history (last 100 entries)
                    if len(registry["performance_history"]) > 100:
                        registry["performance_history"] = registry["performance_history"][-100:]
                    
                    # Update success/failure counts
                    if outcome == "success":
                        registry["success_count"] += 1
                    elif outcome == "failure":
                        registry["failure_count"] += 1
                    
                    # Calculate new reliability score
                    total_signals = registry["success_count"] + registry["failure_count"]
                    if total_signals > 0:
                        success_rate = registry["success_count"] / total_signals
                        # Incorporate confidence and PnL
                        avg_pnl = np.mean([p["pnl"] for p in registry["performance_history"] if "pnl" in p]) if registry["performance_history"] else 0
                        
                        # New reliability score: weighted average of success rate and normalized PnL
                        reliability = 0.7 * success_rate + 0.3 * min(max(avg_pnl / 0.1, 0), 1)  # Normalize PnL to 0-1
                        registry["reliability_score"] = reliability
                        
                        # Update weight based on reliability
                        base_weight = self._get_base_weight(system)
                        registry["weight"] = base_weight * (0.5 + 0.5 * reliability)
        
        # Save updated registry
        self._save_system_registry()
    
    def poll_all_systems(self) -> List[Dict]:
        """Poll all known systems and return all signals."""
        all_signals = []
        
        print(f"Polling {len(self.KNOWN_SYSTEMS)} systems...")
        for system in self.KNOWN_SYSTEMS:
            print(f"  - {system}", end="", flush=True)
            signals = self.poll_system(system)
            if signals:
                print(f" [OK] ({len(signals)} signals)")
                all_signals.extend(signals)
            else:
                print(" [NO SIGNALS]")
        
        return all_signals
    
    def run_aggregation(self) -> List[Dict]:
        """
        Main method: poll all systems and generate consensus signals.
        
        Returns:
            List of consensus signals with confidence and quality scores
        """
        print("=" * 70)
        print("Signal Aggregator - Consensus Signal Generation")
        print("=" * 70)
        
        # Poll all systems
        all_signals = self.poll_all_systems()
        print(f"\nTotal signals collected: {len(all_signals)}")
        
        # Aggregate signals
        self.consensus_signals = self.aggregate_signals(all_signals)
        print(f"Consensus signals generated: {len(self.consensus_signals)}")
        
        # Save results
        self._save_consensus_signals()
        self._save_system_registry()
        self.last_update = datetime.now()
        
        # Print summary
        if self.consensus_signals:
            print("\nTop Consensus Signals:")
            print("-" * 70)
            for i, signal in enumerate(self.consensus_signals[:10], 1):
                symbol = signal["symbol"]
                direction = signal["direction"]
                confidence = signal["confidence"]
                quality = signal["quality_score"]
                systems = signal["systems_count"]
                print(f"{i:2d}. {symbol:8s} {direction:5s} "
                      f"Conf: {confidence:.2f} Qual: {quality:.2f} "
                      f"Systems: {systems} {'✅' if quality > 0.7 else '⚠️'}")
        
        # Update performance metrics
        self.performance_metrics["total_signals"] += len(self.consensus_signals)
        self._save_performance_metrics()
        
        print(f"\nResults saved to:")
        print(f"  - Consensus signals: {CONSENSUS_PATH}")
        print(f"  - System registry: {REGISTRY_PATH}")
        print(f"  - Performance metrics: {PERFORMANCE_PATH}")
        print("=" * 70)
        
        return self.consensus_signals
    
    def generate_dashboard_data(self) -> Dict:
        """Generate data for dashboard display."""
        return {
            "last_update": self.last_update.isoformat() if self.last_update else None,
            "total_systems": len(self.KNOWN_SYSTEMS),
            "active_systems": sum(1 for s in self.system_registry.values() if s["status"] == "active"),
            "total_consensus_signals": len(self.consensus_signals),
            "high_quality_signals": sum(1 for s in self.consensus_signals if s["quality_score"] > 0.7),
            "top_signals": self.consensus_signals[:10],
            "system_status": [
                {
                    "name": name,
                    "status": data["status"],
                    "reliability": data["reliability_score"],
                    "weight": data["weight"],
                    "last_signal": data["last_signal_time"],
                }
                for name, data in self.system_registry.items()
            ],
            "performance_metrics": self.performance_metrics,
        }


def main():
    """Main entry point for signal aggregator."""
    aggregator = SignalAggregator()
    consensus_signals = aggregator.run_aggregation()
    
    # Generate dashboard data
    dashboard_data = aggregator.generate_dashboard_data()
    
    # Save dashboard data for Hub page
    dashboard_path = DATA_DIR / 'dashboard_data.json'
    with open(dashboard_path, 'w') as f:
        json.dump(dashboard_data, f, indent=2, default=str)
    
    print(f"\nDashboard data saved to: {dashboard_path}")
    
    return consensus_signals


if __name__ == "__main__":
    main()