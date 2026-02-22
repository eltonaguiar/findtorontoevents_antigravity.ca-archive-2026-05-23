"""
V3 CLI Runner — Train, Evaluate, and Compare ML Models
========================================================
Usage:
    py ml_crypto_predictor/enhanced_models/run_v3.py train --pairs BTC ETH SOL --tf 1h
    py ml_crypto_predictor/enhanced_models/run_v3.py train --all --tf 1h 4h
    py ml_crypto_predictor/enhanced_models/run_v3.py train --quick       # 3 pairs × 1h, fast test
    py ml_crypto_predictor/enhanced_models/run_v3.py compare             # Compare v2 vs v3 results
    py ml_crypto_predictor/enhanced_models/run_v3.py status              # Show current model status
"""

import sys
import json
import argparse
from pathlib import Path

# Fix Windows console encoding
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

# Add project root to path
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))


def cmd_train(args):
    """Train v3 models."""
    from ml_crypto_predictor.enhanced_models.v3_trainer import train_v3_full_suite
    from ml_crypto_predictor.enhanced_models.config import CRYPTO_PAIRS

    # Determine pairs
    if args.quick:
        pairs = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
        timeframes = ["1h"]
    elif args.all:
        pairs = CRYPTO_PAIRS
        timeframes = args.tf or ["1h"]
    elif args.pairs:
        pairs = [f"{p.upper()}USDT" if not p.upper().endswith("USDT") else p.upper()
                 for p in args.pairs]
        timeframes = args.tf or ["1h"]
    else:
        pairs = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
                 "DOGEUSDT", "ADAUSDT", "AVAXUSDT", "LINKUSDT", "DOTUSDT"]
        timeframes = args.tf or ["1h"]

    print(f"\nTraining V3 models:")
    print(f"  Pairs: {len(pairs)} ({', '.join(pairs[:5])}{'...' if len(pairs) > 5 else ''})")
    print(f"  Timeframes: {timeframes}")
    print(f"  SMOTE: {'ON' if not args.no_smote else 'OFF'}")
    print(f"  Macro features: {'ON' if args.macro else 'OFF'}")
    print(f"  Include v2: {'YES' if not args.v3_only else 'NO'}")
    print()

    summary = train_v3_full_suite(
        pairs=pairs,
        timeframes=timeframes,
        fetch_data=True,
        include_v2=not args.v3_only,
        include_macro=args.macro,
        use_smote=not args.no_smote,
    )

    print("\n" + "=" * 70)
    print("TRAINING COMPLETE")
    print("=" * 70)
    print(f"Models trained: {summary.get('total_models', 0)}")
    print(f"Best variant: {summary.get('ab_test_winner', 'N/A')}")
    print(f"Best score: {summary.get('ab_test_winner_score', 0):.4f}")
    print(f"Time: {summary.get('training_time_seconds', 0):.1f}s")

    return summary


def cmd_compare(args):
    """Compare v2 vs v3 results."""
    from ml_crypto_predictor.enhanced_models.config import AB_TEST_DIR, RESULTS_DIR

    v2_path = AB_TEST_DIR / "ab_test_report.json"
    v3_path = AB_TEST_DIR / "v3_ab_test_report.json"

    print("=" * 70)
    print("V2 vs V3 COMPARISON")
    print("=" * 70)

    # V2 results
    if v2_path.exists():
        with open(v2_path) as f:
            v2 = json.load(f)
        print(f"\nV2 Results ({v2.get('timestamp', 'unknown')}):")
        print(f"  Best: {v2.get('overall_best', 'N/A')}")
        for v, s in sorted(v2.get("avg_composite_scores", {}).items(), key=lambda x: -x[1]):
            print(f"    {v}: {s:.4f}")
    else:
        print("\n  V2: No results found")

    # V3 results
    if v3_path.exists():
        with open(v3_path) as f:
            v3 = json.load(f)
        print(f"\nV3 Results ({v3.get('timestamp', 'unknown')}):")
        print(f"  Best: {v3.get('overall_best', 'N/A')} "
              f"(score={v3.get('overall_best_score', 0):.4f})")
        print(f"\n  All variants (ranked):")
        for v, s in sorted(v3.get("variant_avg_scores", {}).items(), key=lambda x: -x[1]):
            wins = v3.get("variant_wins", {}).get(v, 0)
            marker = " <-- WINNER" if v == v3.get("overall_best") else ""
            print(f"    {v}: score={s:.4f} wins={wins}{marker}")

        h2h = v3.get("head_to_head", {})
        if h2h:
            print(f"\n  Head-to-head significance tests:")
            for matchup, result in h2h.items():
                sig = "SIGNIFICANT" if result["significant"] else "not significant"
                print(f"    {matchup}: diff={result['mean_diff']:.4f} "
                      f"p={result['p_value']:.3f} ({sig})")

        # Per-pair breakdown
        per_pair = v3.get("per_pair_results", {})
        if per_pair:
            print(f"\n  Per-pair winners:")
            for pair_tf, info in per_pair.items():
                print(f"    {pair_tf}: {info['winner']} (score={info['best_score']:.4f})")
    else:
        print("\n  V3: No results found. Run 'train' first.")


