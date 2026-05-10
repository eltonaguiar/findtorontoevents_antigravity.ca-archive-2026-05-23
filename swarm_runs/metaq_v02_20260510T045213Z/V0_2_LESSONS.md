# v0.2 First-Run Lessons

**Run:** `swarm_runs/metaq_v02_20260510T045213Z/`
**Seed:** GitHub libraries prioritization for /audit production-readiness
**Outcome:** Terminated at round 2 by drift gate (correctly — engines were drifting + fabricating)

## Safeguards that fired (success)

| Fix | Triggered | Evidence |
|---|---|---|
| #4 Drift detector | YES x4 | Meta-1: 0.15/0.09 overlap; Meta-2: 0.11/0.11/0.12 |
| #7 Early termination | YES | Aborted after 2 consecutive drift; saved 3 rounds |
| #8 JSON schema validation | YES | Cerebras meta-1 rejected (1244 chars > 800 max) |
| #11 Ground-truth check | YES x6 | Round 1: 4 fake paths; Round 2: 2 fake paths |
| #1 Pre-flight key check | passed | 5 engines all keys present |

## v0.2.1 fixes needed (caught BY USAGE)

### 1. Ground-truth path normalizer (HIGH)

Engines cite paths like:
- `findtorontoevents.ca/audit/audit_dashboard/data/dashboard_data.json`

These are valid REPO paths with URL prefix. Strip `findtorontoevents.ca/audit/` before existence check.

```python
def normalize_path(p):
    p = p.strip()
    # Strip URL prefix
    p = re.sub(r'^https?://[^/]+/', '', p)
    p = re.sub(r'^findtorontoevents\.ca/audit/?', '', p)
    # Strip parenthetical descriptions
    p = re.sub(r'\s*\([^)]*\)\s*$', '', p)
    return p
```

### 2. Drift detector false-positive (HIGH)

Lexical Jaccard overlap is too coarse. Seed had many lib names (vectorbt, riskfolio, pandas-ta, freqtrade, finrl, quantstats, pyportfolioopt). Engine answers focus on repo paths + tactical recommendations. Token sets don't overlap much even when topic is identical.

Better: use a topic-tag set instead. Define seed-domain tags:
```python
SEED_DOMAIN_TAGS = {
    "library_names": {"vectorbt", "riskfolio", "pandas-ta", "freqtrade", "finrl", "quantstats", "pyportfolioopt"},
    "asset_classes": {"crypto", "equity", "commodity", "etf", "forex", "bond"},
    "kpi_metrics": {"pf", "wr", "mdd", "sharpe", "calmar", "decay", "tier"},
    "production_concepts": {"production", "real money", "real-money", "real_money"},
}

def topic_alignment(question_text, seed_tags):
    q = normalize_text(question_text)
    hits_per_category = {cat: len(q & tags) for cat, tags in seed_tags.items()}
    return sum(1 for h in hits_per_category.values() if h > 0) / len(seed_tags)
```

Threshold: ≥2 of 4 categories matched = on-topic.

### 3. Schema char limit too strict (LOW)

Bump `next_round_question` max from 800 to 2000. Cerebras was producing legitimate detailed questions.

### 4. Add fabrication retry loop (MED)

Currently a fabricated round just gets logged + continues. Better: when ground-truth fires, re-run that round once with explicit warning prepended:
```
WARNING: prior attempt cited fake file paths: [list]. Use ONLY paths confirmed by:
  ls audit_dashboard/data/dashboard_data.json
  ls audit_trail/dashboard_generator.py
  etc.
```

If retry also fails, mark round as POISONED + skip in chain.

## Cost

- 2 rounds × 1 engine × ~$0.005 = $0.01
- 2 meta-rounds × 3 engines × ~$0.005 = $0.03
- Total: ~$0.04 (vs v0.1 $0.07 because we terminated early)

## Final verdict

v0.2 is a **strict improvement** over v0.1:
- v0.1: ran all 10 rounds, drifted catastrophically by round 9, no detection, no termination
- v0.2: ran 2 rounds, detected drift + fabrication immediately, terminated, saved compute

But v0.2.1 fixes (path normalizer + topic-tag drift detector) needed before it can complete a real chain end-to-end. Currently terminating TOO eagerly because drift detector is too coarse.

## Next steps

1. Apply v0.2.1 fixes (path normalizer + topic-tag drift detector)
2. Re-run on same seed
3. If chain completes 5 rounds with actionable answer, ship to `.claude/skills/swarm-meta-questioning/SKILL.md`
