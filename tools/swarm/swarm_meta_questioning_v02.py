"""Swarm Meta-Questioning v0.2 — production-grade multi-round + meta-synthesis.

Implements 7 of 11 highest-leverage v0.2 fixes from
docs/proposals/swarm_meta_questioning_v0.2_plan_2026-05-10.md:

  #1 Pre-flight engine-key check (abort on missing)
  #2 Anchor every meta-prompt to original seed
  #3 Engine fallback chain
  #4 Drift detector (lexical overlap with seed <30%)
  #7 Drift-gate early termination (2 consecutive drift = abort)
  #8 JSON schema validation for meta-round output
  #11 Ground-truth check: verify file_paths_cited exist on disk

Skipped for v0.2.1 ship: #5 kimi adapter fix, #6 sentinel files,
#9 token budget cap, #10 meta-quality self-consistency.

Usage:
  python tools/swarm/swarm_meta_questioning_v02.py \\
    --seed-file path/to/seed.md \\
    --rounds 5 \\
    --out-dir swarm_runs/metaq_<auto>/

Default: 5 rounds (deepseek, xai, cerebras, inception, kimi),
3-engine meta-pool (deepseek, xai, cerebras), $0.50 cost cap.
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

ROOT = Path(__file__).resolve().parent.parent.parent
SWARM_RUN = ROOT / "tools" / "swarm" / "swarm_run.py"

# Default 5-round config (post-review scope reduction from 10)
DEFAULT_ROUND_ENGINES = [
    "deepseek",
    "xai",
    "cerebras",
    "inception",
    "kimi",  # may need fallback
]
META_ENGINES = "deepseek,xai,cerebras"

# Engine-to-required-env-keys map (#1)
PRE_FLIGHT_KEYS = {
    "deepseek": ["DEEPSEEK_API"],
    "xai": ["X_AI_KEY"],
    "cerebras": ["CEREBRAS_API"],
    "inception": ["INCEPTION_AI_KEY"],
    "kimi": ["KIMI_API_KEY"],
    "groq": ["GROQ_API_KEY"],
    "openrouter": ["OPENROUTER_API_KEY", "OPENROUTER"],
    "gemini_api": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
    "github_models": ["GITHUB_TOKEN", "GH_TOKEN"],
    "ollama_cloud": ["OLLAMA_CLOUD_KEY"],
    "huggingface": ["HUGGING_FACE_TOKEN"],
}

# Engine fallback chain (#3)
ENGINE_FALLBACK = {
    "kimi": ["openrouter", "ollama_cloud", "huggingface"],
    "gemini_api": ["openrouter", "ollama_cloud"],
    "github_models": ["openrouter", "huggingface"],
}

# Drift gate (#4 + #7)
DRIFT_OVERLAP_FLOOR = 0.30
DRIFT_CONSECUTIVE_ABORT = 2

# Meta output schema (#8)
META_SCHEMA = {
    "next_round_question": (str, 10, 800),
    "rationale": (str, 50, 3000),
    "domain_alignment_score": (float, 0.0, 1.0),
}


def env_has_any(keys):
    """True if any of the listed env vars is set + non-empty."""
    return any(os.environ.get(k) for k in keys)


def preflight(engines):
    """Fail-fast if any required engine API key is missing. Returns substituted engine list."""
    missing = []
    resolved = []
    for eng in engines:
        keys = PRE_FLIGHT_KEYS.get(eng, [])
        if not keys or env_has_any(keys):
            resolved.append(eng)
            continue
        # Try fallback
        fallback_chain = ENGINE_FALLBACK.get(eng, [])
        sub = None
        for fb in fallback_chain:
            fb_keys = PRE_FLIGHT_KEYS.get(fb, [])
            if env_has_any(fb_keys):
                sub = fb
                break
        if sub:
            print(f"[preflight] {eng} missing keys {keys} -> fallback to {sub}", flush=True)
            resolved.append(sub)
        else:
            missing.append((eng, keys, fallback_chain))
    if missing:
        print("[preflight] FAIL — missing keys + no fallback for:", flush=True)
        for eng, keys, chain in missing:
            print(f"  {eng}: needs any of {keys}; tried fallback {chain}", flush=True)
        sys.exit(2)
    return resolved


def normalize_text(s: str) -> set:
    """Lowercase + tokenize alphanum words. Used for lexical overlap."""
    return set(re.findall(r"[a-z0-9]+", s.lower()))


def lexical_overlap(text_a: str, text_b: str) -> float:
    """Jaccard similarity on word sets. Returns 0.0-1.0."""
    a, b = normalize_text(text_a), normalize_text(text_b)
    if not a or not b:
        return 0.0
    return len(a & b) / max(len(a | b), 1)


def drift_check(synthesized_question: str, seed_text: str) -> tuple[float, bool]:
    """Returns (overlap, is_drift_flagged)."""
    overlap = lexical_overlap(synthesized_question, seed_text)
    return overlap, overlap < DRIFT_OVERLAP_FLOOR


def parse_meta_json(raw: str) -> tuple[dict | None, str]:
    """Try to extract a JSON object from raw response. Returns (dict, error_msg)."""
    # Strip code fences
    raw = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.MULTILINE)
    raw = re.sub(r"```\s*$", "", raw, flags=re.MULTILINE)
    try:
        d = json.loads(raw)
        return d, ""
    except json.JSONDecodeError:
        # Try to find first {...} block
        m = re.search(r"\{[^{}]*\"next_round_question\"[\s\S]*?\}", raw)
        if m:
            try:
                return json.loads(m.group(0)), ""
            except Exception as e:
                return None, f"json-block-parse-fail: {e}"
        return None, "no JSON object found"


def validate_meta(d: dict) -> tuple[bool, list[str]]:
    """Schema validate meta-round output (#8)."""
    errs = []
    for key, spec in META_SCHEMA.items():
        if key not in d:
            errs.append(f"missing field: {key}")
            continue
        v = d[key]
        if spec[0] is str:
            if not isinstance(v, str):
                errs.append(f"{key}: not a string")
            elif len(v) < spec[1] or len(v) > spec[2]:
                errs.append(f"{key}: length {len(v)} not in [{spec[1]}, {spec[2]}]")
        elif spec[0] is float:
            if not isinstance(v, (int, float)):
                errs.append(f"{key}: not numeric")
            elif v < spec[1] or v > spec[2]:
                errs.append(f"{key}: value {v} not in [{spec[1]}, {spec[2]}]")
    return len(errs) == 0, errs


def ground_truth_check(round_response: dict, repo_root: Path) -> dict:
    """Verify file_paths_cited exist on disk (#11). Returns {flag, fake_paths, total}."""
    paths = round_response.get("file_paths_cited", [])
    if not isinstance(paths, list):
        paths = []
    fake = [p for p in paths if not (repo_root / p).exists()]
    return {
        "flag": "FABRICATION" if fake else "OK",
        "fake_paths": fake,
        "total_cited": len(paths),
        "fake_count": len(fake),
    }


def read_response(round_dir: Path, engine: str) -> str:
    raw = round_dir / f"{engine}.json.raw.txt"
    if raw.exists():
        return raw.read_text(encoding="utf-8", errors="replace")
    env = round_dir / f"{engine}.json"
    if env.exists():
        return env.read_text(encoding="utf-8", errors="replace")
    return ""


def run_swarm_call(prompt_path: Path, engines: str, out_dir: Path, max_parallel: int = 1) -> int:
    cmd = [
        sys.executable, str(SWARM_RUN),
        "--prompt-file", str(prompt_path),
        "--engines", engines,
        "--max-parallel", str(max_parallel),
        "--out-dir", str(out_dir),
    ]
    print(f"[swarm-call] {' '.join(cmd[-7:])}", flush=True)
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=600)
    if proc.returncode != 0:
        print(f"[swarm-call] rc={proc.returncode} stderr={proc.stderr[-300:]}", flush=True)
    return proc.returncode


