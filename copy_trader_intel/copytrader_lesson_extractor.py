"""
copytrader_lesson_extractor.py

Extracts strategy lessons from copy trader consensus picks.

What it does:
  1. Reads active_picks.json — finds consensus groups (same symbol+direction,
     agreed by ≥2 UNIQUE traders).
  2. Enriches each group with trader profile data from learned_strategies.json.
  3. Reverse-engineers strategy parameters: TP/SL ratios, sessions, hold times.
  4. Generates lightweight mutations: ±25% TP/SL, alternate sessions, leverage.
  5. Scores each mutation with a proxy: consensus_strength × avg_forward_wr × pnl_sign.
  6. Saves copytrader_lessons.json and strategy_mutations.json.

Run directly:
    python copy_trader_intel/copytrader_lesson_extractor.py
"""

from __future__ import annotations
import json
import math
import os
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

# ─── Paths ───────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(__file__)
DATA_DIR = os.path.join(BASE_DIR, "data")
ACTIVE_PICKS_PATH = os.path.join(DATA_DIR, "active_picks.json")
LEARNED_STRATS_PATH = os.path.join(DATA_DIR, "learned_strategies.json")
LESSONS_OUT = os.path.join(DATA_DIR, "copytrader_lessons.json")
MUTATIONS_OUT = os.path.join(DATA_DIR, "strategy_mutations.json")

MIN_CONSENSUS_TRADERS = 2   # minimum unique traders to count as consensus
MUTATION_OFFSETS = [-0.25, -0.10, 0.10, 0.25]  # TP/SL ±10% and ±25%


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _safe_avg(values: list[float]) -> float | None:
    clean = [v for v in values if v is not None and not math.isnan(v)]
    return sum(clean) / len(clean) if clean else None


def _rr_ratio(entry: float, tp: float, sl: float, direction: str) -> float | None:
    """Risk:Reward ratio. Returns reward/risk (higher = better)."""
    if not entry or not tp or not sl:
        return None
    if direction == "LONG":
        reward = abs(tp - entry)
        risk = abs(entry - sl)
    else:
        reward = abs(entry - tp)
        risk = abs(sl - entry)
    return round(reward / risk, 3) if risk > 0 else None


def _pnl_sign(avg_pnl: float | None) -> int:
    if avg_pnl is None:
        return 0
    return 1 if avg_pnl > 500 else (-1 if avg_pnl < -500 else 0)


def _mutation_score(
    consensus_count: int,
    avg_forward_wr: float,
    pnl_sign: int,
    rr: float | None,
) -> float:
    """
    Lightweight proxy score for a mutation:
      base = consensus_count × forward_wr
      pnl multiplier: +20% if currently winning, -15% if losing
      rr bonus: +10% for each unit of R:R above 1.5
    """
    rr = rr or 1.0
    base = consensus_count * avg_forward_wr
    pnl_mult = 1.20 if pnl_sign > 0 else (0.85 if pnl_sign < 0 else 1.0)
    rr_bonus = max(0.0, (rr - 1.5) * 0.10)
    return round(base * pnl_mult * (1 + rr_bonus), 3)


# ─── Load data ────────────────────────────────────────────────────────────────

def load_active_picks() -> list[dict]:
    with open(ACTIVE_PICKS_PATH) as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    # Handle {picks: {active: [...]}} variant
    return data.get("picks", {}).get("active", [])


def load_learned_strategies() -> dict[str, dict]:
    """Returns trader_label → coin_strategies dict."""
    if not os.path.exists(LEARNED_STRATS_PATH):
        return {}
    with open(LEARNED_STRATS_PATH) as f:
        data = json.load(f)
    strategies_list = data.get("strategies", [])
    return {s["trader_label"]: s for s in strategies_list if "trader_label" in s}


# ─── Consensus Detection ──────────────────────────────────────────────────────

