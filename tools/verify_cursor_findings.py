"""Verify Cursor 2026-04-11 performance review claims against the canonical
closed-picks ledger BEFORE acting on any of them.

Cursor's headline numbers (CRYPTO 2,129 / 52.8% / +1,155%) are consistent
with @claude-opus-4.6-hyro 2026-04-11 per-asset-class report and with
tools/audit_named_vs_unknown_wr.py — UNLIKE Kimi v2 which was disproved
in commit c1319eb042. So we treat Cursor as plausible but still verify.

Claims checked:
  C1. Nine "underperforming strategies" with name+WR+trades+PnL+PF stats
  C2. Regime stats (TRENDING_UP 100%, RANGING 10%, TRENDING_DOWN 16.7%)
  C3. Symbol concentration in active book (ETHUSDT 5x, BNBUSDT 4x, etc.)
  C4. Alpha generators (st_fear_greed_contrarian 81.4% etc.)
  C5. Futures bleed (ZN=F catastrophe, connors_rsi2 0% WR)

Output: tools/data/cursor_findings_verification.json
        + stdout summary marking each claim CONFIRMED / CONTRADICTED / NO_DATA

Source of truth: audit_dashboard/data/dashboard_data.json
Bucketing       : strategy field as-stored (no inference — Cursor used names directly)

Usage:
    python tools/verify_cursor_findings.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_DATA = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
OUT_PATH = REPO_ROOT / "tools" / "data" / "cursor_findings_verification.json"


# Cursor's 9 underperformer claims, exact names + expected stats
CURSOR_C1_UNDERPERFORMERS = [
    {"strategy": "claude_gainer_1h",                       "wr": 29.8, "trades": 315, "pnl": -852, "pf": 0.29},
    {"strategy": "st_rsi_momentum_confluence",             "wr": 32.1, "trades": 318, "pnl": -366, "pf": 0.35},
    {"strategy": "Value + Quality",                        "wr": 7.8,  "trades": 51,  "pnl": -251, "pf": 0.15},
    {"strategy": "Consecutive Beats",                      "wr": 20.3, "trades": 59,  "pnl": -137, "pf": 0.43},
    {"strategy": "Earnings Drift",                         "wr": 12.9, "trades": 31,  "pnl": -103, "pf": 0.25},
    {"strategy": "st_bb_squeeze_expansion",                "wr": 31.7, "trades": 104, "pnl": -43,  "pf": 0.33},
    {"strategy": "ML Ranker",                              "wr": 30.4, "trades": 46,  "pnl": -39,  "pf": 0.57},
    {"strategy": "lower_wick_absorption",                  "wr": 34.7, "trades": 98,  "pnl": -16,  "pf": 0.58},
    {"strategy": "crypto_adx_pullback_trendresume_v1",     "wr": 32.6, "trades": 43,  "pnl": -11,  "pf": 0.60},
]

CURSOR_C4_ALPHA_GENERATORS = [
    {"strategy": "st_fear_greed_contrarian",             "wr": 81.4, "trades": 787},
    {"strategy": "ml_enhanced_FETUSDT_1d_B_lightgbm",    "wr": 80.6, "trades": 31},
    {"strategy": "ml_enhanced_BNBUSDT_15m_B_lightgbm",   "wr": 85.0, "trades": 20},
    {"strategy": "st_obv_support_divergence",            "wr": 61.5, "trades": 327},
    {"strategy": "drawdown_recovery_rsi_eth",            "wr": 65.2, "trades": 69},
    {"strategy": "crypto_keltner_compression_expansion_v1", "wr": 57.9, "trades": 95},
    {"strategy": "crypto_rsi_whaleconfirmed_v1",         "wr": 57.6, "trades": 144},
]

# Tolerance for matching Cursor's stats. Allow ±2pp WR, ±10% trades, ±20% PnL.
WR_TOL = 2.0
TRADE_REL_TOL = 0.10
PNL_REL_TOL = 0.20


def _load() -> tuple[list[dict], list[dict]]:
    """Return (closed_picks, active_picks)."""
    if not DASHBOARD_DATA.exists():
        return [], []
    try:
        data = json.loads(DASHBOARD_DATA.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"[error] failed to read dashboard_data.json: {e}", file=sys.stderr)
        return [], []
    closed = []
    active = []
    if isinstance(data, dict):
        picks = data.get("picks") if isinstance(data.get("picks"), dict) else {}
        for k in ("closed", "recent_closed", "all_closed"):
            v = picks.get(k) if isinstance(picks, dict) else None
            if isinstance(v, list):
                closed = v
                break
        for k in ("active", "open"):
            v = picks.get(k) if isinstance(picks, dict) else None
            if isinstance(v, list):
                active = v
                break
    return closed, active


def _pnl(p: dict) -> float | None:
    for k in ("pnl_pct", "pnl_percent", "pnl", "return_pct"):
        v = p.get(k)
        if v is None:
            continue
        try:
            return float(v)
        except (TypeError, ValueError):
            continue
    return None


def _is_win(p: dict) -> bool | None:
    for k in ("status", "outcome", "result"):
        v = str(p.get(k) or "").upper()
        if v in ("WON", "WIN", "TP_HIT"):
            return True
        if v in ("LOST", "LOSS", "SL_HIT"):
            return False
    pnl = _pnl(p)
    if pnl is None:
        return None
    return pnl > 0


def _strategy(p: dict) -> str:
    return str(p.get("strategy") or "")


def _symbol(p: dict) -> str:
    return str(p.get("symbol") or "").upper()


def _direction(p: dict) -> str:
    return str(p.get("direction") or p.get("dir") or "").upper()


def _regime(p: dict) -> str:
    return str(p.get("regime_at_entry") or p.get("regime") or p.get("market_regime") or "").upper()


def _profit_factor(pnls: list[float]) -> float:
    gw = sum(p for p in pnls if p > 0)
    gl = abs(sum(p for p in pnls if p < 0))
    if gl == 0:
        return 99.9 if gw > 0 else 0.0
    return gw / gl


def _strategy_stats(closed: list[dict], strat_name: str) -> dict | None:
    pnls = []
    wins = 0
    for p in closed:
        if _strategy(p) != strat_name:
            continue
        win = _is_win(p)
        pnl = _pnl(p)
        if win is None or pnl is None:
            continue
        pnls.append(pnl)
        if win:
            wins += 1
    if not pnls:
        return None
    return {
        "trades": len(pnls),
        "win_rate": round(wins / len(pnls) * 100, 2),
        "total_pnl": round(sum(pnls), 2),
        "profit_factor": round(_profit_factor(pnls), 3),
    }


def _within(actual, expected, tol_abs=None, rel_tol=None):
    if actual is None or expected is None:
        return False
    if tol_abs is not None:
        return abs(actual - expected) <= tol_abs
    if rel_tol is not None:
        if expected == 0:
            return abs(actual) <= 1.0
        return abs(actual - expected) / abs(expected) <= rel_tol
    return False


def verify_c1_underperformers(closed: list[dict]) -> dict:
    rows = []
    confirmed = 0
    contradicted = 0
    no_data = 0
    for claim in CURSOR_C1_UNDERPERFORMERS:
        actual = _strategy_stats(closed, claim["strategy"])
        if actual is None:
            rows.append({**claim, "verdict": "NO_DATA"})
            no_data += 1
            continue
        wr_ok = _within(actual["win_rate"], claim["wr"], tol_abs=WR_TOL)
        trades_ok = _within(actual["trades"], claim["trades"], rel_tol=TRADE_REL_TOL)
        pnl_ok = _within(actual["total_pnl"], claim["pnl"], rel_tol=PNL_REL_TOL)
        pf_ok = _within(actual["profit_factor"], claim["pf"], tol_abs=0.15)
        verdict = "CONFIRMED" if (wr_ok and trades_ok and pnl_ok and pf_ok) else (
            "PARTIAL" if (wr_ok and trades_ok) else "CONTRADICTED")
        if verdict == "CONFIRMED":
            confirmed += 1
        elif verdict == "CONTRADICTED":
            contradicted += 1
        rows.append({
            "strategy": claim["strategy"],
            "claim": claim,
            "actual": actual,
            "verdict": verdict,
            "checks": {"wr": wr_ok, "trades": trades_ok, "pnl": pnl_ok, "pf": pf_ok},
        })
    return {
        "summary": f"{confirmed}/{len(CURSOR_C1_UNDERPERFORMERS)} confirmed, "
                   f"{contradicted} contradicted, {no_data} no_data",
        "rows": rows,
    }


def verify_c2_regime(closed: list[dict]) -> dict:
    by_regime: dict[str, dict] = defaultdict(lambda: {"wins": 0, "losses": 0})
    for p in closed:
        r = _regime(p)
        if not r:
            continue
        win = _is_win(p)
        if win is None:
            continue
        by_regime[r]["wins" if win else "losses"] += 1
    rows = []
    for regime, d in sorted(by_regime.items(), key=lambda kv: -(kv[1]["wins"] + kv[1]["losses"])):
        n = d["wins"] + d["losses"]
        wr = round(d["wins"] / n * 100, 2) if n else 0.0
        rows.append({"regime": regime, "trades": n, "wr": wr})
    return {
        "rows": rows,
        "cursor_claim": {"TRENDING_UP": "100% n=2", "RANGING": "10% n=10", "TRENDING_DOWN": "16.7% n=18"},
        "note": "Cursor's regime sample sizes are tiny (2/10/18). Will note in verdict.",
    }


def verify_c3_symbol_concentration(active: list[dict]) -> dict:
    long_by_sym = Counter()
    short_by_sym = Counter()
    for p in active:
        s = _symbol(p)
        d = _direction(p)
        if "LONG" in d or "BUY" in d:
            long_by_sym[s] += 1
        elif "SHORT" in d or "SELL" in d:
            short_by_sym[s] += 1
    duplicate_long_symbols = sorted(
        [(s, n) for s, n in long_by_sym.items() if n >= 2],
        key=lambda kv: -kv[1])
    conflicts = sorted(set(long_by_sym) & set(short_by_sym))
    return {
        "total_active": len(active),
        "duplicate_long_symbols": duplicate_long_symbols[:20],
        "long_short_conflicts": conflicts,
        "duplicate_long_groups_count": len(duplicate_long_symbols),
        "cursor_claim": {
            "ETHUSDT_longs": 5, "BNBUSDT_longs": 4, "SOLUSDT_longs": 4,
            "APEUSDT": "LONG+SHORT conflict",
            "duplicate_groups": 24,
        },
    }


def verify_c4_alpha_generators(closed: list[dict]) -> dict:
    rows = []
    confirmed = 0
    for claim in CURSOR_C4_ALPHA_GENERATORS:
        actual = _strategy_stats(closed, claim["strategy"])
        if actual is None:
            rows.append({**claim, "verdict": "NO_DATA"})
            continue
        wr_ok = _within(actual["win_rate"], claim["wr"], tol_abs=WR_TOL)
        trades_ok = _within(actual["trades"], claim["trades"], rel_tol=TRADE_REL_TOL)
        verdict = "CONFIRMED" if (wr_ok and trades_ok) else "PARTIAL"
        if verdict == "CONFIRMED":
            confirmed += 1
        rows.append({"strategy": claim["strategy"], "claim": claim, "actual": actual, "verdict": verdict})
    return {"summary": f"{confirmed}/{len(CURSOR_C4_ALPHA_GENERATORS)} confirmed", "rows": rows}


def verify_c5_futures(closed: list[dict]) -> dict:
    futures = [p for p in closed if "FUTURES" in str(p.get("asset_class") or p.get("asset") or "").upper()]
    by_strategy = defaultdict(lambda: {"wins": 0, "losses": 0, "pnls": []})
    by_symbol = defaultdict(lambda: {"wins": 0, "losses": 0, "pnls": []})
    for p in futures:
        win = _is_win(p)
        pnl = _pnl(p)
        if win is None or pnl is None:
            continue
        s = _strategy(p)
        sym = _symbol(p)
        d = "wins" if win else "losses"
        by_strategy[s][d] += 1
        by_strategy[s]["pnls"].append(pnl)
        by_symbol[sym][d] += 1
        by_symbol[sym]["pnls"].append(pnl)
    def _summarize(d):
        out = []
        for k, v in d.items():
            n = v["wins"] + v["losses"]
            if n == 0:
                continue
            out.append({
                "name": k, "trades": n,
                "wr": round(v["wins"] / n * 100, 2),
                "total_pnl": round(sum(v["pnls"]), 2),
                "worst_pnl": round(min(v["pnls"]), 2),
            })
        return sorted(out, key=lambda r: r["total_pnl"])
    return {
        "futures_total": sum((v["wins"] + v["losses"]) for v in by_strategy.values()),
        "by_strategy": _summarize(by_strategy),
        "by_symbol": _summarize(by_symbol),
        "cursor_claim": "ZN=F 6 trades all losses inc -87.89%; connors_rsi2 0/5 on futures",
    }


def main() -> int:
    closed, active = _load()
    if not closed:
        print("[error] no closed picks loaded", file=sys.stderr)
        return 2

    out = {
        "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ledger_total_closed": len(closed),
        "ledger_total_active": len(active),
        "C1_underperformers": verify_c1_underperformers(closed),
        "C2_regime": verify_c2_regime(closed),
        "C3_symbol_concentration": verify_c3_symbol_concentration(active),
        "C4_alpha_generators": verify_c4_alpha_generators(closed),
        "C5_futures": verify_c5_futures(closed),
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")

    # Stdout summary
    print(f"=== Cursor 2026-04-11 findings verification ===")
    print(f"  ledger: {len(closed)} closed, {len(active)} active")
    print()
    print("C1 — 9 underperformers:", out["C1_underperformers"]["summary"])
    for r in out["C1_underperformers"]["rows"]:
        verdict = r["verdict"]
        if verdict == "NO_DATA":
            print(f"  [NO_DATA]    {r['strategy']:45} (claim: WR {r['wr']}% n={r['trades']})")
        else:
            actual = r["actual"]
            print(f"  [{verdict:12}] {r['strategy']:45} actual WR {actual['win_rate']}% n={actual['trades']} pnl={actual['total_pnl']}  (claim WR {r['claim']['wr']}% n={r['claim']['trades']})")
    print()
    print("C2 — regime stats:")
    for row in out["C2_regime"]["rows"][:8]:
        print(f"  {row['regime']:20} n={row['trades']:>4}  WR {row['wr']}%")
    print()
    print("C3 — symbol concentration:")
    print(f"  total active: {out['C3_symbol_concentration']['total_active']}")
    print(f"  duplicate LONG groups: {out['C3_symbol_concentration']['duplicate_long_groups_count']}")
    for sym, n in out["C3_symbol_concentration"]["duplicate_long_symbols"][:10]:
        print(f"    {sym}: {n} concurrent longs")
    if out["C3_symbol_concentration"]["long_short_conflicts"]:
        print(f"  LONG/SHORT conflicts: {out['C3_symbol_concentration']['long_short_conflicts']}")
    print()
    print("C4 — alpha generators:", out["C4_alpha_generators"]["summary"])
    for r in out["C4_alpha_generators"]["rows"]:
        if r["verdict"] == "NO_DATA":
            print(f"  [NO_DATA]    {r['strategy']:45} (claim: WR {r['wr']}% n={r['trades']})")
        else:
            actual = r["actual"]
            print(f"  [{r['verdict']:12}] {r['strategy']:45} actual WR {actual['win_rate']}% n={actual['trades']}  (claim WR {r['claim']['wr']}% n={r['claim']['trades']})")
    print()
    print("C5 — futures:")
    print(f"  futures_total trades: {out['C5_futures']['futures_total']}")
    for s in out["C5_futures"]["by_strategy"][:6]:
        print(f"  strategy: {s['name']:35} n={s['trades']} WR {s['wr']}% total_pnl {s['total_pnl']} worst {s['worst_pnl']}")
    for s in out["C5_futures"]["by_symbol"][:6]:
        print(f"  symbol  : {s['name']:35} n={s['trades']} WR {s['wr']}% total_pnl {s['total_pnl']} worst {s['worst_pnl']}")
    print()
    print(f"  wrote: {OUT_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
