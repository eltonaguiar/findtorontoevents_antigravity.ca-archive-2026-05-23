import os, sys, json
os.environ["ALPHA_SKIP_MTF"] = "1"
sys.path.insert(0, ".")

import alpha_engine.smart_picks_engine as sp
sp._HAS_MTF_GATE = False
# Block ensemble gate import to avoid slow API calls locally
import sys
sys.modules["alpha_engine.ensemble_gate"] = type(sys)("fake_ensemble")

result = sp.run()
if result:
    picks = result.get("picks", [])
    regime = result.get("regime", "?")
    fgi = result.get("fear_greed", 0)
    btc = result.get("btc_price", 0)
    excluded = result.get("excluded_reasons", {})
    wins = sum(1 for p in picks if p.get("pnl_pct", 0) > 0)
    losses = sum(1 for p in picks if p.get("pnl_pct", 0) < 0)
    total_pnl = sum(p.get("pnl_pct", 0) for p in picks)
    print()
    print("=" * 60)
    print(f"MONITOR | Regime: {regime} | FGI: {fgi} | BTC: ${btc:,.0f}")
    print(f"Picks: {len(picks)} | W/L: {wins}/{losses} | PnL: {total_pnl:+.2f}%")
    hblf = excluded.get("hard_block_long_in_fear", 0)
    hbsg = excluded.get("hard_block_short_in_greed", 0)
    wd = excluded.get("wrong_direction", 0)
    print(f"Blocked: long_in_fear={hblf} short_in_greed={hbsg} wrong_dir={wd}")
    print("=" * 60)
    for p in picks:
        pnl = p.get("pnl_pct", 0)
        s = "W" if pnl > 0 else "L" if pnl < 0 else "-"
        sym = p["symbol"]
        dr = p["direction"]
        sc = p["smart_score"]
        strat = p["strategy"][:30]
        print(f"  {s} {sym:<14} {dr:<6} Score:{sc:>3} PnL:{pnl:+.2f}%  {strat}")
    
    # Save to monitor log
    monitor_path = "alpha_engine/data/smart_picks_monitor.json"
    log = {"snapshots": []}
    if os.path.exists(monitor_path):
        try:
            with open(monitor_path) as f:
                log = json.load(f)
        except:
            pass
    from datetime import datetime, timezone
    snapshot = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "regime": regime, "fgi": fgi, "btc_price": btc,
        "total_picks": len(picks), "wins": wins, "losses": losses,
        "total_pnl": round(total_pnl, 4),
        "excluded_summary": {k: v for k, v in excluded.items() if v > 0},
        "picks": [{"sym": p["symbol"], "dir": p["direction"], "sc": p["smart_score"], "pnl": p.get("pnl_pct", 0)} for p in picks]
    }
    log["snapshots"].append(snapshot)
    log["snapshots"] = log["snapshots"][-168:]
    log["last_updated"] = snapshot["timestamp"]
    with open(monitor_path, "w") as f:
        json.dump(log, f, indent=2)
    print(f"\nLogged to {monitor_path}")
