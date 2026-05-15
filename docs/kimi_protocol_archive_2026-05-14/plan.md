# Plan: From Backtesting Purgatory to Real-Money Protocol

## User Context
- Giant quant repo predicting stocks/crypto/forex/bonds/commodities/futures
- Stuck backtesting for months with heavy AI usage but no real-money deployment
- FOOLPROOF_ACTION_PLAN v2.1 exists with per-asset-class recommendations
- Supreme Plan v1/v2 tracked; 4 PRs recently merged; critical resolver-gap blocker
- Wants: protocol for deciding expand/mutate/improve/safety/expand-to-options
- Deliverables: PRs to GitHub repo + accompanying .MD explanations

## Stage 1: Research & Analysis
- **Goal**: Clone and analyze the actual repo structure; understand current codebase
- **Sub-agents**: 2 parallel agents
  - Agent A: Clone repo, map directory structure, identify key files
  - Agent B: Read the session-ses_1e0e.md Supreme Plan, understand current status
- **Skill**: vibecoding-general-swarm (code analysis)

## Stage 2: Protocol Design Document
- **Goal**: Write the comprehensive protocol document answering the core question
- **Focus**: The "Gate-to-Money" system — a forced-decision framework to escape backtesting
- **Output**: /mnt/agents/output/PROTOCOL_GATE_TO_MONEY.md
- **Skill**: report-writing (structured document)

## Stage 3: Implementation PRs (per asset class)
- **Goal**: Create 4 focused PRs with code + explanation MD
  - PR 1: CORE — Real-Money State Machine + Kill Switch Ladder (resolver-gap fix, wire-up)
  - PR 2: CRYPTO — Mutations (MEME class split, funding arb, confidence gates)
  - PR 3: EQUITY + FOREX + BOND — Expansion (factor sleeves, carry sleeve, yield curve)
  - PR 4: COMMODITY + FUTURES + OPTIONS — Replacement + New class (options expansion)
- **Skill**: vibecoding-general-swarm
- **Note**: Push PRs to user's GitHub repo using provided PAT

## Stage 4: Accompanying Enhancement MD
- **Goal**: /mnt/agents/output/ENHANCEMENTS_PER_ASSET_CLASS.md
- Explains why each enhancement, expected impact, how to validate

## Stage 5: Integration & Delivery
- Compile all outputs
- Push PRs and verify
- Deliver final protocol + enhancement doc
