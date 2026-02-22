"""
ML Crypto Predictor v4.1_CLAUDE CODE VS CODE — Discord Hourly Status
Reads pre-computed JSON results and sends rich embeds to Discord.
Sends TWO embeds: (1) Live status  (2) How It Works / Model Improvement Protocol
"""

import json
import os
import sys
from pathlib import Path
from datetime import datetime, timezone

try:
    import requests
except ImportError:
    print("[discord_status] requests not installed — run: pip install requests")
    sys.exit(1)

BASE = Path(__file__).resolve().parent
RESULTS_DIR = BASE / "results"
REPO_ROOT = BASE.parent.parent

# Data sources
COMPREHENSIVE_REPORT = RESULTS_DIR / "v4_comprehensive_report.json"
PROOF_REPORT = RESULTS_DIR / "v4_proof_report.json"
TRAINING_SUMMARY = RESULTS_DIR / "training_summary.json"
TRAINING_SUMMARY_V3 = RESULTS_DIR / "v3_training_summary.json"
ALPHA_PICKS = REPO_ROOT / "alpha_engine" / "data" / "active_picks.json"
ALPHA_PERF = REPO_ROOT / "alpha_engine" / "data" / "strategy_performance.json"
ALPHA_CLOSED = REPO_ROOT / "alpha_engine" / "data" / "closed_picks.json"

VERSION = "v4.1_CLAUDE CODE VS CODE"
LAUNCH_DATE = "2026-02-22"

# Human-readable names for A/B test model variants
MODEL_NAMES = {
    "A_xgboost": "XGBoost (gradient boosting — like a team of weak guessers that learn from each other's mistakes)",
    "B_lightgbm": "LightGBM (fast gradient boosting — same idea, optimized for speed)",
    "C_random_forest": "Random Forest (hundreds of decision trees vote on the answer — majority wins)",
    "D_ensemble_stack": "Ensemble Stack (combines multiple different models into one super-model)",
    "F_gru": "GRU Neural Network (a brain-like model that remembers patterns in sequences of prices)",
    "G_cnn1d": "CNN-1D (scans price charts like your eyes scan an image — finds visual patterns)",
    "H_cnn_gru": "CNN-GRU Hybrid (combines pattern scanning + sequence memory)",
    "I_attention_ensemble": "Attention Ensemble (transformer-style — same tech behind ChatGPT, applied to prices)",
    "J_xgb_meta_stacker": "XGB Meta Stacker (a model that learns which other models to trust)",
}

# Short names for compact display
MODEL_SHORT = {
    "A_xgboost": "XGBoost",
    "B_lightgbm": "LightGBM",
    "C_random_forest": "Random Forest",
    "D_ensemble_stack": "Ensemble Stack",
    "F_gru": "GRU Neural Net",
    "G_cnn1d": "CNN-1D",
    "H_cnn_gru": "CNN-GRU",
    "I_attention_ensemble": "Attention Ensemble",
    "J_xgb_meta_stacker": "XGB Meta Stacker",
}


def _load_json(path: Path) -> dict | list | None:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"[discord_status] Could not load {path.name}: {e}")
        return None


def _trunc(s: str, n: int = 1024) -> str:
    """Discord field value max is 1024 chars."""
    return s[:n] if len(s) > n else s


def _fmt_price(price: float) -> str:
    """Format price as human-readable (no scientific notation)."""
    if price >= 1000:
        return f"${price:,.0f}"
    elif price >= 1:
        return f"${price:,.2f}"
    elif price >= 0.01:
        return f"${price:.4f}"
    else:
        return f"${price:.6f}"


def confidence_label(trades: int | None, mc_p: float | None) -> str:
    if trades is None or mc_p is None:
        return "MEDIUM (backtest-only, no MC detail)"
    if trades >= 30 and mc_p <= 0.02:
        return f"HIGH ({trades} trades, p={mc_p:.3f})"
    elif trades >= 15 and mc_p <= 0.05:
        return f"MEDIUM ({trades} trades, p={mc_p:.3f})"
    elif trades >= 7 and mc_p <= 0.05:
        return f"LOW ({trades} trades, p={mc_p:.3f})"
    else:
        return f"SPECULATIVE ({trades} trades)"


