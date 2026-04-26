#!/usr/bin/env python3
"""Consult DeepSeek for a second opinion. Mirrors tools/consult_cerebras.py.

Reads prompt from stdin or a single positional path arg, POSTs to
https://api.deepseek.com/chat/completions with model=deepseek-chat (V3),
writes reports/consult_deepseek_<UTC>_<slug>.md.

Requires env DEEPSEEK_API (or DEEPSEEK_API_KEY).
"""
from __future__ import annotations
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-chat"


def _read_prompt() -> tuple[str, str]:
    if len(sys.argv) > 1 and sys.argv[1] not in ("-", "--stdin"):
        p = Path(sys.argv[1])
        slug = re.sub(r"[^a-z0-9]+", "_", p.stem.lower()).strip("_")[:48]
        return p.read_text(encoding="utf-8"), slug or "prompt"
    return sys.stdin.read(), "stdin"


def main() -> int:
    key = os.environ.get("DEEPSEEK_API") or os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        print("DEEPSEEK_API not set in env", file=sys.stderr)
        return 1
    prompt, slug = _read_prompt()
    if not prompt.strip():
        print("empty prompt", file=sys.stderr)
        return 1
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
        "max_tokens": 2000,
    }).encode("utf-8")
    req = urllib.request.Request(
        URL,
        data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        print(f"deepseek error: {e}", file=sys.stderr)
        return 2
    elapsed = time.time() - t0
    content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
    usage = data.get("usage", {})
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = REPO / "reports"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / f"consult_deepseek_{ts}_{slug}.md"
    md = [
        f"# DeepSeek consult — {slug} ({ts})\n",
        f"Model: {MODEL}. Tokens: {usage}. Elapsed: {elapsed:.1f}s.\n",
        "## Prompt\n", "```", prompt[:8000], "```\n",
        "## Response\n", content, "\n",
    ]
    out_path.write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
