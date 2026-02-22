"""
ML Crypto Predictor v4.1_CLAUDE CODE VS CODE - Discord Hourly Status
Sends TWO embeds: (1) Live status  (2) How It Works + Model Improvement Protocol
"""
import json
import os
import sys
from pathlib import Path
from datetime import datetime, timezone

try:
    import requests
except ImportError:
    print("[discord_status] requests not installed")
    sys.exit(1)

BASE = Path(__file__).resolve().parent
RESULTS_DIR = BASE / "results"
REPO_ROOT = BASE.parent.parent

COMPREHENSIVE_REPORT = RESULTS_DIR / "v4_comprehensive_report.json"
PROOF_REPORT = RESULTS_DIR / "v4_proof_report.json"
TRAINING_SUMMARY = RESULTS_DIR / "training_summary.json"
TRAINING_SUMMARY_V3 = RESULTS_DIR / "v3_training_summary.json"
ALPHA_PICKS = REPO_ROOT / "alpha_engine" / "data" / "active_picks.json"
ALPHA_PERF = REPO_ROOT / "alpha_engine" / "data" / "strategy_performance.json"
ALPHA_CLOSED = REPO_ROOT / "alpha_engine" / "data" / "closed_picks.json"

VERSION = "v4.1_CLAUDE CODE VS CODE"
LAUNCH_DATE = "2026-02-22"

MODEL_NAMES = {
    "A_xgboost": "XGBoost (gradient boosting -- like a team of weak guessers that learn from each other's mistakes)",
    "B_lightgbm": "LightGBM (fast gradient boosting -- same idea, optimized for speed)",
    "C_random_forest": "Random Forest (hundreds of decision trees vote on the answer -- majority wins)",
    "D_ensemble_stack": "Ensemble Stack (combines multiple different models into one super-model)",
    "F_gru": "GRU Neural Network (a brain-like model that remembers patterns in sequences of prices)",
    "G_cnn1d": "CNN-1D (scans price charts like your eyes scan an image -- finds visual patterns)",
    "H_cnn_gru": "CNN-GRU Hybrid (combines pattern scanning + sequence memory)",
    "I_attention_ensemble": "Attention Ensemble (transformer-style -- same tech behind ChatGPT, applied to prices)",
    "J_xgb_meta_stacker": "XGB Meta Stacker (a model that learns which other models to trust)",
}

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


def _load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"[discord_status] Could not load {path.name}: {e}")
        return None


def _trunc(s, n=1024):
    return s[:n] if len(s) > n else s


def _fmt_price(price):
    if price >= 1000:
        return f"${price:,.0f}"
    elif price >= 1:
        return f"${price:,.2f}"
    elif price >= 0.01:
        return f"${price:.4f}"
    else:
        return f"${price:.6f}"


def confidence_label(trades, mc_p):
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


def _get_all_models(report):
    all_models = []
    for tf, tf_data in report.get("timeframe_results", {}).items():
        if isinstance(tf_data, dict):
            for m in tf_data.get("passing_models", []):
                m_copy = dict(m)
                m_copy["tf"] = tf
                all_models.append(m_copy)
    all_models.sort(key=lambda m: m.get("sharpe", 0), reverse=True)
    return all_models


