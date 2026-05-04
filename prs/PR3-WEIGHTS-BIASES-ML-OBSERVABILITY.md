# PR3: Weights & Biases ML Observability Integration

> Enhancement #3 from ENHANCEMENTS_ROADMAP_V2.md
> Effort: 2-3 hours | Impact: HIGH | Status: PROPOSED

## Problem

No ML experiment tracking for strategy performance across time. When a strategy degrades (WR drops from 78% to 42%), we see the symptom but not the cause. No visibility into:
- Which model versions produced which picks
- What training data was used
- How feature drift affected prediction quality

## Solution

Integrate Weights & Biases (W&B) for comprehensive ML observability. Track:
- Strategy model performance over time
- Feature importance drift
- Pick accuracy by model version
- Swarm agent configurations and results

### What W&B Does

- Centralized experiment tracking (like Git for ML)
- Interactive dashboards for metrics comparison
- Automatic artifact versioning
- Team collaboration and alerts
- Free tier: 100GB storage, unlimited experiments

### Architecture

```
Current:  alpha_engine/ → backtests/ → audit_trail/ → MySQL (no lineage, no drift detection)

Proposed: alpha_engine/ → backtests/ ─┬→ audit_trail/ → MySQL
                                      └→ wandb.log({
                                           strategy_id, model_version,
                                           training_data_hash, features,
                                           WR, Sharpe, n, asset_class,
                                           timestamp
                                         })
                                                   ↓
                                     W&B Dashboard (drift detection, version comparison)
```

### New Files

```
tools/observability/
├── wandb_tracker.py          # W&B integration module
├── wandb_config.yaml          # Project, entity, metrics to track
└── drift_detector.py          # Compare feature distributions across time

alpha_engine/
└── (modified)                  # Add wandb.log calls to strategy generators
```

### Implementation Steps

1. `pip install wandb`
2. Create free W&B account → get API key
3. Create `wandb_config.yaml`:
   ```yaml
   entity: findtorontoevents
   project: trading-audit
   tracked_metrics:
     - win_rate
     - sharpe_ratio
     - max_drawdown
     - n_picks
     - avg_hold_time
   tracked_params:
     - strategy_id
     - model_version
     - asset_class
     - training_window_days
   alerts:
     - metric: win_rate
       condition: "< 0.55"
       message: "Strategy win_rate dropped below 55%"
   ```
4. Modify strategy generators to call `wandb_tracker.log_strategy_run()`
5. Create W&B report template for weekly strategy review
6. Wire drift_detector.py to run weekly, compare feature distributions
7. Add W&B dashboard link to `/audit` dashboard

### Integration Points

- `weights-and-biases` skill: reference for W&B best practices
- `alpha_engine/` strategy files: add W&B logging
- `/audit` dashboard: embed W&B iframe or link

### Verification

- Run test strategy → verify W&B dashboard shows logged metrics
- Trigger WR drop alert → confirm W&B notification fires
- Compare two model versions → verify diff visualization

### Risks

- W&B requires internet — add offline mode fallback
- API key management — store in environment, not config.yaml
- Storage costs for artifact versioning — use W&B free tier limits

---

### PR Checklist

- [ ] Create W&B account and API key
- [ ] Create `tools/observability/wandb_tracker.py`
- [ ] Create `tools/observability/wandb_config.yaml`
- [ ] Create `tools/observability/drift_detector.py`
- [ ] Modify strategy generators to log to W&B
- [ ] Add W&B dashboard link to `/audit`
- [ ] Add tests: `tests/observability/test_wandb_tracker.py`
- [ ] Document in CHATWITHCLAUDE.MD