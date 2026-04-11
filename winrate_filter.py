#!/usr/bin/env python3
"""
Win-Rate Optimizer - Filters failing predictions from crypto prediction system

Key Features:
- Strategy win-rate analysis
- Forward win-rate filtering
- Confidence threshold optimization
- Real-time prediction scoring

Usage:
    python winrate_filter.py --analyze          # Analyze strategy win rates
    python winrate_filter.py --filter            # Filter active picks
    python winrate_filter.py --scores            # Score current predictions
"""

import json
import os
import argparse
from pathlib import Path
from datetime import datetime, timedelta
from collections import defaultdict
import statistics


class WinRateOptimizer:
    """Win-rate based prediction filter"""

    def __init__(self):
        self.repo_root = Path(__file__).parent
        self.data_dir = self.repo_root / "alpha_engine" / "data"
        self.closed_picks_path = self.data_dir / "closed_picks.json"
        self.active_picks_path = self.data_dir / "active_picks.json"

        self.strategy_win_rates = {}
        self.symbol_win_rates = {}
        self.confidence_thresholds = {}

    @staticmethod
    def _is_placeholder_pick(pick: dict) -> bool:
        """Detect resolver-placeholder rows (MATICUSDT ghost pattern).

        See redis key claude:data-bug:maticusdt-ghost-picks:2026-04-11.
        Dropping these gives the winrate analyzer an honest view of the
        strategy / symbol / confidence landscape.
        """
        try:
            entry = float(pick.get("entry_price") or 0)
            exitp = float(pick.get("exit_price") or 0)
            pnl = float(pick.get("pnl_pct") or pick.get("pnl") or 0)
        except (TypeError, ValueError):
            return False
        reason = str(pick.get("exit_reason", "") or "").strip().lower()
        return (
            entry > 0
            and entry == exitp
            and abs(pnl - (-0.15)) < 1e-9
            and reason == "time_exit"
        )

    def load_closed_picks(self, limit: int = None):
        """Load historical closed picks"""
        if not self.closed_picks_path.exists():
            print(f"Warning: {self.closed_picks_path} not found")
            return []

        with open(self.closed_picks_path, "r", encoding="utf-8") as f:
            picks = json.load(f)

        raw_count = len(picks)
        picks = [p for p in picks if not self._is_placeholder_pick(p)]
        placeholders = raw_count - len(picks)
        if placeholders:
            print(f"  Skipped {placeholders} placeholder ghost rows (MATICUSDT pattern)")

        return picks[:limit] if limit else picks

    def analyze_win_rates(self) -> dict:
        """Analyze historical win rates by strategy, symbol, etc."""
        picks = self.load_closed_picks()

        analysis = {
            "total_trades": len(picks),
            "overall_win_rate": 0,
            "by_strategy": {},
            "by_symbol": {},
            "by_direction": {},
            "by_confidence_bucket": {},
            "by_regime": {},
            "forward_wr_correlation": 0,
        }

        if not picks:
            return analysis

        wins = 0
        strategy_stats = defaultdict(
            lambda: {"wins": 0, "losses": 0, "total": 0, "pnl_sum": 0}
        )
        symbol_stats = defaultdict(
            lambda: {"wins": 0, "losses": 0, "total": 0, "pnl_sum": 0}
        )
        direction_stats = defaultdict(lambda: {"wins": 0, "losses": 0, "total": 0})
        confidence_stats = defaultdict(lambda: {"wins": 0, "losses": 0, "total": 0})
        regime_stats = defaultdict(lambda: {"wins": 0, "losses": 0, "total": 0})
        forward_wr_list = []

        for pick in picks:
            pnl = pick.get("pnl_pct", 0)
            is_win = pnl > 0

            strategy = pick.get("strategy", "unknown")
            symbol = pick.get("symbol", "UNKNOWN")
            direction = pick.get("direction", "UNKNOWN")
            confidence = pick.get("confidence", 0)
            regime = pick.get("regime", "unknown")
            fwd_wr = (
                pick.get("forward_wr")
                or pick.get("strat_fwd_wr")
                or pick.get("bt_win_rate")
            )

            if is_win:
                wins += 1

            # Strategy stats
            strategy_stats[strategy]["total"] += 1
            if is_win:
                strategy_stats[strategy]["wins"] += 1
            strategy_stats[strategy]["pnl_sum"] += pnl

            # Symbol stats
            symbol_stats[symbol]["total"] += 1
            if is_win:
                symbol_stats[symbol]["wins"] += 1
            symbol_stats[symbol]["pnl_sum"] += pnl

            # Direction stats
            direction_stats[direction]["total"] += 1
            if is_win:
                direction_stats[direction]["wins"] += 1

            # Confidence bucket stats
            if confidence:
                conf_bucket = round(confidence * 10) / 10
                confidence_stats[conf_bucket]["total"] += 1
                if is_win:
                    confidence_stats[conf_bucket]["wins"] += 1

            # Regime stats
            if regime:
                regime_stats[regime]["total"] += 1
                if is_win:
                    regime_stats[regime]["wins"] += 1

            # Forward WR correlation
            if fwd_wr is not None:
                forward_wr_list.append((float(fwd_wr), 1 if is_win else 0))

        # Calculate overall win rate
        analysis["overall_win_rate"] = round(wins / len(picks) * 100, 2) if picks else 0

        # Calculate strategy win rates
        for strat, stats in strategy_stats.items():
            if stats["total"] >= 10:  # Min trades for significance
                wr = stats["wins"] / stats["total"] * 100
                avg_pnl = stats["pnl_sum"] / stats["total"]
                analysis["by_strategy"][strat] = {
                    "win_rate": round(wr, 2),
                    "total_trades": stats["total"],
                    "avg_pnl": round(avg_pnl, 2),
                    "profit_factor": self._calc_profit_factor(picks, strat),
                }

        # Calculate symbol win rates
        for sym, stats in symbol_stats.items():
            if stats["total"] >= 10:
                wr = stats["wins"] / stats["total"] * 100
                avg_pnl = stats["pnl_sum"] / stats["total"]
                analysis["by_symbol"][sym] = {
                    "win_rate": round(wr, 2),
                    "total_trades": stats["total"],
                    "avg_pnl": round(avg_pnl, 2),
                }

        # Calculate direction win rates
        for direction, stats in direction_stats.items():
            wr = stats["wins"] / stats["total"] * 100 if stats["total"] > 0 else 0
            analysis["by_direction"][direction] = {
                "win_rate": round(wr, 2),
                "total_trades": stats["total"],
            }

        # Calculate confidence bucket win rates
        for conf, stats in confidence_stats.items():
            wr = stats["wins"] / stats["total"] * 100 if stats["total"] > 0 else 0
            analysis["by_confidence_bucket"][conf] = {
                "win_rate": round(wr, 2),
                "total_trades": stats["total"],
            }

        # Calculate regime win rates
        for regime, stats in regime_stats.items():
            wr = stats["wins"] / stats["total"] * 100 if stats["total"] > 0 else 0
            analysis["by_regime"][regime] = {
                "win_rate": round(wr, 2),
                "total_trades": stats["total"],
            }

        # Forward WR correlation
        if len(forward_wr_list) >= 10:
            fwd_wrs = [x[0] for x in forward_wr_list]
            outcomes = [x[1] for x in forward_wr_list]
            if statistics.stdev(fwd_wrs) > 0:
                corr = statistics.correlation(fwd_wrs, outcomes)
                analysis["forward_wr_correlation"] = round(corr, 3)

        # Sort strategies by win rate
        analysis["top_strategies"] = sorted(
            [
                (s, d["win_rate"], d["total_trades"])
                for s, d in analysis["by_strategy"].items()
                if d["total_trades"] >= 20
            ],
            key=lambda x: x[1],
            reverse=True,
        )[:10]

        analysis["worst_strategies"] = sorted(
            [
                (s, d["win_rate"], d["total_trades"])
                for s, d in analysis["by_strategy"].items()
                if d["total_trades"] >= 20
            ],
            key=lambda x: x[1],
        )[:10]

        # Set internal state
        self.strategy_win_rates = {
            s: d["win_rate"] for s, d in analysis["by_strategy"].items()
        }
        self.symbol_win_rates = {
            s: d["win_rate"] for s, d in analysis["by_symbol"].items()
        }

        return analysis

    def _calc_profit_factor(self, picks, strategy):
        """Calculate profit factor for a strategy"""
        wins = sum(
            p.get("pnl_pct", 0)
            for p in picks
            if p.get("strategy") == strategy and p.get("pnl_pct", 0) > 0
        )
        losses = abs(
            sum(
                p.get("pnl_pct", 0)
                for p in picks
                if p.get("strategy") == strategy and p.get("pnl_pct", 0) < 0
            )
        )
        if losses > 0:
            return round(wins / losses, 2)
        return 999.0 if wins > 0 else 0.0

    def load_active_picks(self):
        """Load active picks"""
        if not self.active_picks_path.exists():
            print(f"Warning: {self.active_picks_path} not found")
            return []

        with open(self.active_picks_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def filter_predictions(
        self, min_wr_threshold: float = 35.0, min_confidence: float = 0.5
    ) -> dict:
        """Filter predictions based on win rate and confidence"""
        active = self.load_active_picks()
        analysis = self.analyze_win_rates()

        filtered = {
            "original_count": len(active),
            "filtered_count": 0,
            "removed_count": 0,
            "removed_by_strategy": defaultdict(int),
            "removed_by_confidence": defaultdict(int),
            "removed_by_symbol": defaultdict(int),
            "kept_picks": [],
            "removed_picks": [],
        }

        for pick in active:
            strategy = pick.get("strategy", "unknown")
            symbol = pick.get("symbol", "UNKNOWN")
            confidence = float(pick.get("confidence", 0) or 0)

            # Get historical win rates
            strat_wr = self.strategy_win_rates.get(strategy, 0)
            sym_wr = self.symbol_win_rates.get(symbol, 0)

            # Filter conditions
            remove_reason = None

            if strat_wr > 0 and strat_wr < min_wr_threshold:
                remove_reason = f"strategy_wr_{strat_wr:.1f}"
                filtered["removed_by_strategy"][strategy] += 1
            elif sym_wr > 0 and sym_wr < min_wr_threshold:
                remove_reason = f"symbol_wr_{sym_wr:.1f}"
                filtered["removed_by_symbol"][symbol] += 1
            elif confidence < min_confidence:
                remove_reason = f"low_confidence_{confidence:.2f}"
                filtered["removed_by_confidence"][f"lt_{min_confidence}"] += 1

            if remove_reason:
                pick["filter_reason"] = remove_reason
                pick["historical_wr"] = strat_wr
                filtered["removed_picks"].append(pick)
                filtered["removed_count"] += 1
            else:
                pick["filter_passed"] = True
                pick["historical_wr"] = strat_wr
                filtered["kept_picks"].append(pick)
                filtered["filtered_count"] += 1

        # Convert defaults
        filtered["removed_by_strategy"] = dict(filtered["removed_by_strategy"])
        filtered["removed_by_confidence"] = dict(filtered["removed_by_confidence"])
        filtered["removed_by_symbol"] = dict(filtered["removed_by_symbol"])

        return filtered

    def score_predictions(self) -> list:
        """Score active predictions with win-rate enhanced scoring"""
        active = self.load_active_picks()
        analysis = self.analyze_win_rates()

        scored_picks = []

        for pick in active:
            strategy = pick.get("strategy", "unknown")
            symbol = pick.get("symbol", "UNKNOWN")
            confidence = float(pick.get("confidence", 0) or 0)
            elite_score = float(pick.get("elite_score", 0) or 0)
            ml_score = pick.get("ml_composite_score") or pick.get("ml_score")
            if ml_score:
                ml_score = float(ml_score)

            # Get historical data
            strat_wr = self.strategy_win_rates.get(
                strategy, analysis["overall_win_rate"]
            )
            sym_wr = self.symbol_win_rates.get(symbol, analysis["overall_win_rate"])

            # Calculate win-rate adjusted score
            wr_factor = min(strat_wr / 50.0, 1.0)  # Normalize to 0-1 (50% = 1.0)
            conf_factor = confidence

            # Base score from existing metrics
            base_score = (
                elite_score if elite_score > 0 else (ml_score * 100 if ml_score else 50)
            )

            # Win-rate adjusted score
            wr_adjusted_score = (
                base_score * (0.5 + wr_factor * 0.5) * (0.7 + conf_factor * 0.3)
            )

            pick["wr_adjusted_score"] = round(wr_adjusted_score, 2)
            pick["historical_win_rate"] = round(strat_wr, 1)
            pick["symbol_win_rate"] = round(sym_wr, 1)
            pick["overall_wr"] = analysis["overall_win_rate"]

            scored_picks.append(pick)

        # Sort by wr_adjusted_score
        scored_picks.sort(key=lambda x: x.get("wr_adjusted_score", 0), reverse=True)

        return scored_picks

    def find_optimal_thresholds(self) -> dict:
        """Find optimal confidence and win rate thresholds"""
        analysis = self.analyze_win_rates()

        best_thresholds = {
            "min_confidence": 0.6,
            "min_strategy_wr": 35.0,
            "min_symbol_wr": 30.0,
            "expected_win_rate": 0,
            "sample_size": 0,
        }

        # Find best confidence threshold
        conf_buckets = analysis.get("by_confidence_bucket", {})
        best_conf_wr = 0
        best_conf = 0.6

        for conf, stats in conf_buckets.items():
            if stats["total_trades"] >= 20 and stats["win_rate"] > best_conf_wr:
                best_conf_wr = stats["win_rate"]
                best_conf = conf

        if best_conf > 0:
            best_thresholds["min_confidence"] = best_conf
            best_thresholds["expected_win_rate"] = best_conf_wr

        # Find best strategy win rate threshold
        strat_wrs = [
            (s, d["win_rate"], d["total_trades"])
            for s, d in analysis.get("by_strategy", {}).items()
            if d["total_trades"] >= 20
        ]

        if strat_wrs:
            strat_wrs.sort(key=lambda x: x[1], reverse=True)
            # Top performers
            top_avg_wr = statistics.mean([x[1] for x in strat_wrs[:5]])
            best_thresholds["min_strategy_wr"] = max(30, int(top_avg_wr * 0.7))

        return best_thresholds

    def export_filter_config(self, output_path: str = None):
        """Export filter configuration for production use"""
        thresholds = self.find_optimal_thresholds()

        config = {
            "version": "1.0",
            "generated_at": datetime.now().isoformat(),
            "thresholds": thresholds,
            "strategy_whitelist": [],
            "strategy_blacklist": [],
            "symbol_whitelist": [],
            "symbol_blacklist": [],
        }

        analysis = self.analyze_win_rates()

        # Blacklist worst strategies
        worst_strategies = [
            s for s, wr, t in analysis.get("worst_strategies", [])[:5] if wr < 35
        ]
        config["strategy_blacklist"] = worst_strategies

        # Whitelist best strategies
        best_strategies = [
            s for s, wr, t in analysis.get("top_strategies", [])[:10] if wr >= 45
        ]
        config["strategy_whitelist"] = best_strategies

        # Symbol blacklist (worst performing)
        worst_symbols = [
            s
            for s, d in sorted(
                analysis.get("by_symbol", {}).items(), key=lambda x: x[1]["win_rate"]
            )[:10]
            if d["win_rate"] < 35
        ]
        config["symbol_blacklist"] = worst_symbols

        if output_path is None:
            output_path = self.data_dir / "winrate_filter_config.json"

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)

        print(f"Exported filter config to {output_path}")
        return config


