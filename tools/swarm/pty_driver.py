#!/usr/bin/env python3
"""ConPTY-based driver for TUI-only CLI agents.

Currently supports: freebuff. (codebuff dropped — account out of credits.)

freebuff detects non-TTY stdin and renders its TUI alt-screen via
\x1B[?1049h. We allocate a real Windows pseudo-console via pywinpty so
freebuff thinks it's running in a terminal, then:

1. Wait until the input prompt marker ("Enter a coding task") appears
   in the cleaned screen output, OR a hard pre-prompt cap is hit.
2. Send the prompt character-by-character with a small delay so we
   don't race the TUI renderer (observed: bulk \r mid-banner triggered
   "operation was aborted").
3. Read until output goes idle for IDLE_SECS, capped at HARD_TIMEOUT.
4. Strip ANSI / DCS / OSC / mode-set escapes; trim banner; return text.

Usage:
    python tools/swarm/pty_driver.py --cli freebuff --prompt-file p.md
    cat p.md | python tools/swarm/pty_driver.py --cli freebuff -
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

DEFAULT_PRE_WAIT = 10.0
DEFAULT_READY_TIMEOUT = 20.0
DEFAULT_IDLE_SECS = 12.0
DEFAULT_HARD_TIMEOUT = 240.0
DEFAULT_SEND_DELAY = 0.02
COLS, ROWS = 220, 80

READY_MARKERS = (
    "Enter a coding task",
    "How can I help",
    "Type your message",
)
DONE_MARKERS = (
    "Press Enter to continue",
    "Operation cancelled",
    "End session",
)
ABORT_MARKERS = (
    "operation was aborted",
    "The operation was aborted",
)

_ANSI_PATTERNS = [
    r"\x1B\][^\x07]*?\x07",
    r"\x1B\][^\x1B]*?\x1B\\",
    r"\x1BP[^\x1B]*?\x1B\\",
    r"\x1B\[\??[0-9;]*[ -/]*[@-~]",
    r"\x1B\][0-9;]*[a-zA-Z]",
    r"\x1B[@-Z\\-_]",
]
ANSI_RE = re.compile("|".join(f"(?:{p})" for p in _ANSI_PATTERNS))


def _resolve_cli(name: str) -> str:
    npm_dir = Path(os.environ.get("APPDATA", "")) / "npm"
    cmd_path = npm_dir / f"{name}.cmd"
    if cmd_path.exists():
        return str(cmd_path)
    return name


_BOX_DRAW_RE = re.compile(r"[─-▟▀-▟⬇⬆■-◿•]")
_BANNER_LETTERS_RE = re.compile(r"[█╔╗╚╝═║╠╣╦╩╬]+")
_PROGRESS_NOISE_RE = re.compile(
    r"(?:t?h?i?n?k?i?n?g?\.{0,3}\s*){2,}|"
    r"(?:w?o?r?k?i?n?g?\.{0,3}\s*){2,}",
    re.IGNORECASE,
)


def strip_ansi(s: str) -> str:
    s = ANSI_RE.sub("", s)
    for ch in ("\x07", "\x08", "\x0e", "\x0f", "\x1B"):
        s = s.replace(ch, "")
    return s


def render_screen_via_pyte(raw: str, cols: int = COLS, rows: int = ROWS) -> tuple[list[str], list[str]]:
    """Feed raw PTY bytes through pyte and return (display_lines, history_lines).

    Errors during feed are swallowed (freebuff emits some DCS sequences pyte
    doesn't recognise). Returns the final on-screen lines plus scrollback.
    """
    try:
        import pyte
    except ImportError:
        return [], []
    screen = pyte.HistoryScreen(cols, rows, history=400)
    stream = pyte.Stream(screen)
    chunks = [raw[i:i + 256] for i in range(0, len(raw), 256)]
    for ch in chunks:
        try:
            stream.feed(ch)
        except Exception:
            pass
    display = [line.rstrip() for line in screen.display]
    history: list[str] = []
    try:
        for row in list(screen.history.top):
            s = "".join(c.data for c in row).rstrip()
            if s:
                history.append(s)
    except Exception:
        pass
    return display, history


_BANNER_LINE_RE = re.compile(r"^[\s█╔╗╚╝═║╠╣╦╩╬]+$")
_FOOTER_TOKENS = ("MiniMax", "End session", "Free session", "Esc to interrupt",
                  "Get Started", "Apryse", "△▽")
_THINKING_TOKEN = "• Thinking"
_INPUT_BOX_TOKENS = ("Enter a coding task", "▍Enter")


def extract_model_response(cleaned: str, prompt_text: str = "", *, raw: str = "") -> str:
    """Pull model's actual response. Prefer pyte-rendered display when available."""
    display, history = render_screen_via_pyte(raw or cleaned)

    if display:
        # Walk display lines; find "• Thinking" anchor; collect lines between
        # there and the footer that are not banner-only.
        in_response = False
        out: list[str] = []
        for line in display:
            stripped = line.strip()
            if not stripped:
                continue
            if any(tok in stripped for tok in _FOOTER_TOKENS):
                break
            if any(tok in stripped for tok in _INPUT_BOX_TOKENS):
                continue
            if "Freebuff will run commands" in stripped:
                continue
            if "Directory" in stripped and "findtorontoevents" in stripped:
                continue
            if _BANNER_LINE_RE.match(stripped):
                continue
            if _THINKING_TOKEN in stripped:
                in_response = True
                continue  # skip the literal "• Thinking" header
            if in_response:
                # Strip the leading "Reply with..." echoed prompt line.
                if prompt_text:
                    snippet = " ".join(prompt_text.split())[:80]
                    if snippet in stripped:
                        continue
                out.append(stripped)
        if out:
            return "\n".join(out).strip()

    # Fallback: regex scrub on cleaned flat text.
    text = cleaned
    start = text.rfind(_THINKING_TOKEN)
    if start >= 0:
        text = text[start + len(_THINKING_TOKEN):]
    for tok in _FOOTER_TOKENS:
        i = text.find(tok)
        if 0 < i:
            text = text[:i]
            break
    text = _BANNER_LETTERS_RE.sub(" ", text)
    text = _BOX_DRAW_RE.sub(" ", text)
    text = _PROGRESS_NOISE_RE.sub(" ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s*\n\s*\n+", "\n\n", text)
    return text.strip()


def _has_marker(text: str, markers: tuple[str, ...]) -> bool:
    return any(m in text for m in markers)


def drive(cli: str, prompt: str, *, pre_wait: float = DEFAULT_PRE_WAIT,
          ready_timeout: float = DEFAULT_READY_TIMEOUT,
          idle_secs: float = DEFAULT_IDLE_SECS,
          hard_timeout: float = DEFAULT_HARD_TIMEOUT,
          send_delay: float = DEFAULT_SEND_DELAY,
          debug: bool = False) -> tuple[str, str, dict]:
    """Returns (cleaned_response, raw_output, meta)."""
    try:
        from winpty import PtyProcess
    except ImportError:
        raise RuntimeError("pywinpty not installed. pip install pywinpty")

    cmd = _resolve_cli(cli)
    if debug:
        print(f"[pty] spawn {cmd}", file=sys.stderr)
    proc = PtyProcess.spawn(cmd, dimensions=(ROWS, COLS))
    raw = ""
    t_spawn = time.time()
    t_ready = None

    def _read_chunk(timeout_s: float) -> str:
        try:
            chunk = proc.read(8192)
            return chunk or ""
        except (EOFError, OSError):
            return ""
        except Exception:
            return ""

    # Phase 1: wait for ready marker.
    boot_deadline = time.time() + max(pre_wait, ready_timeout)
    while time.time() < boot_deadline:
        chunk = _read_chunk(0.5)
        if chunk:
            raw += chunk
        clean_so_far = strip_ansi(raw)
        if _has_marker(clean_so_far, READY_MARKERS):
            t_ready = time.time()
            if debug:
                print(f"[pty] ready @ +{t_ready - t_spawn:.1f}s", file=sys.stderr)
            break
        time.sleep(0.2)

    if t_ready is None:
        # Couldn't find ready marker; bail with banner.
        try:
            proc.terminate(force=True)
        except Exception:
            pass
        return "", raw, {
            "raw_bytes": len(raw), "ready": False,
            "elapsed_s": round(time.time() - t_spawn, 2),
            "error": "no ready marker observed",
        }

    # Sleep a beat for TUI to fully settle.
    time.sleep(1.0)

    # Phase 2: send prompt character-by-character.
    sent_at = time.time()
    try:
        # Collapse to single line — freebuff input box accepts one logical line.
        line_prompt = " ".join(prompt.split())
        for ch in line_prompt:
            proc.write(ch)
            if send_delay > 0:
                time.sleep(send_delay)
        time.sleep(0.3)
        proc.write("\r")
    except Exception as e:
        try:
            proc.terminate(force=True)
        except Exception:
            pass
        return "", raw, {"error": f"send failed: {e}", "ready": True}

    # Phase 3: read response until idle / abort / done.
    last_recv = time.time()
    deadline = time.time() + hard_timeout
    aborted = False
    while time.time() < deadline:
        chunk = _read_chunk(0.5)
        if chunk:
            raw += chunk
            last_recv = time.time()
            tail = strip_ansi(raw[-2000:])
            if _has_marker(tail, ABORT_MARKERS):
                aborted = True
                break
            if _has_marker(tail, DONE_MARKERS) and (time.time() - sent_at) > 5:
                break
        else:
            if (time.time() - last_recv) >= idle_secs:
                break
            time.sleep(0.3)

    try:
        proc.terminate(force=True)
    except Exception:
        pass

    cleaned = extract_model_response(strip_ansi(raw), prompt, raw=raw)
    meta = {
        "raw_bytes": len(raw),
        "ready": True,
        "ready_s": round((t_ready - t_spawn), 2),
        "send_s": round(time.time() - sent_at, 2),
        "aborted": aborted,
    }
    return cleaned, raw, meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cli", required=True, choices=["freebuff"])
    ap.add_argument("--prompt-file")
    ap.add_argument("--pre-wait", type=float, default=DEFAULT_PRE_WAIT)
    ap.add_argument("--ready-timeout", type=float, default=DEFAULT_READY_TIMEOUT)
    ap.add_argument("--idle-secs", type=float, default=DEFAULT_IDLE_SECS)
    ap.add_argument("--hard-timeout", type=float, default=DEFAULT_HARD_TIMEOUT)
    ap.add_argument("--send-delay", type=float, default=DEFAULT_SEND_DELAY)
    ap.add_argument("--save-raw")
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("prompt_path", nargs="?")
    args = ap.parse_args()

    src = args.prompt_file or args.prompt_path or "-"
    prompt = sys.stdin.read() if src == "-" else Path(src).read_text(encoding="utf-8")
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
            pre_wait=args.pre_wait,
            ready_timeout=args.ready_timeout,
            idle_secs=args.idle_secs,
            hard_timeout=args.hard_timeout,
            send_delay=args.send_delay,
            debug=args.debug,
        )
    except Exception as e:
        print(f"{args.cli} pty error: {e}", file=sys.stderr)
        return 2

    if args.save_raw:
        try:
            Path(args.save_raw).write_text(raw, encoding="utf-8", errors="replace")
        except Exception as e:
            print(f"save-raw failed: {e}", file=sys.stderr)

    if args.debug:
        print(f"[pty] meta={meta}", file=sys.stderr)

    if meta.get("aborted"):
        print(f"{args.cli} aborted by TUI; raw_bytes={meta.get('raw_bytes')}", file=sys.stderr)
        return 4
    if not meta.get("ready"):
        print(f"{args.cli} never reached ready state; raw_bytes={meta.get('raw_bytes')}", file=sys.stderr)
        return 5

    sys.stdout.write(cleaned)
    if not cleaned:
        print(f"\n[{args.cli}] empty cleaned output, raw_bytes={meta.get('raw_bytes', 0)}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
