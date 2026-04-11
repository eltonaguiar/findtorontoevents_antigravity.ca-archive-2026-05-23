"""Stale-PROMOTE audit — inverse of audit_stale_bans_pass2.

PROVEN_WINNERS in alpha_engine/smart_picks_engine.py contains hardcoded
strategy WR claims (e.g. "ml_enhanced_FETUSDT_1d_B_lightgbm: boost 15, wr 93.8").
Each entry inflates the strategy's score by `boost` points. If a strategy
has DECAYED from its claimed WR, the boost is now over-amplifying a dead
or weakened strategy.

This is the exact mirror of audit_stale_bans_pass2.py: same canonical-
ledger methodology, opposite direction (catch over-promoted instead of
over-killed).

Flagging criteria (a strategy is flagged STALE_PROMOTE if):
  - canonical ledger has >= 10 trades for the strategy in last 30 days
  - actual recent WR is more than 15pp below the claimed WR
  - OR last 7d WR < 50% AND >= 5 recent trades

Output: tools/data/proven_winners_staleness_audit.json
        + stdout summary

Read-only. No production files modified. Recommended actions printed for
each flagged entry but not auto-applied.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_DATA = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
OUT_PATH = REPO_ROOT / "tools" / "data" / "proven_winners_staleness_audit.json"

sys.path.insert(0, str(REPO_ROOT))


def _load_picks() -> list[dict]:
    if not DASHBOARD_DATA.exists():
        return []
    try:
        d = json.loads(DASHBOARD_DATA.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return d.get("picks", {}).get("recent_closed", []) or []


def _load_proven_winners() -> dict:
    try:
        from alpha_engine.smart_picks_engine import PROVEN_WINNERS
        return dict(PROVEN_WINNERS)
    except ImportError as e:
        print(f"[error] couldn't import PROVEN_WINNERS: {e}", file=sys.stderr)
        return {}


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


def _pnl(p: dict) -> float | None:
    v = p.get("pnl_pct")
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _ts(p: dict) -> datetime | None:
    for k in ("closed_at", "exit_time", "close_time", "resolved_at", "timestamp", "ts"):
        v = p.get(k)
        if not v:
            continue
        try:
            if isinstance(v, str):
                s = v.replace("Z", "+00:00")
                dt = datetime.fromisoformat(s)
                return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
            return datetime.fromtimestamp(float(v), tz=timezone.utc)
        except (TypeError, ValueError):
            continue
    return None


def _stats(picks: list[dict], days: int, now: datetime) -> dict:
    cutoff = now - timedelta(days=days)
    rows = []
    for p in picks:
        t = _ts(p)
        if t is None or t < cutoff:
            continue
        w = _is_win(p)
        pn = _pnl(p)
        if w is None or pn is None:
            continue
        rows.append((w, pn))
    if not rows:
        return {"n": 0, "wins": 0, "wr": 0.0, "total_pnl": 0.0}
    n = len(rows)
    wins = sum(1 for w, _ in rows if w)
    return {
        "n": n,
        "wins": wins,
        "wr": round(wins / n * 100, 2),
        "total_pnl": round(sum(pn for _, pn in rows), 2),
    }


def main() -> int:
    picks = _load_picks()
    if not picks:
        print("[error] no closed picks loaded", file=sys.stderr)
        return 2

    proven = _load_proven_winners()
    if not proven:
        print("[error] PROVEN_WINNERS dict empty or unreadable", file=sys.stderr)
        return 2

    now = datetime.now(timezone.utc)
    print(f"=== Stale-PROMOTE audit ===")
    print(f"  PROVEN_WINNERS entries: {len(proven)}")
    print(f"  closed picks loaded: {len(picks)}")
    print()

    rows = []
    flagged_stale = 0
    no_data = 0
    confirmed_strong = 0

    for strat_name, claim in proven.items():
        claimed_wr = float(claim.get("wr", 0)) if isinstance(claim, dict) else 0.0
        boost = int(claim.get("boost", 0)) if isinstance(claim, dict) else 0

        # Match by strategy field OR source_system
        matches = [
            p for p in picks
            if str(p.get("strategy", "")) == strat_name
            or str(p.get("source_system", "")) == strat_name
        ]

        if not matches:
            no_data += 1
            rows.append({
                "strategy": strat_name, "claimed_wr": claimed_wr, "boost": boost,
                "verdict": "NO_DATA", "matches": 0,
            })
            continue

        s7 = _stats(matches, 7, now)
        s30 = _stats(matches, 30, now)
        sall = _stats(matches, 99999, now)

        # Flagging criteria: stale promotion
        wr_30d = s30.get("wr") or 0.0
        wr_7d = s7.get("wr") or 0.0
        n_30d = s30.get("n") or 0
        n_7d = s7.get("n") or 0

        is_stale_30d = (
            n_30d >= 10
            and claimed_wr > 0
            and (claimed_wr - wr_30d) > 15.0
        )
        is_stale_7d = n_7d >= 5 and wr_7d < 50.0
        flagged = is_stale_30d or is_stale_7d

        if flagged:
            flagged_stale += 1
            verdict = "STALE_PROMOTE"
            reason = []
            if is_stale_30d:
                reason.append(f"30d_decay({wr_30d:.1f}%<{claimed_wr - 15:.1f}%)")
            if is_stale_7d:
                reason.append(f"7d_below_50({wr_7d:.1f}%@n={n_7d})")
            reason_str = ",".join(reason)
        else:
            verdict = "OK"
            reason_str = ""
            if (sall.get("n") or 0) >= 10 and (sall.get("wr") or 0) >= claimed_wr - 5:
                confirmed_strong += 1

        rows.append({
            "strategy": strat_name,
            "claimed_wr": claimed_wr,
            "boost": boost,
            "matches_total": len(matches),
            "last_7d": s7,
            "last_30d": s30,
            "all_time_in_window": sall,
            "verdict": verdict,
            "reason": reason_str,
        })

    rows.sort(key=lambda r: (
        0 if r["verdict"] == "STALE_PROMOTE" else (1 if r["verdict"] == "OK" else 2),
        -r.get("boost", 0),
    ))

    summary = {
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_proven_winners": len(proven),
        "flagged_stale": flagged_stale,
        "confirmed_strong": confirmed_strong,
        "no_recent_data": no_data,
        "criteria": {
            "stale_30d": "n>=10 in last 30d AND (claimed_wr - actual_wr) > 15pp",
            "stale_7d":  "n>=5 in last 7d AND wr<50%",
        },
        "rows": rows,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    print(f"  flagged STALE_PROMOTE: {flagged_stale}")
    print(f"  confirmed OK:          {len(proven) - flagged_stale - no_data}")
    print(f"  no recent data:        {no_data}")
    print()

    flagged_rows = [r for r in rows if r["verdict"] == "STALE_PROMOTE"]
    if flagged_rows:
        print(f"--- STALE_PROMOTE ({len(flagged_rows)}) ---")
        for r in flagged_rows:
            s7 = r["last_7d"]
            s30 = r["last_30d"]
            print(f"  {r['strategy'][:48]:48} boost={r['boost']:>3} claimed={r['claimed_wr']:.1f}%  7d={s7.get('n')}/{s7.get('wr'):.1f}%  30d={s30.get('n')}/{s30.get('wr'):.1f}%  reason={r['reason']}")
    else:
        print("  No PROVEN_WINNERS flagged stale on canonical data — all entries are either confirmed strong or have no recent picks (which itself is worth investigating).")
    print()

    no_data_rows = [r for r in rows if r["verdict"] == "NO_DATA"]
    if no_data_rows:
        print(f"--- NO_DATA ({len(no_data_rows)}) — strategies in PROVEN_WINNERS but ZERO closed picks on canonical ledger ---")
        for r in no_data_rows[:10]:
            print(f"  {r['strategy'][:50]:50} boost={r['boost']:>3} claimed={r['claimed_wr']:.1f}% — orphaned promotion")

    print()
    print(f"  wrote: {OUT_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
