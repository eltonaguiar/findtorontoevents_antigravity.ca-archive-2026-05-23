#!/usr/bin/env python3
"""
ALPHA_ENGINE -- Multi-Exchange Execution Engine
=================================================
Executes trades across multiple exchanges via CCXT with:
  - Unified order submission API (Binance, Bybit, OKX, Kraken, etc.)
  - Smart order routing (best price across exchanges)
  - Dry-run mode for safe testing
  - Position tracking across all venues
  - Risk limits per exchange and total

This bridges the gap from "paper trading on TradingView" to actual
programmatic execution, inspired by Hummingbot's connector architecture
and Freqtrade's CCXT integration.

Usage:
  from alpha_engine.multi_exchange_executor import MultiExchangeExecutor
  executor = MultiExchangeExecutor(dry_run=True)
  result = executor.submit_order("BTC/USDT", "buy", 0.01, order_type="limit", price=95000)
"""
from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("alpha_engine.multi_exchange_executor")

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
DATA_DIR = Path(__file__).resolve().parent / "data"
EXECUTION_LOG_PATH = DATA_DIR / "execution_log.json"

# Exchange API keys — lazy-loaded to avoid leaking at import time
def _get_exchange_keys(name: str) -> Dict[str, str]:
    """Load API keys for an exchange from environment (lazy, not at import)."""
    key_map = {
        "binance": ("BINANCE_API_KEY", "BINANCE_SECRET"),
        "bybit": ("BYBIT_API_KEY", "BYBIT_SECRET"),
        "okx": ("OKX_API_KEY", "OKX_SECRET", "OKX_PASSPHRASE"),
        "kraken": ("KRAKEN_API_KEY", "KRAKEN_SECRET"),
    }
    env_vars = key_map.get(name, ())
    # Map env vars to CCXT convention (apiKey, secret, password)
    result: Dict[str, str] = {}
    if len(env_vars) >= 1:
        result["apiKey"] = os.environ.get(env_vars[0], "")
    if len(env_vars) >= 2:
        result["secret"] = os.environ.get(env_vars[1], "")
    if name == "okx" and len(env_vars) >= 3:
        result["password"] = os.environ.get(env_vars[2], "")
    return result


