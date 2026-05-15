---
tags: [architecture, system-design]
created: 2026-05-14
related: [alpha-engine, dna-mutation-engine, data-pipeline]
---

# System Overview

## High-Level Architecture

The FindTorontoEvents trading system is a **strategy factory** with automated mutation, evaluation, and promotion pipeline.

### Four-Layer Hierarchy

```
┌─────────────────────────────────────────────────────────────┐
│  Layer 1: Asset Classes        →  BOND, COMMODITY, CRYPTO, │
│                                 EQUITY, ETF, FOREX           │
├─────────────────────────────────────────────────────────────┤
│  Layer 2: Strategies           →  alpha_engine,             │
│                                 cta_replicator,             │
│                                 kim_riseoftheclaw,          │
│                                 claude_gainer_st,           │
│                                 inverse variants           │
├─────────────────────────────────────────────────────────────┤
│  Layer 3: Mutation Types       →  INVERSE, WALKFORWARD,      │
│                                 PARAMETER_TWEAK,            │
│                                 FEAR_GREED_VARIANTS         │
├─────────────────────────────────────────────────────────────┤
│  Layer 4: Symbols              →  BTC, ETH, TRX, MATIC,     │
│                                 CT=F, CL=F, JPY pairs       │
└─────────────────────────────────────────────────────────────┘
```

### Core Engines

1. **Alpha Engine** — Original signal generator. Currently failing (-51.64% PnL, 34.5% WR). Requires inverse conversion.
2. **DNA Mutation Engine** — Auto-generates strategy variants across four mutation types. Tracks 884 strategies in winners_registry.
3. **Universal Resolver** — Connects strategy outputs to tradable symbols. Handles subclass enforcement and blacklist filtering.
4. **Winners Registry** — Persistent storage of all strategies with performance metrics, mutation lineage, and lifecycle state (active/killed/promoted).

### Data Pipeline Flow

```
Raw market data → Symbol filtering (blacklist) → Strategy calculation
            ↓
Mutation application (INVERSE/TWEAK/WALKFORWARD/FEAR_GREED)
            ↓
Backtest evaluation (WR, PF, PnL, trades_count)
            ↓
Auto-kill/promote gate (thresholds: WR 35%/55%, PnL -5%/+5%, min 10 trades)
            ↓
State update → Winners registry → Next mutation cycle
```

### Critical Observations (2026-05-14 Audit)

**Asset-class dependencies:**
- COMMODITY: 78.7% dependency on Multi_asset_copytrader → systemic risk if that strategy degrades
- EQUITY: 254% of PnL carried by single Kimi_riseoftheclaw strategy → single-point failure
- CRYPTO: Alpha_engine toxic, but inverse variants show 74.6% WR → mutation pathway validated

**Mutation type hierarchy:**
| Rank | Type              | Count  | Avg WR | Avg PF | Verdict     |
|------|-------------------|--------|--------|--------|-------------|
| 1    | INVERSE           | 408    | 74.6%  | 44.28  | Gold        |
| 2    | WALKFORWARD       | 374    | 70.6%  | 4.07   | Gold        |
| 3    | PARAMETER_TWEAK   | 34     | 81.8%  | N/A    | Situational |
| 4    | FEAR_GREED_VARIANTS| 102   | 58.2%  | 1.85   | Baseline    |

**Note:** PARAMETER_TWEAK shows highest WR (81.8%) but on relaxed thresholds (fg35 variant) and minimal sample (n=34). Not yet production-ready without walkforward validation.

### Known System Weaknesses

1. **Broken model integrations** — Gemini, Llama, DeepSeek, Mistral all return 404s → legacy signals non-functional
2. **Corrupted FOREX outcome rows** — -986% PnL includes duplicate/negative rows; cleanup required before analysis
3. **Session bleeders** — JPY cross strategies leak across session boundaries; timezone gating incomplete
4. **Token-specific toxicity** — TRXUSDT and MATICUSDT cause catastrophic losses; permanent block recommended
5. **Thin data classes** — BOND (n=18), ETF (n=86) below minimum threshold of n=50 for reliable statistics

---

*See also: [[winners-registry]] for detailed strategy tracking, [[data-pipeline]] for ETL specifics*
