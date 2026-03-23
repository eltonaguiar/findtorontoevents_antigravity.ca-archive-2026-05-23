#!/usr/bin/env python3
"""
Contrarian Consensus Signal — Liquidity Hunt Fade
===================================================
When 3+ systems agree on a direction, the WIN RATE is only 18% (vs 35%
for solo picks). Consensus in crypto = crowded trade = stop-hunted by
market makers.

This module detects consensus clusters and generates INVERSE signals,
betting that the crowd will be liquidated before price continues.

Standalone runnable:
  python alpha_engine/contrarian_consensus.py
"""

import sys, os, io, json
from datetime import datetime, timezone
from pathlib import Path
from collections import defaultdict

# ── Windows UTF-8 fix ──────────────────────────────────────────────
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# ── Paths ──────────────────────────────────────────────────────────
BASE = Path(__file__).resolve().parent.parent
DATA_DIR = Path(__file__).resolve().parent / "data"
PAYLOAD_PATH = BASE / "audit_trail" / "data" / "dashboard_payload.json"
OUTPUT_PATH = DATA_DIR / "contrarian_picks.json"

# ── Confidence mapping: more agreement = stronger contrarian signal ─
CONFIDENCE_MAP = {
    3: 0.65,
    4: 0.70,
}
# 5+ all map to 0.80
DEFAULT_HIGH_CONFIDENCE = 0.80

# ── VPIN toxic flow threshold ──────────────────────────────────────
VPIN_THRESHOLD = 0.4

# ── ATR multipliers ───────────────────────────────────────────────
TP_ATR_MULT = 1.5   # quick scalp target
SL_ATR_MULT = 2.0   # wider stop (contrarian = more volatile)


def _load_payload():
    """Load dashboard_payload.json."""
    if not PAYLOAD_PATH.exists():
        print(f"[contrarian] WARN: payload not found at {PAYLOAD_PATH}")
        return None
    with open(PAYLOAD_PATH, encoding="utf-8") as f:
        return json.load(f)


def _estimate_atr(pick):
    """Estimate ATR from TP/SL distance if no explicit ATR field.

    Uses the distance between entry and TP/SL as a proxy for ATR.
    Falls back to 2% of entry price if nothing else available.
    """
    entry = pick.get("entry_price") or 0
    tp = pick.get("take_profit") or 0
    sl = pick.get("stop_loss") or 0

    if entry <= 0:
        return 0

    # Use TP/SL distances as ATR proxy
    tp_dist = abs(tp - entry) if tp > 0 else 0
    sl_dist = abs(sl - entry) if sl > 0 else 0

    if tp_dist > 0 and sl_dist > 0:
        return (tp_dist + sl_dist) / 2
    elif tp_dist > 0:
        return tp_dist
    elif sl_dist > 0:
        return sl_dist
    else:
        # Default: 2% of entry price
        return entry * 0.02


def _get_inverse_direction(direction):
    """Flip LONG <-> SHORT."""
    d = (direction or "").upper().strip()
    if d == "LONG":
        return "SHORT"
    elif d == "SHORT":
        return "LONG"
    return None


def _check_vpin(picks):
    """Check if any pick in a consensus group has VPIN data suggesting toxic flow."""
    for p in picks:
        vpin = p.get("vpin") or p.get("_vpin") or 0
        if isinstance(vpin, (int, float)) and vpin > VPIN_THRESHOLD:
            return True, vpin
    return False, 0.0


