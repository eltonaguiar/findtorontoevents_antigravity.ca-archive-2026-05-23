#!/usr/bin/env python3
"""Engine adapter for the swarm.

Routes one prompt to a CLI/API engine, captures response, and writes
result + raw sidecar. Logging/timing via swarm_log.CallTimer.

Supported engines:
  CLI:  claude, gemini, opencode, kilo, copilot
  API:  deepseek, cerebras, xai, inception, ollama_cloud (driven via tools/swarm/api_consult.py)

Usage:
    python tools/swarm/worker_runner.py --engine claude --pr 123 \\
        --prompt-file tools/swarm/prompts/pr_review.md \\
        --out-file swarm_runs/<TS>/pr_123.claude.json [--model sonnet]

Excluded: freebuff (TUI-only), codebuff (TUI-only + out of credits).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from swarm_log import CallTimer  # noqa: E402
from safety import (  # noqa: E402
    isolated_env,
    READ_ONLY_ALLOWED,
    READ_ONLY_DISALLOWED,
)
from output_parsers import parse_engine_output  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
SWARM_DIR = REPO / "swarm_runs"
API_CONSULT = REPO / "tools" / "swarm" / "api_consult.py"

CLI_ENGINES = {"claude", "gemini", "opencode", "kilo", "copilot"}
PTY_ENGINES = {"freebuff"}
API_ENGINES = {"deepseek", "cerebras", "xai", "inception", "ollama_cloud"}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _read_prompt(args: argparse.Namespace) -> str:
    base = Path(args.prompt_file).read_text(encoding="utf-8")
    if args.pr is not None:
        base = base.replace("{{PR_NUMBER}}", str(args.pr))
    if args.context_md:
        ctx = Path(args.context_md).read_text(encoding="utf-8")
        base = (
            "Prior conversation context (read carefully, do NOT re-do work "
            "already covered):\n---\n" + ctx + "\n---\n\nNew task:\n" + base
        )
    return base


def _strip_code_fences(s: str) -> str:
    s = s.strip()
    m = re.match(r"^```(?:json)?\s*\n?(.*?)\n?```\s*$", s, re.DOTALL)
    return m.group(1).strip() if m else s


def _extract_json_object(s: str) -> dict | None:
    s = _strip_code_fences(s)
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass
    depth = 0
    start = -1
    for i, ch in enumerate(s):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start >= 0:
                try:
                    return json.loads(s[start : i + 1])
                except json.JSONDecodeError:
                    start = -1
    return None


def _run(cmd: list[str], stdin_data: str | None = None, timeout: int = 600,
         env: dict[str, str] | None = None) -> tuple[int, str, str]:
    proc = subprocess.run(
        cmd, input=stdin_data, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout, shell=False,
        env=env,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _resolve_cli(name: str) -> list[str]:
    """Windows: prefer .cmd shim from %APPDATA%/npm; fall back to .ps1 then PATH."""
    npm_dir = Path(os.environ.get("APPDATA", "")) / "npm"
    cmd_path = npm_dir / f"{name}.cmd"
    ps1_path = npm_dir / f"{name}.ps1"
    if cmd_path.exists():
        return [str(cmd_path)]
    if ps1_path.exists():
        return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1_path)]
    return [name]


def call_claude(prompt: str, args: argparse.Namespace) -> tuple[str, str]:
    base = _resolve_cli("claude")
    cmd = base + [
        "-p", prompt,
        "--model", args.model or "sonnet",
        "--output-format", "json",
        "--max-turns", "12",
        "--permission-mode", "default",
    ]
    if args.session_id:
        cmd += ["--session-id", args.session_id]
    if args.resume:
        cmd += ["--resume", args.resume]
    cmd += ["--allowedTools", *READ_ONLY_ALLOWED,
            "--disallowedTools", *READ_ONLY_DISALLOWED]
    rc, out, err = _run(cmd, timeout=900)
    if rc != 0:
        sys.stderr.write(f"[claude rc={rc}] {err[-500:]}\n")
    sid = ""
    try:
        env = json.loads(out)
        sid = env.get("session_id") or env.get("session", "")
        text = env.get("result") or env.get("text") or out
    except json.JSONDecodeError:
        text = out
    return text, sid


_GEMINI_JSON_PREFIX = (
    "STRICT MODE: respond with VALID JSON ONLY. "
    "No prose, no markdown, no code fences, no explanation before or after. "
    "First character of your response MUST be '{'. "
    "Last character MUST be '}'. "
    "If the user task does not specify a JSON shape, default to "
    "{\"answer\": \"<your answer text>\"}. "
    "Begin task:\n\n"
)


def call_gemini(prompt: str, args: argparse.Namespace) -> tuple[str, str]:
    """Drive Gemini CLI. Wrap prompt in JSON-only framing because Gemini
    ignores in-prompt JSON contracts when --output-format is unset.
    """
    base = _resolve_cli("gemini")
    wrapped = _GEMINI_JSON_PREFIX + prompt if args.json_strict else prompt
    cmd = base + ["-p", wrapped, "--approval-mode", "plan"]
    if args.model:
        cmd += ["-m", args.model]
    rc, out, err = _run(cmd, timeout=900)
    if rc != 0:
        sys.stderr.write(f"[gemini rc={rc}] {err[-500:]}\n")
    return out, ""


def call_opencode_or_kilo(engine: str, prompt: str, args: argparse.Namespace) -> tuple[str, str]:
    """Pipe prompt via stdin if possible; positional fallback. Windows arg
    quoting drops content past first newline on long prompts, so we feed
    via stdin and pass an empty-string trigger arg."""
    base = _resolve_cli(engine)
    # Use stdin path to dodge Windows arg-length / quoting issues.
    cmd = base + ["run"]
    if args.model:
        cmd += ["--model", args.model]
    rc, out, err = _run(cmd, stdin_data=prompt, timeout=900)
    if rc != 0:
        sys.stderr.write(f"[{engine} rc={rc}] {err[-500:]}\n")
    return out, ""


def call_copilot(prompt: str, args: argparse.Namespace) -> tuple[str, str]:
    base = _resolve_cli("copilot")
    cmd = base + ["-p", prompt]
    rc, out, err = _run(cmd, timeout=900)
    if rc != 0:
        sys.stderr.write(f"[copilot rc={rc}] {err[-500:]}\n")
    return out, ""


def call_pty_engine(engine: str, prompt: str, args: argparse.Namespace) -> tuple[str, str]:
    """Drive freebuff (or other TUI-only engines) via pty_driver.py.

    Auto-selects mode: prompts >800 bytes use --mode fileref (writes the
    prompt to a temp file and instructs the TUI to Read it); otherwise
    --mode single. The TUI input buffer empirically clamps at ~512-1024
    chars, so single-shot fails on long briefs.
    """
    pty_script = REPO / "tools" / "swarm" / "pty_driver.py"
    prompt_bytes = len(prompt.encode("utf-8", errors="replace"))
    mode = "fileref" if prompt_bytes > 800 else "single"
    cmd = [sys.executable, str(pty_script), "--cli", engine, "--mode", mode,
           "-", "--hard-timeout", "300", "--idle-secs", "15"]
    rc, out, err = _run(cmd, stdin_data=prompt, timeout=420)
    if rc != 0:
        sys.stderr.write(f"[{engine} pty mode={mode} rc={rc}] {err[-500:]}\n")
    return out, ""


def call_api_consultant(engine: str, prompt: str, args: argparse.Namespace) -> tuple[str, str]:
    """Drive tools/swarm/api_consult.py with stdin prompt + isolated env."""
    if not API_CONSULT.exists():
        raise FileNotFoundError(f"missing {API_CONSULT}")
    cmd = [sys.executable, str(API_CONSULT), "--provider", engine, "-"]
    if args.model:
        cmd += ["--model", args.model]
    rc, out, err = _run(cmd, stdin_data=prompt, timeout=600,
                        env=isolated_env(engine))
    if rc != 0:
        sys.stderr.write(f"[{engine} rc={rc}] {err[-500:]}\n")
    return out, ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    ap.add_argument("--prompt-file", required=True)
    ap.add_argument("--out-file", required=True)
    ap.add_argument("--pr", type=int, default=None)
    ap.add_argument("--session-id")
    ap.add_argument("--resume")
    ap.add_argument("--context-md")
    ap.add_argument("--model")
    ap.add_argument("--json-strict", action="store_true",
                    help="prepend a JSON-only framing to prompts for engines that ignore in-prompt contracts (gemini)")
    args = ap.parse_args()

    prompt = _read_prompt(args)
    out_path = Path(args.out_file)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    eng = args.engine
    raw, sid = "", ""
    with CallTimer(
        engine=eng, model=args.model or "", pr=args.pr,
        run_dir=str(out_path.parent), out_file=str(out_path),
        prompt_bytes=len(prompt.encode("utf-8", errors="replace")),
    ) as timer:
        try:
            if eng == "claude":
                raw, sid = call_claude(prompt, args)
            elif eng == "gemini":
                raw, sid = call_gemini(prompt, args)
            elif eng in ("opencode", "kilo"):
                raw, sid = call_opencode_or_kilo(eng, prompt, args)
            elif eng == "copilot":
                raw, sid = call_copilot(prompt, args)
            elif eng in PTY_ENGINES:
                raw, sid = call_pty_engine(eng, prompt, args)
            elif eng in API_ENGINES:
                raw, sid = call_api_consultant(eng, prompt, args)
            else:
                print(f"unknown engine: {eng}", file=sys.stderr)
                timer.set_rc(2)
                timer.set_error(f"unknown engine: {eng}")
                return 2
        except subprocess.TimeoutExpired:
            print(f"[{eng}] timeout", file=sys.stderr)
            timer.set_rc(4)
            timer.set_error("timeout")
            return 4
        except Exception as e:
            print(f"[{eng}] exception: {e}", file=sys.stderr)
            timer.set_rc(5)
            timer.set_error(str(e))
            return 5
        # Clean engine-specific wrappers (Copilot tool-call markup, etc.)
        raw = parse_engine_output(eng, raw)
        timer.set_output(raw or "")
        if not raw or len(raw.strip()) < 50:
            timer.set_error("output suspiciously short or empty")

    raw_path = out_path.with_suffix(out_path.suffix + ".raw.txt")
    raw_path.write_text(raw, encoding="utf-8")

    obj = _extract_json_object(raw)
    if obj is None:
        obj = {
            "pr": args.pr, "engine": eng,
            "verdict": "COMMENT_ONLY", "confidence": "LOW",
            "summary": "Worker did not return valid JSON. See raw output.",
            "strengths": [], "concerns": [],
            "commentary_text": raw[:2000] or "(empty)",
            "fabrication_risk": {"level": "HIGH", "notes": "non-JSON output, schema-invalid"},
            "_swarm_meta": {"raw_path": str(raw_path), "engine": eng, "ts": _now()},
        }
    else:
        obj.setdefault("engine", eng)
        if args.pr is not None:
            obj.setdefault("pr", args.pr)
        obj["_swarm_meta"] = {"raw_path": str(raw_path), "engine": eng, "ts": _now(), "session_id": sid}

    out_path.write_text(json.dumps(obj, indent=2), encoding="utf-8")
    print(str(out_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
