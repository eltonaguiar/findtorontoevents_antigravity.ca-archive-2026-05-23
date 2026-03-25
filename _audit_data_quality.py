import json
import sys
from datetime import datetime, timezone, timedelta
from collections import Counter, defaultdict

def load_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)

base = "E:/findtorontoevents_antigravity.ca"
now = datetime.now(timezone.utc)

print("=" * 80)
print("  COMPREHENSIVE DATA QUALITY AUDIT - " + now.strftime("%Y-%m-%d %H:%M UTC"))
print("=" * 80)

# ============================================================
# 1. ACTIVE PICKS
# ============================================================
print("\n" + "=" * 80)
print("  1. ACTIVE PICKS (alpha_engine/data/active_picks.json)")
print("=" * 80)

active = load_json(f"{base}/alpha_engine/data/active_picks.json")
print(f"\nTotal active picks: {len(active)}")

# Load kill list
whitelist = load_json(f"{base}/alpha_engine/data/core_whitelist.json")
kill_list = set(whitelist.get("kill_list", []))

# Missing fields
missing_symbol = [p for p in active if not p.get("symbol")]
missing_direction = [p for p in active if not p.get("direction")]
missing_confidence = [p for p in active if p.get("confidence") is None]
missing_entry = [p for p in active if p.get("entry_price") is None]

print(f"\nMissing symbol: {len(missing_symbol)}")
print(f"Missing direction: {len(missing_direction)}")
print(f"Missing confidence: {len(missing_confidence)}")
print(f"Missing entry_price: {len(missing_entry)}")
if missing_symbol or missing_direction or missing_entry:
    print("  *** RED FLAG: Missing critical fields! ***")

# Killed strategies still present
killed_active = []
for p in active:
    strat = p.get("strategy", "")
    if strat in kill_list:
        killed_active.append(strat)
    for prefix in ["alpha_engine::", "alpha_engine_fast::"]:
        if prefix + strat in kill_list:
            killed_active.append(f"{prefix}{strat}")
if killed_active:
    print(f"\n*** RED FLAG: {len(killed_active)} picks from KILLED strategies still active! ***")
    for s in sorted(set(killed_active)):
        count = killed_active.count(s)
        print(f"  - {s} ({count}x)")
else:
    print(f"\nKilled strategies present: 0 (OK)")

# SHORTs
shorts = [p for p in active if p.get("direction") == "SHORT"]
if shorts:
    print(f"\n*** RED FLAG: {len(shorts)} SHORT picks found (should be blocked)! ***")
    for s in shorts:
        print(f"  - {s['symbol']} via {s['strategy']}")
else:
    print(f"SHORT picks: 0 (OK)")

# Elite grade distribution
tiers = Counter(p.get("elite_grade", "UNKNOWN") for p in active)
print(f"\nElite grade distribution:")
for t in sorted(tiers.keys()):
    print(f"  {t}: {tiers[t]}")

# Confidence distribution
conf_buckets = {"0-0.3": 0, "0.3-0.5": 0, "0.5-0.7": 0, "0.7-0.9": 0, "0.9-1.0": 0, "null": 0}
for p in active:
    c = p.get("confidence")
    if c is None:
        conf_buckets["null"] += 1
    elif c < 0.3:
        conf_buckets["0-0.3"] += 1
    elif c < 0.5:
        conf_buckets["0.3-0.5"] += 1
    elif c < 0.7:
        conf_buckets["0.5-0.7"] += 1
    elif c < 0.9:
        conf_buckets["0.7-0.9"] += 1
    else:
        conf_buckets["0.9-1.0"] += 1
print(f"\nConfidence distribution:")
for k, v in conf_buckets.items():
    print(f"  {k}: {v}")

# Asset class distribution
cats = Counter(p.get("category", "unknown") for p in active)
print(f"\nAsset class distribution:")
for c in sorted(cats.keys()):
    print(f"  {c}: {cats[c]}")

# Duplicate symbol+direction+strategy
seen = Counter()
for p in active:
    key = (p.get("symbol"), p.get("direction"), p.get("strategy"))
    seen[key] += 1
