import json
import os
import datetime
from pathlib import Path

# The newly discovered Golden Combos from our cross-asset empirical audit
GOLDEN_COMBOS = [
    {
        "name": "golden_combo_crypto_quan_rsi",
        "asset_class": "crypto",
        "strategies": ["quan_engine", "rsi_bounce"],
        "confidence_boost": 0.95,
        "description": "100% WR | PF: inf | Crypto Quan Engine + RSI Bounce"
    },
    {
        "name": "golden_combo_equity_quality_rs",
        "asset_class": "equity",
        "strategies": ["quality-minus-junk", "rs-breakout-scout"],
        "confidence_boost": 0.95,
        "description": "100% WR | PF: inf | Equity Quality-Minus-Junk + RS Breakout Scout"
    },
    {
        "name": "golden_combo_forex_rsi_ema",
        "asset_class": "forex",
        "strategies": ["forex-rsi-ema-scout", "forex_rsi2_mean_reversion"],
        "confidence_boost": 0.85,
        "description": "66.7% WR | PF: 4.70 | Forex RSI/EMA Scout + RSI2 Mean Reversion"
    },
    {
        "name": "golden_combo_commodity_tsmom",
        "asset_class": "commodity",
        "strategies": ["cta_cross_asset_tsmom", "futures_momentum"],
        "confidence_boost": 0.80,
        "description": "60.0% WR | PF: 13.55 | Commodity CTA TSMOM + Futures Momentum"
    },
    {
        "name": "golden_combo_crypto_choppiness_quan",
        "asset_class": "crypto",
        "strategies": ["crypto_choppiness_regime_switch_v1", "quan_engine"],
        "confidence_boost": 0.85,
        "description": "66.7% WR | PF: 6.61 | Crypto Choppiness Regime + Quan Engine"
    }
]

# Hardcoded paths
ENGINE_DIR = Path(__file__).resolve().parent
ACTIVE_PICKS_PATH = ENGINE_DIR / "data" / "active_picks.json"

def run_golden_combo_consensus(active_picks: list) -> list:
    """
    Scans active picks for any symbols that have overlapping strategies 
    matching our empirical golden combinations.
    Returns a list of NEW consensus picks.
    """
    # Group active picks by symbol and direction
    grouped = {}
    for p in active_picks:
        sym = p.get("symbol")
        dir_ = p.get("direction")
        strat = p.get("strategy")
        if not sym or not dir_ or not strat:
            continue
            
        key = (sym, dir_)
        if key not in grouped:
            grouped[key] = []
        grouped[key].append(p)
        
    new_picks = []
    
    for (sym, dir_), picks in grouped.items():
        # Get set of all active strategies for this symbol+direction
        active_strats = {p["strategy"] for p in picks}
        
        for combo in GOLDEN_COMBOS:
            required_strats = set(combo["strategies"])
            
            # If the required strategies are a subset of the active strategies
            if required_strats.issubset(active_strats):
                print(f"[GOLDEN COMBO] Found {combo['name']} on {sym} ({dir_})")
                
                # We need to construct a new pick based on the underlying picks
                # Find the underlying picks for this combo
                combo_picks = [p for p in picks if p["strategy"] in required_strats]
                
                # Take the most conservative TP/SL from the underlying picks
                # For BUY: highest SL, lowest TP
                # For SELL: lowest SL, highest TP
                if dir_.upper() == "BUY":
                    conservative_sl = max((p.get("sl") for p in combo_picks if p.get("sl")), default=0)
                    conservative_tp = min((p.get("tp") for p in combo_picks if p.get("tp")), default=float('inf'))
                else:
                    conservative_sl = min((p.get("sl") for p in combo_picks if p.get("sl")), default=float('inf'))
                    conservative_tp = max((p.get("tp") for p in combo_picks if p.get("tp")), default=0)
                
                # Get the latest entry price
                entry = combo_picks[-1].get("entry", 0)
                
                new_pick = {
                    "symbol": sym,
                    "direction": dir_,
                    "entry": entry,
                    "tp": conservative_tp if conservative_tp != float('inf') else 0,
                    "sl": conservative_sl if conservative_sl != float('inf') else 0,
                    "confidence": combo["confidence_boost"],
                    "strategy": combo["name"],
                    "asset_class": combo["asset_class"],
                    "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "reason": combo["description"],
                    "source_system": "golden_combo_engine",
                    "underlying_picks": combo["strategies"]
                }
                new_picks.append(new_pick)
                
    return new_picks