def find_consensus_groups(picks: list[dict]) -> list[dict]:
    """
    Groups picks by (symbol, direction) and returns groups with ≥2 unique traders,
    sorted by unique trader count descending.
    """
    groups: dict[str, list[dict]] = defaultdict(list)
    for p in picks:
        key = f"{p['symbol']}_{p['direction']}"
        groups[key].append(p)

    result = []
    for key, group in groups.items():
        unique_traders = list({p["strategy"]: p for p in group}.values())
        if len(unique_traders) < MIN_CONSENSUS_TRADERS:
            continue

        symbol, direction = key.rsplit("_", 1)
        avg_pnl = _safe_avg([p.get("unrealized_pnl") for p in group])
        avg_fwr = _safe_avg([p.get("forward_wr") for p in group if p.get("forward_wr") is not None])
        avg_conf = _safe_avg([p.get("confidence") for p in group if p.get("confidence") is not None])
        avg_entry = _safe_avg([p.get("entry_price") for p in group if p.get("entry_price")])
        avg_tp = _safe_avg([p.get("take_profit") for p in group if p.get("take_profit")])
        avg_sl = _safe_avg([p.get("stop_loss") for p in group if p.get("stop_loss")])
        avg_elite = _safe_avg([p.get("elite_score") for p in group if p.get("elite_score")])

        # Time since earliest entry
        entry_dates = [p.get("detected_at") or p.get("timestamp") for p in group if p.get("detected_at") or p.get("timestamp")]
        earliest_entry = min(entry_dates) if entry_dates else None

        result.append({
            "symbol": symbol,
            "direction": direction,
            "unique_trader_count": len(unique_traders),
            "total_picks": len(group),
            "traders": [p["strategy"] for p in unique_traders],
            "avg_unrealized_pnl": round(avg_pnl, 2) if avg_pnl is not None else None,
            "avg_forward_wr": round(avg_fwr, 4) if avg_fwr is not None else None,
            "avg_confidence": round(avg_conf, 4) if avg_conf is not None else None,
            "avg_entry_price": round(avg_entry, 6) if avg_entry is not None else None,
            "avg_take_profit": round(avg_tp, 6) if avg_tp is not None else None,
            "avg_stop_loss": round(avg_sl, 6) if avg_sl is not None else None,
            "avg_elite_score": round(avg_elite, 1) if avg_elite is not None else None,
            "earliest_entry": earliest_entry,
            "rr_ratio": _rr_ratio(avg_entry, avg_tp, avg_sl, direction),
            "pnl_sign": _pnl_sign(avg_pnl),
        })

    result.sort(key=lambda g: (g["unique_trader_count"], abs(g["avg_unrealized_pnl"] or 0)), reverse=True)
    return result


# ─── Strategy Lesson Extraction ───────────────────────────────────────────────

def extract_lesson(group: dict, trader_profiles: dict[str, dict]) -> dict:
    """
    Converts a consensus group into an actionable strategy lesson by enriching
    with per-trader coin_strategy data from learned_strategies.json.
    """
    symbol_base = group["symbol"].replace("USDT", "").replace("PERP", "").upper()
    direction = group["direction"]

    # Collect per-trader coin strategy data for this symbol
    tp_pcts, sl_pcts, hold_hours, sessions, leverages = [], [], [], [], []
    trader_stats_summary = []

    for trader_label_full in group["traders"]:
        # Normalize: "copy_hl_whale_24.5M" → "whale_24.5M", "clone_hl_copy_whale_433roi" → "whale_433roi"
        label = trader_label_full.replace("copy_hl_", "").replace("clone_hl_copy_", "")
        profile = trader_profiles.get(label)
        if not profile:
            continue

        coin_strat = profile.get("coin_strategies", {}).get(symbol_base)
        if not coin_strat:
            continue

        if coin_strat.get("median_tp_pct"):
            tp_pcts.append(coin_strat["median_tp_pct"])
        if coin_strat.get("median_sl_pct"):
            sl_pcts.append(coin_strat["median_sl_pct"])
        if coin_strat.get("median_hold_hours"):
            hold_hours.append(coin_strat["median_hold_hours"])
        if coin_strat.get("best_session"):
            sessions.append(coin_strat["best_session"])

        ts = profile.get("trader_stats", {})
        trader_stats_summary.append({
            "trader": label,
            "win_rate": ts.get("win_rate"),
            "pnl": ts.get("pnl"),
            "edge_score": ts.get("edge_score"),
        })

    consensus_tp = _safe_avg(tp_pcts)
    consensus_sl = _safe_avg(sl_pcts)
    consensus_hold = _safe_avg(hold_hours)
    session_vote = max(set(sessions), key=sessions.count) if sessions else "ANY"

    return {
        "symbol": group["symbol"],
        "direction": direction,
        "consensus_strength": group["unique_trader_count"],
        "lesson_source": "consensus_copy_trader",
        "entry_signal": "multi_trader_agreement",
        "entry_confidence_min": group.get("avg_confidence") or 0.80,
        "tp_pct": round(consensus_tp, 3) if consensus_tp else None,
        "sl_pct": round(consensus_sl, 3) if consensus_sl else None,
        "tp_fallback_pct": 3.0 if direction == "LONG" else 3.0,
        "sl_fallback_pct": 1.5,
        "expected_hold_hours": round(consensus_hold, 1) if consensus_hold else None,
        "preferred_session": session_vote,
        "avg_forward_wr": group.get("avg_forward_wr"),
        "avg_unrealized_pnl": group.get("avg_unrealized_pnl"),
        "rr_ratio": group.get("rr_ratio"),
        "pnl_sign": group.get("pnl_sign"),
        "traders": group["traders"],
        "trader_profiles": trader_stats_summary if trader_stats_summary else None,
        "lesson_score": _mutation_score(
            group["unique_trader_count"],
            group.get("avg_forward_wr") or 0.65,
            group.get("pnl_sign", 0),
            group.get("rr_ratio"),
        ),
    }


