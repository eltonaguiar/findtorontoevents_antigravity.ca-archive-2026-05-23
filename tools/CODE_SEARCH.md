# Code Search — two-layer codebase navigation

This repo ships two complementary search layers. Use both — they answer
different questions.

## Overview

### Layer 1 — STRUCTURAL (graphify)

Graph of definitions, references, and call edges. Answers
"**where is X defined**" / "**what calls Y**" / "**how do A and B connect**".

- Store: `graphify-out/graph.json` (~289k nodes).
- Query: the `graphify-ask` skill (reads the graph, no LLM cost).
- Refresh: `graphify update .` (incremental re-extract).

### Layer 2 — SEMANTIC (`tools/code_index.py`)

Fuzzy intent search over file content. Answers "**find code that does X**"
when you don't know the symbol name or file.

- Store: `graphify-out/code_index/store.npz`.
- Zero external deps beyond `numpy` + a local Ollama embed model. No API cost.

## When to use which

| You want to...                              | Layer       | Tool                    |
|----------------------------------------------|-------------|-------------------------|
| Find where a function/class is defined       | STRUCTURAL  | `graphify-ask` skill    |
| Find every caller of a symbol                | STRUCTURAL  | `graphify-ask` skill    |
| Trace how two modules connect                | STRUCTURAL  | `graphify-ask` skill    |
| Find code "that does X" (no symbol in mind)  | SEMANTIC    | `code_index.py query`   |
| Locate a feature by behavior / intent        | SEMANTIC    | `code_index.py query`   |
| Exact string / regex match                   | —           | `grep` / ripgrep        |

## code_index.py commands

```
python tools/code_index.py build                          # build / incremental refresh
python tools/code_index.py query "rate limit binance fallback"
python tools/code_index.py query "outcome resolver win threshold" -k 15
python tools/code_index.py stats
```

- `build` — (re)embed source files into the store. Incremental: see caching below.
- `query "<text>" [-k N]` — semantic search; prints `rank. [score] file:start-end`.
  `-k` sets result count (default 10).
- `stats` — index path, chunk/file counts, embedding dim, in-memory size, cache count.

Example output:

```
query: "rate limit binance fallback"   (61234 chunks searched)

 1. [0.612] alpha_engine/api_failover.py:88-137
 2. [0.589] tools/binance_client.py:12-61
 ...
```

## How it works

- Indexes ~8.9k git-tracked source files (`git ls-files`, filtered by extension:
  `.py .js .jsx .ts .tsx .php .html .css .md .sql .pine .yml .yaml .sh .ps1`).
- Skips noise: data dumps (`json`/`joblib`/`pkl`/`parquet`/`npz`/`csv`), minified
  `_next` chunks, `node_modules/`, `build/`, `dist/`, `vendor/`, `graphify-out/`,
  `.min.`/`.bundle.` files, and anything over 400 KB.
- Splits each file into 50-line windows with 10-line overlap (max 5000 chars/chunk).
- Embeds each chunk to a 768-dim vector via Ollama `nomic-embed-text`; vectors are
  unit-normalized so cosine similarity is a plain dot product.
- Store: all vectors in `graphify-out/code_index/store.npz`.
- Query: embed the query text, brute-force `vecs @ q` over the whole store with
  numpy, return top-k. No vector DB, no server.
- Incremental build: each file's embeddings are cached by a content hash under
  `graphify-out/code_index/cache/`, so re-running `build` after edits only
  re-embeds the changed files.

## Prerequisites

- Ollama running on `127.0.0.1:11434` with the embed model pulled:

  ```
  ollama serve
  ollama pull nomic-embed-text
  ```

- Env overrides (optional):
  - `CODE_INDEX_OLLAMA` — Ollama base URL (default `http://127.0.0.1:11434`).
  - `CODE_INDEX_MODEL` — embed model name (default `nomic-embed-text`).

`build` and `query` preflight the model and fail fast with a clear message if
it is not ready.

## Troubleshooting

- **`model '...' not found` / HTTP 404** — the model isn't pulled. Run
  `ollama pull nomic-embed-text`.
- **`cannot reach Ollama` / connection refused** — use `127.0.0.1`, NOT
  `localhost`. On Windows `localhost` resolves to `::1` (IPv6) first, but Ollama
  binds IPv4-only — the v6 attempt is refused. The default URL already uses
  `127.0.0.1`; only set `CODE_INDEX_OLLAMA` with an explicit IPv4 host.
- **HTTP 500 on a chunk** — context overflow; `embed()` auto-retries with
  progressively shorter text, so transient 500s self-heal.
- **`no index — run ... build`** — query before build; run `build` first.