def cmd_status(args):
    """Show current model status."""
    from ml_crypto_predictor.enhanced_models.config import MODELS_DIR, RESULTS_DIR, AB_TEST_DIR
    from ml_crypto_predictor.enhanced_models.v3_models import get_available_v3_models, V3_MODEL_REGISTRY

    print("=" * 70)
    print("ML CRYPTO PREDICTOR — STATUS")
    print("=" * 70)

    # Available models
    available = get_available_v3_models()
    print(f"\nV3 Model Availability:")
    for name, config in V3_MODEL_REGISTRY.items():
        status = "AVAILABLE" if name in available else f"MISSING ({config['requires']})"
        print(f"  {name}: {status}")
        print(f"    {config['description']}")

    # Trained models on disk
    v2_models = list(MODELS_DIR.glob("*_v3.joblib"))
    v2_scalers = list(MODELS_DIR.glob("*_v3_scaler.joblib"))
    all_models = list(MODELS_DIR.glob("*.joblib"))

    print(f"\nTrained Models on Disk:")
    print(f"  V3 models: {len(v2_models)}")
    print(f"  V3 scalers: {len(v2_scalers)}")
    print(f"  Total joblib files: {len(all_models)}")

    # Latest results
    v3_summary = RESULTS_DIR / "v3_training_summary.json"
    if v3_summary.exists():
        with open(v3_summary) as f:
            summary = json.load(f)
        print(f"\nLatest V3 Training:")
        print(f"  Date: {summary.get('trained_at', 'unknown')}")
        print(f"  Pairs: {summary.get('total_pairs', 0)}")
        print(f"  Models: {summary.get('total_models', 0)}")
        print(f"  Winner: {summary.get('ab_test_winner', 'N/A')}")
        print(f"  Time: {summary.get('training_time_seconds', 0):.1f}s")

    # Dependency check
    print(f"\nDependency Status:")
    deps = [
        ("sklearn", True),
        ("xgboost", "xgboost" in sys.modules or _check_import("xgboost")),
        ("lightgbm", "lightgbm" in sys.modules or _check_import("lightgbm")),
        ("catboost", _check_import("catboost")),
        ("torch", _check_import("torch")),
        ("numpy", True),
        ("pandas", True),
    ]
    for name, avail in deps:
        print(f"  {name}: {'OK' if avail else 'NOT INSTALLED'}")


def _check_import(module_name):
    try:
        __import__(module_name)
        return True
    except ImportError:
        return False


def main():
    parser = argparse.ArgumentParser(
        description="ML Crypto Predictor V3.0 — Training & Evaluation CLI"
    )
    sub = parser.add_subparsers(dest="command")

    # Train command
    train_p = sub.add_parser("train", help="Train v3 models")
    train_p.add_argument("--pairs", nargs="+", help="Pairs to train (e.g., BTC ETH SOL)")
    train_p.add_argument("--tf", nargs="+", help="Timeframes (e.g., 1h 4h)")
    train_p.add_argument("--all", action="store_true", help="Train all 30 pairs")
    train_p.add_argument("--quick", action="store_true", help="Quick test: 3 pairs × 1h")
    train_p.add_argument("--v3-only", action="store_true", help="Only train v3 models (skip v2)")
    train_p.add_argument("--no-smote", action="store_true", help="Disable SMOTE oversampling")
    train_p.add_argument("--macro", action="store_true", help="Include macro features (Gold/DXY)")

    # Compare command
    sub.add_parser("compare", help="Compare v2 vs v3 results")

    # Status command
    sub.add_parser("status", help="Show model status and availability")

    args = parser.parse_args()

    if args.command == "train":
        cmd_train(args)
    elif args.command == "compare":
        cmd_compare(args)
    elif args.command == "status":
        cmd_status(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
