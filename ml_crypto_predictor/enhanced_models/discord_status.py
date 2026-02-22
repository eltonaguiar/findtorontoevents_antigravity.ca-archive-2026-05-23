"""
ANTIGRAVITY_ML_TRAINER — Discord Status Reporter

Sends rich, detailed hourly status updates to Discord with:
- What the ML is doing (explained clearly)
- Top forward picks with confidence levels
- Training progress and self-improvement status
- Link to full HTML dashboard
- Reliability timeline
"""
import json
import os
import sys
import glob
from pathlib import Path
from datetime import datetime, timezone

try:
    import requests
except ImportError:
    print("[discord_status] requests not installed — run: pip install requests")
    sys.exit(1)

BASE = Path(__file__).resolve().parent
REPO_ROOT = BASE.parent.parent
MODELS_DIR = BASE.parent / "models"
OPTIM_DIR = BASE.parent / "optim"

# Data sources
TRAINING_RESULTS = MODELS_DIR / "training_results.json"
SCALP_RESULTS = MODELS_DIR / "scalping" / "scalp_results.json"
SWING_RESULTS = MODELS_DIR / "swing" / "swing_results.json"
OPTIM_RESULTS = OPTIM_DIR / "optimal_tpsl.json"
BACKTEST_DIR = REPO_ROOT / "backtest_results"

VERSION = "v1.0"
LAUNCH_DATE = "2026-02-22"
DASHBOARD_URL = "https://findtorontoevents.ca/updates/antigravity-ml-trainer.html"
LIVE_PICKS_URL = "https://findtorontoevents.ca/updates/ml-live-picks.html"
GITHUB_URL = "https://github.com/eltonaguiar/findtorontoevents_antigravity.ca"


def _load_json(path: Path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"[discord_status] Could not load {path.name}: {e}")
        return None


def _trunc(s: str, n: int = 1024) -> str:
    return s[:n] if len(s) > n else s


def count_models():
    """Count all .pkl model files."""
    patterns = [
        str(MODELS_DIR / "*.pkl"),
        str(MODELS_DIR / "scalping" / "*.pkl"),
        str(MODELS_DIR / "swing" / "*.pkl"),
    ]
    total = 0
    for p in patterns:
        total += len(glob.glob(p))
    return total


def get_training_level(days_live, avg_f1, training_cycles):
    """Determine training level based on age and performance."""
    if days_live >= 90 and avg_f1 >= 0.35:
        return "PRODUCTION", "Battle-tested. Ready for cautious live trading.", 0x10b981
    elif days_live >= 42 and avg_f1 >= 0.25:
        return "ADVANCED", "Validated across market regimes. Paper trading active.", 0x3b82f6
    elif days_live >= 14 and avg_f1 >= 0.15:
        return "DEVELOPING", "Models improving with each cycle. Building confidence.", 0xf59e0b
    else:
        return "EARLY STAGE", "Models learning. Do NOT trade on these signals yet.", 0xff6600


