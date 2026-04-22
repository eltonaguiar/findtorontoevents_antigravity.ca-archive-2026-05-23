#!/usr/bin/env python3
"""
ALPHA_ENGINE -- Market Making Strategies
=========================================
Implements market-neutral maker strategies inspired by Hummingbot:
  - Avellaneda-Stoikov optimal quoting
  - Grid trading with dynamic grid spacing
  - Cross-exchange market making (XEMM) hedge mode

These strategies differ fundamentally from the existing directional
pick system: they aim to capture bid-ask spread rather than predict
price direction.

Usage:
  from alpha_engine.market_making import AvellanedaStoikovMaker
  maker = AvellanedaStoikovMaker(spread_bps=10, inventory_limit=0.5)
  quotes = maker.compute_quotes(mid_price=100.0, inventory=0.1, volatility=0.3)
"""
from __future__ import annotations

import json
import logging
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from alpha_engine import config

logger = logging.getLogger("alpha_engine.market_making")

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
DATA_DIR = config.DATA_DIR
MM_CACHE_PATH = DATA_DIR / "market_making_cache.json"


# ---------------------------------------------------------------------------
# Avellaneda-Stoikov Market Maker
# ---------------------------------------------------------------------------

class AvellanedaStoikovMaker:
    """Avellaneda-Stoikov optimal market-making model.

    Computes optimal bid/ask quotes that maximize expected PnL while
    managing inventory risk. The reservation price shifts away from
    mid as inventory grows, and the spread widens with volatility.

    Key equations:
      reservation_price = mid - inventory * gamma * volatility^2 * T_remaining
      spread = gamma * volatility^2 * T_remaining + 2 * sqrt(gamma * kappa * volatility^2 * T_remaining)
      bid = reservation_price - spread / 2
      ask = reservation_price + spread / 2

    Reference: Avellaneda & Stoikov (2008) "High-Frequency Trading in a
    Limit Order Book"
    """

    def __init__(
        self,
        gamma: float = 0.1,        # Risk aversion (0=neutral, higher=more conservative)
        kappa: float = 1.5,         # Fill probability decay (higher=fewer fills)
        T: float = 1.0,             # Time horizon (normalized, 1=full session)
        inventory_limit: float = 1.0,  # Max inventory as fraction of position size
        min_spread_bps: float = 5.0,   # Minimum spread in basis points
        max_spread_bps: float = 200.0, # Maximum spread in basis points
        order_size_pct: float = 0.01,  # Order size as % of available balance
    ):
        self.gamma = gamma
        self.kappa = kappa
        self.T = T
        self.inventory_limit = inventory_limit
        self.min_spread_bps = min_spread_bps
        self.max_spread_bps = max_spread_bps
        self.order_size_pct = order_size_pct

    def compute_quotes(
        self,
        mid_price: float,
        inventory: float,
        volatility: float,
        t_elapsed: float = 0.0,
    ) -> Dict[str, float]:
        """Compute optimal bid/ask quotes.

        Args:
            mid_price: Current mid-market price
            inventory: Current inventory in base units (positive=long, negative=short)
            volatility: Realized volatility (annualized)
            t_elapsed: Time elapsed in session (0 to T)

        Returns:
            {
                "bid": float, "ask": float, "mid": float,
                "reservation_price": float,
                "spread": float, "spread_bps": float,
                "inventory_skew_bps": float,
                "bid_size": float, "ask_size": float,
            }
        """
        T_remaining = max(self.T - t_elapsed, 0.01)  # Avoid division by zero

        # Inventory-adjusted reservation price
        reservation = mid_price - inventory * self.gamma * volatility**2 * T_remaining

        # Optimal half-spread
        half_spread = (
            self.gamma * volatility**2 * T_remaining / 2.0
            + math.sqrt(self.gamma * self.kappa * volatility**2 * T_remaining)
        )

        # Clamp spread
        spread = 2.0 * half_spread
        spread_bps = (spread / mid_price) * 10_000 if mid_price > 0 else 0
        if spread_bps < self.min_spread_bps:
            spread = mid_price * self.min_spread_bps / 10_000
        if spread_bps > self.max_spread_bps:
            spread = mid_price * self.max_spread_bps / 10_000

        # Compute quotes
        bid = reservation - spread / 2.0
        ask = reservation + spread / 2.0

        # Ensure bid < ask and both bounded from mid
        if bid >= mid_price:
            bid = mid_price - spread / 2.0
        if ask <= mid_price:
            ask = mid_price + spread / 2.0

        # Inventory-dependent order sizing
        # Reduce bid size when long, reduce ask size when short
        inventory_ratio = inventory / self.inventory_limit if self.inventory_limit != 0 else 0
        inventory_ratio = max(-1.0, min(1.0, inventory_ratio))

        bid_size = self.order_size_pct * (1.0 - inventory_ratio)  # Less bid when long
        ask_size = self.order_size_pct * (1.0 + inventory_ratio)  # More ask when long

        # Clamp sizes
        bid_size = max(0.001, min(bid_size, self.order_size_pct * 2))
        ask_size = max(0.001, min(ask_size, self.order_size_pct * 2))

        return {
            "bid": round(bid, 6),
            "ask": round(ask, 6),
            "mid": mid_price,
            "reservation_price": round(reservation, 6),
            "spread": round(spread, 6),
            "spread_bps": round((spread / mid_price) * 10_000, 2) if mid_price > 0 else 0,
            "inventory_skew_bps": round(
                ((reservation - mid_price) / mid_price) * 10_000, 2
            ) if mid_price > 0 else 0,
            "bid_size_pct": round(bid_size, 4),
            "ask_size_pct": round(ask_size, 4),
        }


