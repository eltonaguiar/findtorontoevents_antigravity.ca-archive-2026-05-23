"""
World-Class Crypto Prediction — Standalone Inference Service
============================================================

Production-ready inference service that loads trained models and
provides predictions via CLI, API, or batch processing.

Features:
  - Loads best models from A/B test results
  - Regime-aware model selection
  - Multi-model consensus
  - Confidence scoring
  - TP/SL calculation with ATR
  - Signal extraction
  - JSON output for dashboard integration

Usage:
  python -m ml_crypto_predictor.inference.predictor --pair BTCUSDT --timeframe 1h
  python -m ml_crypto_predictor.inference.predictor --all-pairs --timeframes 1h,4h
"""

import sys
import json
import argparse
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

# Add project root
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml_crypto_predictor.enhanced_models.live_predictor import EnhancedPredictor
from ml_crypto_predictor.enhanced_models.config import CRYPTO_PAIRS, TIMEFRAMES
from ml_crypto_predictor.enhanced_models.regime_detector import RegimeDetector


class WorldClassPredictor:
    """
    Standalone inference service for world-class crypto predictions.
    
    Wraps the EnhancedPredictor with additional features:
      - Regime detection integration
      - Batch prediction
      - Export to dashboard format
      - Performance tracking
    """
    
    def __init__(self, models_dir: Optional[Path] = None):
        self.models_dir = models_dir or PROJECT_ROOT / "ml_crypto_predictor" / "models"
        self.results_dir = PROJECT_ROOT / "ml_crypto_predictor" / "results"
        self.predictor = EnhancedPredictor()
        self.regime_detector = RegimeDetector()
        
        # Load regime model if exists
        if not self.regime_detector.model:
            print("[WARN] Regime detector model not found. Regime-aware predictions disabled.")
    
    def predict_single(self, pair: str, timeframe: str = "1h") -> Dict:
        """Generate prediction for a single pair/timeframe."""
        result = self.predictor.predict_pair(pair, timeframe)
        
        # Add regime information if available
        if self.regime_detector.model:
            try:
                from ml_crypto_predictor.enhanced_models.data_fetcher import fetch_klines
                df = fetch_klines(pair, TIMEFRAMES[timeframe]["interval"], 100)
                if not df.empty:
                    regime = self.regime_detector.detect_current_regime(df)
                    result["regime"] = regime
            except Exception as e:
                print(f"[WARN] Failed to get regime: {e}")
        
        return result
    
    def predict_all(self, pairs: List[str], timeframes: List[str] = ["1h"],
                   min_confidence: float = 30.0) -> Dict:
        """Generate predictions for all pairs/timeframes."""
        all_predictions = []
        
        for tf in timeframes:
            print(f"\n[{tf}] Scanning {len(pairs)} pairs...")
            for pair in pairs:
                try:
                    pred = self.predict_single(pair, tf)
                    if "error" not in pred and pred["confidence"] >= min_confidence:
                        all_predictions.append(pred)
                except Exception as e:
                    print(f"  [ERROR] {pair}: {e}")
        
        # Sort by confidence
        all_predictions.sort(key=lambda x: x["confidence"], reverse=True)
        
        return {
            "title": "World-Class Crypto Predictions",
            "agent": "Antigravity Research Pipeline",
            "model_version": "worldclass-v1.0",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_pairs_scanned": len(pairs) * len(timeframes),
            "total_signals_found": len(all_predictions),
            "active_picks": all_predictions,
        }
    
    def export_dashboard(self, predictions: Dict, output_path: Optional[Path] = None):
        """Export predictions to dashboard-compatible JSON."""
        if output_path is None:
            output_path = PROJECT_ROOT / "updates" / "data" / "worldclass_predictions.json"
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, "w") as f:
            json.dump(predictions, f, indent=2, default=str)
        
        print(f"✓ Dashboard data exported: {output_path}")
    
    def get_top_picks(self, predictions: Dict, n: int = 6) -> List[Dict]:
        """Extract top N picks."""
        picks = predictions.get("active_picks", [])
        return picks[:n]
    
    def print_summary(self, predictions: Dict):
        """Print human-readable summary."""
        print("\n" + "="*70)
        print("WORLD-CLASS CRYPTO PREDICTIONS")
        print("="*70)
        print(f"Generated: {predictions['generated_at']}")
        print(f"Pairs scanned: {predictions['total_pairs_scanned']}")
        print(f"Signals found: {predictions['total_signals_found']}")
        print("\nTop Picks:")
        
        for i, pick in enumerate(predictions["active_picks"][:10], 1):
            print(f"\n{i}. {pick['pair']} ({pick['timeframe']})")
            print(f"   Direction: {pick['direction']}")
            print(f"   Confidence: {pick['confidence']:.1f}%")
            print(f"   Entry: ${pick['entry_price']:.4f}")
            print(f"   TP: ${pick['tp_price']:.4f} | SL: ${pick['sl_price']:.4f}")
            print(f"   RR: {pick['rr_ratio']:.1f}x")
            if "regime" in pick:
                print(f"   Regime: {pick['regime']['regime_label']} ({pick['regime']['confidence']:.0%})")
            print(f"   Signals: {', '.join(pick['signals'][:5])}")


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="World-Class Crypto Prediction Service"
    )
    parser.add_argument(
        "--pair",
        type=str,
        help="Specific pair to predict (e.g., BTCUSDT)"
    )
    parser.add_argument(
        "--timeframe",
        type=str,
        default="1h",
        help="Timeframe (5m, 15m, 1h, 4h, 1d)"
    )
    parser.add_argument(
        "--all-pairs",
        action="store_true",
        help="Predict all pairs"
    )
    parser.add_argument(
        "--timeframes",
        type=str,
        default="1h",
        help="Comma-separated timeframes for --all-pairs"
    )
    parser.add_argument(
        "--min-confidence",
        type=float,
        default=30.0,
        help="Minimum confidence threshold (0-100)"
    )
    parser.add_argument(
        "--export",
        type=str,
        help="Export JSON to path (default: updates/data/worldclass_predictions.json)"
    )
    parser.add_argument(
        "--top",
        type=int,
        default=6,
        help="Number of top picks to display"
    )
    
    args = parser.parse_args()
    
    # Initialize predictor
    predictor = WorldClassPredictor()
    
    # Generate predictions
    if args.pair:
        # Single pair
        result = predictor.predict_single(args.pair, args.timeframe)
        if "error" in result:
            print(f"ERROR: {result['error']}")
            sys.exit(1)
        predictions = {"active_picks": [result], "total_pairs_scanned": 1, "total_signals_found": 1}
    elif args.all_pairs:
        # All pairs
        timeframes = args.timeframes.split(',')
        predictions = predictor.predict_all(
            CRYPTO_PAIRS,
            timeframes=timeframes,
            min_confidence=args.min_confidence
        )
    else:
        parser.error("Must specify --pair or --all-pairs")
    
    # Export if requested
    if args.export:
        predictor.export_dashboard(predictions, Path(args.export))
    
    # Print summary
    predictor.print_summary(predictions)
    
    # Print top picks in compact format
    print("\n" + "="*70)
    print(f"TOP {args.top} PICKS")
    print("="*70)
    top_picks = predictor.get_top_picks(predictions, args.top)
    
    for i, pick in enumerate(top_picks, 1):
        print(f"{i}. {pick['pair']} | {pick['direction']} | "
              f"Conf: {pick['confidence']:.1f}% | "
              f"Entry: ${pick['entry_price']:.4f} | "
              f"TP/SL: ${pick['tp_price']:.4f}/${pick['sl_price']:.4f}")
    
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n[Interrupted]")
        sys.exit(130)
    except Exception as e:
        print(f"[ERROR] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