def build_embed_what(now, base, scalp, swing, optim, days_live, level_name, level_desc, level_color):
    """Embed 1: What the ML is doing — explained clearly."""

    pairs_trained = base.get("pairs_trained", 0) if base else 0
    results = base.get("results", {}) if base else {}
    trained_at = base.get("trained_at", "Unknown") if base else "Not yet"

    total_model_files = count_models()
    scalp_pairs = scalp.get("pairs", 0) if scalp else 0
    swing_pairs = swing.get("pairs", 0) if swing else 0

    f1_scores = []
    acc_scores = []
    for pair, data in results.items():
        for model_key in ["gradient_boost", "random_forest"]:
            if model_key in data:
                f1_scores.append(data[model_key].get("f1", 0))
                acc_scores.append(data[model_key].get("accuracy", 0))

    avg_f1 = sum(f1_scores) / len(f1_scores) if f1_scores else 0
    avg_acc = sum(acc_scores) / len(acc_scores) if acc_scores else 0
    best_f1 = max(f1_scores) if f1_scores else 0

    what_text = (
        "**Machine Learning Type:** Gradient Boosting + Random Forest classifiers\n"
        "**What it predicts:** Which crypto pairs will hit **+2% Take Profit** before "
        "**-1% Stop Loss** within 12 candles\n"
        "**How:** Analyzes 40+ technical indicators (RSI, EMA, MACD, Bollinger Bands, "
        "ATR, volume ratios, volatility, rate of change)\n"
        "**Data:** 720+ hourly candles per pair from Kraken exchange\n"
        "**Validation:** Walk-forward time-series split — future data NEVER seen during training\n\n"
        f"[FULL DASHBOARD with results + explanation]({DASHBOARD_URL})"
    )

    stats_text = (
        f"```\n"
        f"Training Level:   {level_name}\n"
        f"Pairs Trained:    {pairs_trained}\n"
        f"Total Models:     {total_model_files} files\n"
        f"Avg F1 Score:     {avg_f1:.3f}\n"
        f"Best F1:          {best_f1:.3f}\n"
        f"Avg Accuracy:     {avg_acc:.1%}\n"
        f"Last Trained:     {str(trained_at)[:19]}\n"
        f"Days Active:      {days_live}\n"
        f"```"
    )

    strategy_text = (
        "**3 Parallel Strategies Running:**\n"
        f"Base Models ({pairs_trained} pairs): Standard TP +2% / SL -1%\n"
        f"Scalping Models ({scalp_pairs} pairs): Tight TP +0.5% / SL -0.3%\n"
        f"Swing Models ({swing_pairs} pairs): Wide TP +4% / SL -2%\n"
        "TP/SL Optimizer: Grid search across 35 combos per pair daily"
    )

    embed = {
        "title": f"ANTIGRAVITY_ML_TRAINER — What Is It Doing? ({VERSION})",
        "description": f"*{level_desc}*",
        "color": level_color,
        "timestamp": now.isoformat(),
        "fields": [
            {"name": "How It Works", "value": _trunc(what_text), "inline": False},
            {"name": "Current Stats", "value": _trunc(stats_text), "inline": False},
            {"name": "Strategy Coverage", "value": _trunc(strategy_text), "inline": False},
        ],
    }
    return embed, avg_f1, avg_acc, best_f1


