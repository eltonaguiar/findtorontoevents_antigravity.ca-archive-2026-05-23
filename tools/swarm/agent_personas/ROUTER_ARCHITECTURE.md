# Persona Router Architecture

**Status:** design draft (2026-05-04). Not yet implemented. Inspired by Kimi's two-layer routing pattern that the user surfaced after dispatching the generative invent-personas subagent. This doc supersedes "ask Mercury to invent personas" as the **primary** mechanism. The generative approach becomes the **fallback** path only.

## Why routing beats generation

Generation pitfalls we'd hit otherwise:
- **Persona drift** — every call produces slightly different personas; can't compare results across runs.
- **Hallucinated specialists** — model invents "Kafka Consensus Engineer" for a problem that doesn't need one.
- **Latency + cost** — every problem pays for design-time LLM calls before any actual work happens.
- **Unauditability** — no versioning; persona quality varies per random seed.

Routing wins:
- **Deterministic** — same input → same persona selection. Reproducible.
- **Fast** — keyword + embedding match runs in <50ms; no LLM call needed for the common case.
- **Versioned library** — personas are committed files; changes go through PR review.
- **Auditable** — routing decisions log which personas matched, with confidence scores.
- **Composable** — multi-step tasks chain via explicit `[HANDOFF: <persona>]` tags rather than implicit "next agent figures it out."

## Two-layer architecture

```
problem.md → [Layer 1: Domain Router] → base persona(s) (1-3)
                                          ↓
                              [Layer 2: Capability Matcher] → variant + tool spec
                                          ↓
                              [Orchestrator] → fan-out → run
                                          ↓
                              [Handoff Parser] → next persona | done
                                          ↓
                              [Fallback: invent_personas] (only if no match ≥ confidence threshold)
```

### Layer 1 — Domain Router

**Input:** problem text + optional `--hint <tag>`
**Output:** ranked list of base persona names with confidence scores

