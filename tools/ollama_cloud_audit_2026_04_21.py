"""Ollama Cloud multi-model performance audit driver.

Runs 5 diagnostic prompts against 4-5 Ollama Cloud models in parallel
threads, captures raw responses, and writes a markdown report with
consensus / contrarian analysis.

Usage (Windows, repo root):
    python tools/ollama_cloud_audit_2026_04_21.py

Outputs:
    reports/ollama_performance_audit_2026_04_21.md
    reports/ollama_performance_audit_2026_04_21_raw.json
"""
from __future__ import annotations

import concurrent.futures as cf
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OLLAMA = r"C:\Users\zerou\AppData\Local\Programs\Ollama\ollama.exe"
REPORTS = REPO / "reports"
REPORTS.mkdir(exist_ok=True)

# ---- Models to poll (mix of reasoning/coding/general clouds) ----
MODELS = [
    "gpt-oss:120b-cloud",
    "deepseek-v3.1:671b-cloud",
    "qwen3-coder:480b-cloud",
    "kimi-k2:1t-cloud",
    "glm-4.6:cloud",
]

# ---- Shared system context fed to every model ----
SYSTEM_CONTEXT = """You are a senior quant reviewing the live performance of a
multi-strategy retail trading system ("findtorontoevents"). Give concrete,
falsifiable answers. Do NOT hedge. Do NOT pad. Write in tight bullets.

REAL NUMBERS (do not hallucinate new ones, reason from these):

SYSTEM-WIDE (all 3,500 closed trades, mixed asset classes):
  full:  n=3500  WR=31.1%  PF=0.72  mean_pnl=-0.324  cum_pnl=-1,134.17
  14d:   n=2518  WR=26.1%  PF=0.65  mean_pnl=-0.464  cum_pnl=-1,169.12
  7d:    n=2216  WR=26.3%  PF=0.61  mean_pnl=-0.556  cum_pnl=-1,232.69
  48h:   n=638   WR=39.3%  PF=1.35  mean_pnl= 0.175  cum_pnl=  111.91
  (48h snapped back positive; 7d is the worst window — degradation is recent.)

WORST STRATEGIES BY VOLUME + PnL (system-wide, all asset classes):
  copy_hl_lb_None              n=278  WR=32.0%  PF=0.56  cum_pnl=-806.39
  st_fear_greed_contrarian     n=627  WR=24.6%  PF=0.37  cum_pnl=-358.82
  kimi_signal_tracking         n=36   WR=27.8%  PF=0.45  cum_pnl= -97.81
  macd_rsi_confluence          n=48   WR=29.2%  PF=0.42  cum_pnl= -50.49
  non_crypto_consensus         n=88   WR= 0.0%  PF=null  cum_pnl=   0.01 (flat, no winners, tiny $)
  cta_commodity_momentum_term  n=46   WR= 8.7%  PF=0.01  cum_pnl=  -4.29

WORST SYMBOLS (CRYPTO unless suffixed =X/=F):
  EURJPY=X (FX)  n=43   WR= 7.0%  PF=0.03
  AVAXUSDT       n=67   WR=16.4%  PF=0.36
  LINKUSDT       n=57   WR=17.5%  PF=0.29
  OPUSDT         n=62   WR=19.4%  PF=0.15  cum=-117.99
  SUIUSDT        n=81   WR=22.2%  PF=0.23  cum= -87.75
  APTUSDT        n=62   WR=22.6%  PF=0.22

HIGH-CONVICTION PICKS FLAGGED (confidence=0.99, CRYPTO):
  OPUSDT  LONG via claude_gainer_st  elite=48  --- on a 19.4% WR symbol
  LINKUSDT LONG via kimi             elite=34  --- on a 17.5% WR symbol
  DOGEUSDT LONG via kimi             elite=48  --- on a 23.1% WR symbol
  (Confidence 0.99 is an anti-signal here.)

CONTEXT RULES (do not violate):
  - "Confidence != Edge": past AIs have conflated self-reported confidence
    with realized profitability. Do NOT recommend stacking confidence.
  - 7 source systems are 99-100% LONG-only. When BTC 4h is red, their
    LONGs underperform. Inverting / symbol-rotating / regime-gating are
    already-approved tools.
  - Mutation-before-kill: try DNA mutation / inverse / symbol rotation
    before adding a strategy to BLOCKED_SOURCE_SYSTEMS.
  - Asset classes differ wildly. Label every claim CRYPTO / FX / FUTURES /
    EQUITY / system-wide. Do not write "the system is losing" without
    naming which slice."""