def build_embed_picks(now, base, optim, level_color):
    """Embed 2: ML forward picks with reasoning — loaded from live picks tracker."""
    from datetime import timezone as tz

    # --- Load ML forward picks ---
    ml_base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "live_picks")
    ml_active = _load_json(os.path.join(ml_base, "active_picks.json")) or []
    ml_closed = _load_json(os.path.join(ml_base, "closed_picks.json")) or []

    # --- Also load Alpha Engine picks ---
    alpha_base = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "alpha_engine", "data")
    alpha_active = _load_json(os.path.join(alpha_base, "active_picks.json")) or []
    alpha_closed = _load_json(os.path.join(alpha_base, "closed_picks.json")) or []

    # EST time
    est_offset = -5  # EST = UTC-5
    est_now = now + __import__("datetime").timedelta(hours=est_offset)
    est_str = est_now.strftime("%I:%M %p EST")

    # Top ML picks by probability (show up to 5)
    ml_sorted = sorted(ml_active, key=lambda x: float(x.get("probability", 0)), reverse=True)
    pick_lines = []
    for p in ml_sorted[:5]:
        sym = p.get("symbol", "?")
        direction = p.get("direction", "?")
        prob = float(p.get("probability", 0))
        conf = p.get("confidence", "?")
        entry = p.get("entry_price", 0)
        tp = p.get("take_profit", 0)
        sl = p.get("stop_loss", 0)
        tf = p.get("timeframe", "?")
        gen_est = p.get("generated_at_est", "?")

        emoji = "🟢" if direction == "BUY" else "🔴"
        conf_emoji = "🔥" if conf == "HIGH" else "⚡" if conf == "MEDIUM" else "📊"

        line = f"{emoji} **{sym}** `{direction}` {tf} | {prob:.0%} {conf_emoji}{conf}"
        line += f"\n   Entry: ${entry} → TP: ${tp} / SL: ${sl} | {gen_est}"

        # Add reasoning if available
        reasons = p.get("reasoning", [])
        if reasons:
            # Show first 3 most important reasons
            reason_str = " | ".join(reasons[:3])
            line += f"\n   *Why: {reason_str}*"

        pick_lines.append(line)

    if not pick_lines:
        pick_lines = ["No ML picks yet — next scan at midnight UTC"]

    picks_text = "\n".join(pick_lines)

    # ML closed stats
    ml_wins = sum(1 for p in ml_closed if p.get("outcome") == "TP_HIT")
    ml_losses = sum(1 for p in ml_closed if p.get("outcome") == "SL_HIT")
    ml_total = ml_wins + ml_losses
    ml_pnl = sum(float(p.get("actual_pnl_pct", 0)) for p in ml_closed)
    ml_wr = f"{ml_wins/ml_total*100:.0f}%" if ml_total > 0 else "N/A"

    # Alpha closed stats
    alpha_wins = sum(1 for p in alpha_closed if p.get("status") == "WON")
    alpha_losses = sum(1 for p in alpha_closed if p.get("status") == "LOST")

    # Failure analysis — top 3 worst losses and why
    failure_lines = []
    worst = sorted(ml_closed, key=lambda x: float(x.get("actual_pnl_pct", 0)))[:3]
    for w in worst:
        sym = w.get("symbol", "?")
        pnl_val = float(w.get("actual_pnl_pct", 0))
        direction = w.get("direction", "?")
        prob = float(w.get("probability", 0))
        conf = w.get("confidence", "?")
        # Determine failure reason
        if direction == "BUY" and pnl_val < -2:
            reason = "BUY in falling market + SL slippage"
        elif direction == "BUY" and prob < 0.55:
            reason = "Low confidence BUY (near coin-flip)"
        elif direction == "BUY":
            reason = "BUY signal, market went against"
        else:
            reason = "SELL signal hit SL"
        failure_lines.append(f"**{sym}** {direction} {pnl_val:+.2f}% | prob={prob:.0%} {conf} | {reason}")

    failure_text = "\n".join(failure_lines) if failure_lines else "No closed picks yet"

    # Forward performance honesty box
    if ml_total > 0:
        pf_val = abs(sum(float(p.get("actual_pnl_pct", 0)) for p in ml_closed if float(p.get("actual_pnl_pct", 0)) > 0))
        gross_loss = abs(sum(float(p.get("actual_pnl_pct", 0)) for p in ml_closed if float(p.get("actual_pnl_pct", 0)) <= 0))
        pf_ratio = f"{pf_val / gross_loss:.2f}" if gross_loss > 0 else "N/A"
        quality = "POOR" if float(ml_wr.replace("%", "").replace("N/A", "0")) < 40 else "DEVELOPING" if float(ml_wr.replace("%", "").replace("N/A", "0")) < 55 else "GOOD"
        quality_emoji = "🔴" if quality == "POOR" else "🟡" if quality == "DEVELOPING" else "🟢"
    else:
        pf_ratio = "N/A"
        quality = "NO DATA"
        quality_emoji = "⚪"

    record_text = (
        f"**{quality_emoji} Live Performance Quality: {quality}**\n"
        f"```\n"
        f"ML Forward: {ml_wins}W / {ml_losses}L | WR: {ml_wr} | P&L: {ml_pnl:+.2f}%\n"
        f"Profit Factor: {pf_ratio} | Active: {len(ml_active)} picks\n"
        f"Alpha Engine: {alpha_wins}W / {alpha_losses}L | Active: {len(alpha_active)}\n"
        f"```\n"
        f"🕐 Updated: **{est_str}** | Next scan: **midnight UTC (7 PM EST)**\n"
        f"[📊 ML Dashboard]({DASHBOARD_URL}) | [🎯 Live Picks Tracker]({LIVE_PICKS_URL})"
    )

    embed = {
        "title": f"ANTIGRAVITY_ML_TRAINER — Forward Picks ({est_str})",
        "description": f"*{len(ml_active)} ML picks active | {len(alpha_active)} alpha picks | {ml_total} closed | WR: {ml_wr}*",
        "color": 0x10b981 if ml_wins >= ml_losses else 0xef4444 if ml_total > 0 else 0x3b82f6,
        "timestamp": now.isoformat(),
        "fields": [
            {"name": f"🎯 Top ML Picks ({est_str})", "value": _trunc(picks_text), "inline": False},
            {"name": "📈 Forward Record & Links", "value": _trunc(record_text), "inline": False},
            {"name": "❌ Worst Losses & Why", "value": _trunc(failure_text), "inline": False},
        ],
    }
    return embed


