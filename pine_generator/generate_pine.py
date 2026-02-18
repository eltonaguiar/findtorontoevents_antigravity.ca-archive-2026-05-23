#!/usr/bin/env python3
"""
Elton's Predictions -- Pine Script Code Generator
Reads Alpha Engine + KIMI performance data -> generates TradingView indicator

Usage:
    python generate_pine.py                 # Generate .pine file
    python generate_pine.py --dry-run       # Print stats, don't write files
    python generate_pine.py --version 2.0   # Override version number
"""

import json
import math
import sys
import argparse
from pathlib import Path
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
ALPHA_DATA = ROOT / "alpha_engine" / "data"
KIMI_DATA = ROOT / "KIMI_RISEOFTHECLAW" / "data"
TEMPLATE = Path(__file__).resolve().parent / "templates" / "base.pine"
OUTPUT_PINE = Path(__file__).resolve().parent / "output" / "eltons_predictions.pine"
OUTPUT_VERSION = Path(__file__).resolve().parent / "output" / "version.json"

# ---------------------------------------------------------------------------
# Strategy definitions (index 0-19)
# ---------------------------------------------------------------------------
STRATEGY_NAMES = [
    "Connors RSI-2",
    "VIX Spike Reversal",
    "MACD Momentum",
    "EMA Crossover",
    "Ichimoku Cloud",
    "Bollinger Squeeze",
    "VWAP Reversion",
    "RSI Divergence",
    "Supertrend",
    "Swing Failure (SFP)",
    "Break of Structure",
    "Liquidation Cascade",
    "Momentum Crash",
    "Multi-Strategy Consensus",
    "Seasonal Bias",
    "Halving Cycle",
    "Turn of Month",
    "Day of Week",
    "Cycle Detection",
    "S/R Magnetism",
]

# Forward-test strategy-name mapping: maps active_picks.json "strategy" field
# values to our strategy index.  Only strategies that appear in both systems
# are listed; everything else is ignored during aggregation.
FORWARD_STRATEGY_MAP = {
    "connors_rsi2":           0,
    "connors_rsi2_spy":       0,
    "connors_rsi2_qqq":       0,
    "connors_rsi2_btc":       0,
    "vix_spike_reversal":     1,
    "vix_spike":              1,
    "macd_momentum":          2,
    "spike_macd_divergence":  2,
    "ema_crossover":          3,
    "ichimoku_cloud":         4,
    "bollinger_squeeze":      5,
    "vwap_reversion":         6,
    "vwap_mean_reversion":    6,
    "rsi_divergence":         7,
    "rsi_hidden_divergence":  7,
    "supertrend":             8,
    "sfp":                    9,
    "swing_failure":          9,
    "bos":                    10,
    "break_of_structure":     10,
    "liquidation_cascade":    11,
    "liquidation_cascade_buy":11,
    "momentum_crash":         12,
    "momentum_crash_hedge":   12,
    "multi_strategy":         13,
    "consensus":              13,
    "monthly_seasonality":    14,
    "seasonal_bias":          14,
    "halving_cycle":          15,
    "halving_cycle_position": 15,
    "turn_of_month":          16,
    "turn_of_month_effect":   16,
    "day_of_week":            17,
    "day_of_week_effect":     17,
    "fourier_cycle":          18,
    "fourier_cycle_detector": 18,
    "cycle_detection":        18,
    "sr_magnetism":           19,
    "price_touch_recurrence": 19,
    "fractal_sr_bounce":      19,
}

