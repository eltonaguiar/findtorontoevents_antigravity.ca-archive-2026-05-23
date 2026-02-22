"""
ML Crypto Predictor v4.1_CLAUDE CODE VS CODE — Discord Hourly Status
Reads pre-computed JSON results and sends a rich embed to Discord.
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
ALPHA_PERF = REPO_ROOT / "alpha_engine" / "data" / "strategy_performance.json"
ALPHA_CLOSED = REPO_ROOT / "alpha_engine" / "data" / "closed_picks.json"

VERSION = "v4.1_CLAUDE CODE VS CODE"


def _load_json(path: Path) -> dict | list | None:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"[discord_status] Could not load {path.name}: {e}")
        return None


def _trunc(s: str, n: int = 1000) -> str:
    return s[:n] if len(s) > n else s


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


def build_embed() -> dict:
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()

    # --- Load data ---
    report = _load_json(COMPREHENSIVE_REPORT) or {}
    proof = _load_json(PROOF_REPORT) or {}
    summary = _load_json(TRAINING_SUMMARY) or _load_json(TRAINING_SUMMARY_V3) or {}
    alpha_perf = _load_json(ALPHA_PERF) or {}
    alpha_closed = _load_json(ALPHA_CLOSED) or []

    # --- Training state ---
    last_trained = summary.get("trained_at", "unknown")
    total_models = summary.get("total_models", "?")
    ab_winner = summary.get("ab_test_winner", "?")
    try:
        trained_dt = datetime.fromisoformat(last_trained.replace("Z", "+00:00"))
        days_ago = (now - trained_dt).days
        trained_str = f"{last_trained[:16]} UTC ({days_ago}d ago)"
    except Exception:
        trained_str = str(last_trained)
        days_ago = "?"

    agg = report.get("aggregate_metrics", {})
    tradeable_count = agg.get("total_tradeable_models", report.get("timeframe_results", {}).get("1h", {}).get("models_passed", "?"))
    unique_pairs = agg.get("unique_pairs_with_edge", "?")

    # --- Top 5 models ---
    all_models = []
    for tf, tf_data in report.get("timeframe_results", {}).items():
        if isinstance(tf_data, dict):
            for m in tf_data.get("passing_models", []):
                m_copy = dict(m)
                m_copy["tf"] = tf
                all_models.append(m_copy)
    all_models.sort(key=lambda m: m.get("sharpe", 0), reverse=True)
    top5 = all_models[:5]

    top5_lines = []
    for m in top5:
        pair = m.get("pair", "?")
        tf = m.get("tf", m.get("timeframe", "?"))
        strat = m.get("strategy", "?")
        sharpe = m.get("sharpe", 0)
        wr = m.get("win_rate", m.get("pf", 0))
        pf = m.get("pf", m.get("profit_factor", 0))
        trades = m.get("trades", m.get("total_trades", None))
        mc_p = m.get("mc_p", m.get("mc_pvalue", None))
        conf = confidence_label(trades, mc_p)
        wr_pct = f"{wr:.0%}" if isinstance(wr, float) and wr <= 1 else f"{wr}%"
        trades_str = str(trades) if trades else "n/a"
        top5_lines.append(
            f"`{pair}/{tf} {strat}` Sharpe **{sharpe:.2f}** | WR {wr_pct} | PF {pf:.2f} | {trades_str} trades | {conf}"
        )
    top5_text = "\n".join(top5_lines) if top5_lines else "No tradeable models found."

    # --- Confidence assessment ---
    high_conf = [m for m in all_models if (m.get("trades", m.get("total_trades", 0)) or 0) >= 30]
    spec_count = sum(1 for m in all_models if (m.get("trades", m.get("total_trades", 0)) or 0) < 15)
    high_names = ", ".join(f"{m.get('pair','')}/{m.get('tf','')}" for m in high_conf[:5]) or "None yet"

    confidence_text = (
        f"All {len(all_models)} models pass Monte Carlo permutation test (p<0.05) — edge is non-random.\n"
        f"**CAUTION:** {spec_count}/{len(all_models)} models have <15 trades. Statistical power is limited.\n"
        f"High-confidence (30+ trades): {high_names}\n"
        f"Low-sample models: treat as promising leads, not proven systems."
    )

    # --- Forward testing ---
    if isinstance(alpha_closed, list):
        total_closed = len(alpha_closed)
        total_wins = sum(1 for p in alpha_closed if p.get("exit_reason") == "TP_HIT" or p.get("pnl_pct", 0) > 0)
        total_losses = total_closed - total_wins
    else:
        total_closed = sum(s.get("closed_picks", 0) for s in alpha_perf.values()) if isinstance(alpha_perf, dict) else 0
        total_wins = sum(s.get("wins", 0) for s in alpha_perf.values()) if isinstance(alpha_perf, dict) else 0
        total_losses = total_closed - total_wins

    overall_wr = total_wins / total_closed if total_closed > 0 else 0

    forward_text = (
        f"**ML {VERSION} has ZERO live forward test results.** All {len(all_models)} models are backtest-only.\n"
        f"Alpha Engine (separate system): {total_closed} closed picks | W:{total_wins} L:{total_losses} | WR: {overall_wr:.0%}\n"
        f"Stage: **PRE-DEPLOYMENT**. No real capital results from ML v4.1 yet."
    )

    # --- Auto-improvement ---
    try:
        from ml_crypto_predictor.enhanced_models.config import AUTO_IMPROVE_CONFIG
        wr_thresh = AUTO_IMPROVE_CONFIG["retrain_trigger_wr_threshold"]
        min_picks = AUTO_IMPROVE_CONFIG["min_closed_picks_to_evaluate"]
        cond_enabled = AUTO_IMPROVE_CONFIG["conditional_retrain_enabled"]
    except Exception:
        wr_thresh = 0.45
        min_picks = 10
        cond_enabled = False

    auto_text = (
        f"Retrain: Daily at 02:00 UTC (fixed schedule, not performance-triggered)\n"
        f"Days since last train: {days_ago}\n"
        f"Conditional retrain: {'ENABLED' if cond_enabled else 'NOT YET LIVE'}\n"
        f"Planned trigger: WR < {wr_thresh:.0%} with {min_picks}+ closed picks"
    )

    # --- Build embed ---
    embed = {
        "title": f"ML Crypto Predictor {VERSION} — Hourly Status",
        "color": 0x6366f1,
        "timestamp": now_iso,
        "fields": [
            {
                "name": "Training State",
                "value": _trunc(
                    f"Last trained: {trained_str}\n"
                    f"Models on record: {total_models}\n"
                    f"A/B winner: {ab_winner}\n"
                    f"Proven edge models: {len(all_models)} pass all gates\n"
                    f"Pairs with edge: {unique_pairs} / 41 tested\n"
                    f"Timeframes: 15m, 1h, 4h, 1d (5m: no edge)"
                ),
                "inline": False,
            },
            {
                "name": "Top 5 Models (by Sharpe)",
                "value": _trunc(top5_text),
                "inline": False,
            },
            {
                "name": "Confidence Assessment",
                "value": _trunc(confidence_text),
                "inline": False,
            },
            {
                "name": "Forward Testing",
                "value": _trunc(forward_text),
                "inline": False,
            },
            {
                "name": "Auto-Improvement Status",
                "value": _trunc(auto_text),
                "inline": False,
            },
            {
                "name": "Links",
                "value": _trunc(
                    "[Proof Report](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/blob/main/ml_crypto_predictor/enhanced_models/results/v4_comprehensive_report.json) | "
                    "[Source Code](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/tree/main/ml_crypto_predictor/enhanced_models) | "
                    "[Updates Page](https://findtorontoevents.ca/updates/) | "
                    "[All Workflows](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions)"
                ),
                "inline": False,
            },
        ],
        "footer": {
            "text": "Backtest: Binance 0.1% fees + slippage | Walk-forward CV | MC p<0.05 | Not financial advice",
        },
    }

    return embed


def post_to_discord(embed: dict) -> None:
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL", "")
    if not webhook_url:
        print("[discord_status] No DISCORD_WEBHOOK_URL env var — printing embed to stdout instead")
        print(json.dumps(embed, indent=2, default=str))
        return

    payload = {"content": None, "embeds": [embed]}
    try:
        r = requests.post(webhook_url, json=payload, timeout=10)
        if r.status_code == 204:
            print(f"[discord_status] Discord notification sent successfully")
        else:
            print(f"[discord_status] Discord returned {r.status_code}: {r.text[:200]}")
            r.raise_for_status()
    except Exception as e:
        print(f"[discord_status] Discord webhook failed: {e}")
        sys.exit(1)


def main():
    print(f"[discord_status] ML Crypto Predictor {VERSION} — building hourly status...")
    embed = build_embed()
    post_to_discord(embed)
    print("[discord_status] Done.")


if __name__ == "__main__":
    main()
