# Enhanced Trading Audit Skill

> **Hermes Skill Reference — Created 2026-05-05**
> **Location in Hermes:** `~/.hermes/skills/enhanced-trading-audit/SKILL.md`

---

Advanced audit system with AI enhancements, swarm analysis, and multi-agent insights.

## When to Use
- Running full audit analysis with AI predictions
- Swarm-based strategy optimization
- Asset class performance deep-dives
- Integrating ruflo intelligence features
- GitHub Actions monitoring

## Core Functionality
- AI-driven pick resolution prediction
- Multi-agent swarm analysis (5+ specialized agents)
- Asset class optimization
- GitHub Actions monitoring integration
- Swarm history tracking

## Key Enhancements
- Ruflo intelligence integration (RuVector, SONA, HNSW, EWC++)
- Swarm history tracking (`tools/SWARM/swarm_history.py`)
- Automated CI monitoring (`.ruflo/agents/ci-monitor.yaml`)
- Hierarchical memory consolidation across swarm sessions
- Pick validation with anti-hallucination contracts

## Swarm Agent Types
| Agent | Role | Model |
|-------|------|-------|
| `audit_researcher` | Performance analysis | hy3-preview:free |
| `audit_quant` | Quantitative audit | nemotron-3-nano:free |
| `github_hygiene` | GitHub health check | nemotron-3-super:free |
| `bug_hunter` | Code bug/security hunter | hy3-preview:free |
| `strategist` | Strategy ideation | hy3-preview:free |
| `docs_reviewer` | Documentation review | nemotron-3-super:free |
| `integration_tester` | Integration testing | nemotron-3-nano:free |

## Project Files
- `.ruflo/orchestrator.py` — Swarm orchestration engine
- `.ruflo/agents/` — YAML agent definitions
- `.ruflo/wizard.py` — Interactive tier/model selection
- `tools/SWARM/swarm_history.py` — Swarm history viewer
- `swarm_runs/ruflo-insights/` — Agent output storage
- `audit_trail/dashboard_generator.py` — Dashboard generation

## Current State (2026-05-05)
- ✅ Orchestrator functional with 8 agents
- ✅ Runtime model failover (3-attempt chain)
- ✅ Context safety (`MODEL_SPECS` prevents garbage from small-context models)
- ✅ Output quality validation (`_validate_output_quality`)
- ✅ YAML merge fix (prevented 71% hallucination rate)
- ⚠️ OpenRouter free models intermittent 404/429
- ⚠️ `gh` CLI not installed (GitHub hygiene agent limited)

## Enhancement Roadmap
1. Add RuVector pick resolution (P0)
2. Implement per-asset-class optimization (P1)
3. Deploy CI monitoring daemon (P1)
4. Add hierarchical memory consolidation (P2)
5. Implement automated pick validation (P2)