QUESTIONS = [
    {
        "key": "q1_hypotheses",
        "title": "Q1 — Top 3 hypotheses for net-negative PnL (ranked by likelihood)",
        "prompt": """Given 3,500 trades system-wide at 31.1% WR and PF 0.72
(14d WR=26.1%, 7d WR=26.3%, 48h=39.3% — recent bounce), what are the TOP 3
hypotheses for why the system is net-negative? Rank by likelihood (most →
least), give 1-2 sentence reasoning each, and name ONE cheap test that would
falsify each hypothesis in under 24 hours. No hedging, no lists of 10.""",
    },
    {
        "key": "q2_kill_order",
        "title": "Q2 — Worst 3 strategies: kill order + replacement methodology",
        "prompt": """The three worst high-volume strategies are:
  (A) copy_hl_lb_None          n=278  WR=32.0%  PF=0.56  cum=-806
  (B) st_fear_greed_contrarian n=627  WR=24.6%  PF=0.37  cum=-359
  (C) kimi_signal_tracking     n=36   WR=27.8%  PF=0.45  cum=-98
Which do we kill FIRST and why? For each of the other two, propose a
specific MUTATION (inverse / regime-gate / symbol-rotate / timeframe
shift / confidence threshold) — not "retrain on more data". Be concrete:
exact flip / exact filter. Remember: kill-without-replacement is forbidden
in this repo.""",
    },
    {
        "key": "q3_confidence_recalibration",
        "title": "Q3 — Recalibrating the confidence-0.99 anti-signal",
        "prompt": """CRYPTO high-conviction picks at confidence 0.99 are landing
on symbols with 17-23% historical WR (OPUSDT 19.4%, LINKUSDT 17.5%, DOGEUSDT
23.1%). The confidence score is currently anti-predictive. Propose a
recalibration METHOD (not just "use isotonic regression" — specify the
feature set, the training window, the cross-validation protocol, AND a
concrete cutoff at which a 0.99-rated pick should be DROPPED rather than
traded). Also: should we blend confidence with symbol-conditional WR as a
prior, and how? Keep it under 250 words.""",
    },
    {
        "key": "q4_regime_allocation",
        "title": "Q4 — LONG/SHORT balance when BTC 4h is red (CRYPTO)",
        "prompt": """In a CRYPTO regime where BTC 4h close < 4h open (red), 7 of
our source systems are 99-100% LONG-only and bleed. Propose a regime-gated
allocation: what % LONG, % SHORT, % FLAT per state {btc_4h=red-strong,
red-weak, green-weak, green-strong}? Which existing tools should we use
(inverse flag, symbol rotation to SHORT-capable dna_winner/luxalgo,
timeframe escalation to 1D)? Give a table. Constrain to integer-percent
allocations that sum to 100.""",
    },
    {
        "key": "q5_recovery_plan",
        "title": "Q5 — Rebuild vs surgical-fix + 30/60/90 recovery plan",
        "prompt": """Do we rebuild this multi-strategy system from scratch or
apply surgical fixes? Make a call (rebuild / surgical / hybrid), then give
a 30-60-90 day recovery plan: exact deliverables per window, the numeric
gate that must be passed to advance (e.g., "system-wide WR >= 42% AND PF
>= 1.1 on rolling 500-trade window"), and what gets KILLED at each gate
failure. The system has real money at stake; don't propose research
projects with no decision boundary.""",
    },
]


def run_ollama(model: str, question: dict) -> dict:
    """Call one model with one question via ollama run (stdin prompt)."""
    full_prompt = f"{SYSTEM_CONTEXT}\n\n---\nQUESTION:\n{question['prompt']}\n"
    started = time.time()
    try:
        proc = subprocess.run(
            [OLLAMA, "run", model],
            input=full_prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=420,
        )
        elapsed = time.time() - started
        # ollama run writes response to stdout, escape codes possible on Windows
        raw = proc.stdout or ""
        # Strip common ANSI/CSI escape sequences
        import re
        cleaned = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", raw)
        cleaned = cleaned.replace("\x1b[?2026h", "").replace("\x1b[?2026l", "")
        cleaned = cleaned.replace("\x1b[?25l", "").replace("\x1b[?25h", "")
        cleaned = re.sub(r"\s*\[?\?25[lh]\s*", "", cleaned)
        cleaned = re.sub(r"\s*\[?\?2026[lh]\s*", "", cleaned)
        cleaned = re.sub(r"\s*\[1G\s*", "", cleaned)
        cleaned = re.sub(r"\s*\[2K\s*", "", cleaned)
        cleaned = re.sub(r"\s*\[K\s*", "", cleaned)
        cleaned = re.sub(r"[⠀-⣿]\s*", "", cleaned)  # braille spinners
        cleaned = cleaned.strip()
        return {
            "model": model,
            "question_key": question["key"],
            "question_title": question["title"],
            "elapsed_sec": round(elapsed, 1),
            "returncode": proc.returncode,
            "stderr_tail": (proc.stderr or "").splitlines()[-3:],
            "response": cleaned,
            "error": None,
        }
    except subprocess.TimeoutExpired:
        return {
            "model": model,
            "question_key": question["key"],
            "question_title": question["title"],
            "elapsed_sec": round(time.time() - started, 1),
            "returncode": -1,
            "stderr_tail": [],
            "response": "",
            "error": "TIMEOUT after 420s",
        }
    except Exception as e:
        return {
            "model": model,
            "question_key": question["key"],
            "question_title": question["title"],
            "elapsed_sec": round(time.time() - started, 1),
            "returncode": -2,
            "stderr_tail": [],
            "response": "",
            "error": f"{type(e).__name__}: {e}",
        }


