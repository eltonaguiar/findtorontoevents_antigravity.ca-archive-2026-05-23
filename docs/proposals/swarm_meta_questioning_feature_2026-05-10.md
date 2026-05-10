---
name: swarm-meta-questioning
description: PROPOSAL — Multi-round swarm with model-family rotation + interleaved meta-rounds that synthesize the next round's question from prior round's output. Each meta-round saves "what to ask next" reasoning as a reusable artifact.
status: PROPOSAL — first run is `swarm_runs/10round_<UTC>/` from 2026-05-10
---

# Swarm Meta-Questioning Feature — Proposal

**Author:** Windows-side Claude Code, 2026-05-10
**Why:** Single-shot N-engine swarms produce a snapshot of agreement/disagreement. They don't *evolve*. A multi-round swarm with INTERLEAVED meta-rounds asks engines "given what we just learned, what should we ask next?" — preventing rehash + pushing into untested ground each round.

## Concept

```
Round 1 (engine A) — seed question
   ↓
Meta-round 1 (3 engines) — "what should round 2 ask, given round 1 output?"
   ↓
Round 2 (engine B) — answers the synthesized meta-question
   ↓
Meta-round 2 (3 engines) — "what should round 3 ask?"
   ↓
... (10 rounds + 9 meta-rounds)
   ↓
Final aggregation: 10 progressively-refined analyses + 9 meta "what we learned" artifacts
```

## Why this beats single-shot fanout

| Pattern | Pro | Con |
|---|---|---|
| **N-engine fanout (current)** | Fast, captures disagreement | Static; engines may rehash; no progressive refinement |
| **Multi-turn followup (current `swarm-followup` skill)** | Multi-stage chain | Same engine through all stages; no model diversity |
| **Meta-questioning (this proposal)** | Different model per round + meta-engines pick the next question | More expensive (~10x); requires orchestration |

Best for: production-readiness audits, policy decisions, anywhere the question itself evolves as evidence comes in.

## Implementation

### Engine rotation per round

Each round uses a different model FAMILY (not just different model). For 10 rounds:

| Round | Engine | Family |
|---|---|---|
| 1 | deepseek | DeepSeek (Chinese transformer, v4-flash) |
| 2 | xai | xAI Grok |
| 3 | cerebras | Cerebras gpt-oss-120b (open weights) |
| 4 | inception | Inception Mercury-2 |
| 5 | kimi | Moonshot Kimi |
| 6 | groq | Groq-hosted Llama |
| 7 | gemini_api | Google Gemini |
| 8 | github_models | GitHub-hosted (Phi, etc.) |
| 9 | openrouter | OpenRouter multi-provider |
| 10 | ollama_cloud | Ollama Cloud |

Cross-family diversity defends against single-family bias (e.g. all GPT-derivatives sharing training data).

### Meta-round engine pool (constant across all 9 meta-rounds)

```
deepseek + xai + cerebras
```

3 engines for fast consensus. Strict JSON output schema.

### Meta-round prompt template

```
# Meta-round N — What should round N+1 ask?

You are reviewing the previous round's swarm output. Goal: synthesize the BEST follow-up question for round N+1 that exposes weakness in the prior analysis or pushes deeper into a high-leverage area.

## Previous round context
Round N engine: <name>
Round N question: <text>

## Previous round response (excerpt, first 2000 chars)
<truncated>

## Your task
Output JSON:
{
  "next_round_question": "<single concrete question>",
  "rationale": "<why this question, what gap it exposes>",
  "expected_evidence_required": [...],
  "fabrication_traps_to_watch": [...]
}

Be ruthless. The next round must NOT just rehash the prior round. Push into untested ground.
```

### Output structure

```
swarm_runs/10round_<UTC>/
├── round_01/
│   ├── prompt.md
│   ├── deepseek.json
│   ├── deepseek.json.raw.txt
│   └── _summary.json
├── meta_01/
│   ├── prompt.md
│   ├── deepseek.json
│   ├── xai.json
│   ├── cerebras.json
│   └── synthesized_next_question.md       ← saved meta-analysis
├── round_02/
│   ├── prompt.md (= synthesized_next_question.md from meta_01)
│   ├── xai.json
│   └── ...
├── meta_02/
│   └── synthesized_next_question.md
... (round_10 + meta_09)
└── RUN_LOG.md                             ← end-to-end audit log
```

