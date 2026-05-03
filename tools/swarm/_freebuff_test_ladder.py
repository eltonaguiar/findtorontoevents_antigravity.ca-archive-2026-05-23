#!/usr/bin/env python3
"""Freebuff long-prompt test ladder.

Generates 4 standalone test invocations to validate pty_driver.py's
single/fileref/chunked modes. Does NOT auto-run them — each test costs
real freebuff free-tier quota and takes 1-5 minutes; the user runs each
explicitly.

After running each test, the script writes:
    swarm_runs/_freebuff_ladder/test_{N}.json    (cleaned + meta)
    swarm_runs/_freebuff_ladder/test_{N}.raw.txt (raw PTY capture)

Usage:
    # Generate test prompt files + print invocation commands
    python tools/swarm/_freebuff_test_ladder.py

    # Then run individual tests manually:
    python tools/swarm/_freebuff_test_ladder.py --run 1
    python tools/swarm/_freebuff_test_ladder.py --run 2
    python tools/swarm/_freebuff_test_ladder.py --run 3
    python tools/swarm/_freebuff_test_ladder.py --run 4
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LADDER_DIR = REPO / "swarm_runs" / "_freebuff_ladder"
PTY_DRIVER = REPO / "tools" / "swarm" / "pty_driver.py"
BRIEFING = REPO / "swarm_runs" / "briefing_asset_class_audit.md"


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _gen_short_prompt() -> str:
    # ~200 chars; instruct model to self-report length so we can assert.
    return (
        "Self-check: count the characters in this exact prompt and reply "
        "with JSON {\"count\": <int>, \"echo\": \"200-char check\"}. "
        "Do not include markdown fences. Just the JSON object."
    )


def _gen_long_prompt(target_chars: int = 1200) -> str:
    base = (
        "You are a JSON-only responder. Answer the question below strictly "
        "as {\"answer\": \"<text>\"} with no fences. Question: summarize the "
        "following bullet list of synthetic asset-class observations into "
        "one sentence per asset class, naming each class explicitly.\n\n"
    )
    bullets = []
    classes = ["EQUITY", "CRYPTO", "FOREX", "COMMODITY", "BOND", "ETF"]
    for i, cls in enumerate(classes * 4):
        bullets.append(
            f"- {cls} obs {i}: PF {1.2 + (i % 7) * 0.1:.2f}, "
            f"WR {40 + (i % 13)}%, n {50 + i * 17}, mdd "
            f"{8 + (i % 9)}%, source synthetic_strategy_{i}, "
            f"horizon {(i % 4) + 1}d, regime {'bull' if i % 2 else 'chop'}."
        )
    text = base + "\n".join(bullets) + "\n"
    while len(text) < target_chars:
        text += f"  Filler line {len(text)} to pad to target length.\n"
    return text[:target_chars]


def _ensure_dirs() -> None:
    LADDER_DIR.mkdir(parents=True, exist_ok=True)


def _write_prompt_files() -> dict[int, Path]:
    _ensure_dirs()
    files: dict[int, Path] = {}
    files[1] = LADDER_DIR / "prompt_1_short.md"
    files[1].write_text(_gen_short_prompt(), encoding="utf-8")
    files[2] = LADDER_DIR / "prompt_2_long_single.md"
    files[2].write_text(_gen_long_prompt(1200), encoding="utf-8")
    files[3] = LADDER_DIR / "prompt_3_long_chunked.md"
    files[3].write_text(_gen_long_prompt(1200), encoding="utf-8")
    files[4] = BRIEFING  # use the real 6826-char briefing
    return files


def _test_spec(n: int) -> dict:
    files = _write_prompt_files()
    p = files[n]
    specs = {
        1: {"mode": "single", "prompt_file": p,
            "expect_substring": "200",
            "note": "200-char prompt; mode=single regression check"},
        2: {"mode": "single", "prompt_file": p,
            "expect_substring": "EQUITY",
            "note": "1200-char prompt; mode=single — "
                    "expect EITHER truncation OR full response (record)"},
        3: {"mode": "chunked", "prompt_file": p,
            "expect_substring": "EQUITY",
            "note": "1200-char prompt; mode=chunked — expect full response"},
        4: {"mode": "fileref", "prompt_file": p,
            "expect_substring": "EQUITY",
            "note": "6826-char asset-class brief; mode=fileref"},
    }
    return specs[n]


def _invocation(n: int) -> list[str]:
    spec = _test_spec(n)
    out_json = LADDER_DIR / f"test_{n}.json"
    out_raw = LADDER_DIR / f"test_{n}.raw.txt"
    return [
        sys.executable, str(PTY_DRIVER),
        "--cli", "freebuff",
        "--mode", spec["mode"],
        "--prompt-file", str(spec["prompt_file"]),
        "--save-raw", str(out_raw),
        "--hard-timeout", "300",
        "--idle-secs", "15",
        "--debug",
    ]


def _run_test(n: int) -> int:
    spec = _test_spec(n)
    cmd = _invocation(n)
    out_json = LADDER_DIR / f"test_{n}.json"
    print(f"[ladder] running test {n}: {spec['note']}", file=sys.stderr)
    print(f"[ladder] cmd: {' '.join(cmd)}", file=sys.stderr)
    t0 = datetime.now(timezone.utc)
    proc = subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=600)
    t1 = datetime.now(timezone.utc)
    cleaned = proc.stdout
    meta = {
        "test_n": n,
        "mode": spec["mode"],
        "prompt_file": str(spec["prompt_file"]),
        "prompt_bytes": Path(spec["prompt_file"]).stat().st_size,
        "expect_substring": spec["expect_substring"],
        "expect_present": spec["expect_substring"].lower() in cleaned.lower(),
        "rc": proc.returncode,
        "stderr_tail": proc.stderr[-1500:],
        "cleaned_bytes": len(cleaned),
        "started_utc": t0.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ended_utc": t1.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "elapsed_s": round((t1 - t0).total_seconds(), 2),
        "note": spec["note"],
    }
    out = {"meta": meta, "cleaned": cleaned}
    out_json.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[ladder] wrote {out_json}", file=sys.stderr)
    print(f"[ladder] expect '{spec['expect_substring']}' present: "
          f"{meta['expect_present']}", file=sys.stderr)
    return proc.returncode


def _print_commands() -> None:
    _write_prompt_files()
    print("# Freebuff long-prompt test ladder")
    print("# Run each test manually (each consumes free-tier quota; ~1-5 min):")
    print("")
    for n in (1, 2, 3, 4):
        spec = _test_spec(n)
        print(f"# --- Test {n}: {spec['note']} ---")
        print(f"#     mode={spec['mode']}  expect substring "
              f"'{spec['expect_substring']}' in response")
        print(f"python tools/swarm/_freebuff_test_ladder.py --run {n}")
        print("")
    print("# Or invoke pty_driver.py directly (each test below is equivalent):")
    print("")
    for n in (1, 2, 3, 4):
        cmd = _invocation(n)
        # Render with relative paths for readability where possible.
        rendered = " ".join(
            str(Path(c).relative_to(REPO)) if (Path(c).is_absolute()
                                               and str(c).startswith(str(REPO)))
            else c
            for c in cmd
        )
        print(f"# Test {n}:")
        print(rendered)
        print("")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=int, choices=[1, 2, 3, 4],
                    help="run a specific test (1-4); default: print commands")
    args = ap.parse_args()
    if args.run is None:
        _print_commands()
        return 0
    return _run_test(args.run)


if __name__ == "__main__":
    sys.exit(main())
