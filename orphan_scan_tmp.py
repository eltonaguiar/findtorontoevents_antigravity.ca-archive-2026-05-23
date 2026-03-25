import json, os, re
from pathlib import Path

ROOT = Path(".")

# Build set of all paths consumed by dashboard_generator.py JSON_PICK_SOURCES
dashboard_sources = set([
    "alpha_engine/data/active_picks.json",
    "alpha_engine/data/closed_picks.json",
    "battleground/data/active_picks.json",
    "battleground/data/closed_picks.json",
    "mercury2/data/active_picks.json",
    "mercury2/data/closed_picks.json",
    "paper_trading/data/active_picks.json",
    "paper_trading/data/closed_picks.json",
    "ml_battleground/system_a_filter/data/active_picks.json",
    "ml_battleground/system_a_filter/data/closed_picks.json",
    "ml_battleground/system_b_regime/data/active_picks.json",
    "ml_battleground/system_b_regime/data/closed_picks.json",
    "ml_battleground/system_c_deeplearn/data/active_picks.json",
    "ml_battleground/system_c_deeplearn/data/closed_picks.json",
    "ml_battleground/system_d_carry/data/active_picks.json",
    "ml_battleground/system_d_carry/data/closed_picks.json",
    "ml_battleground/system_e_momentum/data/active_picks.json",
    "ml_battleground/system_e_momentum/data/closed_picks.json",
    "ml_battleground/system_f_clawsofdoom/data/active_picks.json",
    "ml_battleground/system_f_clawsofdoom/data/closed_picks.json",
    "ml_battleground/ensemble_data/active_picks.json",
    "ml_battleground/ensemble_data/closed_picks.json",
    "breakout_arena/approach_a_sr_breakout/data/active_picks.json",
    "breakout_arena/approach_a_sr_breakout/data/closed_picks.json",
    "breakout_arena/approach_b_ml_breakout/data/active_picks.json",
    "breakout_arena/approach_b_ml_breakout/data/closed_picks.json",
    "breakout_arena/approach_c_spike_reverse/data/active_picks.json",
    "breakout_arena/approach_c_spike_reverse/data/closed_picks.json",
    "crypto_signal_engine/data/active_picks.json",
    "crypto_signal_engine/data/closed_picks.json",
    "coinglass_strategies/data/active_picks.json",
    "crypto_ml_edge/data/active_picks.json",
    "rl_agent/data/active_picks.json",
    "rl_agent/data/closed_picks.json",
    "genome/data/universal_picks.json",
    "genome/data/gp_active_picks.json",
    "genome/data/ae_active_picks.json",
    "genome/data/mape_active_picks.json",
    "genome/data/ensemble_active_picks.json",
    "genome/data/neat_active_picks.json",
    "genome/data/hyperparam_active_picks.json",
    "genome/data/failure_evolved_picks.json",
    "genome/data/momentum_active_picks.json",
    "genome/data/multitf_active_picks.json",
    "genome/data/contrarian_active_picks.json",
    "genome/data/macd_mutation_picks.json",
    "genome/data/mutation_lab_picks.json",
    "genome/data/pumpwatch_mutation_picks.json",
    "genome/data/signal_engine_mutation_picks.json",
    "genome/data/dna_winner_picks.json",
    "genome/data/battleground_mutation_picks.json",
    "genome/data/revival_all_picks.json",
    "genome/data/revival_battleground_picks.json",
    "genome/data/revival_breakout_a_pure_sr_picks.json",
    "genome/data/revival_breakout_b_ml_picks.json",
    "genome/data/revival_crypto_signal_engine_picks.json",
    "genome/data/revival_kimi_riseoftheclaw_picks.json",
    "genome/data/revival_mercury2_picks.json",
    "genome/data/revival_paper_trading_picks.json",
    "predictions/data/active_predictions.json",
    "cross_aggregation/data/super_signals.json",
    "regime_terminal/data/active_signals.json",
    "ml_crypto_predictor/enhanced_models/live_picks/active_picks.json",
    "ml_crypto_predictor/enhanced_models/live_picks/closed_picks.json",
    "riseoftheclaw/data/active_picks.json",
    "crypto_gainer_ml/tracker/live_picks.json",
    "ml_battleground/abc_forward_test/data/approach_a_picks.json",
    "ml_battleground/abc_forward_test/data/approach_b_picks.json",
    "ml_battleground/abc_forward_test/data/approach_c_picks.json",
    "data/fc_crypto_pro_picks.json",
    "data/aggregated_picks.json",
    "signal_aggregator/data/master_picks_tracker.json",
    "KIMI_RISEOFTHECLAW/data/live_signals_now.json",
    "riseoftheclaw/data/signal_tracking.json",
    "data/goldmine/unified_picks.json",
    "incubator/agents/claude_code_01/data/gainer_scores_latest.json",
    "STOCKS/competition/competition-crypto.json",
    "STOCKS/competition/competition-forex.json",
    "STOCKS/competition/competition-penny_stocks.json",
    "STOCKS/competition/competition-meme_coins.json",
    "KIMI_RISEOFTHECLAW/data/active_picks.json",
    "STOCKS/competition/forward_picks.json",
    "STOCKS/competition/fast_forward_picks.json",
    "mercury2/mercury2_fast_picks.json",
    "claude_gainer_ml/tracker/claude_live_picks.json",
])

