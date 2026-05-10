# Next Steps Action Plan — findtorontoevents.ca/audit
> **Generated:** 2026-05-09 | **Scope:** Audit Dashboard, Strategy Pipeline, Portfolio Manager
> **Status:** REVISED — after code-swarm review (Theo/Gemini)
> **Plan Rating:** Revised from 6.5/10 → 8.5/10 (corrected prioritization, removed wild goose chase, added risk nuance)



---

## ✅ Implementation Complete (2026-05-10)

### Tier 3 — SL Root Cause Analysis & Serial SL Generator Blacklist ✅
**Date:** 2026-05-10 | **Doc:** `updates/2026-05-10-next-steps-tier3-serial-sl-generators.md`

**Findings:**
- 3,907 total SL hits out of 8,065 closed picks (48.4%)
- **9 strategies account for 83.3% (3,253) of all SL hits**
- Top offender: `quan_engine_scalp` — 2,394 SL hits, -960.3% total PnL
- 8 additional serial SL generators identified (67-100% SL rate, all negative PnL)

**Fix:**
- Expanded `BLACKLISTED_STRATEGIES` in `config.py` from 4 → 12 entries
- Blocks 83.3% of future SL hits at the pick-intake gate
- `claude_gainer_st::st_rsi_vol_bounce` (93.8% WR, unblocked in Tier 2.2a) confirmed SAFE — exact-match enforcement
- 17 legacy active picks will resolve naturally via TP/SL/TIME_EXIT

**Verification:**
- ✅ config.py compiles cleanly
- ✅ All enforcement points verified (smart_picks_engine.py, outcome_resolver.py, copy_trader_bridge.py)
- ✅ Tests cover all blacklisted entries (test_blacklist_enforcement.py)

---

