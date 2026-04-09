"""Full system x asset class crossover audit with special focus on copy_trader and PM systems."""
import csv
import json
from collections import defaultdict
from pathlib import Path

CLOSED_CSV = Path(r"C:\Users\zerou\Downloads\antigravity_closed_picks_2026-04-09.csv")
ACTIVE_CSV = Path(r"C:\Users\zerou\Downloads\antigravity_active_picks_2026-04-09.csv")
ALL_CSV = Path(r"C:\Users\zerou\Downloads\antigravity_all_picks_2026-04-09.csv")


def load_csv(path):
    rows = []
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    return rows


def _num(v):
    try:
        return float(str(v).strip().rstrip("%"))
    except (TypeError, ValueError):
        return 0.0


def _pnl(r):
    return _num(r.get("PnL%", "0"))


def _fwr(r):
    v = _num(r.get("Forward WR", "0"))
    return v / 100 if v > 1.5 else v


def compute_stats(rows):
    if not rows:
        return {"n": 0}
    pnls = [_pnl(r) for r in rows]
    wins = sum(1 for p in pnls if p > 0.01)
    losses = sum(1 for p in pnls if p < -0.01)
    flat = len(rows) - wins - losses
    wl = wins + losses
    wr = wins / wl * 100 if wl else 0
    total = sum(pnls)
    avg = total / len(rows)
    avg_w = sum(p for p in pnls if p > 0.01) / wins if wins else 0
    avg_l = sum(p for p in pnls if p < -0.01) / losses if losses else 0
    pf = abs(sum(p for p in pnls if p > 0) / sum(p for p in pnls if p < 0)) if sum(p for p in pnls if p < 0) != 0 else float("inf")
    return {
        "n": len(rows), "wins": wins, "losses": losses, "flat": flat,
        "wr": wr, "total_pnl": total, "avg_pnl": avg,
        "avg_win": avg_w, "avg_loss": avg_l, "pf": pf
    }


def fmt(s):
    if s["n"] == 0:
        return "  (no trades)"
    pf_str = f'{s["pf"]:.2f}' if s["pf"] < 100 else "inf"
    return (f'n={s["n"]:4} WR={s["wr"]:5.1f}% W={s["wins"]} L={s["losses"]} F={s["flat"]} '
            f'avgPnL={s["avg_pnl"]:+.2f}% totalPnL={s["total_pnl"]:+.1f}% PF={pf_str} '
            f'avgW={s["avg_win"]:+.2f}% avgL={s["avg_loss"]:+.2f}%')


