"""Append-only call log for the swarm.

Every worker invocation appends a single JSON line to swarm_runs/_calls.jsonl.
Schema: ts_utc, engine, prompt_bytes, output_bytes, latency_s, returncode,
ok, low_signal, error, run_dir, out_file, model, pr.

`low_signal` flags suspicious calls (output_bytes < 50, or returncode != 0).
"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LOG_DIR = REPO / "swarm_runs"
LOG_PATH = LOG_DIR / "_calls.jsonl"
_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log_call(*, engine: str, prompt_bytes: int, output_bytes: int,
             latency_s: float, returncode: int, error: str = "",
             run_dir: str = "", out_file: str = "", model: str = "",
             pr: int | None = None, extra: dict | None = None) -> None:
    """Append one log entry. Never raises; failures swallowed."""
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        rec = {
            "ts_utc": _now(),
            "engine": engine,
            "model": model,
            "pr": pr,
            "prompt_bytes": prompt_bytes,
            "output_bytes": output_bytes,
            "latency_s": round(latency_s, 2),
            "returncode": returncode,
            "ok": returncode == 0 and output_bytes >= 50,
            "low_signal": output_bytes < 50 or returncode != 0,
            "error": (error or "")[:500],
            "run_dir": run_dir,
            "out_file": out_file,
        }
        if extra:
            rec.update({k: v for k, v in extra.items() if k not in rec})
        line = json.dumps(rec, ensure_ascii=False) + "\n"
        with _LOCK, LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(line)
    except Exception as e:
        try:
            (LOG_DIR / "_calls.errors.txt").open("a", encoding="utf-8").write(
                f"{_now()} log_call failed: {e}\n"
            )
        except Exception:
            pass


class CallTimer:
    """Context manager for a swarm call. with CallTimer(...) as t: t.set_output(out)."""

    def __init__(self, *, engine: str, model: str = "", pr: int | None = None,
                 run_dir: str = "", out_file: str = "", prompt_bytes: int = 0):
        self.engine = engine
        self.model = model
        self.pr = pr
        self.run_dir = run_dir
        self.out_file = out_file
        self.prompt_bytes = prompt_bytes
        self.output_bytes = 0
        self.returncode = 0
        self.error = ""
        self._t0 = 0.0

    def __enter__(self) -> "CallTimer":
        self._t0 = time.time()
        return self

    def set_output(self, output) -> None:
        if isinstance(output, str):
            self.output_bytes = len(output.encode("utf-8", errors="replace"))
        elif isinstance(output, (bytes, bytearray)):
            self.output_bytes = len(output)

    def set_rc(self, rc: int) -> None:
        self.returncode = rc

    def set_error(self, err: str) -> None:
        self.error = err

    def __exit__(self, exc_type, exc, tb) -> None:
        latency = time.time() - self._t0
        if exc_type is not None:
            self.error = self.error or f"{exc_type.__name__}: {exc}"
            if self.returncode == 0:
                self.returncode = -1
        log_call(
            engine=self.engine, prompt_bytes=self.prompt_bytes,
            output_bytes=self.output_bytes, latency_s=latency,
            returncode=self.returncode, error=self.error,
            run_dir=self.run_dir, out_file=self.out_file,
            model=self.model, pr=self.pr,
        )