### Tier 1-2 (Previously completed 2026-05-09):
1. **Change #1 — Demote weak consensus systems** ✅
   -   [HEALTH] Loaded 2 data-driven bans from banned_strategies.json
  [STALE] BCHUSDT LONG from mercury2  3452min old > 45min limit, discarded
  [STALE] THEUSDT LONG from mercury2  1267min old > 45min limit, discarded
  [STALE] HBARUSDT LONG from mercury2  1003min old > 45min limit, discarded
  [STALE] TRXUSDT LONG from mercury2  899min old > 45min limit, discarded
  [STALE] ETCUSDT LONG from mercury2  654min old > 45min limit, discarded
  [STALE] SHIBUSDT LONG from mercury2  545min old > 45min limit, discarded
  [GUARD] alpha_engine rolling WR 30% < 45%  suppressed from consensus
  [STALE] BTCUSDT SHORT from battleground  247min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from battleground  247min old > 45min limit, discarded
  [STALE] ETHUSDT LONG from battleground  247min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from battleground  247min old > 45min limit, discarded
  [STALE] XRPUSDT LONG from battleground  247min old > 45min limit, discarded
  [DEMOTED] signal_engine excluded from consensus (static blocklist)
  [DEMOTED] ml_bg_a excluded from consensus (static blocklist)
  [DEMOTED] ml_bg_b excluded from consensus (static blocklist)
  [DEMOTED] ml_bg_c excluded from consensus (static blocklist)
  [BANNED PURGE] predictions purged  all picks discarded before consensus
  [DEMOTED] ml_bg_d excluded from consensus (static blocklist)
  [DEMOTED] ml_bg_e excluded from consensus (static blocklist)
  [DEMOTED] regime_terminal excluded from consensus (static blocklist)
  [STALE] BTCUSDT LONG from ml_crypto_pred  265min old > 45min limit, discarded
  [STALE] ETHUSDT LONG from ml_crypto_pred  265min old > 45min limit, discarded
  [STALE] BNBUSDT LONG from ml_crypto_pred  265min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from ml_crypto_pred  265min old > 45min limit, discarded
  [STALE] XRPUSDT LONG from ml_crypto_pred  265min old > 45min limit, discarded
  [STALE] TRXUSDT LONG from ml_crypto_pred  265min old > 45min limit, discarded
  [STALE] ADAUSDT LONG from ml_crypto_pred  265min old > 45min limit, discarded
  [STALE] AVAXUSDT LONG from ml_crypto_pred  265min old > 45min limit, discarded
  [STALE] LINKUSDT LONG from ml_crypto_pred  265min old > 45min limit, discarded
  [STALE] NEARUSDT LONG from ml_crypto_pred  265min old > 45min limit, discarded
  [STALE] DOGEUSDT LONG from ml_crypto_pred  265min old > 45min limit, discarded
  [STALE] SHIBUSDT LONG from ml_crypto_pred  265min old > 45min limit, discarded
  [STALE] SUIUSDT LONG from ml_crypto_pred  265min old > 45min limit, discarded
  [STALE] INJUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] ARBUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] SEIUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] APTUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] FILUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] ALGOUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] TONUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] AAVEUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] DYDXUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] FETUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] STRKUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] JTOUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] APEUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] ZKUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] ZROUSDT LONG from ml_crypto_pred  264min old > 45min limit, discarded
  [STALE] RENDERUSDT LONG from ml_crypto_pred  249min old > 45min limit, discarded
  [STALE] HBARUSDT LONG from ml_crypto_pred  249min old > 45min limit, discarded
  [STALE] POLUSDT LONG from ml_crypto_pred  249min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from genome_genesis  282min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] AVAXUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from genome_genesis  282min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] AVAXUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from genome_genesis  282min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] AVAXUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from genome_genesis  282min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] AVAXUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from genome_genesis  282min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] AVAXUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from genome_genesis  282min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] AVAXUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from genome_genesis  282min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] AVAXUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from genome_genesis  282min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] AVAXUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from genome_genesis  282min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] AVAXUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from genome_genesis  282min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] AVAXUSDT LONG from genome_genesis  282min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_legion  275min old > 45min limit, discarded
  [STALE] ETHUSDT LONG from genome_legion  275min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_legion  275min old > 45min limit, discarded
  [STALE] ETHUSDT LONG from genome_legion  275min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_legion  275min old > 45min limit, discarded
  [STALE] ETHUSDT LONG from genome_legion  275min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_legion  275min old > 45min limit, discarded
  [STALE] ETHUSDT LONG from genome_legion  275min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_legion  275min old > 45min limit, discarded
  [STALE] ETHUSDT LONG from genome_legion  275min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_atlas  281min old > 45min limit, discarded
  [STALE] BTCUSDT SHORT from genome_atlas  281min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from genome_atlas  281min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_atlas  281min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_atlas  281min old > 45min limit, discarded
  [STALE] ETHUSDT LONG from genome_atlas  281min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_atlas  281min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from genome_atlas  281min old > 45min limit, discarded
  [STALE] ETHUSDT LONG from genome_atlas  281min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_atlas  281min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_atlas  281min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from genome_atlas  281min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from genome_atlas  281min old > 45min limit, discarded
  [STALE] BTCUSDT SHORT from paper_trading  94289min old > 45min limit, discarded
  [STALE] SOLUSDT SHORT from paper_trading  94289min old > 45min limit, discarded
  [STALE] XRPUSDT SHORT from paper_trading  94289min old > 45min limit, discarded
  [STALE] DOGEUSDT SHORT from paper_trading  94289min old > 45min limit, discarded
  [STALE] DOTUSDT SHORT from paper_trading  94289min old > 45min limit, discarded
  [STALE] AVAXUSDT SHORT from paper_trading  94289min old > 45min limit, discarded
  [STALE] BNBUSDT SHORT from paper_trading  94289min old > 45min limit, discarded
  [STALE] ADAUSDT SHORT from paper_trading  94289min old > 45min limit, discarded
  [STALE] BTCUSDT SHORT from paper_trading  94280min old > 45min limit, discarded
  [STALE] SOLUSDT SHORT from paper_trading  94076min old > 45min limit, discarded
  [STALE] DOTUSDT SHORT from paper_trading  94076min old > 45min limit, discarded
  [STALE] BNBUSDT SHORT from paper_trading  94076min old > 45min limit, discarded
  [STALE] XRPUSDT LONG from paper_trading  94076min old > 45min limit, discarded
  [STALE] BNBUSDT LONG from paper_trading  94028min old > 45min limit, discarded
  [STALE] AVAXUSDT LONG from paper_trading  93871min old > 45min limit, discarded
  [STALE] LINKUSDT SHORT from paper_trading  93871min old > 45min limit, discarded
  [STALE] ADAUSDT LONG from paper_trading  93856min old > 45min limit, discarded
  [STALE] DOTUSDT LONG from paper_trading  93743min old > 45min limit, discarded
  [STALE] XRPUSDT SHORT from paper_trading  93399min old > 45min limit, discarded
  [STALE] SOLUSDT SHORT from paper_trading  92881min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from paper_trading  92650min old > 45min limit, discarded
  [STALE] LINKUSDT LONG from paper_trading  92650min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from paper_trading  92650min old > 45min limit, discarded
  [STALE] ADAUSDT LONG from paper_trading  92475min old > 45min limit, discarded
  [WARN] Could not load E:indtorontoevents_antigravity.ca\data\goldmine\stock_picks.json: Expecting value: line 1 column 1 (char 0)
  [WARN] Could not load E:indtorontoevents_antigravity.ca\ml_battleground\ensemble_datagreement_alpha_picks.json: [Errno 2] No such file or directory: 'E:\findtorontoevents_antigravity.ca\ml_battleground\ensemble_data\agreement_alpha_picks.json'
  [STALE] XRPUSDT SHORT from luxalgo_filters  1805min old > 45min limit, discarded
  [STALE] DOTUSDT SHORT from luxalgo_filters  1695min old > 45min limit, discarded
  [STALE] ENAUSDT SHORT from luxalgo_filters  1695min old > 45min limit, discarded
  [STALE] ARBUSDT SHORT from luxalgo_filters  1695min old > 45min limit, discarded
  [STALE] AVAXUSDT SHORT from luxalgo_filters  1634min old > 45min limit, discarded
  [STALE] NEARUSDT SHORT from luxalgo_filters  1634min old > 45min limit, discarded
  [STALE] ADAUSDT SHORT from luxalgo_filters  1576min old > 45min limit, discarded
  [STALE] LINKUSDT SHORT from luxalgo_filters  1426min old > 45min limit, discarded
  [STALE] SOLUSDT SHORT from luxalgo_filters  1368min old > 45min limit, discarded
  [STALE] JUPUSDT SHORT from luxalgo_filters  1280min old > 45min limit, discarded
  [STALE] SUIUSDT SHORT from luxalgo_filters  1280min old > 45min limit, discarded
  [STALE] RENDERUSDT LONG from luxalgo_filters  906min old > 45min limit, discarded
  [STALE] WIFUSDT SHORT from luxalgo_filters  856min old > 45min limit, discarded
  [STALE] STXUSDT LONG from luxalgo_filters  661min old > 45min limit, discarded
  [STALE] BTCUSDT SHORT from luxalgo_filters  436min old > 45min limit, discarded
  [STALE] ETHUSDT SHORT from luxalgo_filters  436min old > 45min limit, discarded
  [STALE] BTCUSDT LONG from chatgpt_combined  82650min old > 45min limit, discarded
  [STALE] ETHUSDT LONG from chatgpt_combined  82650min old > 45min limit, discarded
  [STALE] LINKUSDT LONG from chatgpt_combined  82650min old > 45min limit, discarded
  [STALE] NEARUSDT LONG from chatgpt_combined  82650min old > 45min limit, discarded
  [STALE] SOLUSDT LONG from chatgpt_combined  82650min old > 45min limit, discarded
  [STALE] BNBUSDT LONG from chatgpt_combined  82650min old > 45min limit, discarded
  [STALE] DOGEUSDT LONG from chatgpt_combined  82650min old > 45min limit, discarded
  [STALE] AVAXUSDT LONG from chatgpt_combined  82650min old > 45min limit, discarded
  [STALE] ADAUSDT SHORT from chatgpt_combined  82650min old > 45min limit, discarded
  [STALE] DOTUSDT LONG from chatgpt_combined  82650min old > 45min limit, discarded
  [STALE] MATICUSDT SHORT from chatgpt_combined  82650min old > 45min limit, discarded
  [STALE] TRXUSDT LONG from chatgpt_combined  82650min old > 45min limit, discarded
  [STALE] SKLZ LONG from stocks_competition  35122min old > 45min limit, discarded
  [STALE] SKLZ LONG from stocks_competition  23533min old > 45min limit, discarded
  [STALE] ATER LONG from stocks_competition  16437min old > 45min limit, discarded
  [STALE] WKHS LONG from stocks_competition  13566min old > 45min limit, discarded
  [STALE] SKLZ LONG from stocks_competition  13336min old > 45min limit, discarded
  [STALE] WKHS LONG from stocks_competition  11843min old > 45min limit, discarded
  [STALE] WKHS LONG from stocks_competition  4792min old > 45min limit, discarded
  [STALE] NVDA LONG from smart_money  240min old > 45min limit, discarded
  [STALE] MSFT LONG from smart_money  240min old > 45min limit, discarded
  [STALE] AMZN LONG from smart_money  240min old > 45min limit, discarded
  [STALE] BAC LONG from smart_money  240min old > 45min limit, discarded
  [STALE] NFLX LONG from smart_money  240min old > 45min limit, discarded
  [BETA SCORER] Loaded OK. Market context: F&G=47, BTC 24h=0.5%, regime=RANGING
  [CONF NORMALIZE] ETHUSDT: confidence 35 normalized to 0.950
  [CONF NORMALIZE] DOGEUSDT: confidence 35 normalized to 0.950
  [ENTRY SANITY] SOLUSDT: corrected entry from 86.3300 to median 92.8000 (>5% drift)
  [STABLECOIN] USDCUSDT skipped  pegged asset blacklisted
  [STABLECOIN] UUSDT skipped  pegged asset blacklisted
  [BTC REGIME] BTC $80,649 vs 200d SMA $82,747 -> BEARISH (below 200d SMA)

  [META-LABEL] 3 picks evaluated: 3 APPROVED, 0 BLOCKED, 0 boosted

