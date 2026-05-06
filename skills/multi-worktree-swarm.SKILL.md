---
name: multi-worktree-swarm
description: Launches parallel Agent swarms in isolated git worktrees for multi-agent codebase audits/edge hunts (e.g., asset-class analysis).
---

## Usage
Single msg w/ multiple Agent calls:
```
Agent({desc: \"Swarm1\", prompt: \"...\", subagent_type: \"general-purpose\", isolation: \"worktree\"})
Agent({desc: \"Swarm2\", ...})
```

## Template Prompts (Audit Edges)
1. Crypto: BTC_SCALPING... + universal_pick_resolver.py → top PnL/scalps.
2. Stocks: non_crypto_consensus.py + pead_strategy.py → PEAD outliers.
3. Futures: funding_rate_arb.py + regime_flip_detector.py → arb/regimes.

## Post-Completion
- Tail output_files for results.
- Synthesize → patch audit_dashboard/index.html.
- TaskUpdate completed → spawn code swarm.

## Examples
- Edge Hunt (above).
- Bug Hunt: 3 specialists (DOM/race/date) → coordinator.
- Verify: verification subagent on changes.

Co-Authored-By: OpenClaude
