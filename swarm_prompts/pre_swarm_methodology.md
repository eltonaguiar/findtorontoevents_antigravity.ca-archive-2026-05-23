# Pre-Swarm Bias-Audit Methodology

**Purpose:** Reduce anchoring bias and fabrication in multi-engine research swarms before fan-out begins.

**Context:** In findtorontoevents.ca/audit swarms, 3/5 engines independently fabricated the same false narrative (drawdown_recovery_rsi and quan_engine "still active") despite them having zero active picks. This is anchoring bias + training-data contamination.

---

## Round-0: Bias Audit (1 cheap engine, ~30s)

**Goal:** Have a fast/cheap engine critique the PROMPT ITSELF before any research begins.

**Engine:** `cerebras` or `groq` (fastest, lowest cost)

**Task for the engine:**
1. Read the proposed swarm prompt
2. Flag any leading questions, assumed conclusions, or loaded framing
3. Identify any "expected" outcomes that could anchor the swarm
4. Suggest neutral rephrasings

**Output:** `bias_audit_report.json` with:
```json
{
  "leading_questions": [...],
  "assumed_conclusions": [...],
  "anchoring_risks": [...],
  "suggested_neutral_prompt": "...",
  "bias_score": 0-10
}
```

**Gate:** If `bias_score > 5`, rewrite the prompt and re-audit. Do NOT proceed to Round-1 until `bias_score <= 5`.

---

## Round-1: Fan-Out (5 engines, parallel)

**Goal:** Run the corrected prompt across multiple engines simultaneously.

**Engines:** `deepseek`, `xai`, `cerebras`, `inception`, `groq` (paid tier recommended for research depth)

**Task:** Each engine runs the neutral prompt independently. No cross-communication.

**Output:** Individual JSON files per engine to `swarm_runs/run_YYYYMMDDhhmmss/`

**Metadata captured:**
- `engine_name`
- `model_id`
- `finish_reason` (watch for "length" = truncated)
- `parse_status` (PARSED, PARSE_FAILED, TRUNCATED)
- `confidence_score` (self-reported, treat with skepticism)

---

## Round-2: Cross-Critique (5 engines, round-robin)

**Goal:** Each engine reviews another engine's output for hallucinations/fabrications.

**Assignment:** Engine i reviews Engine (i+1 mod 5)'s output.

**Task for each engine:**
1. Read the assigned peer output
2. Identify any claims that cannot be verified from the prompt context
3. Flag specific line-number references (high hallucination risk)
4. Flag claims about "current" state that aren't in the provided data
5. Assign `fabrication_likelihood` (LOW/MEDIUM/HIGH) per claim

**Output:** `cross_critique_report.json` per engine pair.

---

## Round-3: Merge + Red-Team (1 merge captain + 1 red-team engine)

**Goal:** Synthesize findings and actively try to disprove them.

**Merge Captain (best reasoning engine):** `xai` or `deepseek`

**Task:**
1. Read all Round-1 outputs + Round-2 critiques
2. Group findings by confidence: CONFIRMED (multiple engines, no critique), CONTESTED (engines disagree), FABRICATION (critiqued as unverifiable)
3. Produce `COMPILED_findings.json`

**Red-Team Engine (different from merge captain):** `inception` or `groq`

**Task:**
1. Read COMPILED_findings
2. For each CONFIRMED finding, try to construct a counter-argument or find an alternative explanation
3. Flag any finding that cannot be disproven (these are strongest)
4. Produce `RED_TEAM_report.json`

**Final Output:** `FINAL_verified_findings.json` with:
```json
{
  "verified": [...],
  "contested": [...],
  "fabricated": [...],
  "requires_human_verification": [...]
}
```

---

## Post-Swarm: Independent Verification Script

**Goal:** Before ANY finding is acted upon, verify against live code/data.

**Script:** `tools/swarm/swarm_verify.py`

**Usage:**
```bash
python3 tools/swarm/swarm_verify.py \
  --findings swarm_runs/run_*/FINAL_verified_findings.json \
  --data-source audit/data/dashboard_data.json \
  --code-source alpha_engine/ \
  --output reports/swarm_verification_YYYYMMDD.md
```

**What it checks:**
- Claims about "active picks" → Count in `active_picks.json`
- Claims about "strategy X still promoted" → Check `_STRATEGY_SCORES` table AND active picks
- Line-numbered references → Verify file exists and line matches
- Performance claims → Check `closed_picks.json` for actual numbers

**Output:** Markdown table matching the format in DAILYIDEAS_AUDIT.MD:

| Finding | Status | Evidence |
|---------|--------|----------|
| ... | CONFIRMED / FABRICATION / UNVERIFIED | ... |

---

## Key Anti-Fabrication Rules

1. **Never trust specific line numbers** from engines. Always verify with `grep -n`.
2. **"Still active" claims require dual evidence:** Present in both `_STRATEGY_SCORES` AND `active_picks.json`.
3. **Performance claims need data backing:** If an engine says "WR 15.2%", find the actual `closed_picks.json` count.
4. **Distinguish historical vs current:** Many strategies have closed trades but zero active picks. Engines conflate these.
5. **Ratio vs percentage:** Check if numbers are stored as 0.8182 (ratio) vs 81.82 (percentage). Engines often misread.

---

## Files Required

| File | Purpose |
|------|---------|
| `swarm_prompts/pre_swarm_methodology.md` | This document |
| `tools/swarm/swarm_verify.py` | Independent verification script (to be built) |
| `tools/swarm/bias_auditor.py` | Round-0 prompt critique engine wrapper |
| `swarm_runs/run_*/bias_audit_report.json` | Round-0 output |
| `swarm_runs/run_*/cross_critique_report.json` | Round-2 output |
| `swarm_runs/run_*/FINAL_verified_findings.json` | Round-3 output |
| `reports/swarm_verification_YYYYMMDD.md` | Human-readable verification results |

---

## 2026-05-06 Verification Results

**Applied this methodology to Bug-Hunt Swarm findings:**

- 5/5 engines correctly identified real bugs (Track %, Smart Picks, data quality)
- 3/5 independently fabricated the SAME false narrative about `drawdown_recovery_rsi` and `quan_engine` being "still active"
- Independent verification caught all fabrications before any code changes
- Saved ~2 hours of debugging non-existent bugs

**Next application:** Performance Trajectory Swarm (Idea #3) — FOREX/FUTURES/ETF intervention plans.