def main():
    closed = load_csv(CLOSED_CSV)
    active = load_csv(ACTIVE_CSV)

    # --- SECTION 1: COPY TRADER DEEP AUDIT ---
    print("=" * 80)
    print("COPY TRADER SYSTEM - DEEP AUDIT")
    print("=" * 80)
    ct_closed = [r for r in closed if "copytrader" in r.get("System", "").lower() or "copy_trader" in r.get("System", "").lower()]
    ct_active = [r for r in active if "copytrader" in r.get("System", "").lower() or "copy_trader" in r.get("System", "").lower()]

    print(f"\nClosed: {len(ct_closed)} trades")
    s = compute_stats(ct_closed)
    print(f"  {fmt(s)}")

    if ct_closed:
        print("\n  Trade-by-trade:")
        for r in ct_closed:
            sym = r.get("Symbol", "?")
            d = r.get("Direction", "?")
            pnl = r.get("PnL%", "?")
            strat = r.get("Strategy", "?")[:45]
            tier = r.get("Trust Tier", "?")
            sc = r.get("Score", "?")
            ac = r.get("Asset Class", "?")
            exit_r = r.get("Exit Reason", "?")[:30]
            print(f"    {sym:14} {d:6} pnl={pnl:>7} sc={sc:>3} tier={tier:12} ac={ac:10} strat={strat} exit={exit_r}")

        # Per asset class
        print("\n  Per Asset Class:")
        ac_map = defaultdict(list)
        for r in ct_closed:
            ac_map[r.get("Asset Class", "?").strip() or "CRYPTO"].append(r)
        for ac, rows in sorted(ac_map.items(), key=lambda x: -len(x[1])):
            s = compute_stats(rows)
            print(f"    {ac:15} {fmt(s)}")

        # Per strategy
        print("\n  Per Strategy:")
        strat_map = defaultdict(list)
        for r in ct_closed:
            strat_map[r.get("Strategy", "?")].append(r)
        for strat, rows in sorted(strat_map.items(), key=lambda x: -len(x[1])):
            s = compute_stats(rows)
            print(f"    {strat[:50]:50} {fmt(s)}")

    print(f"\nActive: {len(ct_active)} picks")
    for r in ct_active:
        sym = r.get("Symbol", "?")
        d = r.get("Direction", "?")
        sc = r.get("Score", "?")
        tier = r.get("Trust Tier", "?")
        strat = r.get("Strategy", "?")[:40]
        fwr = r.get("Forward WR", "?")
        fn = r.get("Forward Trades", "?")
        pnl = r.get("PnL%", "?")
        print(f"  {sym:14} {d:6} sc={sc:>3} tier={tier:12} fwdWR={fwr:>6} fwdN={fn:>4} livePnL={pnl:>7} {strat}")

    # --- SECTION 2: PREDICTION MARKETS DEEP AUDIT ---
    print("\n" + "=" * 80)
    print("PREDICTION MARKETS SYSTEM - DEEP AUDIT")
    print("=" * 80)
    pm_prefixes = ["pm_whale", "pm_kalshi", "prediction_market", "pm_momentum"]
    pm_closed = [r for r in closed if any(r.get("System", "").startswith(p) for p in pm_prefixes)]
    pm_active = [r for r in active if any(r.get("System", "").startswith(p) for p in pm_prefixes)]

    print(f"\nClosed: {len(pm_closed)} trades")
    if pm_closed:
        s = compute_stats(pm_closed)
        print(f"  {fmt(s)}")
        print("\n  Trade-by-trade:")
        for r in pm_closed:
            sym = r.get("Symbol", "?")
            d = r.get("Direction", "?")
            pnl = r.get("PnL%", "?")
            sys_ = r.get("System", "?")
            strat = r.get("Strategy", "?")[:45]
            print(f"    {sym:14} {d:6} pnl={pnl:>7} sys={sys_:25} strat={strat}")
    else:
        print("  NO CLOSED TRADES - ZERO TRACK RECORD")

    print(f"\nActive: {len(pm_active)} picks")
    for r in pm_active:
        sym = r.get("Symbol", "?")
        d = r.get("Direction", "?")
        sc = r.get("Score", "?")
        tier = r.get("Trust Tier", "?")
        sys_ = r.get("System", "?")
        strat = r.get("Strategy", "?")[:40]
        fwr = r.get("Forward WR", "?")
        fn = r.get("Forward Trades", "?")
        pnl = r.get("PnL%", "?")
        conf = r.get("Confidence", "?")
        print(f"  {sym:14} {d:6} sc={sc:>3} tier={tier:12} fwdWR={fwr:>6} fwdN={fn:>4} conf={conf:>6} livePnL={pnl:>7} sys={sys_:25} {strat}")

    # --- SECTION 3: FULL SYSTEM x ASSET CLASS CROSSOVER ---
    print("\n" + "=" * 80)
    print("FULL SYSTEM x ASSET CLASS CROSSOVER (all systems)")
    print("=" * 80)

    sys_ac_map = defaultdict(lambda: defaultdict(list))
    for r in closed:
        sys_ = r.get("System", "?")
        ac = r.get("Asset Class", "?").strip() or "CRYPTO"
        sys_ac_map[sys_][ac].append(r)

    # Print header
    all_acs = sorted(set(r.get("Asset Class", "?").strip() or "CRYPTO" for r in closed))
    print(f"\n{'System':40} | {'ALL':>20} | " + " | ".join(f"{ac:>15}" for ac in all_acs))
    print("-" * (45 + 23 + len(all_acs) * 18))

    systems_ranked = sorted(sys_ac_map.keys(), key=lambda s: -sum(len(v) for v in sys_ac_map[s].values()))
    for sys_ in systems_ranked:
        all_rows = []
        for ac_rows in sys_ac_map[sys_].values():
            all_rows.extend(ac_rows)
        s_all = compute_stats(all_rows)
        row_parts = [f'{sys_[:40]:40} | n={s_all["n"]:4} WR={s_all["wr"]:5.1f}% PnL={s_all["total_pnl"]:+7.1f}% |']
        for ac in all_acs:
            rows = sys_ac_map[sys_].get(ac, [])
            if not rows:
                row_parts.append(f'{"---":>15}')
            else:
                s = compute_stats(rows)
                row_parts.append(f'n={s["n"]:3} WR={s["wr"]:4.0f}%')
        print(" ".join(row_parts))

    # --- SECTION 4: TOP/BOTTOM SYSTEM x ASSET CLASS COMBOS ---
    print("\n" + "=" * 80)
    print("TOP 15 BEST SYSTEM x ASSET CLASS COMBOS (by WR, min 10 trades)")
    print("=" * 80)

    combos = []
    for sys_ in sys_ac_map:
        for ac in sys_ac_map[sys_]:
            rows = sys_ac_map[sys_][ac]
            if len(rows) >= 10:
                s = compute_stats(rows)
                combos.append((sys_, ac, s))

    combos_by_wr = sorted(combos, key=lambda x: -x[2]["wr"])
    for sys_, ac, s in combos_by_wr[:15]:
        pf_str = f'{s["pf"]:.2f}' if s["pf"] < 100 else "inf"
        print(f"  {sys_[:35]:35} x {ac:10} {fmt(s)}")

    print("\n" + "=" * 80)
    print("BOTTOM 15 WORST SYSTEM x ASSET CLASS COMBOS (by WR, min 10 trades)")
    print("=" * 80)
    for sys_, ac, s in combos_by_wr[-15:]:
        pf_str = f'{s["pf"]:.2f}' if s["pf"] < 100 else "inf"
        print(f"  {sys_[:35]:35} x {ac:10} {fmt(s)}")

    # --- SECTION 5: V3 HC FILTER CHECK ON ALL CT/PM PICKS ---
    print("\n" + "=" * 80)
    print("V3 HC FILTER GATE CHECK: CT + PM PICKS (closed + active)")
    print("=" * 80)

    all_ct_pm = ct_closed + ct_active + pm_closed + pm_active
    for r in all_ct_pm:
        sym = r.get("Symbol", "?")
        d = r.get("Direction", "?")
        sys_ = r.get("System", "?")
        try: sc = float(r.get("Score", "0"))
        except: sc = 0
        try: trust = float(r.get("Trust Score (0-10)", "0"))
        except: trust = 0
        tier = r.get("Trust Tier", "").upper()
        fwd_wr = _fwr(r)
        try: fwd_n = int(r.get("Forward Trades", "0"))
        except: fwd_n = 0

        gates_failed = []
        if sc < 40: gates_failed.append("GATE1:score<40")
        elif sc < 50 and trust < 8: gates_failed.append("GATE1:compound(sc<50+trust<8)")
        if tier in ("SANDBOX", "UNPROVEN", "DEMOTED"): gates_failed.append("GATE2:blacklisted_tier")
        if fwd_n < 5: gates_failed.append("GATE3:fwd_trades<5")
        if fwd_wr < 0.45: gates_failed.append("GATE3:fwd_wr<45%")
        if trust < 6: gates_failed.append("GATE4:trust<6")

        status = "PASS" if not gates_failed else "BLOCKED"
        pnl = r.get("PnL%", "?")
        print(f"  {sym:14} {d:6} sys={sys_[:28]:28} sc={sc:>3.0f} trust={trust:.1f} tier={tier:12} fwdWR={fwd_wr*100:.0f}% fwdN={fwd_n:>3} pnl={pnl:>7} -> {status}")
        if gates_failed:
            print(f"    Failed gates: {', '.join(gates_failed)}")

    # --- SECTION 6: KEY METRICS SUMMARY ---
    print("\n" + "=" * 80)
    print("KEY METRICS SUMMARY")
    print("=" * 80)
    overall = compute_stats(closed)
    print(f"\nAll closed trades: {fmt(overall)}")

    # Per trust tier
    print("\nPer Trust Tier (closed):")
    tier_map = defaultdict(list)
    for r in closed:
        tier_map[r.get("Trust Tier", "?").strip().upper()].append(r)
    for tier in sorted(tier_map, key=lambda t: -len(tier_map[t])):
        s = compute_stats(tier_map[tier])
        print(f"  {tier:15} {fmt(s)}")

    # Per direction
    print("\nPer Direction (closed):")
    for d in ["LONG", "SHORT"]:
        rows = [r for r in closed if r.get("Direction", "").upper() == d]
        s = compute_stats(rows)
        print(f"  {d:6} {fmt(s)}")

    print("\nDone.")


if __name__ == "__main__":
    main()
