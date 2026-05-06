#!/usr/bin/env python3
"""
Pre-Swarm Orchestrator — Multi-round debate before real swarm deployment
=======================================================================

Generates an approach document for a given mission, then runs 3 rounds
of structured debate between two swarm factions:

  Faction A — Systematic (tools/SWARM style)
              Rigor, evidence, backtest/forward-test alignment,
              reproducibility, institutional-grade thresholds.

  Faction B — Adaptive (.ruflo style)
              Creativity, edge detection, free-tier pragmatism,
              novel patterns, rapid hypothesis testing.

After 3 rounds the factions must agree on a final approach, or the
Coordinator breaks ties.  The final approach is persisted and can
auto-trigger the real swarm.

Usage:
  python tools/SWARM/pre_swarm.py \
      --mission "Review asset-class performance on /audit and find edge" \
      --rounds 3 \
      --output approach.md \
      --trigger-real

  python tools/SWARM/pre_swarm.py \
      --from-file mission.md \
      --faction-a-tier hybrid \
      --faction-b-tier free

Save to DAILYIDEAS_AUDIT.MD:
  python tools/SWARM/pre_swarm.py ... --append-dailyideas
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import textwrap
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# ──────────────────────────────────────────────────────────────────
# CONFIG
# ──────────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SWARM_DIR = REPO_ROOT / "tools" / "SWARM"
RUFLO_DIR = REPO_ROOT / ".ruflo"
APPROACH_DIR = REPO_ROOT / "swarm_runs" / "pre_swarm_approaches"
DAILYIDEAS_PATH = REPO_ROOT / "DAILYIDEAS_AUDIT.MD"

DEFAULT_ROUNDS = 3
DEFAULT_TIMEOUT = 180  # seconds per faction call

# Prompt templates ---------------------------------------------------

INITIAL_APPROACH_PROMPT = """\
You are a senior quantitative trading strategist preparing a mission plan.

MISSION:
{mission}

CONTEXT:
- Repo: findtorontoevents_antigravity.ca
- Goal #1: hedge-fund-grade performance on /audit (Tier 2: PF>1.5, WR>50, MDD<20)
- Asset classes: EQUITY, COMMODITY, BOND, CRYPTO, ETF, FOREX, INDEX, OPTION, FUTURE
- Current edge: EQUITY T2-candidate, COMMODITY meets T2 PF, BOND meets PF+WR but n<100,
  CRYPTO sub-T2 (quan_engine drags elite strategies down), FOREX genuinely sub-floor,
  ETF borderline.
- Resolver v2 shipped 2026-04-28 (PNL_WIN_THRESHOLD_BY_CLASS).

TASK:
Produce a concise but complete APPROACH DOCUMENT with the following sections:
1. OBJECTIVE — one sentence restating the mission in measurable terms.
2. HYPOTHESES — 3-5 falsifiable hypotheses about where edge might exist.
3. DATA_SOURCES — specific JSON files, DB tables, or APIs to query.
4. METHODOLOGY — step-by-step analysis plan (what to compute, in what order).
5. SUCCESS_CRITERIA — how we know the approach worked (metrics / thresholds).
6. RISK_REGISTER — what could go wrong and how to detect it.
7. TOOLING — which swarm engines, scripts, or free APIs to deploy.

Format as Markdown.  Be specific: name exact file paths and field names.
"""

FACTION_A_CRITIQUE_PROMPT = """\
You are Faction A — the SYSTEMATIC faction (tools/SWARM style).
Your values: rigor, reproducibility, institutional thresholds, backtest/forward-test alignment.

CURRENT APPROACH (Round {round_num}):
{approach}

MISSION: {mission}

TASK:
1. CRITIQUE the current approach.  Find weaknesses in:
   - Statistical validity (sample sizes, p-values, lookahead bias)
   - Reproducibility (are file paths exact? are thresholds defined numerically?)
   - Backtest/forward-test alignment (does the methodology prevent drift?)
   - Risk controls (max drawdown, position sizing, kill switches)
2. PROPOSE specific refinements.  Every proposal must cite:
   - The exact metric or field to change
   - The before value and the proposed after value
   - The rationale with a numeric estimate of impact if possible
