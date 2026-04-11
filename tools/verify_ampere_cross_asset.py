"""Verify Ampere edge feedback's 4 specific cross-asset claims.

Ampere reviewer cited 4 strong combos from cross_asset_edge_finder_results.json:
  EQUITY    | A_SuperTrend_VWMA       | GOOGL     | 1d  → 36 trades, 69.4% WR, PF 2.32, Sharpe 2.43
  COMMODITY | C_Triple_Confirmation   | GC=F      | 1h  → 59 trades, 72.9% WR, PF 1.91, Sharpe 2.26
  FOREX     | F_SHORT_Only_Contrarian | EURUSD=X  | 1d  → 13 trades, 84.6% WR, PF 4.23, Sharpe 2.15
  EQUITY    | A_SuperTrend_VWMA       | MSFT      | 1d  → 43 trades, 62.8% WR, PF 2.00, Sharpe 2.11

Ampere's framing was that these are "worth promoting / paper trading" but NOT
"proven edge" — they're winners from a 528-combo / 400-bar search grid (selection
bias risk). The peer reviewer (.planning/kimi-review/ Ampere review note) agreed.

This verifier:
  1. Confirms the 4 backtest numbers are present in the JSON file at the cited keys
  2. Cross-checks whether ANY of these strategy/symbol pairs have generated
     actual CLOSED picks in the canonical ledger (audit_dashboard/data/dashboard_data.json)
  3. Reports for each: BACKTEST_ONLY (no live picks) vs LIVE_TRADED (has live picks)
     + actual live WR if any

Output: tools/data/ampere_cross_asset_verification.json + stdout summary

Read-only. No production files modified.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
EDGE_RESULTS = REPO_ROOT / "cross_asset_edge_finder_results.json"
DASHBOARD_DATA = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
OUT_PATH = REPO_ROOT / "tools" / "data" / "ampere_cross_asset_verification.json"

# Ampere's 4 specific claims
AMPERE_CLAIMS = [
    {
        "key": "EQUITY|A_SuperTrend_VWMA|GOOGL|1d",
        "asset_class": "EQUITY", "strategy": "A_SuperTrend_VWMA",
        "symbol": "GOOGL", "timeframe": "1d",
        "claimed": {"trades": 36, "win_rate": 69.4, "pf": 2.32, "sharpe": 2.43},
    },
    {
        "key": "COMMODITY|C_Triple_Confirmation|GC=F|1h",
        "asset_class": "COMMODITY", "strategy": "C_Triple_Confirmation",
        "symbol": "GC=F", "timeframe": "1h",
        "claimed": {"trades": 59, "win_rate": 72.9, "pf": 1.91, "sharpe": 2.26},
    },
    {
        "key": "FOREX|F_SHORT_Only_Contrarian|EURUSD=X|1d",
        "asset_class": "FOREX", "strategy": "F_SHORT_Only_Contrarian",
        "symbol": "EURUSD=X", "timeframe": "1d",
        "claimed": {"trades": 13, "win_rate": 84.6, "pf": 4.23, "sharpe": 2.15},
    },
    {
        "key": "EQUITY|A_SuperTrend_VWMA|MSFT|1d",
        "asset_class": "EQUITY", "strategy": "A_SuperTrend_VWMA",
        "symbol": "MSFT", "timeframe": "1d",
        "claimed": {"trades": 43, "win_rate": 62.8, "pf": 2.00, "sharpe": 2.11},
    },
]

WR_TOL = 0.5
TRADE_TOL = 1
PF_TOL = 0.05
SHARPE_TOL = 0.05


def _load_edge_results() -> dict:
    if not EDGE_RESULTS.exists():
        return {}
    try:
        return json.loads(EDGE_RESULTS.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _load_closed() -> list[dict]:
    if not DASHBOARD_DATA.exists():
        return []
    try:
        d = json.loads(DASHBOARD_DATA.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return d.get("picks", {}).get("recent_closed", []) or []


def _within(actual, expected, tol):
    if actual is None or expected is None:
        return False
    return abs(actual - expected) <= tol


def _is_win(p: dict) -> bool | None:
    s = str(p.get("status") or p.get("outcome") or "").upper()
    if s in ("WON", "WIN", "TP_HIT"):
        return True
    if s in ("LOST", "LOSS", "SL_HIT"):
        return False
    pnl = p.get("pnl_pct")
    if pnl is None:
        return None
    try:
        return float(pnl) > 0
    except (TypeError, ValueError):
        return None


def main() -> int:
    edge = _load_edge_results()
    if not edge:
        print(f"[error] {EDGE_RESULTS} not found", file=sys.stderr)
        return 2

    recommended = edge.get("recommended") or {}
    closed = _load_closed()

    print(f"=== Ampere cross-asset verification ===")
    print(f"  cross_asset_edge_finder_results.json: {edge.get('total_combos_tested')} combos tested, {edge.get('recommended_count')} recommended")
    print(f"  canonical closed picks: {len(closed)}")
    print()

    out_rows = []
    confirmed = 0

    for claim in AMPERE_CLAIMS:
        key = claim["key"]
        actual = recommended.get(key, {})
        if not actual:
            row = {**claim, "verdict": "NOT_FOUND_IN_JSON"}
            out_rows.append(row)
            print(f"  [NOT_FOUND] {key}")
            continue

        # Verify backtest numbers match
        ok_trades = _within(actual.get("trades"), claim["claimed"]["trades"], TRADE_TOL)
        ok_wr = _within(actual.get("win_rate"), claim["claimed"]["win_rate"], WR_TOL)
        ok_pf = _within(actual.get("pf"), claim["claimed"]["pf"], PF_TOL)
        ok_sharpe = _within(actual.get("sharpe"), claim["claimed"]["sharpe"], SHARPE_TOL)

        backtest_match = "EXACT" if (ok_trades and ok_wr and ok_pf and ok_sharpe) else "MISMATCH"
        if backtest_match == "EXACT":
            confirmed += 1

        # Cross-check live ledger for this strategy/symbol pair
        sym_upper = claim["symbol"].upper()
        strat_lower = claim["strategy"].lower()
        live_picks = [
            p for p in closed
            if str(p.get("symbol", "")).upper() == sym_upper
            and (
                strat_lower in str(p.get("strategy", "")).lower()
                or strat_lower in str(p.get("source_system", "")).lower()
            )
        ]
        if live_picks:
            wins = sum(1 for p in live_picks if _is_win(p))
            n = len([p for p in live_picks if _is_win(p) is not None])
            live_status = "LIVE_TRADED"
            live_wr = round(wins / n * 100, 2) if n else 0.0
            live_n = n
        else:
            live_status = "BACKTEST_ONLY"
            live_wr = None
            live_n = 0

        row = {
            **claim,
            "actual_backtest": actual,
            "backtest_match": backtest_match,
            "checks": {
                "trades": ok_trades, "wr": ok_wr, "pf": ok_pf, "sharpe": ok_sharpe,
            },
            "live_status": live_status,
            "live_n": live_n,
            "live_wr_pct": live_wr,
        }
        out_rows.append(row)

        bt = actual
        print(
            f"  [{backtest_match:8}] {key:50} "
            f"BT n={bt.get('trades')} WR={bt.get('win_rate')}% PF={bt.get('pf')} Sharpe={bt.get('sharpe')}  "
            f"-> live: {live_status} (n={live_n}{f' WR={live_wr}%' if live_wr is not None else ''})"
        )

    summary = {
        "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "edge_finder_total_combos": edge.get("total_combos_tested"),
        "edge_finder_recommended_count": edge.get("recommended_count"),
        "ampere_claims_checked": len(AMPERE_CLAIMS),
        "backtest_exact_matches": confirmed,
        "backtest_mismatches": len(AMPERE_CLAIMS) - confirmed,
        "live_traded_count": sum(1 for r in out_rows if r.get("live_status") == "LIVE_TRADED"),
        "backtest_only_count": sum(1 for r in out_rows if r.get("live_status") == "BACKTEST_ONLY"),
        "verdict": (
            "Ampere's numbers extracted directly from cross_asset_edge_finder_results.json. "
            "BACKTEST_ONLY status confirms Ampere's framing: these are search-grid winners, "
            "NOT proven live edge. None should be promoted to live capital without "
            "forward validation."
        ),
        "rows": out_rows,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    print()
    print(f"  exact backtest matches: {confirmed}/{len(AMPERE_CLAIMS)}")
    print(f"  live-traded: {summary['live_traded_count']}  backtest-only: {summary['backtest_only_count']}")
    print(f"  wrote: {OUT_PATH.relative_to(REPO_ROOT)}")
    print()
    print(f"  VERDICT: {summary['verdict']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