def main():
    print(f"[audit] repo={REPO}")
    print(f"[audit] models={len(MODELS)} questions={len(QUESTIONS)} "
          f"calls={len(MODELS)*len(QUESTIONS)}")
    print(f"[audit] ollama={OLLAMA}")

    jobs = [(m, q) for m in MODELS for q in QUESTIONS]
    results: list[dict] = []

    # Run with modest concurrency so we don't trip cloud rate limits.
    # 3 concurrent calls is a safe default for paid Ollama Cloud plans.
    max_workers = 3
    with cf.ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(run_ollama, m, q): (m, q) for m, q in jobs}
        for i, fut in enumerate(cf.as_completed(futures), 1):
            m, q = futures[fut]
            try:
                r = fut.result()
                results.append(r)
                tag = "OK" if r["error"] is None and r["response"] else "FAIL"
                print(f"[audit] [{i}/{len(jobs)}] {tag} {m} :: {q['key']} "
                      f"({r['elapsed_sec']}s, {len(r['response'])} chars)")
            except Exception as e:
                print(f"[audit] [{i}/{len(jobs)}] EXC {m} :: {q['key']} :: {e}")
                results.append({
                    "model": m,
                    "question_key": q["key"],
                    "question_title": q["title"],
                    "elapsed_sec": 0,
                    "returncode": -3,
                    "stderr_tail": [],
                    "response": "",
                    "error": f"executor: {e}",
                })

    raw_path = REPORTS / "ollama_performance_audit_2026_04_21_raw.json"
    raw_path.write_text(
        json.dumps({"generated_utc": dt.datetime.utcnow().isoformat() + "Z",
                    "models": MODELS,
                    "questions": QUESTIONS,
                    "results": results}, indent=2),
        encoding="utf-8",
    )
    print(f"[audit] wrote raw: {raw_path}")

    # ---- Build markdown report ----
    md = []
    md.append("# Ollama Cloud Performance Audit — 2026-04-21")
    md.append("")
    md.append(f"Generated (UTC): {dt.datetime.utcnow().isoformat()}Z  ")
    md.append(f"Models polled ({len(MODELS)}): " +
              ", ".join(f"`{m}`" for m in MODELS) + "  ")
    md.append(f"Questions: {len(QUESTIONS)}  ")
    md.append(f"Total calls: {len(jobs)}  ")
    ok = sum(1 for r in results if r["error"] is None and r["response"])
    md.append(f"Successful responses: {ok} / {len(jobs)}  ")
    md.append("")
    md.append("> Asset-class labels in this report: **system-wide** covers all "
              "3,500 closed trades (mixed CRYPTO + FX + FUTURES + EQUITY). "
              "Where a slice is asset-specific it is labeled explicitly.")
    md.append("")
    md.append("---")
    md.append("")

    # Per-question sections — grouped by question, all models' answers
    # side by side, so consensus/contrarian is easy to spot.
    for q in QUESTIONS:
        md.append(f"## {q['title']}")
        md.append("")
        md.append(f"**Prompt:** {q['prompt'].strip()}")
        md.append("")
        for m in MODELS:
            r = next((r for r in results
                      if r["model"] == m and r["question_key"] == q["key"]),
                     None)
            md.append(f"### `{m}`")
            if r is None:
                md.append("_(no result)_")
            elif r["error"]:
                md.append(f"**ERROR:** {r['error']}")
                if r["stderr_tail"]:
                    md.append("```")
                    md.extend(r["stderr_tail"])
                    md.append("```")
            elif not r["response"]:
                md.append("_(empty response)_")
                if r["stderr_tail"]:
                    md.append("```")
                    md.extend(r["stderr_tail"])
                    md.append("```")
            else:
                md.append(f"_({r['elapsed_sec']}s, {len(r['response'])} chars)_")
                md.append("")
                md.append(r["response"])
            md.append("")
        md.append("---")
        md.append("")

    md.append("## Synthesis Placeholder")
    md.append("")
    md.append("_Consensus / contrarian analysis and ranked-fix table are "
              "written BELOW this script's raw dump by the calling agent "
              "after inspecting all responses._")
    md.append("")

    out_path = REPORTS / "ollama_performance_audit_2026_04_21.md"
    out_path.write_text("\n".join(md), encoding="utf-8")
    print(f"[audit] wrote report: {out_path}")
    print(f"[audit] summary: {ok}/{len(jobs)} successful responses")


if __name__ == "__main__":
    main()
