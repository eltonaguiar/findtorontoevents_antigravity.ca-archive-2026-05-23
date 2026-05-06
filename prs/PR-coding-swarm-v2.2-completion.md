# feat: Coding Swarm v2.2 — Prompt Templates, Debate→Synthesis, FX Kill Switch PR Finalization

## Summary

Completes all unfinished TODOs identified across `CODING_SWARM_ENHANCEMENT_TODOS.md`, `TODO_LIST.md`, and `CHATWITHCLAUDE.MD`. Implements prompt template system, extends Debate→Synthesis to strategy/audit fronts, adds `--dry-run` mode, and finalizes the FX Kill Switch PR with tests and review documentation.

## Changes

### New Files
- `tools/swarm/prompts/pr_review_prompt.md` — PR review agent template
- `tools/swarm/prompts/code_review_prompt.md` — Code quality agent template
- `tools/swarm/prompts/code_implementation_prompt.md` — Implementation agent template
- `tools/swarm/prompts/debate_synthesis_prompt.md` — Debate→Synthesis agent template
- `tools/swarm/prompts/strategy_audit_prompt.md` — Strategy audit agent template
- `tools/swarm/prompts/proactive_ideas_prompt.md` — Proactive ideas agent template
- `tools/swarm/prompts/quality_gate_prompt.md` — Quality gate agent template
- `tests/test_fx_kill_switch.py` — 15 unit tests (all passing) for FX Kill Switch
- `reviews/security_review.md` — Security audit (PASSED)
- `reviews/logic_review.md` — Logic verification (CORRECT)
- `reviews/integration_review.md` — Integration assessment (NEEDS_WORK items documented)

### Modified Files
- `tools/swarm/coding_swarm.py`:
  - Added `import re` (previously missing — would crash quality_gate)
  - Added `--dry-run` flag (reports what WOULD be done without modifying files)
  - Extended `run_audit_front()` with full Debate→Synthesis loop (proposer → critic → synthesizer)
  - Extended `run_strategy_front()` with full Debate→Synthesis loop
  - Both fronts now load prompt templates from `tools/swarm/prompts/`
- `alpha_engine/fx_kill_switch.py`:
  - Wired `FX_KILL_SWITCH_DISABLED=1` rollback mechanism in `enforce()`
  - Fixed f-string formatting bug in `generate_kill_report()` (conditional expression in format specifier)

## Completed TODOs

| Source | ID | Description | Status |
|--------|----|-------------|--------|
| CODING_SWARM_ENHANCEMENT_TODOS.md | P1-1 | 7 prompt templates | ✅ Created |
| CODING_SWARM_ENHANCEMENT_TODOS.md | P1-2 | Debate→Synthesis in strategy/audit | ✅ Implemented |
| CODING_SWARM_ENHANCEMENT_TODOS.md | P2-4 | Test pipeline with --dry-run | ✅ Added |
| TODO_LIST.md | P1-B (partial) | FX kill switch rollback | ✅ Wired |
| CHATWITHCLAUDE.MD | Next step | "Integrate Debate→Synthesis" | ✅ Done |

## Testing

```bash
# All 15 tests pass
python -m pytest tests/test_fx_kill_switch.py -v
# 15 passed, 0 failed

# --dry-run works correctly
python tools/swarm/coding_swarm.py --task pr-review --tier free --dry-run
# Reports proposals without modifying files
```

## Review

- **Security Review:** PASSED — No vulnerabilities
- **Logic Review:** CORRECT — All thresholds match spec, edge cases handled
- **Integration Review:** Documented — Rollback wired, needs production_scanner.py integration (P1-B)

## Related

- Ref: `CODING_SWARM_ENHANCEMENT_TODOS.md`
- Ref: `TODO_LIST.md` P1 items
- Ref: `DAILY_IDEAS.MD` IDEA-003 (FX Kill Switch)
- Closes: Coding Swarm v2.1 unfinished items