def main():
    parser = argparse.ArgumentParser(description="Win-Rate Prediction Filter")
    parser.add_argument(
        "--analyze", action="store_true", help="Analyze strategy win rates"
    )
    parser.add_argument("--filter", action="store_true", help="Filter active picks")
    parser.add_argument("--scores", action="store_true", help="Score predictions")
    parser.add_argument("--export", action="store_true", help="Export filter config")
    parser.add_argument(
        "--min-wr", type=float, default=35.0, help="Min win rate threshold"
    )
    parser.add_argument(
        "--min-conf", type=float, default=0.5, help="Min confidence threshold"
    )
    args = parser.parse_args()

    optimizer = WinRateOptimizer()

    if args.analyze:
        analysis = optimizer.analyze_win_rates()
        print("\n" + "=" * 60)
        print("WIN RATE ANALYSIS")
        print("=" * 60)
        print(f"\nTotal Trades: {analysis['total_trades']}")
        print(f"Overall Win Rate: {analysis['overall_win_rate']}%")
        print(f"Forward WR Correlation: {analysis['forward_wr_correlation']}")

        print("\n--- Top Strategies ---")
        for strat, wr, total in analysis.get("top_strategies", [])[:5]:
            print(f"  {strat}: {wr}% ({total} trades)")

        print("\n--- Worst Strategies ---")
        for strat, wr, total in analysis.get("worst_strategies", [])[:5]:
            print(f"  {strat}: {wr}% ({total} trades)")

        print("\n--- By Direction ---")
        for direction, stats in analysis.get("by_direction", {}).items():
            print(
                f"  {direction}: {stats['win_rate']}% ({stats['total_trades']} trades)"
            )

        print("\n--- By Confidence Bucket ---")
        for conf, stats in sorted(analysis.get("by_confidence_bucket", {}).items()):
            print(f"  {conf}: {stats['win_rate']}% ({stats['total_trades']} trades)")

    if args.filter:
        filtered = optimizer.filter_predictions(
            min_wr_threshold=args.min_wr, min_confidence=args.min_conf
        )
        print("\n" + "=" * 60)
        print("PREDICTION FILTERING")
        print("=" * 60)
        print(f"\nOriginal Picks: {filtered['original_count']}")
        print(f"Kept: {filtered['filtered_count']}")
        print(f"Removed: {filtered['removed_count']}")

        if filtered["removed_by_strategy"]:
            print("\n--- Removed by Strategy ---")
            for strat, count in sorted(
                filtered["removed_by_strategy"].items(),
                key=lambda x: x[1],
                reverse=True,
            )[:5]:
                print(f"  {strat}: {count}")

        if filtered["removed_by_confidence"]:
            print("\n--- Removed by Confidence ---")
            for bucket, count in filtered["removed_by_confidence"].items():
                print(f"  {bucket}: {count}")

    if args.scores:
        scored = optimizer.score_predictions()
        print("\n" + "=" * 60)
        print("WIN-RATE SCORED PREDICTIONS")
        print("=" * 60)
        print(f"\nTotal: {len(scored)} picks scored")

        print("\n--- Top 10 by WR-Adjusted Score ---")
        for i, pick in enumerate(scored[:10], 1):
            print(
                f"  {i}. {pick.get('symbol')} {pick.get('direction')} - "
                f"Score: {pick.get('wr_adjusted_score')}, "
                f"WR: {pick.get('historical_win_rate')}%, "
                f"Conf: {pick.get('confidence')}"
            )

    if args.export:
        config = optimizer.export_filter_config()
        print("\n" + "=" * 60)
        print("FILTER CONFIG EXPORTED")
        print("=" * 60)
        print(f"Min Confidence: {config['thresholds']['min_confidence']}")
        print(f"Min Strategy WR: {config['thresholds']['min_strategy_wr']}")
        print(f"Strategy Whitelist: {len(config['strategy_whitelist'])} strategies")
        print(f"Strategy Blacklist: {len(config['strategy_blacklist'])} strategies")


if __name__ == "__main__":
    main()
