#!/usr/bin/env python3
"""One-shot swarm runner: fan a single prompt to N engines in parallel.

Lighter-weight alternative to swarm_dispatch.ps1 (which is PR-review specific
and PowerShell-only). Pure Python, cross-platform, no PR semantics.

Usage:
    python tools/swarm/swarm_run.py \\
        --prompt-file path/to/prompt.md \\
        --engines deepseek,xai,kilo,gemini \\
        [--out-dir swarm_runs/<auto-ts>] \\
        [--max-parallel 4] [--json-strict] [--pr 123]

Default --out-dir: swarm_runs/run_<UTC-timestamp>/
Per-engine output: <out-dir>/<engine>.json + <engine>.json.raw.txt
Run summary: <out-dir>/_summary.json (engines, ok-count, durations)
Stats: re-run python tools/swarm/swarm_stats.py to see ZOMBIE/LOW_OK_RATE flags.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WORKER = REPO / "tools" / "swarm" / "worker_runner.py"

ALL_ENGINES = (
    "claude", "gemini", "opencode", "kilo", "copilot",
    "freebuff",
    "deepseek", "cerebras", "xai", "inception", "ollama_cloud",
)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def run_one(engine: str, prompt_file: Path, out_file: Path,
            *, pr: int | None, json_strict: bool, model: str | None) -> dict:
    cmd = [sys.executable, str(WORKER),
           "--engine", engine,
           "--prompt-file", str(prompt_file),
           "--out-file", str(out_file)]
    if pr is not None:
        cmd += ["--pr", str(pr)]
    if json_strict:
        cmd += ["--json-strict"]
    if model:
        cmd += ["--model", model]
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              timeout=900, shell=False)
        rc = proc.returncode
        stderr_tail = (proc.stderr or "")[-300:].strip()
    except subprocess.TimeoutExpired:
        rc, stderr_tail = -1, "TIMEOUT after 900s"
    except Exception as e:
        rc, stderr_tail = -2, f"{type(e).__name__}: {e}"
    elapsed = round(time.time() - t0, 2)

    out_size = 0
    if out_file.exists():
        try:
            out_size = out_file.stat().st_size
        except Exception:
            pass

    return {
        "engine": engine,
        "rc": rc,
        "elapsed_s": elapsed,
        "out_file": str(out_file),
        "out_size": out_size,
        "stderr_tail": stderr_tail,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prompt-file", type=Path)
    ap.add_argument("--engines",
                    help="comma-separated engine names. Use 'all' for everything.")
    ap.add_argument("--out-dir", type=Path)
    ap.add_argument("--max-parallel", type=int, default=4)
    ap.add_argument("--pr", type=int, default=None,
                    help="PR number to substitute into {{PR_NUMBER}} in prompt")
    ap.add_argument("--json-strict", action="store_true",
                    help="add JSON-only framing for engines that ignore contracts (gemini)")
    ap.add_argument("--model", help="override model for all engines that accept --model")
    ap.add_argument("--list-engines", action="store_true",
                    help="print supported engine names and exit")
    args = ap.parse_args()

    if args.list_engines:
        print("\n".join(ALL_ENGINES))
        return 0

    if not args.prompt_file or not args.engines:
        ap.error("--prompt-file and --engines required (or use --list-engines)")
    if not args.prompt_file.exists():
        print(f"prompt file not found: {args.prompt_file}", file=sys.stderr)
        return 2

    if args.engines.lower() == "all":
        engines = list(ALL_ENGINES)
    else:
        engines = [e.strip() for e in args.engines.split(",") if e.strip()]
    bad = [e for e in engines if e not in ALL_ENGINES]
    if bad:
        print(f"unknown engines: {bad}; supported: {ALL_ENGINES}", file=sys.stderr)
        return 3

    out_dir = args.out_dir or (REPO / "swarm_runs" / f"run_{_now()}")
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[swarm-run] out: {out_dir}")
    print(f"[swarm-run] engines: {','.join(engines)} (parallel={args.max_parallel})")

    results = []
    with ThreadPoolExecutor(max_workers=args.max_parallel) as ex:
        future_map = {
            ex.submit(run_one, eng, args.prompt_file,
                      out_dir / f"{eng}.json",
                      pr=args.pr, json_strict=args.json_strict,
                      model=args.model): eng
            for eng in engines
        }
        for fut in as_completed(future_map):
            r = fut.result()
            tag = "OK" if r["rc"] == 0 and r["out_size"] >= 200 else "FAIL"
            print(f"  [{tag:4}] {r['engine']:<13} rc={r['rc']:>3} "
                  f"{r['elapsed_s']:>6.1f}s  {r['out_size']:>7}B")
            if r["stderr_tail"] and r["rc"] != 0:
                print(f"           err: {r['stderr_tail'][:200]}")
            results.append(r)

    summary = {
        "ts_utc": _now(),
        "out_dir": str(out_dir),
        "prompt_file": str(args.prompt_file),
        "prompt_bytes": args.prompt_file.stat().st_size,
        "engines": engines,
        "json_strict": args.json_strict,
        "results": results,
        "ok_count": sum(1 for r in results if r["rc"] == 0 and r["out_size"] >= 200),
        "total": len(results),
    }
    (out_dir / "_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n[swarm-run] {summary['ok_count']}/{summary['total']} ok. "
          f"summary: {out_dir / '_summary.json'}")
    return 0 if summary["ok_count"] > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