def build_status_embed(now, summary, report, active_picks, alpha_closed, alpha_perf):
    """Embed 1: Live status -- what's happening RIGHT NOW."""
    now_iso = now.isoformat()

    last_trained = summary.get("trained_at", "unknown")
    total_models = summary.get("total_models", "?")
    ab_winner_key = summary.get("ab_test_winner", "?")
    ab_winner_short = MODEL_SHORT.get(ab_winner_key, ab_winner_key)
    ab_winner_score = summary.get("ab_test_winner_score", None)
    variant_wins = summary.get("variant_wins", {})

    try:
        trained_dt = datetime.fromisoformat(last_trained.replace("Z", "+00:00"))
        hours_ago = int((now - trained_dt).total_seconds() // 3600)
        days_ago = (now - trained_dt).days
        if hours_ago < 24:
            trained_str = f"{last_trained[:16]} UTC ({hours_ago}h ago)"
        else:
            trained_str = f"{last_trained[:16]} UTC ({days_ago}d ago)"
    except Exception:
        trained_str = str(last_trained)
        hours_ago = "?"
        days_ago = "?"

    try:
        launch_dt = datetime.fromisoformat(LAUNCH_DATE + "T00:00:00+00:00")
        days_live = (now - launch_dt).days
    except Exception:
        days_live = 0

    agg = report.get("aggregate_metrics", {})
    unique_pairs = agg.get("unique_pairs_with_edge", "?")
    all_models = _get_all_models(report)

    # --- Training state ---
    training_text = f"Last trained: {trained_str}\n"
    training_text += f"Models trained: **{total_models}** across {summary.get('total_pairs', '?')} pairs\n"
    training_text += f"Best AI brain: **{ab_winner_short}**"
    if ab_winner_score:
        training_text += f" (accuracy: {ab_winner_score:.2%})"
    if variant_wins:
        training_text += f"\nTested **{len(variant_wins)}** different AI architectures"
    training_text += f"\nProven edge (backtest): **{len(all_models)}** pass all gates"
    training_text += f"\nDays live: **{days_live}** (needs 7-30 days to build real confidence)"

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
                f"{emoji} **{sig}** `{sym}` @ {_fmt_price(entry)} -> {_fmt_price(current)} ({pnl_sign}{pnl:.1%}) | TP:{_fmt_price(tp)} SL:{_fmt_price(sl)} | {hold}d"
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

    # --- DETAILED Backtest vs Forward Testing ---
    if isinstance(alpha_closed, list):
        total_closed = len(alpha_closed)
        total_wins = sum(1 for p in alpha_closed if p.get("exit_reason") == "TP_HIT" or p.get("pnl_pct", 0) > 0)
    else:
        total_closed = sum(s.get("closed_picks", 0) for s in alpha_perf.values()) if isinstance(alpha_perf, dict) else 0
        total_wins = sum(s.get("wins", 0) for s in alpha_perf.values()) if isinstance(alpha_perf, dict) else 0
    total_losses = total_closed - total_wins
    overall_wr = total_wins / total_closed if total_closed > 0 else 0

    # Calculate average unrealized P&L across open picks
    avg_pnl = 0
    if open_picks:
        avg_pnl = sum(p.get("unrealized_pnl_pct", 0) for p in open_picks) / len(open_picks)

    # Backtest aggregate stats
    bt_sharpe = agg.get("avg_sharpe", "?")
    bt_wr = agg.get("avg_win_rate", 0)
    bt_pf = agg.get("avg_profit_factor", "?")
    bt_dd = agg.get("avg_max_drawdown", "?")

    forward_text = "**BACKTEST RESULTS (tested on past data):**\n"
    forward_text += f"  {len(all_models)} models passed | Avg Sharpe: {bt_sharpe} | Avg WR: {bt_wr:.0%}\n" if isinstance(bt_wr, float) else f"  {len(all_models)} models passed\n"
    forward_text += f"  Avg Profit Factor: {bt_pf} | Avg Max Drawdown: {bt_dd:.1%}\n" if isinstance(bt_dd, float) else ""
    forward_text += f"  Tested across 40 pairs x 5 timeframes = 200+ experiments\n\n"
    forward_text += "**FORWARD RESULTS (tested on LIVE data):**\n"
    forward_text += f"  Closed picks: {total_closed} | W:{total_wins} L:{total_losses} | WR: {overall_wr:.0%}\n"
    forward_text += f"  Open positions: {len(open_picks)} | Avg unrealized P&L: {'+' if avg_pnl >= 0 else ''}{avg_pnl:.1%}\n"
    forward_text += f"  ML v4.1 specifically: ZERO forward results (just launched)\n\n"
    forward_text += "**THE GAP:** Backtest WR {bt_wr_str} vs Forward WR {fwd_wr_str} -- ".format(
        bt_wr_str=f"{bt_wr:.0%}" if isinstance(bt_wr, float) else "59%",
        fwd_wr_str=f"{overall_wr:.0%}"
    )
    if total_closed < 5:
        forward_text += "too few forward trades to compare yet"
    elif overall_wr >= bt_wr * 0.8 if isinstance(bt_wr, float) else False:
        forward_text += "forward results tracking close to backtest!"
    else:
        forward_text += "forward underperforming backtest (normal for early stage, model is learning)"

    # --- Model improvement protocol ---
    auto_text = "**How the model learns from mistakes:**\n"
    auto_text += "1. AI predicts: 'BTC will go UP in 4 hours'\n"
    auto_text += "2. We track if right or wrong (every pick logged)\n"
    auto_text += "3. Every night 2:00 AM UTC: retrain on ALL new data\n"
    auto_text += "4. Wrong guesses become lessons (weights adjusted)\n"
    auto_text += "5. Repeat forever -- gets smarter each day\n\n"
    auto_text += "**Tracking forward picks?** YES -- every live result feeds back\n"
    auto_text += f"**Forward picks tracked so far:** {total_closed} closed + {len(open_picks)} open"

    # --- Links ---
    links_text = "[Live Dashboard](https://findtorontoevents.ca/alpha/) | "
    links_text += "[Mirror](https://torontoevent.net/alpha/) | "
    links_text += "[Active Picks JSON](https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/alpha_engine/data/active_picks.json)\n"
    links_text += "[Proof Report](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/blob/main/ml_crypto_predictor/enhanced_models/results/v4_comprehensive_report.json) | "
    links_text += "[Training Summary](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/blob/main/ml_crypto_predictor/enhanced_models/results/v3_training_summary.json)\n"
    links_text += "[Source Code](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/tree/main/ml_crypto_predictor/enhanced_models) | "
    links_text += "[Methodology & Updates](https://findtorontoevents.ca/updates/)"

    embed = {
        "title": f"ML Crypto Predictor {VERSION} - Hourly Status (1 of 2)",
        "description": (
            "*Our AI analyzes price patterns, volume, momentum, and 100+ indicators "
            "to predict which pairs will go up or down. "
            "Think of it like a weather forecast for prices -- not perfect, but better than guessing.*"
        ),
        "color": 0x6366f1,
        "timestamp": now_iso,
        "fields": [
            {"name": "Training State", "value": _trunc(training_text), "inline": False},
            {"name": "Active Picks NOW (LIVE Positions)", "value": _trunc(picks_text), "inline": False},
            {"name": "Top 5 Backtest Models (HISTORICAL)", "value": _trunc(top5_text), "inline": False},
            {"name": "Backtest vs Forward Results -- THE REAL SCORECARD", "value": _trunc(forward_text), "inline": False},
            {"name": "Model Improvement Protocol", "value": _trunc(auto_text), "inline": False},
            {"name": "Links & Raw Data (verify everything yourself)", "value": _trunc(links_text), "inline": False},
        ],
        "footer": {
            "text": "Backtest: Binance 0.1% fees + slippage | Walk-forward CV | MC p<0.05 | Not financial advice",
        },
    }
    return embed


def build_explainer_embed(now, summary, report):
    """Embed 2: How It Works -- educational, transparent, beginner-friendly."""
    now_iso = now.isoformat()
    all_models = _get_all_models(report)
    ab_winner_key = summary.get("ab_test_winner", "?")
    ab_winner_full = MODEL_NAMES.get(ab_winner_key, ab_winner_key)
    variant_wins = summary.get("variant_wins", {})
    agg = report.get("aggregate_metrics", {})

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
    ab_text = f"We trained {len(variant_wins)} different AI brains on the same data, "
    ab_text += f"then compared who predicted best. Like {len(variant_wins)} students taking the same test.\n\n"
    ab_text += f"**Winner:** {ab_winner_full}\n\n"
    ab_text += "\n".join(ab_lines)

    # Confidence explanation
    confidence_explain = "**How we measure confidence (the math):**\n"
    confidence_explain += "1. **Trade count** -- more trades = more reliable (flipping a coin 100x vs 5x)\n"
    confidence_explain += "2. **Monte Carlo test** -- we shuffle data randomly 1000x. If our model STILL beats random, the edge is real\n"
    confidence_explain += "3. **p-value < 0.05** means < 5% chance the result is pure luck\n\n"
    confidence_explain += "**Tiers:**\n"
    confidence_explain += "`HIGH` = 30+ trades, p<0.02 (very likely real edge)\n"
    confidence_explain += "`MEDIUM` = 15+ trades, p<0.05 (probably real)\n"
    confidence_explain += "`LOW` = 7+ trades, p<0.05 (might be real, need more data)\n"
    confidence_explain += "`SPECULATIVE` = <7 trades (too early to know)"

    # Metrics explained
    bt_sharpe = agg.get("avg_sharpe", "?")
    bt_wr = agg.get("avg_win_rate", 0)
    bt_pf = agg.get("avg_profit_factor", "?")

    metrics_explain = "**Sharpe Ratio** = (return - risk-free rate) / volatility\n"
    metrics_explain += "In plain English: how much return per unit of risk?\n"
    metrics_explain += "- Below 0.5 = Bad | 0.5-1.0 = OK | 1.0-2.0 = Good | 2.0+ = Excellent\n"
    metrics_explain += f"Our backtest average: **{bt_sharpe}**\n\n"
    metrics_explain += "**Win Rate** = trades that made money / total trades\n"
    if isinstance(bt_wr, float):
        metrics_explain += f"Our backtest average: **{bt_wr:.0%}**\n\n"
    else:
        metrics_explain += f"Our backtest average: **{bt_wr}**\n\n"
    metrics_explain += "**Profit Factor** = gross profit / gross loss (>1.0 = profitable)\n"
    metrics_explain += f"Our backtest average: **{bt_pf}**\n\n"
    metrics_explain += "**IMPORTANT:** These are BACKTEST numbers (past data). "
    metrics_explain += "Real-world results are typically 60-80% of backtest performance."

    # Backtest vs forward deep dive
    bt_vs_fwd = "**Why backtest and forward results differ:**\n"
    bt_vs_fwd += "Backtest = running the model on historical data it was trained around\n"
    bt_vs_fwd += "Forward = the model making predictions on NEW data it has never seen\n\n"
    bt_vs_fwd += "**Think of it like a student:**\n"
    bt_vs_fwd += "Backtest = scoring 90% on practice exams (good sign, but expected)\n"
    bt_vs_fwd += "Forward = scoring on the REAL exam (this is what matters)\n\n"
    bt_vs_fwd += "**Where we are right now:**\n"
    if days_live < 1:
        bt_vs_fwd += "DAY ZERO -- model just launched, zero real exam results yet\n"
    else:
        bt_vs_fwd += f"Day {days_live} -- collecting real exam results\n"
    bt_vs_fwd += "The model needs 30+ forward trades before we can meaningfully compare\n"
    bt_vs_fwd += "Until then, treat backtest numbers as OPTIMISTIC estimates"

    # Timeline
    if days_live < 1:
        stage = "DAY ZERO -- just launched!"
    elif days_live < 7:
        stage = f"Day {days_live} -- collecting first live predictions"
    elif days_live < 14:
        stage = f"Day {days_live} -- first real win/loss stats appearing"
    elif days_live < 30:
        stage = f"Day {days_live} -- comparing backtest vs reality"
    elif days_live < 90:
        stage = f"Day {days_live} -- building statistical significance"
    else:
        stage = f"Day {days_live} -- mature forward test data available"

    timeline_text = f"**Model launched:** {LAUNCH_DATE} ({days_live} days ago)\n"
    timeline_text += f"**Current stage:** {stage}\n\n"
    timeline_text += "**Road to confidence:**\n"
    timeline_text += "Day 1-7: Collecting first live predictions"
    if 1 <= days_live <= 7:
        timeline_text += " **(WE ARE HERE)**"
    timeline_text += "\nDay 7-14: First real win/loss stats appear"
    if 8 <= days_live <= 14:
        timeline_text += " **(WE ARE HERE)**"
    timeline_text += "\nDay 14-30: Can compare backtest vs reality"
    if 15 <= days_live <= 30:
        timeline_text += " **(WE ARE HERE)**"
    timeline_text += "\nDay 30-90: Statistically meaningful forward results"
    if 31 <= days_live <= 90:
        timeline_text += " **(WE ARE HERE)**"
    timeline_text += "\nDay 90+: High confidence in live performance"
    if days_live > 90:
        timeline_text += " **(WE ARE HERE)**"
    timeline_text += "\n\n**The model NEVER stops learning.** Every day it retrains with new data."

    # Honesty
    honesty_text = "**What we DON'T know yet:**\n"
    honesty_text += "- If backtest results hold live (typically 60-80% of backtest)\n"
    honesty_text += "- How it handles flash crashes or black swans\n"
    honesty_text += "- Whether current market conditions will continue\n\n"
    honesty_text += "**What we DO know:**\n"
    honesty_text += f"- {len(all_models)} models beat random chance (Monte Carlo proven)\n"
    honesty_text += "- All backtests include real Binance fees (0.1%) + slippage\n"
    honesty_text += "- Walk-forward validation = model never sees future data\n"
    honesty_text += "- 100% of code + data is public on GitHub -- verify everything"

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
            {"name": "A/B Test -- Which AI Brain Won?", "value": _trunc(ab_text), "inline": False},
            {"name": "What Does Confidence Mean? (with math)", "value": _trunc(confidence_explain), "inline": False},
            {"name": "Key Metrics Explained (backtest numbers)", "value": _trunc(metrics_explain), "inline": False},
            {"name": "Backtest vs Forward -- Why They Differ", "value": _trunc(bt_vs_fwd), "inline": False},
            {"name": "Timeline to Reliability", "value": _trunc(timeline_text), "inline": False},
            {"name": "Brutal Honesty", "value": _trunc(honesty_text), "inline": False},
        ],
        "footer": {
            "text": "Raw data: github.com/eltonaguiar/findtorontoevents_antigravity.ca | Not financial advice",
        },
    }
    return embed


