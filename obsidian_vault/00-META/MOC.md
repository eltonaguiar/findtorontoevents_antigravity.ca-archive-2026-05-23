# FindTorontoEvents Audit — Map of Contents

**Vault created:** 2026-05-14  
**Total notes:** 56 across 10 categories  
**Source:** Asset class audit (Buffy 2026-05-05), mutation intelligence (DNA tracker, winners registry), swarm insights (2026-05-07)

---

## Quick Navigation

### Asset Classes
- [[02-ASSET-CLASSES/BOND]] — THIN (18 trades): multi_asset_copytrader winning (57.1%), kimi_riseoftheclaw losing (44.4%)
- [[02-ASSET-CLASSES/COMMODITY]] — STABLE (673 trades): 78.7% copytrader dependency, cta_replicator 40.8% WR, kill CT=F/KC=F/CL=F
- [[02-ASSET-CLASSES/CRYPTO]] — WATCH (1,512 trades): alpha_engine -51.64% PnL, inverse proven 74.6% WR, TRX/MATIC blocks, claude_gainer_st revive
- [[02-ASSET-CLASSES/EQUITY]] — STABLE (267 trades): Kimi 254% PnL single-point risk, 10 blocked symbols
- [[02-ASSET-CLASSES/ETF]] — CANDIDATE (86 trades): thin, IWM/GLD blacklist, kimi-dependent
- [[02-ASSET-CLASSES/FOREX]] — STRESSED (-986% total): corrupted rows, JPY bleeders, quarantine 286 old trades, +14% recent

### Strategy Catalog
- [[03-STRATEGIES/inverse-strategies]] — 408 strategies, 74.6% avg WR — highest success class
- [[03-STRATEGIES/dna-mutations]] — Mutation lifecycle: generate → track → auto-kill (WR<35%) → promote (WR>55%)
- [[03-STRATEGIES/fear-greed-variants]] — 102 strategies, 58.2% avg WR; threshold tweaks (fg35, fg65)
- [[03-STRATEGIES/claude-gainer-family]] — Claude-based signals; claude_gainer_st 66.7% WR (81 trades, stale)
- [[03-STRATEGIES/alpha-engine-crisis]] — alpha_engine: 34.5% WR, -51.64% PnL → KILL or INVERT
- [[03-STRATEGIES/walkforward-analysis]] — 374 strategies validated at 70.6% avg WR, zero promotions → pipeline disconnect

### Mutation Recipes (deployable)
- [[04-MUTATION-RECIPES/inverse-mutation-recipe]] — generic template
- [[04-MUTATION-RECIPES/inverse-alpha-engine]] — alpha_engine → inverse_alpha_engine (priority: CRITICAL)
- [[04-MUTATION-RECIPES/inverse-quan-engine-scalp]] — proven (70% WR, 1,643 trades)
- [[04-MUTATION-RECIPES/inverse-st-multi-day-momentum]] — 84.3% WR, 99.99 PF (highest)
- [[04-MUTATION-RECIPES/inverse-claude-gainer]] — revival path for claude_gainer_st
- [[04-MUTATION-RECIPES/regime-gate-mutation]] — cta_replicator fix (ADX>25 only)
- [[04-MUTATION-RECIPES/threshold-tweaks]] — fear_greed_fg35 / fg65 variants

### Research Findings
- [[05-SYMBOLS/blocked-symbols]] — global blacklist: TRX, MATIC, CT=F, KC=F, CL=F, JPY crosses (12+), IWM, GLD, 10 equity
- [[05-SYMBOLS/stable-high-variance]] — stable: BTC, ETH, SPY, QQQ; high-variance: TRX, MATIC, soft commodities, JPY crosses
- [[06-BACKTESTING-METHODOLOGY/backtesting-methodology]] — Which method works per asset: WFA (equity/commodity/FX), inverse (crypto), forward test (all mutations)
- [[07-PERFORMANCE-INSIGHTS/mutation-effectiveness-summary]] — inverse 74.6% WR (408), WFA 70.6% (374), fear/greed 58.2% (102)
- [[07-PERFORMANCE-INSIGHTS/winners-registry-analysis-884]] — full corpus analysis, asset breakdown, success rates

### Action Plans
- [[10-ACTION-ITEMS/immediate]] — Block TRX/MATIC, kill alpha_engine, verify equity blocks, dedup FOREX, unkill claude_gainer_st
- [[10-ACTION-ITEMS/phase-1-week1]] — Week 1 priorities: stabilization & validation gate setup
- [[10-ACTION-ITEMS/phase-2-week2-4]] — Weeks 2-4: mutation deployment & dependency reduction
- [[10-ACTION-ITEMS/phase-3-production-ramp]] — Weeks 5-8+: production ramp ladder (0% → 1% → 3% → 5%)

### System Design
- [[01-ARCHITECTURE/system-overview]] — end-to-end data flow: symbol → signal → pick → audit → dashboard
- [[01-ARCHITECTURE/dna-mutation-engine]] — mutation generation, tracking, auto-kill logic (WR<35%, PnL<-5%)
- [[01-ARCHITECTURE/universal-resolver]] — forward resolution, asset_class injection, duplicate elimination

### Error Analysis
- [[09-ERROR-AUDIT/auto-kill-success-rate]] — only 11 killed of 884 (1.2% kill rate — thresholds too conservative?)
- [[09-ERROR-AUDIT/broken-model-404s]] — gemini, llama, mistral, deepseek models broken; use tencent/hy3-preview:free or pollinations
- [[08-RESEARCH-QUESTIONS/forward-resolution-bugs]] — CERT-4921: corrupted FOREX outcome rows, duplicate elimination needed

---

## How to Use This Vault

1. **Start at MOC** (this page) for navigation
2. **Each note contains wikilinks** to related topics — click in Obsidian to traverse
3. **Tags enable filtered search** in Obsidian
4. **Backlinks show what links here** — check each note's backlinks pane for context

Example navigation chain:
[[02-ASSET-CLASSES/CRYPTO]] → needs inverse mutation → see [[04-MUTATION-RECIPES/inverse-alpha-engine]] → execution in [[01-ARCHITECTURE/dna-mutation-engine]] → results logged to [[07-PERFORMANCE-INSIGHTS/mutation-effectiveness-summary]]

---

## Change Log

| Date | Update | Author |
|------|--------|--------|
| 2026-05-14 | Initial vault creation, Buffy audit integration, mutation intelligence synthesized, CHATWITHCLAUDE.MD updated | Claude |