# ---------------------------------------------------------------------------
# Grid Trading Strategy
# ---------------------------------------------------------------------------

class GridTrader:
    """Dynamic grid trading strategy.

    Places buy orders below current price and sell orders above,
    capturing profit from oscillations within a range.

    Unlike static grids, this adjusts grid spacing based on:
      - ATR-based dynamic spacing
      - Inventory-aware grid rebalancing
    """

    def __init__(
        self,
        grid_spacing_pct: float = 0.5,  # Grid line spacing as % of price
        num_grids: int = 10,              # Number of grid lines per side
        order_size_pct: float = 0.005,    # Order size per grid as % of balance
        rebalance_threshold: float = 0.8,  # Rebalance when inventory > threshold * limit
    ):
        self.grid_spacing_pct = grid_spacing_pct / 100.0
        self.num_grids = num_grids
        self.order_size_pct = order_size_pct
        self.rebalance_threshold = rebalance_threshold

    def compute_grid(
        self,
        current_price: float,
        atr_pct: Optional[float] = None,
        inventory: float = 0.0,
        inventory_limit: float = 1.0,
    ) -> Dict[str, object]:
        """Compute grid orders around current price.

        Args:
            current_price: Current market price
            atr_pct: ATR as percentage of price (if None, uses grid_spacing_pct)
            inventory: Current inventory
            inventory_limit: Maximum inventory

        Returns:
            {
                "buy_orders": [{"price": float, "size_pct": float}, ...],
                "sell_orders": [{"price": float, "size_pct": float}, ...],
                "center_price": float,
                "grid_range_pct": float,
                "total_orders": int,
            }
        """
        spacing = atr_pct / 100.0 if atr_pct else self.grid_spacing_pct
        center = current_price

        # Shift grid center based on inventory
        inventory_ratio = inventory / inventory_limit if inventory_limit != 0 else 0
        inventory_ratio = max(-1.0, min(1.0, inventory_ratio))
        center_shift = -inventory_ratio * spacing * 2  # Shift grid toward reducing inventory
        center = current_price * (1.0 + center_shift)

        buy_orders = []
        sell_orders = []

        for i in range(1, self.num_grids + 1):
            # Buy grid lines below center
            buy_price = center * (1.0 - spacing * i)
            buy_size = self.order_size_pct * (1.0 - inventory_ratio * 0.5)

            # Sell grid lines above center
            sell_price = center * (1.0 + spacing * i)
            sell_size = self.order_size_pct * (1.0 + inventory_ratio * 0.5)

            if buy_size > 0:
                buy_orders.append({
                    "price": round(buy_price, 6),
                    "size_pct": round(max(buy_size, 0.001), 4),
                    "grid_line": i,
                })
            if sell_size > 0:
                sell_orders.append({
                    "price": round(sell_price, 6),
                    "size_pct": round(max(sell_size, 0.001), 4),
                    "grid_line": i,
                })

        grid_range_pct = spacing * self.num_grids * 100

        return {
            "buy_orders": buy_orders,
            "sell_orders": sell_orders,
            "center_price": round(center, 6),
            "grid_range_pct": round(grid_range_pct, 2),
            "total_orders": len(buy_orders) + len(sell_orders),
        }


