"""Fix active_picks.json: populate trust_tier, remove killed strategies, resolve direction conflicts."""
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
PICKS_PATH = os.path.join(BASE, "alpha_engine", "data", "active_picks.json")
WHITELIST_PATH = os.path.join(BASE, "alpha_engine", "data", "core_whitelist.json")
PERF_PATH = os.path.join(BASE, "alpha_engine", "data", "strategy_performance.json")

# Load data
with open(PICKS_PATH, "r", encoding="utf-8") as f:
    picks = json.load(f)
with open(WHITELIST_PATH, "r", encoding="utf-8") as f:
    whitelist = json.load(f)
with open(PERF_PATH, "r", encoding="utf-8") as f:
    perf = json.load(f)

core_set = set(whitelist.get("core_strategies", []))
incubator_set = set(whitelist.get("incubator_strategies", []))
kill_set = set(whitelist.get("kill_list", []))

print(f"Loaded {len(picks)} active picks")
print(f"Core: {len(core_set)}, Incubator: {len(incubator_set)}, Kill list: {len(kill_set)}")

# --- FIX 2: Remove killed strategies ---
killed_strategies = {"yahoo_analyst_consensus", "ig_contrarian_sentiment", "forex_carry_momentum"}
before_count = len(picks)
removed = [p for p in picks if p.get("strategy") in killed_strategies]
picks = [p for p in picks if p.get("strategy") not in killed_strategies]
print(f"\nFIX 2a: Removed {before_count - len(picks)} picks from killed strategies:")
for r in removed:
    print(f"  - {r['strategy']} :: {r['symbol']} ({r['direction']}, conf={r.get('confidence')})")

# --- FIX 2b: Resolve USDJPY direction conflicts (keep higher confidence) ---
usdjpy_picks = [p for p in picks if p.get("symbol") == "USDJPY=X"]
if len(usdjpy_picks) > 1:
    # Group by direction
    longs = [p for p in usdjpy_picks if p.get("direction") == "LONG"]
    shorts = [p for p in usdjpy_picks if p.get("direction") == "SHORT"]
    if longs and shorts:
        # Keep highest confidence from each direction, remove the lower direction group
        best_long = max(longs, key=lambda p: p.get("confidence", 0))
        best_short = max(shorts, key=lambda p: p.get("confidence", 0))
        if best_long.get("confidence", 0) >= best_short.get("confidence", 0):
            # Remove all shorts
            short_ids = {p["id"] for p in shorts}
            picks = [p for p in picks if p["id"] not in short_ids]
            print(f"\nFIX 2b: USDJPY conflict - kept LONG (conf={best_long.get('confidence')}), removed {len(shorts)} SHORT(s)")
        else:
            long_ids = {p["id"] for p in longs}
            picks = [p for p in picks if p["id"] not in long_ids]
            print(f"\nFIX 2b: USDJPY conflict - kept SHORT (conf={best_short.get('confidence')}), removed {len(longs)} LONG(s)")
    else:
        print(f"\nFIX 2b: USDJPY has {len(usdjpy_picks)} picks but no LONG/SHORT conflict")
else:
    print(f"\nFIX 2b: USDJPY has {len(usdjpy_picks)} pick(s) - no conflict")

# --- FIX 1: Populate trust_tier ---
tier_counts = {}
for pick in picks:
    strategy = pick.get("strategy", "")

    # Check kill list first (shouldn't be here after FIX 2, but safety)
    if strategy in kill_set:
        pick["trust_tier"] = "KILL"
    # Check core
    elif strategy in core_set:
        pick["trust_tier"] = "PROVEN"
    # Check incubator
    elif strategy in incubator_set:
        pick["trust_tier"] = "INCUBATOR"
    # Check performance data
    elif strategy in perf:
        sp = perf[strategy]
        trades = sp.get("closed_picks", 0)
        wr = sp.get("win_rate", 0)
        if trades >= 10:
            if wr >= 0.50:
                pick["trust_tier"] = "TRUSTED"
            else:
                pick["trust_tier"] = "PROBATION"
        else:
            pick["trust_tier"] = "UNPROVEN"
    else:
        pick["trust_tier"] = "UNPROVEN"

    tier = pick["trust_tier"]
    tier_counts[tier] = tier_counts.get(tier, 0) + 1

print(f"\nFIX 1: Trust tier distribution (before KILL removal):")
for tier, count in sorted(tier_counts.items()):
    print(f"  {tier}: {count}")

# Remove any remaining KILL-tier picks (strategies on kill_list that slipped through)
kill_remaining = [p for p in picks if p.get("trust_tier") == "KILL"]
if kill_remaining:
    print(f"\nRemoving {len(kill_remaining)} additional KILL-list picks:")
    for p in kill_remaining:
        print(f"  - {p['strategy']} :: {p['symbol']} ({p['direction']})")
    picks = [p for p in picks if p.get("trust_tier") != "KILL"]

# Final tier distribution
final_counts = {}
for p in picks:
    t = p.get("trust_tier", "UNKNOWN")
    final_counts[t] = final_counts.get(t, 0) + 1
print(f"\nFinal trust tier distribution:")
for tier, count in sorted(final_counts.items()):
    print(f"  {tier}: {count}")

# Save
with open(PICKS_PATH, "w", encoding="utf-8") as f:
    json.dump(picks, f, indent=2, ensure_ascii=False)

print(f"\nSaved {len(picks)} picks to {PICKS_PATH}")