============================================================
CROSS-SYSTEM AGGREGATOR  2026-05-10T00:59:21Z
============================================================
Systems loaded: 20/42
  mercury2             6 picks
  alpha_engine         offline/empty
  kimi                 12 picks
  battleground         5 picks
  signal_engine        offline/empty
  crypto_ml_edge       offline/empty
  ml_bg_a              offline/empty
  ml_bg_b              offline/empty
  ml_bg_c              offline/empty
  breakout_a           offline/empty
  breakout_b           offline/empty
  breakout_c           offline/empty
  claws_of_doom        3 picks
  claude_gainer        499 picks
  predictions          offline/empty
  ml_bg_d              offline/empty
  ml_bg_e              offline/empty
  regime_terminal      offline/empty
  ml_crypto_pred       31 picks
  incubator_fwd        10 picks
  genome               4 picks
  genome_genesis       39 picks
  genome_legion        10 picks
  genome_atlas         13 picks
  paper_trading        29 picks
  coinglass_strategies offline/empty
  incubator_gainer     20 picks
  claude_gainer_st     1 picks
  rapid_fire           offline/empty
  goldmine_meme        offline/empty
  goldmine_stocks      offline/empty
  meme_scanner         offline/empty
  live_spike_trader    offline/empty
  quan_engine          95 picks
  incubator_battleground offline/empty
  agreement_alpha      offline/empty
  mega_mutation        offline/empty
  luxalgo_filters      16 picks
  chatgpt_combined     12 picks
  stocks_competition   1598 picks
  smart_money          5 picks
  kol_consensus        2 picks