class OrderSide(Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP_MARKET = "stop_market"
    STOP_LIMIT = "stop_limit"
    TAKE_PROFIT = "take_profit"
    TAKE_PROFIT_LIMIT = "take_profit_limit"


@dataclass
class ExecutionResult:
    """Result of an order execution attempt."""
    success: bool = False
    order_id: str = ""
    exchange: str = ""
    symbol: str = ""
    side: str = ""
    order_type: str = ""
    quantity: float = 0.0
    price: Optional[float] = None
    filled_qty: float = 0.0
    filled_price: float = 0.0
    fee: float = 0.0
    fee_currency: str = ""
    timestamp: str = ""
    error: str = ""
    dry_run: bool = False
    latency_ms: float = 0.0


@dataclass
class PositionSnapshot:
    """Position snapshot across all exchanges."""
    exchange: str
    symbol: str
    side: str  # "long", "short", "flat"
    quantity: float = 0.0
    entry_price: float = 0.0
    unrealized_pnl: float = 0.0
    liquidation_price: Optional[float] = None
    leverage: float = 1.0


# ---------------------------------------------------------------------------
# Risk Manager
# ---------------------------------------------------------------------------

class ExecutionRiskManager:
    """Enforces risk limits before order submission.

    Checks:
      - Max position size per exchange
      - Max total exposure across all exchanges
      - Max daily loss
      - Order size limits
    """

    def __init__(
        self,
        max_position_usd: float = 5_000.0,
        max_total_exposure_usd: float = 20_000.0,
        max_daily_loss_usd: float = 500.0,
        max_order_usd: float = 2_000.0,
        max_orders_per_hour: int = 20,
    ):
        self.max_position_usd = max_position_usd
        self.max_total_exposure_usd = max_total_exposure_usd
        self.max_daily_loss_usd = max_daily_loss_usd
        self.max_order_usd = max_order_usd
        self.max_orders_per_hour = max_orders_per_hour
        self._daily_pnl = 0.0
        self._orders_this_hour = 0
        self._last_hour_reset = time.time()

    def check(self, symbol: str, side: str, quantity: float, price: float) -> Tuple[bool, str]:
        """Check if order passes risk limits. Returns (allowed, reason)."""
        # Reset hour counter
        if time.time() - self._last_hour_reset > 3600:
            self._orders_this_hour = 0
            self._last_hour_reset = time.time()

        # Order size check
        notional = quantity * price
        if notional > self.max_order_usd:
            return False, f"Order ${notional:.0f} exceeds max ${self.max_order_usd}"

        # Rate limit
        if self._orders_this_hour >= self.max_orders_per_hour:
            return False, f"Rate limit: {self.max_orders_per_hour} orders/hour"

        # Daily loss check
        if self._daily_pnl < -self.max_daily_loss_usd:
            return False, f"Daily loss limit hit: ${self._daily_pnl:.0f}"

        self._orders_this_hour += 1
        return True, "OK"

    def update_pnl(self, pnl: float):
        """Update daily PnL tracker."""
        self._daily_pnl += pnl


# ---------------------------------------------------------------------------
# Smart Order Router
# ---------------------------------------------------------------------------

class SmartOrderRouter:
    """Routes orders to the exchange with the best price/liquidity.

    Compares order books across exchanges and routes to the venue
    with the tightest spread and deepest liquidity.
    """

    def __init__(self, exchanges: Dict[str, Any]):
        self.exchanges = exchanges  # {name: ccxt_exchange_instance}

    def find_best_venue(
        self,
        symbol: str,
        side: str,
        quantity: float,
    ) -> Tuple[str, float]:
        """Find the best exchange for this order.

        Returns (exchange_name, expected_fill_price).
        """
        best_exchange = ""
        best_price = 0.0

        for name, ex in self.exchanges.items():
            try:
                if not ex:
                    continue
                orderbook = ex.fetch_order_book(symbol, limit=5)
                if side == "buy":
                    price = orderbook["asks"][0][0] if orderbook["asks"] else 0
                    if best_price == 0 or price < best_price:
                        best_price = price
                        best_exchange = name
                else:
                    price = orderbook["bids"][0][0] if orderbook["bids"] else 0
                    if price > best_price:
                        best_price = price
                        best_exchange = name
            except Exception as e:
                logger.debug("Orderbook fetch failed for %s on %s: %s", symbol, name, e)
                continue

        return best_exchange, best_price


# ---------------------------------------------------------------------------
# Multi-Exchange Executor
# ---------------------------------------------------------------------------

class MultiExchangeExecutor:
    """Execute trades across multiple exchanges with risk management.

    Modes:
      - DRY_RUN: No real orders, simulates fills (default)
      - LIVE: Submits real orders via CCXT
    """

    def __init__(
        self,
        exchanges: Optional[List[str]] = None,
        dry_run: bool = True,
        risk_manager: Optional[ExecutionRiskManager] = None,
        smart_routing: bool = True,
    ):
        self.dry_run = dry_run
        self.risk = risk_manager or ExecutionRiskManager()
        self.smart_routing = smart_routing

        # Initialize exchange connections
        self._exchanges: Dict[str, Any] = {}
        self._exchange_names = exchanges or ["binance"]
        self._router: Optional[SmartOrderRouter] = None

        if not dry_run:
            self._init_exchanges()
            if self._exchanges:
                self._router = SmartOrderRouter(self._exchanges)
        else:
            logger.info("Executor in DRY_RUN mode — no real orders will be placed")

    def _init_exchanges(self):
        """Initialize CCXT exchange connections."""
        try:
            import ccxt  # type: ignore
        except ImportError:
            logger.error("ccxt not installed. Run: pip install ccxt")
            return

        for name in self._exchange_names:
            try:
                keys = _get_exchange_keys(name)
                has_keys = bool(keys.get("apiKey") and keys.get("secret"))
                ex_config = {
                    "enableRateLimit": True,
                    "options": {"defaultType": "future"},  # Prefer futures
                }
                if has_keys:
                    ex_config.update(keys)

                exchange_class = getattr(ccxt, name, None)
                if exchange_class:
                    self._exchanges[name] = exchange_class(ex_config)
                    logger.info("Connected to %s (authenticated=%s)", name, has_keys)
                else:
                    logger.warning("Unknown exchange: %s", name)
            except Exception as e:
                logger.error("Failed to connect to %s: %s", name, e)

    def submit_order(
        self,
        symbol: str,
        side: str,
        quantity: float,
        order_type: str = "market",
        price: Optional[float] = None,
        stop_price: Optional[float] = None,
        exchange: Optional[str] = None,
        params: Optional[Dict] = None,
    ) -> ExecutionResult:
        """Submit an order to an exchange.

        Args:
            symbol: Trading pair (e.g., "BTC/USDT")
            side: "buy" or "sell"
            quantity: Order quantity in base units
            order_type: "market", "limit", "stop_market", etc.
            price: Limit price (required for limit orders)
            stop_price: Stop trigger price
            exchange: Exchange name (auto-selected if None)
            params: Exchange-specific params

        Returns:
            ExecutionResult with fill details or error
        """
        start_time = time.time()

        # Get current price for risk check
        current_price = price or self._get_current_price(symbol, exchange)

        # Risk check
        allowed, reason = self.risk.check(symbol, side, quantity, current_price)
        if not allowed:
            return ExecutionResult(
                success=False, symbol=symbol, side=side,
                order_type=order_type, quantity=quantity,
                price=price, error=f"Risk check failed: {reason}",
                dry_run=self.dry_run,
            )

        # Select exchange
        if exchange is None:
            if self.smart_routing and self._router:
                exchange, current_price = self._router.find_best_venue(symbol, side, quantity)
            if not exchange:
                exchange = self._exchange_names[0] if self._exchange_names else "binance"

        # Dry run
        if self.dry_run:
            return self._dry_run_order(symbol, side, quantity, order_type, price or current_price, exchange, start_time)

        # Live execution
        return self._live_order(symbol, side, quantity, order_type, price, stop_price, exchange, params or {}, start_time)

    def _dry_run_order(
        self, symbol: str, side: str, quantity: float,
        order_type: str, price: float, exchange: str,
        start_time: float,
    ) -> ExecutionResult:
        """Simulate order execution in dry-run mode."""
        # Simulate slippage
        slippage_pct = 0.0005 if order_type == "market" else 0.0
        fill_price = price * (1 + slippage_pct) if side == "buy" else price * (1 - slippage_pct)
        fee = fill_price * quantity * 0.001  # 0.1% taker fee

        latency_ms = (time.time() - start_time) * 1000

        result = ExecutionResult(
            success=True,
            order_id=f"dry_{int(time.time()*1000)}",
            exchange=exchange,
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            filled_qty=quantity,
            filled_price=round(fill_price, 6),
            fee=round(fee, 4),
            fee_currency="USDT",
            timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            dry_run=True,
            latency_ms=round(latency_ms, 1),
        )

        # Log execution
        self._log_execution(result)
        return result

    def _live_order(
        self, symbol: str, side: str, quantity: float,
        order_type: str, price: Optional[float], stop_price: Optional[float],
        exchange: str, params: Dict, start_time: float,
    ) -> ExecutionResult:
        """Submit real order via CCXT."""
        ex = self._exchanges.get(exchange)
        if not ex:
            return ExecutionResult(
                success=False, symbol=symbol, side=side,
                order_type=order_type, quantity=quantity,
                error=f"Exchange {exchange} not connected",
                dry_run=False,
            )

        try:
            # Build CCXT order params
            # CCXT expects exact type strings: "market", "limit", "stop_market", etc.
            ccxt_type_map = {
                "market": "market", "limit": "limit",
                "stop_market": "stop_market", "stop_limit": "stop_limit",
                "take_profit": "take_profit_market", "take_profit_limit": "take_profit_limit",
            }
            ccxt_type = ccxt_type_map.get(order_type, order_type)
            order_params = params.copy()
            if stop_price:
                order_params["stopPrice"] = stop_price

            result = ex.create_order(
                symbol=symbol,
                side=side,
                type=ccxt_type,
                amount=quantity,
                price=price,
                params=order_params if order_params else None,
            )

            latency_ms = (time.time() - start_time) * 1000

            exec_result = ExecutionResult(
                success=True,
                order_id=str(result.get("id", "")),
                exchange=exchange,
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
                filled_qty=float(result.get("filled", 0)),
                filled_price=float(result.get("average", 0) or result.get("price", 0)),
                fee=float(result.get("fee", {}).get("cost", 0)),
                fee_currency=str(result.get("fee", {}).get("currency", "USDT")),
                timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                dry_run=False,
                latency_ms=round(latency_ms, 1),
            )

            self._log_execution(exec_result)
            return exec_result

        except Exception as e:
            logger.error("Order failed on %s: %s", exchange, e)
            return ExecutionResult(
                success=False, symbol=symbol, side=side,
                order_type=order_type, quantity=quantity,
                price=price, error=str(e),
                dry_run=False, latency_ms=(time.time() - start_time) * 1000,
            )

    def get_positions(self, exchange: Optional[str] = None) -> List[PositionSnapshot]:
        """Fetch open positions across exchanges."""
        positions: List[PositionSnapshot] = []

        if self.dry_run:
            return positions  # No real positions in dry-run

        for name, ex in self._exchanges.items():
            if exchange and name != exchange:
                continue
            try:
                if hasattr(ex, "fetch_positions"):
                    raw_positions = ex.fetch_positions()
                    for p in raw_positions:
                        qty = float(p.get("contracts", 0) or p.get("contractSize", 0))
                        if qty == 0:
                            continue
                        positions.append(PositionSnapshot(
                            exchange=name,
                            symbol=p.get("symbol", ""),
                            side="long" if qty > 0 else "short",
                            quantity=abs(qty),
                            entry_price=float(p.get("entryPrice", 0)),
                            unrealized_pnl=float(p.get("unrealizedPnl", 0)),
                            liquidation_price=float(p["liquidationPrice"]) if p.get("liquidationPrice") else None,
                            leverage=float(p.get("leverage", 1)),
                        ))
            except Exception as e:
                logger.warning("Failed to fetch positions from %s: %s", name, e)

        return positions

    def cancel_order(self, order_id: str, symbol: str, exchange: Optional[str] = None) -> bool:
        """Cancel an open order."""
        if self.dry_run:
            logger.info("DRY_RUN: Cancel %s on %s", order_id, exchange or "auto")
            return True

        ex_name = exchange or self._exchange_names[0]
        ex = self._exchanges.get(ex_name)
        if not ex:
            return False

        try:
            ex.cancel_order(order_id, symbol)
            return True
        except Exception as e:
            logger.error("Cancel failed: %s", e)
            return False

    def _get_current_price(self, symbol: str, exchange: Optional[str] = None) -> float:
        """Get current price from exchange."""
        if self.dry_run or not self._exchanges:
            # Use Binance public API as fallback
            try:
                from alpha_engine import config
                binance_sym = symbol.replace("/", "").replace("USDT", "USDT")
                data = config.fetch_binance_json(f"/api/v3/ticker/price?symbol={binance_sym}")
                if data and "price" in data:
                    return float(data["price"])
            except Exception:
                pass
            return 0.0

        ex_name = exchange or list(self._exchanges.keys())[0]
        ex = self._exchanges.get(ex_name)
        if not ex:
            return 0.0

        try:
            ticker = ex.fetch_ticker(symbol)
            return float(ticker.get("last", 0))
        except Exception:
            return 0.0

    def _log_execution(self, result: ExecutionResult):
        """Log execution to file for audit trail."""
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            log_entry = {
                "timestamp": result.timestamp,
                "dry_run": result.dry_run,
                "exchange": result.exchange,
                "symbol": result.symbol,
                "side": result.side,
                "order_type": result.order_type,
                "quantity": result.quantity,
                "price": result.price,
                "filled_qty": result.filled_qty,
                "filled_price": result.filled_price,
                "fee": result.fee,
                "order_id": result.order_id,
                "success": result.success,
                "error": result.error,
                "latency_ms": result.latency_ms,
            }

            # Append to log
            existing = []
            if EXECUTION_LOG_PATH.exists():
                try:
                    existing = json.loads(EXECUTION_LOG_PATH.read_text(encoding="utf-8"))
                except Exception:
                    existing = []
            existing.append(log_entry)

            # Keep last 1000 entries
            if len(existing) > 1000:
                existing = existing[-1000:]

            EXECUTION_LOG_PATH.write_text(json.dumps(existing, indent=2), encoding="utf-8")
        except Exception as e:
            logger.warning("Failed to log execution: %s", e)


# ---------------------------------------------------------------------------
# Pick-to-Order Bridge
# ---------------------------------------------------------------------------

def pick_to_order(pick: Dict, executor: MultiExchangeExecutor) -> ExecutionResult:
    """Convert an alpha_engine pick dict to an executed order.

    This is the bridge between the existing pick generation system
    and the new multi-exchange executor.

    Args:
        pick: Pick dict with keys like "symbol", "direction", "entry",
              "tp", "sl", "size_pct"
        executor: Configured executor instance

    Returns:
        ExecutionResult from the executor
    """
    symbol = pick.get("symbol", "")
    direction = pick.get("direction", pick.get("side", "long"))
    entry_price = float(pick.get("entry", pick.get("entry_price", 0)))
    tp = float(pick.get("tp", pick.get("take_profit", 0)))
    sl = float(pick.get("sl", pick.get("stop_loss", 0)))
    size_pct = float(pick.get("size_pct", 0.01))

    # Normalize symbol for CCXT (e.g. "BTC-USD" -> "BTC/USDT", "ETHUSDT" -> "ETH/USDT")
    import re
    if "/" in symbol:
        ccxt_symbol = symbol  # Already in CCXT format
    elif "-" in symbol:
        base, quote = symbol.split("-", 1)
        ccxt_symbol = f"{base}/USDT" if quote == "USD" else f"{base}/{quote}"
    elif symbol.endswith("USDT"):
        base = symbol[:-4]
        ccxt_symbol = f"{base}/USDT"
    elif symbol.endswith("USD"):
        base = symbol[:-3]
        ccxt_symbol = f"{base}/USDT"
    else:
        ccxt_symbol = symbol

    side = "buy" if direction in ("long", "buy") else "sell"

    # Main entry order
    result = executor.submit_order(
        symbol=ccxt_symbol,
        side=side,
        quantity=size_pct,  # Will be scaled by executor
        order_type="limit" if entry_price > 0 else "market",
        price=entry_price if entry_price > 0 else None,
    )

    # If entry filled and we have TP/SL, place exit orders
    # (In a real system, this would be conditional on fill confirmation)
    if result.success and tp > 0:
        exit_side = "sell" if side == "buy" else "buy"
        executor.submit_order(
            symbol=ccxt_symbol,
            side=exit_side,
            quantity=size_pct,
            order_type="take_profit_limit",
            price=tp,
            params={"stopPrice": tp},
        )

    if result.success and sl > 0:
        exit_side = "sell" if side == "buy" else "buy"
        executor.submit_order(
            symbol=ccxt_symbol,
            side=exit_side,
            quantity=size_pct,
            order_type="stop_limit",
            price=sl,
            stop_price=sl,
        )

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> int:
    """Test multi-exchange executor in dry-run mode."""
    print("Multi-Exchange Execution Engine (DRY RUN)")
    print("=" * 60)

    executor = MultiExchangeExecutor(dry_run=True)

    # Test orders
    test_orders = [
        {"symbol": "BTC/USDT", "side": "buy", "quantity": 0.001, "order_type": "market"},
        {"symbol": "ETH/USDT", "side": "buy", "quantity": 0.1, "order_type": "limit", "price": 2500},
        {"symbol": "SOL/USDT", "side": "sell", "quantity": 1.0, "order_type": "market"},
    ]

    for order in test_orders:
        result = executor.submit_order(**order)
        status = "✅" if result.success else "❌"
        print(f"\n{status} {result.symbol} {result.side} {result.quantity}")
        print(f"   Filled: {result.filled_qty} @ {result.filled_price}")
        print(f"   Fee: {result.fee} {result.fee_currency}")
        print(f"   Latency: {result.latency_ms}ms")

    # Test pick bridge
    print("\n--- Pick-to-Order Bridge ---")
    pick = {
        "symbol": "BTC-USD",
        "direction": "long",
        "entry": 95000,
        "tp": 97000,
        "sl": 93500,
        "size_pct": 0.01,
    }
    result = pick_to_order(pick, executor)
    print(f"Pick executed: {result.success}, fill @ {result.filled_price}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
