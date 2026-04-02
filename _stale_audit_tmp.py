#!/usr/bin/env python3
"""Temporary script to audit stale signal systems. Delete after use."""
import json, os, sys
from datetime import datetime, timezone, timedelta

os.chdir(os.path.dirname(os.path.abspath(__file__)))

sources = [
    ("alpha_engine", "alpha_engine/data/active_picks.json"),
    ("battleground", "battleground/data/active_picks.json"),
    ("mercury2", "mercury2/data/active_picks.json"),
    ("paper_trading", "paper_trading/data/active_picks.json"),
    ("ml_bg_system_a", "ml_battleground/system_a_filter/data/active_picks.json"),
    ("ml_bg_system_b", "ml_battleground/system_b_regime/data/active_picks.json"),
    ("ml_bg_system_c", "ml_battleground/system_c_deeplearn/data/active_picks.json"),
    ("ml_bg_system_d", "ml_battleground/system_d_carry/data/active_picks.json"),
    ("ml_bg_system_e", "ml_battleground/system_e_momentum/data/active_picks.json"),
    ("ml_bg_system_f", "ml_battleground/system_f_clawsofdoom/data/active_picks.json"),
    ("ml_bg_ensemble", "ml_battleground/ensemble_data/active_picks.json"),
    ("breakout_a_sr", "breakout_arena/approach_a_sr_breakout/data/active_picks.json"),
    ("breakout_b_ml", "breakout_arena/approach_b_ml_breakout/data/active_picks.json"),
    ("breakout_c_spike", "breakout_arena/approach_c_spike_reverse/data/active_picks.json"),
    ("crypto_signal_engine", "crypto_signal_engine/data/active_picks.json"),
    ("coinglass", "coinglass_strategies/data/active_picks.json"),
    ("crypto_ml_edge", "crypto_ml_edge/data/active_picks.json"),
    ("rl_agent", "rl_agent/data/active_picks.json"),
    ("genome", "genome/data/universal_picks.json"),
    ("genetic_programmer", "genome/data/gp_active_picks.json"),
    ("audit_ensemble", "genome/data/ae_active_picks.json"),
    ("mape_evolver", "genome/data/mape_active_picks.json"),
    ("ensemble_evolver", "genome/data/ensemble_active_picks.json"),
    ("neat_neural", "genome/data/neat_active_picks.json"),
    ("hyperparam_dna", "genome/data/hyperparam_active_picks.json"),
    ("failure_evolver", "genome/data/failure_evolved_picks.json"),
    ("momentum_evolver", "genome/data/momentum_active_picks.json"),
    ("multitf_evolver", "genome/data/multitf_active_picks.json"),
    ("contrarian_evolver", "genome/data/contrarian_active_picks.json"),
    ("macd_dna_mutations", "genome/data/macd_mutation_picks.json"),
    ("mutation_lab", "genome/data/mutation_lab_picks.json"),
    ("signal_engine_mutations", "genome/data/signal_engine_mutation_picks.json"),
    ("dna_winner_picks", "genome/data/dna_winner_picks.json"),
    ("battleground_mutations", "genome/data/battleground_mutation_picks.json"),
    ("revival_all", "genome/data/revival_all_picks.json"),
    ("revival_dormant_strategies", "genome/data/revival_dormant_strategies_picks.json"),
    ("revival_battleground", "genome/data/revival_battleground_picks.json"),
    ("revival_breakout_a", "genome/data/revival_breakout_a_pure_sr_picks.json"),
    ("revival_breakout_b", "genome/data/revival_breakout_b_ml_picks.json"),
    ("revival_signal_engine", "genome/data/revival_crypto_signal_engine_picks.json"),
    ("revival_kimi", "genome/data/revival_kimi_riseoftheclaw_picks.json"),
    ("revival_mercury2", "genome/data/revival_mercury2_picks.json"),
    ("revival_paper_trading", "genome/data/revival_paper_trading_picks.json"),
    ("revival_breakout_spike", "genome/data/revival_breakout_spike_picks.json"),
    ("revival_crypto_gainer_ml", "genome/data/revival_crypto_gainer_ml_picks.json"),
    ("revival_ml_system_b_regime", "genome/data/revival_ml_system_b_regime_picks.json"),
    ("revival_ml_system_c_deeplearn", "genome/data/revival_ml_system_c_deeplearn_picks.json"),
    ("trusted_genome", "genome/data/trusted_genome_picks_live.json"),
    ("dna_rapid_fire_mutations", "genome/data/rapid_fire_mutation_picks.json"),
    ("dna_confluence_mutations", "genome/data/confluence_mutation_picks.json"),
    ("predictions", "predictions/data/active_predictions.json"),
    ("super_signals", "cross_aggregation/data/super_signals.json"),
    ("regime_terminal", "regime_terminal/data/active_signals.json"),
    ("ml_crypto_pred", "ml_crypto_predictor/enhanced_models/live_picks/active_picks.json"),
    ("riseoftheclaw", "riseoftheclaw/data/active_picks.json"),
    ("crypto_gainer_ml", "crypto_gainer_ml/tracker/live_picks.json"),
    ("abc_forward_a", "ml_battleground/abc_forward_test/data/approach_a_picks.json"),
    ("abc_forward_b", "ml_battleground/abc_forward_test/data/approach_b_picks.json"),
    ("abc_forward_c", "ml_battleground/abc_forward_test/data/approach_c_picks.json"),
    ("fc_crypto_pro", "data/fc_crypto_pro_picks.json"),
    ("signal_aggregator", "signal_aggregator/data/master_picks_tracker.json"),
    ("kimi_live_signals", "KIMI_RISEOFTHECLAW/data/live_signals_now.json"),
    ("kimi_signal_tracking", "riseoftheclaw/data/signal_tracking.json"),
    ("goldmine_unified", "data/goldmine/unified_picks.json"),
    ("incubator_gainer", "incubator/agents/claude_code_01/data/gainer_scores_latest.json"),
    ("rapid_fire", "rapid_fire_data/active_picks.json"),
    ("claude_gainer_st", "claude_gainer_ml/tracker/short_term_active.json"),
    ("quan_engine", "quan_engine/data/active_signals.json"),
    ("meme_scanner", "data/meme_scanner_active.json"),
    ("live_spike_trader", "data/spike_trader_active.json"),
    ("prop_firm_strategies", "audit_trail/data/prop_firm_picks.json"),
    ("alpha_engine_fast", "alpha_engine/data/active_picks_fast.json"),
    ("multi_asset", "multi_asset/data/active_picks.json"),
    ("multi_asset_institutional", "multi_asset/data/institutional_picks.json"),
    ("incubator_battleground", "battleground/data/incubator_signals.json"),
    ("agreement_alpha", "ml_battleground/ensemble_data/agreement_alpha_picks.json"),
    ("mega_mutation", "genome/data/mega_mutation_picks.json"),
    ("signal_validation", "signals_database.json"),
    ("ml_crypto_pred_v12", "ml_crypto_predictor/enhanced_models/live_picks/archive_v1.2/active_picks.json"),
    ("kimi_claw_research", "KIMI_CLAW_RESEARCH_FEB162026/data/active_picks.json"),
    ("deploy_riseoftheclaw", "deploy_riseoftheclaw/riseoftheclaw/data/active_picks.json"),
    ("forward_signals", "incubator/backtest_results/forward_signals.json"),
    ("luxalgo_filters", "battleground/data/luxalgo_active_picks.json"),
    ("chatgpt_combined", "battleground/data/chatgpt_combined_signals.json"),
    ("ai_challenge_claude", "audit_dashboard/data/ai_challenge_claude_active_picks.json"),
    ("ai_challenge_grok", "audit_dashboard/data/ai_challenge_grok_active_picks.json"),
    ("ai_challenge_kimi_moonshot", "audit_dashboard/data/ai_challenge_kimi_moonshot_active_picks.json"),
    ("ai_challenge_antigravity", "audit_dashboard/data/ai_challenge_antigravity_active_picks.json"),
    ("ai_challenge_mercury", "audit_dashboard/data/ai_challenge_mercury_active_picks.json"),
    ("ai_challenge_predictable", "audit_dashboard/data/ai_challenge_predictable_active_picks.json"),
    ("ai_challenge_scanner", "audit_dashboard/data/ai_challenge_scanner_active_picks.json"),
    ("smart_money", "smart_money/data/active_picks.json"),
    ("kimi_feb172026", "KIMI_FEB172026/data/active_picks.json"),
    ("conviction_picks", "cross_aggregation/data/conviction_picks.json"),
    ("momentum_scalp", "genome/data/momentum_scalp_picks.json"),
    ("asterdex_paper", "trading/data/dashboard_data.json"),
    ("incubator_pipeline", "alpha_engine/data/incubator_report.json"),
    ("meta_strategy", "meta_strategy/data/active_picks.json"),
    ("overnight_mutations", "alpha_engine/data/massive_mutation_results.json"),
    ("contested_picks", "cross_aggregation/data/contested_picks_tracker.json"),
    ("buy_now_analysis", "signal_aggregator/data/pick_tracking.json"),
    ("strategy_health", "strategy_health/data/banned_strategies.json"),
    ("live_position_monitor", "live_monitor/data/position_state.json"),
    ("alpha_engine_daily", "alpha_engine/output/latest_picks.json"),
    ("copy_trader_intel", "copy_trader_intel/data/active_picks.json"),
    ("copy_trader_highscore", "copy_trader_intel/data/highscore_active_picks.json"),
    ("copy_trader_clones", "copy_trader_intel/data/clone_active_picks.json"),
    ("copy_trader_variations", "copy_trader_intel/data/variation_active_picks.json"),
    ("copy_trader_consensus", "copy_trader_intel/data/consensus_active_picks.json"),
    ("proven_strategies", "proven_strategies/data/proven_strategy_picks.json"),
    ("funding_rate_arb", "alpha_engine/data/funding_rate_picks.json"),
    ("btc_breakout", "alpha_engine/data/btc_breakout_picks.json"),
    ("rocket_scanner", "alpha_engine/data/rocket_picks.json"),
    ("short_engine", "alpha_engine/data/short_dominant_picks.json"),
    ("tsmom_strategy", "alpha_engine/data/tsmom_picks.json"),
    ("bbkc_squeeze", "alpha_engine/data/bbkc_squeeze_picks.json"),
    ("maplestax_cbc", "alpha_engine/data/maplestax_picks.json"),
    ("contrarian_consensus", "alpha_engine/data/contrarian_picks.json"),
    ("inverse_mutations", "alpha_engine/data/inverse_picks.json"),
    ("top_gainer_predictor", "alpha_engine/data/top_gainer_predictions.json"),
    ("polymarket_signals", "copy_trader_intel/data/polymarket_picks.json"),
    ("pm_momentum_signals", "prediction_market_agents/data/momentum_signals.json"),
    ("pm_whale_signals", "prediction_market_agents/data/whale_signals.json"),
    ("pm_kalshi_signals", "prediction_market_agents/data/kalshi_signals.json"),
]

