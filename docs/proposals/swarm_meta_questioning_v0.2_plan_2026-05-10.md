# Swarm Meta-Questioning v0.2 Plan — Post-Review Synthesis

**Source review:** `swarm_runs/run_20260510T044519Z/` (4 engines, all SHIP_WITH_V02_FIXES)
**Verdict:** v0.1 PROOF-OF-CONCEPT successful for 3 grounded rounds; v0.2 mandatory before shipping to `.claude/skills/`

## Consensus from 4-engine review

| Engine | Verdict | Confidence |
|---|---|---|
| deepseek-v4-flash | SHIP_WITH_V02_FIXES | **HIGH** |
| cerebras gpt-oss-120b | SHIP_WITH_V02_FIXES | MEDIUM |
| inception mercury-2 | SHIP_WITH_V02_FIXES | MEDIUM |
| xai grok-3 | SHIP_WITH_V02_FIXES | MEDIUM |

## Core insight from deepseek (HIGH confidence)

> "The value is front-loaded: rounds 1-4 delivered the breakthrough, rounds 5-10 added noise. This suggests the 10-round design is over-engineered for the actual value curve."

**Default scope reduction: 10 rounds → 5 rounds.** Both reviewers (deepseek, xai) recommend 5-round version captures 85% of value at 50% cost (~$0.08 / 15-25 min vs $0.07-0.40 / 30-60 min).

10-round only justified for extreme-specificity problems (regulatory chains, mathematical proofs).

## Combined v0.2 fixes (mine 6 + reviewer 5 = 11 total)