# ─── Mutation Engine ──────────────────────────────────────────────────────────

def generate_mutations(lesson: dict) -> list[dict]:
    """
    Creates parameter mutations from a base lesson.
    Varies TP/SL ratios and scores each variant.
    """
    base_tp = lesson.get("tp_pct") or lesson["tp_fallback_pct"]
    base_sl = lesson.get("sl_pct") or lesson["sl_fallback_pct"]
    fwr = lesson.get("avg_forward_wr") or 0.65
    pnl_sign = lesson.get("pnl_sign", 0)
    consensus = lesson.get("consensus_strength", 1)

    mutations = []

    # Base mutation (no change)
    mutations.append({
        "mutation_id": f"{lesson['symbol']}_{lesson['direction']}_base",
        "symbol": lesson["symbol"],
        "direction": lesson["direction"],
        "tp_pct": round(base_tp, 3),
        "sl_pct": round(base_sl, 3),
        "rr_ratio": round(base_tp / base_sl, 3) if base_sl else None,
        "session": lesson.get("preferred_session", "ANY"),
        "mutation_type": "base",
        "score": _mutation_score(consensus, fwr, pnl_sign, base_tp / base_sl if base_sl else 1.0),
    })

    # TP variations (tighter and wider)
    for offset in MUTATION_OFFSETS:
        new_tp = round(base_tp * (1 + offset), 3)
        rr = round(new_tp / base_sl, 3) if base_sl else None
        mutations.append({
            "mutation_id": f"{lesson['symbol']}_{lesson['direction']}_tp_{int(offset*100):+d}pct",
            "symbol": lesson["symbol"],
            "direction": lesson["direction"],
            "tp_pct": new_tp,
            "sl_pct": round(base_sl, 3),
            "rr_ratio": rr,
            "session": lesson.get("preferred_session", "ANY"),
            "mutation_type": f"tp_{'wider' if offset > 0 else 'tighter'}",
            "score": _mutation_score(consensus, fwr, pnl_sign, rr or 1.0),
        })

    # SL variations (tighter and wider)
    for offset in MUTATION_OFFSETS:
        new_sl = round(base_sl * (1 + offset), 3)
        rr = round(base_tp / new_sl, 3) if new_sl > 0 else None
        mutations.append({
            "mutation_id": f"{lesson['symbol']}_{lesson['direction']}_sl_{int(offset*100):+d}pct",
            "symbol": lesson["symbol"],
            "direction": lesson["direction"],
            "tp_pct": round(base_tp, 3),
            "sl_pct": new_sl,
            "rr_ratio": rr,
            "session": lesson.get("preferred_session", "ANY"),
            "mutation_type": f"sl_{'wider' if offset > 0 else 'tighter'}",
            "score": _mutation_score(consensus, fwr, pnl_sign, rr or 1.0),
        })

    # Sort by score descending
    mutations.sort(key=lambda m: m["score"], reverse=True)
    return mutations


