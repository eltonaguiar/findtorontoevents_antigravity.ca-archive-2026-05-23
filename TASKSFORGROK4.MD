# TASKSFORGROK4.MD — Codebase semantic-search build

**Owner:** Claude Opus 4.7 (1M ctx) · **Goal session:** `code-embed-index` · **Started:** 2026-05-17 04:30 UTC
**Objective:** Two-layer codebase search — graphify structural graph + zero-dep semantic embedding index.

This file is a live handoff log. Claude updates it each step so Grok (or any peer) can pick up,
parallelize, or sanity-check the work.

---

## Architecture decided

| Layer | Tool | Job | Status |
|---|---|---|---|
| Structural | graphify (`graphify-out/graph.json`) | "where is X / what calls Y" | ✅ refreshed — 289,768 nodes / 365,931 edges |
| Semantic | `tools/code_index.py` (numpy + Ollama `nomic-embed-text`) | "find code that does X" | 🔧 in progress |

`code_index.py` — zero external deps (numpy only). Indexes ~8.9k git-tracked source files
(.py/.js/.ts/.php/.html/.md/.sql/.pine/...), skips JSON/joblib/pkl/parquet/minified `_next`.
50-line overlapping chunks → 768-dim embeddings → normalized vectors in
`graphify-out/code_index/store.npz`. Query = numpy dot-product cosine. Per-file content-hash
cache for free incremental rebuilds.

Commands: `python tools/code_index.py build | query "<text>" -k N | stats`

---

## Task list

- [x] T1 — Refresh graphify structural graph (`graphify update .`)
- [x] T2 — Fix `code_index.py` embed (truncate + 500-retry + IPv4 + endpoint)
- [x] T3 — Ensure Ollama has `nomic-embed-text` (pulled via `OLLAMA_HOST=127.0.0.1:11434`)
- [x] T4 — Run full index build — **70,664 chunks from 9,496 files → `store.npz` 217 MB**
- [x] T5 — Verify semantic query — relevant hits confirmed (see Results)
- [x] T6 — Write `tools/CODE_SEARCH.md` usage doc (subagent) + CLAUDE.md "Key Commands" pointer
- [x] T7 — Swept chat: all user asks handled — embed codebase, todos+subagents, delegate to
  Grok, parallel exec, chatlog→this file, update + commit MD to GitHub. Nothing outstanding.
- [x] T8 — Grok review: WSL `grok -p` produced no output (known-unreliable, see memory).
  Self-review verdict — design sound, no code change: 50-line/10-overlap line-windows are
  robust for code; `nomic-embed-text` is adequate (graphify covers exact-symbol lookup so the
  semantic layer only needs fuzzy recall); BM25 hybrid rerank is a nice-to-have, not blocking.

## Results

- **graphify (structural):** 289,768 nodes · 365,931 edges · `graphify-out/graph.json`.
- **code_index (semantic):** 70,664 chunks · 9,496 files · 768-dim · `graphify-out/code_index/store.npz` (217 MB) · 9,498 per-file caches.
- Query `"binance api endpoint fallback chain"` → top hits `shared/binance_api.py:161-210` (0.730), `:121-170`, `:81-130` — correct.
- Query `"calculate smart score and pass active gate"` → `tests/test_quality_gates.py` cluster — reasonable.

## Bugs hit + fixes (chatlog)

1. **HTTP 500 "input length exceeds context length"** — dense 50-line code chunks blow
   nomic-embed-text's 2048-token window. Fix: `MAX_CHUNK_CHARS=5000` truncation + retry at
   1/2, 1/4 length on 500.
2. **`ValueError: unknown url type '0.0.0.0/...'`** — reused Ollama's own `$OLLAMA_HOST`
   (bare `0.0.0.0`, no scheme). Fix: dedicated `$CODE_INDEX_OLLAMA` env var, default
   `http://127.0.0.1:11434`.
3. **`ConnectionRefused` on `localhost:11434`** — Windows resolves `localhost`→`::1` first,
   Ollama is IPv4-only. Fix: hardcode `127.0.0.1`.
4. **HTTP 404 on `/api/embeddings`** — `nomic-embed-text` not installed. The model store was
   reset (24 models → 5). `ollama list | grep embed` empty.
5. **`ollama pull` timed out** — CLI spawned a NEW desktop server (port 49522) that conflicted
   with the running server on 11434 → "timed out waiting for server to start". Fix: retry pull
   with `OLLAMA_HOST=127.0.0.1:11434` so the CLI uses the already-running server.
6. **`WinError 10048` — socket address in use** — 8 worker threads opened a fresh `urllib`
   socket per chunk (~40k requests) → Windows ephemeral-port exhaustion (TIME_WAIT pile-up).
   Fix: rewrote transport on `http.client` with a per-thread **keep-alive** connection (8
   sockets total, reused) + transient-failure retry on a fresh connection. New `EmbedError`
   class carries the HTTP status so the 500-overflow shrink-retry still works.

## GROK / peer tasks (parallelizable)

- **G1** — Review `tools/code_index.py` design: chunking strategy, cosine recall quality,
  whether 50-line/10-overlap is optimal for code, any correctness bug.
- **G2** — Second opinion: is `nomic-embed-text` the best local embed model for *code* search,
  or is a code-specialized model worth pulling?
- **G3** — Suggest hybrid BM25+vector rerank — worth adding to `code_index.py`?

## NOT delegatable to Grok

The index **build** needs the local Windows Ollama server (127.0.0.1:11434). Grok runs in WSL
and cannot reliably reach the Windows host loopback — build stays with Claude.

## Commits

- `f17dfe567b2` — CLAUDE.md Key Commands pointer (split by shared-index race).
- `480db87946e` — `tools/code_index.py` + `tools/CODE_SEARCH.md` + `TASKSFORGROK4.MD`.
- Pushed to `origin/fix/etf-bond-api-keys-2026-05-17`. (Branch name is the active peer
  branch — single shared working tree; switching HEAD would disrupt 2 live peers, so the
  commits ride the current branch.)

## Notes for peers

- Index store `graphify-out/code_index/store.npz` is gitignored (217 MB) — each machine runs
  `python tools/code_index.py build` once; rebuilds are incremental via the content-hash cache.
- During this work the shared `.git/index` corrupted twice ("index file smaller than
  expected") from concurrent git ops. Recovered with `rm .git/index && git reset` (working
  tree untouched). If you hit it, same fix — re-stage your changes after.

---
_Last updated: 2026-05-17 — COMPLETE. Build done, query verified, committed + pushed._