# Also add universal_pick_resolver extra sources
resolver_extra = set([
    "KIMI_CLAW_RESEARCH_FEB162026/data/active_picks.json",
    "deploy_riseoftheclaw/riseoftheclaw/data/active_picks.json",
    "battleground/data/incubator_signals.json",
    "ml_battleground/ensemble_data/agreement_alpha_picks.json",
    "battleground/data/chatgpt_combined_signals.json",
    "battleground/data/luxalgo_active_picks.json",
    "data/meme_scanner_active.json",
    "data/spike_trader_active.json",
    "audit_trail/data/prop_firm_picks.json",
    "alpha_engine/data/active_picks_fast.json",
    "multi_asset/data/active_picks.json",
    "multi_asset/data/institutional_picks.json",
    "rapid_fire_data/active_picks.json",
    "data/goldmine/stock_picks.json",
    "data/goldmine/meme_winners.json",
    "ml_crypto_predictor/enhanced_models/live_picks/archive_v1.2/active_picks.json",
    "signals_database.json",
    "incubator/backtest_results/forward_signals.json",
    "audit_dashboard/data/ai_challenge_claude_active_picks.json",
    "audit_dashboard/data/ai_challenge_grok_active_picks.json",
    "audit_dashboard/data/ai_challenge_kimi_moonshot_active_picks.json",
    "audit_dashboard/data/ai_challenge_antigravity_active_picks.json",
    "audit_dashboard/data/ai_challenge_mercury_active_picks.json",
    "audit_dashboard/data/ai_challenge_predictable_active_picks.json",
    "audit_dashboard/data/ai_challenge_scanner_active_picks.json",
    "proven_strategies/data/proven_strategy_picks.json",
    "quan_engine/data/active_signals.json",
    "claude_gainer_ml/tracker/short_term_active.json",
    "genome/data/mega_mutation_picks.json",
    "battleground/data/luxalgo_closed_picks.json",
    "audit_dashboard/data/forex_futures_picks.json",
])
resolver_sources = dashboard_sources | resolver_extra

# Find ALL candidate JSON files
patterns = ["*picks*.json", "*signals*.json", "*predictions*.json", "*active*.json", "*closed*.json", "*forward*.json"]
all_pick_files = set()
for p in patterns:
    for f in ROOT.rglob(p):
        fp = str(f)
        if ".git" in fp or "node_modules" in fp or "package-lock" in fp:
            continue
        rel = str(f.relative_to(ROOT)).replace("\\", "/")
        all_pick_files.add(rel)

# Also data dirs
for f in ROOT.rglob("data/*.json"):
    fp = str(f)
    if ".git" in fp or "node_modules" in fp:
        continue
    rel = str(f.relative_to(ROOT)).replace("\\", "/")
    all_pick_files.add(rel)