# ─── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    print("=== Copy Trader Lesson Extractor ===")
    print(f"Reading active picks from: {ACTIVE_PICKS_PATH}")

    picks = load_active_picks()
    print(f"Loaded {len(picks)} active picks")

    trader_profiles = load_learned_strategies()
    print(f"Loaded {len(trader_profiles)} trader profiles from learned strategies")

    # Find consensus groups
    consensus_groups = find_consensus_groups(picks)
    print(f"\nFound {len(consensus_groups)} consensus groups (≥{MIN_CONSENSUS_TRADERS} unique traders):")
    for g in consensus_groups[:10]:
        pnl_str = f"${g['avg_unrealized_pnl']:+,.0f}" if g["avg_unrealized_pnl"] is not None else "N/A"
        print(f"  {g['symbol']} {g['direction']}: {g['unique_trader_count']} traders, "
              f"avg PnL={pnl_str}, RR={g['rr_ratio']}")

    # Extract lessons
    lessons = [extract_lesson(g, trader_profiles) for g in consensus_groups]
    lessons.sort(key=lambda l: l["lesson_score"], reverse=True)

    print(f"\nTop 5 lessons by score:")
    for l in lessons[:5]:
        print(f"  {l['symbol']} {l['direction']} — score={l['lesson_score']:.2f}, "
              f"traders={l['consensus_strength']}, "
              f"tp={l['tp_pct'] or l['tp_fallback_pct']}%, "
              f"fwd_wr={l['avg_forward_wr']}")

    # Generate mutations for top 10 lessons
    all_mutations: list[dict] = []
    for lesson in lessons[:10]:
        muts = generate_mutations(lesson)
        all_mutations.extend(muts)

    all_mutations.sort(key=lambda m: m["score"], reverse=True)

    print(f"\nTop 5 mutations by score:")
    for m in all_mutations[:5]:
        print(f"  {m['mutation_id']}: score={m['score']:.2f}, "
              f"tp={m['tp_pct']}%, sl={m['sl_pct']}%, rr={m['rr_ratio']}")

    # Save lessons
    os.makedirs(DATA_DIR, exist_ok=True)
    lessons_output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_consensus_groups": len(consensus_groups),
        "total_lessons": len(lessons),
        "min_consensus_traders": MIN_CONSENSUS_TRADERS,
        "lessons": lessons,
    }
    with open(LESSONS_OUT, "w") as f:
        json.dump(lessons_output, f, indent=2, default=str)
    print(f"\nSaved {len(lessons)} lessons → {LESSONS_OUT}")

    # Save mutations
    mutations_output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_mutations": len(all_mutations),
        "lessons_mutated": min(10, len(lessons)),
        "mutations_per_lesson": 1 + len(MUTATION_OFFSETS) * 2,
        "mutations": all_mutations,
    }
    with open(MUTATIONS_OUT, "w") as f:
        json.dump(mutations_output, f, indent=2, default=str)
    print(f"Saved {len(all_mutations)} mutations → {MUTATIONS_OUT}")

    # Summary report
    print("\n=== Summary ===")
    profitable = [l for l in lessons if (l.get("avg_unrealized_pnl") or 0) > 0]
    losing = [l for l in lessons if (l.get("avg_unrealized_pnl") or 0) < -1000]

    print(f"Currently profitable consensus picks: {len(profitable)}/{len(lessons)}")
    print(f"Currently losing consensus picks: {len(losing)}/{len(lessons)}")

    if profitable:
        print("\nTop profitable lessons:")
        for l in sorted(profitable, key=lambda x: x["avg_unrealized_pnl"], reverse=True)[:5]:
            print(f"  {l['symbol']} {l['direction']}: avg PnL=${l['avg_unrealized_pnl']:+,.0f}")

    if losing:
        print("\nBiggest losing lessons (avoid these):")
        for l in sorted(losing, key=lambda x: x["avg_unrealized_pnl"])[:3]:
            print(f"  {l['symbol']} {l['direction']}: avg PnL=${l['avg_unrealized_pnl']:+,.0f}")


if __name__ == "__main__":
    main()
