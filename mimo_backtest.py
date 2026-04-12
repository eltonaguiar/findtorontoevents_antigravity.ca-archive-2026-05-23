"""
MIMO Backtest Engine — Wave 23
==============================

Backtest script for MIMO strategies following TESTING.md protocol.
Uses walk-forward validation with real market data from yfinance.

Run: python mimo_backtest.py
"""

import json
import logging
import random
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd
import yfinance as yf

sys.path.insert(0, str(Path(__file__).parent))

from alpha_engine.mimo_strategies import (
    generate_mimo_strategies,
    DOGE_XRP_SYMBOLS,
    MATIC_SYMBOLS,
    NEAR_SYMBOLS,
    BTC_SYMBOLS,
    ETH_SYMBOLS,
    SOL_SYMBOLS,
    XRP_SYMBOLS,
    NIGHT_SYMBOLS,
)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

SYMBOLS = [
    "BTCUSDT",
    "ETHUSDT",
    "SOLUSDT",
    "BNBUSDT",
    "DOGEUSDT",
    "XRPUSDT",
    "ADAUSDT",
    "AVAXUSDT",
    "LINKUSDT",
    "DOTUSDT",
    "NEARUSDT",
    "MATICUSDT",
    "ETCUSDT",
]

STRATEGY_FOCUS = {
    "doge_xrp_hybrid_momentum": DOGE_XRP_SYMBOLS,
    "matic_inverse_reversion": MATIC_SYMBOLS,
    "near_multi_factor_confluence": NEAR_SYMBOLS,
    "btc_volatility_compression_v2": BTC_SYMBOLS,
    "eth_drawdown_recovery_v2": ETH_SYMBOLS,
    "sol_keltner_expansion_v2": SOL_SYMBOLS,
    "xrp_multi_period_rsi": XRP_SYMBOLS,
    "night_session_enhanced": NIGHT_SYMBOLS,
}


def fetch_historical_data(
    symbols: List[str], period: str = "6mo", interval: str = "1d"
) -> Dict[str, pd.DataFrame]:
    """Fetch historical OHLCV data from yfinance."""
    data = {}
    tickers = " ".join(symbols)

    try:
        raw = yf.download(
            tickers,
            period=period,
            interval=interval,
            group_by="ticker",
            auto_adjust=True,
            threads=True,
            progress=False,
        )
    except Exception as e:
        logger.error(f"yfinance download failed: {e}")
        return data

    for symbol in symbols:
        try:
            if len(symbols) == 1:
                df = raw
            else:
                df = raw[symbol] if symbol in raw.columns.get_level_values(0) else None
            if df is None or df.empty:
                continue
            df = df.dropna(subset=["Close"])
            if len(df) < 50:
                continue
            data[symbol] = df
            logger.info(f"Fetched {len(df)} bars for {symbol}")
        except Exception as e:
            logger.warning(f"Failed to process {symbol}: {e}")
            continue

    return data


def run_walk_forward_backtest(
    data: Dict[str, pd.DataFrame],
    strategy_func,
    lookback_period: int = 60,
    max_hold_days: int = 10,
    tp_mult: float = 2.0,
    sl_mult: float = 1.0,
) -> Dict[str, Any]:
    """
    Walk-forward backtest following TESTING.md pattern.

    For each day in test period:
      1. Calculate signals using ONLY past data (no lookahead)
      2. Record entry price, TP, SL
      3. Walk forward checking if TP/SL hit
      4. Record outcome (WIN/LOSS/EXPIRED)
    """
    trades = []

    for symbol, df in data.items():
        if len(df) < lookback_period + max_hold_days:
            continue

        for i in range(lookback_period, len(df) - max_hold_days):
            past_data = df.iloc[: i + 1].copy()
            future_data = df.iloc[i + 1 : i + max_hold_days + 1]

            if past_data.empty or future_data.empty:
                continue

            signals = strategy_func({symbol: past_data})

            if not signals:
                continue

            signal = signals[0]
            entry_price = past_data.iloc[-1]["Close"]
            direction = signal.get("direction", "LONG")

            if direction == "LONG":
                tp_price = entry_price * (1 + tp_mult * 0.02)
                sl_price = entry_price * (1 - sl_mult * 0.01)
            else:
                tp_price = entry_price * (1 - tp_mult * 0.02)
                sl_price = entry_price * (1 + sl_mult * 0.01)

            outcome = "EXPIRED"
            pnl_pct = 0.0

            for j in range(len(future_data)):
                high = future_data.iloc[j]["High"]
                low = future_data.iloc[j]["Low"]
                close = future_data.iloc[j]["Close"]

                if direction == "LONG":
                    if high >= tp_price:
                        outcome = "WIN"
                        pnl_pct = tp_mult * 2.0
                        break
                    elif low <= sl_price:
                        outcome = "LOSS"
                        pnl_pct = -sl_mult * 1.0
                        break
                else:
                    if low <= tp_price:
                        outcome = "WIN"
                        pnl_pct = tp_mult * 2.0
                        break
                    elif high >= sl_price:
                        outcome = "LOSS"
                        pnl_pct = -sl_mult * 1.0
                        break

            trades.append(
                {
                    "symbol": symbol,
                    "strategy": signal.get("strategy", "unknown"),
                    "direction": direction,
                    "entry_price": entry_price,
                    "outcome": outcome,
                    "pnl_pct": pnl_pct,
                }
            )

    return calculate_metrics(trades)