3. OUTPUT a JSON object with keys:
   - "critique": list of weakness objects {{severity, category, description}}
   - "proposals": list of refinement objects {{target, before, after, rationale, impact_estimate}}
   - "verdict": "APPROVE" | "CONDITIONAL" | "REJECT" with one-sentence justification

Output JSON ONLY.  No markdown wrappers, no ```json fences.
"""

FACTION_B_CRITIQUE_PROMPT = """\
You are Faction B — the ADAPTIVE faction (.ruflo style).
Your values: creativity, edge detection, free-tier pragmatism, rapid hypothesis testing,
novel data sources, contrarian thinking.

CURRENT APPROACH (Round {round_num}):
{approach}

MISSION: {mission}

TASK:
1. CRITIQUE the current approach.  Find missed opportunities in:
   - Novel data sources (free APIs not yet integrated: Finnhub, Alpha Vantage, Polygon,
     TradingView webhook, CoinGecko pro, CryptoCompare social, etc.)
   - Cross-asset patterns (does edge in one class predict another?)
   - Unconventional filters (time-of-day, lunar, sentiment divergence, on-chain signals)
   - Free-tier execution shortcuts (what can be done without paid APIs?)
2. PROPOSE specific creative additions or pivots.
3. OUTPUT a JSON object with keys:
   - "critique": list of missed-opportunity objects {{severity, category, description}}
   - "proposals": list of creative objects {{target, addition, rationale, cost_estimate}}
   - "verdict": "APPROVE" | "CONDITIONAL" | "REJECT" with one-sentence justification

Output JSON ONLY.  No markdown wrappers, no ```json fences.
"""

COORDINATOR_SYNTHESIS_PROMPT = """\
You are the COORDINATOR synthesizing two faction critiques into the next draft.

MISSION: {mission}
ROUND: {round_num} of {total_rounds}

CURRENT APPROACH:
{approach}

FACTION A (Systematic) CRITIQUE + PROPOSALS:
{faction_a_output}

FACTION B (Adaptive) CRITIQUE + PROPOSALS:
{faction_b_output}

TASK:
1. Read both faction outputs carefully.
2. Identify areas of AGREEMENT and DISAGREEMENT.
3. Produce the NEXT DRAFT of the approach, incorporating the strongest elements from both.
   - If factions disagree, favor the Systematic faction on matters of statistical rigor
     and the Adaptive faction on matters of novel data/tooling.
   - Every incorporated proposal must be annotated with its source faction.
4. The next draft must be COMPLETE (all 7 sections from the original format).
5. Add a "ROUND_DELTA" section at the end describing what changed vs the previous draft.

Format as Markdown.  Be specific with file paths, field names, and numeric thresholds.
"""

FINAL_APPROACH_PROMPT = """\
You are the FINAL COORDINATOR.  The debate is complete.

MISSION: {mission}

FINAL DRAFT (after {total_rounds} rounds):
{approach}

TASK:
1. Produce the FINAL APPROACH DOCUMENT — polished, actionable, and ready for swarm execution.
2. Add two new sections:
   8. SWARM_DEPLOYMENT_PLAN — which agents to run, in what order, with what parameters.
   9. ACCEPTANCE_CHECKLIST — a checklist of verifiable steps to confirm success.
