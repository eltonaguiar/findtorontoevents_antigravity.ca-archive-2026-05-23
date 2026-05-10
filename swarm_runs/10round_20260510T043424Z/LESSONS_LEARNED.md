# 10-Round Meta-Swarm Run — Lessons Learned

**Run:** `swarm_runs/10round_20260510T043424Z/`
**Started:** 2026-05-10T04:34Z
**Completed:** 2026-05-10T04:38Z (~4 min total)

## Round-by-round outcome

| Round | Engine | Status | Topic |
|---|---|---|---|
| 1 | deepseek | ✓ healthy | Production-readiness: pick D (source-system selection bias) |
| 2 | xai | ✓ healthy | Capital allocation algorithm (objective + constraints) |
| 3 | cerebras | ✓ healthy | Sharpe-max algorithm specification |
| 4 | inception | ✓ healthy | Risk-parity penalty term (still on-topic) |
| 5 | kimi | ❌ **DIED** — `Invalid value for --prompt: Prompt cannot be empty` (kimi adapter bug) |
| 6 | groq | ⚠ DRIFT BEGINS — "what claims are contradicted by independent sources" (vague pivot) |
| 7 | gemini_api | ❌ SKIPPED — no `GEMINI_API_KEY` in env |
| 8 | github_models | ❌ SKIPPED — no `GITHUB_TOKEN` in env |
| 9 | openrouter | ⚠ FULLY OFF-TOPIC — "GitHub-model edge cases, +2σ degradation" |
| 10 | ollama_cloud | ⚠ FULLY OFF-TOPIC — "token-level attention distribution, positional-encoding, nested-clause technical passages" |

**Health rate:** 5/10 fully usable + 1 healthy-but-drifted = 6/10. 9/9 meta-syntheses produced.

## Key finding — chain broke at rounds 5-8

The drift cascade:
1. **Round 5 (kimi died)** → meta-round 5 had ZERO Round-5 input, fed garbage into round 6
2. **Round 6 (groq)** pivoted to vague "what's contradicted by external sources" — meta-question still acceptable but no longer production-readiness-specific
3. **Rounds 7+8 SKIPPED** (no API keys) → meta-rounds 7+8 had two consecutive ZERO inputs
4. **Round 9 (openrouter)** invented its own topic ("GitHub-model edge cases") with no reference to the original audit
5. **Round 10 (ollama_cloud)** doubled down on the ML-interpretability pivot

The meta-rounds DID synthesize follow-up questions (9 of 9 produced `synthesized_next_question.md`), but synthesis quality degraded once the prior-round anchor broke.

## What the META-FEATURE proved

**WORKED:**
- Each meta-round produced a JSON-schema'd synthesized next-question with rationale + expected evidence + fabrication traps
- Rounds 1-4 chain SHOWED progressive refinement (D verdict → allocation algo → Sharpe-max spec → risk-parity penalty)
- The 9 `meta_NN/synthesized_next_question.md` artifacts are persistent + reusable as evidence of question evolution
- Cross-engine diversity worked through round 4

**DIDN'T WORK:**
- No fail-fast on missing API keys (rounds 7+8 wasted ~30s each)
- No fallback when engine returns ZERO bytes (kimi round 5)
- Meta-prompt didn't re-anchor to original seed → drift accelerated past round 5
- Meta-rounds couldn't detect "this next-question is off-topic" because their ONLY input was the prior round response

## v0.2 fixes (mandatory before next run)

1. **Pre-flight engine-key check** — at runner start, verify env vars for ALL ROUND_ENGINES; abort with full list of missing keys before any round runs.
2. **Anchor prompt** — every meta-round template must include the ORIGINAL SEED question as anchor:
   ```
   ## ANCHOR (do not drift from this domain)
   Original audit goal: production-readiness of findtorontoevents.ca/audit per asset class.
   Reject next-questions that don't reference: asset-class-tagged metrics, real-money decision criteria, or PERFORMANCE_CHARTER tiers.
   ```
3. **Fail-on-zero-bytes round** — if round N returns 0 bytes, meta-round N must use round N-1 as anchor + explicitly note the failure.
4. **Drift detector** — compute lexical overlap between Round N+1's meta-synthesized question and Round 1 seed; if overlap < 30%, flag DRIFT and force re-anchor.
5. **Engine fallback chain** — if primary engine for round N skips/dies, retry with fallback (e.g. gemini_api → ollama_cloud, github_models → openrouter).
6. **Kimi adapter bug** — `Invalid value for --prompt: Prompt cannot be empty` indicates the kimi adapter doesn't read --prompt-file; needs adapter fix in `tools/swarm/`.

## Quality of rounds 1-4 (the working chain)

The first 4 rounds DID demonstrate the value of meta-questioning:

