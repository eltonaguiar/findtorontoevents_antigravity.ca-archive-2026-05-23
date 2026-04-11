"""Sweep all banned strategies for the kimi_signal_tracking pattern.

After commit bfe0b26bbe (unblock kimi_signal_tracking + signal_validation),
the question becomes: are there OTHER stale bans suppressing recovered
winners? Same canonical-ledger methodology applied to every entry of
BLOCKED_SOURCE_SYSTEMS, BANNED_SYSTEMS, and PERMANENTLY_KILLED_STRATEGIES.

A strategy is flagged as POTENTIALLY_STALE if:
  - last 7 days: WR > 55% AND >= 5 closed trades
  - OR last 30 days: WR > 50% AND >= 20 closed trades AND positive PnL

Output: tools/data/stale_bans_pass2_audit.json
        + stdout summary

DOES NOT modify any production files. Read-only verifier.

Usage:
    python tools/audit_stale_bans_pass2.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_DATA = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
OUT_PATH = REPO_ROOT / "tools" / "data" / "stale_bans_pass2_audit.json"

sys.path.insert(0, str(REPO_ROOT))


def _load_picks() -> list[dict]:
    if not DASHBOARD_DATA.exists():
        return []
    try:
        d = json.loads(DASHBOARD_DATA.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return d.get("picks", {}).get("recent_closed", []) or []


def _load_ban_lists() -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    try:
        from audit_trail.quality_gates import (
            BLOCKED_SOURCE_SYSTEMS,
            PERMANENTLY_KILLED_STRATEGIES,
        )
        out["BLOCKED_SOURCE_SYSTEMS"] = set(BLOCKED_SOURCE_SYSTEMS)
        out["PERMANENTLY_KILLED_STRATEGIES"] = set(PERMANENTLY_KILLED_STRATEGIES)
    except ImportError as e:
        print(f"[warn] couldn't import quality_gates: {e}", file=sys.stderr)
    try:
        from alpha_engine.smart_picks_engine import BANNED_SYSTEMS
        out["BANNED_SYSTEMS"] = set(BANNED_SYSTEMS)
    except ImportError as e:
        print(f"[warn] couldn't import smart_picks_engine: {e}", file=sys.stderr)
    return out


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
    bans = _load_ban_lists()
    if not bans:
        print("[error] no ban lists loaded", file=sys.stderr)
        return 2

    all_banned = set()
    for s in bans.values():
        all_banned |= s

    print(f"=== Stale-ban audit pass 2 ===")
    print(f"  total banned strategies (union): {len(all_banned)}")
    print(f"  closed picks loaded: {len(picks)}")
    print()

    now = datetime.now(timezone.utc)
    flagged = []
    not_flagged_with_data = 0
    no_data = 0

    for ban in sorted(all_banned):
        # Match by strategy field OR source_system
        matches = [p for p in picks if str(p.get("strategy", "")) == ban or str(p.get("source_system", "")) == ban]
        if not matches:
            no_data += 1
            continue
        s7 = _stats(matches, 7, now)
        s30 = _stats(matches, 30, now)
        sall = _stats(matches, 99999, now)

        # Flagging criteria
        flag_7d = s7["n"] >= 5 and s7["wr"] > 55.0
        flag_30d = s30["n"] >= 20 and s30["wr"] > 50.0 and s30["total_pnl"] > 0
        if flag_7d or flag_30d:
            in_lists = [name for name, s in bans.items() if ban in s]
            flagged.append({
                "strategy": ban,
                "in_ban_lists": in_lists,
                "last_7d": s7,
                "last_30d": s30,
                "all_time": sall,
                "flag_reason": (
                    f"7d_recovered" if flag_7d else f"30d_positive_with_decent_n"
                ),
            })
        else:
            not_flagged_with_data += 1

    flagged.sort(key=lambda r: -r["last_7d"]["wr"])

    summary = {
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_banned_strategies": len(all_banned),
        "ban_list_sources": {k: len(v) for k, v in bans.items()},
        "with_recent_data": len(all_banned) - no_data,
        "no_recent_data": no_data,
        "flagged_potentially_stale": len(flagged),
        "verified_correctly_banned": not_flagged_with_data,
        "flagged_strategies": flagged,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"  with recent data: {summary['with_recent_data']}")
    print(f"  no recent data:   {summary['no_recent_data']} (banned but no closed picks)")
    print()
    if flagged:
        print(f"FLAGGED POTENTIALLY STALE ({len(flagged)}):")
        for r in flagged:
            s7 = r["last_7d"]
            s30 = r["last_30d"]
            sall = r["all_time"]
            lists = ", ".join(r["in_ban_lists"])
            print(f"  {r['strategy'][:40]:40} 7d:{s7['n']}/{s7['wr']}%  30d:{s30['n']}/{s30['wr']}%  all:{sall['n']}/{sall['wr']}%  {r['flag_reason']:30} [{lists}]")
    else:
        print("FLAGGED POTENTIALLY STALE: 0 — all banned strategies appear correctly banned on recent data.")
    print()
    print(f"  wrote: {OUT_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
