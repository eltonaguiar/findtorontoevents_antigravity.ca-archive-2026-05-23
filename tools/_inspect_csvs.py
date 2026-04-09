"""Inspect CSV headers, PM/CT picks, and all system breakdown."""
import csv
from collections import Counter

ACTIVE_CSV = r"C:\Users\zerou\Downloads\antigravity_active_picks_2026-04-09.csv"
CLOSED_CSV = r"C:\Users\zerou\Downloads\antigravity_closed_picks_2026-04-09.csv"

def show_csv(path, label):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(f"\n=== {label}: {len(rows)} rows ===")
    if not rows:
        return rows
    print(f"  HEADERS: {list(rows[0].keys())[:25]}")
    sys_cnt = Counter(r.get("System", "?") for r in rows)
    print(f"  Systems ({len(sys_cnt)}):")
    for s, c in sys_cnt.most_common():
        print(f"    {s:50} n={c}")

    pm_ct = [r for r in rows if any(kw in r.get("System", "").lower()
        for kw in ["pm_", "copy_trader", "copytrader", "prediction"])]
    print(f"\n  PM/CT picks: {len(pm_ct)}")
    for r in pm_ct:
        sym = r.get("Symbol", r.get("Pair", "?"))
        d = r.get("Direction", "?")
        sys_ = r.get("System", "?")
        strat = r.get("Strategy", "?")[:40]
        sc = r.get("Score", "?")
        tier = r.get("Trust Tier", "?")
        pnl = r.get("PnL%", r.get("pnl_pct", "?"))
        print(f"    sym={sym:14} dir={d:6} sys={sys_:30} strat={strat:40} sc={sc} tier={tier} pnl={pnl}")
    return rows

active = show_csv(ACTIVE_CSV, "ACTIVE")
closed = show_csv(CLOSED_CSV, "CLOSED")

# Look for multi_asset_copytrader in closed
ct_closed = [r for r in closed if "copytrader" in r.get("System", "").lower()]
if ct_closed:
    print(f"\n=== MULTI_ASSET_COPYTRADER CLOSED DETAILS ({len(ct_closed)}) ===")
    for r in ct_closed:
        sym = r.get("Symbol", r.get("Pair", "?"))
        d = r.get("Direction", "?")
        pnl = r.get("PnL%", "?")
        sys_ = r.get("System", "?")
        strat = r.get("Strategy", "?")[:40]
        tier = r.get("Trust Tier", "?")
        print(f"  sym={sym:14} dir={d:6} pnl={pnl:>8} tier={tier:12} strat={strat}")