def is_pick_data(filepath):
    try:
        size = os.path.getsize(filepath)
        if size < 5:
            return None
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read(500000)
        data = json.loads(raw)
    except:
        return None
    items = []
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        for key in ["picks", "activePicks", "active_picks", "signals", "predictions", "open_trades", "results"]:
            if key in data and isinstance(data[key], (list, dict)):
                v = data[key]
                items = v if isinstance(v, list) else list(v.values()) if isinstance(v, dict) else []
                break
        if not items and any(k in data for k in ["symbol", "direction", "entry_price"]):
            items = [data]
    has_symbol = False
    has_entry = False
    latest_ts = ""
    for item in items[:100]:
        if not isinstance(item, dict):
            continue
        keys = set(item.keys())
        if keys & {"symbol", "pair", "ticker", "asset"}:
            has_symbol = True
        if keys & {"entry_price", "entryPrice", "entry", "price", "entry_value"}:
            has_entry = True
        for tk in ["timestamp", "created_at", "generated_at", "date", "scan_time", "opened_at"]:
            if tk in item:
                ts = str(item[tk])
                if ts > latest_ts:
                    latest_ts = ts
    count = len(items)
    if has_symbol and has_entry and count > 0:
        return {"count": count, "latest_ts": latest_ts[:19] if latest_ts else "N/A", "size_kb": round(size/1024, 1)}
    return None

# Build reference map
ref_map = {}
for ext_pat in ("**/*.py", "**/*.yml", "**/*.yaml"):
    for f in ROOT.glob(ext_pat):
        fp = str(f)
        if ".git" in fp or "node_modules" in fp:
            continue
        try:
            content = f.read_text(encoding="utf-8", errors="ignore")
        except:
            continue
        rel_src = str(f.relative_to(ROOT)).replace("\\", "/")
        for m in re.finditer(r'["\x27]([\w/\\_.-]+\.json)["\x27]', content):
            jpath = m.group(1).replace("\\", "/").lstrip("./")
            if jpath not in ref_map:
                ref_map[jpath] = set()
            ref_map[jpath].add(rel_src)

# Classify
orphans = []
integrated = []

for rel in sorted(all_pick_files):
    # Skip incubator timestamped forward_matches files (automated output, not pick data per se)
    if "incubator/backtest_results/forward_matches_" in rel:
        continue
    fp = ROOT / rel
    info = is_pick_data(str(fp))
    if not info:
        continue
    in_dashboard = rel in dashboard_sources
    in_resolver = rel in resolver_sources
    basename = os.path.basename(rel)
    refs_full = ref_map.get(rel, set())
    refs_base = ref_map.get(basename, set())
    all_refs = refs_full | refs_base
    is_orphan = not in_dashboard and not in_resolver and len(all_refs) == 0
    entry = {
        "path": rel,
        "count": info["count"],
        "latest_ts": info["latest_ts"],
        "size_kb": info["size_kb"],
        "in_dashboard": in_dashboard,
        "in_resolver": in_resolver,
        "ref_count": len(all_refs),
        "refs": sorted(all_refs)[:5],
        "is_orphan": is_orphan,
    }
    if is_orphan:
        orphans.append(entry)
    else:
        integrated.append(entry)

print("=" * 100)
print(f"ORPHAN PAYLOAD SCAN RESULTS — {len(orphans) + len(integrated)} pick-like JSON files analyzed")
print(f"Integrated (referenced): {len(integrated)}")
print(f"ORPHAN (unreferenced): {len(orphans)}")
print("=" * 100)

# Sort orphans by size descending to show biggest data losses first
orphans.sort(key=lambda x: -x["size_kb"])

print("\n### TRUE ORPHANS — pick data NOT referenced by any .py or .yml ###\n")
total_orphan_kb = sum(o["size_kb"] for o in orphans)
total_orphan_items = sum(o["count"] for o in orphans)
print(f"Total orphan data: {total_orphan_items} items across {len(orphans)} files ({total_orphan_kb:.0f} KB)\n")

for o in orphans:
    stale = ""
    if o["latest_ts"] != "N/A" and o["latest_ts"] < "2026-03":
        stale = " [STALE]"
    elif o["latest_ts"] == "N/A":
        stale = " [NO-TS]"
    print(f"  {o['path']}")
    print(f"    {o['count']:>5} items | {o['latest_ts']:>19} | {o['size_kb']:>8.1f} KB{stale}")

print("\n### INTEGRATED — referenced by dashboard_generator, resolver, or other scripts ###\n")
for i in sorted(integrated, key=lambda x: x["path"]):
    markers = []
    if i["in_dashboard"]:
        markers.append("DASH")
    if i["in_resolver"]:
        markers.append("RESV")
    if i["ref_count"] > 0:
        markers.append(f"refs={i['ref_count']}")
    print(f"  [{','.join(markers)}] {i['path']} ({i['count']} items)")