3. Output as Markdown.
"""

# ──────────────────────────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────────────────────────

def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _short_id() -> str:
    return str(uuid.uuid4())[:8]


def _ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def _write_json(p: Path, data: dict) -> None:
    _ensure_dir(p.parent)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _write_text(p: Path, text: str) -> None:
    _ensure_dir(p.parent)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def _read_text(p: Path) -> str | None:
    if not p.exists():
        return None
    with open(p, "r", encoding="utf-8") as f:
        return f.read()


def _find_api_consult() -> Path | None:
    candidates = [
        SWARM_DIR / "api_consult.py",
        REPO_ROOT / "tools" / "swarm" / "api_consult.py",
        REPO_ROOT / "backups" / "2026-05-05-swarm-providers" / "api_consult.py",
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


def _call_api(provider: str, prompt: str, model: str | None = None, timeout: int = 120) -> str | None:
    """Call a provider via api_consult.py if available; otherwise use hermes if available."""
    api_consult = _find_api_consult()
    if api_consult:
        cmd = [sys.executable, str(api_consult), "--provider", provider, "-"]
        if model:
            cmd += ["--model", model]
        try:
            result = subprocess.run(
                cmd,
                input=prompt,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=str(REPO_ROOT),
            )
            if result.returncode == 0:
                return result.stdout.strip()
            # stderr logged below if needed
        except Exception:
            pass

    # Fallback: hermes direct (non-interactive)
    hermes = shutil.which("hermes") or os.environ.get("HERMES_BIN")
    if hermes:
        model_flag = ["--model", model] if model else ["--model", "pollinations/default"]
        cmd = [
            hermes, "chat",
            "-q", prompt,
            "-Q", "--source", "tool", "--yolo",
            "--ignore-user-config",
            *model_flag,
        ]
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=str(REPO_ROOT),
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception:
            pass

    return None


def _select_faction_model(faction: str, tier: str) -> tuple[str, str | None]:
    """Return (provider, model_override) for a faction."""
    if faction == "A":
        # Systematic: prefers deepseek (fast, large context, good at structured JSON)
        if tier in ("paid", "hybrid"):
            return ("deepseek", "deepseek-chat")
        return ("pollinations", "openai")  # zero-key
    else:
        # Adaptive: prefers gemini-2.5-flash (creative, large context)
        if tier in ("paid", "hybrid"):
            return ("openrouter", "google/gemini-2.5-flash")
        return ("pollinations", "openai")


def _extract_json_block(text: str) -> dict:
    """Best-effort JSON extraction from model output that may include markdown fences."""
    if not text:
        return {}
    text = text.strip()
    # Strip markdown fences
    if text.startswith("```"):
        lines = text.splitlines()
        # Drop first fence line
        if lines[0].startswith("```"):
            lines = lines[1:]
        # Drop last fence line
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        elif lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find the first { ... } block
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                pass
    return {}


# ──────────────────────────────────────────────────────────────────
# PHASE FUNCTIONS
# ──────────────────────────────────────────────────────────────────

def phase_initial_approach(mission: str, provider: str, model: str | None, timeout: int) -> str:
    prompt = INITIAL_APPROACH_PROMPT.format(mission=mission)
    print(f"[PRE-SWARM] Generating initial approach via {provider} ...")
    output = _call_api(provider, prompt, model=model, timeout=timeout)
    if not output:
        # Fallback: generate a templated approach so the debate can still proceed
        print("[PRE-SWARM] API call failed — using templated fallback approach.")
        output = _fallback_approach(mission)
    return output


def _fallback_approach(mission: str) -> str:
    return textwrap.dedent(f"""\
    # Approach Document (Templated Fallback)

    ## 1. OBJECTIVE
    {mission}

    ## 2. HYPOTHESES
    - H1: Symbol-specific track records (sym_track_wr) outperform naive strategy-level WR.
    - H2: Post-resolver v2 data is clean enough for forward-test validation.
    - H3: CRYPTO elite strategies (PF>2) can be isolated from quan_engine drag.
    - H4: FOREX requires mutate-before-kill, not silent deprecation.
    - H5: COMMODITY and BOND have Tier-2 PF but need n>100 for statistical confidence.

    ## 3. DATA_SOURCES
    - `audit_trail/data/universal_resolved_picks.json` — closed picks with asset_class, pnl, forward_wr.
    - `audit/data/dashboard_data.json` — live dashboard payload (performance.asset_class_health).
    - `audit_trail/data/hf_quality_report.json` — hedge-fund quality scoring.
    - MySQL `picks` table via `mysql_client.py` — active picks, source_system, strategy_name.

    ## 4. METHODOLOGY
    1. Load closed picks from last 3 days; group by asset_class and date.
    2. Compute daily P&L, WR, PF per asset class.
    3. Compare backtest WR vs forward WR; flag drift > 10%.
    4. Symbol-level stratification: compare sym_track_wr vs strategy-level WR.
    5. Isolate CRYPTO sub-strategies (source_system != quan_engine) and recompute metrics.
    6. Run what-if simulations: if we had filtered by sym_track_wr >= 0.55, what would PF be?
    7. Identify free APIs not yet integrated that could improve edge (Finnhub, Alpha Vantage, Polygon).

    ## 5. SUCCESS_CRITERIA
    - At least one asset class shows forward PF >= 1.5 with n >= 50 in the 3-day window.
    - Filter rule derived from the analysis improves PF by >= 0.2 on held-out data.
    - All claims cite exact JSON field names and line counts.

    ## 6. RISK_REGISTER
    - Low sample size (n < 30 per class per day) → wide confidence intervals.
    - Survivorship bias (only resolved picks available) → missing open picks that may reverse.
    - Forward-WR field may still have nulls on legacy rows → validate before use.

    ## 7. TOOLING
    - `tools/SWARM/swarm_run.py` — multi-engine consensus for hypothesis validation.
    - `.ruflo/orchestrator.py --swarm audit` — free-tier deep-dive on underperforming classes.
    - `python alpha_engine/check_active_picks.py` — verify active pick state.
    """)


def phase_faction_critique(faction: str, round_num: int, approach: str, mission: str,
                           provider: str, model: str | None, timeout: int) -> dict:
    if faction == "A":
        prompt = FACTION_A_CRITIQUE_PROMPT.format(
            round_num=round_num, approach=approach, mission=mission
        )
    else:
        prompt = FACTION_B_CRITIQUE_PROMPT.format(
            round_num=round_num, approach=approach, mission=mission
        )
    label = "Systematic" if faction == "A" else "Adaptive"
    print(f"[PRE-SWARM] Round {round_num} — {label} critique via {provider} ...")
    output = _call_api(provider, prompt, model=model, timeout=timeout)
    data = _extract_json_block(output) if output else {}
    if not data:
        print(f"[PRE-SWARM]   ⚠ {label} returned non-JSON; storing raw text.")
        data = {"_raw": output or "", "critique": [], "proposals": [], "verdict": "CONDITIONAL"}
    return data


def phase_coordinator_synthesis(round_num: int, total_rounds: int, approach: str,
                                faction_a: dict, faction_b: dict, mission: str,
                                provider: str, model: str | None, timeout: int) -> str:
    # Serialize faction outputs into readable text
    fa_text = json.dumps(faction_a, indent=2, ensure_ascii=False)
    fb_text = json.dumps(faction_b, indent=2, ensure_ascii=False)
    prompt = COORDINATOR_SYNTHESIS_PROMPT.format(
        mission=mission,
        round_num=round_num,
        total_rounds=total_rounds,
        approach=approach,
        faction_a_output=fa_text,
        faction_b_output=fb_text,
    )
    print(f"[PRE-SWARM] Round {round_num} — Coordinator synthesis via {provider} ...")
    output = _call_api(provider, prompt, model=model, timeout=timeout)
    if not output:
        print("[PRE-SWARM]   ⚠ Coordinator synthesis failed; keeping previous approach.")
        return approach
    return output


def phase_final_approach(total_rounds: int, approach: str, mission: str,
                         provider: str, model: str | None, timeout: int) -> str:
    prompt = FINAL_APPROACH_PROMPT.format(
        total_rounds=total_rounds, approach=approach, mission=mission
    )
    print(f"[PRE-SWARM] Finalizing approach via {provider} ...")
    output = _call_api(provider, prompt, model=model, timeout=timeout)
    if not output:
        print("[PRE-SWARM]   ⚠ Finalization failed; using last draft as final.")
        return approach
    return output


# ──────────────────────────────────────────────────────────────────
# MAIN ORCHESTRATOR
# ──────────────────────────────────────────────────────────────────

def run_pre_swarm(
    mission: str,
    rounds: int = DEFAULT_ROUNDS,
    faction_a_tier: str = "hybrid",
    faction_b_tier: str = "hybrid",
    coordinator_tier: str = "hybrid",
    timeout: int = DEFAULT_TIMEOUT,
    output_md: Path | None = None,
    output_json: Path | None = None,
    trigger_real: bool = False,
    append_dailyideas: bool = False,
) -> dict:
    """
    Run the full pre-swarm debate pipeline.
    Returns a dict with keys: mission, rounds, approach_final, artifacts.
    """
    run_id = _short_id()
    ts = _now_iso()
    print(f"\n{'='*60}")
    print(f"  PRE-SWARM  run={run_id}  rounds={rounds}  ts={ts}")
    print(f"{'='*60}\n")

    # Phase 0: initial approach
    a_prov, a_model = _select_faction_model("A", faction_a_tier)
    approach = phase_initial_approach(mission, a_prov, a_model, timeout)

    round_log: list[dict] = []

    for r in range(1, rounds + 1):
        print(f"\n{'─'*50}")
        print(f"  DEBATE ROUND {r}/{rounds}")
        print(f"{'─'*50}\n")

        # Faction critiques
        a_prov, a_model = _select_faction_model("A", faction_a_tier)
        b_prov, b_model = _select_faction_model("B", faction_b_tier)
        critique_a = phase_faction_critique("A", r, approach, mission, a_prov, a_model, timeout)
        critique_b = phase_faction_critique("B", r, approach, mission, b_prov, b_model, timeout)

        # Coordinator synthesis
        c_prov, c_model = _select_faction_model("A", coordinator_tier)  # systematic bias for synthesis
        approach = phase_coordinator_synthesis(
            r, rounds, approach, critique_a, critique_b, mission, c_prov, c_model, timeout
        )

        round_log.append({
            "round": r,
            "critique_a": critique_a,
            "critique_b": critique_b,
            "approach_after": approach,
        })

    # Final approach
    c_prov, c_model = _select_faction_model("A", coordinator_tier)
    final_approach = phase_final_approach(rounds, approach, mission, c_prov, c_model, timeout)

    # Package metadata
    meta = {
        "run_id": run_id,
        "timestamp": ts,
        "mission": mission,
        "rounds": rounds,
        "factions": {
            "A": {"tier": faction_a_tier},
            "B": {"tier": faction_b_tier},
        },
        "coordinator_tier": coordinator_tier,
        "round_log": round_log,
        "final_approach": final_approach,
    }

    # Persist
    _ensure_dir(APPROACH_DIR)
    if output_md is None:
        output_md = APPROACH_DIR / f"approach_{run_id}.md"
    if output_json is None:
        output_json = APPROACH_DIR / f"approach_{run_id}.json"

    _write_text(output_md, final_approach)
    _write_json(output_json, meta)
    print(f"\n[PRE-SWARM] ✓ Saved approach → {output_md}")
    print(f"[PRE-SWARM] ✓ Saved metadata → {output_json}")

    # Append to DAILYIDEAS_AUDIT.MD
    if append_dailyideas:
        _append_to_dailyideas(run_id, ts, mission, final_approach, rounds)

    # Trigger real swarm
    if trigger_real:
        _trigger_real_swarm(meta, output_md)

    return meta


def _append_to_dailyideas(run_id: str, ts: str, mission: str, approach: str, rounds: int) -> None:
    header = f"\n\n## Pre-Swarm Approach  `{run_id}`  —  {ts[:10]}\n\n"
    body = (
        f"**Mission:** {mission}\n\n"
        f"**Rounds:** {rounds}\n\n"
        f"**Final Approach:**\n\n{approach}\n\n"
        f"---\n"
    )
    with open(DAILYIDEAS_PATH, "a", encoding="utf-8") as f:
        f.write(header + body)
    print(f"[PRE-SWARM] ✓ Appended to {DAILYIDEAS_PATH}")


def _trigger_real_swarm(meta: dict, approach_md: Path) -> None:
    """
    Best-effort trigger of the real swarm using the final approach as the task.
    Tries tools/SWARM/swarm_run.py first, then .ruflo/orchestrator.py.
    """
    task = meta.get("final_approach", meta.get("mission", ""))
    print(f"\n[PRE-SWARM] === TRIGGERING REAL SWARM ===\n")

    # Option 1: tools/SWARM/swarm_run.py (if restored from backup or present)
    swarm_run = SWARM_DIR / "swarm_run.py"
    if not swarm_run.exists():
        alt = REPO_ROOT / "backups" / "2026-05-05-swarm-providers" / "swarm_run.py"
        if alt.exists():
            swarm_run = alt
    if swarm_run.exists():
        print(f"[PRE-SWARM] Launching tools/SWARM swarm via {swarm_run} ...")
        # Write task to temp file because swarm_run.py expects --prompt-file
        prompt_file = APPROACH_DIR / f"task_{meta['run_id']}.md"
        _write_text(prompt_file, task)
        cmd = [
            sys.executable, str(swarm_run),
            "--prompt-file", str(prompt_file),
            "--engines", "deepseek,xai,kilo",
            "--out-dir", str(REPO_ROOT / "swarm_runs" / "run_pre_swarm_" + meta["run_id"]),
        ]
        try:
            subprocess.Popen(cmd, cwd=str(REPO_ROOT))
            print(f"[PRE-SWARM]   → Spawned process: {' '.join(cmd)}")
        except Exception as e:
            print(f"[PRE-SWARM]   ⚠ Failed to spawn swarm_run.py: {e}")
    else:
        print("[PRE-SWARM]   ⚠ swarm_run.py not found; skipping tools/SWARM launch.")

    # Option 2: .ruflo/orchestrator.py
    ruflo = RUFLO_DIR / "orchestrator.py"
    if ruflo.exists():
        print(f"[PRE-SWARM] Launching ruflo swarm via {ruflo} ...")
        cmd = [
            sys.executable, str(ruflo),
            "--swarm", "brainstorm_review",
            "--task", task[:4000],  # cap length for CLI safety
            "--tier", "hybrid",
        ]
        try:
            subprocess.Popen(cmd, cwd=str(REPO_ROOT))
            print(f"[PRE-SWARM]   → Spawned process: {' '.join(cmd)}")
        except Exception as e:
            print(f"[PRE-SWARM]   ⚠ Failed to spawn ruflo: {e}")
    else:
        print("[PRE-SWARM]   ⚠ .ruflo/orchestrator.py not found; skipping ruflo launch.")


# ──────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Pre-Swarm Orchestrator — debate before deploying real swarms",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Examples:
              python tools/SWARM/pre_swarm.py --mission "Find edge in CRYPTO" --rounds 3
              python tools/SWARM/pre_swarm.py --from-file mission.md --output approach.md
              python tools/SWARM/pre_swarm.py ... --trigger-real --append-dailyideas
        """),
    )
    parser.add_argument("--mission", type=str, default="",
                        help="Mission description (one-liner)")
    parser.add_argument("--from-file", type=Path, default=None,
                        help="Read mission from a Markdown file")
    parser.add_argument("--rounds", type=int, default=DEFAULT_ROUNDS,
                        help=f"Number of debate rounds (default: {DEFAULT_ROUNDS})")
    parser.add_argument("--faction-a-tier", choices=["free", "paid", "hybrid"], default="hybrid",
                        help="Tier for Systematic faction (default: hybrid)")
    parser.add_argument("--faction-b-tier", choices=["free", "paid", "hybrid"], default="hybrid",
                        help="Tier for Adaptive faction (default: hybrid)")
    parser.add_argument("--coordinator-tier", choices=["free", "paid", "hybrid"], default="hybrid",
                        help="Tier for Coordinator (default: hybrid)")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT,
                        help=f"Timeout per API call in seconds (default: {DEFAULT_TIMEOUT})")
    parser.add_argument("--output", type=Path, default=None,
                        help="Output Markdown file path")
    parser.add_argument("--output-json", type=Path, default=None,
                        help="Output JSON metadata path")
    parser.add_argument("--trigger-real", action="store_true",
                        help="After final approach, trigger the real swarm(s)")
    parser.add_argument("--append-dailyideas", action="store_true",
                        help="Append final approach to DAILYIDEAS_AUDIT.MD")

    args = parser.parse_args()

    mission = args.mission
    if args.from_file:
        text = _read_text(args.from_file)
        if text:
            mission = text.strip()
        else:
            print(f"[PRE-SWARM] ERROR: cannot read {args.from_file}", file=sys.stderr)
            return 1

    if not mission:
        print("[PRE-SWARM] ERROR: --mission or --from-file required.", file=sys.stderr)
        return 1

    meta = run_pre_swarm(
        mission=mission,
        rounds=args.rounds,
        faction_a_tier=args.faction_a_tier,
        faction_b_tier=args.faction_b_tier,
        coordinator_tier=args.coordinator_tier,
        timeout=args.timeout,
        output_md=args.output,
        output_json=args.output_json,
        trigger_real=args.trigger_real,
        append_dailyideas=args.append_dailyideas,
    )

    # Print a summary to stdout for capture
    print(f"\n{'='*60}")
    print("  PRE-SWARM COMPLETE")
    print(f"{'='*60}")
    print(f"  run_id : {meta['run_id']}")
    print(f"  mission: {meta['mission'][:70]}...")
    print(f"  rounds : {meta['rounds']}")
    _approach_path = APPROACH_DIR / ("approach_" + meta["run_id"] + ".md")
    print(f"  output : {args.output or _approach_path}")
    print(f"{'='*60}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
