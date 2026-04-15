# alpha_engine/copytrader_integration.py
"""
Copytrader Integration Module
=============================
Integration with top-performing copytrading accounts and prediction markets.
Based on research in CRYPTO_COPY_TRADERS_RESEARCH.md and prediction market analysis.
"""

import json
import time
import hashlib
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from pathlib import Path


class CircuitBreaker:
    """Redis connection circuit breaker with fallback support."""

    def __init__(self, failure_threshold: int = 3, timeout_seconds: int = 60):
        self.failure_threshold = failure_threshold
        self.timeout_seconds = timeout_seconds
        self.failure_count = 0
        self.last_failure_time = None
        self.is_open = False

    def record_failure(self):
        """Record a failure and potentially open the circuit."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.is_open = True

    def record_success(self):
        """Record a success and reset failure count."""
        self.failure_count = 0
        self.is_open = False

    def can_execute(self) -> bool:
        """Check if circuit is closed (can execute)."""
        if not self.is_open:
            return True

        # Check if timeout has passed to attempt recovery
        if self.last_failure_time and time.time() - self.last_failure_time > self.timeout_seconds:
            self.is_open = False
            self.failure_count = 0
            return True

        return False

    def get_status(self) -> Dict[str, Any]:
        """Get circuit breaker status."""
        return {
            "is_open": self.is_open,
            "failure_count": self.failure_count,
            "last_failure_time": self.last_failure_time
        }


class CopytraderManager:
    """Manage copytrading integrations with multiple platforms."""

    def __init__(self, cache_dir: Optional[Path] = None):
        self.redis_bus_prefix = "copytrade:"
        self.circuit_breaker = CircuitBreaker(failure_threshold=3, timeout_seconds=300)
        self.cache_dir = cache_dir or Path(__file__).parent / "data" / "copytrader_cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_ttl_seconds = 3600  # 1 hour cache TTL
        self.last_redis_check = None
        self.supported_platforms = {
            "binance_futures": self._handle_binance_futures,
            "bybit": self._handle_bybit,
            "polymarket": self._handle_polymarket,
            "kalshi": self._handle_kalshi
        }

        # Top performers identified from research
        self.top_traders = {
            "daily_green_trader": {
                "platform": "bybit",
                "account_id": "DailyGreenTrader",
                "stats": {"win_rate": 0.85, "pnl_30d": 2.055, "sharpe": 9.02, "mdd": 0.0076},
                "strategy": "Conservative low-frequency BTC/alts with risk management",
                "max_allocation": 0.05,  # 5% of portfolio
                "active": True
            },
            "antivitalik_eth": {
                "platform": "binance_futures",
                "account_id": "AntiVitalikETH",
                "stats": {"win_rate": 0.78, "pnl_30d": 1.240, "sharpe": 15.01, "mdd": 0.1382},
                "strategy": "ETH perpetual leverage with momentum timing",
                "max_allocation": 0.03,  # 3% of portfolio
                "active": True
            },
            "quantum_alpha": {
                "platform": "binance_futures",
                "account_id": "QuantumAlpha",
                "stats": {"win_rate": 0.75, "pnl_30d": 1.606, "sharpe": 8.28, "mdd": 0.1208},
                "strategy": "Quantitative perpetual strategies with statistical models",
                "max_allocation": 0.04,  # 4% of portfolio
                "active": True
            },
            "axios_polymarket": {
                "platform": "polymarket",
                "account_id": "AxiosPM",
                "stats": {"win_rate": 0.96, "trade_count": 500},
                "strategy": "Mention markets with info edge on viral events",
                "max_allocation": 0.02,  # 2% of portfolio
                "active": True
            }
        }

    def get_active_traders(self) -> List[Dict[str, Any]]:
        """Get list of currently active copytraders."""
        return [trader for trader in self.top_traders.values() if trader.get("active", False)]

    def _get_cache_path(self, trader_name: str) -> Path:
        """Get cache file path for trader picks."""
        return self.cache_dir / f"{trader_name}_picks.json"

    def _load_cached_picks(self, trader_name: str) -> Optional[Dict[str, Any]]:
        """Load cached trader picks if fresh."""
        cache_path = self._get_cache_path(trader_name)
        if not cache_path.exists():
            return None

        try:
            with open(cache_path) as f:
                cached = json.load(f)

            # Check TTL
            cached_time = datetime.fromisoformat(cached.get("timestamp", ""))
            age_seconds = (datetime.utcnow() - cached_time).total_seconds()

            if age_seconds < self.cache_ttl_seconds:
                return cached.get("picks")
        except (json.JSONDecodeError, ValueError, OSError):
            pass

        return None

    def _save_cached_picks(self, trader_name: str, picks: List[Dict[str, Any]]) -> None:
        """Save trader picks to cache."""
        cache_path = self._get_cache_path(trader_name)
        try:
            cached_data = {
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "trader": trader_name,
                "picks": picks
            }
            with open(cache_path, "w") as f:
                json.dump(cached_data, f)
        except OSError as e:
            print(f"Warning: Failed to save cache for {trader_name}: {e}")

    def check_trader_freshness(self, trader_name: str,
                               current_performance: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Validate trader is still performing well (not stale).
        Returns dict with freshness status and reconciliation needed flag.
        """
        if trader_name not in self.top_traders:
            return {"valid": False, "reason": "Unknown trader"}

        trader_config = self.top_traders[trader_name]
        expected_stats = trader_config.get("stats", {})

        # If no current performance provided, use cached historical
        if current_performance is None:
            current_performance = expected_stats

        # Freshness checks:
        # 1. Win rate hasn't degraded by >20%
        expected_wr = expected_stats.get("win_rate", 0.5)
        current_wr = current_performance.get("win_rate", expected_wr)
        wr_degradation = (expected_wr - current_wr) / expected_wr if expected_wr > 0 else 0

        if wr_degradation > 0.20:
            return {
                "valid": False,
                "reason": f"Win rate degradation: {expected_wr:.1%} -> {current_wr:.1%}",
                "reconciliation_needed": True
            }

        # 2. Sharpe ratio hasn't collapsed by >30%
        expected_sharpe = expected_stats.get("sharpe", 0)
        current_sharpe = current_performance.get("sharpe", expected_sharpe)
        sharpe_degradation = (expected_sharpe - current_sharpe) / expected_sharpe if expected_sharpe > 0 else 0

        if sharpe_degradation > 0.30:
            return {
                "valid": False,
                "reason": f"Sharpe degradation: {expected_sharpe:.2f} -> {current_sharpe:.2f}",
                "reconciliation_needed": True
            }

        return {
            "valid": True,
            "reason": "Trader performance within acceptable bounds",
            "reconciliation_needed": False
        }

    def get_picks_with_fallback(self, trader_name: str,
                               current_performance: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Get trader picks with Redis fallback to cache.
        Falls back to cached picks if Redis is unavailable.
        """
        picks = []

        # Check trader freshness first
        freshness = self.check_trader_freshness(trader_name, current_performance)
        if not freshness["valid"]:
            print(f"Warning: Trader {trader_name} freshness check failed: {freshness['reason']}")
            if not freshness.get("reconciliation_needed"):
                return []

        # Try Redis first
        if self.circuit_breaker.can_execute():
            try:
                picks = self._get_picks_from_redis(trader_name)
                self.circuit_breaker.record_success()
                self._save_cached_picks(trader_name, picks)
                return picks
            except Exception as e:
                print(f"Redis fetch failed for {trader_name}: {e}")
                self.circuit_breaker.record_failure()

        # Fallback to cache
        print(f"Falling back to cache for {trader_name} (circuit: {self.circuit_breaker.get_status()})")
        cached_picks = self._load_cached_picks(trader_name)
        if cached_picks:
            return cached_picks

        return []

    def _get_picks_from_redis(self, trader_name: str) -> List[Dict[str, Any]]:
        """Fetch picks from Redis (raises exception if fails)."""
        # This would be implemented with actual Redis client
        # For now, placeholder raises to trigger fallback
        import redis
        client = redis.Redis(host="localhost", port=6379, decode_responses=True)
        key = f"{self.redis_bus_prefix}{trader_name}:picks"
        data = client.get(key)
        if not data:
            raise ConnectionError(f"No Redis data for {key}")
        return json.loads(data)

    def _get_backup_picks(self, trader_name: str) -> Optional[List[Dict[str, Any]]]:
        """Load picks from backup data source (e.g., daily snapshot file)."""
        backup_path = self.cache_dir.parent / "copytrader_backups" / f"{trader_name}_latest.json"
        if not backup_path.exists():
            return None

        try:
            with open(backup_path) as f:
                backup_data = json.load(f)
            return backup_data.get("picks", [])
        except (json.JSONDecodeError, OSError):
            return None

    def _get_picks_from_git_history(self, trader_name: str) -> Optional[List[Dict[str, Any]]]:
        """Load picks from git history (today's last successful commit)."""
        try:
            import subprocess
            repo_root = Path(__file__).parent.parent

            # Get today's commits touching copytrader data
            result = subprocess.run(
                ["git", "log", "--since=today", "--until=tomorrow",
                 "--", f"copy_trader_intel/data/*{trader_name}*"],
                cwd=repo_root,
                capture_output=True,
                text=True,
                timeout=10
            )

            if result.returncode != 0 or not result.stdout.strip():
                return None

            # Get the most recent commit hash
            commits = result.stdout.strip().split("\n")
            if not commits:
                return None

            # Extract hash from first line
            first_line = commits[0]
            if not first_line.startswith("commit"):
                return None

            commit_hash = first_line.split()[1]

            # Load file from that commit
            file_result = subprocess.run(
                ["git", "show", f"{commit_hash}:copy_trader_intel/data/{trader_name}_picks.json"],
                cwd=repo_root,
                capture_output=True,
                text=True,
                timeout=10
            )

            if file_result.returncode == 0:
                data = json.loads(file_result.stdout)
                return data.get("picks", [])

        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, json.JSONDecodeError, OSError):
            pass

        return None

    def log_fallback_usage(self, trader_name: str, fallback_tier: str,
                          picks_count: int, reason: str) -> None:
        """Log fallback usage for monitoring and debugging."""
        log_path = self.cache_dir.parent / "fallback_usage_log.jsonl"
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "trader": trader_name,
            "fallback_tier": fallback_tier,
            "picks_count": picks_count,
            "reason": reason,
            "circuit_status": self.circuit_breaker.get_status()
        }
        try:
            with open(log_path, "a") as f:
                f.write(json.dumps(log_entry) + "\n")
        except OSError as e:
            print(f"Warning: Failed to log fallback usage: {e}")

    def get_picks_with_smart_fallback(self, trader_name: str,
                                     current_performance: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Get trader picks with multi-tier fallback hierarchy.
        Returns dict with picks + fallback tier used + detailed status.
        """
        # Check trader freshness first
        freshness = self.check_trader_freshness(trader_name, current_performance)
        if not freshness["valid"]:
            print(f"Warning: Trader {trader_name} freshness check failed: {freshness['reason']}")
            if not freshness.get("reconciliation_needed"):
                return {
                    "picks": [],
                    "fallback_tier": "TRADER_VALIDATION_FAILED",
                    "reason": freshness["reason"],
                    "success": False
                }

        picks = []
        fallback_tier = None
        reason = None

        # Tier 1: Try Redis (live)
        if self.circuit_breaker.can_execute():
            try:
                picks = self._get_picks_from_redis(trader_name)
                self.circuit_breaker.record_success()
                self._save_cached_picks(trader_name, picks)
                return {
                    "picks": picks,
                    "fallback_tier": "REDIS_LIVE",
                    "reason": "Successfully fetched from Redis bus",
                    "success": True
                }
            except Exception as e:
                print(f"Redis fetch failed for {trader_name}: {e}")
                self.circuit_breaker.record_failure()
                reason = f"Redis connection failed: {str(e)}"

        # Tier 2: Try backup data source
        picks = self._get_backup_picks(trader_name)
        if picks:
            fallback_tier = "BACKUP_SOURCE"
            self.log_fallback_usage(trader_name, fallback_tier, len(picks),
                                   reason or "Circuit breaker open")
            return {
                "picks": picks,
                "fallback_tier": fallback_tier,
                "reason": f"Using backup data source ({len(picks)} picks)",
                "success": True
            }

        # Tier 3: Try git history
        picks = self._get_picks_from_git_history(trader_name)
        if picks:
            fallback_tier = "GIT_HISTORY"
            self.log_fallback_usage(trader_name, fallback_tier, len(picks), reason or "Backup source unavailable")
            return {
                "picks": picks,
                "fallback_tier": fallback_tier,
                "reason": f"Using git history ({len(picks)} picks from today's last commit)",
                "success": True
            }

        # Tier 4: Use cache as last resort
        cached_picks = self._load_cached_picks(trader_name)
        if cached_picks:
            fallback_tier = "LOCAL_CACHE"
            self.log_fallback_usage(trader_name, fallback_tier, len(cached_picks),
                                   reason or "Git history unavailable")
            return {
                "picks": cached_picks,
                "fallback_tier": fallback_tier,
                "reason": f"Using local cache (age may be stale)",
                "success": True
            }

        # Tier 5: All fallbacks exhausted - ALERT
        fallback_tier = "NO_DATA_AVAILABLE"
        self.log_fallback_usage(trader_name, fallback_tier, 0,
                               "All fallback sources exhausted")
        print(f"🚨 CRITICAL: No copytrader picks available for {trader_name} - all fallbacks failed")
        print(f"   Circuit status: {self.circuit_breaker.get_status()}")
        print(f"   Last error: {reason}")

        return {
            "picks": [],
            "fallback_tier": fallback_tier,
            "reason": "All fallback sources exhausted - check GitHub Actions data pipeline",
            "success": False,
            "requires_alert": True
        }
        """Calculate position sizes for each active trader."""
        allocations = {}
        active_traders = self.get_active_traders()

        for trader_name, trader_config in self.top_traders.items():
            if not trader_config.get("active", False):
                continue

            max_allocation = trader_config.get("max_allocation", 0.02)
            allocation_amount = total_portfolio_value * max_allocation
            allocations[trader_name] = allocation_amount

        return allocations

    def generate_paper_trades(self, trader_name: str, signal_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate paper trading signals for Redis bus integration."""
        if trader_name not in self.top_traders:
            return {"error": f"Unknown trader: {trader_name}"}

        trader_config = self.top_traders[trader_name]

        # Format signal for Redis bus
        paper_trade = {
            "trader": trader_name,
            "platform": trader_config["platform"],
            "account_id": trader_config["account_id"],
            "signal_type": signal_data.get("direction", "LONG"),
            "symbol": signal_data.get("symbol", ""),
            "entry_price": signal_data.get("entry_price", 0),
            "take_profit": signal_data.get("take_profit", 0),
            "stop_loss": signal_data.get("stop_loss", 0),
            "confidence": signal_data.get("confidence", 0.5),
            "position_size_pct": trader_config.get("max_allocation", 0.02),
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "paper_trade": True  # Flag for paper trading only
        }

        return paper_trade

    def validate_trader_performance(self, trader_name: str, performance_data: Dict[str, Any]) -> bool:
        """Validate that trader performance meets minimum criteria."""
        if trader_name not in self.top_traders:
            return False

        expected_stats = self.top_traders[trader_name]["stats"]
        actual_win_rate = performance_data.get("win_rate", 0)
        actual_sharpe = performance_data.get("sharpe", 0)
        actual_mdd = performance_data.get("max_drawdown", 1.0)

        # Minimum performance thresholds
        min_win_rate = expected_stats.get("win_rate", 0) * 0.8  # 80% of expected
        min_sharpe = expected_stats.get("sharpe", 0) * 0.7     # 70% of expected
        max_mdd = expected_stats.get("mdd", 0.2) * 1.5         # 150% of expected (more lenient)

        return (actual_win_rate >= min_win_rate and
                actual_sharpe >= min_sharpe and
                actual_mdd <= max_mdd)

    def _handle_binance_futures(self, trader_config: Dict[str, Any], action: str) -> Dict[str, Any]:
        """Handle Binance Futures copytrading integration."""
        # Implementation for Binance Futures API
        return {"status": "not_implemented", "platform": "binance_futures"}

    def _handle_bybit(self, trader_config: Dict[str, Any], action: str) -> Dict[str, Any]:
        """Handle Bybit copytrading integration."""
        # Implementation for Bybit API
        return {"status": "not_implemented", "platform": "bybit"}

    def _handle_polymarket(self, trader_config: Dict[str, Any], action: str) -> Dict[str, Any]:
        """Handle Polymarket prediction market integration."""
        # Implementation for Polymarket API
        return {"status": "not_implemented", "platform": "polymarket"}

    def _handle_kalshi(self, trader_config: Dict[str, Any], action: str) -> Dict[str, Any]:
        """Handle Kalshi prediction market integration."""
        # Implementation for Kalshi API
        return {"status": "not_implemented", "platform": "kalshi"}


class PredictionMarketIntegration:
    """Integration with prediction markets for alpha generation."""

    def __init__(self):
        self.markets = {
            "polymarket": {
                "base_url": "https://gamma-api.polymarket.com",
                "markets": ["crypto", "politics", "economics"]
            },
            "kalshi": {
                "base_url": "https://trading-api.kalshi.com",
                "markets": ["economics", "politics"]
            }
        }

    def get_market_opportunities(self, market_type: str = "crypto") -> List[Dict[str, Any]]:
        """Get prediction market opportunities with edge."""
        opportunities = []

        # Example opportunities (would be pulled from APIs)
        if market_type == "crypto":
            opportunities = [
                {
                    "market": "BTC above $100k by EOY 2026",
                    "current_probability": 0.65,
                    "estimated_fair_value": 0.72,
                    "edge": 0.07,
                    "platform": "polymarket",
                    "position": "YES",
                    "confidence": 0.8
                },
                {
                    "market": "ETH merges with another L1 in 2026",
                    "current_probability": 0.45,
                    "estimated_fair_value": 0.38,
                    "edge": -0.07,
                    "platform": "polymarket",
                    "position": "NO",
                    "confidence": 0.75
                }
            ]

        return opportunities

    def calculate_prediction_edge(self, market_data: Dict[str, Any]) -> float:
        """Calculate edge in prediction market position."""
        current_prob = market_data.get("current_probability", 0.5)
        fair_value = market_data.get("estimated_fair_value", 0.5)

        # Kelly criterion for binary markets
        if fair_value > current_prob:
            # Buy position
            edge = (fair_value * (1 - current_prob)) / ((1 - fair_value) * current_prob)
        else:
            # Sell/short position
            edge = ((1 - fair_value) * current_prob) / (fair_value * (1 - current_prob))

        return edge


def create_copytrade_signal(trader_name: str, direction: str, symbol: str,
                          entry_price: float, tp: float, sl: float,
                          confidence: float = 0.7) -> Dict[str, Any]:
    """Create a standardized copytrade signal for Redis bus."""
    manager = CopytraderManager()

    signal_data = {
        "direction": direction,
        "symbol": symbol,
        "entry_price": entry_price,
        "take_profit": tp,
        "stop_loss": sl,
        "confidence": confidence
    }

    return manager.generate_paper_trades(trader_name, signal_data)


# Redis bus integration functions
def send_to_redis_bus(signal: Dict[str, Any]) -> bool:
    """Send copytrade signal to Redis bus for processing."""
    try:
        # This would integrate with the actual Redis bus system
        # For now, just log the signal
        print(f"Redis Bus Signal: {json.dumps(signal, indent=2)}")
        return True
    except Exception as e:
        print(f"Failed to send to Redis bus: {e}")
        return False


def monitor_copytrade_performance() -> Dict[str, Any]:
    """Monitor performance of copytrading integrations."""
    manager = CopytraderManager()

    performance_report = {
        "timestamp": datetime.utcnow().isoformat(),
        "active_traders": len(manager.get_active_traders()),
        "total_allocation": sum(manager.calculate_portfolio_allocation(100000).values()),
        "trader_performance": {}
    }

    for trader_name, trader_config in manager.top_traders.items():
        if trader_config.get("active"):
            performance_report["trader_performance"][trader_name] = {
                "platform": trader_config["platform"],
                "allocation_pct": trader_config.get("max_allocation", 0),
                "expected_win_rate": trader_config["stats"].get("win_rate", 0),
                "expected_sharpe": trader_config["stats"].get("sharpe", 0)
            }

    return performance_report


# Example usage functions
def setup_daily_green_trader_paper_trades():
    """Set up paper trading for Daily Green Trader."""
    signals = [
        create_copytrade_signal(
            "daily_green_trader", "LONG", "BTCUSDT",
            45000, 47000, 43500, 0.8
        ),
        create_copytrade_signal(
            "daily_green_trader", "LONG", "ETHUSDT",
            2800, 2950, 2750, 0.75
        )
    ]

    for signal in signals:
        send_to_redis_bus(signal)


def integrate_polymarket_opportunities():
    """Integrate prediction market opportunities."""
    pm_integration = PredictionMarketIntegration()
    opportunities = pm_integration.get_market_opportunities("crypto")

    for opp in opportunities:
        if opp["edge"] > 0.05:  # Minimum 5% edge
            signal = {
                "platform": "polymarket",
                "market": opp["market"],
                "position": opp["position"],
                "edge": opp["edge"],
                "confidence": opp["confidence"],
                "timestamp": datetime.utcnow().isoformat()
            }
            send_to_redis_bus(signal)</content>
<parameter name="filePath">C:\findtorontoevents_antigravity.ca\alpha_engine\copytrader_integration.py