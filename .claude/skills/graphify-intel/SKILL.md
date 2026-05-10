---
name: graphify-intel
description: Use when investigating cross-file relationships in this repo (callers/callees, blocklist surfaces, drift→quarantine→exec chain, dashboard payload flow). Wraps `graphify` knowledge-graph queries instead of grep-and-pray. Triggers — "where is X used", "what depends on Y", "trace the flow from Z to W", "find all callers of …", or any cross-file map question that would otherwise need 3+ Grep/Glob roundtrips.
---

# `/graphify-intel` — query the repo knowledge graph

Wraps the `graphify` CLI (https://github.com/safishamsi/graphify) for fast, evidence-backed cross-file investigation in `findtorontoevents_antigravity.ca`. Replaces a chain of Grep/Glob/Read calls with one targeted graph traversal.

## When to use

- "Where is `BLOCKED_SOURCE_SYSTEMS` referenced?" — `graphify query`
- "Trace pick from `smart_picks_engine.py` to `dashboard_data.json`" — `graphify path`
- "Explain `is_blocked_pick`" — `graphify explain`
- "What depends on `quality_gates.passes_active_gate`?" — `graphify query`
- Any cross-file investigation that would normally cost 3+ Grep roundtrips

## When NOT to use

- Single known-path Read (just use `Read`)
- Single literal string Grep (just use `Grep`)
- Anything outside this repo (graph only covers the audit subset; see `Coverage`)
- Stale graph (>7 days since last `graphify update`) — refresh first

## Coverage

Graph is built over **audit-relevant subdirs only** to keep token cost down:

- `audit_trail/` — quality gates, dashboard generator, blocklist, drift integration
- `audit_dashboard/` — template + payload data + JS filters
- `alpha_engine/` — strategy modules, blocklists, mysql sync, generators

NOT in graph (use grep/Read for these):
- `live-monitor/` (sports), `tools/swarm/`, `TORONTOEVENTS_ANTIGRAVITY/`, `tests/`, `.github/workflows/`
- Documentation (`docs/`, `reports/`, `updates/`) — query the source instead

If you need cross-cutting answer touching out-of-graph files, fall back to `Grep` and note the gap.

## Commands

### Quick reference

```bash
# Search the graph by question
graphify query "where is BLOCKED_SOURCE_SYSTEMS read?" --graph graphify-out/audit_trail/graph.json

# Shortest path between two nodes (file/function/symbol)
graphify path "alpha_engine/smart_picks_engine.py" "audit_dashboard/data/dashboard_data.json" --graph graphify-out/audit_trail/graph.json

# Plain-language explanation of a node + neighbors
graphify explain "audit_trail.quality_gates.is_blocked_pick" --graph graphify-out/audit_trail/graph.json

# Re-extract code (AST only, no LLM, fast — for stale graph after edits)
graphify update audit_trail
```

### Workflow

1. **Pick the question.** Write it as a sentence — `graphify query` does BFS over node descriptions.
2. **Run the query.** Default BFS; pass `--dfs` for deep dives.
3. **Read `GRAPH_REPORT.md` first** if the question is broad (key concepts + surprising connections + suggested questions). Path: `graphify-out/audit_trail/GRAPH_REPORT.md`.
4. **Cite the source line numbers** the graph returns, then `Read` only those exact spans (saves context vs reading whole files).
5. **Re-run extract if you've edited code** — `graphify update audit_trail` is AST-only, ~30s. Don't run full `graphify extract` mid-session (LLM calls + minutes).

## Output paths

```
graphify-out/audit_trail/
├── graph.html        # interactive browser viz
├── GRAPH_REPORT.md   # auto-summary
└── graph.json        # queryable graph
```

The skill assumes the `audit_trail` extraction. If you ran it on a different subset, swap `--graph` accordingly.

## Refresh policy

- After **AST-touching changes** (new function, renamed symbol, deleted file): `graphify update audit_trail`
- After **major refactors**: `graphify extract audit_trail --backend ollama --model qwen3-coder:480b-cloud --no-cluster` (rebuilds with semantic LLM phase)
- After **clustering would help** (e.g., new module subsystem): `graphify cluster-only audit_trail`

## API key / backend setup

This repo's environment has:
- `CEREBRAS_API`, `DEEPSEEK_API`, `GROQ_API_KEY` — NOT supported by graphify directly.
- Ollama running locally with `qwen3-coder:480b-cloud` — **use this**.

```bash
graphify extract <path> --backend ollama --model qwen3-coder:480b-cloud --max-concurrency 2 --token-budget 30000
```

If you have `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` exported, drop the `--backend` flag and graphify auto-detects.

## Wire-Up Rule note

This skill is opt-in. The graph itself is gitignored (`graphify-out/` ~ tens of MB). If a future investigation cites graph evidence, paste the relevant snippet into the PR / commit so reviewers without graphify installed can still verify.

## Examples

### Example 1 — Where is `BLOCKED_SOURCE_SYSTEMS` enforced?

```bash
graphify query "every file that reads BLOCKED_SOURCE_SYSTEMS" --graph graphify-out/audit_trail/graph.json
```

Expected output (rough): `audit_trail/quality_gates.py:1195 (definition)`, `audit_trail/quality_gates.py:4863 (passes_active_gate enforcement)`, `audit_trail/quality_gates.py:_other_callsites`, `tests/test_quarantine_unit_blocklist.py (test fixture)`, etc.

### Example 2 — Pick lifecycle

```bash
graphify path "alpha_engine.smart_picks_engine.generate_smart_picks" "audit_dashboard.template.html" --graph graphify-out/audit_trail/graph.json
```

Returns the chain of calls + intermediate JSON files between pick generation and template render.

### Example 3 — Explain a component

```bash
graphify explain "audit_trail.dashboard_generator._compute_hf_decay_watchlist" --graph graphify-out/audit_trail/graph.json
```

Returns purpose + neighbors (callers, callees, related symbols) for the function.

## Failure modes

| Symptom | Fix |
|---|---|
| `graph.json not found` | Run `graphify extract audit_trail --backend ollama --model qwen3-coder:480b-cloud` first |
| Stale results after refactor | `graphify update audit_trail --force` |
| Query returns nothing for a real symbol | Symbol may live outside the audit-only subset; fall back to `Grep` |
| LLM timeout | Bump `--api-timeout 1200`; reduce `--max-concurrency` to 1 |
| Cluster too coarse | `graphify cluster-only audit_trail` to re-cluster with current Leiden settings |

## Companion docs

- Hedge-libs disposition (sister POC takeover): `updates/2026-05-10-hedge-libs-poc-disposition.md`
- Blocklist history schema: `audit_trail/BLOCKLIST_HISTORY_SCHEMA.md`
- Action plan: `updates/2026-05-10-js-error-audit-action-plan.md`
- Live work log: `CLAUDE1.MD`