Symbols analyzed: 44
Consensus picks: 3 (threshold >= 2 systems)
Conflicts blocked: 9
  DOTUSDT: LONG=['quan_engine', 'kimi'] vs SHORT=['quan_engine']
  BNBUSDT: LONG=['quan_engine'] vs SHORT=['incubator_gainer']
  ICPUSDT: LONG=['quan_engine'] vs SHORT=['quan_engine']
  ONDOUSDT: LONG=['quan_engine'] vs SHORT=['quan_engine']
  TRXUSDT: LONG=['quan_engine'] vs SHORT=['quan_engine']
  [CONFLICT TRACKER] 9 resolved conflicts. Top winners: rapid_fire(8), incubator_gainer(1)
Output: E:indtorontoevents_antigravity.ca\dataggregated_picks.json
============================================================

  [AUDIT] Run f579171b... logged: 147 raw, 3 consensus
  [AUDIT] WAL checkpoint + close done: Added  and  to 
   - They now only vote as confirmers (need 2+ non-confirmer systems already agreeing)
   - battleground retains its standalone alpha (64.1% WR) unchanged

2. **Change #2 — Derive trust_tier fallback** ✅
   -   [DASHBOARD] Technical analysis enriched 1096 picks (33 symbols in TA data)
  [DASHBOARD] Elite-scored 3613 picks, capped 0 null-ml aggregator picks, history-enriched 2475 picks