dupes = {k: v for k, v in seen.items() if v > 1}
if dupes:
    print(f"\n*** RED FLAG: {len(dupes)} duplicate symbol+direction+strategy combos! ***")
    for k, v in dupes.items():
        print(f"  {k}: {v} instances")
else:
    print(f"\nDuplicate combos: 0 (OK)")

# Stale picks (> 7 days old)
stale = []
for p in active:
    ed = p.get("entry_date")
    if ed:
        try:
            entry_dt = datetime.strptime(ed[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
            age = (now - entry_dt).days
            if age > 7:
                stale.append((p.get("symbol"), p.get("strategy"), ed, age))
        except:
            pass
if stale:
    print(f"\n*** WARNING: {len(stale)} stale picks (>7 days old)! ***")
    for sym, strat, ed, age in sorted(stale, key=lambda x: -x[3])[:10]:
        print(f"  {sym} ({strat}) - entry {ed}, {age} days old")
else:
    print(f"\nStale picks (>7 days): 0 (OK)")

# ============================================================
# 2. CLOSED PICKS
# ============================================================
print("\n" + "=" * 80)
print("  2. CLOSED PICKS (alpha_engine/data/closed_picks.json)")
print("=" * 80)

closed = load_json(f"{base}/alpha_engine/data/closed_picks.json")
print(f"\nTotal closed picks: {len(closed)}")

wins = [p for p in closed if p.get("status") == "WON"]
losses = [p for p in closed if p.get("status") == "LOST"]
other = [p for p in closed if p.get("status") not in ("WON", "LOST")]
print(f"WON: {len(wins)}, LOST: {len(losses)}, OTHER: {len(other)}")
if other:
    other_statuses = Counter(p.get("status", "null") for p in other)
    print(f"  Other statuses: {dict(other_statuses)}")

if len(closed) > 0:
    wr = len(wins) / len(closed) * 100
    print(f"Overall WR: {wr:.1f}%")

# WR by asset class
by_cat = defaultdict(lambda: {"w": 0, "t": 0})
for p in closed:
    cat = p.get("category", "unknown")
    by_cat[cat]["t"] += 1
    if p.get("status") == "WON":
        by_cat[cat]["w"] += 1
print(f"\nWR by asset class:")
for cat in sorted(by_cat.keys()):
    d = by_cat[cat]
    wr_cat = d["w"] / d["t"] * 100 if d["t"] > 0 else 0
    print(f"  {cat}: {wr_cat:.1f}% ({d['w']}/{d['t']})")

# WR trend
def wr_of_last_n(picks, n):
    recent = picks[-n:] if len(picks) >= n else picks
    if not recent:
        return None
    w = sum(1 for p in recent if p.get("status") == "WON")
    return w / len(recent) * 100

closed_sorted = sorted(closed, key=lambda p: p.get("exit_date", "") or "")
wr50 = wr_of_last_n(closed_sorted, 50)
wr100 = wr_of_last_n(closed_sorted, 100)
wr_all = wr_of_last_n(closed_sorted, len(closed_sorted))
print(f"\nWR trend:")
if wr50 is not None: print(f"  Last 50:  {wr50:.1f}%")
if wr100 is not None: print(f"  Last 100: {wr100:.1f}%")
if wr_all is not None: print(f"  All-time: {wr_all:.1f}%")

# pnl_pct = 0 or null
zero_pnl = [p for p in closed if p.get("pnl_pct") == 0 or p.get("pnl_pct") is None]
if zero_pnl:
    print(f"\n*** WARNING: {len(zero_pnl)} closed picks with pnl_pct=0 or null ***")
    reasons = Counter(p.get("exit_reason", "?") for p in zero_pnl)
    for r, c in reasons.most_common(10):
        print(f"  exit_reason={r}: {c}")
else:
    print(f"\npnl_pct=0 or null: 0 (OK)")

# Exit reasons distribution
exit_reasons = Counter(p.get("exit_reason", "UNKNOWN") for p in closed)
print(f"\nExit reason distribution:")
for r, c in exit_reasons.most_common():
    print(f"  {r}: {c}")

# ============================================================
# 3. SMART PICKS
# ============================================================
print("\n" + "=" * 80)
print("  3. SMART PICKS (alpha_engine/data/smart_picks.json)")
print("=" * 80)

smart = load_json(f"{base}/alpha_engine/data/smart_picks.json")
gen_at = smart.get("generated_at", "UNKNOWN")
print(f"\nGenerated at: {gen_at}")

try:
    gen_dt = datetime.fromisoformat(gen_at)
    age_min = (now - gen_dt).total_seconds() / 60
    if age_min > 120:
        print(f"*** RED FLAG: Smart picks are {age_min:.0f} min old (>2h stale)! ***")
    else:
        print(f"Age: {age_min:.0f} min (OK)")
except:
    print("Could not parse generated_at timestamp")

all_smart = []
for tier in ["scalp_picks", "swing_picks", "position_picks"]:
    picks = smart.get(tier, [])
    all_smart.extend(picks)
    print(f"\n{tier}: {len(picks)}")
    for p in picks:
        strat = p.get("strategy", "")
        ml_comp = p.get("ml_composite", "N/A")
        flag = " *** MISSING STRATEGY ***" if not strat else ""
        print(f"  {p.get('symbol')} {p.get('direction')} score={p.get('smart_score')} ml_composite={ml_comp} strat={strat}{flag}")

print(f"\nTotal smart picks: {len(all_smart)}")
missing_strat_picks = [p for p in all_smart if not p.get("strategy")]
if missing_strat_picks:
    print(f"*** RED FLAG: {len(missing_strat_picks)} smart picks with missing strategy! ***")

composites = [p.get("ml_composite") for p in all_smart if p.get("ml_composite") is not None]
if composites:
    print(f"\nML composite range: {min(composites):.4f} - {max(composites):.4f}")
    print(f"ML composite avg: {sum(composites)/len(composites):.4f}")
    outliers = [c for c in composites if c > 1.0 or c < 0.0]
    if outliers:
        print(f"*** RED FLAG: {len(outliers)} ML composites outside [0,1] range! ***")

# ============================================================
# 4. COPY TRADER INTEL
# ============================================================
print("\n" + "=" * 80)
print("  4. COPY TRADER INTEL (copy_trader_intel/data/active_picks.json)")
print("=" * 80)

copy_picks = load_json(f"{base}/copy_trader_intel/data/active_picks.json")
print(f"\nTotal copy trader picks: {len(copy_picks)}")

open_copy = [p for p in copy_picks if p.get("status") == "OPEN"]
closed_copy = [p for p in copy_picks if p.get("status") in ("WON", "LOST")]
print(f"OPEN: {len(open_copy)}, Closed: {len(closed_copy)}")

sources = Counter(p.get("source_system", "unknown") for p in copy_picks)
print(f"\nSource distribution:")
for s, c in sources.most_common():
    print(f"  {s}: {c}")

strats = Counter(p.get("strategy", "unknown") for p in copy_picks)
print(f"\nStrategy distribution (top 10):")
for s, c in strats.most_common(10):
    print(f"  {s}: {c}")

forex_copy = [p for p in copy_picks if p.get("category") == "forex"]
print(f"\nForex picks: {len(forex_copy)}")

won_copy = [p for p in closed_copy if p.get("status") == "WON"]
lost_copy = [p for p in closed_copy if p.get("status") == "LOST"]
if closed_copy:
    print(f"Copy trader WR: {len(won_copy)}/{len(closed_copy)} = {len(won_copy)/len(closed_copy)*100:.1f}%")

# ============================================================
# 5. STRATEGY PERFORMANCE
# ============================================================
print("\n" + "=" * 80)
print("  5. STRATEGY PERFORMANCE (alpha_engine/data/strategy_performance.json)")
print("=" * 80)

perf = load_json(f"{base}/alpha_engine/data/strategy_performance.json")
print(f"\nTotal strategies tracked: {len(perf)}")

qualified = {k: v for k, v in perf.items() if v.get("closed_picks", 0) >= 10}
print(f"Strategies with 10+ trades: {len(qualified)}")

if qualified:
    top5 = sorted(qualified.items(), key=lambda x: x[1].get("win_rate", 0), reverse=True)[:5]
    print(f"\nTop 5 by WR (min 10 trades):")
    for name, data in top5:
        wr = data.get("win_rate", 0) * 100
        trades = data.get("closed_picks", 0)
        pf = data.get("profit_factor", 0)
        flag = " *** SUSPICIOUSLY HIGH ***" if wr > 80 else ""
        print(f"  {name}: WR={wr:.1f}% trades={trades} PF={pf:.2f}{flag}")

    bot5 = sorted(qualified.items(), key=lambda x: x[1].get("win_rate", 0))[:5]
    print(f"\nBottom 5 by WR (min 10 trades):")
    for name, data in bot5:
        wr = data.get("win_rate", 0) * 100
        trades = data.get("closed_picks", 0)
        pf = data.get("profit_factor", 0)
        total_pnl = data.get("total_pnl_pct", 0)
        print(f"  {name}: WR={wr:.1f}% trades={trades} PF={pf:.2f} totalPnL={total_pnl*100:.1f}%")

# FETUSDT/RENDERUSDT check
print(f"\nFETUSDT/RENDERUSDT strategy check:")
found_inflated = False
for name, data in perf.items():
    if "FET" in name.upper() or "RENDER" in name.upper():
        wr = data.get("win_rate", 0) * 100
        trades = data.get("closed_picks", 0)
        pf = data.get("profit_factor", 0)
        flag = ""
        if wr > 85 and trades >= 10:
            flag = " *** RED FLAG: INFLATED ***"
            found_inflated = True
        print(f"  {name}: WR={wr:.1f}% trades={trades} PF={pf:.2f}{flag}")

# ============================================================
# SUMMARY
# ============================================================
print("\n" + "=" * 80)
print("  AUDIT SUMMARY")
print("=" * 80)

red_flags = []
warnings = []

if missing_symbol or missing_direction or missing_entry:
    red_flags.append("Missing critical fields in active picks")
if killed_active:
    red_flags.append(f"{len(killed_active)} picks from KILLED strategies still in active picks")
if shorts:
    red_flags.append(f"{len(shorts)} SHORT picks found (should be blocked)")
if missing_strat_picks:
    red_flags.append(f"{len(missing_strat_picks)} smart picks with missing strategy")
if zero_pnl:
    warnings.append(f"{len(zero_pnl)} closed picks with pnl_pct=0 or null")
if stale:
    warnings.append(f"{len(stale)} stale active picks (>7 days old)")
if dupes:
    red_flags.append(f"{len(dupes)} duplicate combos in active picks")

for name, data in perf.items():
    if ("FET" in name.upper() or "RENDER" in name.upper()) and data.get("win_rate", 0) > 0.85 and data.get("closed_picks", 0) >= 10:
        red_flags.append(f"Inflated stats: {name} WR={data['win_rate']*100:.0f}% on {data['closed_picks']} trades")

try:
    gen_dt = datetime.fromisoformat(smart.get("generated_at", ""))
    if (now - gen_dt).total_seconds() / 60 > 120:
        warnings.append(f"Smart picks stale ({(now-gen_dt).total_seconds()/60:.0f} min old)")
except:
    pass

# Check WR trend degradation
if wr50 is not None and wr_all is not None and wr50 < wr_all - 10:
    warnings.append(f"WR degrading: last 50 = {wr50:.1f}% vs all-time = {wr_all:.1f}%")

print(f"\nRED FLAGS ({len(red_flags)}):")
if red_flags:
    for f in red_flags:
        print(f"  [RED FLAG] {f}")
else:
    print("  None")

print(f"\nWARNINGS ({len(warnings)}):")
if warnings:
    for w in warnings:
        print(f"  [WARNING] {w}")
else:
    print("  None")

print(f"\n{'='*80}")
print("  END OF AUDIT")
print(f"{'='*80}")