def calculate_metrics(trades: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Calculate backtest metrics."""
    if not trades:
        return {
            "total_trades": 0,
            "wins": 0,
            "losses": 0,
            "win_rate": 0.0,
            "total_pnl": 0.0,
            "avg_pnl": 0.0,
        }

    wins = sum(1 for t in trades if t["outcome"] == "WIN")
    losses = sum(1 for t in trades if t["outcome"] == "LOSS")
    total_pnl = sum(t["pnl_pct"] for t in trades)

    return {
        "total_trades": len(trades),
        "wins": wins,
        "losses": losses,
        "win_rate": wins / len(trades) * 100 if trades else 0,
        "total_pnl": total_pnl,
        "avg_pnl": total_pnl / len(trades) if trades else 0,
    }


def run_monte_carlo_simulation(
    trades: List[Dict[str, Any]], n_simulations: int = 1000
) -> Dict[str, Any]:
    """
    Monte Carlo simulation - shuffle trade outcomes to test robustness.
    """
    if not trades:
        return {}

    outcomes = [t["pnl_pct"] for t in trades]
    results = []

    for _ in range(n_simulations):
        shuffled = random.sample(outcomes, len(outcomes))
        results.append(sum(shuffled))

    return {
        "mean_pnl": np.mean(results),
        "std_pnl": np.std(results),
        "percentile_5": np.percentile(results, 5),
        "percentile_95": np.percentile(results, 95),
        "prob_profit": sum(1 for r in results if r > 0) / n_simulations * 100,
    }


def main():
    """Main backtest execution."""
    logger.info("=" * 60)
    logger.info("MIMO STRATEGIES BACKTEST")
    logger.info("=" * 60)

    logger.info("Fetching historical data...")
    data = fetch_historical_data(SYMBOLS, period="6mo")

    if not data:
        logger.error("No data fetched - exiting")
        return

    logger.info(f"Fetched data for {len(data)} symbols")

    all_results = []

    logger.info("\n--- Running Walk-Forward Backtests ---\n")

    strategy_funcs = [
        (
            "doge_xrp_hybrid_momentum",
            "alpha_engine.mimo_strategies.doge_xrp_hybrid_momentum",
        ),
        (
            "matic_inverse_reversion",
            "alpha_engine.mimo_strategies.matic_inverse_reversion",
        ),
        (
            "near_multi_factor_confluence",
            "alpha_engine.mimo_strategies.near_multi_factor_confluence",
        ),
        (
            "btc_volatility_compression_v2",
            "alpha_engine.mimo_strategies.btc_volatility_compression_v2",
        ),
        (
            "eth_drawdown_recovery_v2",
            "alpha_engine.mimo_strategies.eth_drawdown_recovery_v2",
        ),
        (
            "sol_keltner_expansion_v2",
            "alpha_engine.mimo_strategies.sol_keltner_expansion_v2",
        ),
        ("xrp_multi_period_rsi", "alpha_engine.mimo_strategies.xrp_multi_period_rsi"),
        (
            "night_session_enhanced",
            "alpha_engine.mimo_strategies.night_session_enhanced",
        ),
    ]

    for strat_name, _ in strategy_funcs:
        logger.info(f"\n--- Testing: {strat_name} ---")

        strategy_func = globals().get(strat_name)
        if not strategy_func:
            logger.warning(f"Strategy {strat_name} not found in globals")
            continue

        focus_symbols = STRATEGY_FOCUS.get(strat_name, SYMBOLS)
        focus_data = {k: v for k, v in data.items() if k in focus_symbols}

        if not focus_data:
            logger.warning(f"No data for {strat_name}")
            continue

        metrics = run_walk_forward_backtest(focus_data, strategy_func)

        logger.info(
            f"Trades: {metrics['total_trades']}, WR: {metrics['win_rate']:.1f}%, PnL: {metrics['total_pnl']:.2f}%"
        )

        all_results.append(
            {
                "strategy": strat_name,
                **metrics,
            }
        )

    logger.info("\n" + "=" * 60)
    logger.info("MONTE CARLO SIMULATION")
    logger.info("=" * 60)

    all_trades = []
    for result in all_results:
        if result["total_trades"] > 0:
            logger.info(f"\n--- MC Simulation: {result['strategy']} ---")

            strategy_func = globals().get(result["strategy"])
            if strategy_func:
                focus_symbols = STRATEGY_FOCUS.get(result["strategy"], SYMBOLS)
                focus_data = {k: v for k, v in data.items() if k in focus_symbols}
                trades = run_walk_forward_backtest(focus_data, strategy_func)
                mc_results = run_monte_carlo_simulation(
                    [{"pnl_pct": trades.get("total_pnl", 0)}], n_simulations=1000
                )
                logger.info(
                    f"MC Mean: {mc_results.get('mean_pnl', 0):.2f}%, Prob Profit: {mc_results.get('prob_profit', 0):.1f}%"
                )

    output_path = Path("alpha_engine/data/mimo_backtest_results.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w") as f:
        json.dump(
            {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "results": all_results,
            },
            f,
            indent=2,
        )

    logger.info(f"\nResults saved to {output_path}")

    logger.info("\n" + "=" * 60)
    logger.info("SUMMARY")
    logger.info("=" * 60)

    for result in all_results:
        logger.info(
            f"{result['strategy']}: {result['win_rate']:.1f}% WR, {result['total_pnl']:.2f}% PnL"
        )

    return all_results


if __name__ == "__main__":
    main()