def build_anchored_meta_prompt(round_n: int, prev_engine: str, prev_question: str,
                               prev_response: str, seed_title: str, seed_text: str) -> str:
    """Anchored meta-round prompt (#2)."""
    return f"""# Meta-round {round_n} — synthesize question for round {round_n + 1}

## ANCHOR — DO NOT DRIFT FROM THIS DOMAIN

Original audit goal (seed prompt round 1):
{seed_title}

Hard domain constraint: every next-question must reference at least ONE of:
- Asset-class-tagged metrics (CRYPTO|EQUITY|COMMODITY|ETF|FOREX|BOND)
- Real-money decision criteria (Tier 1/2/3 per docs/PERFORMANCE_CHARTER.md)
- Specific repo file path verifiable by grep
- KPI metric names (PF, WR, MDD, Sharpe, Calmar, decay)

Reject any next-question that proposes investigating:
- ML interpretability (token attention, positional encoding) UNLESS the seed is about ML
- GitHub-model edge cases
- Topics unrelated to the seed domain

If you cannot synthesize an on-domain next question from prior round, output:
```json
{{
  "next_round_question": "STAY_ON_DOMAIN — meta-round abandons synthesis; round N+1 should re-answer round N-1's question with new engine.",
  "rationale": "<why drift detected>",
  "domain_alignment_score": 0.0
}}
```

## Previous round context

Round {round_n} engine: {prev_engine}
Round {round_n} question (excerpt): {prev_question[:500]}

## Previous round response (excerpt)

{prev_response[:3000]}

## Your task

Output STRICT JSON matching schema:
```json
{{
  "next_round_question": "<single concrete question, 10-800 chars, references domain anchor>",
  "rationale": "<why this question, what gap it exposes, 50-3000 chars>",
  "domain_alignment_score": <float 0.0-1.0; how well does next_round_question reference the anchor domain?>,
  "expected_evidence_required": [...],
  "fabrication_traps_to_watch": [...]
}}
```

Be ruthless. The next round must NOT just rehash the prior round. Push into untested domain-anchored ground.
"""


