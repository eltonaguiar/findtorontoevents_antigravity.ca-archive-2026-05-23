#!/usr/bin/env python3
"""ConPTY-based driver for TUI-only CLI agents (freebuff, codebuff).

Both agents detect non-TTY stdin and refuse to accept prompts via pipe.
We allocate a real Windows pseudo-console via pywinpty so the CLI thinks
it's running in a terminal, then send prompt + Enter and capture output
until idle.

Usage:
    python tools/swarm/pty_driver.py --cli freebuff --prompt-file p.md
    cat p.md | python tools/swarm/pty_driver.py --cli codebuff -

Strips ANSI / cursor / mode-set escapes from output. Drops the pre-prompt
TUI banner (matched against KNOWN_BANNER_END markers). Returns the model
response only, on stdout (utf-8 reconfigured).

Idle detection: if no new bytes arrive for IDLE_SECS in a row after the
prompt has been sent, assume the response is complete. Hard cap at
HARD_TIMEOUT_SECS.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

DEFAULT_IDLE_SECS = 6.0
DEFAULT_HARD_TIMEOUT = 240.0
DEFAULT_PRE_PROMPT_WAIT = 4.0
COLS, ROWS = 200, 60

# Heuristic markers that indicate the TUI has finished its boot banner
# and is showing a prompt (any one of these appearing means: ready).
READY_MARKERS = (
    "How can I help",
    "What would you like",
    "Type your message",
    "› ",
    "▶ ",
    "› What",
    "Free Coding Agent",
    "Codebuff",
    "freebuff",
)

# Marker that indicates response is complete (re-shown prompt indicator).
DONE_MARKERS = (
    "\n› ",
    "\n▶ ",
    "Press Enter to continue",
    "Type your next message",
)

# CLI shim resolver (npm-installed Node bins on Windows).
def _resolve_cli(name: str) -> str:
    npm_dir = Path(os.environ.get("APPDATA", "")) / "npm"
    cmd_path = npm_dir / f"{name}.cmd"
    if cmd_path.exists():
        return str(cmd_path)
    return name  # Hope it's on PATH


# Strip ANSI CSI / OSC / cursor / mode-set escape sequences.
ANSI_RE = re.compile(
    r"\x1B\][^\x07\x1B]*(?:\x07|\x1B\\)"          # OSC ... BEL or ST
    r"|\x1B\[\??[0-9;]*[a-zA-Z]"                   # CSI
    r"|\x1B[@-Z\\-_]"                              # Fe escape
    r"|\x1B\][^\x07]*\x07",                        # OSC fallback
)


def strip_ansi(s: str) -> str:
    s = ANSI_RE.sub("", s)
    # Drop bell, backspaces, and stray BEL/SI/SO chars.
    s = s.replace("\x07", "").replace("\x08", "").replace("\x0e", "").replace("\x0f", "")
    return s


def filter_known_banner(text: str) -> str:
    """Drop the freebuff/codebuff intro banner before model output starts."""
    # Drop everything up to and including the last READY_MARKER hit.
    last_idx = -1
    for marker in READY_MARKERS:
        i = text.rfind(marker)
        if i > last_idx:
            last_idx = i + len(marker)
    if last_idx > 0:
        text = text[last_idx:]
    return text.strip()


def trim_done_marker(text: str) -> str:
    for marker in DONE_MARKERS:
        i = text.rfind(marker)
        if i > 100:
            text = text[:i]
            break
    return text.strip()


def drive(cli: str, prompt: str, *, idle_secs: float = DEFAULT_IDLE_SECS,
          hard_timeout: float = DEFAULT_HARD_TIMEOUT,
          pre_wait: float = DEFAULT_PRE_PROMPT_WAIT) -> tuple[str, str, dict]:
    """Returns (cleaned_response, raw_output, meta)."""
    try:
        from winpty import PtyProcess  # type: ignore
    except ImportError:
        raise RuntimeError("pywinpty not installed. pip install pywinpty")

    cmd = _resolve_cli(cli)
    proc = PtyProcess.spawn(cmd, dimensions=(ROWS, COLS))
    raw = ""
    last_recv = time.time()
    sent = False
    sent_at = None

    deadline = time.time() + hard_timeout

    # Read pre-prompt banner.
    pre_end = time.time() + pre_wait
    while time.time() < pre_end:
        try:
            chunk = proc.read(8192)
            if chunk:
                raw += chunk
                last_recv = time.time()
        except (EOFError, OSError):
            break

    # Send prompt + Enter (CR; freebuff/codebuff TUIs both accept).
    try:
        proc.write(prompt.replace("\n", "\r") + "\r")
        sent = True
        sent_at = time.time()
    except Exception as e:
        return "", raw, {"error": f"write failed: {e}", "sent": False}

    # Read until idle or hard timeout.
    while time.time() < deadline:
        try:
            chunk = proc.read(8192)
        except (EOFError, OSError):
            break
        if chunk:
            raw += chunk
            last_recv = time.time()
            # Early exit if we see a done marker AFTER prompt sent.
            recent = raw[-400:]
            for m in DONE_MARKERS:
                if m in recent and (time.time() - sent_at) > 3:
                    break
        else:
            if (time.time() - last_recv) >= idle_secs:
                break
            time.sleep(0.2)

    try:
        proc.terminate(force=True)
    except Exception:
        pass

    cleaned = strip_ansi(raw)
    cleaned = filter_known_banner(cleaned)
    cleaned = trim_done_marker(cleaned)
    # Also remove the echoed prompt itself (TUI typically echoes input).
    first_line = prompt.splitlines()[0][:80] if prompt else ""
    if first_line and first_line in cleaned[:500]:
        cleaned = cleaned.replace(first_line, "", 1).strip()

    meta = {
        "raw_bytes": len(raw),
        "sent": sent,
        "sent_at": sent_at,
        "elapsed_s": round(time.time() - (sent_at or time.time()), 2),
    }
    return cleaned, raw, meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cli", required=True, choices=["freebuff", "codebuff"])
    ap.add_argument("--prompt-file")
    ap.add_argument("--idle-secs", type=float, default=DEFAULT_IDLE_SECS)
    ap.add_argument("--hard-timeout", type=float, default=DEFAULT_HARD_TIMEOUT)
    ap.add_argument("--pre-wait", type=float, default=DEFAULT_PRE_PROMPT_WAIT)
    ap.add_argument("--save-raw", help="optional path to dump raw PTY bytes for debugging")
    ap.add_argument("prompt_path", nargs="?")
    args = ap.parse_args()

    src = args.prompt_file or args.prompt_path or "-"
    if src == "-":
        prompt = sys.stdin.read()
    else:
        prompt = Path(src).read_text(encoding="utf-8")
    if not prompt.strip():
        print("empty prompt", file=sys.stderr)
        return 1

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    try:
        cleaned, raw, meta = drive(
            args.cli, prompt,
            idle_secs=args.idle_secs,
            hard_timeout=args.hard_timeout,
            pre_wait=args.pre_wait,
        )
    except Exception as e:
        print(f"{args.cli} pty error: {e}", file=sys.stderr)
        return 2

    if args.save_raw:
        try:
            Path(args.save_raw).write_text(raw, encoding="utf-8", errors="replace")
        except Exception as e:
            print(f"save-raw failed: {e}", file=sys.stderr)

    sys.stdout.write(cleaned)
    if not cleaned:
        print(f"\n[{args.cli}] empty cleaned output, raw_bytes={meta.get('raw_bytes', 0)}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
