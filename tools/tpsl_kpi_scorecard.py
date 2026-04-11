#!/usr/bin/env python3
"""TP/SL KPI Scorecard — weekly delta report for the winrate filter rollout.

Compares the last 7 days of closed picks to the prior 7 days and emits a
Markdown scorecard + a machine-readable JSON artifact. Purpose: measure
whether the 2026-04-11 winrate filter wiring (commits 3686fc23d0 /
1fa2bac698) actually moved the KPIs the plan promised.

KPIs tracked (targets from docs/superpowers/plans/2026-04-11-crypto-prediction-tpsl-improvement.md):

    1. tp_hit_rate       target >= 45%  (baseline 25.8%)
    2. sl_hit_rate       target <= 35%  (baseline 47.5%)
    3. win_rate          target >= 60% at conf >= 0.8
    4. buy_label_share   target ~= 0%   (label bug fixed)
    5. unknown_strat_pct target <  5%

Input: audit_trail/data/closed_picks.json (the canonical closed-pick store
that tpsl_optimizer.py already reads).

Output:
    alpha_engine/data/tpsl_kpi_scorecard.json   (machine-readable)
    updates/2026-04-11-tpsl-kpi-scorecard.md    (human-readable, timestamped)

Usage:
    python tools/tpsl_kpi_scorecard.py
    python tools/tpsl_kpi_scorecard.py --weeks 2
    python tools/tpsl_kpi_scorecard.py --redis
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CLOSED_PICKS = ROOT / "alpha_engine" / "data" / "closed_picks.json"
DEFAULT_OUT_JSON = ROOT / "alpha_engine" / "data" / "tpsl_kpi_scorecard.json"
DEFAULT_OUT_MD = ROOT / "updates"


def _is_placeholder_pick(pick: dict) -> bool:
    """Detect resolver-placeholder rows that pollute aggregates.

    2026-04-11 finding: 635 MATICUSDT rows in closed_picks.json are
    identical placeholders (direction=BUY, entry==exit, pnl=-0.15,
    reason=TIME_EXIT), likely written by a resolver when the symbol
    was delisted after the Polygon MATIC->POL rebrand. They drag the
    aggregate win rate down by 17.4% and cumulative pnl by -95.25 pp.

    This helper lets downstream consumers skip such rows without
    mutating the source data. Migration is a separate concern.
    """
    try:
        entry = float(pick.get("entry_price") or 0)
        exitp = float(pick.get("exit_price") or 0)
        pnl = float(pick.get("pnl_pct") or pick.get("pnl") or 0)
    except (TypeError, ValueError):
        return False
    reason = str(pick.get("exit_reason", "") or "").strip().lower()
    # Exact match of the MATICUSDT pattern: zero-move "trade" closed with
    # a hardcoded -0.15 pnl via time_exit.
    if entry > 0 and entry == exitp and abs(pnl - (-0.15)) < 1e-9 and reason == "time_exit":
        return True
    return False


def _parse_ts(ts_str: Any) -> datetime | None:
    if not ts_str:
        return None
    try:
        s = str(ts_str).replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError):
        return None


def _classify_exit(pick: dict) -> str:
    """Classify the exit of a closed pick as 'tp' / 'sl' / 'time'.

    Parser maps the real exit_reason strings observed in
    alpha_engine/data/closed_picks.json (3,652 rows, 2026-04-11):

        sl (1414), time_exit (915), tp (734), expired (200),
        sl_hit (191), tp_hit (123), price_resolved (30),
        tp_hit_resolved (25), sl_hit_resolved (20)

    The previous parser only checked for 'tp_hit'/'sl_hit' substrings
    and missed the bare 'tp'/'sl' values, dumping them into 'time'.
    """
    reason = str(pick.get("exit_reason", "") or pick.get("reason", "") or "").strip().lower()
    # Bare tokens first (dominant 1414+734=2148 rows).
    if reason == "sl":
        return "sl"
    if reason == "tp":
        return "tp"
    # Substring matches catch the _hit / _resolved / take_profit / stop_loss variants.
    if any(k in reason for k in ("tp_hit", "take_profit", "tp hit", "take profit")):
        return "tp"
    if any(k in reason for k in ("sl_hit", "stop_loss", "sl hit", "stop loss")):
        return "sl"
    # Time-exit family.
    if reason in ("time_exit", "expired", "timeout", "time", "time_stop"):
        return "time"
    # price_resolved and other unknowns: treat as time (can't classify).
    return "time"


def _compute_bucket(picks: list[dict]) -> dict:
    n = len(picks)
    if n == 0:
        return {
            "n": 0, "wins": 0, "losses": 0, "wr_pct": 0.0,
            "tp_hits": 0, "sl_hits": 0, "time_exits": 0,
            "tp_hit_rate_pct": 0.0, "sl_hit_rate_pct": 0.0,
            "buy_label_count": 0, "buy_label_share_pct": 0.0,
            "unknown_strat_count": 0, "unknown_strat_pct": 0.0,
            "high_conf_n": 0, "high_conf_wr_pct": 0.0,
        }

    def _pnl(p: dict) -> float:
        try:
            return float(p.get("pnl_pct", p.get("pnl", 0)) or 0)
        except (TypeError, ValueError):
            return 0.0

    wins = sum(1 for p in picks if _pnl(p) > 0)
    losses = sum(1 for p in picks if _pnl(p) < 0)
    exits = [_classify_exit(p) for p in picks]
    tp_hits = exits.count("tp")
    sl_hits = exits.count("sl")
    time_exits = exits.count("time")
    buy_count = sum(1 for p in picks if str(p.get("direction", "")).upper() == "BUY")
    unknown_count = sum(1 for p in picks if str(p.get("strategy", "") or "").strip() in ("", "unknown"))

    high_conf_picks = [p for p in picks if float(p.get("confidence", 0) or 0) >= 0.8]
    high_conf_wins = sum(1 for p in high_conf_picks if _pnl(p) > 0)
    high_conf_n = len(high_conf_picks)

    return {
        "n": n,
        "wins": wins,
        "losses": losses,
        "wr_pct": round(wins / n * 100, 2),
        "tp_hits": tp_hits,
        "sl_hits": sl_hits,
        "time_exits": time_exits,
        "tp_hit_rate_pct": round(tp_hits / n * 100, 2),
        "sl_hit_rate_pct": round(sl_hits / n * 100, 2),
        "buy_label_count": buy_count,
        "buy_label_share_pct": round(buy_count / n * 100, 2),
        "unknown_strat_count": unknown_count,
        "unknown_strat_pct": round(unknown_count / n * 100, 2),
        "high_conf_n": high_conf_n,
        "high_conf_wr_pct": round(high_conf_wins / high_conf_n * 100, 2) if high_conf_n else 0.0,
    }


def _delta(current: float, baseline: float, higher_is_better: bool = True) -> dict:
    diff = round(current - baseline, 2)
    arrow = "→"
    if diff > 0.5:
        arrow = "↑" if higher_is_better else "↓"
    elif diff < -0.5:
        arrow = "↓" if higher_is_better else "↑"
    return {"delta_pp": diff, "arrow": arrow}


def build_scorecard(closed_picks_path: Path, weeks: int = 1) -> dict:
    try:
        raw = json.loads(closed_picks_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        return {"error": f"could not load closed picks: {exc}",
                "closed_picks_path": str(closed_picks_path)}

    picks = raw if isinstance(raw, list) else raw.get("picks", raw.get("closed_picks", []))
    if not isinstance(picks, list):
        return {"error": "closed picks store did not yield a list",
                "closed_picks_path": str(closed_picks_path)}

    # Drop resolver placeholders (see _is_placeholder_pick docstring). Track
    # count so the scorecard can report it.
    placeholders_skipped = sum(1 for p in picks if _is_placeholder_pick(p))
    picks = [p for p in picks if not _is_placeholder_pick(p)]

    now = datetime.now(timezone.utc)
    period = timedelta(days=7 * weeks)
    cutoff_current = now - period
    cutoff_prior = now - (period * 2)

    current_picks = []
    prior_picks = []
    for p in picks:
        closed_ts = _parse_ts(p.get("closed_at") or p.get("exit_time") or p.get("resolved_at"))
        if closed_ts is None:
            continue
        if closed_ts > cutoff_current:
            current_picks.append(p)
        elif closed_ts > cutoff_prior:
            prior_picks.append(p)

    current = _compute_bucket(current_picks)
    prior = _compute_bucket(prior_picks)

    # Targets from the TP/SL plan
    targets = {
        "tp_hit_rate_pct": 45.0,
        "sl_hit_rate_pct": 35.0,
        "wr_pct": 50.0,
        "high_conf_wr_pct": 60.0,
        "buy_label_share_pct": 0.0,
        "unknown_strat_pct": 5.0,
    }

    deltas = {
        "tp_hit_rate_pct": _delta(current["tp_hit_rate_pct"], prior["tp_hit_rate_pct"], True),
        "sl_hit_rate_pct": _delta(current["sl_hit_rate_pct"], prior["sl_hit_rate_pct"], False),
        "wr_pct": _delta(current["wr_pct"], prior["wr_pct"], True),
        "high_conf_wr_pct": _delta(current["high_conf_wr_pct"], prior["high_conf_wr_pct"], True),
        "buy_label_share_pct": _delta(current["buy_label_share_pct"], prior["buy_label_share_pct"], False),
        "unknown_strat_pct": _delta(current["unknown_strat_pct"], prior["unknown_strat_pct"], False),
    }

    target_hits = {
        "tp_hit_rate_pct": current["tp_hit_rate_pct"] >= targets["tp_hit_rate_pct"],
        "sl_hit_rate_pct": current["sl_hit_rate_pct"] <= targets["sl_hit_rate_pct"],
        "high_conf_wr_pct": current["high_conf_wr_pct"] >= targets["high_conf_wr_pct"],
        "buy_label_share_pct": current["buy_label_share_pct"] <= 2.0,  # within noise of 0
        "unknown_strat_pct": current["unknown_strat_pct"] <= targets["unknown_strat_pct"],
    }

    return {
        "generated_at": now.isoformat(),
        "window": {
            "weeks": weeks,
            "current_start": cutoff_current.isoformat(),
            "prior_start": cutoff_prior.isoformat(),
        },
        "placeholders_skipped": placeholders_skipped,
        "current": current,
        "prior": prior,
        "deltas": deltas,
        "targets": targets,
        "target_hits": target_hits,
        "pass_count": sum(1 for v in target_hits.values() if v),
        "pass_total": len(target_hits),
    }


def render_markdown(score: dict) -> str:
    if "error" in score:
        return f"# TP/SL KPI Scorecard\n\nERROR: {score['error']}\n"

    c = score["current"]
    p = score["prior"]
    d = score["deltas"]
    t = score["target_hits"]

    def _row(label, cur, pri, delta_key, target_met):
        dstr = d.get(delta_key, {})
        arrow = dstr.get("arrow", "→")
        diff = dstr.get("delta_pp", 0)
        mark = "✅" if target_met else "❌"
        return f"| {label} | {cur} | {pri} | {arrow} {diff:+.2f} pp | {mark} |"

    lines = [
        "# TP/SL KPI Scorecard",
        "",
        f"Generated: {score['generated_at']}",
        f"Window: {score['window']['weeks']}w current vs prior",
        f"Pass: {score['pass_count']}/{score['pass_total']} targets",
        "",
        "| KPI | Current | Prior | Delta | Target |",
        "|---|---|---|---|---|",
        _row("TP hit rate %", f"{c['tp_hit_rate_pct']:.2f}", f"{p['tp_hit_rate_pct']:.2f}", "tp_hit_rate_pct", t.get("tp_hit_rate_pct", False)),
        _row("SL hit rate %", f"{c['sl_hit_rate_pct']:.2f}", f"{p['sl_hit_rate_pct']:.2f}", "sl_hit_rate_pct", t.get("sl_hit_rate_pct", False)),
        _row("Win rate (all) %", f"{c['wr_pct']:.2f}", f"{p['wr_pct']:.2f}", "wr_pct", False),
        _row("Win rate (conf >= 0.8) %", f"{c['high_conf_wr_pct']:.2f} (n={c['high_conf_n']})", f"{p['high_conf_wr_pct']:.2f} (n={p['high_conf_n']})", "high_conf_wr_pct", t.get("high_conf_wr_pct", False)),
        _row("BUY label share %", f"{c['buy_label_share_pct']:.2f}", f"{p['buy_label_share_pct']:.2f}", "buy_label_share_pct", t.get("buy_label_share_pct", False)),
        _row("unknown strategy %", f"{c['unknown_strat_pct']:.2f}", f"{p['unknown_strat_pct']:.2f}", "unknown_strat_pct", t.get("unknown_strat_pct", False)),
        "",
        "## Sample sizes",
        f"- Current window: n={c['n']} ({c['wins']}W / {c['losses']}L / tp={c['tp_hits']} sl={c['sl_hits']} time={c['time_exits']})",
        f"- Prior window:   n={p['n']} ({p['wins']}W / {p['losses']}L / tp={p['tp_hits']} sl={p['sl_hits']} time={p['time_exits']})",
        "",
        "## Targets (from TP/SL improvement plan)",
        "- TP hit rate >= 45% (baseline 25.8%)",
        "- SL hit rate <= 35% (baseline 47.5%)",
        "- WR at conf >= 0.8 >= 60% (baseline 70.69% on n=116)",
        "- BUY label share -> 0% within 24h of filter shipping",
        "- unknown strategy < 5% within 7 days",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--closed", type=Path, default=DEFAULT_CLOSED_PICKS,
                        help="Closed picks JSON source")
    parser.add_argument("--weeks", type=int, default=1,
                        help="Rolling window size in weeks (default 1)")
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md-dir", type=Path, default=DEFAULT_OUT_MD)
    parser.add_argument("--redis", action="store_true",
                        help="Also publish to Redis key claude:tpsl-kpi-scorecard:<YYYY-MM-DD>")
    args = parser.parse_args()

    score = build_scorecard(args.closed, weeks=args.weeks)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(score, indent=2), encoding="utf-8")

    md = render_markdown(score)
    args.out_md_dir.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    md_path = args.out_md_dir / f"{today}-tpsl-kpi-scorecard.md"
    md_path.write_text(md, encoding="utf-8")

    print(f"Wrote {args.out_json}")
    print(f"Wrote {md_path}")
    if "error" not in score:
        print(f"Pass: {score['pass_count']}/{score['pass_total']} targets")

    if args.redis:
        try:
            import redis  # type: ignore
            r = redis.Redis(host="localhost", port=6379)
            r.set(f"claude:tpsl-kpi-scorecard:{today}",
                  json.dumps(score), ex=7 * 86400)
            print(f"Published to redis: claude:tpsl-kpi-scorecard:{today}")
        except ImportError:
            print("redis lib not installed — skipped publish")
        except Exception as exc:
            print(f"Redis publish failed: {exc}")

    return 0 if "error" not in score else 1


if __name__ == "__main__":
    sys.exit(main())
