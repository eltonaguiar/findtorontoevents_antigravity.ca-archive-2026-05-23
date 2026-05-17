#!/usr/bin/env python3
"""Zero-dependency semantic code search for this repo.

Indexes source files into a local vector store using Ollama's
`nomic-embed-text` model, then answers natural-language queries with a
brute-force cosine search (numpy). No vector DB, no server, no API cost.

This is the SEMANTIC layer ("find code that does X"). It complements the
graphify STRUCTURAL graph ("what calls Y") — see tools/graphify or the
graphify-ask skill. Use both.

Usage
-----
    python tools/code_index.py build              # full / incremental build
    python tools/code_index.py query "rate limit binance fallback"
    python tools/code_index.py query "..." -k 15  # more results
    python tools/code_index.py stats

Build is incremental: per-file embeddings are cached by content hash under
graphify-out/code_index/cache/, so re-running after a few edits only
re-embeds the changed files.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import numpy as np

# --- config -----------------------------------------------------------------
REPO = Path(__file__).resolve().parent.parent
STORE_DIR = REPO / "graphify-out" / "code_index"
CACHE_DIR = STORE_DIR / "cache"
STORE_NPZ = STORE_DIR / "store.npz"

# Dedicated var — do NOT reuse ollama's own $OLLAMA_HOST, which is often a
# bare host (e.g. "0.0.0.0") with no scheme and would break url parsing.
# 127.0.0.1, not "localhost": on Windows localhost resolves to ::1 first and
# Ollama (bound 0.0.0.0) is IPv4-only -> "connection refused" on the v6 try.
_OLLAMA = urlparse(os.environ.get("CODE_INDEX_OLLAMA", "http://127.0.0.1:11434"))
OLLAMA_HOST = _OLLAMA.hostname or "127.0.0.1"
OLLAMA_PORT = _OLLAMA.port or 11434
EMBED_PATH = "/api/embeddings"
MODEL = os.environ.get("CODE_INDEX_MODEL", "nomic-embed-text")

# Source extensions worth embedding. Data dumps (json/joblib/pkl/parquet/npz/
# csv/png) are deliberately excluded — they are noise for code search.
SOURCE_EXT = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".php", ".html", ".css",
    ".md", ".sql", ".pine", ".yml", ".yaml", ".sh", ".ps1",
}
# Path fragments to skip even if git-tracked (vendored / generated / minified).
SKIP_FRAGMENTS = (
    "node_modules/", "/_next/", "/build/", "/dist/", ".min.",
    "graphify-out/", "site-packages/", "/vendor/", ".bundle.",
)
MAX_FILE_BYTES = 400_000  # bigger than this is almost always a data file

CHUNK_LINES = 50
CHUNK_OVERLAP = 10
EMBED_WORKERS = 8
# nomic-embed-text context is 2048 tokens (~8k chars). Stay well under it —
# a dense 50-line code chunk can blow the limit and return HTTP 500.
MAX_CHUNK_CHARS = 5000


# --- file discovery ----------------------------------------------------------
def list_source_files() -> list[Path]:
    """Git-tracked source files, filtered by extension / path / size."""
    out = subprocess.run(
        ["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    files: list[Path] = []
    for rel in out:
        if Path(rel).suffix.lower() not in SOURCE_EXT:
            continue
        norm = rel.replace("\\", "/")
        if any(frag in norm for frag in SKIP_FRAGMENTS):
            continue
        p = REPO / rel
        try:
            if not p.is_file() or p.stat().st_size > MAX_FILE_BYTES:
                continue
        except OSError:
            continue
        files.append(p)
    return files


def chunk_text(text: str) -> list[tuple[int, int, str]]:
    """Split into overlapping line-windows. Returns (start_line, end_line, body)."""
    lines = text.splitlines()
    if not lines:
        return []
    chunks: list[tuple[int, int, str]] = []
    step = CHUNK_LINES - CHUNK_OVERLAP
    for start in range(0, len(lines), step):
        window = lines[start : start + CHUNK_LINES]
        body = "\n".join(window).strip()
        if body:
            chunks.append((start + 1, start + len(window), body))
        if start + CHUNK_LINES >= len(lines):
            break
    return chunks


# --- embedding ---------------------------------------------------------------
class EmbedError(Exception):
    """Carries the HTTP status so embed() can react to 500 (context overflow)."""
    def __init__(self, code: int, msg: str = ""):
        super().__init__(f"embed HTTP {code}: {msg}")
        self.code = code


# Per-thread keep-alive connection. Re-creating a socket per request exhausts
# Windows ephemeral ports under load -> WinError 10048; reuse avoids the churn.
_pool = threading.local()


def _conn() -> http.client.HTTPConnection:
    c = getattr(_pool, "conn", None)
    if c is None:
        c = http.client.HTTPConnection(OLLAMA_HOST, OLLAMA_PORT, timeout=120)
        _pool.conn = c
    return c


def _drop_conn() -> None:
    c = getattr(_pool, "conn", None)
    if c is not None:
        try:
            c.close()
        except OSError:
            pass
        _pool.conn = None


def _embed_raw(text: str) -> list[float]:
    """One embed call over the pooled connection. Retries transient socket /
    connection failures on a fresh connection."""
    payload = json.dumps({"model": MODEL, "prompt": text})
    headers = {"Content-Type": "application/json", "Connection": "keep-alive"}
    last: Exception | None = None
    for attempt in range(4):
        try:
            c = _conn()
            c.request("POST", EMBED_PATH, body=payload, headers=headers)
            resp = c.getresponse()
            data = resp.read()  # must drain before next request on keep-alive
            if resp.status != 200:
                raise EmbedError(resp.status, data[:200].decode("utf-8", "ignore"))
            return json.loads(data)["embedding"]
        except EmbedError:
            raise  # status errors handled by caller, connection still usable
        except (OSError, http.client.HTTPException) as e:
            last = e
            _drop_conn()
            time.sleep(0.25 * (attempt + 1))
    raise last  # type: ignore[misc]


def embed(text: str) -> np.ndarray:
    """Return a unit-normalized embedding. Truncates over-long input and, on a
    context-overflow 500, retries with progressively shorter text."""
    text = text[:MAX_CHUNK_CHARS]
    for budget in (MAX_CHUNK_CHARS, MAX_CHUNK_CHARS // 2, MAX_CHUNK_CHARS // 4):
        try:
            vec = _embed_raw(text[:budget])
            break
        except EmbedError as e:
            if e.code == 500 and budget > MAX_CHUNK_CHARS // 4:
                continue
            raise
    arr = np.asarray(vec, dtype=np.float32)
    norm = np.linalg.norm(arr)
    return arr / norm if norm else arr  # store normalized -> query = dot product


def file_cache_path(rel: str, content: str) -> Path:
    h = hashlib.sha1(f"{rel}\0{content}".encode("utf-8", "ignore")).hexdigest()
    return CACHE_DIR / f"{h}.npz"


def embed_file(p: Path) -> dict | None:
    """Return {'rel','vecs','meta'} for one file, using the per-file cache."""
    rel = str(p.relative_to(REPO)).replace("\\", "/")
    try:
        content = p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    chunks = chunk_text(content)
    if not chunks:
        return None

    cache = file_cache_path(rel, content)
    if cache.exists():
        d = np.load(cache, allow_pickle=True)
        return {"rel": rel, "vecs": d["vecs"], "meta": list(d["meta"])}

    vecs, meta = [], []
    for start, end, body in chunks:
        vecs.append(embed(f"file: {rel}\n{body}"))
        meta.append((rel, start, end))
    vecs_arr = np.vstack(vecs).astype(np.float32)
    meta_arr = np.array(meta, dtype=object)
    np.savez_compressed(cache, vecs=vecs_arr, meta=meta_arr)
    return {"rel": rel, "vecs": vecs_arr, "meta": list(meta_arr)}


# --- commands ----------------------------------------------------------------
def _preflight() -> None:
    """Fail fast with a clear message if Ollama / the model is not ready."""
    try:
        dim = embed("preflight").shape[0]
    except EmbedError as e:
        if e.code == 404:
            sys.exit(f"model '{MODEL}' not found — run: ollama pull {MODEL}")
        sys.exit(str(e))
    except OSError as e:
        sys.exit(f"cannot reach Ollama at {OLLAMA_HOST}:{OLLAMA_PORT} "
                 f"— is `ollama serve` up? ({e})")
    print(f"embed model '{MODEL}' ready (dim {dim})")


def cmd_build(_args) -> None:
    _preflight()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    files = list_source_files()
    print(f"source files: {len(files)}")

    all_vecs, all_meta = [], []
    done = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=EMBED_WORKERS) as ex:
        for res in ex.map(embed_file, files):
            done += 1
            if res:
                all_vecs.append(res["vecs"])
                all_meta.extend(res["meta"])
            if done % 250 == 0 or done == len(files):
                rate = done / max(time.time() - t0, 1e-6)
                print(f"  {done}/{len(files)} files  ({rate:.0f}/s)")

    if not all_vecs:
        sys.exit("no chunks embedded — aborting")
    vecs = np.vstack(all_vecs).astype(np.float32)
    meta = np.array(all_meta, dtype=object)
    np.savez(STORE_NPZ, vecs=vecs, meta=meta)
    print(f"\nstored {len(meta)} chunks from {len(all_vecs)} files "
          f"-> {STORE_NPZ.relative_to(REPO)}  ({vecs.nbytes/1e6:.0f} MB)")


def _load_store() -> tuple[np.ndarray, np.ndarray]:
    if not STORE_NPZ.exists():
        sys.exit("no index — run: python tools/code_index.py build")
    d = np.load(STORE_NPZ, allow_pickle=True)
    return d["vecs"], d["meta"]


def cmd_query(args) -> None:
    vecs, meta = _load_store()
    q = embed(args.text)
    scores = vecs @ q  # cosine — both sides normalized
    top = np.argsort(-scores)[: args.k]
    print(f'query: "{args.text}"   ({len(meta)} chunks searched)\n')
    for rank, i in enumerate(top, 1):
        rel, start, end = meta[i]
        print(f"{rank:2}. [{scores[i]:.3f}] {rel}:{start}-{end}")


def cmd_stats(_args) -> None:
    vecs, meta = _load_store()
    files = {m[0] for m in meta}
    cached = len(list(CACHE_DIR.glob("*.npz"))) if CACHE_DIR.exists() else 0
    print(f"index : {STORE_NPZ.relative_to(REPO)}")
    print(f"chunks: {len(meta)}")
    print(f"files : {len(files)}")
    print(f"dim   : {vecs.shape[1]}")
    print(f"size  : {vecs.nbytes/1e6:.0f} MB in memory")
    print(f"cache : {cached} per-file embedding caches")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build", help="build / incrementally refresh the index")
    qp = sub.add_parser("query", help="semantic search")
    qp.add_argument("text", help="natural-language query")
    qp.add_argument("-k", type=int, default=10, help="number of results")
    sub.add_parser("stats", help="show index stats")

    args = ap.parse_args()
    {"build": cmd_build, "query": cmd_query, "stats": cmd_stats}[args.cmd](args)


if __name__ == "__main__":
    main()
