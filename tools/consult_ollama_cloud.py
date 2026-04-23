#!/usr/bin/env python3
"""Consult Ollama cloud models for a second opinion (mirrors consult_cerebras.py).

Usage:
    py -3.14 tools/consult_ollama_cloud.py <prompt.md>

Output: `reports/consult_ollama_<UTCstamp>.md` with all responses.

Models queried (per memory reference_ollama_cloud.md):
    - gpt-oss:120b-cloud          (OpenAI open model via Ollama cloud)
    - deepseek-v3.1:671b-cloud    (DeepSeek V3.1 — 671B MoE)
    - kimi-k2.5:1t-cloud          (Moonshot Kimi; memory notes k2.5 works)

Runs each via ``ollama run <model>`` with prompt on stdin. Captures stdout;
strips ANSI noise. Fast-fail if a model returns empty.
"""
from __future__ import annotations

import concurrent.futures
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

MODELS = [
    # Available + working (verified 2026-04-23 via `ollama list | grep cloud`)
    "gpt-oss:120b-cloud",
    "deepseek-v3.2:cloud",
    "glm-4.6:cloud",
]

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b\[\?[0-9;]*[a-zA-Z]")


def _strip_ansi(s: str) -> str:
    return ANSI_RE.sub("", s)


def query(model: str, prompt: str, timeout: int = 180) -> dict:
    t0 = time.time()
    try:
        result = subprocess.run(
            ["ollama", "run", model],
            input=prompt,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        content = _strip_ansi(result.stdout or "").strip()
        # Strip "Thinking..." prefix common on gpt-oss thinking output.
        if content.lower().startswith("thinking"):
            parts = re.split(r"\.\.\.done thinking\.?", content, maxsplit=1, flags=re.IGNORECASE)
            if len(parts) == 2:
                content = parts[1].strip()
        return {
            "model": model,
            "ok": bool(content) and result.returncode == 0,
            "elapsed_s": round(time.time() - t0, 1),
            "content": content,
            "returncode": result.returncode,
            "stderr_tail": (result.stderr or "")[-500:],
        }
    except subprocess.TimeoutExpired:
        return {"model": model, "ok": False, "elapsed_s": round(time.time() - t0, 1), "error": "timeout"}
    except Exception as exc:
        return {"model": model, "ok": False, "elapsed_s": round(time.time() - t0, 1), "error": f"{type(exc).__name__}: {exc}"}


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: py -3.14 tools/consult_ollama_cloud.py <prompt.md>", file=sys.stderr)
        return 1
    prompt_path = Path(sys.argv[1])
    prompt = prompt_path.read_text(encoding="utf-8")
    if not prompt.strip():
        print("ERROR: empty prompt", file=sys.stderr)
        return 1

    print(f"Consulting {len(MODELS)} Ollama cloud models on a {len(prompt)}-char prompt...")

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(MODELS)) as ex:
        futs = [ex.submit(query, m, prompt) for m in MODELS]
        results = [f.result() for f in futs]

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = REPO / "reports" / f"consult_ollama_{stamp}.md"
    out.parent.mkdir(parents=True, exist_ok=True)

    lines = [f"# Ollama-cloud Multi-Model Consultation\n\n**Run:** {stamp}\n"]
    lines.append("## Prompt\n\n```")
    lines.append(prompt.rstrip())
    lines.append("```\n")
    for r in results:
        lines.append(f"\n---\n\n## {r['model']}  ({'OK' if r['ok'] else 'FAILED'}, {r['elapsed_s']}s)\n")
        if r["ok"]:
            lines.append(r["content"])
        else:
            lines.append(f"**error:** `{r.get('error') or 'nonzero exit'}`  rc={r.get('returncode')}")
            if r.get('stderr_tail'):
                lines.append(f"\n<details><summary>stderr</summary>\n\n```\n{r['stderr_tail']}\n```\n</details>")
    out.write_text("\n".join(lines), encoding="utf-8")

    print(f"\nReport -> {out.relative_to(REPO)}")
    for r in results:
        tag = "OK" if r["ok"] else "FAIL"
        chars = len(r.get('content', '')) if r['ok'] else 0
        print(f"  [{tag}] {r['model']:<34} {r['elapsed_s']:>6.1f}s  {chars} chars")
    return 0


if __name__ == "__main__":
    sys.exit(main())
