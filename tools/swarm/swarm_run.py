#!/usr/bin/env python3
"""One-shot swarm runner: fan a single prompt to N engines in parallel.

Lighter-weight alternative to swarm_dispatch.ps1 (which is PR-review specific
and PowerShell-only). Pure Python, cross-platform, no PR semantics.

Two invocation modes:

1. **Flag mode (legacy, still supported):**

       python tools/swarm/swarm_run.py \\
           --prompt-file path/to/prompt.md \\
           --engines deepseek,xai,kilo,gemini \\
           [--out-dir swarm_runs/<auto-ts>] \\
           [--max-parallel 4] [--json-strict] [--pr 123]

2. **YAML-config mode:**

       python tools/swarm/swarm_run.py --config tools/swarm/examples/asset_class_audit.yaml

   The YAML supports `${VAR}` / `${VAR:-default}` substitution (via
   `tools.swarm.config_loader.load_config`) plus a special `${TS}` token
   resolved to the current UTC stamp (`YYYYMMDDTHHMMSSZ`). Schema:

       name: <free-form label>
       prompt_file: <path>
       engines:
         - name: deepseek
           model: deepseek-chat        # optional → --model
           json_strict: true            # optional → --json-strict (per-engine)
         - name: xai
       max_parallel: 4
       out_dir: swarm_runs/run_${TS}
       pr: 669                          # optional
       json_strict: false               # optional fleet-wide default

Default --out-dir: swarm_runs/run_<UTC-timestamp>/
Per-engine output: <out-dir>/<engine>.json + <engine>.json.raw.txt
Run summary: <out-dir>/_summary.json (engines, ok-count, durations)
Stats: re-run python tools/swarm/swarm_stats.py to see ZOMBIE/LOW_OK_RATE flags.
"""
from __future__ import annotations

import argparse
import json
import os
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
            *, pr: int | None, json_strict: bool, model: str | None,
            session_id: str | None = None,
            from_session: str | None = None,
            persist_session: bool = False) -> dict:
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
    if session_id:
        cmd += ["--session-id", session_id]
    if from_session:
        cmd += ["--from-session", from_session]
    if persist_session:
        cmd += ["--persist-session"]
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
        "session_id": session_id or "",
        "from_session": from_session or "",
    }


def _load_yaml_config(path: Path, *, ts: str) -> dict:
    """Load a YAML config via config_loader; substitute ${TS} after env vars.

    `${TS}` is treated as an extra env var so it composes with the existing
    `${VAR:-default}` machinery without a second template pass.
    """
    # Inject TS into env so config_loader.interpolate() resolves it.
    os.environ.setdefault("TS", ts)
    os.environ["TS"] = ts  # always overwrite with the run's stamp
    try:
        from tools.swarm.config_loader import load_config  # type: ignore
    except ImportError:
        # Fallback when running as a script (no `tools` package on sys.path).
        sys.path.insert(0, str(REPO))
        from tools.swarm.config_loader import load_config  # type: ignore
    try:
        return load_config(path)
    except RuntimeError as e:
        # pyyaml missing → actionable error and exit cleanly upstream.
        raise SystemExit(
            f"[swarm-run] cannot read YAML config {path}: {e}\n"
            f"            install pyyaml: pip install -r tools/swarm/requirements.txt"
        ) from e


def _parse_from_session_by_engine(spec: str | None) -> dict[str, str]:
    """Parse 'eng1=sid1,eng2=sid2' into {eng1: sid1, eng2: sid2}.

    Empty/None input returns {}. Whitespace tolerated. Bad pairs raise
    SystemExit so the user gets an actionable message instead of a silent
    no-resume.
    """
    if not spec:
        return {}
    out: dict[str, str] = {}
    for pair in spec.split(","):
        pair = pair.strip()
        if not pair:
            continue
        if "=" not in pair:
            raise SystemExit(
                f"--from-session-by-engine: bad pair {pair!r} "
                f"(expected ENGINE=SESSION_ID)"
            )
        eng, _, sid = pair.partition("=")
        eng = eng.strip()
        sid = sid.strip()
        if not eng or not sid:
            raise SystemExit(
                f"--from-session-by-engine: empty engine or sid in {pair!r}"
            )
        out[eng] = sid
    return out


