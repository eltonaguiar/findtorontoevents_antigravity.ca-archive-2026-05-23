"""
Backtest New Baby Strategies By Asset Class
===========================================

Runs historical backtests for baby strategies across:
- CRYPTO
- FOREX
- EQUITY
- COMMODITY

Batch A — original daily templates (liquidity trap, range reset, gap reclaim, false breakdown).
Batch B — Apr 2026 research set: realized skew, Connors RSI(2) regime, 52w pullback, vol-compression trend pullback.
Batch C — round 2 (orthogonal tests): BB squeeze breakout, forex trend breakout, low-vol equity pullback, 12–1 commodity dip.
Batch D — mega-sweep promoted: Donchian+ADX breakout presets (commodity 55d / forex 20d).
For OOS splits + Monte Carlo bootstrap on trade returns, run `backtest_protocol_baby_batch.py` and
`backtest_protocol_baby_batch_round2.py` (TESTING_PROTOCOL.MD Layers 2 and 5).
For PSR / deflated Sharpe / BH-FDR on trade returns, run `quant_style_validation_suite.py` → `quant_validation_results.json`.
For mass parameter sweeps across expanded symbol universes, run `mega_sweep_runner.py` → `mega_sweep_results.json`.

Data source:
- yfinance daily OHLCV (real market data)
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

try:
    import yfinance as yf
except ImportError as exc:
    raise SystemExit("yfinance is required. Install with: pip install yfinance") from exc

from commodity_breakout_failure_reversal import CommodityBreakoutFailureReversalStrategy
from donchian_adx_trend_breakout import (
    CommodityDonchian55AdxBreakoutStrategy,
    ForexDonchian20AdxBreakoutStrategy,
)
from commodity_mom12_1_trend_dip import CommodityMom121TrendDipStrategy
from commodity_vol_compression_trend_pullback import CommodityVolCompressionTrendPullbackStrategy
from crypto_bb_squeeze_breakout_momentum import CryptoBbSqueezeBreakoutMomentumStrategy
from crypto_liquidity_trap_reversion import CryptoLiquidityTrapReversionStrategy
from crypto_realized_skew_contrarian import CryptoRealizedSkewContrarianStrategy
from equity_atr_gap_reclaim import EquityAtrGapReclaimStrategy
from equity_52w_high_pullback_momentum import Equity52wHighPullbackMomentumStrategy
from equity_low_vol_momentum_pullback import EquityLowVolMomentumPullbackStrategy
from forex_connors_rsi2_regime import ForexConnorsRsi2RegimeStrategy
from forex_range_reset_reversion import ForexRangeResetReversionStrategy
from forex_trend_breakout_atr_confirm import ForexTrendBreakoutAtrConfirmStrategy


@dataclass
class BacktestMetrics:
    symbol: str
    asset_class: str
    strategy: str
    trades: int
    win_rate: float
    profit_factor: float
    total_return_pct: float
    avg_trade_pct: float
    max_drawdown_pct: float


def _to_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [str(c[0]).lower() for c in out.columns]
    else:
        out.columns = [str(c).lower() for c in out.columns]
    out = out[[c for c in ["open", "high", "low", "close", "volume"] if c in out.columns]]
    return out.dropna()


def _simulate(df: pd.DataFrame, signals: list[dict]) -> BacktestMetrics:
    if not signals:
        return BacktestMetrics("", "", "", 0, 0.0, 0.0, 0.0, 0.0, 0.0)

    close = df["close"].astype(float).to_numpy()
    high = df["high"].astype(float).to_numpy()
    low = df["low"].astype(float).to_numpy()

    rets: list[float] = []
    equity = [1.0]
    next_allowed = 0

    for sig in sorted(signals, key=lambda x: int(x.get("bar_index", 0))):
        i = int(sig.get("bar_index", 0))
        if i >= len(df) - 2 or i < next_allowed:
            continue

        side = str(sig.get("side", "LONG")).upper()
        entry = float(sig["entry_price"])
        tp = float(sig["take_profit"])
        sl = float(sig["stop_loss"])
        max_hold = int(sig.get("max_hold_days", 10))

        exit_px = close[min(i + max_hold, len(df) - 1)]
        exit_idx = min(i + max_hold, len(df) - 1)

        for j in range(i + 1, min(i + max_hold + 1, len(df))):
            if side == "LONG":
                if high[j] >= tp:
                    exit_px = tp
                    exit_idx = j
                    break
                if low[j] <= sl:
                    exit_px = sl
                    exit_idx = j
                    break
            else:
                if low[j] <= tp:
                    exit_px = tp
                    exit_idx = j
                    break
                if high[j] >= sl:
                    exit_px = sl
                    exit_idx = j
                    break

        if side == "LONG":
            ret = (exit_px - entry) / max(1e-9, entry)
        else:
            ret = (entry - exit_px) / max(1e-9, entry)

        rets.append(float(ret))
        equity.append(equity[-1] * (1.0 + ret))
        next_allowed = exit_idx + 1

    if not rets:
        return BacktestMetrics("", "", "", 0, 0.0, 0.0, 0.0, 0.0, 0.0)

    wins = [r for r in rets if r > 0]
    losses = [r for r in rets if r <= 0]
    win_rate = 100.0 * len(wins) / len(rets)
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = gross_win / gross_loss if gross_loss > 0 else 999.0
    total_return_pct = (equity[-1] - 1.0) * 100.0
    avg_trade_pct = np.mean(rets) * 100.0

    eq = np.array(equity)
    run_max = np.maximum.accumulate(eq)
    drawdown = (eq - run_max) / np.maximum(run_max, 1e-9)
    max_drawdown_pct = abs(float(drawdown.min() * 100.0))

    return BacktestMetrics(
        symbol="",
        asset_class="",
        strategy="",
        trades=len(rets),
        win_rate=round(win_rate, 2),
        profit_factor=round(float(profit_factor), 2),
        total_return_pct=round(float(total_return_pct), 2),
        avg_trade_pct=round(float(avg_trade_pct), 3),
        max_drawdown_pct=round(float(max_drawdown_pct), 2),
    )


def _download(symbol: str, years: str = "10y") -> pd.DataFrame:
    df = yf.download(symbol, period=years, interval="1d", auto_adjust=False, progress=False)
    if df is None or len(df) < 300:
        return pd.DataFrame()
    return _to_ohlcv(df)


def run() -> dict:
    batches: list[tuple[str, dict]] = [
        (
            "legacy_core",
            {
                "CRYPTO": {
                    "symbols": ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD"],
                    "strategy": CryptoLiquidityTrapReversionStrategy(),
                },
                "FOREX": {
                    "symbols": ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X"],
                    "strategy": ForexRangeResetReversionStrategy(),
                },
                "EQUITY": {
                    "symbols": ["SPY", "QQQ", "NVDA", "MSFT"],
                    "strategy": EquityAtrGapReclaimStrategy(),
                },
                "COMMODITY": {
                    "symbols": ["GLD", "SLV", "USO", "DBC"],
                    "strategy": CommodityBreakoutFailureReversalStrategy(),
                },
            },
        ),
        (
            "protocol_research_apr2026",
            {
                "CRYPTO": {
                    "symbols": ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD"],
                    "strategy": CryptoRealizedSkewContrarianStrategy(),
                },
                "FOREX": {
                    "symbols": ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X"],
                    "strategy": ForexConnorsRsi2RegimeStrategy(),
                },
                "EQUITY": {
                    "symbols": ["SPY", "QQQ", "NVDA", "MSFT"],
                    "strategy": Equity52wHighPullbackMomentumStrategy(),
                },
                "COMMODITY": {
                    "symbols": ["GLD", "SLV", "USO", "DBC"],
                    "strategy": CommodityVolCompressionTrendPullbackStrategy(),
                },
            },
        ),
        (
            "protocol_round2_apr2026",
            {
                "CRYPTO": {
                    "symbols": ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD"],
                    "strategy": CryptoBbSqueezeBreakoutMomentumStrategy(),
                },
                "FOREX": {
                    "symbols": ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X"],
                    "strategy": ForexTrendBreakoutAtrConfirmStrategy(),
                },
                "EQUITY": {
                    "symbols": ["SPY", "QQQ", "NVDA", "MSFT"],
                    "strategy": EquityLowVolMomentumPullbackStrategy(),
                },
                "COMMODITY": {
                    "symbols": ["GLD", "SLV", "USO", "DBC"],
                    "strategy": CommodityMom121TrendDipStrategy(),
                },
            },
        ),
        (
            "mega_sweep_promoted_apr2026",
            {
                "COMMODITY": {
                    "symbols": ["DBC", "GLD", "SLV", "USO"],
                    "strategy": CommodityDonchian55AdxBreakoutStrategy(),
                },
                "FOREX": {
                    "symbols": ["USDJPY=X", "EURUSD=X", "GBPUSD=X", "AUDUSD=X"],
                    "strategy": ForexDonchian20AdxBreakoutStrategy(),
                },
            },
        ),
    ]

    rows: list[dict] = []
    class_rollup: dict[str, dict] = {}

    for batch_name, universe in batches:
        for asset_class, cfg in universe.items():
            strat = cfg["strategy"]
            class_returns: list[float] = []
            class_trades = 0
            class_wins_weight = 0.0
            batch_rows: list[dict] = []

            for symbol in cfg["symbols"]:
                df = _download(symbol)
                if df.empty:
                    continue

                signals = strat.generate_signals(df, symbol)
                m = _simulate(df, signals)
                if m.trades == 0:
                    continue

                m.symbol = symbol
                m.asset_class = asset_class
                m.strategy = strat.NAME
                d = asdict(m)
                d["batch"] = batch_name
                rows.append(d)
                batch_rows.append(d)

                class_returns.append(m.total_return_pct)
                class_trades += m.trades
                class_wins_weight += m.win_rate * m.trades

            if class_trades > 0:
                key = f"{batch_name}::{asset_class}::{strat.NAME}"
                class_rollup[key] = {
                    "batch": batch_name,
                    "asset_class": asset_class,
                    "strategy": strat.NAME,
                    "symbols_tested": len(batch_rows),
                    "total_trades": class_trades,
                    "avg_win_rate": round(class_wins_weight / class_trades, 2),
                    "avg_total_return_pct": round(float(np.mean(class_returns)), 2),
                    "best_symbol": max(batch_rows, key=lambda x: x["total_return_pct"])["symbol"],
                }

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "results": rows,
        "asset_class_summary": class_rollup,
    }

    out_path = Path(__file__).resolve().parent / "new_asset_class_backtest_results.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    print(f"\nSaved results to: {out_path}")
    return payload


if __name__ == "__main__":
    run()
