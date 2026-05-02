#!/usr/bin/env python3
"""
Walk-Forward Validator — Out-of-Sample Validation Before Live Promotion.

Addresses HEDGE_FUND_LEVEL_ROOT_CAUSE_ANALYSIS.md Deficiency #6:
All backtesting is in-sample. No out-of-sample validation protocol.

This tool implements systematic walk-forward validation:
- Train on window [0, T], test on [T, T+δ], slide forward
- Minimum 30% of data reserved for OOS testing
- Purged cross-validation to prevent look-ahead bias

Usage:
    python tools/walk_forward_validator.py --picks alpha_engine/data/closed_picks.json
    python tools/walk_forward_validator.py --picks data.json --strategy momentum --folds 5
"""

from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from audit_trail.statistical_rigor import walk_forward_split, _extract_pnls, _compute_wr, _compute_pf


def run_validation(picks_path: str, strategy_filter: str = None, n_folds: int = 5):
    """Run walk-forward validation on closed picks."""
    with open(picks_path, "r") as f:
        picks = json.load(f)

    if strategy_filter:
        picks = [p for p in picks if strategy_filter.lower() in str(p.get("strategy", "")).lower()]

    print(f"Loaded {len(picks)} picks" + (f" (filter: {strategy_filter})" if strategy_filter else ""))

    result = walk_forward_split(picks, n_folds=n_folds)

    print(f"\n{'='*60}")
    print(f"WALK-FORWARD VALIDATION RESULTS")
    print(f"{'='*60}")
    print(f"Total picks: {len(picks)}")
    print(f"Train WR: {result.train_wr:.1%} | Test WR: {result.test_wr:.1%}")
    print(f"Train PF: {result.train_pf:.2f}  | Test PF: {result.test_pf:.2f}")
    print(f"Decay ratio: {result.decay_ratio:.2f} (test_pf/train_pf)")
    print(f"Robust: {'YES ✅' if result.is_robust else 'NO ❌'}")
    print(f"  (robust = decay > 0.5 AND test PF > 1.0)")

    if result.folds:
        print(f"\n{'─'*60}")
        print(f"{'Fold':>4} | {'Train N':>7} | {'Test N':>6} | {'Train WR':>8} | {'Test WR':>7} | {'Train PF':>8} | {'Test PF':>7}")
        print(f"{'─'*60}")
        for fold in result.folds:
            if "error" in fold:
                print(f"  Error: {fold['error']}")
                continue
            print(f"{fold['fold']:>4} | {fold['train_n']:>7} | {fold['test_n']:>6} | "
                  f"{fold['train_wr']:>7.1%} | {fold['test_wr']:>6.1%} | "
                  f"{fold['train_pf']:>7.2f} | {fold['test_pf']:>6.2f}")

    # Interpretation
    print(f"\n{'='*60}")
    print("INTERPRETATION:")
    if result.is_robust:
        print("  ✅ Strategy shows robust out-of-sample performance.")
        print("     Test PF > 1.0 and decay ratio > 0.5 means edge survives OOS.")
    elif result.test_pf > 1.0 and result.decay_ratio < 0.5:
        print("  ⚠️  Strategy is profitable OOS but decays significantly.")
        print("     Possible overfitting — reduce parameter complexity.")
    elif result.test_pf < 1.0:
        print("  ❌ Strategy is UNPROFITABLE out-of-sample.")
        print("     DO NOT deploy to live. In-sample results are overfit.")
    else:
        print("  ⚠️  Insufficient data for conclusive validation.")
        print("     Need more closed picks for statistical confidence.")

    return result


def main():
    parser = argparse.ArgumentParser(description="Walk-forward validation")
    parser.add_argument("--picks", required=True, help="Path to closed_picks.json")
    parser.add_argument("--strategy", default=None, help="Filter to specific strategy")
    parser.add_argument("--folds", type=int, default=5, help="Number of walk-forward folds")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    result = run_validation(args.picks, args.strategy, args.folds)

    if args.json:
        print(json.dumps(result.to_dict(), indent=2))


if __name__ == "__main__":
    main()