# Also include None-path systems
none_path_systems = [
    "aggregated_picks", "stocks_competition", "fast_stocks_competition",
    "stocks_crypto_comp", "stocks_forex_comp", "stocks_penny_comp", "stocks_meme_comp"
]

hidden = {"agreement_alpha","alpha_engine_daily","kimi_feb172026","universal_picks",
          "stocks_crypto_comp","stocks_forex_comp","stocks_penny_comp","stocks_meme_comp"}
ghost = {"meta_strategy","abc_forward_a","abc_forward_b","abc_forward_c","funding_rate_arb",
         "momentum_scalp","pm_momentum_signals","pumpwatch_mutations","strategy_health",
         "live_spike_trader","buy_now_analysis","btc_breakout","bbkc_squeeze"}

now = datetime.now(timezone.utc)

results = []
for name, path in sources:
    if name in hidden or name in ghost:
        continue
    exists = os.path.exists(path)
    age_hours = None
    pick_count = 0
    newest_pick = "N/A"
    if exists:
        mtime_ts = os.path.getmtime(path)
        mtime = datetime.fromtimestamp(mtime_ts, timezone.utc)
        age_hours = (now - mtime).total_seconds() / 3600
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                pick_count = len(data)
                for p in data:
                    for key in ["timestamp","created_at","signal_time","entry_time","opened_at","date"]:
                        v = p.get(key)
                        if v:
                            newest_pick = max(newest_pick if newest_pick != "N/A" else "", str(v)[:25])
                            break
            elif isinstance(data, dict):
                for k in ["picks","open_picks","active_picks","activePicks","signals","active","open_trades"]:
                    if k in data and isinstance(data[k], list):
                        pick_count = len(data[k])
                        for p in data[k]:
                            for key in ["timestamp","created_at","signal_time","entry_time","opened_at","date"]:
                                v = p.get(key)
                                if v:
                                    newest_pick = max(newest_pick if newest_pick != "N/A" else "", str(v)[:25])
                                    break
                        break
                else:
                    pick_count = -1
        except Exception as e:
            pick_count = -1
            newest_pick = f"ERR: {e}"[:40]
    results.append((name, exists, age_hours, pick_count, newest_pick))