| # | Fix | Severity | Source |
|---|---|---|---|
| 1 | Pre-flight engine-key check (abort on missing) | HIGH | mine + xai |
| 2 | Anchor every meta-prompt to original seed | **CRITICAL** | mine + deepseek + xai |
| 3 | Engine fallback chain (gemini_api → ollama_cloud, etc.) | HIGH | mine + xai |
| 4 | Drift detector: lexical overlap with seed <30% = flag DRIFT | HIGH | mine + deepseek + xai |
| 5 | Fix kimi adapter `--prompt-file` handling | HIGH | mine |
| 6 | Fail-on-zero-bytes round handling + sentinel `round_NN/FAILED.md` | HIGH | mine + deepseek |
| 7 | Drift-gate EARLY TERMINATION (stop after 2 consecutive sub-30% overlap) | **HIGH** | deepseek + xai |
| 8 | JSON schema validation for meta-round output | HIGH | deepseek + xai |
| 9 | Per-round token budget (4K input + 2K output max) | MED | deepseek |
| 10 | Meta-quality self-consistency check (>50% overlap with prior round's claims) | MED | deepseek |
| 11 | Ground-truth check: verify `file_paths_cited` exist on disk before round N+1 | **CRITICAL** | mine (post-hoc) — chain-amplifies-fabrication |

## v0.2 default config

```python
ROUND_ENGINES = [
    "deepseek",       # 1: DeepSeek
    "xai",            # 2: xAI Grok
    "cerebras",       # 3: Cerebras gpt-oss
    "inception",      # 4: Mercury-2
    "openrouter",     # 5: OpenRouter (fallback for kimi)
]  # 5-round default. 10-round only via --rounds 10 flag.

META_ENGINES = "deepseek,xai,cerebras"  # constant 3-engine pool

PRE_FLIGHT_KEYS = {
    "deepseek": ["DEEPSEEK_API"],
    "xai": ["X_AI_KEY"],
    "cerebras": ["CEREBRAS_API"],
    "inception": ["INCEPTION_AI_KEY"],
    "kimi": ["KIMI_API_KEY"],
    "groq": ["GROQ_API_KEY"],
    "openrouter": ["OPENROUTER_API_KEY"],
    "gemini_api": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
    "github_models": ["GITHUB_TOKEN", "GH_TOKEN"],
    "ollama_cloud": ["OLLAMA_CLOUD_KEY"],
}

ENGINE_FALLBACK = {
    "kimi": ["openrouter", "ollama_cloud"],
    "gemini_api": ["openrouter", "ollama_cloud"],
    "github_models": ["openrouter", "huggingface"],
}

DRIFT_GATE = {
    "min_lexical_overlap_with_seed": 0.30,
    "consecutive_drift_rounds_to_abort": 2,
}

META_OUTPUT_SCHEMA = {
    "next_round_question": (str, 10, 500),  # type, min, max chars
    "rationale": (str, 50, 2000),
    "domain_alignment_score": (float, 0.0, 1.0),  # NEW field per reviewer rec
    "expected_evidence_required": (list,),
    "fabrication_traps_to_watch": (list,),
}

PER_ROUND_TOKEN_CAP = {"input": 4000, "output": 2000}
```

## Anchor template (CRITICAL — fix #2)

Every meta-prompt prepended with:

```
## ANCHOR — DO NOT DRIFT FROM THIS DOMAIN

Original audit goal (seed prompt round 1):
{SEED_TITLE}

Hard domain constraint: every next-question must reference at least ONE of:
- Asset-class-tagged metrics (CRYPTO|EQUITY|COMMODITY|ETF|FOREX|BOND)
- Real-money decision criteria
- PERFORMANCE_CHARTER tiers (T1/T2/T3)
- Specific repo file path verifiable by grep

Reject any next-question that proposes investigating:
- ML interpretability (token attention, positional encoding) UNLESS the seed is about ML
- GitHub-model edge cases
- Topics unrelated to the seed domain

If you cannot synthesize an on-domain next question from prior round, output:
{
  "next_round_question": "STAY_ON_DOMAIN — meta-round abandons synthesis; round N+1 should re-answer round N-1's question with new engine.",
  "domain_alignment_score": 0.0
}
```

## Ground-truth check (CRITICAL — fix #11)

Between round N and meta-round N:

```python
def ground_truth_check(round_response, repo_root):
    """Verify cited file paths exist on disk. Reject round if hallucinated."""
    cited = round_response.get('file_paths_cited', [])
    fake = [p for p in cited if not (repo_root / p).exists()]
    if fake:
        return {
            'flag': 'FABRICATION',
            'fake_paths': fake,
            'action': 'redo_round_with_grounding_warning',
        }
    return {'flag': 'OK'}
```

If round 4 inception had been ground-truth-checked, the fake `data/round3_summary.json` citation would have been caught before round 5+ inherited the fabrication.

## Cost projection v0.2 (5-round default)

| Component | Cost |
|---|---|
| 5 rounds × 1 engine | $0.025 |
| 4 meta-rounds × 3 engines | $0.060 |
| Ground-truth checks (free, local) | $0 |
| Drift detector (free, local) | $0 |
| **Total** | **~$0.085** |

Time: ~10-15 min for 5-round. Cap at $0.50 / 60 min via flags.

## Production-readiness checklist (deepseek + xai)

Before shipping to `.claude/skills/swarm-meta-questioning/SKILL.md`:

- [ ] All 11 v0.2 fixes implemented
- [ ] Pre-flight key check passes for default 5-round engines
- [ ] Drift detector unit tests (synthetic on-topic + drifted samples)
- [ ] Ground-truth check unit tests
- [ ] JSON schema validator unit tests
- [ ] Engine fallback chain tested (force kimi failure, verify openrouter substitutes)
- [ ] Re-run on production-readiness audit, verify ≥4/5 rounds healthy + grounded
- [ ] Document the 3-5 round default + 10-round advanced flag
- [ ] Cost cap enforcement tested
- [ ] Failure sentinel files documented in skill output structure

Estimated engineering: deepseek says 2-3 days; my estimate aligns.

## Recommended next action

Build v0.2 runner script (`tools/swarm/swarm_meta_questioning_v0.2.py`) implementing fixes 1-4 + 7 + 8 + 11 (highest-leverage subset). Skip fixes 5 (kimi adapter) + 6 (sentinel files) + 9-10 (token budget + self-consistency) for v0.2.1 incremental ship.

Re-run on the same production-readiness seed prompt + compare drift behavior.

## Open questions for v0.3

1. Should the meta-round have access to ALL prior rounds' summaries (not just round N-1)? Trade-off: richer context vs prompt-bloat.
2. Should there be a "consensus convergence" detector — if 3 consecutive rounds answer with similar specificity, declare CONVERGED + early stop?
3. Should the runner spawn parallel subagents for ground-truth checks (file existence + line-number verification) to keep latency down?
4. Should the skill auto-generate a final CONSENSUS_REPORT.md across all rounds (not just per-round artifacts)?

## Status

PROPOSAL v0.2. Awaiting user approval to start implementation.
