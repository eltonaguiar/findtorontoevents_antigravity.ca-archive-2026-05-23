"""Synchronous swarm runner — drives SwarmRuntime directly, bypasses the
broken CLI non-TTY path. Polls until done, prints final_report + per-agent
summaries, dumps full run to JSON.

Usage:
    python run_swarm_sync.py <preset> <vars_json> [output_path]

Example:
    python run_swarm_sync.py quant_strategy_desk '{"market":"CRYPTO","goal":"why starving"}' report.json
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

# Ensure DEEPSEEK_API_KEY is set from shell var DEEPSEEK_API
if not os.environ.get("DEEPSEEK_API_KEY") and os.environ.get("DEEPSEEK_API"):
    os.environ["DEEPSEEK_API_KEY"] = os.environ["DEEPSEEK_API"]

from src.swarm.runtime import SwarmRuntime
from src.swarm.store import SwarmStore
from src.swarm.models import RunStatus

SWARM_DIR = Path.home() / ".vibe-trading" / "swarm_runs"
SWARM_DIR.mkdir(parents=True, exist_ok=True)


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(f"Usage: {argv[0]} <preset> <vars_json> [output_path]", file=sys.stderr)
        return 2
    preset = argv[1]
    vars_json = argv[2]
    output_path = Path(argv[3]) if len(argv) > 3 else None

    try:
        user_vars = json.loads(vars_json)
    except json.JSONDecodeError as exc:
        print(f"Invalid JSON: {exc}", file=sys.stderr)
        return 2

    store = SwarmStore(base_dir=SWARM_DIR)
    runtime = SwarmRuntime(store=store)

    print(f"[swarm] preset={preset}", flush=True)
    print(f"[swarm] vars={json.dumps(user_vars, ensure_ascii=False)[:200]}", flush=True)

    t0 = time.monotonic()
    run = runtime.start_run(preset, user_vars)
    print(f"[swarm] run_id={run.id}", flush=True)

    poll = 0
    while True:
        time.sleep(2.0)
        poll += 1
        current = store.load_run(run.id)
        if current is None:
            print("[swarm] ERROR: run record lost", flush=True)
            return 1

        # Compact status line
        tasks_done = sum(
            1 for t in current.tasks
            if t.status.value in ("completed", "failed")
        )
        total_tasks = len(current.tasks)
        elapsed = int(time.monotonic() - t0)
        print(
            f"[swarm] poll#{poll} t={elapsed}s status={current.status.value} "
            f"tasks={tasks_done}/{total_tasks} "
            f"tokens_in={current.total_input_tokens} tokens_out={current.total_output_tokens}",
            flush=True,
        )

        if current.status in (RunStatus.completed, RunStatus.failed, RunStatus.cancelled):
            break

        if elapsed > 900:  # 15 min hard cap
            print("[swarm] TIMEOUT after 15min — cancelling", flush=True)
            runtime.cancel_run(run.id)
            time.sleep(1)
            current = store.load_run(run.id)
            break

    if current is None:
        return 1

    elapsed = int(time.monotonic() - t0)
    mins, secs = divmod(elapsed, 60)

    print(f"\n{'=' * 72}", flush=True)
    print(f"FINAL: {current.status.value.upper()}  Time: {mins}m {secs}s", flush=True)
    print(f"Tokens in: {current.total_input_tokens:,}  out: {current.total_output_tokens:,}", flush=True)
    print(f"{'=' * 72}\n", flush=True)

    # Per-agent summaries
    for task in current.tasks:
        title = f"{task.agent_id} [{task.status.value}]"
        print(f"\n{'─' * 3} {title} {'─' * (68 - len(title))}", flush=True)
        out = task.output or ""
        if len(out) > 3000:
            out = out[:3000] + "\n...[truncated]..."
        print(out, flush=True)

    # Final synthesized report
    if current.final_report:
        print(f"\n{'=' * 72}", flush=True)
        print("FINAL REPORT", flush=True)
        print(f"{'=' * 72}", flush=True)
        print(current.final_report, flush=True)

    # Dump full run to JSON if requested
    if output_path is not None:
        try:
            payload = {
                "run_id": current.id,
                "preset": preset,
                "user_vars": user_vars,
                "status": current.status.value,
                "elapsed_sec": elapsed,
                "tokens_in": current.total_input_tokens,
                "tokens_out": current.total_output_tokens,
                "final_report": current.final_report,
                "tasks": [
                    {
                        "agent_id": t.agent_id,
                        "status": t.status.value,
                        "output": t.output,
                        "prompt": getattr(t, "prompt", None),
                    }
                    for t in current.tasks
                ],
            }
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
            print(f"\n[swarm] wrote {output_path}", flush=True)
        except Exception as exc:
            print(f"[swarm] failed to write output: {exc}", flush=True)

    return 0 if current.status == RunStatus.completed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
