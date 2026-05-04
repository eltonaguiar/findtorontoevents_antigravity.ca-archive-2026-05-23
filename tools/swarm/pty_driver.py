#!/usr/bin/env python3
"""ConPTY-based driver for TUI-only CLI agents (freebuff).

Spawns the TUI under a Windows pseudo-console (pywinpty), waits for the
"Enter a coding task" ready marker, sends the prompt char-by-char to
avoid racing the renderer, then reads until idle / abort / done and
strips ANSI/DCS/OSC escapes. Renders via pyte for clean extraction.

Modes (--mode): single (default; <=800 B), fileref (writes prompt to
swarm_runs/_freebuff_in_<TS>.md and asks the model to Read it — best for
long payloads), chunked (paragraph-split into <=450-char chunks with a
FINAL trigger; fallback when the model refuses Read).

See tools/swarm/SWARM_DESIGN_NOTES.md for the long-prompt strategy.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SWARM_DIR = REPO / "swarm_runs"

DEFAULT_PRE_WAIT = 10.0
DEFAULT_READY_TIMEOUT = 20.0
DEFAULT_IDLE_SECS = 12.0
DEFAULT_HARD_TIMEOUT = 240.0
DEFAULT_SEND_DELAY = 0.02
COLS, ROWS = 220, 80
DEFAULT_WASM = Path.home() / ".config" / "manicode" / "tree-sitter.wasm"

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


def _spawn_proc(cli: str, debug: bool):
    try:
        from winpty import PtyProcess
    except ImportError:
        raise RuntimeError("pywinpty not installed. pip install pywinpty")
    cmd = _resolve_cli(cli)
    env = os.environ.copy()
    wasm_path = (env.get("CODEBUFF_TREE_SITTER_WASM_PATH") or "").strip()
    # Ensure freebuff can always bootstrap tree-sitter in non-interactive swarm runs.
    if (not wasm_path or not Path(wasm_path).exists()) and DEFAULT_WASM.exists():
        env["CODEBUFF_TREE_SITTER_WASM_PATH"] = str(DEFAULT_WASM)
    if debug:
        print(f"[pty] spawn {cmd}", file=sys.stderr)
    return PtyProcess.spawn(cmd, dimensions=(ROWS, COLS), env=env)


def _read_proc(proc) -> str:
    try:
        return proc.read(8192) or ""
    except (EOFError, OSError):
        return ""
    except Exception:
        return ""


def _terminate(proc) -> None:
    try:
        proc.terminate(force=True)
    except Exception:
        pass


def _wait_ready(proc, raw_acc: list, pre_wait: float, ready_timeout: float,
                debug: bool, t_spawn: float) -> float | None:
    """Returns t_ready or None. Mutates raw_acc[0] in place."""
    deadline = time.time() + max(pre_wait, ready_timeout)
    while time.time() < deadline:
        ck = _read_proc(proc)
        if ck:
            raw_acc[0] += ck
        if _has_marker(strip_ansi(raw_acc[0]), READY_MARKERS):
            t_ready = time.time()
            if debug:
                print(f"[pty] ready @ +{t_ready - t_spawn:.1f}s", file=sys.stderr)
            return t_ready
        time.sleep(0.2)
    return None


def _send_line_chars(proc, text: str, send_delay: float) -> None:
    line = " ".join(text.split())
    for ch in line:
        proc.write(ch)
        if send_delay > 0:
            time.sleep(send_delay)
    time.sleep(0.3)
    proc.write("\r")


def _read_until_done(proc, raw_acc: list, sent_at: float,
                     idle_secs: float, hard_timeout: float) -> bool:
    """Read until idle/abort/done. Returns aborted flag."""
    last_recv = time.time()
    deadline = time.time() + hard_timeout
    aborted = False
    while time.time() < deadline:
        ck = _read_proc(proc)
        if ck:
            raw_acc[0] += ck
            last_recv = time.time()
            tail = strip_ansi(raw_acc[0][-2000:])
            if _has_marker(tail, ABORT_MARKERS):
                aborted = True
                break
            if _has_marker(tail, DONE_MARKERS) and (time.time() - sent_at) > 5:
                break
        else:
            if (time.time() - last_recv) >= idle_secs:
                break
            time.sleep(0.3)
    return aborted


def drive(cli: str, prompt: str, *, pre_wait: float = DEFAULT_PRE_WAIT,
          ready_timeout: float = DEFAULT_READY_TIMEOUT,
          idle_secs: float = DEFAULT_IDLE_SECS,
          hard_timeout: float = DEFAULT_HARD_TIMEOUT,
          send_delay: float = DEFAULT_SEND_DELAY,
          debug: bool = False) -> tuple[str, str, dict]:
    """Returns (cleaned_response, raw_output, meta). Single-shot mode."""
    proc = _spawn_proc(cli, debug)
    raw_acc = [""]
    t_spawn = time.time()
    t_ready = _wait_ready(proc, raw_acc, pre_wait, ready_timeout, debug, t_spawn)
    if t_ready is None:
        _terminate(proc)
        return "", raw_acc[0], {"raw_bytes": len(raw_acc[0]), "ready": False,
                                "elapsed_s": round(time.time() - t_spawn, 2),
                                "error": "no ready marker observed"}
    time.sleep(1.0)
    sent_at = time.time()
    try:
        _send_line_chars(proc, prompt, send_delay)
    except Exception as e:
        _terminate(proc)
        return "", raw_acc[0], {"error": f"send failed: {e}", "ready": True}
    aborted = _read_until_done(proc, raw_acc, sent_at, idle_secs, hard_timeout)
    _terminate(proc)
    raw = raw_acc[0]
    cleaned = extract_model_response(strip_ansi(raw), prompt, raw=raw)
    return cleaned, raw, {
        "raw_bytes": len(raw), "ready": True,
        "ready_s": round(t_ready - t_spawn, 2),
        "send_s": round(time.time() - sent_at, 2),
        "aborted": aborted,
    }


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def drive_fileref(cli: str, prompt: str, *, debug: bool = False, **kwargs
                  ) -> tuple[str, str, dict]:
    """Write prompt to a temp file; ask freebuff to Read it. Best for >800B."""
    SWARM_DIR.mkdir(parents=True, exist_ok=True)
    ts = _utc_stamp()
    tmp = SWARM_DIR / f"_freebuff_in_{ts}.md"
    tmp.write_text(prompt, encoding="utf-8")
    posix = tmp.as_posix()
    short_instr = (
        f"Read {posix} and answer strictly per the JSON contract inside. "
        "Output JSON only, no markdown fences."
    )
    if debug:
        print(f"[pty] fileref tmp={tmp} instr_chars={len(short_instr)}",
              file=sys.stderr)
    try:
        cleaned, raw, meta = drive(cli, short_instr, debug=debug, **kwargs)
    finally:
        try:
            tmp.unlink()
        except (PermissionError, OSError):
            pass
    meta = dict(meta)
    meta["mode"] = "fileref"
    meta["fileref_path"] = posix
    meta["fileref_bytes"] = len(prompt.encode("utf-8", errors="replace"))
    if cleaned and any(s in cleaned.lower() for s in (
        "can't access local files", "cannot access local", "i don't have access",
        "i can't read", "unable to read", "no access to the file",
    )):
        meta["fileref_warning"] = "model declined to Read file"
        print(f"[pty] WARNING: freebuff appears to have refused Read; "
              f"response may be a refusal", file=sys.stderr)
    return cleaned, raw, meta


def _split_into_chunks(prompt: str, max_chars: int = 450) -> list[str]:
    """Paragraph-aware split, falling back to sentence/hard split when needed."""
    chunks: list[str] = []
    buf = ""
    units: list[str] = []
    for p in re.split(r"\n\s*\n", prompt.strip()):
        p = p.strip()
        if not p:
            continue
        if len(p) > max_chars:
            for s in re.split(r"(?<=[.!?])\s+", p):
                if len(s) > max_chars:
                    units += [s[i:i + max_chars] for i in range(0, len(s), max_chars)]
                else:
                    units.append(s)
        else:
            units.append(p)
    for u in units:
        if len(buf) + len(u) + 2 <= max_chars:
            buf = (buf + "\n" + u).strip() if buf else u
        else:
            if buf:
                chunks.append(buf)
            buf = u
    if buf:
        chunks.append(buf)
    return chunks


def drive_chunked(cli: str, prompt: str, *, idle_secs: float = DEFAULT_IDLE_SECS,
                  hard_timeout: float = DEFAULT_HARD_TIMEOUT,
                  send_delay: float = DEFAULT_SEND_DELAY,
                  pre_wait: float = DEFAULT_PRE_WAIT,
                  ready_timeout: float = DEFAULT_READY_TIMEOUT,
                  debug: bool = False) -> tuple[str, str, dict]:
    """Prime + paragraph-split into <=450-char chunks + FINAL trigger."""
    proc = _spawn_proc(cli, debug)
    raw_acc = [""]
    t_spawn = time.time()
    t_ready = _wait_ready(proc, raw_acc, pre_wait, ready_timeout, debug, t_spawn)
    if t_ready is None:
        _terminate(proc)
        return "", raw_acc[0], {"raw_bytes": len(raw_acc[0]), "ready": False,
                                "mode": "chunked",
                                "error": "no ready marker observed"}
    time.sleep(1.0)

    aborted = False
    chunks = _split_into_chunks(prompt, max_chars=450)
    n = len(chunks)
    primer = ("Multi-part input incoming. Wait for FINAL marker before "
              "responding. Acknowledge each part with a single dot.")
    sent_at = time.time()
    try:
        _send_line_chars(proc, primer, send_delay)
        ack_deadline = time.time() + 3.0
        while time.time() < ack_deadline:
            ck = _read_proc(proc)
            if ck:
                raw_acc[0] += ck
            time.sleep(0.2)
        if _has_marker(strip_ansi(raw_acc[0][-2000:]), ABORT_MARKERS):
            aborted = True

        if not aborted:
            for i, ch in enumerate(chunks, 1):
                _send_line_chars(proc, f"PART {i}/{n}: {ch}", send_delay)
                wait_deadline = time.time() + 1.5
                while time.time() < wait_deadline:
                    rc = _read_proc(proc)
                    if rc:
                        raw_acc[0] += rc
                    time.sleep(0.1)
                if _has_marker(strip_ansi(raw_acc[0][-2000:]), ABORT_MARKERS):
                    aborted = True
                    break

        if not aborted:
            _send_line_chars(proc, "FINAL. Respond now per the JSON contract above.",
                             send_delay)
    except Exception as e:
        _terminate(proc)
        return "", raw_acc[0], {"error": f"send failed: {e}", "ready": True,
                                "mode": "chunked", "aborted": aborted}

    if not aborted:
        aborted = _read_until_done(proc, raw_acc, sent_at, idle_secs, hard_timeout)
    _terminate(proc)
    raw = raw_acc[0]
    cleaned = extract_model_response(strip_ansi(raw), prompt, raw=raw)
    return cleaned, raw, {
        "raw_bytes": len(raw), "ready": True, "mode": "chunked",
        "ready_s": round(t_ready - t_spawn, 2),
        "send_s": round(time.time() - sent_at, 2),
        "aborted": aborted, "n_chunks": n,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cli", required=True, choices=["freebuff"])
    ap.add_argument("--mode", choices=["single", "fileref", "chunked"],
                    default="single",
                    help="single=one-line send; fileref=write prompt to temp "
                         "file and ask model to Read it; chunked=<=450-char "
                         "paragraph chunks with FINAL marker")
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

    kw = dict(pre_wait=args.pre_wait, ready_timeout=args.ready_timeout,
              idle_secs=args.idle_secs, hard_timeout=args.hard_timeout,
              send_delay=args.send_delay, debug=args.debug)
    fn = {"fileref": drive_fileref, "chunked": drive_chunked}.get(args.mode, drive)
    try:
        cleaned, raw, meta = fn(args.cli, prompt, **kw)
    except Exception as e:
        print(f"{args.cli} pty error: {e}", file=sys.stderr)
        return 2
    meta = dict(meta)
    meta.setdefault("mode", args.mode)

    if args.save_raw:
        try:
            Path(args.save_raw).write_text(raw, encoding="utf-8", errors="replace")
        except Exception as e:
            print(f"save-raw failed: {e}", file=sys.stderr)
    if args.debug:
        print(f"[pty] meta={meta}", file=sys.stderr)
    rb = meta.get("raw_bytes")
    if meta.get("aborted"):
        print(f"{args.cli} aborted by TUI; raw_bytes={rb}", file=sys.stderr)
        return 4
    if not meta.get("ready"):
        print(f"{args.cli} never reached ready state; raw_bytes={rb}", file=sys.stderr)
        return 5
    sys.stdout.write(cleaned)
    if not cleaned:
        print(f"\n[{args.cli}] empty cleaned output, raw_bytes={rb or 0}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