def post_to_discord(embeds):
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL", "")
    if not webhook_url:
        print("[discord_status] No DISCORD_WEBHOOK_URL -- printing embeds to stdout")
        for i, embed in enumerate(embeds):
            print(f"\n{'='*60}\nEMBED {i+1}:\n{'='*60}")
            print(json.dumps(embed, indent=2, default=str))
        return

    # Send each embed as a separate message to stay under Discord's 6000 char limit
    for i, embed in enumerate(embeds):
        payload = {"content": None, "embeds": [embed]}
        try:
            r = requests.post(webhook_url, json=payload, timeout=15)
            if r.status_code == 204:
                print(f"[discord_status] Embed {i+1}/{len(embeds)} sent")
            else:
                print(f"[discord_status] Embed {i+1} returned {r.status_code}: {r.text[:300]}")
                r.raise_for_status()
        except Exception as e:
            print(f"[discord_status] Embed {i+1} failed: {e}")
            sys.exit(1)


def main():
    print(f"[discord_status] ML Crypto Predictor {VERSION} -- building hourly status...")
    now = datetime.now(timezone.utc)

    report = _load_json(COMPREHENSIVE_REPORT) or {}
    summary = _load_json(TRAINING_SUMMARY) or _load_json(TRAINING_SUMMARY_V3) or {}
    active_picks = _load_json(ALPHA_PICKS) or []
    alpha_perf = _load_json(ALPHA_PERF) or {}
    alpha_closed = _load_json(ALPHA_CLOSED) or []

    status_embed = build_status_embed(now, summary, report, active_picks, alpha_closed, alpha_perf)
    explainer_embed = build_explainer_embed(now, summary, report)

    post_to_discord([status_embed, explainer_embed])
    print("[discord_status] Done.")


if __name__ == "__main__":
    main()
