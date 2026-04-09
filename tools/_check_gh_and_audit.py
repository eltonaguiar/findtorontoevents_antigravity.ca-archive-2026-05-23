"""Check GH Actions failures + deep copy_trader/prediction_market audit."""
import csv
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

CLOSED_CSV = Path(r"C:\Users\zerou\Downloads\antigravity_closed_picks_2026-04-09.csv")
ACTIVE_CSV = Path(r"C:\Users\zerou\Downloads\antigravity_active_picks_2026-04-09.csv")

def check_gh_actions():
    print("=== GITHUB ACTIONS STATUS ===")
    result = subprocess.run(
        ["gh", "run", "list", "--branch", "main", "--limit", "80",
         "--json", "conclusion,name,databaseId,updatedAt"],
        capture_output=True, text=True, cwd=r"e:\findtorontoevents_antigravity.ca"
    )
    runs = json.loads(result.stdout)
    fails = [r for r in runs if r["conclusion"] == "failure"]
    print(f"Last 80 runs: {len(fails)} failures out of {len(runs)}")
    for r in fails:
        name = r["name"]
        rid = r["databaseId"]
        t = r["updatedAt"]
        print(f"  FAIL: {name:50} id={rid} at {t}")
    if not fails:
        print("  All green!")
    return fails