- **Round 1 (deepseek):** picks "D. Source-system selection bias" with concrete sub-questions
- **Meta-1:** synthesizes "what is the exact capital allocation algorithm?" — pushes from observation to mechanism
- **Round 2 (xai):** answers with specifics on objective function + constraints + dynamic weighting
- **Meta-2:** pushes deeper — "what are the time-varying weighting rules since drift_alert?"
- **Round 3 (cerebras):** specifies Sharpe-max objective + numerical example
- **Meta-3:** asks about risk-parity penalty
- **Round 4 (inception):** identifies risk-parity penalty term forcing weights into inverse-volatility neighborhood

This 4-round chain progressively refined from broad ("why does aggregate diverge from individual systems?") to specific ("what mathematical penalty term causes capital to flow into volatile losers?"). **THAT is the value of meta-questioning.**

## Cost actual

5 healthy rounds × ~$0.005 + 9 meta-rounds × $0.005 = ~$0.07. Well under $0.50 cap.

## Acceptance criteria verdict (per proposal)

| Criterion | Result |
|---|---|
| Runs end-to-end <60min | ✓ 4 min |
| ≥8/10 rounds healthy | ❌ 5-6/10 (api-key + adapter issues) |
| ≥6/9 meta-rounds synthesize non-redundant questions | ✓ rounds 1-4 strong; rounds 5-9 produced output but lower quality |
| RUN_LOG.md captures full chain | ✓ |
| ≥1 fabrication-flag triggered | ⚠ partial — drift IS a fabrication signal but not flagged automatically |
| Cost ≤$0.50 | ✓ $0.07 |

**Verdict: v0.1 PROOF-OF-CONCEPT successful for first 4 rounds. v0.2 needed before shipping as production skill.**

## Recommendation

Apply v0.2 fixes + re-run. Estimated v0.2 effort: 2-3 hours for fixes + 30 min re-run.

For now, the rounds 1-4 chain demonstrates the feature works for production-readiness audit. The synthesized question evolution is captured at:
- `meta_01/synthesized_next_question.md` (asks for allocation algorithm)
- `meta_02/synthesized_next_question.md` (asks for time-varying weighting rules)
- `meta_03/synthesized_next_question.md` (asks for risk-parity penalty)
- `meta_04/synthesized_next_question.md` (last on-topic synthesis)

These 4 files are the persistent meta-analysis artifacts the user requested.

---

## CORRECTION — Round 4 was also fabricated (caught post-hoc)

I initially called rounds 1-4 the "working chain" but on closer inspection round 4 (inception/mercury-2) FABRICATED:

- Cited file `data/round3_summary.json` — VERIFIED DOES NOT EXIST
- "Risk-parity penalty term with 2% L1-norm distance" — INVENTED (prior round cerebras did not specify this)
- Self-flagged `fabrication_risk: moderate` and admitted "numerical values are synthetic to demonstrate the principle"

Repo DOES have real `risk_parity` code in `alpha_engine/backtest/portfolio.py` — but inception didn't cite that path; it cited a fake file.

**REVISED truthful chain length: rounds 1-3 only.**

| Round | Verdict |
|---|---|
| 1 (deepseek) | ✓ on-topic + grounded |
| 2 (xai) | ✓ on-topic, asked for evidence |
| 3 (cerebras) | ✓ on-topic, abstract math (ungrounded but not fabricated file paths) |
| 4 (inception) | 🔴 fabricated file path + synthetic numbers presented as analysis |
| 5-10 | broken chain / off-topic |

## Critical v0.2 fix added (CHAIN-AMPLIFIES-FABRICATION)

Without grounding, round 5+ would inherit round 4's fake "risk-parity penalty" framing as fact and build on it — multiplying the fabrication damage. This is more dangerous than single-shot fabrication because the chain mechanism propagates errors.

**v0.2 must add: grounding-check between every round.** Before round N+1 runs, verify that round N's `file_paths_cited` actually exist on disk. Reject + redo if any cited path is fake.

```python
# pseudocode for grounding-check
for path in round_response.get('file_paths_cited', []):
    if not Path(path).exists():
        flag_fabrication(round_num, path)
        # Force meta-round to surface this in next-question
```

## Final acceptance verdict — REVISED

| Criterion | Result |
|---|---|
| ≥8/10 rounds healthy | ❌ 5-6/10 |
| ≥6/9 meta-rounds non-redundant | ⚠ 3 trustworthy, 6 lower-quality |
| RUN_LOG.md captures full chain | ✓ |
| ≥1 fabrication-flag triggered | ✓ inception self-flagged moderate |
| Cost ≤$0.50 | ✓ $0.07 |
| **TRUSTWORTHY chain length** | **3 rounds** (not 4) |

## Recommendation REVISED

v0.2 must add ground-truth checking + drift-anchor + key pre-flight + adapter fixes. Currently only suitable as research tool, not production decision-support.