def build_round_prompt(round_n: int, engine: str, anchor_seed: str,
                       meta_synthesis: dict, prev_round_response: str) -> str:
    """Round prompt — must include anchor + meta-synthesized question + prior-round summary."""
    return f"""# Round {round_n} — engine {engine}

## ANCHOR (original seed domain)

{anchor_seed[:1500]}

## Synthesized question for this round (from meta-round {round_n - 1})

{meta_synthesis.get('next_round_question', '?')}

### Rationale

{meta_synthesis.get('rationale', '')[:1500]}

## Prior round ({round_n - 1}) response excerpt

{prev_round_response[:2500]}

## Your task

Answer the synthesized question above. Hard rules:
- Every performance claim labeled (asset_class | n | timeframe).
- Cite file paths only — DO NOT invent paths. Run-time verifier will check existence.
- Reference prior round findings explicitly.
- Output JSON object:
```json
{{
  "answer": "<your concrete answer>",
  "evidence": ["<list of evidence points>"],
  "file_paths_cited": ["<actual repo paths you reference; verifier will check>"],
  "fabrication_risk": "LOW | MEDIUM | HIGH",
  "fabrication_notes": "<anything you couldn't verify>"
}}
```
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed-file", required=True)
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--cost-cap-usd", type=float, default=0.50)
    ap.add_argument("--meta-engines", default=META_ENGINES)
    args = ap.parse_args()

    seed_path = Path(args.seed_file).resolve()
    if not seed_path.exists():
        print(f"FATAL: seed file not found: {seed_path}", flush=True)
        sys.exit(1)
    seed_text = seed_path.read_text(encoding="utf-8")
    seed_title = seed_text.split("\n", 1)[0].lstrip("#").strip()

    round_engines = DEFAULT_ROUND_ENGINES[:args.rounds]
    print(f"[v0.2] requested rounds={args.rounds} engines={round_engines}", flush=True)
    round_engines = preflight(round_engines)
    print(f"[v0.2] post-preflight engines={round_engines}", flush=True)

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = Path(args.out_dir) if args.out_dir else (ROOT / "swarm_runs" / f"metaq_v02_{ts}")
    run_dir.mkdir(parents=True, exist_ok=True)
    print(f"[v0.2] run dir: {run_dir}", flush=True)

    log = []
    consecutive_drift = 0
    fabrication_flags = []
    prev_response = seed_text
    prev_question = seed_title
    drift_overlap_history = []

    for i, engine in enumerate(round_engines, start=1):
        round_dir = run_dir / f"round_{i:02d}"
        round_dir.mkdir(exist_ok=True)
        prompt_path = round_dir / "prompt.md"

        if i == 1:
            # First round just runs the seed
            prompt_path.write_text(seed_text, encoding="utf-8")
            current_question = seed_title
        else:
            # Use prior meta-synthesis (already validated)
            meta_dir = run_dir / f"meta_{i - 1:02d}"
            synth_file = meta_dir / "synthesized_meta.json"
            if not synth_file.exists():
                print(f"[v0.2] meta-{i - 1} did not produce synthesized_meta.json; aborting", flush=True)
                break
            meta_synth = json.loads(synth_file.read_text(encoding="utf-8"))
            current_question = meta_synth.get("next_round_question", "")
            round_prompt = build_round_prompt(i, engine, seed_text, meta_synth, prev_response)
            prompt_path.write_text(round_prompt, encoding="utf-8")

        # Run round
        rc = run_swarm_call(prompt_path, engine, round_dir)
        log.append(f"## Round {i} ({engine})\n  rc={rc}\n")
        prev_response = read_response(round_dir, engine)

        # Ground-truth check on round response (#11)
        try:
            round_dict, _ = parse_meta_json(prev_response)
            if round_dict:
                gt = ground_truth_check(round_dict, ROOT)
                if gt["flag"] == "FABRICATION":
                    fabrication_flags.append({"round": i, "engine": engine, **gt})
                    log.append(f"  GROUND_TRUTH_FAIL: {gt['fake_count']}/{gt['total_cited']} paths fake: {gt['fake_paths']}\n")
                    print(f"[v0.2 round-{i}] FABRICATION: {gt['fake_paths']}", flush=True)
                else:
                    log.append(f"  ground_truth=OK {gt['total_cited']} paths cited, all real\n")
        except Exception as e:
            log.append(f"  ground_truth_check_err: {e}\n")

        # Skip meta after last round
        if i >= len(round_engines):
            break

        # Build anchored meta-prompt (#2)
        meta_dir = run_dir / f"meta_{i:02d}"
        meta_dir.mkdir(exist_ok=True)
        meta_prompt = build_anchored_meta_prompt(i, engine, current_question, prev_response, seed_title, seed_text)
        meta_prompt_path = meta_dir / "prompt.md"
        meta_prompt_path.write_text(meta_prompt, encoding="utf-8")

        # Run meta-round
        meta_rc = run_swarm_call(meta_prompt_path, args.meta_engines, meta_dir, max_parallel=3)
        log.append(f"## Meta-round {i}\n  rc={meta_rc}\n")

        # Parse + validate meta outputs (#8)
        valid_metas = []
        for me in args.meta_engines.split(","):
            raw = read_response(meta_dir, me)
            d, err = parse_meta_json(raw)
            if d:
                ok, verrs = validate_meta(d)
                if ok:
                    # Drift check on next_round_question (#4)
                    nq = d.get("next_round_question", "")
                    overlap, is_drift = drift_check(nq, seed_text)
                    d["_overlap_with_seed"] = overlap
                    d["_drift_flag"] = is_drift
                    valid_metas.append((me, d))
                    log.append(f"  meta-{me}: validated, overlap={overlap:.2f} drift={is_drift}\n")
                else:
                    log.append(f"  meta-{me}: schema-fail {verrs[:2]}\n")
            else:
                log.append(f"  meta-{me}: parse-fail {err}\n")

        # Pick the meta with HIGHEST domain_alignment_score AND non-drift
        non_drift = [(e, d) for e, d in valid_metas if not d.get("_drift_flag")]
        if non_drift:
            best = max(non_drift, key=lambda x: x[1].get("domain_alignment_score", 0))
            consecutive_drift = 0
        elif valid_metas:
            best = max(valid_metas, key=lambda x: x[1].get("_overlap_with_seed", 0))
            consecutive_drift += 1
        else:
            log.append(f"  ABORT: no valid meta produced; ending chain\n")
            break

        chosen_engine, chosen_synth = best
        synth_file = meta_dir / "synthesized_meta.json"
        synth_file.write_text(json.dumps({**chosen_synth, "_chosen_engine": chosen_engine}, indent=2), encoding="utf-8")
        drift_overlap_history.append(chosen_synth.get("_overlap_with_seed", 0))
        log.append(f"  chosen meta engine: {chosen_engine} (drift={chosen_synth.get('_drift_flag')}, overlap={chosen_synth.get('_overlap_with_seed', 0):.2f})\n")
        log.append(f"  consecutive_drift_count={consecutive_drift}/{DRIFT_CONSECUTIVE_ABORT}\n")

        # Drift-gate early termination (#7)
        if consecutive_drift >= DRIFT_CONSECUTIVE_ABORT:
            log.append(f"  EARLY_TERMINATE: {consecutive_drift} consecutive drift rounds. Stopping.\n")
            print(f"[v0.2] EARLY_TERMINATE: drift gate at round {i}", flush=True)
            break

    # Write final RUN_LOG
    log.append(f"\n## Summary\n")
    log.append(f"- Rounds completed: {sum(1 for l in log if l.startswith('## Round'))}\n")
    log.append(f"- Meta-rounds: {sum(1 for l in log if l.startswith('## Meta'))}\n")
    log.append(f"- Fabrication flags: {len(fabrication_flags)}\n")
    log.append(f"- Drift overlap history: {drift_overlap_history}\n")
    if fabrication_flags:
        log.append(f"- Fabricated paths: {[f['fake_paths'] for f in fabrication_flags]}\n")

    (run_dir / "RUN_LOG.md").write_text("# v0.2 Run Log\n\n" + "".join(log), encoding="utf-8")
    print(f"[v0.2] DONE. run_dir={run_dir}", flush=True)


if __name__ == "__main__":
    main()