# ---------------------------------------------------------------------------
# Cross-Exchange Market Making (XEMM) - Hummingbot-style
# ---------------------------------------------------------------------------

class CrossExchangeMaker:
    """Cross-exchange market making (XEMM) inspired by Hummingbot.

    Places maker orders on one exchange (the "maker" side) and hedges
    on another (the "taker" side), capturing the spread difference.

    Key risk: taker fill happens before maker fill (inventory risk)
    Mitigation: small size, fast hedging, inventory limits
    """

    def __init__(
        self,
        min_profit_bps: float = 5.0,     # Minimum profit in bps after fees
        maker_fee_bps: float = 10.0,      # Maker exchange fee (often 0 for makers)
        taker_fee_bps: float = 10.0,      # Taker exchange fee
        max_inventory_pct: float = 0.3,   # Max inventory as % of capital
        hedging_delay_ms: float = 500,    # Max acceptable hedging delay
    ):
        self.min_profit_bps = min_profit_bps
        self.maker_fee_bps = maker_fee_bps
        self.taker_fee_bps = taker_fee_bps
        self.max_inventory_pct = max_inventory_pct
        self.hedging_delay_ms = hedging_delay_ms

    def compute_xemm_quotes(
        self,
        maker_bid: float,
        maker_ask: float,
        taker_bid: float,
        taker_ask: float,
        inventory: float = 0.0,
        capital: float = 1.0,
    ) -> Dict[str, object]:
        """Compute XEMM quotes for cross-exchange market making.

        Args:
            maker_bid: Best bid on maker exchange
            maker_ask: Best ask on maker exchange
            taker_bid: Best bid on taker exchange (where we hedge sells)
            taker_ask: Best ask on taker exchange (where we hedge buys)
            inventory: Current inventory in base units
            capital: Total capital in base units

        Returns:
            {
                "maker_buy_quote": {"price": float, "profit_bps": float},
                "maker_sell_quote": {"price": float, "profit_bps": float},
                "actionable": bool,
                "net_profit_bps": float,
            }
        """
        total_fees_bps = self.maker_fee_bps + self.taker_fee_bps
        min_required_profit_bps = total_fees_bps + self.min_profit_bps

        # Buy on maker, sell on taker (hedge)
        # Maker buy at or below: taker_bid - total_fees - min_profit
        maker_buy_limit = taker_bid * (1.0 - min_required_profit_bps / 10_000)
        maker_buy_profit_bps = (taker_bid - maker_buy_limit) / taker_bid * 10_000 - total_fees_bps

        # Sell on maker, buy on taker (hedge)
        # Maker sell at or above: taker_ask + total_fees + min_profit
        maker_sell_limit = taker_ask * (1.0 + min_required_profit_bps / 10_000)
        maker_sell_profit_bps = (maker_sell_limit - taker_ask) / taker_ask * 10_000 - total_fees_bps

        # Check if quotes are within maker spread
        buy_actionable = maker_buy_limit >= maker_bid and maker_buy_profit_bps > 0
        sell_actionable = maker_sell_limit <= maker_ask and maker_sell_profit_bps > 0

        # Inventory check
        inventory_pct = abs(inventory) / capital if capital > 0 else 0
        if inventory_pct > self.max_inventory_pct:
            if inventory > 0:  # Long — don't place more buy orders
                buy_actionable = False
            else:  # Short — don't place more sell orders
                sell_actionable = False

        net_profit_bps = 0.0
        if buy_actionable:
            net_profit_bps += maker_buy_profit_bps
        if sell_actionable:
            net_profit_bps += maker_sell_profit_bps

        return {
            "maker_buy_quote": {
                "price": round(maker_buy_limit, 6),
                "hedge_price": taker_bid,
                "profit_bps": round(max(maker_buy_profit_bps, 0), 2),
                "actionable": buy_actionable,
            },
            "maker_sell_quote": {
                "price": round(maker_sell_limit, 6),
                "hedge_price": taker_ask,
                "profit_bps": round(max(maker_sell_profit_bps, 0), 2),
                "actionable": sell_actionable,
            },
            "actionable": buy_actionable or sell_actionable,
            "net_profit_bps": round(max(net_profit_bps, 0), 2),
            "total_fees_bps": total_fees_bps,
        }


