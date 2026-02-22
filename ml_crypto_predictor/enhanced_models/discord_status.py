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
    "J_xgb_meta_stacker": "XGB Meta Stacker (a model that learns which other models to trust)"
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
    "J_xgb_meta_stacker": "XGB Meta Stacker"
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
        trained_dt = datetime.fromisoformat(last_trained.replace("Z", "+⁰⁰:00"))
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
        f"Last trained: {trained_str}
"
        f"Models trained: **{total_models}** across {summary.get("total_pairs", "?")} pairs
"
        f"Best AI brain: **{ab_winner_short}**"
    )
    if ab_winner_score:
        training_text += f" (accuracy: {ab_winner_score:.2%})"
    if variant_wins:
        training_text += f"
Tested **{len(variant_wins)}** different AI architectures"
    training_text += (
        f"
Proven edge (backtest): **{len(all_models)}** pass all gates
"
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
            emoji = "✎" if pnl >= 0 else "⚠"
            pick_lines.append(
                f"{emoji} **{sig}** `{sym}` @ {_fmt_price(entry)} -> {_fmt_price(current)} ({pnl_sign}{pnl:.1%}) | "
                f"TP:{_fmt_price(tp)} SL:{_fmt_price(sl)} | {hold}d"
            )
        total_open = len(open_picks)
        total_green = sum(1 for p in open_picks if p.get("unrealized_pnl_pct", 0) > 0)
        picks_text = f"**{total_open} LIVE positions** ({total_green} winning, {total_open - total_green} losing)
"
        picks_text += "
".join(pick_lines)
        if total_open > 6:
            picks_text += f"
*... and {total_open - 6} more on dashboard*"
        else:
            picks_text = "No active picks right now. Scanner runs every 30 min."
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
        wr_pct = f"{wr:.0%}" if isinstance(wr, float) and wr <= 1 else f"{wr}%
"
        trades_str = str(trades) if trades else "n/a"
        top5_lines.append(
            f"`{pair}/{tf}` {strat} | Sharpe **{sharpe:.2f}** | WR {wr_pct} | {trades_str} trades | {conf}"
        )
    top5_text = "
".join(top5_lines) if top5_lines else "No tradeable models yet."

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
        "**Backtest** = tested on PAST data (like studying old exam papers)
"
        "**Forward test** = tested on LIVE data in real-time (the actual exam)

"
        f"Backtest: {len(all_models)} models proven on historical data
"
        f"Forward: {total_closed} completed picks | W:{total_wins} L:{total_losses} | WR: {overall_wr:.0%}
"
        f"ML v4.1: ZERO forward results yet - launched today!
"
        f"Alpha Engine: LIVE tracking **{len(open_picks)}** positions"
    )

    # --- Model improvement protocol ---
    auto_text = (
        "**How the model learns from mistakes:**\n"
        "1. AI predicts: "BTC will go UP in 4 hours"
"
        "2. We track if it was right or wrong (every pick logged)
"
        "3. Every night 2:00 AM UTC: retrain on ALL new data
"
        "4. Wrong guesses become lessons (weights adjusted)
"
        "5. Repeat forever - gets smarter each day
"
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
            {"name": "Links & Raw Data (verify everything yourself)", "value": _trunc(
                "[Live Dashboard](https://findtorontoevents.ca/alpha/) | "
                "[Mirror Dashboard](https://torontoevent.net/alpha/) | "
                "[Active Picks JSON](https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/alpha_engine/data/active_picks.json)
"
                "[Proof Report](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/blob/main/ml_crypto_predictor/enhanced_models/results/v4_comprehensive_report.json)
"
                "[Training Summary](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/blob/main/ml_crypto_predictor/enhanced_models/results/v3_training_summary.json)
"
                "[All Source Code](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/tree/main/ml_crypto_predictor/enhanced_models)"
            ),
            "inline": False,
        },
        "footer": {
            "text": "Backtest: Binance 0.1% fees + slippage | Walk-forward CV | MC p