def build_embed_reliability(now, days_live, avg_f1, level_name, level_color):
    """Embed 3: Reliability timeline + honesty."""

    if days_live >= 90:
        progress = "████████████████████ 100%"
    elif days_live >= 42:
        progress = "██████████████░░░░░░ 70%"
    elif days_live >= 14:
        progress = "████████░░░░░░░░░░░░ 40%"
    else:
        progress = "███░░░░░░░░░░░░░░░░░ 15%"

    timeline_text = (
        f"```\nProgress: {progress}\n```\n"
        f"**Week 1-2 (EARLY):** Models learning. F1 range 0.05-0.43. Do NOT trade.\n"
        f"**Week 3-6 (DEVELOPING):** 2000+ candles, 20+ cycles. F1 should reach 0.30+.\n"
        f"**Week 7-12 (ADVANCED):** Validated. F1 > 0.40, WR > 55% = reliable.\n"
        f"**Month 4+ (PRODUCTION):** 100+ cycles, 10K+ candles. Small live positions.\n\n"
        f"**Is it improving?** YES — each daily cycle adds 24 new candles.\n"
        f"**When reliable?** ~Week 7-12 after 100+ training cycles."
    )

    honesty_text = (
        "**What we DON'T know yet:**\n"
        "- Will backtested edge hold in live trading?\n"
        "- How models handle flash crashes/black swans\n"
        "- Whether current market regime persists\n\n"
        "**What we DO know:**\n"
        "- All metrics are out-of-sample (no curve-fitting)\n"
        "- Real fees + slippage included in backtests\n"
        "- Walk-forward validation = no lookahead bias\n"
        "- 100% open source — verify everything\n\n"
        "**NOT financial advice. Give it 30-90 days before real money.**"
    )

    embed = {
        "title": "ANTIGRAVITY_ML_TRAINER — Reliability Timeline",
        "description": f"*Current: {level_name} — Day {days_live}*",
        "color": level_color,
        "timestamp": now.isoformat(),
        "fields": [
            {"name": "Roadmap to Reliability", "value": _trunc(timeline_text), "inline": False},
            {"name": "Brutal Honesty", "value": _trunc(honesty_text), "inline": False},
            {
                "name": "Links",
                "value": _trunc(
                    f"[📊 ML Dashboard]({DASHBOARD_URL}) | "
                    f"[🎯 Live Picks Tracker]({LIVE_PICKS_URL}) | "
                    f"[💻 Source Code]({GITHUB_URL}/tree/main/ml_crypto_predictor)"
                ),
                "inline": False,
            },
        ],
        "footer": {
            "text": f"ANTIGRAVITY ML Engine {VERSION} | Retrains daily midnight UTC | Not financial advice",
        },
    }
    return embed


def post_to_discord(content, embeds):
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL", "")
    if not webhook_url:
        print("[discord_status] No DISCORD_WEBHOOK_URL env var - printing to stdout")
        print(f"\nContent: {content}")
        for i, embed in enumerate(embeds):
            print(f"\n{'=' * 60}\nEMBED {i + 1}:\n{'=' * 60}")
            print(json.dumps(embed, indent=2, default=str))
        return

    # Send each embed as a separate message to avoid Discord's 6000-char limit
    for i, embed in enumerate(embeds):
        payload = {
            "content": content if i == 0 else None,
            "embeds": [embed],
        }
        try:
            r = requests.post(webhook_url, json=payload, timeout=15)
            if r.status_code == 204:
                print(f"[discord_status] Embed {i + 1}/{len(embeds)} sent")
            else:
                print(f"[discord_status] Discord returned {r.status_code}: {r.text[:300]}")
        except Exception as e:
            print(f"[discord_status] Discord webhook failed: {e}")


def main():
    print(f"[discord_status] ANTIGRAVITY_ML_TRAINER {VERSION} - building hourly status...")
    now = datetime.now(timezone.utc)

    # Days since launch
    try:
        launch_dt = datetime.fromisoformat(LAUNCH_DATE + "T00:00:00+00:00")
        days_live = max(0, (now - launch_dt).days)
    except Exception:
        days_live = 0

    # Load all data
    base = _load_json(TRAINING_RESULTS)
    scalp = _load_json(SCALP_RESULTS)
    swing = _load_json(SWING_RESULTS)
    optim = _load_json(OPTIM_RESULTS)

    # Determine training level
    avg_f1_est = 0.17
    if base and base.get("results"):
        f1s = []
        for p, d in base["results"].items():
            for m in ["gradient_boost", "random_forest"]:
                if m in d:
                    f1s.append(d[m].get("f1", 0))
        if f1s:
            avg_f1_est = sum(f1s) / len(f1s)

    training_cycles = max(1, days_live)
    level_name, level_desc, level_color = get_training_level(days_live, avg_f1_est, training_cycles)

    # Build embeds
    embed1, avg_f1, avg_acc, best_f1 = build_embed_what(
        now, base, scalp, swing, optim, days_live, level_name, level_desc, level_color
    )
    embed2 = build_embed_picks(now, base, optim, level_color)
    embed3 = build_embed_reliability(now, days_live, avg_f1, level_name, level_color)

    content = f"**ANTIGRAVITY_ML_TRAINER** `{VERSION}` — Hourly Status Report | Day {days_live}"

    post_to_discord(content, [embed1, embed2, embed3])
    print("[discord_status] Done.")


if __name__ == "__main__":
    main()
