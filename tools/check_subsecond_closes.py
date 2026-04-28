from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path


CLOSED_PICKS_PATH = Path("alpha_engine/data/closed_picks.json")


def _parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    txt = str(value).strip()
    if not txt:
        return None
    if txt.endswith("Z"):
        txt = txt[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(txt)
    except ValueError:
        return None


def _iter_closed_picks(payload: object) -> list[dict]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        picks = payload.get("picks")
        if isinstance(picks, list):
            return picks
    return []


def main() -> int:
    data = json.loads(CLOSED_PICKS_PATH.read_text(encoding="utf-8"))
    picks = _iter_closed_picks(data)

    by_strategy: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "sub1s": 0, "sub5s": 0}
    )

    for p in picks:
        strategy = str(p.get("strategy") or p.get("signal_type") or "unknown")
        entry_ts = _parse_ts(p.get("entry_time") or p.get("created_at"))
        close_ts = _parse_ts(
            p.get("closed_at")
            or p.get("resolved_at")
            or p.get("exit_time")
            or p.get("timestamp")
        )
        if not entry_ts or not close_ts:
            continue
        delta = (close_ts - entry_ts).total_seconds()
        if delta < 0:
            continue

        bucket = by_strategy[strategy]
        bucket["total"] += 1
        if delta < 1.0:
            bucket["sub1s"] += 1
        if delta < 5.0:
            bucket["sub5s"] += 1

    ranked = []
    for strat, v in by_strategy.items():
        total = v["total"]
        if total <= 0:
            continue
        sub1 = v["sub1s"]
        sub5 = v["sub5s"]
        ranked.append(
            {
                "strategy": strat,
                "total": total,
                "sub1s": sub1,
                "sub5s": sub5,
                "sub1s_pct": round(sub1 / total * 100.0, 2),
                "sub5s_pct": round(sub5 / total * 100.0, 2),
            }
        )

    ranked.sort(key=lambda r: (r["sub1s_pct"], r["sub1s"], r["total"]), reverse=True)

    print("# Sub-second close audit")
    print(f"total_closed_rows={len(picks)}")
    print("strategy,total,sub1s,sub1s_pct,sub5s,sub5s_pct")
    for row in ranked[:30]:
        print(
            f"{row['strategy']},{row['total']},{row['sub1s']},{row['sub1s_pct']},"
            f"{row['sub5s']},{row['sub5s_pct']}"
        )

    focus = "mega_mutation_macd_rsi_m048"
    focus_row = next((r for r in ranked if r["strategy"] == focus), None)
    if focus_row:
        print("\n# focus")
        print(json.dumps(focus_row, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