The 9 `meta_NN/synthesized_next_question.md` files are the **persisted "what to ask next" reasoning** — reusable as evidence of the question evolution.

### Cost + time

Per round: ~1-3 min, ~$0.005-0.02 cost.
Per meta-round: ~1-2 min (3 engines parallel), ~$0.005 cost.
Total: 10 rounds + 9 meta = 19 swarm calls = **~30-60 min, ~$0.15-0.40**.

## Hard rules (enforced via prompt)

1. Every performance claim in any round must be labeled `(asset_class | n | timeframe)` per session protocol.
2. Engines must cite file paths from prompt context — never invent.
3. Meta-rounds output STRICT JSON for next-round-question parsing.
4. Round N+1 prompt includes Round N response (full or excerpted) so the chain is auditable.
5. Fabrication-flag in every round's required output.

## Skill invocation (after ship)

```bash
# Default: 10 rounds, mixed engines, production-readiness seed
/swarm-meta-questioning

# Custom: shorter run, custom seed prompt
/swarm-meta-questioning --rounds 5 --seed-file my_question.md

# Replay a stored run with a new meta-engine pool
/swarm-meta-questioning --replay swarm_runs/10round_20260510T030000Z --meta-engines deepseek,kimi
```

## Failure modes

| Mode | Detection | Handling |
|---|---|---|
| Engine timeout | swarm_run.py rc != 0 | log + continue with empty round response |
| Engine returns garbage / hallucination | parse fail in meta-round | meta-round flags + suggests redo |
| Same question repeats across rounds | meta-round detects rehash | meta-round forced to flag REHASH and pivot |
| Cost cap exceeded | running tally vs `--cost-cap-usd` | abort gracefully + write partial RUN_LOG.md |
| Engines all agree (low disagreement signal) | meta-round computes pairwise similarity | flag CONSENSUS_LOCK — recommend stop or change seed |

## Invocation as proper skill (after first-run iteration)

Ship as `.claude/skills/swarm-meta-questioning/SKILL.md` with:
- Frontmatter: name, description, aliases (mqswarm, multi-round-swarm)
- Workflow steps (the runner script)
- Output format spec
- Cost cap default
- Cross-skill calls: spawns `swarm-second-opinion` for tie-break if meta-rounds disagree

## First-run reference

This proposal was authored AS the first run was launched. The first run lives at `swarm_runs/10round_<UTC>/` (UTC stamp visible in dir name). After completion, lessons learned from the first run feed into v0.2 of this proposal.

## Open questions

1. Should meta-rounds also rotate engine families (not just constant pool)? **Tradeoff:** consistency vs diversity.
2. Should round N+1 see ALL prior rounds' outputs or only round N's? **Tradeoff:** richer context vs prompt-bloat.
3. Should the seed question be auto-generated (from current dashboard state) or user-provided? **Tradeoff:** user control vs automation.
4. Should the final aggregation produce a CONSENSUS_REPORT.md across all 10 rounds, or just the per-round artifacts? **Recommend:** both.
5. How to handle a round that returns ZERO bytes (kimi charmap issue, OpenRouter quota)? **Recommend:** retry once with fallback engine, then skip + log.

## Acceptance for v1 ship

1. Runs end-to-end <60min on default 10-round
2. ≥8/10 rounds healthy (engine response parseable + non-trivial)
3. ≥6/9 meta-rounds successfully synthesize a non-redundant next question
4. RUN_LOG.md captures full chain
5. ≥1 fabrication-flag triggered (proves verifier active)
6. Cost ≤$0.50

## Comparison: existing swarm tooling

| Tool | What it does | Gap this proposal fills |
|---|---|---|
| `swarm-run` | N-engine fanout, single prompt | No iteration |
| `swarm-followup` | Multi-stage YAML chain | Same engine throughout |
| `swarm-second-opinion` | Quick 3-engine consensus | Single round |
| `swarm-pr-review` | PR-specific N-engine | Single round, PR-only |
| **swarm-meta-questioning** | 10 rounds × different engines + 9 meta-synthesizers | NEW |