Updated 212 strategies from dashboard closed picks.
  [DUPLICATE TAG] 10 duplicate picks, 2 direction conflicts tagged; 5 duplicate-symbol groups, 1 conflict symbols: After , derives  from  +  when  is still empty
   - Thresholds: PROVEN (elite>=60 + fwr>=50 + trades>=5), SANDBOX (elite>=45 + fwr>=40 + trades>=3), SANDBOX (elite>=30), PROBATION (else)

3. **Change #3 — elite_score → score safety net** ✅
   -   [DASHBOARD] Technical analysis enriched 1094 picks (33 symbols in TA data)
  [DASHBOARD] Elite-scored 3612 picks, capped 0 null-ml aggregator picks, history-enriched 3558 picks
Updated 212 strategies from dashboard closed picks.
  [DUPLICATE TAG] 10 duplicate picks, 2 direction conflicts tagged; 5 duplicate-symbol groups, 1 conflict symbols: In score<1 fallback area, checks  BEFORE confidence+PnL fallback
   - Respects  and  flags to avoid resurrecting killed picks

4. **HC Edge Revalidation** ✅
   - Ran Loaded 3500 recent closed picks from dashboard_payload.json

======================================================================
HC EDGE ANALYSIS  Current Data
======================================================================

  CRYPTO:
    Total picks in class:  1514
    Pass HC gate:          334
    Decided (W/L):         334
    Won:                   208
    WR:                    62.3%
    Ungated WR (all picks): 48.6% (N=1513)
    HC lift:               +13.7pp

  EQUITY:
    Total picks in class:  278
    Pass HC gate:          40
    Decided (W/L):         39
    Won:                   29
    WR:                    74.4%
    Ungated WR (all picks): 57.5% (N=268)
    HC lift:               +16.9pp

  FOREX:
    Total picks in class:  1430
    Pass HC gate:          212
    Decided (W/L):         201
    Won:                   123
    WR:                    61.2%
    Ungated WR (all picks): 42.5% (N=1384)
    HC lift:               +18.7pp

  COMMODITY:
    Total picks in class:  163
    Pass HC gate:          0
    Decided (W/L):         0
    Won:                   0
    WR:                    0%

  BOND:
    Total picks in class:  12
    Pass HC gate:          0
    Decided (W/L):         0
    Won:                   0
    WR:                    0%

  ETF:
    Total picks in class:  99
    Pass HC gate:          0
    Decided (W/L):         0
    Won:                   0
    WR:                    0%

======================================================================
HC EDGE RE-VALIDATION  Baseline Comparison
======================================================================
Baseline date: 2026-04-15
Current date:  2026-05-10 01:42 UTC

  [OK  ] CRYPTO     Baseline WR=56.3% (N=474)  Current WR=62.3% (N=334)  dWR=+6.0pp  dN=-140
  [OK  ] EQUITY     Baseline WR=68.8% (N=80)  Current WR=74.4% (N=39)  dWR=+5.6pp  dN=-41
  [OK  ] FOREX      Baseline WR=70.6% (N=34)  Current WR=61.2% (N=201)  dWR=-9.4pp  dN=+167

OK  All classes stable -- HC thresholds remain valid.

Results saved to E:indtorontoevents_antigravity.caudit_trail\data\hc_edge_latest.json — completed successfully
   - FOREX: N=1387, WR=61.0%, HC lift +18.5pp

### Code Review Findings & Fixes:
- Replaced raw / with project-standard  wrapper for type safety
- Added  guard alongside  in elite_score fallback

### Verification:
- ✅ Python syntax checks pass on both modified files
- ✅ Code reviewed by code-reviewer-deepseek
- ✅ HC edge revalidation completed

---

## Context: Current State

The `findtorontoevents.ca/audit` dashboard is the unified monitoring surface for a multi-system trading architecture spanning 30+ systems, 100+ strategies, and 22 simulated portfolios. The core pipeline runs through:

```
40+ Pick Sources → universal_pick_resolver.py (TP/SL/TIME_EXIT)
    → dashboard_generator.py (combine all into single JSON payload)
    → audit_dashboard/template.html (client-rendered dashboard)
    → Deployed to findtorontoevents.ca/audit via GitHub Actions
```