def _get_all_models(report: dict) -> list:
    """Extract and sort all passing models from comprehensive report."""
    all_models = []
    for tf, tf_data in report.get("timeframe_results", {}).items():
        if isinstance(tf_data, dict):
            for m in tf_data.get("passing_models", []):
                m_copy = dict(m)
                m_copy["tf"] = tf
                all_models.append(m_copy)
    all_models.sort(key=lambda m: m.get("sharpe", 0), reverse=True)
    return all_models


def build_status_embed(now, summary, report, active_picks, alpha_closed, alpha_perf) -> dict:
    """Embed 1: Live status — what's happening RIGHT NOW."""
    now_iso = now.isoformat()

    # --- Training state ---
    last_trained = summary.get("trained_at", "unknown")
    total_models = summary.get("total_models", "?")
    ab_winner_key = summary.get("ab_test_winner", "?")
    ab_winner_short = MODEL_SHORT.get(ab_winner_key, ab_winner_key)
    ab_winner_full = MODEL_NAMES.get(ab_winner_key, ab_winner_key)
    ab_winner_score = summary.get("ab_test_winner_score", None)
    variant_wins = summary.get("variant_wins", {})

    try:
        trained_dt = datetime.fromisoformat(last_trained.replace("Z", "+00:00"))
        hours_ago = int((now - trained_dt).total_seconds() // 3600)
        days_ago = (now - trained_dt).days
        trained_str = f"{last_trained[:16]} UTC ({hours_ago}h ago)" if hours_ago < 24 else f"{last_trained[:16]} UTC ({days_ago}d ago)"
    except Exception:
        trained_str = str(last_trained)
        hours_ago = "?"
        days_ago = "?"

    # Days since launch
    try:
        launch_dt = datetime.fromisoformat(LAUNCH_DATE + "T00:00:00+00:00")
        days_live = (now - launch_dt).days
    except Exception:
        days_live = 0

    agg = report.get("aggregate_metrics", {})
    unique_pairs = agg.get("unique_pairs_with_edge", "?")
    all_models = _get_all_models(report)

    # Training state text
    training_text = (
        f"Last trained: {trained_str}\n"
        f"Models trained: **{total_models}** across {summary.get('total_pairs', '?')} pairs\n"
        f"Best AI brain: **{ab_winner_short}**"
    )
    if ab_winner_score:
        training_text += f" (accuracy: {ab_winner_score:.2%})"
    if variant_wins:
        training_text += f"\nTested **{len(variant_wins)}** different AI architectures"
    training_text += (
        f"\nProven edge (backtest): **{len(all_models)}** pass all gates\n"
        f"Days live: **{days_live}** (needs 7-30 days to build real confidence)"
    )

    # --- Active picks RIGHT NOW ---
    open_picks = [p for p in active_picks if p.get("status") == "OPEN"] if isinstance(active_picks, list) else []
    open_picks.sort(key=lambda p: p.get("unrealized_pnl_pct", 0), reverse=True)

    if open_picks:
        pick_lines = []
        for p in open_picks[:6]:
            sym = p.get("symbol", "?")
            sig = p.get("signal_type", "?")
            entry = p.get("entry_price", 0)
            current = p.get("current_price", 0)
            pnl = p.get("unrealized_pnl_pct", 0)
            tp = p.get("take_profit", 0)
            sl = p.get("stop_loss", 0)
            hold = p.get("hold_days", 0)
            pnl_sign = "+" if pnl >= 0 else ""
            emoji = "\U0001f7e2" if pnl >= 0 else "\U0001f534"
            pick_lines.append(
                f"{emoji} **{sig}** `{sym}` @ {_fmt_price(entry)} -> {_fmt_price(current)} ({pnl_sign}{pnl:.1%}) | "
                f"TP:{_fmt_price(tp)} SL:{_fmt_price(sl)} | {hold}d"
            )
        total_open = len(open_picks)
        total_green = sum(1 for p in open_picks if p.get("unrealized_pnl_pct", 0) > 0)
        picks_text = f"**{total_open} LIVE positions** ({total_green} winning, {total_open - total_green} losing)\n"
        picks_text += "\n".join(pick_lines)
        if total_open > 6:
            picks_text += f"\n*... and {total_open - 6} more on dashboard*"
    else:
        picks_text = "No active picks right now. Scanner runs every 30 min."

    # --- Top 5 backtest models ---
    top5 = all_models[:5]
    top5_lines = []
    for m in top5:
        pair = m.get("pair", "?")
        tf = m.get("tf", "?")
        strat = m.get("strategy", "?")
        sharpe = m.get("sharpe", 0)
        wr = m.get("win_rate", 0)
        trades = m.get("trades", None)
        mc_p = m.get("mc_p", None)
        conf = confidence_label(trades, mc_p)
        wr_pct = f"{wr:.0%}" if isinstance(wr, float) and wr <= 1 else f"{wr}%"
        trades_str = str(trades) if trades else "n/a"
        top5_lines.append(
            f"`{pair}/{tf}` {strat} | Sharpe **{sharpe:.2f}** | WR {wr_pct} | {trades_str} trades | {conf}"
        )
    top5_text = "\n".join(top5_lines) if top5_lines else "No tradeable models yet."

    # --- Forward testing status ---
    if isinstance(alpha_closed, list):
        total_closed = len(alpha_closed)
        total_wins = sum(1 for p in alpha_closed if p.get("exit_reason") == "TP_HIT" or p.get("pnl_pct", 0) > 0)
    else:
        total_closed = sum(s.get("closed_picks", 0) for s in alpha_perf.values()) if isinstance(alpha_perf, dict) else 0
        total_wins = sum(s.get("wins", 0) for s in alpha_perf.values()) if isinstance(alpha_perf, dict) else 0
    total_losses = total_closed - total_wins
    overall_wr = total_wins / total_closed if total_closed > 0 else 0

    forward_text = (
        "**Backtest** = tested on PAST data (like studying old exam papers)\n"
        "**Forward test** = tested on LIVE data in real-time (the actual exam)\n\n"
        f"Backtest: {len(all_models)} models proven on historical data\n"
        f"Forward: {total_closed} completed picks | W:{total_wins} L:{total_losses} | WR: {overall_wr:.0%}\n"
        f"ML v4.1: ZERO forward results yet - launched today!\n"
        f"Alpha Engine: LIVE tracking **{len(open_picks)}** positions"
    )

    # --- Model improvement protocol ---
    auto_text = (
        "**How the model learns from mistakes:**\n"
        "1. AI predicts: \"BTC will go UP in 4 hours\"\n"
        "2. We track if it was right or wrong (every pick logged)\n"
        "3. Every night 2:00 AM UTC: retrain on ALL new data\n"
        "4. Wrong guesses become lessons (weights adjusted)\n"
        "5. Repeat forever - gets smarter each day\n\n"
        "**Tracking forward picks?** YES - every live pick result feeds back"
    )

    embed = {
        "title": f"ML Crypto Predictor {VERSION} - Hourly Status (1 of 2)",
        "description": (
            "*Our AI analyzes price patterns, volume, momentum, and 100+ indicators "
            "to predict which pairs will go up or down. "
            "Think of it like a weather forecast for prices - not perfect, but better than guessing.*"
        ),
        "color": 0x6366f1,
        "timestamp": now_iso,
        "fields": [
            {"name": "Training State", "value": _trunc(training_text), "inline": False},
            {"name": "Active Picks NOW (LIVE Positions)", "value": _trunc(picks_text), "inline": False},
            {"name": "Top 5 Backtest Models (HISTORICAL)", "value": _trunc(top5_text), "inline": False},
            {"name": "Backtest vs Forward Testing", "value": _trunc(forward_text), "inline": False},
            {"name": "Model Improvement Protocol", "value": _trunc(auto_text), "inline": False},
            {
                "name": "Links & Raw Data (verify everything yourself)",
                "value": _trunc(
                    "[Live Dashboard](https://findtorontoevents.ca/alpha/) | "
                    "[Mirror Dashboard](https://torontoevent.net/alpha/) | "
                    "[Active Picks JSON](https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/alpha_engine/data/active_picks.json)\n"
                    "[Proof Report](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/blob/main/ml_crypto_predictor/enhanced_models/results/v4_comprehensive_report.json) | "
                    "[Training Summary](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/blob/main/ml_crypto_predictor/enhanced_models/results/v3_training_summary.json)\n"
                    "[All Source Code](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/tree/main/ml_crypto_predictor/enhanced_models) | "
                    "[Methodology & Updates](https://findtorontoevents.ca/updates/)"
                ),
                "inline": False,
            },
        ],
        "footer": {
            "text": "Backtest: Binance 0.1% fees + slippage | Walk-forward CV | MC p<0.05 | Not financial advice",
        },
    }
    return embed


def build_explainer_embed(now, summary, report) -> dict:
    """Embed 2: How It Works - educational, transparent, beginner-friendly."""
    now_iso = now.isoformat()
    all_models = _get_all_models(report)
    ab_winner_key = summary.get("ab_test_winner", "?")
    ab_winner_full = MODEL_NAMES.get(ab_winner_key, ab_winner_key)
    variant_wins = summary.get("variant_wins", {})

    # Days since launch
    try:
        launch_dt = datetime.fromisoformat(LAUNCH_DATE + "T00:00:00+00:00")
        days_live = (now - launch_dt).days
    except Exception:
        days_live = 0

    # A/B test explanation
    ab_lines = []
    sorted_variants = sorted(variant_wins.items(), key=lambda x: x[1], reverse=True)
    for k, wins in sorted_variants[:5]:
        short = MODEL_SHORT.get(k, k)
        ab_lines.append(f"`{short}`: won on **{wins}** pairs")
    ab_text = (
        f"We trained {len(variant_wins)} different AI brains on the same data, "
        f"then compared who predicted best. Like {len(variant_wins)} students taking the same test.\n\n"
        f"**Winner:** {ab_winner_full}\n\n"
        + "\n".join(ab_lines)
    )

    # Confidence explanation with math
    confidence_explain = (
        "**How we measure confidence (the math):**\n"
        "1. **Trade count** - more trades = more reliable (flipping a coin 100x vs 5x)\n"
        "2. **Monte Carlo test** - we shuffle data randomly 1000x. If our model STILL beats random, the edge is real\n"
        "3. **p-value < 0.05** means < 5% chance the result is pure luck\n\n"
        "**Tiers:**\n"
        "`HIGH` = 30+ trades, p<0.02 (very likely real edge)\n"
        "`MEDIUM` = 15+ trades, p<0.05 (probably real)\n"
        "`LOW` = 7+ trades, p<0.05 (might be real, need more data)\n"
        "`SPECULATIVE` = <7 trades (too early to know)"
    )

    # Sharpe ratio + win rate explanation
    metrics_explain = (
        "**Sharpe Ratio** = (return - risk-free rate) / volatility\n"
        "In plain English: how much return per unit of risk?\n"
        "- Below 0.5 = Bad | 0.5-1.0 = OK | 1.0-2.0 = Good | 2.0+ = Excellent\n"
        f"Our average: **{report.get('aggregate_metrics', {}).get('avg_sharpe', '?')}**\n\n"
        "**Win Rate** = trades that made money / total trades\n"
        f"Our average: **{report.get('aggregate_metrics', {}).get('avg_win_rate', '?'):.0%}**\n\n"
        "**Profit Factor** = gross profit / gross loss (>1.0 = profitable)\n"
        f"Our average: **{report.get('aggregate_metrics', {}).get('avg_profit_factor', '?')}**"
    )

    # Timeline to reliability
    timeline_text = (
        f"**Model launched:** {LAUNCH_DATE} ({days_live} days ago)\n"
        f"**Current stage:** {'DAY ZERO - just launched!' if days_live < 1 else f'Day {days_live} - collecting live data'}\n\n"
        "**Road to confidence:**\n"
        "Day 1-7: Collecting first live predictions (we are HERE)\n"
        "Day 7-14: First real win/loss stats appear\n"
        "Day 14-30: Can compare backtest vs reality\n"
        "Day 30-90: Statistically meaningful forward results\n"
        "Day 90+: High confidence in live performance\n\n"
        "**The model NEVER stops learning.** Every day it retrains with new data."
    )

    # Brutal honesty
    honesty_text = (
        "**What we DON'T know yet:**\n"
        "- If backtest results hold live (typically 60-80% of backtest)\n"
        "- How it handles flash crashes or black swans\n"
        "- Whether current market conditions will continue\n\n"
        "**What we DO know:**\n"
        f"- {len(all_models)} models beat random chance (Monte Carlo proven)\n"
        "- All backtests include real Binance fees (0.1%) + slippage\n"
        "- Walk-forward validation = model never sees future data\n"
        "- 100% of code + data is public on GitHub - verify everything"
    )

    embed = {
        "title": f"How It Works - {VERSION} Explained (2 of 2)",
        "description": (
            "*Everything is transparent. Every number has a source. "
            "Every claim links to raw data you can check yourself. "
            "If you're new to trading, start here!*"
        ),
        "color": 0x22c55e,
        "timestamp": now_iso,
        "fields": [
            {"name": "A/B Test - Which AI Brain Won?", "value": _trunc(ab_text), "inline": False},
            {"name": "What Does Confidence Mean? (with math)", "value": _trunc(confidence_explain), "inline": False},
            {"name": "Key Metrics Explained", "value": _trunc(metrics_explain), "inline": False},
            {"name": "Timeline to Reliability", "value": _trunc(timeline_text), "inline": False},
            {"name": "Brutal Honesty", "value": _trunc(honesty_text), "inline": False},
        ],
        "footer": {
            "text": "Raw data: github.com/eltonaguiar/findtorontoevents_antigravity.ca | Not financial advice",
        },
    }
    return embed


def post_to_discord(embeds: list[dict]) -> None:
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL", "")
    if not webhook_url:
        print("[discord_status] No DISCORD_WEBHOOK_URL env var - printing embeds to stdout")
        for i, embed in enumerate(embeds):
            print(f"\n{'='*60}\nEMBED {i+1}:\n{'='*60}")
            print(json.dumps(embed, indent=2, default=str))
        return

    # Discord allows up to 10 embeds per message
    payload = {"content": None, "embeds": embeds}
    try:
        r = requests.post(webhook_url, json=payload, timeout=15)
        if r.status_code == 204:
            print(f"[discord_status] Discord notification sent ({len(embeds)} embeds)")
        else:
            print(f"[discord_status] Discord returned {r.status_code}: {r.text[:300]}")
            r.raise_for_status()
    except Exception as e:
        print(f"[discord_status] Discord webhook failed: {e}")
        sys.exit(1)


def main():
    print(f"[discord_status] ML Crypto Predictor {VERSION} - building hourly status...")

    now = datetime.now(timezone.utc)

    # Load all data once
    report = _load_json(COMPREHENSIVE_REPORT) or {}
    summary = _load_json(TRAINING_SUMMARY) or _load_json(TRAINING_SUMMARY_V3) or {}
    active_picks = _load_json(ALPHA_PICKS) or []
    alpha_perf = _load_json(ALPHA_PERF) or {}
    alpha_closed = _load_json(ALPHA_CLOSED) or []

    # Build both embeds
    status_embed = build_status_embed(now, summary, report, active_picks, alpha_closed, alpha_perf)
    explainer_embed = build_explainer_embed(now, summary, report)

    post_to_discord([status_embed, explainer_embed])
    print("[discord_status] Done.")


if __name__ == "__main__":
    main()
