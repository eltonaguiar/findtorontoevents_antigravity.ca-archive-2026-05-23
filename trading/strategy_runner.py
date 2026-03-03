#!/usr/bin/env python3
"""
Strategy Runner — Connects proven strategies to AsterDEX execution.

Runs on a loop (or single-shot), evaluates market conditions,
generates signals from the best strategies, and routes to executor.

Usage:
    # Paper trading (default)
    python -m trading.strategy_runner --mode paper --balance 1000

    # Single scan (no loop)
    python -m trading.strategy_runner --mode paper --once

    # Live trading (requires API keys in .env)
    python -m trading.strategy_runner --mode live --balance 1000
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from trading.position_manager import PositionManager
from trading.asterdex_executor import AsterDEXExecutor


# ── Strategy Configuration ──
# Only strategies that passed the real audit (>55% WR, >30 trades, positive Sharpe)
ENABLED_STRATEGIES = [
    "rsi_oversold_bounce",
    "rsi_overbought_short",
    "connors_rsi2",
]

# Symbols to scan (from playbook research — high activity + good liquidity)
SCAN_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "APTUSDT", "TIAUSDT",
    "DOTUSDT", "ADAUSDT", "AVAXUSDT", "XLMUSDT", "ALGOUSDT",
]

# Scan interval
SCAN_INTERVAL_SEC = 300  # 5 minutes

# TP/SL from playbook research
DEFAULT_TP_PCT = 2.0   # 2% take profit
DEFAULT_SL_PCT = 1.0   # 1% stop loss
MIN_RSI_FOR_LONG = 30  # RSI below this = oversold bounce
MAX_RSI_FOR_SHORT = 70  # RSI above this = overbought short


def _fetch_klines(symbol: str, interval: str = "15m", limit: int = 100) -> List:
    """Fetch klines from Binance (free, no API key)."""
    try:
        url = (
            f"https://api.binance.com/api/v3/klines"
            f"?symbol={symbol}&interval={interval}&limit={limit}"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        print(f"  [ERROR] Klines fetch failed for {symbol}: {e}")
        return []


def _compute_rsi(closes: List[float], period: int = 14) -> Optional[float]:
    """Compute RSI from close prices."""
    if len(closes) < period + 1:
        return None

    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [d if d > 0 else 0 for d in deltas[-period:]]
    losses = [-d if d < 0 else 0 for d in deltas[-period:]]

    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period

    if avg_loss == 0:
        return 100.0

    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 2)


def _compute_connors_rsi(closes: List[float]) -> Optional[float]:
    """Compute Connors RSI-2 (short-term mean reversion)."""
    rsi2 = _compute_rsi(closes, period=2)
    rsi14 = _compute_rsi(closes, period=14)
    if rsi2 is None or rsi14 is None:
        return None

    # Simplified Connors: weighted blend of RSI-2 and RSI-14
    # True Connors uses streak RSI + percent rank, but RSI-2 is the main driver
    return round(rsi2 * 0.7 + rsi14 * 0.3, 2)


def _compute_volume_ratio(volumes: List[float], lookback: int = 20) -> float:
    """Current volume vs average."""
    if len(volumes) < lookback + 1:
        return 1.0
    avg = sum(volumes[-lookback - 1:-1]) / lookback
    return round(volumes[-1] / avg, 2) if avg > 0 else 1.0


class StrategyRunner:
    """Scan markets and generate trading signals."""

    def __init__(self, executor: AsterDEXExecutor):
        self.executor = executor
        self.signals_log: List[Dict] = []

    def scan_all(self) -> List[Dict]:
        """Scan all symbols and return actionable signals."""
        signals = []

        for symbol in SCAN_SYMBOLS:
            klines = _fetch_klines(symbol, "15m", 100)
            if not klines:
                continue

            closes = [float(k[4]) for k in klines]
            volumes = [float(k[5]) for k in klines]
            highs = [float(k[2]) for k in klines]
            lows = [float(k[3]) for k in klines]
            current_price = closes[-1]

            rsi14 = _compute_rsi(closes, 14)
            rsi2 = _compute_rsi(closes, 2)
            connors = _compute_connors_rsi(closes)
            vol_ratio = _compute_volume_ratio(volumes)

            if rsi14 is None:
                continue

            # ── Strategy 1: RSI Oversold Bounce (LONG) ──
            if "rsi_oversold_bounce" in ENABLED_STRATEGIES:
                if rsi14 < MIN_RSI_FOR_LONG and vol_ratio > 1.2:
                    tp = round(current_price * (1 + DEFAULT_TP_PCT / 100), 8)
                    sl = round(current_price * (1 - DEFAULT_SL_PCT / 100), 8)
                    signals.append({
                        "symbol": symbol,
                        "direction": "LONG",
                        "strategy": "rsi_oversold_bounce",
                        "entry_price": current_price,
                        "take_profit": tp,
                        "stop_loss": sl,
                        "confidence": round(min(0.5 + (30 - rsi14) / 100, 0.85), 3),
                        "indicators": {
                            "rsi14": rsi14,
                            "rsi2": rsi2,
                            "vol_ratio": vol_ratio,
                        },
                    })

            # ── Strategy 2: RSI Overbought Short ──
            if "rsi_overbought_short" in ENABLED_STRATEGIES:
                if rsi14 > MAX_RSI_FOR_SHORT and vol_ratio > 1.2:
                    tp = round(current_price * (1 - DEFAULT_TP_PCT / 100), 8)
                    sl = round(current_price * (1 + DEFAULT_SL_PCT / 100), 8)
                    signals.append({
                        "symbol": symbol,
                        "direction": "SHORT",
                        "strategy": "rsi_overbought_short",
                        "entry_price": current_price,
                        "take_profit": tp,
                        "stop_loss": sl,
                        "confidence": round(min(0.5 + (rsi14 - 70) / 100, 0.85), 3),
                        "indicators": {
                            "rsi14": rsi14,
                            "rsi2": rsi2,
                            "vol_ratio": vol_ratio,
                        },
                    })

            # ── Strategy 3: Connors RSI-2 Mean Reversion ──
            if "connors_rsi2" in ENABLED_STRATEGIES and connors is not None:
                if connors < 10:  # Extreme oversold on RSI-2
                    tp = round(current_price * (1 + DEFAULT_TP_PCT / 100), 8)
                    sl = round(current_price * (1 - DEFAULT_SL_PCT / 100), 8)
                    signals.append({
                        "symbol": symbol,
                        "direction": "LONG",
                        "strategy": "connors_rsi2",
                        "entry_price": current_price,
                        "take_profit": tp,
                        "stop_loss": sl,
                        "confidence": round(min(0.6 + (10 - connors) / 50, 0.90), 3),
                        "indicators": {
                            "connors_rsi": connors,
                            "rsi2": rsi2,
                            "rsi14": rsi14,
                            "vol_ratio": vol_ratio,
                        },
                    })
                elif connors > 90:  # Extreme overbought on RSI-2
                    tp = round(current_price * (1 - DEFAULT_TP_PCT / 100), 8)
                    sl = round(current_price * (1 + DEFAULT_SL_PCT / 100), 8)
                    signals.append({
                        "symbol": symbol,
                        "direction": "SHORT",
                        "strategy": "connors_rsi2",
                        "entry_price": current_price,
                        "take_profit": tp,
                        "stop_loss": sl,
                        "confidence": round(min(0.6 + (connors - 90) / 50, 0.90), 3),
                        "indicators": {
                            "connors_rsi": connors,
                            "rsi2": rsi2,
                            "rsi14": rsi14,
                            "vol_ratio": vol_ratio,
                        },
                    })

        # Sort by confidence descending
        signals.sort(key=lambda s: s["confidence"], reverse=True)
        return signals

    def execute_signals(self, signals: List[Dict], max_new: int = 2) -> List[Dict]:
        """Execute the top signals (respecting position limits)."""
        executed = []

        for sig in signals[:max_new]:
            # Calculate position size (1% of balance)
            balance = self.executor.pm.get_balance()
            risk_usd = balance * 0.01
            quantity = round(risk_usd / sig["entry_price"], 6)

            if quantity <= 0:
                continue

            result = self.executor.place_order(
                symbol=sig["symbol"],
                direction=sig["direction"],
                quantity=quantity,
                entry_price=sig["entry_price"],
                take_profit=sig["take_profit"],
                stop_loss=sig["stop_loss"],
                strategy=sig["strategy"],
            )

            if result:
                executed.append(result)
                self.signals_log.append({
                    **sig,
                    "executed": True,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
            else:
                self.signals_log.append({
                    **sig,
                    "executed": False,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })

        return executed

    def run_loop(self, interval: int = SCAN_INTERVAL_SEC):
        """Main trading loop."""
        print(f"\n{'='*60}")
        print(f"  STRATEGY RUNNER — {'PAPER' if self.executor.paper_mode else 'LIVE'} MODE")
        print(f"  Scanning {len(SCAN_SYMBOLS)} symbols every {interval}s")
        print(f"  Strategies: {', '.join(ENABLED_STRATEGIES)}")
        print(f"{'='*60}\n")

        while True:
            try:
                now = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
                print(f"\n[{now}] Scanning...")

                # Check TP/SL on open positions
                closed = self.executor.check_tp_sl()
                if closed:
                    for c in closed:
                        print(f"  [AUTO-CLOSE] {c['symbol']} {c['reason']} | PnL: ${c['pnl_usd']:+.2f}")

                # Scan for new signals
                signals = self.scan_all()
                print(f"  Found {len(signals)} signals")

                for sig in signals[:5]:
                    print(
                        f"    {sig['symbol']:12s} {sig['direction']:5s} "
                        f"conf={sig['confidence']:.3f} "
                        f"RSI={sig['indicators'].get('rsi14', '?')} "
                        f"vol={sig['indicators'].get('vol_ratio', '?')}x "
                        f"[{sig['strategy']}]"
                    )

                # Execute top signals
                if signals:
                    executed = self.execute_signals(signals, max_new=2)
                    if executed:
                        print(f"  Executed {len(executed)} orders")

                # Dashboard
                self.executor.pm.print_dashboard()

                # Save signal log
                log_path = Path("trading/data/signals_log.json")
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log_path.write_text(
                    json.dumps(self.signals_log[-100:], indent=2, default=str),
                    encoding="utf-8",
                )

                time.sleep(interval)

            except KeyboardInterrupt:
                print("\n\nStopping strategy runner...")
                self.executor.pm.print_dashboard()
                break
            except Exception as e:
                print(f"  [ERROR] {e}")
                time.sleep(30)

    def run_once(self):
        """Single scan + execute (no loop)."""
        # Check TP/SL first
        closed = self.executor.check_tp_sl()

        # Scan
        signals = self.scan_all()
        print(f"\nFound {len(signals)} signals:")
        for sig in signals:
            print(
                f"  {sig['symbol']:12s} {sig['direction']:5s} "
                f"conf={sig['confidence']:.3f} | "
                f"RSI={sig['indicators'].get('rsi14', '?')} "
                f"vol={sig['indicators'].get('vol_ratio', '?')}x "
                f"[{sig['strategy']}]"
            )

        if signals:
            executed = self.execute_signals(signals, max_new=2)
            print(f"\nExecuted {len(executed)} orders")

        self.executor.pm.print_dashboard()
        return signals


def main():
    parser = argparse.ArgumentParser(description="Strategy Runner for AsterDEX")
    parser.add_argument("--mode", choices=["paper", "live"], default="paper")
    parser.add_argument("--balance", type=float, default=1000.0)
    parser.add_argument("--once", action="store_true", help="Single scan, no loop")
    parser.add_argument("--interval", type=int, default=SCAN_INTERVAL_SEC)
    args = parser.parse_args()

    pm = PositionManager(initial_balance=args.balance)
    executor = AsterDEXExecutor(pm, paper_mode=(args.mode == "paper"))
    runner = StrategyRunner(executor)

    if args.once:
        runner.run_once()
    else:
        runner.run_loop(interval=args.interval)


if __name__ == "__main__":
    main()