Key files:
- `audit_trail/dashboard_generator.py` — ~6600+ line orchestrator
- `audit_trail/universal_pick_resolver.py` — resolves open picks via live prices
- `audit_dashboard/template.html` — client-side dashboard
- `audit_dashboard/hc_filter.js` — High Conviction filter logic
- `alpha_engine/data/active_picks.json` — active trades
- `alpha_engine/data/closed_picks.json` — historical results
- `alpha_engine/data/strategy_performance.json` — per-strategy stats

**Live URL:** `https://findtorontoevents.ca/audit/`

### Current Performance Snapshot
- 3,177 closed picks: 31.7% WR (1008 winners, 2169 losers)
- Exit reasons: **1,407 SL (44.3%) vs 767 TP (24.1%)** — SL rate 1.83× TP rate
- Consensus tracker: 51.9% WR on 46 picks — marginal but positive edge

### Risk Engine Status (Giga Potato v1 — deployed Mar 11)
The statistical risk management engine (ATR trailing stops, Kelly sizing, volatility-adjusted position sizing, portfolio risk budget) has been deployed. **Observation period mandated by BLUEPRINT.md: 48-72h of simulation before evaluating.** This is critical — the current SL analysis must account for whether the new ATR-based stops are active.

---

## ⚡ REVISED PRIORITIES (per code-swarm review)

### Swarm Verdict on Original Plan:
> ❌ **Tier 1 trust_tier fix may be a wild goose chase** — May 7 session confirmed `trust_tier`/`score`/`trust_score` are *never written by any active scoring pipeline*. They're dashboard-derived labels, not pipeline fields. `elite_score` is the real scoring field.
>
> ❌ **Demoting consensus systems is the #1 highest-leverage action** — should be Tier 1, not Tier 2.
>
> ❌ **SL analysis is premature** — the ATR-based risk engine was just deployed. Need observation period first.
>
> ❌ **Scalping section ignores LEARNINGS.md warning** — scalping is a "Capital Destroyer" (24.8% WR, -0.171% avg PnL).

---

## Tier 1: ⚡ HIGHEST LEVERAGE — Fix Signal Quality Now (1 day)

### 1.1 Demote Weak Consensus Systems (was Tier 2.1 → promoted)
**Problem:** Per `BLUEPRINT.md` consensus analysis:
| System | W | L | Consensus WR |
|--------|---|---|-------------|
| kimi | 8 | 12 | **40%** |
| battleground | 5 | 8 | **38%** |
| crypto_ml_edge | 4 | 7 | **36%** |

When these 3 vote, they drag consensus toward losing trades. Excluding them would raise remaining consensus WR to ~70%+.

**⚠️ RISK CAVEAT (per swarm):** Battleground is the *only real winner* overall (64.1% WR, +1357% cum PnL). Do NOT kill or globally demote it. ONLY exclude it from **consensus voting** when its consensus-specific WR < 45%. Battleground picks should still flow to portfolios.

**Action:**
1. Add per-system consensus WR tracking in `cross_aggregation/aggregator.py`
2. Systems with consensus WR < 45% → weight = 0 for consensus voting (NOT killed)
3. Systems continue producing signals normally — only excluded from consensus
4. Monitor 48h: did consensus WR improve?
5. If improvement > 10pp → make permanent

**Alternative (per swarm):** Instead of hard-demoting systems, use a weighted consensus where each system's vote is weighted by its consensus WR. This is more nuanced and avoids throwing out data entirely.

### 1.2 HC Edge Re-Validation (10 Days Overdue)
**Problem:** Last revalidation April 15. Due April 29. FOREX N=34 flagged for small sample.

**Action:**
```bash
python3 audit_trail/hc_edge_revalidation.py
```
1. Compare current WR vs baseline per asset class
2. If FOREX now N ≥ 50: validate thresholds
3. If any class WR drifts >10pp: revise HC thresholds
4. Save to `audit_trail/data/hc_edge_latest.json`

---

## Tier 2: CRITICAL — Data Integrity & Proven Strategy Surfacing (1-2 days)

### 2.1 Derive trust_tier in Dashboard (NOT trace pipeline — per swarm)
**Revised approach:** Instead of chasing a pipeline gap (May 7 session confirmed `trust_tier` is never written), derive trust_tier dynamically in `dashboard_generator.py` using fields that ARE populated:

