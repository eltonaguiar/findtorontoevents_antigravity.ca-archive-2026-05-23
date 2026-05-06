# Further Enhancement Ideas for findtorontoevents.ca/audit

> Generated from Hermes skills (asset-classification, pick-resolution, enhanced-trading-audit) + ruflo intelligence features + memory of audit system gaps.
> Date: 2026-05-05 | Author: Hermes Agent

---

## 1. Self-Optimizing Asset Classifier

**Problem**: The current asset classifier uses static regex patterns. New symbols (e.g., new meme coins, emerging forex pairs) or ambiguous tickers get misclassified.

**Enhancement**: Extend the `asset-classification` skill with ruflo's SONA self-optimizing pattern learning:
- When a pick resolves with `asset_class=UNKNOWN`, log the symbol + resolution outcome
- After N resolutions, SONA learns the pattern and suggests a classification
- Over time, the classifier improves without manual regex updates
- Confidence threshold: only auto-accept when SONA confidence > 0.85

**Implementation**:
- New file: `audit_trail/adaptive_asset_classifier.py`
- Reads from `universal_resolved_picks.json` historical data
- Uses ruflo hooks to trigger learning after each batch of 100 new picks
- Writes pattern suggestions to `audit_trail/suggested_classifications.json`

**Expected Impact**: Reduce UNKNOWN rate from 92% → <5% within 30 days

---

## 2. Adaptive Pick Resolution Engine (Time-Series Exit Optimization)

**Problem**: Current pick resolution is binary (TP hit / SL hit). It doesn't optimize exit timing within the TP/SL window.

**Enhancement**: Use regime_terminal state + ruflo's HNSW memory to predict optimal exit timing:
- For each active pick, query regime state (bull/bear/neutral) for that symbol
- Compare with historical exits under similar regime conditions
- If regime flips against the pick before TP/SL, suggest early exit
- Integration with `pick-resolution` skill: add `suggested_exit_reason` field

**Implementation**:
- Modify `universal_pick_resolver.py`: after TP/SL check, add regime overlay
- New method: `get_optimal_exit(pick, regime_data)` → returns (exit_price, confidence)
- Dashboard shows: "Regime suggests early exit at $X.XX (confidence 72%)"

**Expected Impact**: 8-12% improvement in average PnL per trade by avoiding regime reversals

---

## 3. Swarm Consensus Score in Dashboard

**Problem**: Swarm analysis runs offline, results are reviewed manually. The audit dashboard doesn't reflect multi-agent consensus.

**Enhancement**: Integrate swarm consensus directly into the live dashboard:
- New column: `Consensus` (0-100%) showing model agreement on pick quality
- Background: Run lightweight swarm (3 models) on each new pick within 5 minutes
- Use `tools/SWARM/swarm_history.py` to track consensus accuracy over time
- If consensus < 50%, flag pick as "disputed" in dashboard

**Implementation**:
- New service: `audit_trail/swarm_consensus_service.py`
- Uses free-tier models (tencent/hy3-preview:free, nvidia/nemotron-3-nano)
- Batch process new picks, write consensus to `consensus_scores.json`
- Dashboard reads and displays in new column

**Expected Impact**: Reduce false-positive picks by 15-20% through model disagreement detection

---

## 4. Auto-Skill Generation Pipeline

**Problem**: When we discover new patterns (e.g., meme coin inverted strategy = 95.2% WR), it takes manual work to convert them into reusable Hermes skills.

**Enhancement**: Auto-generate skills when swarm analysis finds high-confidence patterns:
- Threshold: If 3+ swarm agents independently discover the same pattern, trigger auto-skill
- Extract: pattern description, implementation steps, test cases, pitfalls
- Format: Standard SKILL.md frontmatter + body
- Deploy: Write to `~/.hermes/skills/auto-generated/<name>/`
- Tag with `auto-generated: true` for review tracking

**Implementation**:
- New script: `scripts/auto_skill_generator.py`
- Input: `swarm_runs/` JSON outputs
- Output: `skills/auto-generated/<pattern-name>/SKILL.md`
- Review queue: `skills/auto-generated/REVIEW_QUEUE.md`

**Expected Impact**: Convert swarm insights into reusable tools within hours, not days

---

## 5. CI Health Score in Audit Dashboard

**Problem**: GitHub Actions failures correlate with stale audit data, but users can't see this in the dashboard.

**Enhancement**: Add a "System Health" panel to /audit showing:
- GitHub Actions pass rate (last 7 days)
- Data freshness indicator (hours since last successful build)
- Correlation alert: "Dashboard data may be stale - CI failure detected 2h ago"
- Uses the `enhanced-trading-audit` skill's monitoring integration

**Implementation**:
- Extend `dashboard_generator.py`: add `ci_health` section to JSON output
- Query GitHub API via `github_actions_status` tool (from PR-github-actions-monitoring.md)
- Display: green/yellow/red health indicator + tooltip with last 3 run statuses

**Expected Impact**: Users immediately know if data is stale, reducing false confidence in outdated metrics

---

## 6. Predictive Strategy Death Clock

**Problem**: Strategies fail suddenly (e.g., alpha_engine_fast: -127% PnL). No early warning system.

**Enhancement**: Use ruflo's ReasoningBank to predict strategy death before it happens:
- Inputs: strategy age, recent drawdown, market regime, asset class volatility
- Model: Train on historical strategy failures (which strategies died, when, why)
- Output: "Death probability" score (0-100%) updated daily
- Dashboard shows: red warning icon when death prob > 70%

**Implementation**:
- New file: `scripts/strategy_death_clock.py`
- Training data: `battleground/data/` historical strategy performance
- Uses `hmmlearn` HMM regime states as feature
- Writes to `data/strategy_death_predictions.json`