# ---------------------------------------------------------------------------
# PnL Simulator for Market Making
# ---------------------------------------------------------------------------

class MarketMakingSimulator:
    """Simulate market-making PnL over historical data.

    Runs a bar-by-bar simulation with configurable maker strategy,
    tracking fills, inventory, and PnL.
    """

    def __init__(self, maker: AvellanedaStoikovMaker):
        self.maker = maker

    def simulate(
        self,
        prices: np.ndarray,
        volatilities: np.ndarray,
        initial_capital: float = 10_000.0,
        fill_rate: float = 0.3,  # Probability of fill per bar
    ) -> Dict[str, object]:
        """Run market-making simulation over price series.

        Args:
            prices: Array of mid prices
            volatilities: Array of annualized volatilities (same length)
            initial_capital: Starting capital in quote currency
            fill_rate: Probability of each quote being filled per bar

        Returns:
            {
                "final_pnl": float,
                "final_pnl_pct": float,
                "total_fills": int,
                "max_inventory_pct": float,
                "max_drawdown_pct": float,
                "sharpe_estimate": float,
                "inventory_history": list[float],
                "pnl_history": list[float],
            }
        """
        np.random.seed(42)  # Reproducible

        capital = initial_capital
        inventory = 0.0  # In base units
        base_value = initial_capital / prices[0] if prices[0] > 0 else 0
        inventory_limit = base_value  # Max inventory = initial base value

        pnl_history = [0.0]
        inventory_history = [0.0]
        total_fills = 0
        max_dd = 0.0
        peak_pnl = 0.0

        n = len(prices)
        for i in range(1, n):
            mid = prices[i]
            vol = volatilities[i] if i < len(volatilities) else volatilities[-1]
            t_elapsed = i / n

            quotes = self.maker.compute_quotes(
                mid_price=mid,
                inventory=inventory,
                volatility=vol,
                t_elapsed=t_elapsed,
            )

            # Simulate fills
            bid_filled = np.random.random() < fill_rate
            ask_filled = np.random.random() < fill_rate

            size_pct = self.maker.order_size_pct
            order_size = base_value * size_pct  # In base units

            if bid_filled and inventory < inventory_limit:
                # Buy at bid
                cost = quotes["bid"] * order_size
                if cost <= capital:
                    capital -= cost
                    inventory += order_size
                    total_fills += 1

            if ask_filled and inventory > -inventory_limit:
                # Sell at ask
                revenue = quotes["ask"] * order_size
                if inventory >= order_size:
                    capital += revenue
                    inventory -= order_size
                    total_fills += 1
                elif inventory > 0:
                    # Partial fill
                    capital += quotes["ask"] * inventory
                    inventory = 0
                    total_fills += 1

            # Mark-to-market PnL
            mtm_value = capital + inventory * mid
            pnl = mtm_value - initial_capital
            pnl_pct = pnl / initial_capital

            pnl_history.append(round(pnl_pct * 100, 4))
            inventory_pct = inventory / base_value if base_value > 0 else 0
            inventory_history.append(round(inventory_pct, 4))

            # Drawdown tracking
            if pnl_pct > peak_pnl:
                peak_pnl = pnl_pct
            dd = peak_pnl - pnl_pct
            if dd > max_dd:
                max_dd = dd

        # Final PnL
        final_mtm = capital + inventory * prices[-1]
        final_pnl = final_mtm - initial_capital
        final_pnl_pct = final_pnl / initial_capital * 100

        # Sharpe estimate (annualized, assuming 1-min bars)
        returns = np.diff(pnl_history) if len(pnl_history) > 1 else [0]
        sharpe = float(np.mean(returns) / np.std(returns) * np.sqrt(525_600)) if np.std(returns) > 0 else 0

        return {
            "final_pnl": round(final_pnl, 2),
            "final_pnl_pct": round(final_pnl_pct, 2),
            "total_fills": total_fills,
            "max_inventory_pct": round(max(abs(x) for x in inventory_history), 2),
            "max_drawdown_pct": round(max_dd * 100, 2),
            "sharpe_estimate": round(sharpe, 2),
            "inventory_history": inventory_history,
            "pnl_history": pnl_history,
        }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> int:
    """Test market-making strategies with sample data."""
    print("Market Making Strategies Test")
    print("=" * 60)

    # Avellaneda-Stoikov
    maker = AvellanedaStoikovMaker(gamma=0.1, kappa=1.5)
    quotes = maker.compute_quotes(mid_price=100.0, inventory=0.0, volatility=0.5)
    print(f"\n1. Avellaneda-Stoikov (neutral inventory):")
    for k, v in quotes.items():
        print(f"   {k}: {v}")

    quotes_long = maker.compute_quotes(mid_price=100.0, inventory=0.5, volatility=0.5)
    print(f"\n2. Avellaneda-Stoikov (long inventory):")
    print(f"   bid={quotes_long['bid']}, ask={quotes_long['ask']}, skew={quotes_long['inventory_skew_bps']}bps")

    # Grid Trading
    grid = GridTrader(grid_spacing_pct=0.5, num_grids=5)
    grid_result = grid.compute_grid(current_price=100.0, atr_pct=0.8)
    print(f"\n3. Grid Trading:")
    print(f"   Center: {grid_result['center_price']}, Orders: {grid_result['total_orders']}")
    for o in grid_result["buy_orders"][:3]:
        print(f"   BUY @ {o['price']} ({o['size_pct']}%)")

    # XEMM
    xemm = CrossExchangeMaker(min_profit_bps=5.0)
    xemm_result = xemm.compute_xemm_quotes(
        maker_bid=99.95, maker_ask=100.05,
        taker_bid=99.98, taker_ask=100.02,
    )
    print(f"\n4. Cross-Exchange Market Making:")
    print(f"   Buy quote: {xemm_result['maker_buy_quote']}")
    print(f"   Sell quote: {xemm_result['maker_sell_quote']}")
    print(f"   Net profit: {xemm_result['net_profit_bps']}bps")

    # Simulation
    print(f"\n5. Running simulation...")
    n_bars = 1000
    prices = 100.0 + np.cumsum(np.random.randn(n_bars) * 0.1)
    vols = np.full(n_bars, 0.5)
    sim = MarketMakingSimulator(maker)
    result = sim.simulate(prices, vols)
    print(f"   Final PnL: {result['final_pnl_pct']}%")
    print(f"   Total fills: {result['total_fills']}")
    print(f"   Max drawdown: {result['max_drawdown_pct']}%")
    print(f"   Sharpe estimate: {result['sharpe_estimate']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