def _engines_from_yaml(cfg: dict) -> list[dict]:
    """Normalize cfg['engines'] into [{name, model?, json_strict?}, ...]."""
    raw = cfg.get("engines") or []
    out: list[dict] = []
    for item in raw:
        if isinstance(item, str):
            out.append({"name": item})
        elif isinstance(item, dict):
            name = item.get("name") or item.get("engine")
            if not name:
                raise SystemExit(f"[swarm-run] engine entry missing 'name': {item}")
            entry: dict = {"name": name}
            if item.get("model"):
                entry["model"] = item["model"]
            if "json_strict" in item:
                entry["json_strict"] = bool(item["json_strict"])
            if item.get("from_session"):
                entry["from_session"] = str(item["from_session"])
            out.append(entry)
        else:
            raise SystemExit(f"[swarm-run] bad engine entry type: {item!r}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path,
                    help="YAML config (alternative to --prompt-file/--engines)")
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
    ap.add_argument("--persist-sessions", action="store_true",
                    help="record each engine run as a session in swarm_runs/_sessions.db")
    ap.add_argument("--from-session-by-engine",
                    help="resume specific engines from prior sessions. "
                         "Format: ENGINE=SID[,ENGINE=SID...]. Engines not in "
                         "the map start fresh. Resumed engines auto-set "
                         "--persist-session so the chain can continue.")
    ap.add_argument("--list-engines", action="store_true",
                    help="print supported engine names and exit")
    # Force utf-8 stdout/stderr so unicode in help text + tracebacks doesn't
    # crash on Windows cp1252.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    args = ap.parse_args()

    if args.list_engines:
        print("\n".join(ALL_ENGINES))
        return 0

    ts = _now()

    # ---- mode resolution -----------------------------------------------------
    yaml_engines: list[dict] | None = None
    fleet_json_strict = bool(args.json_strict)
    fleet_model: str | None = args.model
    pr_number: int | None = args.pr
    out_dir: Path | None = args.out_dir
    prompt_file: Path | None = args.prompt_file
    max_parallel: int = args.max_parallel

    from_session_map = _parse_from_session_by_engine(args.from_session_by_engine)

    if args.config:
        if not args.config.exists():
            print(f"config not found: {args.config}", file=sys.stderr)
            return 2
        cfg = _load_yaml_config(args.config, ts=ts)
        yaml_engines = _engines_from_yaml(cfg)
        if not prompt_file:
            pf = cfg.get("prompt_file")
            if not pf:
                print(f"[swarm-run] config has no prompt_file and --prompt-file not given",
                      file=sys.stderr)
                return 2
            prompt_file = Path(pf)
        if not out_dir:
            od = cfg.get("out_dir")
            if od:
                out_dir = Path(od)
        if pr_number is None and cfg.get("pr") is not None:
            pr_number = int(cfg["pr"])
        if "json_strict" in cfg:
            fleet_json_strict = bool(cfg["json_strict"]) or fleet_json_strict
        if cfg.get("max_parallel"):
            # CLI flag wins only if user passed a non-default; else use YAML.
            if args.max_parallel == 4:  # argparse default
                max_parallel = int(cfg["max_parallel"])
        # CLI --model still overrides; otherwise leave to per-engine.
        if not fleet_model and cfg.get("model"):
            fleet_model = cfg["model"]
    else:
        if not prompt_file or not args.engines:
            ap.error("--prompt-file and --engines required (or use --config / --list-engines)")

    if not prompt_file or not prompt_file.exists():
        print(f"prompt file not found: {prompt_file}", file=sys.stderr)
        return 2

    # ---- engine list -------------------------------------------------------
    if yaml_engines is not None:
        engines_meta = yaml_engines
        engines = [e["name"] for e in engines_meta]
    else:
        if args.engines.lower() == "all":  # type: ignore[union-attr]
            engines = list(ALL_ENGINES)
        else:
            engines = [e.strip() for e in args.engines.split(",") if e.strip()]  # type: ignore[union-attr]
        engines_meta = [{"name": e} for e in engines]

    bad = [e for e in engines if e not in ALL_ENGINES]
    if bad:
        print(f"unknown engines: {bad}; supported: {ALL_ENGINES}", file=sys.stderr)
        return 3

    # Merge per-engine from_session from YAML into the CLI map. CLI wins on
    # conflict so users can override a config file from the command line.
    for em in engines_meta:
        yaml_fs = em.get("from_session")
        if yaml_fs and em["name"] not in from_session_map:
            from_session_map[em["name"]] = yaml_fs

    # Surface stale map entries that don't match any engine in the run.
    unmatched = [e for e in from_session_map if e not in engines]
    if unmatched:
        print(
            f"[swarm-run] warning: --from-session-by-engine entries for "
            f"{unmatched} have no matching engine in this run; ignored.",
            file=sys.stderr,
        )

    if not out_dir:
        out_dir = REPO / "swarm_runs" / f"run_{ts}"
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[swarm-run] out: {out_dir}")
    print(f"[swarm-run] engines: {','.join(engines)} (parallel={max_parallel})")
    if args.persist_sessions:
        print(f"[swarm-run] persist-sessions: ON (db: swarm_runs/_sessions.db)")

    # ---- session pre-allocation -------------------------------------------
    prompt_text = ""
    sessions_by_engine: dict[str, str] = {}
    if args.persist_sessions:
        try:
            from tools.swarm import session_manager  # type: ignore
        except ImportError:
            sys.path.insert(0, str(REPO))
            from tools.swarm import session_manager  # type: ignore
        try:
            prompt_text = prompt_file.read_text(encoding="utf-8", errors="replace")
        except Exception:
            prompt_text = ""
        for em in engines_meta:
            # Skip pre-allocation for engines that are resuming a prior
            # session — the worker will append turns to that session via
            # --from-session, so creating a new one here would split the
            # message log across two records.
            if em["name"] in from_session_map:
                continue
            sid = session_manager.new_session(
                engine=em["name"],
                prompt=prompt_text,
                model=em.get("model") or fleet_model or "",
                metadata={
                    "config": str(args.config) if args.config else "",
                    "out_dir": str(out_dir),
                    "pr": pr_number,
                },
            )
            sessions_by_engine[em["name"]] = sid

    # ---- dispatch ----------------------------------------------------------
    results = []
    with ThreadPoolExecutor(max_workers=max_parallel) as ex:
        future_map = {}
        for em in engines_meta:
            eng = em["name"]
            per_model = em.get("model") or fleet_model
            per_strict = bool(em.get("json_strict")) or fleet_json_strict
            per_from = from_session_map.get(eng)
            # Resumed engines auto-persist so the chain can continue. Otherwise
            # respect the fleet --persist-sessions flag for fresh runs.
            per_persist = bool(per_from)
            future_map[ex.submit(
                run_one, eng, prompt_file,
                out_dir / f"{eng}.json",
                pr=pr_number, json_strict=per_strict,
                model=per_model,
                session_id=sessions_by_engine.get(eng),
                from_session=per_from,
                persist_session=per_persist,
            )] = eng
        for fut in as_completed(future_map):
            r = fut.result()
            tag = "OK" if r["rc"] == 0 and r["out_size"] >= 200 else "FAIL"
            print(f"  [{tag:4}] {r['engine']:<13} rc={r['rc']:>3} "
                  f"{r['elapsed_s']:>6.1f}s  {r['out_size']:>7}B")
            if r["stderr_tail"] and r["rc"] != 0:
                print(f"           err: {r['stderr_tail'][:200]}")
            results.append(r)

    # ---- post-run session bookkeeping --------------------------------------
    if args.persist_sessions:
        try:
            from tools.swarm import session_manager  # type: ignore
        except ImportError:
            from tools.swarm import session_manager  # type: ignore
        for r in results:
            sid = r.get("session_id") or ""
            if not sid:
                continue
            cli_sid = ""
            try:
                if r["out_size"] and Path(r["out_file"]).exists():
                    obj = json.loads(Path(r["out_file"]).read_text(
                        encoding="utf-8", errors="replace"))
                    cli_sid = (obj.get("_swarm_meta") or {}).get("session_id") or ""
                    # Record assistant message body for later replay.
                    # Try common envelope keys (PR-review uses commentary_text;
                    # generic QA uses answer; some agents return content/text).
                    body = (
                        obj.get("commentary_text")
                        or obj.get("summary")
                        or obj.get("answer")
                        or obj.get("content")
                        or obj.get("text")
                        or ""
                    )
                    # If none of the structured keys present but the raw output
                    # looks substantive, try the .raw.txt sidecar.
                    if not body:
                        raw_path = Path(str(r["out_file"]) + ".raw.txt")
                        if raw_path.exists():
                            try:
                                body = raw_path.read_text(
                                    encoding="utf-8", errors="replace"
                                ).strip()[:4000]
                            except Exception:
                                pass
                    if body:
                        session_manager.record_message(
                            sid, "assistant", str(body),
                            output_bytes=r["out_size"],
                            latency_s=r["elapsed_s"],
                        )
            except Exception:
                pass
            session_manager.update_session(
                sid,
                status="done" if r["rc"] == 0 else "error",
                cli_session_id=cli_sid or None,
            )

    summary = {
        "ts_utc": ts,
        "out_dir": str(out_dir),
        "prompt_file": str(prompt_file),
        "prompt_bytes": prompt_file.stat().st_size,
        "engines": engines,
        "json_strict": fleet_json_strict,
        "config": str(args.config) if args.config else "",
        "persist_sessions": bool(args.persist_sessions),
        "from_session_by_engine": from_session_map,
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
