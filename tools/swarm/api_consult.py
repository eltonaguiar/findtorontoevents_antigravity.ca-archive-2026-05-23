#!/usr/bin/env python3
"""Direct-API consultant for the swarm. Bypasses tools/consult_*.py
(those are widely used by other peer agents and have been reverted by
linters in the past — keep them stable; this module owns the swarm path).

Supports: deepseek, cerebras, xai, inception, ollama_cloud.

Usage:
    python tools/swarm/api_consult.py --provider deepseek --prompt-file p.md
    cat p.md | python tools/swarm/api_consult.py --provider xai -

Reads prompt from positional arg (path or `-` for stdin) or via
--prompt-file. Writes response text to stdout (utf-8) and exits 0.
Errors go to stderr; exit non-zero.

Env keys:
    DEEPSEEK_API / DEEPSEEK_API_KEY
    CEREBRAS_API / CEREBRAS_API_KEY
    X_AI_KEY / XAI_API_KEY / X_AI / GROK_SUPER
    INCEPTION_AI_KEY / INCEPTION_API_KEY
    OLLAMA_CLOUD_KEY (informational only — local `ollama` CLI does the call)

Model overrides: DEEPSEEK_MODEL, CEREBRAS_MODEL, XAI_MODEL, INCEPTION_MODEL,
                 OLLAMA_CLOUD_MODEL.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

PROVIDERS = {
    "deepseek": {
        "url": "https://api.deepseek.com/chat/completions",
        "model": "deepseek-chat",
        "key_envs": ("DEEPSEEK_API", "DEEPSEEK_API_KEY"),
        "max_tokens_field": "max_tokens",
        "max_tokens": 4000,
    },
    "xai": {
        "url": "https://api.x.ai/v1/chat/completions",
        "model": "grok-3-latest",
        "key_envs": ("X_AI_KEY", "XAI_API_KEY", "X_AI", "GROK_SUPER"),
        "max_tokens_field": "max_tokens",
        "max_tokens": 4000,
    },
    "inception": {
        "url": "https://api.inceptionlabs.ai/v1/chat/completions",
        "model": "mercury-2",
        "key_envs": ("INCEPTION_AI_KEY", "INCEPTION_API_KEY"),
        "max_tokens_field": "max_tokens",
        "max_tokens": 4000,
    },
}


def _read_prompt(path: str | None) -> str:
    if not path or path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def _resolve_key(envs: tuple[str, ...]) -> str | None:
    for n in envs:
        v = os.environ.get(n)
        if v:
            return v
    return None


def _post(url: str, body: dict, key: str, timeout: int = 180) -> dict:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def call_openai_compat(provider: str, prompt: str, model_override: str | None) -> str:
    cfg = PROVIDERS[provider]
    key = _resolve_key(cfg["key_envs"])
    if not key:
        raise RuntimeError(f"{provider}: no key in env (checked {cfg['key_envs']})")
    model = model_override or os.environ.get(f"{provider.upper()}_MODEL", cfg["model"])
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
        cfg["max_tokens_field"]: cfg["max_tokens"],
    }
    data = _post(cfg["url"], body, key)
    return data.get("choices", [{}])[0].get("message", {}).get("content", "") or ""


def call_cerebras(prompt: str, model_override: str | None) -> str:
    """Cerebras has its own SDK and accepts max_completion_tokens."""
    key = _resolve_key(("CEREBRAS_API", "CEREBRAS_API_KEY", "CERBRAS_FREE_ITHINK"))
    if not key:
        raise RuntimeError("cerebras: no key in env")
    try:
        from cerebras.cloud.sdk import Cerebras
    except ImportError as e:
        raise RuntimeError("cerebras: pip install cerebras-cloud-sdk") from e
    model = model_override or os.environ.get("CEREBRAS_MODEL", "gpt-oss-120b")
    client = Cerebras(api_key=key)
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        max_completion_tokens=4000,
    )
    return resp.choices[0].message.content or ""


def call_ollama_cloud(prompt: str, model_override: str | None) -> str:
    """Use local `ollama` CLI (it's signed-in for cloud-tagged models).
    OLLAMA_CLOUD_KEY env is an SSH push-key, NOT a chat token; do not use it for HTTP.
    """
    if shutil.which("ollama") is None:
        raise RuntimeError("ollama_cloud: `ollama` CLI not on PATH")
    model = model_override or os.environ.get("OLLAMA_CLOUD_MODEL", "gpt-oss:120b-cloud")
    proc = subprocess.run(
        ["ollama", "run", model, prompt],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=400, shell=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ollama_cloud rc={proc.returncode}: {proc.stderr[-300:]}")
    out = proc.stdout
    # Strip terminal escapes the CLI emits even when piped.
    import re
    out = re.sub(r"\x1b\[[0-9?;]*[a-zA-Z]", "", out)
    out = re.sub(r"Thinking\.\.\..*?\.\.\.done thinking\.\s*", "", out, flags=re.DOTALL)
    return out.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", required=True,
                    choices=["deepseek", "cerebras", "xai", "inception", "ollama_cloud"])
    ap.add_argument("--prompt-file")
    ap.add_argument("--model")
    ap.add_argument("prompt_path", nargs="?")
    args = ap.parse_args()

    src = args.prompt_file or args.prompt_path or "-"
    prompt = _read_prompt(src)
    if not prompt.strip():
        print("empty prompt", file=sys.stderr)
        return 1

    try:
        if args.provider == "cerebras":
            content = call_cerebras(prompt, args.model)
        elif args.provider == "ollama_cloud":
            content = call_ollama_cloud(prompt, args.model)
        else:
            content = call_openai_compat(args.provider, prompt, args.model)
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", errors="replace")[:500]
        except Exception:
            pass
        print(f"{args.provider} HTTP {e.code}: {body}", file=sys.stderr)
        return 2
    except subprocess.TimeoutExpired:
        print(f"{args.provider} timeout", file=sys.stderr)
        return 4
    except Exception as e:
        print(f"{args.provider} error: {e}", file=sys.stderr)
        return 3

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.stdout.write(content)
    return 0


if __name__ == "__main__":
    sys.exit(main())
