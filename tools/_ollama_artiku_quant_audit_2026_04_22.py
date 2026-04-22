"""Senior Quant Auditor via Artiku + 480B/671B companions. Underscore-prefixed."""
from __future__ import annotations
import concurrent.futures
import json
import subprocess
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PROMPT_PATH = REPO_ROOT / "reports" / "_ollama_artiku_quant_audit_prompt_2026_04_22.md"
OUT_DIR = REPO_ROOT / "reports" / "_ollama_artiku_quant_audit_2026_04_22"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OLLAMA_EXE = r"C:\Users\zerou\AppData\Local\Programs\Ollama\ollama.exe"

# Artiku is the headline 480B deep-repo auditor per user guidance. Companions
# are verified 480B+ models for cross-check / consensus / contrarian perspective.
MODELS = [
    "artiku348/loker.v2.1-cld-cdr-480b",   # Headline: user-recommended 480B coder
    "jcyhsiao/qwen3.5cloud",                # Algo specialist
    "blissful_ishizaka_626/gemma4-cloud",   # Chain-of-thought reasoner
    "qwen3-coder:480b-cloud",               # Known-good 480B Qwen
    "deepseek-v3.1:671b-cloud",             # Bigger context + strong structural reasoning
]

# Longer timeout — Artiku took 60s just to answer "2+2" earlier. Real audit may
# need several minutes for thorough response.
TIMEOUT_S = 900


def run_model(model: str, prompt: str) -> dict:
    safe = model.replace(":", "_").replace("/", "_").replace(".", "_")
    out_file = OUT_DIR / f"{safe}.md"
    err_file = OUT_DIR / f"{safe}.err"
    t0 = time.time()
    try:
        result = subprocess.run(
            [OLLAMA_EXE, "run", model],
            input=prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_S,
        )
        elapsed = time.time() - t0
        stdout = result.stdout or ""
        stderr = result.stderr or ""
        out_file.write_text(stdout, encoding="utf-8")
        if stderr.strip():
            err_file.write_text(stderr, encoding="utf-8")
        return {
            "model": model,
            "returncode": result.returncode,
            "elapsed_s": round(elapsed, 1),
            "chars": len(stdout),
            "err_chars": len(stderr),
        }
    except subprocess.TimeoutExpired:
        return {"model": model, "returncode": -1, "error": f"timeout after {TIMEOUT_S}s"}
    except Exception as e:
        return {"model": model, "returncode": -2, "error": repr(e)}


def main() -> None:
    prompt = PROMPT_PATH.read_text(encoding="utf-8")
    print(f"prompt_chars={len(prompt)} models={len(MODELS)}")
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(MODELS)) as pool:
        futs = {pool.submit(run_model, m, prompt): m for m in MODELS}
        for fut in concurrent.futures.as_completed(futs):
            r = fut.result()
            print(json.dumps(r, ensure_ascii=False))
            results.append(r)
    summary_path = OUT_DIR / "_summary.json"
    summary_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"summary_written={summary_path}")


if __name__ == "__main__":
    main()