results.sort(key=lambda x: (not x[1], x[2] if x[2] is not None else 99999))

total = len(results)
exist_count = sum(1 for r in results if r[1])
missing_count = total - exist_count
fresh = sum(1 for r in results if r[1] and r[2] is not None and r[2] <= 72)
stale = sum(1 for r in results if r[1] and r[2] is not None and r[2] > 72)

print(f"=== STALE SIGNAL SYSTEM AUDIT (excluding {len(hidden)} hidden + {len(ghost)} ghost) ===")
print(f"Total registered systems (active list): {total}")
print(f"  Files exist:   {exist_count}")
print(f"  Files missing: {missing_count}")
print(f"  Fresh (<=72h): {fresh}")
print(f"  Stale (>72h):  {stale}")
print(f"  Fresh %:       {fresh/max(exist_count,1)*100:.1f}%")
print()

print("=== FRESH SYSTEMS (file modified <= 72h ago) ===")
print(f"{'System':<35} {'Age(h)':<10} {'Picks':<8} {'Newest Pick'}")
print("-" * 100)
for name, exists, age, picks, newest in results:
    if exists and age is not None and age <= 72:
        print(f"{name:<35} {age:<10.1f} {picks:<8} {newest}")

print()
print("=== STALE SYSTEMS (file modified > 72h ago) ===")
print(f"{'System':<35} {'Age(h)':<10} {'Picks':<8} {'Newest Pick'}")
print("-" * 100)
for name, exists, age, picks, newest in results:
    if exists and age is not None and age > 72:
        print(f"{name:<35} {age:<10.1f} {picks:<8} {newest}")

print()
print("=== MISSING FILE SYSTEMS (no data file found) ===")
for name, exists, age, picks, newest in results:
    if not exists:
        print(f"  {name}")