def load_csv(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    return rows


def _pnl(r):
    try:
        return float(r.get("PnL%", "0").strip().rstrip("%"))
    except (TypeError, ValueError):
        return 0.0


def _fwr(r):
    try:
        v = r.get("Forward WR", "0").strip().rstrip("%")
        f = float(v)
        return f / 100 if f > 1.5 else f
    except (TypeError, ValueError):
        return 0.0


def audit_systems(closed, active, system_prefixes, label):
    print(f"\n=== {label} SYSTEM AUDIT ===")

    # Filter closed picks matching these systems
    sys_closed = [r for r in closed if any(r.get("System", "").startswith(p) for p in system_prefixes)]
    sys_active = [r for r in active if any(r.get("System", "").startswith(p) for p in system_prefixes)]

    print(f"Closed trades: {len(sys_closed)}")
    print(f"Active picks: {len(sys_active)}")

    if not sys_closed:
        print("  NO CLOSED TRADES -- system has no track record!")
        if sys_active:
            print(f"  But has {len(sys_active)} active picks (flying blind):")
            for r in sys_active[:10]:
                sym = r.get("Symbol", "?")
                d = r.get("Direction", "?")
                sys_ = r.get("System", "?")
                strat = r.get("Strategy", "?")[:35]
                print(f"    {sym:14} {d:6} sys={sys_:30} strat={strat}")
        return

    # Overall WR
    wins = sum(1 for r in sys_closed if _pnl(r) > 0.01)
    losses = sum(1 for r in sys_closed if _pnl(r) < -0.01)
    flat = len(sys_closed) - wins - losses
    wl = wins + losses
    wr = wins / wl * 100 if wl else 0
    total_pnl = sum(_pnl(r) for r in sys_closed)
    avg_pnl = total_pnl / len(sys_closed)
    print(f"  Overall: WR={wr:.1f}% W={wins} L={losses} F={flat} avgPnL={avg_pnl:+.2f}% totalPnL={total_pnl:+.1f}%")

    # Per system
    print(f"\n  Per System:")
    sys_map = defaultdict(list)
    for r in sys_closed:
        sys_map[r.get("System", "?")].append(r)
    for sys_name in sorted(sys_map, key=lambda s: -len(sys_map[s])):
        rows = sys_map[sys_name]
        w = sum(1 for r in rows if _pnl(r) > 0.01)
        l = sum(1 for r in rows if _pnl(r) < -0.01)
        wl = w + l
        wr_ = w / wl * 100 if wl else 0
        avg = sum(_pnl(r) for r in rows) / len(rows)
        print(f"    {sys_name:40} n={len(rows):4} WR={wr_:5.1f}% avgPnL={avg:+.2f}%")

    # Per strategy
    print(f"\n  Per Strategy (top 15):")
    strat_map = defaultdict(list)
    for r in sys_closed:
        strat_map[r.get("Strategy", "?")].append(r)
    ranked = sorted(strat_map.items(), key=lambda x: -len(x[1]))
    for strat_name, rows in ranked[:15]:
        w = sum(1 for r in rows if _pnl(r) > 0.01)
        l = sum(1 for r in rows if _pnl(r) < -0.01)
        wl = w + l
        wr_ = w / wl * 100 if wl else 0
        avg = sum(_pnl(r) for r in rows) / len(rows)
        print(f"    {strat_name[:45]:45} n={len(rows):4} WR={wr_:5.1f}% avgPnL={avg:+.2f}%")

    # Per asset class
    print(f"\n  Per Asset Class:")
    ac_map = defaultdict(list)
    for r in sys_closed:
        ac = r.get("Asset Class", "?").strip() or "CRYPTO"
        ac_map[ac].append(r)
    for ac in sorted(ac_map, key=lambda a: -len(ac_map[a])):
        rows = ac_map[ac]
        w = sum(1 for r in rows if _pnl(r) > 0.01)
        l = sum(1 for r in rows if _pnl(r) < -0.01)
        wl = w + l
        wr_ = w / wl * 100 if wl else 0
        avg = sum(_pnl(r) for r in rows) / len(rows)
        print(f"    {ac:15} n={len(rows):4} WR={wr_:5.1f}% avgPnL={avg:+.2f}%")

    # Per direction
    print(f"\n  Per Direction:")
    for d in ["LONG", "SHORT"]:
        rows = [r for r in sys_closed if r.get("Direction", "").upper() == d]
        if not rows:
            continue
        w = sum(1 for r in rows if _pnl(r) > 0.01)
        l = sum(1 for r in rows if _pnl(r) < -0.01)
        wl = w + l
        wr_ = w / wl * 100 if wl else 0
        avg = sum(_pnl(r) for r in rows) / len(rows)
        print(f"    {d:6} n={len(rows):4} WR={wr_:5.1f}% avgPnL={avg:+.2f}%")

    # System x Asset Class crossover
    print(f"\n  System x Asset Class Crossover:")
    for sys_name in sorted(sys_map, key=lambda s: -len(sys_map[s])):
        rows = sys_map[sys_name]
        ac_sub = defaultdict(list)
        for r in rows:
            ac = r.get("Asset Class", "?").strip() or "CRYPTO"
            ac_sub[ac].append(r)
        for ac in sorted(ac_sub, key=lambda a: -len(ac_sub[a])):
            srows = ac_sub[ac]
            if len(srows) < 3:
                continue
            w = sum(1 for r in srows if _pnl(r) > 0.01)
            l = sum(1 for r in srows if _pnl(r) < -0.01)
            wl = w + l
            wr_ = w / wl * 100 if wl else 0
            avg = sum(_pnl(r) for r in srows) / len(srows)
            print(f"    {sys_name[:35]:35} x {ac:10} n={len(srows):4} WR={wr_:5.1f}% avgPnL={avg:+.2f}%")

    # Active picks status
    if sys_active:
        print(f"\n  Active Picks ({len(sys_active)}):")
        for r in sys_active:
            sym = r.get("Symbol", "?")
            d = r.get("Direction", "?")
            sc = r.get("Score", "?")
            tr = r.get("Trust Tier", "?")
            fwr = r.get("Forward WR", "?")
            fn = r.get("Forward Trades", "?")
            pnl = r.get("PnL%", "?")
            sys_ = r.get("System", "?")
            strat = r.get("Strategy", "?")[:35]
            print(f"    {sym:14} {d:6} sc={sc:>3} tier={tr:12} fwdWR={fwr:>6} fwdN={fn:>4} livePnL={pnl:>6} {strat}")


def main():
    fails = check_gh_actions()

    closed = load_csv(CLOSED_CSV)
    active = load_csv(ACTIVE_CSV)

    audit_systems(closed, active,
                  ["copy_trader"],
                  "COPY TRADER")

    audit_systems(closed, active,
                  ["pm_whale", "pm_kalshi", "prediction_market", "pm_momentum"],
                  "PREDICTION MARKETS")

    # Quick cross-check: any active PM/CT picks that pass v3 HC filter?
    print("\n=== V3 HC FILTER: COPY TRADER + PM ACTIVE PICKS ===")
    ct_pm_active = [r for r in active if any(
        r.get("System", "").startswith(p)
        for p in ["copy_trader", "pm_whale", "pm_kalshi", "prediction_market", "pm_momentum"]
    )]
    for r in ct_pm_active:
        try: sc = float(r.get("Score", "0"))
        except: sc = 0
        try: trust = float(r.get("Trust Score (0-10)", "0"))
        except: trust = 0
        tier = r.get("Trust Tier", "").upper()
        fwd_wr = _fwr(r)
        try: fwd_n = int(r.get("Forward Trades", "0"))
        except: fwd_n = 0

        gates_failed = []
        if sc < 40: gates_failed.append("score<40")
        elif sc < 50 and trust < 8: gates_failed.append("score<50+trust<8")
        if tier in ("SANDBOX", "UNPROVEN", "DEMOTED"): gates_failed.append("blacklisted_tier")
        if fwd_n < 5: gates_failed.append("fwd_trades<5")
        if fwd_wr < 0.45: gates_failed.append("fwd_wr<45%")
        if trust < 6: gates_failed.append("trust<6")

        status = "PASS" if not gates_failed else "BLOCKED by " + ", ".join(gates_failed)
        sym = r.get("Symbol", "?")
        d = r.get("Direction", "?")
        sys_ = r.get("System", "?")[:25]
        print(f"  {sym:14} {d:6} sc={sc:>3} trust={trust:.1f} tier={tier:12} fwdWR={fwd_wr*100:.0f}% fwdN={fwd_n:>3} -> {status}")


if __name__ == "__main__":
    main()
