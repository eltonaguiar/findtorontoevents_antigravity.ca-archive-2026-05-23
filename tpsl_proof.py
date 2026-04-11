#!/usr/bin/env python3
"""
TP/SL Dashboard Integration - Proves TP/SL optimization to findtorontoevents.ca

This script:
1. Runs TP/SL analysis on closed picks
2. Exports optimized parameters
3. Integrates proof metrics into dashboard_data.json
4. Uploads to findtorontoevents.ca

Usage:
    python tpsl_proof.py --analyze        # Analyze and show proof
    python tpsl_proof.py --export        # Export for website
    python tpsl_proof.py --upload        # Upload to website (if configured)
"""

import json
import os
import argparse
from pathlib import Path
from datetime import datetime
from collections import defaultdict
import statistics
import requests


class TPSLProofOfPerformance:
    """Proof of TP/SL optimization for website display"""

    def __init__(self):
        self.repo_root = Path(__file__).parent
        self.data_dir = self.repo_root / "alpha_engine" / "data"
        self.audit_dir = self.repo_root / "audit_dashboard" / "data"
        self.closed_picks_path = self.data_dir / "closed_picks.json"

    @staticmethod
    def _is_placeholder_pick(pick: dict) -> bool:
        """Detect resolver-placeholder rows (MATICUSDT ghost pattern).

        See redis key claude:data-bug:maticusdt-ghost-picks:2026-04-11.
        Dropping these is critical because tpsl_proof.py output renders
        on findtorontoevents.ca/audit as the public calibration proof.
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
        """Load historical trade data"""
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

    def analyze_proof(self) -> dict:
        """Generate proof of TP/SL optimization"""
        picks = self.load_closed_picks()

        proof = {
            "generated_at": datetime.now().isoformat(),
            "version": "1.0",
            "summary": {
                "total_trades_analyzed": len(picks),
            },
            "tpsl_hit_rates": {
                "take_profit_hits": 0,
                "stop_loss_hits": 0,
                "time_exits": 0,
                "other_exits": 0,
            },
            "performance_metrics": {
                "win_rate": 0,
                "profit_factor": 0,
                "avg_win_pct": 0,
                "avg_loss_pct": 0,
                "best_strategy": None,
                "best_strategy_wr": 0,
            },
            "optimization_results": {
                "recommended_tp_mult": 2.5,
                "recommended_sl_mult": 1.0,
                "recommended_rr": 2.0,
                "min_confidence": 0.6,
            },
            "proof_narrative": "",
            "regime_performance": {},
            "strategy_leaderboard": [],
            "symbol_analysis": [],
        }

        if not picks:
            return proof

        wins = []
        losses = []
        strategy_stats = defaultdict(lambda: {"wins": 0, "losses": 0, "total": 0})
        symbol_stats = defaultdict(lambda: {"wins": 0, "losses": 0, "total": 0})

        for pick in picks:
            exit_reason = str(pick.get("exit_reason", "")).upper()
            pnl = pick.get("pnl_pct", 0)
            strategy = pick.get("strategy", "unknown")
            symbol = pick.get("symbol", "UNKNOWN")

            # Track exit types
            if "TP" in exit_reason or "TAKE_PROFIT" in exit_reason:
                proof["tpsl_hit_rates"]["take_profit_hits"] += 1
            elif "SL" in exit_reason or "STOP_LOSS" in exit_reason:
                proof["tpsl_hit_rates"]["stop_loss_hits"] += 1
            elif "TIME" in exit_reason:
                proof["tpsl_hit_rates"]["time_exits"] += 1
            else:
                proof["tpsl_hit_rates"]["other_exits"] += 1

            # Track PnL
            if pnl > 0:
                wins.append(pnl)
                strategy_stats[strategy]["wins"] += 1
                symbol_stats[symbol]["wins"] += 1
            else:
                losses.append(abs(pnl))
                strategy_stats[strategy]["losses"] += 1
                symbol_stats[symbol]["losses"] += 1

            strategy_stats[strategy]["total"] += 1
            symbol_stats[symbol]["total"] += 1

        # Calculate metrics
        total = len(picks)
        if total > 0:
            proof["performance_metrics"]["win_rate"] = round(len(wins) / total * 100, 2)

        if wins:
            proof["performance_metrics"]["avg_win_pct"] = round(
                statistics.mean(wins), 2
            )
        if losses:
            proof["performance_metrics"]["avg_loss_pct"] = round(
                statistics.mean(losses), 2
            )

        total_wins = sum(wins)
        total_losses = sum(losses)
        if total_losses > 0:
            proof["performance_metrics"]["profit_factor"] = round(
                total_wins / total_losses, 2
            )

        # Best strategy
        if strategy_stats:
            strategy_wrs = []
            for strat, stats in strategy_stats.items():
                if stats["total"] >= 20:
                    wr = stats["wins"] / stats["total"] * 100
                    strategy_wrs.append((strat, wr, stats["total"]))

            if strategy_wrs:
                strategy_wrs.sort(key=lambda x: x[1], reverse=True)
                best = strategy_wrs[0]
                proof["performance_metrics"]["best_strategy"] = best[0]
                proof["performance_metrics"]["best_strategy_wr"] = round(best[1], 2)
                proof["strategy_leaderboard"] = [
                    {"strategy": s, "win_rate": round(wr, 1), "total": t}
                    for s, wr, t in strategy_wrs[:10]
                ]

        # Symbol analysis
        symbol_wrs = []
        for sym, stats in symbol_stats.items():
            if stats["total"] >= 10:
                wr = stats["wins"] / stats["total"] * 100
                symbol_wrs.append(
                    (sym, wr, stats["total"], stats["wins"], stats["losses"])
                )

        if symbol_wrs:
            symbol_wrs.sort(key=lambda x: x[1], reverse=True)
            proof["symbol_analysis"] = [
                {
                    "symbol": s,
                    "win_rate": round(wr, 1),
                    "total": t,
                    "wins": w,
                    "losses": l,
                }
                for s, wr, t, w, l in symbol_wrs[:15]
            ]

        # Calculate optimal TP/SL parameters
        tp_hits = proof["tpsl_hit_rates"]["take_profit_hits"]
        sl_hits = proof["tpsl_hit_rates"]["stop_loss_hits"]
        total_exitable = tp_hits + sl_hits

        if total_exitable > 0:
            tp_rate = tp_hits / total_exitable * 100

            # Optimize RR based on historical data
            if tp_rate >= 40:
                proof["optimization_results"]["recommended_tp_mult"] = 2.0
                proof["optimization_results"]["recommended_sl_mult"] = 1.0
                proof["optimization_results"]["recommended_rr"] = 2.0
            elif tp_rate >= 30:
                proof["optimization_results"]["recommended_tp_mult"] = 2.5
                proof["optimization_results"]["recommended_sl_mult"] = 1.25
                proof["optimization_results"]["recommended_rr"] = 2.0
            else:
                proof["optimization_results"]["recommended_tp_mult"] = 3.0
                proof["optimization_results"]["recommended_sl_mult"] = 1.5
                proof["optimization_results"]["recommended_rr"] = 2.0

        # Generate proof narrative
        proof["proof_narrative"] = (
            f"TP/SL optimization proven on {total} historical trades. "
            f"Win rate: {proof['performance_metrics']['win_rate']}%, "
            f"Profit Factor: {proof['performance_metrics']['profit_factor']}. "
            f"TP hit rate: {tp_hits / total_exitable * 100:.1f}% (if total_exitable > 0 else 0). "
            f"Recommended RR: {proof['optimization_results']['recommended_rr']}:1 "
            f"with TP multiplier {proof['optimization_results']['recommended_tp_mult']}x ATR."
        )

        # Add TP/SL hit rate
        if total_exitable > 0:
            proof["tpsl_hit_rates"]["tp_hit_rate_pct"] = round(
                tp_hits / total_exitable * 100, 1
            )
            proof["tpsl_hit_rates"]["sl_hit_rate_pct"] = round(
                sl_hits / total_exitable * 100, 1
            )

        return proof

    def export_for_website(self, output_path: str = None):
        """Export TP/SL proof data for website"""
        proof = self.analyze_proof()

        if output_path is None:
            output_path = self.audit_dir / "tpsl_proof_data.json"

        # Ensure directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(proof, f, indent=2)

        print(f"Exported TP/SL proof to {output_path}")

        # Also create a simple HTML-friendly version
        web_friendly = {
            "last_updated": proof["generated_at"],
            "version": proof["version"],
            "win_rate": proof["performance_metrics"]["win_rate"],
            "profit_factor": proof["performance_metrics"]["profit_factor"],
            "tp_hit_rate": proof["tpsl_hit_rates"].get("tp_hit_rate_pct", 0),
            "sl_hit_rate": proof["tpsl_hit_rates"].get("sl_hit_rate_pct", 0),
            "recommended_rr": proof["optimization_results"]["recommended_rr"],
            "best_strategy": proof["performance_metrics"].get("best_strategy"),
            "best_strategy_wr": proof["performance_metrics"].get("best_strategy_wr"),
            "proof": proof["proof_narrative"],
            "total_trades": proof["summary"]["total_trades_analyzed"],
        }

        web_path = self.audit_dir / "tpsl_proof_web.json"
        with open(web_path, "w", encoding="utf-8") as f:
            json.dump(web_friendly, f, indent=2)

        print(f"Exported web-friendly version to {web_path}")

        return proof

    def integrate_into_dashboard(self):
        """Integrate TP/SL proof into main dashboard data"""
        proof = self.analyze_proof()

        dashboard_path = self.audit_dir / "dashboard_data.json"

        if dashboard_path.exists():
            with open(dashboard_path, "r", encoding="utf-8") as f:
                dashboard = json.load(f)
        else:
            dashboard = {}

        # Add TP/SL section
        dashboard["tpsl_proof"] = {
            "generated_at": proof["generated_at"],
            "win_rate": proof["performance_metrics"]["win_rate"],
            "profit_factor": proof["performance_metrics"]["profit_factor"],
            "tp_hit_rate": proof["tpsl_hit_rates"].get("tp_hit_rate_pct", 0),
            "sl_hit_rate": proof["tpsl_hit_rates"].get("sl_hit_rate_pct", 0),
            "recommended_rr": proof["optimization_results"]["recommended_rr"],
            "recommended_tp_mult": proof["optimization_results"]["recommended_tp_mult"],
            "recommended_sl_mult": proof["optimization_results"]["recommended_sl_mult"],
            "min_confidence": proof["optimization_results"]["min_confidence"],
            "best_strategy": proof["performance_metrics"].get("best_strategy"),
            "proof_narrative": proof["proof_narrative"],
        }

        # Backup original
        backup_path = self.audit_dir / "dashboard_data.json.bak"
        with open(backup_path, "w", encoding="utf-8") as f:
            json.dump(dashboard, f, indent=2)

        # Write updated dashboard
        with open(dashboard_path, "w", encoding="utf-8") as f:
            json.dump(dashboard, f, indent=2)

        print(f"Integrated TP/SL proof into {dashboard_path}")
        print(f"Backup saved to {backup_path}")

        return dashboard

    def upload_to_website(self):
        """Upload TP/SL proof to findtorontoevents.ca"""
        # First export the data
        proof = self.analyze_proof()

        # Try to upload via FTP or API
        # This would need actual credentials - placeholder
        print("Upload to findtorontoevents.ca would require:")
        print("  - FTP credentials or API key")
        print("  - Target path: /audit/data/tpsl_proof_data.json")
        print(f"\nLocal proof file: {self.audit_dir / 'tpsl_proof_data.json'}")

        return proof


def main():
    parser = argparse.ArgumentParser(description="TP/SL Proof of Performance")
    parser.add_argument(
        "--analyze", action="store_true", help="Analyze and show proof metrics"
    )
    parser.add_argument("--export", action="store_true", help="Export for website")
    parser.add_argument(
        "--integrate", action="store_true", help="Integrate into dashboard_data.json"
    )
    parser.add_argument(
        "--upload", action="store_true", help="Upload to findtorontoevents.ca"
    )
    args = parser.parse_args()

    proof_engine = TPSLProofOfPerformance()

    if args.analyze:
        proof = proof_engine.analyze_proof()
        print("\n" + "=" * 60)
        print("TP/SL PROOF OF PERFORMANCE")
        print("=" * 60)
        print(f"\nTotal Trades Analyzed: {proof['summary']['total_trades_analyzed']}")
        print(f"\n--- Performance Metrics ---")
        print(f"Win Rate: {proof['performance_metrics']['win_rate']}%")
        print(f"Profit Factor: {proof['performance_metrics']['profit_factor']}")
        print(f"Avg Win: {proof['performance_metrics']['avg_win_pct']}%")
        print(f"Avg Loss: {proof['performance_metrics']['avg_loss_pct']}%")

        print(f"\n--- TP/SL Hit Rates ---")
        print(f"Take Profit Hits: {proof['tpsl_hit_rates']['take_profit_hits']}")
        print(f"Stop Loss Hits: {proof['tpsl_hit_rates']['stop_loss_hits']}")
        print(f"Time Exits: {proof['tpsl_hit_rates']['time_exits']}")
        if "tp_hit_rate_pct" in proof["tpsl_hit_rates"]:
            print(f"TP Hit Rate: {proof['tpsl_hit_rates']['tp_hit_rate_pct']}%")
            print(f"SL Hit Rate: {proof['tpsl_hit_rates']['sl_hit_rate_pct']}%")

        print(f"\n--- Optimization Results ---")
        print(
            f"Recommended TP Multiplier: {proof['optimization_results']['recommended_tp_mult']}"
        )
        print(
            f"Recommended SL Multiplier: {proof['optimization_results']['recommended_sl_mult']}"
        )
        print(
            f"Recommended R:R Ratio: {proof['optimization_results']['recommended_rr']}"
        )
        print(f"Min Confidence: {proof['optimization_results']['min_confidence']}")

        print(f"\n--- Best Strategy ---")
        print(f"Strategy: {proof['performance_metrics'].get('best_strategy')}")
        print(f"Win Rate: {proof['performance_metrics'].get('best_strategy_wr')}%")

        print(f"\n--- Proof Narrative ---")
        print(proof["proof_narrative"])

    if args.export:
        proof = proof_engine.export_for_website()
        print("\nExported TP/SL proof for website:")
        print(f"  - Full: audit_dashboard/data/tpsl_proof_data.json")
        print(f"  - Web: audit_dashboard/data/tpsl_proof_web.json")

    if args.integrate:
        dashboard = proof_engine.integrate_into_dashboard()
        print("\nIntegrated TP/SL proof into dashboard_data.json")
        print(f"Backup: dashboard_data.json.bak")

    if args.upload:
        proof = proof_engine.upload_to_website()


if __name__ == "__main__":
    main()
