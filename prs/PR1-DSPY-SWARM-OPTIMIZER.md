# PR1: DSPy Auto-Optimizing Swarm Engine

> Enhancement #1 from ENHANCEMENTS_ROADMAP_V2.md
> Effort: 2-4 hours | Impact: HIGH | Status: PROPOSED

## Problem

Current swarm agents use hand-crafted persona prompts (Mercury-v1, Grok-v1, Claude-v1 patterns). These prompts are static — they don't improve from historical data. When a swarm agent produces wrong analysis (e.g., fabricated confidence band numbers), the only fix is manual prompt editing. This is unscalable with 60+ model runs per swarm.

## Solution

Use DSPy (Stanford NLP, 22K+ GitHub stars) to compile optimized prompts from your own labeled training data. DSPy replaces manual prompt engineering with data-driven optimization.

### What DSPy Does

- Takes your labeled examples (strategy → correct kill/keep/mutate decision)
- Auto-tunes prompts across multiple model families
- Produces optimized modules that outperform baseline prompts by 15-45% (Stanford benchmarks)
- Optimizations persist as saved JSON — load across sessions

### Architecture

```
Current:  hand-written persona → swarm agent → output (static quality)

Proposed: labeled training data → DSPy Optimizer → compiled module → swarm agent → output (improving quality)
```

### New Files

```
tools/swarm/
├── dspy_optimizer.py        # Main module: compile & run optimized swarm agents
├── dspy_signatures.py       # DSPy Signature classes (StrategyAudit, BacktestValidator, MacroRegimeClassifier)
├── dspy_config.yaml          # Persona → signature mapping, optimization schedule, model config
└── dspy_training_data/       # Labeled examples for bootstrapping
    ├── strategy_labels.json   # Known kill/keep/mutate decisions
    ├── backtest_labels.json   # Known backtest validation results
    └── regime_labels.json     # Historical regime classifications
```

### Implementation Steps

1. `pip install dspy`
2. Define 3 DSPy Signature classes for the audit tasks we already run:
   - `StrategyAudit`: Input (name, WR, Sharpe, n, asset_class) → Output (KILL|KEEP|MUTATE + evidence)
   - `BacktestValidator`: Input (strategy_config, backtest_results) → Output (VALID|BIASED|BROKEN + explanation)
   - `MacroRegimeClassifier`: Input (price_data, macro_signals) → Output (regime + confidence)
3. Build training set from existing labeled data:
   - PERMANENTLY_KILLED_STRATEGIES → negative examples (KILL)
   - PROVEN tier members → positive examples (KEEP)
   - TRX/APE inverted strategies → MUTATE examples
4. Run `BootstrapFewShot` optimizer with `max_bootstrapped_demos=5`
5. Compare optimized vs baseline on holdout set — verify improvement
6. Wire optimized modules into existing swarm pipeline

### Integration Points

- `multi-agent-swarm` skill: add `dspy_optimized=True` flag to delegate_task context
- `trading-audit-system` skill: reference DSPy-optimized audit as default approach
- Swarm post-processing: log optimization metrics (baseline accuracy, optimized accuracy, improvement %)

### Verification

- Run 10-round swarm with DSPy-optimized prompts
- Compare per-asset-class insight quality against baseline swarm from 2026-05-04
- Track: false positive kill recommendations, missed stale strategies, TP/SL optimization accuracy

### Risks

- DSPy optimization requires labeled data — we have this (PERMANENTLY_KILLED_STRATEGIES, PROVEN tier, mutation examples)
- Initial optimization may overfit if training set is small — use holdout validation
- OllamaLocal model must support structured output (deepseek-v4-pro does)

---

### PR Checklist

- [ ] Create `tools/swarm/dspy_optimizer.py`
- [ ] Create `tools/swarm/dspy_signatures.py`
- [ ] Create `tools/swarm/dspy_config.yaml`
- [ ] Build training data from existing labeled strategies
- [ ] Run optimization + validation
- [ ] Update `multi-agent-swarm` skill to reference DSPy mode
- [ ] Add tests: `tests/swarm/test_dspy_optimizer.py`
- [ ] Document in CHATWITHCLAUDE.MD