def merge_into_active_picks(consensus_picks: list) -> int:
    """Merge golden combo consensus picks into active_picks.json."""
    if not ACTIVE_PICKS_PATH.exists():
        print(f"[GOLDEN COMBO] No active picks found at {ACTIVE_PICKS_PATH}")
        return 0
        
    with open(ACTIVE_PICKS_PATH, "r") as f:
        active_data = json.load(f)
        
    if isinstance(active_data, dict):
        active_picks = active_data.get("picks", [])
        is_dict_format = True
    else:
        active_picks = active_data
        is_dict_format = False
        
    filtered_active_picks = []
    removed_stale = 0
    for pick in active_picks:
        if not isinstance(pick, dict):
            filtered_active_picks.append(pick)
            continue
        strategy = str(pick.get("strategy", "")).strip()
        source_system = str(pick.get("source_system", "")).lower()
        if strategy.startswith("golden_combo_") and source_system == "golden_combo_engine":
            removed_stale += 1
            continue
        filtered_active_picks.append(pick)
    active_picks = filtered_active_picks

    existing_keys = set()
    for pick in active_picks:
        if not isinstance(pick, dict):
            continue
        symbol = str(pick.get("symbol", "")).upper()
        direction = str(pick.get("direction", pick.get("signal_type", ""))).upper()
        if direction in ("BUY", "LONG"):
            direction = "LONG"
        elif direction in ("SELL", "SHORT"):
            direction = "SHORT"
        source = str(pick.get("source_system", "")).lower()
        if symbol and direction:
            existing_keys.add(f"{symbol}_{direction}_{source}")

    merged = 0
    skipped = 0
    for pick in consensus_picks:
        symbol = str(pick.get("symbol", "")).upper()
        direction = str(pick.get("direction", pick.get("signal_type", ""))).upper()
        if direction in ("BUY", "LONG"):
            direction = "LONG"
        elif direction in ("SELL", "SHORT"):
            direction = "SHORT"
        source = str(pick.get("source_system", "")).lower()
        
        key = f"{symbol}_{direction}_{source}"
        if key not in existing_keys:
            active_picks.append(pick)
            existing_keys.add(key)
            merged += 1
        else:
            skipped += 1

    if is_dict_format:
        active_data["picks"] = active_picks
    else:
        active_data = active_picks

    # Save to disk
    with open(ACTIVE_PICKS_PATH, "w") as f:
        json.dump(active_data, f, indent=2)

    print(f"[GOLDEN COMBO] Removed {removed_stale} stale picks. Merged {merged} new picks (skipped {skipped} dupes).")
    return merged

def main():
    if not ACTIVE_PICKS_PATH.exists():
        print(f"[GOLDEN COMBO] No active picks found at {ACTIVE_PICKS_PATH}")
        return
        
    with open(ACTIVE_PICKS_PATH, "r") as f:
        data = json.load(f)
        
    if isinstance(data, dict):
        active = data.get("picks", [])
    else:
        active = data
        
    print(f"Scanning {len(active)} active picks for golden combos...")
    combos = run_golden_combo_consensus(active)
    
    if combos:
        print(f"\nDiscovered {len(combos)} Golden Combo picks!")
        merge_into_active_picks(combos)
    else:
        print("\nNo golden combos currently active.")
        # Make sure to run merge to remove stale ones if they no longer meet consensus
        merge_into_active_picks([])

if __name__ == "__main__":
    main()