**Expected Impact**: Flag 60-70% of failing strategies before they reach -50% drawdown

---

## 7. Inverse Strategy Auto-Generator

**Problem**: We discovered meme coin inverse = 95.2% WR, but this was accidental. No systematic way to find inverse opportunities.

**Enhancement**: Auto-generate inverse strategies from underperforming ones:
- Scan all strategies with WR < 40%, PF < 1.0, Sharpe < 0
- For each: create inverted rules (BUY → SELL, overbought → oversold)
- Backtest inverse rules with `backtest_fixed_v2.py`
- If inverse WR > 60%, auto-promote to "Inverse Tier"

**Implementation**:
- New file: `scripts/inverse_strategy_generator.py`
- Input: `baby_strategies_v2_results.json`
- Output: `baby_strategies/inverse_*.py` + `data/inverse_candidates.json`
- Integration with baby strategy pipeline for promotion

**Expected Impact**: Systematically recover value from "failed" strategies, potentially +30% net WR improvement

---

## 8. Multi-Model Consensus Pick Scoring

**Problem**: Single-model pick scoring misses edge cases. Different models catch different failure modes.

**Enhancement**: Replace single `ml_score` with multi-model ensemble:
- Models: tencent/hy3-preview:free (reasoning), nvidia/nemotron-3-super (pattern), minimax/m2.5 (divergent)
- Consensus rule: Only surface picks where 2+ models agree above threshold
- Disagreement = "Needs Human Review" flag
- Uses `tools/SWARM/` parallel execution for speed

**Implementation**:
- New file: `audit_trail/multi_model_scorer.py`
- Async calls to 3 models in parallel via `delegate_task`
- Cache results for 1 hour to avoid redundant scoring
- Output: `data/multi_model_scores.json` with per-model breakdown

**Expected Impact**: 20-25% reduction in bad picks through model disagreement filtering

---

## 9. Asset Class Regime Overlay

**Problem**: Regime_terminal has valuable HMM state data, but it's not visible in /audit per-asset-class views.

**Enhancement**: Overlay regime signals directly onto each asset class tab:
- FOREX tab: "Bull regime on EURUSD (confidence 78%)"
- CRYPTO tab: "Bear regime on BTC-USD — 3 SHORT signals confirmed"
- Color-coded: green = aligned with regime, red = against regime, gray = neutral
- Integration with existing regime_terminal JSON endpoint

**Implementation**:
- Modify `audit_dashboard/template.html`: add regime overlay panel
- Read from `regime_terminal/data/regime_state.json` (already live)
- Map regime signals to active picks by symbol
- Add tooltip: "Regime signal details + 8-factor confirmation"

**Expected Impact**: Users see market context alongside picks, improving decision quality

---

## 10. Closed Pick Failure Autopsy Pipeline

**Problem**: When picks hit SL, we don't systematically analyze WHY. Insights are lost.

**Enhancement**: Auto-run mini-swarm autopsy on every SL hit:
- Trigger: Pick resolves with `outcome=SL_HIT`
- Swarm: 3 agents analyze (regime mismatch? overconfidence? late entry?)
- Output: `autopsy_reports/<pick_id>.md` with root cause
- Aggregate: Weekly "Failure Patterns" report to CHATWITHCLAUDE.MD
- Learn: Feed findings back into strategy scoring weights

**Implementation**:
- New script: `scripts/closed_pick_autopsy.py`
- Integrates with `pick-resolution` skill's outcome detection
- Uses `delegate_task` for lightweight 3-agent swarm
- Writes to `swarm_runs/autopsy/` directory
- Cron job: hourly batch processing

**Expected Impact**: Systematic learning from failures, preventing repeat mistakes

---

## Implementation Priority

| # | Enhancement | Effort | Impact | Risk | Priority |
|---|-------------|--------|--------|------|----------|
| 1 | Self-Optimizing Asset Classifier | Medium | High | Low | P0 |
| 5 | CI Health Score in Dashboard | Low | High | Low | P0 |
| 9 | Asset Class Regime Overlay | Low | Medium | Low | P1 |
| 7 | Inverse Strategy Auto-Generator | Medium | High | Medium | P1 |
| 10 | Closed Pick Failure Autopsy | Medium | High | Low | P1 |
| 2 | Adaptive Pick Resolution | High | High | Medium | P2 |
| 3 | Swarm Consensus Score | High | Medium | Medium | P2 |
| 4 | Auto-Skill Generation | High | Medium | High | P2 |
| 6 | Predictive Death Clock | High | High | High | P2 |
| 8 | Multi-Model Consensus Scoring | High | High | Medium | P2 |

---

## Files Created
- `prs/FURTHER-ENHANCEMENT-IDEAS.md` — this file
- `scripts/` (proposed): adaptive_asset_classifier.py, strategy_death_clock.py, inverse_strategy_generator.py, closed_pick_autopsy.py
- `audit_trail/` (proposed): swarm_consensus_service.py, multi_model_scorer.py

## Dependencies
- ruflo MCP tools (for SONA, HNSW, ReasoningBank)
- Existing skills: asset-classification, pick-resolution, enhanced-trading-audit
- regime_terminal JSON endpoint (already live)
- GitHub API access (for CI health score)

## Next Steps
1. Implement P0 items (1, 5) — low effort, high impact
2. Review P1 items for feasibility via mini-swarm
3. Validate P2 items with cost/benefit analysis
4. Integrate successful enhancements into `enhanced-trading-audit` skill updates

---

*Generated by Hermes Agent swarm analysis | Skills used: asset-classification, pick-resolution, enhanced-trading-audit, multi-agent-swarm*
*Commit reference: To be committed via GH_AMPERE PAT*