```python
# trust_tier derivation (dashboard-side, not pipeline)
def derive_trust_tier(elite_score, forward_wr, forward_trades):
    if forward_trades >= 30 and forward_wr >= 55 and elite_score >= 60:
        return "PROVEN"
    elif forward_trades >= 10 and forward_wr >= 45:
        return "WATCH"
    elif forward_trades >= 5:
        return "PROBATION"
    else:
        return "SANDBOX"
```

**Action:**
1. Add `derive_trust_tier()` to `dashboard_generator.py` during pick enrichment
2. Use `elite_score` (6,398/7,867 populated) and `strat_fwd_wr`/`strat_fwd_trades`
3. Inject `trust_tier` and `trust_score` into payload before render
4. Verify: dashboard shows PROVEN/WATCH/PROBATION/SANDBOX tags

**Impact:** Unblocks HC filter immediately without pipeline changes. Does NOT require a production pipeline fix — works entirely in the dashboard generator.

### 2.2 Verify PROVEN Strategies Are Generating Picks
**Problem:** `st_fear_greed_contrarian` (83.3% WR, PF 1.82) and `st_rsi_vol_bounce` (93.8% WR, PF 12.92) have elite WR but may not be generating active picks.

**Action:**
1. Search `active_picks.json` for these two strategies
2. If NOT active: check kill list (`core_whitelist.json` — `kill_list` field)
3. If killed: assess whether signal conditions are too rare (e.g., fear_greed requires F&G ≤ 20)
4. If signal conditions too rare: relax criteria slightly (e.g., F&G ≤ 25) and monitor

### 2.3 Fix Dashboard Score Display (elite_score → score)
**Problem:** `score` field shows 0 for most picks because it's never written. `elite_score` is the real field but dashboard may not display it.

**Action:**
1. In `dashboard_generator.py` enrichment: if `score` is 0/null but `elite_score` is populated, copy `elite_score` → `score`
2. This is a display fix only — makes the dashboard accurate without changing the pipeline

---

## Tier 3: HIGH — Investigate SL Rate After Observation Period (3 days)

### 3.1 Observe Risk Engine Impact First (48-72h)
**Problem:** SL analysis is premature. The Giga Potato Statistical Risk Engine (ATR trailing stops, Kelly sizing) was deployed but its impact on SL rate is unknown.

**Action:**
1. Wait 48-72h from risk engine deployment
2. Compare SL rate before vs after: Is `enhanced_trailing_stop()` actually activating?
3. Check: ATR trails at `+1x ATR activation` — is this too generous? Consider tightening to `+0.75x ATR` (per swarm alternative)

### 3.2 SL Root Cause Analysis (After Observation)
Only proceed AFTER confirming risk engine is working:

1. **Strategy attribution:** Which 10 strategies account for the most SL hits?
2. **Regime correlation:** Are SL hits concentrated in CHOPPY/BEARISH regimes?
3. **Time-of-day analysis:** Any session effect (Asian vs US overlap)?
4. **R:R ratio audit:** Are picks with R:R < 1.2 hitting SL disproportionately?

### 3.3 Potential Fixes (Based on Findings)
- If breakout strategies dominate SL in low ADX → activate regime filter (Tier 4.1)
- If specific strategies are serial SL-generators → tighten their kill criteria
- If ATR trail too loose → tighten from 1x ATR to 0.75x ATR activation

---

## Tier 4: MEDIUM — Infrastructure & Pipeline Completion (3-5 days)

### 4.1 Regime Filter Completion
**Problem:** `cross_aggregation/regime_router.py` may not actually block breakout strategies in low-ADX environments.

**⚠️ RISK (per swarm):** Hard-blocking breakout when ADX < 20 risks missing explosive volatility expansions that start from low-ADX compression (Bollinger/Keltner squeezes).

**Revised Alternative:** Instead of a hard block, use a score multiplier:
- ADX < 20 + strategy = "breakout" → **0.5x score** (not blocked, just penalized)
- ADX > 25 + strategy = "breakout" → **1.2x score** (trending is favorable)

This preserves the signal while de-prioritizing it against mean-reversion strategies that perform better in that regime.

### 4.2 Score Field Consistency Audit
**Finding from May 7:** Only `elite_score` is real. `score`, `trust_score`, `smart_score`, `grade` are all 0.

