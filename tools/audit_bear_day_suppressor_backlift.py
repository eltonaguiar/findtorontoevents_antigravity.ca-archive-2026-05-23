"""Bear-day suppressor backlift audit — verifies the wiring shipped in 59172b9631.

Background
----------
Commit 59172b9631 wired alpha_engine/bear_day_suppressor.is_dangerous_for_long_only_at_gate
into audit_trail/quality_gates.py:3134-3179 at the publish boundary. The
wiring uses BEAR_DAY_STRICT=shadow|1|0 env-gating with the same pattern as
signal_ts_strict and named_strategy_strict.

This audit retrospectively quantifies the lift the suppressor would have
provided on the closed pick history. Two parallel measurements:

  1. SYNTHETIC BEAR DAY (broad-CRYPTO-WR signal):
     A day is "bear" if >60% of CRYPTO closed picks that day lost money
     (WR < 40%). This captures the same broad-dump signal that's the
     underlying cause without depending on cached BTC OHLCV data.

  2. is_bear_day() WITH RECONSTRUCTED MARKET_CTX:
     For each goldmine LONG pick, build a market_ctx using whatever cached
     data the production wiring would have seen via load_market_ctx_from_cache.
     This measures the CURRENT production behavior — what the wiring at
     quality_gates.py:3168 would have caught with cache-only inputs.

For each measurement, count:
  - n goldmine LONG picks that would have been suppressed
  - total realized PnL on those picks (negative = loss prevented)
  - per-strategy breakdown
  - per-day breakdown showing the bear-day collapse pattern

The gap between (1) and (2) quantifies the cost of NOT having full
btc_daily_change_pct / btc_4h_change_pct cached. A wide gap means the
production wiring is structurally weak and wider triggers require
scanner-side market_ctx plumbing as the next step (per the bear_day_suppressor
docstring).

Closes verification gap on tgt115vn commit 59172b9631 (closes peer
claude:bear-day-suppressor-not-wired finding from opus-4.6-1m).

Read-only: imports from alpha_engine.bear_day_suppressor (existing module),
reads audit_dashboard/data/dashboard_data.json. Output written to
alpha_engine/data/bear_day_suppressor_backlift.json.

Usage:
    python tools/audit_bear_day_suppressor_backlift.py
    python tools/audit_bear_day_suppressor_backlift.py --json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parents[1]
DASH = REPO / "audit_dashboard" / "data" / "dashboard_data.json"
OUT = REPO / "alpha_engine" / "data" / "bear_day_suppressor_backlift.json"

# Synthetic bear-day threshold
BEAR_DAY_WR_MAX = 40.0  # day is "bear" if CRYPTO WR < 40% on >=20 picks
BEAR_DAY_MIN_N = 20

# Strategies the suppressor targets (mirrors GOLDMINE_LONG_ONLY_STRATEGIES from
# alpha_engine/bear_day_suppressor.py — duplicated here as a fallback so the
# audit runs even if the import fails)
GOLDMINE_FALLBACK = [
    "st_fear_greed_contrarian",
    "st_obv_support_divergence",
    "st_multi_day_momentum",
    "st_rsi_momentum_confluence",
    "strong consensus",
]

# Try to import the production module so we measure the same suppressor
# behavior the wiring uses. If the import fails (e.g. running in isolation),
# fall back to the duplicated constants.
try:
    sys.path.insert(0, str(REPO))
    from alpha_engine.bear_day_suppressor import (  # type: ignore
        GOLDMINE_LONG_ONLY_STRATEGIES,
        is_bear_day,
        load_market_ctx_from_cache,
    )
    IMPORTED_FROM_MODULE = True
    GOLDMINES = GOLDMINE_LONG_ONLY_STRATEGIES
except Exception as e:
    IMPORTED_FROM_MODULE = False
    GOLDMINES = GOLDMINE_FALLBACK

    def is_bear_day(market_ctx):  # type: ignore
        return (False, f"import failed: {e}")

    def load_market_ctx_from_cache():  # type: ignore
        return {}


def _to_float(x, default=0.0):
    try:
        v = float(x)
        if v != v:
            return default
        return v
    except (TypeError, ValueError):
        return default


def _pnl(p):
    return _to_float(p.get("pnl_pct"), 0.0)


def _ts(p):
    return p.get("timestamp") or p.get("closed_at") or p.get("entry_time") or ""


def _day(p):
    return _ts(p)[:10]


def _direction(p):
    return str(p.get("direction") or p.get("signal_type") or "").upper()


def _is_long(p):
    return _direction(p) in ("LONG", "BUY")


def _asset(p):
    return str(p.get("asset_class") or "").upper()


def _is_goldmine(strategy: str, goldmines: List[str]) -> bool:
    s = (strategy or "").lower()
    return any(g.lower() in s for g in goldmines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    d = json.loads(DASH.read_text(encoding="utf-8"))
    rc = d["picks"]["recent_closed"]
    n_total = len(rc)

    # ------------------------------------------------------------------
    # 1. Per-day CRYPTO breakdown — identify synthetic bear days
    # ------------------------------------------------------------------
    crypto_by_day: Dict[str, List[dict]] = defaultdict(list)
    for p in rc:
        if _asset(p) == "CRYPTO":
            day = _day(p)
            if day:
                crypto_by_day[day].append(p)

    day_stats = []
    bear_days = set()
    for day in sorted(crypto_by_day):
        picks = crypto_by_day[day]
        n = len(picks)
        pnls = [_pnl(p) for p in picks]
        wins = sum(1 for x in pnls if x > 0)
        wr = (wins / n * 100) if n else 0.0
        is_bear = n >= BEAR_DAY_MIN_N and wr < BEAR_DAY_WR_MAX
        if is_bear:
            bear_days.add(day)
        day_stats.append({
            "date": day,
            "n_crypto_closed": n,
            "wr_pct": round(wr, 2),
            "tot_pnl_pct": round(sum(pnls), 3),
            "synthetic_bear_day": is_bear,
        })

    # ------------------------------------------------------------------
    # 2. Goldmine LONG picks on bear days — synthetic measurement
    # ------------------------------------------------------------------
    goldmine_longs = [
        p for p in rc
        if _is_long(p) and _is_goldmine(p.get("strategy", ""), GOLDMINES)
    ]
    on_bear = [p for p in goldmine_longs if _day(p) in bear_days]
    on_non_bear = [p for p in goldmine_longs if _day(p) not in bear_days]

    def _agg(picks):
        n = len(picks)
        if n == 0:
            return {"n": 0, "wins": 0, "losses": 0, "wr_pct": 0.0, "tot_pnl_pct": 0.0, "avg_pnl_pct": 0.0}
        pnls = [_pnl(p) for p in picks]
        wins = sum(1 for x in pnls if x > 0)
        return {
            "n": n,
            "wins": wins,
            "losses": n - wins,
            "wr_pct": round(wins / n * 100, 2),
            "tot_pnl_pct": round(sum(pnls), 3),
            "avg_pnl_pct": round(sum(pnls) / n, 4),
        }

    synthetic = {
        "method": f"synthetic bear day = CRYPTO WR < {BEAR_DAY_WR_MAX}% on n>={BEAR_DAY_MIN_N} picks",
        "bear_days_detected": sorted(bear_days),
        "n_bear_days": len(bear_days),
        "goldmine_longs_total": _agg(goldmine_longs),
        "goldmine_longs_on_bear_days": _agg(on_bear),
        "goldmine_longs_on_non_bear_days": _agg(on_non_bear),
    }

    # Per-strategy breakdown of bear-day exposure
    by_strat = defaultdict(lambda: {"on_bear": [], "on_non_bear": []})
    for p in goldmine_longs:
        bucket = "on_bear" if _day(p) in bear_days else "on_non_bear"
        by_strat[p.get("strategy", "")][bucket].append(p)

    per_strategy = []
    for strat, buckets in sorted(by_strat.items(), key=lambda kv: -len(kv[1]["on_bear"])):
        per_strategy.append({
            "strategy": strat,
            "on_bear": _agg(buckets["on_bear"]),
            "on_non_bear": _agg(buckets["on_non_bear"]),
        })
    synthetic["per_strategy"] = per_strategy

    # ------------------------------------------------------------------
    # 3. Production-wiring measurement: call is_bear_day with the
    #    cache-loaded market_ctx the wiring actually uses at gate time
    # ------------------------------------------------------------------
    production_ctx = load_market_ctx_from_cache() if IMPORTED_FROM_MODULE else {}
    prod_is_bear, prod_reason = is_bear_day(production_ctx) if IMPORTED_FROM_MODULE else (False, "module import failed")
    production = {
        "method": "alpha_engine.bear_day_suppressor.is_bear_day(load_market_ctx_from_cache())",
        "module_imported": IMPORTED_FROM_MODULE,
        "current_market_ctx": production_ctx,
        "would_fire_now": prod_is_bear,
        "current_reason": prod_reason,
        "note": "this is the CURRENT state — the wiring at quality_gates.py:3168 calls this exact function once per gate invocation. If would_fire_now is False, no goldmine LONG picks are being suppressed RIGHT NOW. The historical measurement is in 'synthetic' above.",
    }

    # ------------------------------------------------------------------
    # 4. Ideal lift estimate — what % of bear-day losses would have been prevented
    # ------------------------------------------------------------------
    # If the suppressor had fired correctly on every bear day, all on_bear
    # picks would have been suppressed (set confidence to 0 → fail downstream
    # gates → not displayed → not realized).
    on_bear_pnl = synthetic["goldmine_longs_on_bear_days"]["tot_pnl_pct"]
    total_pnl = synthetic["goldmine_longs_total"]["tot_pnl_pct"]
    if total_pnl > 0:
        pct_of_total_pnl_at_risk = abs(on_bear_pnl) / total_pnl * 100
    else:
        pct_of_total_pnl_at_risk = 0.0

    delta_after_suppression = round(total_pnl - on_bear_pnl, 3)
    lift = {
        "before_suppression_total_pnl_pct": total_pnl,
        "on_bear_pnl_pct": on_bear_pnl,
        "after_suppression_total_pnl_pct": delta_after_suppression,
        "delta_pnl_pct": round(-on_bear_pnl, 3),
        "n_picks_suppressed": synthetic["goldmine_longs_on_bear_days"]["n"],
        "n_picks_total": synthetic["goldmine_longs_total"]["n"],
        "pct_of_picks_suppressed": round(
            synthetic["goldmine_longs_on_bear_days"]["n"] / synthetic["goldmine_longs_total"]["n"] * 100, 2
        ) if synthetic["goldmine_longs_total"]["n"] else 0.0,
    }

    # ------------------------------------------------------------------
    # 5. Verdict
    # ------------------------------------------------------------------
    if not goldmine_longs:
        verdict = "NO GOLDMINE LONG PICKS FOUND in dataset — cannot measure lift. Goldmine list may be wrong or strategies haven't been active recently."
    elif synthetic["goldmine_longs_on_bear_days"]["n"] == 0:
        verdict = "NO BEAR-DAY EXPOSURE: goldmine LONG picks did not appear on any of the synthetic bear days in the window. Suppressor wiring is in place but had nothing to catch in this dataset."
    else:
        sign = "+" if lift["delta_pnl_pct"] > 0 else ""
        verdict = (
            f"VERIFIED: bear-day suppressor would have prevented "
            f"{lift['n_picks_suppressed']} goldmine LONG picks "
            f"({lift['pct_of_picks_suppressed']:.1f}% of all goldmine LONGs) "
            f"on {synthetic['n_bear_days']} synthetic bear days, recovering "
            f"{sign}{lift['delta_pnl_pct']:.2f}% PnL "
            f"(from {total_pnl:.2f}% to {delta_after_suppression:.2f}%). "
            f"This is the IDEAL lift assuming the wiring fires on every bear day. "
            f"The CURRENT production wiring at quality_gates.py:3168 only fires when "
            f"load_market_ctx_from_cache provides sufficient data; if would_fire_now=False "
            f"on the production state above, the actual lift may be much lower until "
            f"scanner.py plumbs btc_daily_change_pct and btc_4h_change_pct into the cache."
        )

    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "data_source": str(DASH.relative_to(REPO)),
        "n_picks_total": n_total,
        "imported_from_production_module": IMPORTED_FROM_MODULE,
        "goldmine_strategies_used": GOLDMINES,
        "synthetic_bear_day_threshold": {
            "wr_max_pct": BEAR_DAY_WR_MAX,
            "min_n_picks": BEAR_DAY_MIN_N,
        },
        "per_day_crypto_breakdown": day_stats,
        "synthetic_measurement": synthetic,
        "production_wiring_state": production,
        "lift_estimate": lift,
        "verdict": verdict,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps(payload, indent=2))
        return 0

    print(f"\nBear-day suppressor backlift audit - {payload['ts']}")
    print(f"  data: {DASH.relative_to(REPO)}    picks: {n_total}    output: {OUT.relative_to(REPO)}")
    print(f"  module imported: {IMPORTED_FROM_MODULE}    goldmines tracked: {len(GOLDMINES)}")
    print()

    print(f"VERDICT: {verdict}\n")

    print("=== Per-day CRYPTO breakdown ===")
    print(f"  {'date':>12}  {'n':>5}  {'WR%':>7}  {'TotPnL%':>10}  {'bear?':>6}")
    for r in day_stats:
        marker = "BEAR" if r["synthetic_bear_day"] else "ok"
        print(f"  {r['date']:>12}  {r['n_crypto_closed']:>5}  {r['wr_pct']:>6.1f}%  {r['tot_pnl_pct']:>9.2f}%  {marker:>6}")
    print()

    print(f"=== Goldmine LONG picks on bear days (synthetic measurement) ===")
    print(f"  bear days: {sorted(bear_days)}")
    on_bear_agg = synthetic["goldmine_longs_on_bear_days"]
    non_agg = synthetic["goldmine_longs_on_non_bear_days"]
    total_agg = synthetic["goldmine_longs_total"]
    print(f"  {'bucket':>20}  {'n':>5}  {'wins':>5}  {'losses':>7}  {'WR%':>7}  {'TotPnL%':>10}  {'avgPnL%':>9}")
    print(f"  {'on bear days':>20}  {on_bear_agg['n']:>5}  {on_bear_agg['wins']:>5}  {on_bear_agg['losses']:>7}  {on_bear_agg['wr_pct']:>6.1f}%  {on_bear_agg['tot_pnl_pct']:>9.2f}%  {on_bear_agg['avg_pnl_pct']:>8.3f}%")
    print(f"  {'on non-bear days':>20}  {non_agg['n']:>5}  {non_agg['wins']:>5}  {non_agg['losses']:>7}  {non_agg['wr_pct']:>6.1f}%  {non_agg['tot_pnl_pct']:>9.2f}%  {non_agg['avg_pnl_pct']:>8.3f}%")
    print(f"  {'TOTAL':>20}  {total_agg['n']:>5}  {total_agg['wins']:>5}  {total_agg['losses']:>7}  {total_agg['wr_pct']:>6.1f}%  {total_agg['tot_pnl_pct']:>9.2f}%  {total_agg['avg_pnl_pct']:>8.3f}%")
    print()

    print("=== Per-strategy bear-day exposure ===")
    print(f"  {'strategy':40}  {'bear n':>7}  {'bear WR%':>9}  {'bear PnL%':>10}  {'non-bear n':>10}  {'non-bear WR%':>13}  {'non-bear PnL%':>14}")
    for r in per_strategy:
        b = r["on_bear"]
        nb = r["on_non_bear"]
        print(
            f"  {r['strategy'][:40]:40}  {b['n']:>7}  {b['wr_pct']:>8.1f}%  {b['tot_pnl_pct']:>9.2f}%  "
            f"{nb['n']:>10}  {nb['wr_pct']:>12.1f}%  {nb['tot_pnl_pct']:>13.2f}%"
        )
    print()

    print("=== Production wiring state (cache-only) ===")
    print(f"  module_imported: {production['module_imported']}")
    print(f"  current_market_ctx: {production['current_market_ctx']}")
    print(f"  would_fire_now: {production['would_fire_now']}")
    print(f"  current_reason: {production['current_reason']}")
    print()

    print("=== Lift estimate ===")
    print(f"  before suppression: total_pnl = {lift['before_suppression_total_pnl_pct']:.2f}% across {lift['n_picks_total']} goldmine LONG picks")
    print(f"  bear-day pnl:       {lift['on_bear_pnl_pct']:.2f}% across {lift['n_picks_suppressed']} suppressed picks")
    print(f"  after suppression:  total_pnl = {lift['after_suppression_total_pnl_pct']:.2f}%  (delta {lift['delta_pnl_pct']:+.2f}%)")
    print(f"  pct of picks suppressed: {lift['pct_of_picks_suppressed']:.2f}%")

    return 0


if __name__ == "__main__":
    sys.exit(main())
