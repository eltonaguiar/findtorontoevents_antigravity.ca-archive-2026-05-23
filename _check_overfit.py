#!/usr/bin/env python3
"""Check in-sample vs out-of-sample performance gap (overfitting analysis)."""
import json
from pathlib import Path

ct_dir = Path("copy_trader_intel/data")
p = ct_dir / "backtest_results.json"
with open(p) as f:
    d = json.load(f)

for asset_class in ["forex", "stocks", "commodities"]:
    print("=== " + asset_class.upper() + " ===")
    for strat, results in d.get("results", {}).get(asset_class, {}).items():
        wf = results.get("walk_forward", {})
        ins = wf.get("in_sample", {})
        oos = wf.get("out_of_sample", {})
        if ins or oos:
            in_wr = ins.get("win_rate", 0) * 100
            in_pf = ins.get("profit_factor", 0)
            in_sr = ins.get("sharpe_ratio", 0)
            oo_wr = oos.get("win_rate", 0) * 100
            oo_pf = oos.get("profit_factor", 0)
            oo_sr = oos.get("sharpe_ratio", 0)
            print("  " + strat + ":")
            print("    IN-SAMPLE:   WR=" + str(round(in_wr, 1)) + "% PF=" + str(round(in_pf, 2)) + " Sharpe=" + str(round(in_sr, 2)))
            print("    OUT-SAMPLE:  WR=" + str(round(oo_wr, 1)) + "% PF=" + str(round(oo_pf, 2)) + " Sharpe=" + str(round(oo_sr, 2)))
            wr_drop = in_wr - oo_wr
            print("    WR DROP:     " + str(round(wr_drop, 1)) + "%")
    print()