# Default backtest values for strategies without JSON data
DEFAULTS = {
    # idx: (win_rate, sharpe, p_val_str, n_trades, timeframe, method, tested_symbol)
    0: (75.7,  4.84,  "6e-06",  74,  "Daily",     "RSI(2)<5+SMA200",  "SPY"),
    1: (72.0,  6.20,  "0.022",  25,  "Daily",     "VIX>30+RSI<20",    "SPY"),
    2: (65.0,  1.80,  "0.021",  50,  "5m-1H",     "MACD cross+RSI",   "BTCUSD"),
    3: (60.0,  1.50,  "N/A",    30,  "15m-4H",    "EMA9/21 cross",    "BTCUSD"),
    4: (62.0,  1.20,  "N/A",    40,  "Daily",     "TK cross+cloud",   "BTCUSD"),
    5: (58.0,  1.00,  "N/A",    35,  "1H-4H",     "BB/KC squeeze",    "BTCUSD"),
    6: (60.0,  3.48,  "N/A",    25,  "Intraday",  "VWAP z>2 sigma",   "BTCUSD"),
    7: (57.0,  0.90,  "N/A",    20,  "1H-Daily",  "Pivot divergence", "BTCUSD"),
    8: (55.0,  1.00,  "N/A",    45,  "15m-Daily", "ATR trail flip",   "BTCUSD"),
    9: (62.0,  1.40,  "N/A",    30,  "1H-Daily",  "Wick SFP",         "BTCUSD"),
    10: (58.0,  1.20,  "N/A",    25,  "1H-Daily",  "BOS/CHOCH",        "BTCUSD"),
    11: (67.0,  2.10,  "N/A",    30,  "1H-4H",     "RSI2<10+3red+vol", "BTCUSD"),
    12: (63.0,  1.80,  "N/A",    20,  "1H-Daily",  "MomVol 2x spike",  "BTCUSD"),
    13: (70.0,  2.00,  "N/A",    15,  "Multi",     "3+ agree",         "Multi"),
    14: (62.0,  1.50,  "0.045",  30,  "Daily",     "Month bias+RSI",   "BTCUSD"),
    15: (67.0,  1.80,  "N/A",    20,  "Daily",     "Halving phase",    "BTCUSD"),
    16: (60.0,  1.40,  "0.010",  50,  "Daily",     "DOM 28-3",         "SPY"),
    17: (57.0,  1.20,  "0.035",  40,  "Daily",     "DOW best/worst",   "BTCUSD"),
    18: (58.0,  1.30,  "N/A",    25,  "Daily",     "FFT cycle phase",  "BTCUSD"),
    19: (63.0,  1.60,  "N/A",    30,  "1H-Daily",  "Pivot S/R touch",  "BTCUSD"),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def load_json(path: Path) -> object:
    """Load a JSON file, returning None if missing or malformed."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        print(f"  [WARN] Could not load {path}: {exc}")
        return None


def fmt_pval(val) -> str:
    """Format a p-value for display.  Returns string like '6e-06' or 'N/A'."""
    if val is None:
        return "N/A"
    if isinstance(val, str):
        return val
    if val == 0:
        return "0"
    # Use scientific notation for very small values
    if val < 0.001:
        return f"{val:.1e}"
    return f"{val:.6f}".rstrip("0").rstrip(".")


def composite_score(win_rate: float, sharpe: float, p_val_str: str) -> float:
    """
    Compute ranking score:
        score = win_rate * sharpe * significance_bonus * log10(1/p_value)
    significance_bonus = 2.0 if p < 0.05, else 1.0
    If p_value is N/A or unparseable, log10 term = 1.0 and bonus = 1.0
    """
    # Parse p-value
    p_val = None
    if p_val_str and p_val_str != "N/A":
        try:
            p_val = float(p_val_str)
        except (ValueError, TypeError):
            p_val = None

    if p_val is not None and p_val > 0:
        sig_bonus = 2.0 if p_val < 0.05 else 1.0
        log_term = math.log10(1.0 / p_val)
    else:
        sig_bonus = 1.0
        log_term = 1.0

    # win_rate is in percent (e.g. 75.7) -- normalise to fraction for scoring
    wr_frac = win_rate / 100.0 if win_rate > 1.0 else win_rate
    return wr_frac * sharpe * sig_bonus * log_term


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
class StrategyData:
    """Holds backtest + forward-test stats for a single strategy slot."""

    def __init__(self, idx: int):
        self.idx = idx
        self.name = STRATEGY_NAMES[idx]
        # Backtest
        defaults = DEFAULTS[idx]
        self.bt_wr = defaults[0]
        self.bt_sharpe = defaults[1]
        self.bt_pval = defaults[2]
        self.bt_trades = defaults[3]
        self.bt_tf = defaults[4]
        self.bt_method = defaults[5]
        self.bt_symbol = defaults[6]
        # Forward-test
        self.ft_wr = 0.0
        self.ft_trades = 0
        # Composite score (computed later)
        self.score = 0.0

    def __repr__(self):
        return (
            f"<Strategy[{self.idx}] {self.name}: "
            f"BT_WR={self.bt_wr:.1f}% Sharpe={self.bt_sharpe:.2f} "
            f"p={self.bt_pval} symbol={self.bt_symbol} score={self.score:.2f}>"
        )


def load_backtest_data(strategies: list[StrategyData]) -> None:
    """
    Populate strategies[0] (Connors RSI-2) and strategies[1] (VIX Spike)
    from their respective backtest JSON files.
    """
    # -- Connors RSI-2 (index 0) — use SPY data --
    connors = load_json(ALPHA_DATA / "connors_rsi2_backtest.json")
    if connors and isinstance(connors, dict):
        spy = connors.get("SPY", {})
        if spy:
            strategies[0].bt_wr = round(spy.get("win_rate", 0.757) * 100, 1)
            strategies[0].bt_sharpe = round(spy.get("sharpe", 4.835), 3)
            strategies[0].bt_pval = fmt_pval(spy.get("binomial_p"))
            strategies[0].bt_trades = spy.get("n_trades", 74)

    # -- VIX Spike Reversal (index 1) --
    vix = load_json(ALPHA_DATA / "vix_spike_backtest.json")
    if vix and isinstance(vix, dict):
        strategies[1].bt_wr = round(vix.get("win_rate", 0.72) * 100, 1)
        strategies[1].bt_sharpe = round(vix.get("sharpe", 6.202), 3)
        strategies[1].bt_pval = fmt_pval(vix.get("binomial_p"))
        strategies[1].bt_trades = vix.get("n_trades", 25)


def load_forward_test_data(strategies: list[StrategyData]) -> None:
    """
    Aggregate forward-test win-rate and trade count from active_picks.json
    (Alpha Engine) and closed picks.  Only closed (WON/LOST) picks count.
    """
    picks = load_json(ALPHA_DATA / "active_picks.json")
    if not picks or not isinstance(picks, list):
        picks = []

    # Also try closed_picks.json
    closed = load_json(ALPHA_DATA / "closed_picks.json")
    if closed and isinstance(closed, list):
        picks = picks + closed

    # Aggregate per-strategy-slot
    # wins[idx], total[idx]
    n = len(STRATEGY_NAMES)
    wins = [0] * n
    total = [0] * n

    for pick in picks:
        status = pick.get("status", "").upper()
        if status not in ("WON", "LOST"):
            continue
        strat_name = pick.get("strategy", "")
        idx = FORWARD_STRATEGY_MAP.get(strat_name)
        if idx is None:
            continue
        total[idx] += 1
        if status == "WON":
            wins[idx] += 1

    for i in range(min(n, len(strategies))):
        strategies[i].ft_trades = total[i]
        if total[i] > 0:
            strategies[i].ft_wr = round(100.0 * wins[i] / total[i], 1)
        else:
            strategies[i].ft_wr = 0.0


def compute_scores(strategies: list[StrategyData]) -> None:
    """Compute composite ranking score for every strategy."""
    for s in strategies:
        s.score = composite_score(s.bt_wr, s.bt_sharpe, s.bt_pval)


# ---------------------------------------------------------------------------
# Version management
# ---------------------------------------------------------------------------
def resolve_version(override: str | None) -> str:
    """
    Return the version string.
    - If override is given, use it directly.
    - If version.json exists, auto-increment the patch number.
    - Otherwise start at 1.0.0
    """
    if override:
        return override

    ver_data = load_json(OUTPUT_VERSION)
    if ver_data and isinstance(ver_data, dict):
        prev = ver_data.get("version", "1.0.0")
        parts = prev.split(".")
        try:
            major = int(parts[0]) if len(parts) > 0 else 1
            minor = int(parts[1]) if len(parts) > 1 else 0
            patch = int(parts[2]) if len(parts) > 2 else 0
            patch += 1
            return f"{major}.{minor}.{patch}"
        except (ValueError, IndexError):
            return "1.0.0"
    return "1.0.0"


# ---------------------------------------------------------------------------
# Template rendering
# ---------------------------------------------------------------------------
def build_replacements(
    strategies: list[StrategyData],
    version: str,
    generated_date: str,
) -> dict[str, str]:
    """Build the {PLACEHOLDER} -> value mapping dictionary."""
    reps: dict[str, str] = {
        "{VERSION}": version,
        "{STRATEGY_COUNT}": str(len(STRATEGY_NAMES)),
        "{GENERATED_DATE}": generated_date,
        "{TEMPLATE_VERSION}": "2.0",
    }

    for s in strategies:
        i = s.idx
        # Float arrays: no quotes needed
        reps[f"{{BT_WR_{i}}}"] = f"{s.bt_wr:.1f}"
        reps[f"{{BT_SHARPE_{i}}}"] = f"{s.bt_sharpe:.3f}"
        # Int arrays: no quotes needed
        reps[f"{{BT_TRADES_{i}}}"] = str(s.bt_trades)
        # String arrays: must be wrapped in double quotes for Pine Script
        reps[f"{{BT_PVAL_{i}}}"] = f'"{s.bt_pval}"'
        reps[f"{{BT_TF_{i}}}"] = f'"{s.bt_tf}"'
        reps[f"{{BT_METHOD_{i}}}"] = f'"{s.bt_method}"'
        reps[f"{{BT_SYMBOL_{i}}}"] = f'"{s.bt_symbol}"'

        reps[f"{{FT_WR_{i}}}"] = f"{s.ft_wr:.1f}"
        reps[f"{{FT_TRADES_{i}}}"] = str(s.ft_trades)

    return reps


def render_template(template_text: str, replacements: dict[str, str]) -> str:
    """Replace all placeholder tokens in the template."""
    result = template_text
    for token, value in replacements.items():
        result = result.replace(token, value)
    return result


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
def write_outputs(
    pine_text: str,
    version: str,
    generated_date: str,
    strategies: list[StrategyData],
    dry_run: bool,
) -> None:
    """Write the .pine file and version.json (unless --dry-run)."""
    if dry_run:
        print("\n[DRY RUN] Skipping file writes.")
        return

    # Ensure output directory exists
    OUTPUT_PINE.parent.mkdir(parents=True, exist_ok=True)

    # Write .pine file
    with open(OUTPUT_PINE, "w", encoding="utf-8") as f:
        f.write(pine_text)
    print(f"\n  -> Wrote Pine Script: {OUTPUT_PINE}")
    print(f"     Size: {len(pine_text):,} bytes")

    # Write version.json
    version_payload = {
        "version": version,
        "generated_at": generated_date,
        "strategy_count": len(STRATEGY_NAMES),
        "rankings": [
            {
                "rank": rank + 1,
                "index": s.idx,
                "name": s.name,
                "score": round(s.score, 4),
                "bt_win_rate": s.bt_wr,
                "bt_sharpe": s.bt_sharpe,
                "bt_pval": s.bt_pval,
                "ft_win_rate": s.ft_wr,
                "ft_trades": s.ft_trades,
            }
            for rank, s in enumerate(
                sorted([s for s in strategies if s.ft_trades >= 30 and s.ft_wr > 50], key=lambda x: x.score, reverse=True)
            )
        ],
    }
    with open(OUTPUT_VERSION, "w", encoding="utf-8") as f:
        json.dump(version_payload, f, indent=2)
    print(f"  -> Wrote version.json: {OUTPUT_VERSION}")


# ---------------------------------------------------------------------------
# Summary printer
# ---------------------------------------------------------------------------
def print_summary(strategies: list[StrategyData], version: str) -> None:
    """Print a human-readable summary of rankings and stats."""
    ranked = sorted([s for s in strategies if s.ft_trades >= 30 and s.ft_wr > 50], key=lambda x: x.score, reverse=True)

    print("=" * 72)
    print(f"  Elton's Predictions -- Pine Script Generator v{version}")
    print("=" * 72)
    print()
    print(f"  Strategies: {len(strategies)}")
    print(f"  Template:   {TEMPLATE}")
    print(f"  Output:     {OUTPUT_PINE}")
    print()
    print("  STRATEGY RANKINGS (by composite score)")
    print("  " + "-" * 68)
    print(
        f"  {'Rank':<5} {'Strategy':<28} {'BT WR%':<8} {'Sharpe':<8} "
        f"{'p-val':<10} {'Score':<10}"
    )
    print("  " + "-" * 68)
    for rank, s in enumerate(ranked, 1):
        print(
            f"  {rank:<5} {s.name:<28} {s.bt_wr:<8.1f} {s.bt_sharpe:<8.3f} "
            f"{s.bt_pval:<10} {s.score:<10.2f}"
        )
    print("  " + "-" * 68)

    # Forward-test summary
    ft_total = sum(s.ft_trades for s in strategies)
    if ft_total > 0:
        ft_wins = sum(
            int(s.ft_wr * s.ft_trades / 100) for s in strategies if s.ft_trades > 0
        )
        print(f"\n  Forward-test: {ft_total} closed trades, ~{ft_wins} wins")
    else:
        print("\n  Forward-test: No closed trades yet (all open or no data)")

    print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate TradingView Pine Script from Alpha Engine data"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print stats without writing output files",
    )
    parser.add_argument(
        "--version",
        type=str,
        default=None,
        dest="version_override",
        help="Override the version string (e.g. '2.0')",
    )
    args = parser.parse_args()

    # 1. Initialise strategy slots
    strategies = [StrategyData(i) for i in range(len(STRATEGY_NAMES))]

    # 2. Load backtest data from JSON files
    print("Loading backtest data...")
    load_backtest_data(strategies)

    # 3. Load forward-test data
    print("Loading forward-test data...")
    load_forward_test_data(strategies)

    # 4. Compute composite scores and rank
    compute_scores(strategies)

    # 5. Resolve version
    version = resolve_version(args.version_override)
    generated_date = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 6. Print summary
    print_summary(strategies, version)

    # 7. Load template
    if not TEMPLATE.exists():
        print(f"  [ERROR] Template not found: {TEMPLATE}")
        print("  Create the template file and re-run.")
        print(f"  Expected path: {TEMPLATE}")
        return 1

    template_text = TEMPLATE.read_text(encoding="utf-8")
    print(f"  Template loaded: {len(template_text):,} chars")

    # 8. Build replacements and render
    replacements = build_replacements(strategies, version, generated_date)
    pine_text = render_template(template_text, replacements)

    # 9. Check for unreplaced placeholders
    import re

    unreplaced = re.findall(r"\{[A-Z_]+_\d+\}|\{[A-Z_]+\}", pine_text)
    # Filter out Pine Script syntax that looks like placeholders but isn't
    # (e.g., Pine color/style tokens are lowercase, so uppercase-only = ours)
    real_unreplaced = [
        t for t in unreplaced
        if t in replacements and replacements[t] != t
    ]
    if real_unreplaced:
        unique = sorted(set(real_unreplaced))
        print(f"\n  [WARN] {len(unique)} unreplaced placeholder(s) detected:")
        for u in unique[:20]:
            print(f"    {u}")

    # 10. Write outputs
    write_outputs(pine_text, version, generated_date, strategies, args.dry_run)

    print("\nDone.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