**Implementation:** `tools/swarm/persona_router.py`
- Pass 1: regex/keyword matcher against `tools/swarm/agent_personas/INDEX.md` "trigger keywords" column (we'll add this column). Examples:
  - `race condition`, `stopPropagation`, `mutex`, `setTimeout` → `race-condition-specialist`
  - `timezone`, `UTC`, `getMonth`, `Date(`, `year wrap` → `datetime-timezone-specialist`
  - `MutationObserver`, `React reconciliation`, `inline style` → `react-dom-specialist`
  - `forex`, `EUR`, `JPY`, `pip`, `pair` → `forex-specialist`
  - `crypto`, `BTCUSDT`, `funding rate` → `crypto-specialist`
  - …etc.
- Pass 2: lightweight embedding similarity (optional — only if pass 1 returns 0 high-confidence matches). Use a small local embedder (sentence-transformers all-MiniLM-L6-v2 or simpler hash-based) over the first 200 tokens of each persona's `Scope` section. Keeps inference local; no LLM call.
- Pass 3: fallback to one tiny LLM call against `inception` (Mercury, fast+cheap) for a JSON output `{primary_persona, confidence, alternates}`. Only fires if both prior passes underperform.

**Confidence thresholds:**
- ≥0.7 → confident match; route directly
- 0.4-0.7 → return top-3 candidates, run all in parallel + add a coordinator
- <0.4 → fallback to `invent_personas.py` (generative path); log as "novel domain"

### Layer 2 — Capability Matcher

**Input:** selected base persona(s) + problem metadata
**Output:** specialization variant + tool requirements + depth/format

**Decision axes (orthogonal):**
- **Tools needed:** static-only / web-fetch / code-exec / playwright / FTP / gh-cli
- **Depth:** quick (single round, 1 engine) / standard (3-round × 5-engine) / deep (3-round × 8-engine + red-team)
- **Output format:** prose / structured JSON / code patch / playwright test / PR comment
- **Verification required:** none / unit-test / live-runtime-trace / human-eyeball

**Implementation:** add a `variants:` block to each persona file's frontmatter with axis-keyed sub-prompts. Matcher reads the axes from the problem metadata (or asks user to confirm via single prompt). Default to "standard depth + prose output + unit-test verification" when ambiguous.

### Handoff protocol

Every persona's required output format includes:

```markdown
## Next step
[HANDOFF: <persona-name> | DONE]
**Reason:** <one sentence>
**Context to pass:** <bullet list of facts/files/lines the next persona needs>
```

The orchestrator parses this tag after each persona's output and:
- `DONE` → run the coordinator-synthesizer to produce final report
- `[HANDOFF: <persona>]` → invoke that persona with the context block prepended to its prompt

Multi-step tasks are explicit. No implicit "next agent figures it out."

### Fallback — generative invent-personas

When Layer 1 returns confidence <0.4 across the entire library, fall back to the generative `invent_personas.py` (the subagent currently building this — its output becomes a NEW persona file, gets reviewed by a human, and is committed to the library so future runs of the same domain skip the fallback). The generative path is **rare-by-design** — every successful generation should reduce future generation calls by adding to the library.

## File layout (after full implementation)

```
tools/swarm/
  persona_router.py              ← new (Layer 1)
  capability_matcher.py          ← new (Layer 2)
  handoff_parser.py              ← new (parse [HANDOFF: x] tags)
  invent_personas.py             ← FALLBACK path (subagent currently building)
  agent_personas/
    INDEX.md                     ← extend with trigger_keywords column + variants block
    ROUTER_ARCHITECTURE.md       ← this file
    INVENT_PERSONAS_PROTOCOL.md  ← rewritten as fallback-path doc
    blueprints/                  ← generated test blueprints (rare; only when fallback fires)
    *.md                         ← existing personas; updated to include
                                   trigger_keywords + variants frontmatter + Next-step section
  swarm_dispatch.ps1             ← extend to call router first; pass results to fan-out
```

## Implementation phases

**Phase 1 — passive routing (1 day).** Build `persona_router.py` with regex pass only. Add `trigger_keywords:` to each persona's frontmatter. Output: a logging-only router that prints what IT would have selected, but doesn't change current behavior. Lets us validate routing decisions against actual swarm runs without breaking anything.

**Phase 2 — active routing (1 day).** Wire router into `swarm_dispatch.ps1` and `swarm_run.py` as `--auto-route`. Default off; manually opt-in via flag.

**Phase 3 — capability matcher + variants (2 days).** Add `variants:` block to each persona; build matcher; wire in.

**Phase 4 — handoff protocol (1 day).** Add `## Next step` section to every persona's required output format. Build `handoff_parser.py`. Wire orchestrator to chain.

**Phase 5 — fallback integration (0.5 day).** When router confidence <0.4, invoke `invent_personas.py` (already being built); after generation, prompt human to review + commit before re-running.

**Phase 6 — embedding pass (optional, 1 day).** Add local embedding similarity to Layer 1 if regex matches alone underperform.

Total: ~6.5 days for the complete two-layer + handoff system.

## What ships first

If short on time, **Phase 1 alone** is the highest-leverage win — it gives us deterministic routing logs we can compare to actual swarm runs to measure how often routing would have picked the right specialist. Do not build Phases 3-4 until Phase 1's data shows the regex-only router is matching ≥80% of recent runs.

## Blast radius vs the dispatched subagent's work

The subagent currently building `invent_personas.py` produces:
- `tools/swarm/invent_personas.py`
- `tools/swarm/agent_personas/INVENT_PERSONAS_PROTOCOL.md`
- `.claude/commands/swarm-invent.md`
- `tools/swarm/agent_personas/blueprints/` directory

None of those conflict with this router architecture. The subagent's work becomes the FALLBACK path. After it commits, we:
1. Rewrite `INVENT_PERSONAS_PROTOCOL.md` to clarify it's the fallback (not the primary mechanism).
2. Build phase 1 router on top.

🤖 Authored 2026-05-04 by the swarm-orchestrating Claude after the user pointed out that Kimi's actual production architecture uses routing, not generation.
