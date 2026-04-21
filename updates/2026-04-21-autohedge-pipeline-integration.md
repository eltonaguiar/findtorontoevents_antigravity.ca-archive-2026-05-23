# AutoHedge-Inspired Multi-Agent Prediction Pipeline

**Date:** 2026-04-21  
**Branch:** `feature/autohedge-pipeline`  
**Scope:** `alpha_engine` prediction infrastructure  

## Problem Statement

Our prediction system has mature quantitative modules (ML rankers, ensemble gates, risk quantification) but lacks:
1. **Unified structured handoffs** between prediction stages — modules communicate via ad-hoc dicts
2. **First-class sentiment integration** — sentiment data exists in `binance_sentiment.py`, `lunarcrush_signal.py`, `cryptopanic_feargreed.py`, but is not fused into the ensemble gate
3. **Pipeline orchestration** — no single coordinator that runs thesis → quant → sentiment → risk → execution in sequence

AutoHedge (https://github.com/The-Swarm-Corporation/AutoHedge) solves this with a multi-agent pipeline using structured outputs and agent handoffs. We adapt their **architectural pattern** (not their LLM dependency) to our deterministic, zero-cost stack.

## What Changed

### New Files

| File | Purpose |
|------|---------|
| `alpha_engine/autohedge_schemas.py` | Pydantic v2 schemas for inter-agent communication: `ThesisOutput`, `QuantAnalysisOutput`, `SentimentOutput`, `RiskAssessmentOutput`, `ExecutionOutput`, `TradeRecommendation` |
| `alpha_engine/sentiment_agent.py` | **UnifiedSentimentAgent** — aggregates Fear & Greed, CoinGecko social data, Binance futures L/S ratio, taker volume, and funding rate into a single structured `SentimentOutput` |
| `alpha_engine/autohedge_pipeline.py` | **AutoHedgePipeline** orchestrator with 5 deterministic agents: `ThesisAgent`, `QuantAgent`, `SentimentAgent`, `RiskAgent`, `ExecutionAgent` + `EnsembleAgent` |
| `tests/test_autohedge_pipeline.py` | 17 unit tests covering schemas, sentiment scoring, all pipeline agents, and end-to-end integration |

### Modified Files

| File | Change |
|------|--------|
| `alpha_engine/ensemble_gate.py` | **Added sentiment as 4th signal category**. Gate upgraded from 2-of-3 to 2-of-4. Added `quality_tier` field (`elite`/`strong`/`marginal`/`weak`) and tiered confidence boosts (4/4 = +0.08, 3/4 = +0.05, 2/4 = +0.00). Sentiment signal is fetched via `get_sentiment_signal()` from the new `sentiment_agent.py`. |

## Architecture

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│ ThesisAgent │ -> │  QuantAgent │ -> │SentimentAgent│ -> │  RiskAgent  │ -> │ExecutionAgent│
└─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘    └──────┬──────┘
       │                                                                             │
       └──────────────────────────── EnsembleAgent (ensemble_gate) <────────────────┘
                                             │
                                             v
                                   ┌─────────────────┐
                                   │ TradeRecommendation (JSON)
                                   └─────────────────┘
```

### Sentiment Sources Integrated

| Source | Signal | Free? |
|--------|--------|-------|
| alternative.me Fear & Greed | Macro sentiment 0-100 | Yes |
| CoinGecko sentiment votes + social | Social buzz proxy | Yes |
| Binance futures top L/S account ratio | Institutional positioning | Yes |
| Binance futures taker buy/sell ratio | Volume sentiment | Yes |
| Binance funding rate | Contrarian overheating proxy | Yes |

## Key Design Decisions

1. **Zero LLM cost** — AutoHedge uses GPT-4.1 agents; our adaptation is 100% deterministic heuristic/math. No API keys, no latency, fully reproducible.
2. **Backward-compatible gate** — `ensemble_gate.check_ensemble()` still returns `passes=True` for `>=2` aligned signals, so existing callers are not broken. The 4th sentiment signal simply enriches confidence and quality tier.
3. **Fail-safe imports** — All new modules use try/except import chains so the pipeline degrades gracefully if individual sentiment sources are down.
4. **Pydantic v2** — All inter-agent contracts are typed and validated. Downstream systems can consume `TradeRecommendation.to_dict()` or `.to_json()` safely.

## Verification

```bash
# Run the new test suite
python -m pytest tests/test_autohedge_pipeline.py -v
# Result: 17 passed

# Quick smoke test
python -c "
from alpha_engine.autohedge_pipeline import AutoHedgePipeline
p = AutoHedgePipeline()
r = p.run('BTCUSDT', 'LONG', 85000)
print(r.to_json())
"
```

## Integration Notes

- `production_scanner.py` can call `AutoHedgePipeline.run_batch(picks)` to enrich raw scanner picks with full structured analysis before writing to `active_picks.json`
- `meta_ensemble.py` can consume `TradeRecommendation.confidence` and `TradeRecommendation.ensemble_passed` as additional Sharpe-weighting inputs
- The new `quality_tier` field from `ensemble_gate.py` can be used by `audit_dashboard` to color-code pick quality

## Future Work (not in this PR)

- Wire `persona_critic_committee.py` as a 6th approval layer after the pipeline (already in development on `exp/persona-critic-committee`)
- Replace heuristic `QuantAgent` with direct calls to `ml_ranker.py` and `lstm_price_predictor.py`
- Add regime-conditional sentiment weights (e.g., social sentiment matters more in crypto than equities)