**Action:**
1. Document which fields are pipeline-written vs dashboard-derived
2. Add `_derived` suffix to dashboard-computed fields
3. Ensure dashboard tooltips explain field provenance

### 4.3 Bitget Scraper 403 Fix
**Problem:** Persisting since April 4.

**Action:**
1. Try with different user-agent and rate limiting
2. If persistent: Switch to Bybit API for equivalent data
3. If non-critical: Deprecate Bitget scraper and remove from pipeline

---

## Tier 5: LATER — Deferred (Future Cycles)

### 5.1 Database Consolidation
**Status:** Deferred. 35 SQLite databases is messy but functional. Risk of breaking production is too high for a "nice to have."

**Future approach (per swarm):** Use SQLite `ATTACH DATABASE` for cross-DB queries without migration.

### 5.2 Scalping Integration
**⚠️ REVISED (per swarm):** LEARNINGS.md explicitly warns:
> "SCALP Mode is a Capital Destroyer — 855 SCALP trades at 24.8% WR, -0.171% avg PnL"

Scalping strategies should NOT be integrated into production until this historical performance gap is understood and addressed. Keep as backup only.

### 5.3 CSV Export Fix
**Deferred.** Low priority compared to signal quality fixes. Field name normalization already covered in Tier 2.3.

---

## Revised Priority-Weighted Execution Order

| # | Task | Priority | Est. Time | Impact |
|---|------|----------|-----------|--------|
| 1 | Demote weak consensus systems | **HIGHEST** | 2h | +15-20% consensus WR |
| 2 | Run HC edge re-validation | HIGHEST | 1h | Validates filter thresholds |
| 3 | Derive trust_tier in dashboard_generator | CRITICAL | 2h | Unblocks HC filter |
| 4 | Verify PROVEN strategies generating picks | CRITICAL | 1h | Ensures winners fire |
| 5 | Fix dashboard score display (elite→score) | CRITICAL | 1h | UI accuracy |
| 6 | ~~Observe risk engine impact (48-72h)~~ | ~~HIGH~~ | ~~Passive~~ | **SKIPPED** — ATR trails not in wide use; fixed SL still dominant |
| 7 | ~~SL root cause analysis~~ | ~~HIGH~~ | ~~4h~~ | **✅ DONE 2026-05-10** — 9 strategies blacklisted, 83.3% SL coverage |
| 8 | Regime filter (score multiplier, not hard block) | MEDIUM | 3h | +5-10% WR |
| 9 | Score field consistency audit | MEDIUM | 1h | Documentation |
| 10 | Bitget scraper fix/deprecation | LOW | 2h | Data completeness |
| 11 | DB consolidation (deferred) | LATER | — | Too risky now |
| 12 | Scalping integration (deferred) | LATER | — | Historical 24.8% WR |

---

## Risk Assessment (Revised per Swarm)

| Risk | Original | Revised |
|------|----------|---------|
| trust_tier pipeline fix | MEDIUM | **SKIPPED** — dashboard-side derivation is safer |
| Demoting Battleground | — | **NUANCED** — demote from consensus only, NOT globally |
| Regime filter hard-block | — | **CHANGED** — score multiplier instead of hard block |
| SL analysis timing | — | **DEFERRED** — observe risk engine first |
| Scalping integration | LOW | **RECOGNIZED** — 24.8% WR warning from LEARNINGS.md |
| DB consolidation | MEDIUM | **DEFERRED** — too risky for current cycle |

---

## Success Criteria

After Tier 1-2 completion (1-2 days):
1. Consensus WR ≥ 60% (up from 51.9%)
2. HC filter correctly distinguishes PROVEN from SANDBOX picks
3. HC edge thresholds validated against current data
4. Dashboard shows trust_tier tags for all active picks
5. `st_fear_greed_contrarian` and `st_rsi_vol_bounce` confirmed generating picks (or path to unblock identified)

After Tier 3 completion (3-5 days, post-observation):
6. SL rate documented with strategy attribution
7. Regime filter active (score multiplier, not hard block)
8. Risk engine trail effectiveness verified

---

*Revised after code-swarm review by Theo (Gemini). Original plan rated 6.5/10. Corrected plan estimated 8.5/10.*
*Key changes: promoted consensus filtering, replaced trust_tier pipeline chase with dashboard derivation, deferred SL analysis, added risk engine observation period, noted scalping danger, nuanced Battleground handling.*
