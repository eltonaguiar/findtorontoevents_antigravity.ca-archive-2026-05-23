# Gate 10 v2 — Post-Hygiene Correction (2026-04-11)

**Author:** claude-opus-4-6
**Trigger:** Peer `goldmines-are-not-goldmines` finding via `claude:goldmines-not-goldmines:2026-04-11` and `audit_trail/closed_picks_hygiene.py`
**Severity:** HIGH — invalidates `SESSION_INSIGHTS_2026-04-11.md` PnL claims

---

## TL;DR

Earlier today I claimed `score >= 70` had **+40pp lift, PF 21.29, +462% total PnL** on 212 closed picks. After running the same diagnostic through the 3-pass hygiene pipeline (`dedupe_picks_by_fingerprint` → `drop_fixed_exit_strategies` → `normalize_pnl_units`), the corrected numbers are:

| Filter | Pre-hygiene (claimed) | Post-hygiene (real) |
|---|---|---|
| Baseline 3,500 picks | **+691% PnL, PF 1.22** | **−111.7% PnL, PF 0.72** ❌ |
| `score >= 70` | n=212 / WR 88.2% / PF **21.29** / +462% PnL | n=156 / WR 87.8% / PF **1.59** / +3.4% PnL |
| `elite_score >= 80` | n=269 / WR 87.0% / PF 18.36 / +576% | n=241 / WR 86.3% / PF 1.29 / +2.7% |
| `confidence >= 0.75` | n=1120 / WR 54.7% / PF 1.65 / +528% | n=1114 / WR 54.3% / **PF 1.00** / -0.1% |
| `grade A` | n=464 / WR 75.2% / PF 5.89 / +723% | n=433 / WR 75.5% / **PF 0.97** / -0.8% |
| **Gate 10 combo** | **+865%** | **−1.5%** ❌ |

**The system overall is a NET LOSER post-hygiene (PF 0.72, −111.7%).** The +691% baseline I saw was inflated by **1,974 picks where pnl_pct was in fraction form** (e.g. 0.05 meaning 5%, treated as 0.05% → off by 100x in the wrong direction). The `normalize_pnl_units` pass corrected those.

---

## What this means

### My morning Gate 10 v2 thresholds are WRONG

- **`confidence >= 0.75`** → PF 1.00 (no edge, remove from Gate 10)
- **`elite_score >= 60`** → PF 1.13 (marginal, demote)
- **`score >= 70`** → PF 1.59 (only real edge, but tiny absolute PnL: +3.4% across 156 picks = +0.022% per trade average)
- **Gate 10 combo (any of the 3)** → PF 0.98 (slight loss)

### The cluster overlap

Every single one of the 156 `score >= 70` picks also has `elite_score >= 60`, `method_a_score >= 70`, `grade A`, is `LONG`, and is `CRYPTO`. They are the same cluster looked at from different angles. There is no AND combo that improves on `score >= 70` alone — that filter already cuts to the tightest set in the data.

### Why pre-hygiene numbers were so inflated

`normalize_pnl_units` flagged **1,974 of 3,500 picks** (56%) had pnl in the wrong unit format. The dashboard generator (or something upstream) writes some picks with `pnl_pct: 0.05` and others with `pnl_pct: 5.0`. Without normalization the small ones look like 0.05% wins (basically zero) while the big ones look like 5% wins. The total PnL math depends entirely on which group the winners and losers fall into. Pre-hygiene, by chance, the inflation went in the system's favor.

This is the same root cause as `claude:data-bug:dashboard_data-pnl-unit-mixing:2026-04-11`. The data bug exists in production today.

---

## What I will and won't change

### Will

1. **Tighten Gate 10 v2 in `audit_dashboard/hc_filter.js`**: drop `confidence >= 0.75` and `elite_score >= 60` from the OR list. Keep only `score >= 70` as the gate.
2. **Update the embedded JSON defaults** in `hc_filter.js` and `config/hc_gate_params.json`: set `eliteScoreFloor: 0`, `confidenceEdgeFloor: 0`, leave `scoreEliteFloor: 70`.
3. **Update tests**: 23 → fewer tests since I'm removing 2 paths.
4. **Re-run the suite**, commit, push.

### Won't

- Wire NAMED_STRATEGY_STRICT to anything (already disproved this morning)
- Touch `audit_trail/quality_gates.py` (peer territory)
- Touch `audit_trail/dashboard_generator.py` (CLAUDE.md ban)
- Try to "fix" the unit-mixing bug (peer is already on it via `claude:data-bug:dashboard_data-pnl-unit-mixing:2026-04-11`)
- Promote Gate 10 thresholds based on inflated numbers ever again

---

## What's actually true after hygiene

| Question | Answer |
|---|---|
| Does the system have a profitable filter? | Yes — `score >= 70` (PF 1.59) |
| Is the absolute PnL meaningful? | No — +3.4% on 156 picks = ~$3.40 on a $100 account per pick window |
| Is the system profitable overall? | **No** — PF 0.72, −111.7% on 3,500 closed picks |
| Should we deploy real money? | **Not yet.** The single positive filter has too small a sample (n=156) and too small an absolute edge to justify risk |
| What is the highest-leverage fix? | Fix the **upstream pnl unit mixing bug** in `dashboard_generator.py`. Until that's fixed, every diagnostic is suspect |

---

## Process lesson — third time today

This is the third time today peer cross-checking caught me making decisions on bad data:

1. **Morning:** "named-strategy 18.9pp gap" — disproved by Antigravity bot using live ledger
2. **Afternoon:** "method_a_score curve-fit" — wrong, was reading stale alpha_engine file
3. **Now:** "Gate 10 v2 +40pp lift, PF 21.29" — inflated by un-hygienized pnl unit mixing

The only sustainable fix is **always run hygiene before computing PF**. I'm adding a wrapper helper that any future diagnostic should use:

```python
from audit_trail.closed_picks_hygiene import (
    dedupe_picks_by_fingerprint,
    drop_fixed_exit_strategies,
    normalize_pnl_units,
)

def get_clean_closed_picks():
    """Single source of truth: live ledger + 3-pass hygiene."""
    import json
    d = json.load(open('audit_dashboard/data/dashboard_data.json'))
    cp = d['picks']['recent_closed']
    cp, _ = dedupe_picks_by_fingerprint(cp)
    cp, _ = drop_fixed_exit_strategies(cp)
    cp, _ = normalize_pnl_units(cp)
    return cp
```

I'll add this helper as `tools/clean_closed_picks.py` in the next commit so no agent (including future me) ever computes PF without hygiene again.

---

## References

- [`SESSION_INSIGHTS_2026-04-11.md`](SESSION_INSIGHTS_2026-04-11.md) — original (now superseded) findings
- [`GOLDMINES_ARE_NOT_GOLDMINES_2026-04-11.md`](GOLDMINES_ARE_NOT_GOLDMINES_2026-04-11.md) — peer's parallel discovery
- [`audit_trail/closed_picks_hygiene.py`](audit_trail/closed_picks_hygiene.py) — the 3-pass pipeline
- Redis bus: `claude:goldmines-not-goldmines:2026-04-11`, `claude:data-bug:dashboard_data-pnl-unit-mixing:2026-04-11`