def run():
    """Main entry point."""
    print("=" * 60)
    print("  CONTRARIAN CONSENSUS — Liquidity Hunt Fade")
    print("=" * 60)

    payload = _load_payload()
    if not payload:
        print("[contrarian] No payload data. Exiting.")
        return

    # ── 1. Load active picks ───────────────────────────────────────
    active_picks = payload.get("picks", {}).get("active", [])
    if not active_picks:
        print("[contrarian] No active picks found.")
        return

    print(f"[contrarian] Loaded {len(active_picks)} active picks")

    # ── 2. Group picks by symbol + direction ───────────────────────
    groups = defaultdict(list)
    for pick in active_picks:
        symbol = (pick.get("symbol") or "").upper()
        direction = (pick.get("direction") or "").upper()
        if symbol and direction in ("LONG", "SHORT"):
            key = f"{symbol}|{direction}"
            groups[key].append(pick)

    print(f"[contrarian] Found {len(groups)} unique symbol+direction groups")

    # ── 3. Find consensus clusters (3+ strategies agree) ──────────
    consensus_groups = {}
    for key, picks in groups.items():
        # Count unique strategies/source_systems
        unique_strategies = set()
        for p in picks:
            strat = p.get("strategy") or p.get("source_system") or ""
            if strat:
                unique_strategies.add(strat)

        if len(unique_strategies) >= 3:
            consensus_groups[key] = {
                "picks": picks,
                "strategy_count": len(unique_strategies),
                "strategies": list(unique_strategies),
            }

    print(f"[contrarian] {len(consensus_groups)} consensus clusters (3+ strategies agree)")

    if not consensus_groups:
        # Save empty output
        _save_output([], consensus_groups)
        print("[contrarian] No consensus clusters found. No contrarian signals.")
        return

    # ── 4. Generate contrarian (inverse) signals ──────────────────
    contrarian_signals = []
    for key, group_data in consensus_groups.items():
        symbol, consensus_dir = key.split("|")
        picks = group_data["picks"]
        n_agree = group_data["strategy_count"]
        strategies = group_data["strategies"]

        inverse_dir = _get_inverse_direction(consensus_dir)
        if not inverse_dir:
            continue

        # Confidence based on agreement count
        confidence = CONFIDENCE_MAP.get(n_agree, DEFAULT_HIGH_CONFIDENCE)

        # VPIN toxic flow filter
        has_vpin, vpin_val = _check_vpin(picks)
        vpin_note = ""
        if has_vpin:
            confidence = min(confidence + 0.05, 0.90)  # boost if toxic flow confirmed
            vpin_note = f" VPIN={vpin_val:.2f} confirms toxic flow."

        # Use average entry price from consensus picks
        valid_entries = [p.get("entry_price", 0) for p in picks if p.get("entry_price", 0) > 0]
        if not valid_entries:
            continue
        entry_price = sum(valid_entries) / len(valid_entries)

        # ATR estimate (average across the group)
        atrs = [_estimate_atr(p) for p in picks]
        atrs = [a for a in atrs if a > 0]
        avg_atr = sum(atrs) / len(atrs) if atrs else entry_price * 0.02

        # TP/SL for the INVERSE direction
        if inverse_dir == "LONG":
            take_profit = round(entry_price + (TP_ATR_MULT * avg_atr), 8)
            stop_loss = round(entry_price - (SL_ATR_MULT * avg_atr), 8)
        else:  # SHORT
            take_profit = round(entry_price - (TP_ATR_MULT * avg_atr), 8)
            stop_loss = round(entry_price + (SL_ATR_MULT * avg_atr), 8)

        # Risk/reward
        tp_dist = abs(take_profit - entry_price)
        sl_dist = abs(stop_loss - entry_price)
        rr_ratio = round(tp_dist / sl_dist, 2) if sl_dist > 0 else 0.75

        reason = (
            f"{n_agree} systems agree {consensus_dir} — historically 18% WR. "
            f"Contrarian fade.{vpin_note}"
        )

        signal = {
            "symbol": symbol,
            "direction": inverse_dir,
            "entry_price": round(entry_price, 8),
            "take_profit": take_profit,
            "stop_loss": stop_loss,
            "confidence": confidence,
            "strategy": "contrarian_liquidity_grab",
            "source_system": "contrarian_consensus",
            "asset_class": picks[0].get("asset_class", "CRYPTO"),
            "reason": reason,
            "rr_ratio": rr_ratio,
            "consensus_count": n_agree,
            "consensus_direction": consensus_dir,
            "consensus_strategies": strategies[:10],  # cap for readability
            "vpin_toxic": has_vpin,
            "vpin_value": round(vpin_val, 4),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        contrarian_signals.append(signal)

    # ── 5. Sort by confidence (strongest contrarian first) ────────
    contrarian_signals.sort(key=lambda x: -x["confidence"])

    # ── 6. Save and print summary ─────────────────────────────────
    _save_output(contrarian_signals, consensus_groups)
    _print_summary(contrarian_signals, consensus_groups)


def _save_output(signals, consensus_groups):
    """Save contrarian picks to JSON."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "consensus_clusters_found": len(consensus_groups),
        "contrarian_signals_generated": len(signals),
        "signals": signals,
    }
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, default=str)
    print(f"[contrarian] Saved {len(signals)} signals to {OUTPUT_PATH}")


def _print_summary(signals, consensus_groups):
    """Print human-readable summary."""
    print()
    print("-" * 60)
    print(f"  SUMMARY: {len(consensus_groups)} consensus groups found")
    print(f"           {len(signals)} contrarian signals generated")
    print("-" * 60)

    for sig in signals:
        vpin_str = f" [VPIN={sig['vpin_value']:.2f}]" if sig["vpin_toxic"] else ""
        print(
            f"  {sig['symbol']:12s} | "
            f"Crowd={sig['consensus_direction']:5s} x{sig['consensus_count']} -> "
            f"FADE {sig['direction']:5s} | "
            f"Conf={sig['confidence']:.2f}{vpin_str} | "
            f"RR={sig['rr_ratio']:.2f}"
        )

    print("-" * 60)
    print()


if __name__ == "__main__":
    run()
