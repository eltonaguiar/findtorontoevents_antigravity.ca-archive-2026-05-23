"""Lightweight real-time performance alert system.
Detects: strategy degradation, correlation spikes, data staleness, daily loss.
Uses only existing pick data -- no new API calls.
"""
from datetime import datetime, timezone, timedelta
from collections import defaultdict

def _ts(s):
    """Parse ISO timestamp to UTC datetime."""
    if not s:
        return None
    try:
        t = str(s).strip()
        if not t:
            return None
        if t.endswith("Z"):
            t = t[:-1] + "+00:00"
        if " " in t and "T" not in t:
            t = t.replace(" ", "T", 1)
        dt = datetime.fromisoformat(t)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None

def _alert(sev, typ, msg, action, **kw):
    return {"severity": sev, "type": typ, "message": msg, "action": action, "details": kw}

def _strategy_degradation(active, closed, stats):
    alerts, now, cutoff = [], datetime.now(timezone.utc), datetime.now(timezone.utc) - timedelta(days=7)
    by_strat = defaultdict(list)
    for p in closed:
        by_strat[p.get("strategy") or p.get("signal_type") or "unknown"].append(p)
    baseline = {}
    for s in (stats or []):
        for e in s.get("strategies", []):
            if e.get("name") and e.get("fwd_wr") and e["fwd_wr"] > 0:
                baseline[e["name"]] = e["fwd_wr"]
    for strat, picks in by_strat.items():
        recent = [p for p in picks if (t := _ts(p.get("timestamp"))) and t >= cutoff]
        if len(recent) < 3: continue
        r_wr = sum(1 for p in recent if (p.get("pnl_pct") or 0) > 0) / len(recent) * 100
        base = baseline.get(strat)
        if base is None and len(picks) >= 5:
            base = sum(1 for p in picks if (p.get("pnl_pct") or 0) > 0) / len(picks) * 100
        if base and base > 0 and (base - r_wr) / base > 0.20:
            alerts.append(_alert("HIGH", "STRATEGY_DEGRADATION",
                f"{strat}: rolling 7d WR {r_wr:.0f}% vs baseline {base:.0f}% (>20% drop)", "REDUCE",
                strategy=strat, rolling_wr=round(r_wr, 1), baseline_wr=round(base, 1), n=len(recent)))
    return alerts

def _correlation_spike(active):
    alerts = []
    if not active: return alerts
    by_sys = defaultdict(int)
    for p in active: by_sys[p.get("source_system", "unknown")] += 1
    total = len(active)
    for sys, cnt in by_sys.items():
        pct = cnt / total * 100
        if cnt > 5 and pct > 60:
            alerts.append(_alert("HIGH", "CORRELATION_SPIKE",
                f"{sys} has {cnt}/{total} active picks ({pct:.0f}%) -- concentration risk", "REDUCE",
                system=sys, count=cnt, total=total, pct=round(pct, 1)))
        elif cnt > 5 and pct > 40:
            alerts.append(_alert("MEDIUM", "CORRELATION_SPIKE",
                f"{sys} has {cnt}/{total} active picks ({pct:.0f}%) -- herding watch", "MONITOR",
                system=sys, count=cnt, total=total, pct=round(pct, 1)))
    return alerts

def _data_staleness(active):
    alerts, now = [], datetime.now(timezone.utc)
    if not active:
        return [_alert("CRITICAL", "DATA_STALE", "No active picks -- all scanners may be down", "HALT")]
    by_sys = defaultdict(lambda: datetime.min.replace(tzinfo=timezone.utc))
    stamps = []
    for p in active:
        ts = _ts(p.get("timestamp"))
        if ts:
            stamps.append(ts)
            s = p.get("source_system", "unknown")
            if ts > by_sys[s]: by_sys[s] = ts
    if not stamps: return alerts
    h_new = (now - max(stamps)).total_seconds() / 3600
    h_old = (now - min(stamps)).total_seconds() / 3600
    if h_old > 48 and h_new > 6:
        alerts.append(_alert("CRITICAL", "DATA_STALE",
            f"Oldest pick {h_old:.0f}h old, no new picks in {h_new:.1f}h", "HALT",
            oldest_hours=round(h_old, 1), newest_hours=round(h_new, 1)))
    for sys, latest in by_sys.items():
        gap = (now - latest).total_seconds() / 3600
        if gap > 24:
            alerts.append(_alert("MEDIUM", "DATA_STALE",
                f"{sys} hasn't produced a pick in {gap:.0f}h", "MONITOR",
                system=sys, hours_since_last=round(gap, 1)))
    return alerts

def _daily_loss(active):
    alerts = []
    total = sum(float(p.get("unrealized_pnl_pct") or p.get("pnl_pct") or 0) for p in active)
    if total < -5:
        alerts.append(_alert("CRITICAL", "DAILY_LOSS",
            f"Unrealized portfolio PnL {total:+.1f}% -- daily loss limit approaching", "HALT",
            total_unrealized_pnl_pct=round(total, 2), pick_count=len(active)))
    elif total < -3:
        alerts.append(_alert("HIGH", "DAILY_LOSS",
            f"Unrealized portfolio PnL {total:+.1f}% -- caution", "REDUCE",
            total_unrealized_pnl_pct=round(total, 2), pick_count=len(active)))
    return alerts

def check_all_alerts(active_picks=None, closed_picks=None, system_stats=None):
    """Run all alert checks. Returns list of alert dicts sorted by severity."""
    active_picks, closed_picks = active_picks or [], closed_picks or []
    sev = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    alerts = (_strategy_degradation(active_picks, closed_picks, system_stats)
              + _correlation_spike(active_picks) + _data_staleness(active_picks)
              + _daily_loss(active_picks))
    alerts.sort(key=lambda a: sev.get(a["severity"], 9))
    return alerts
