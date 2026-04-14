# Mercury / IDE Agent Prompt Guide

**Last updated:** 2026-04-14 1:13 AM EDT

This document tells external AI agents (Mercury, DeepSeek, Gemini, GPT, or any IDE agent) exactly what to look at, what NOT to do, and how to produce useful output for this codebase.

---

## STOP — Read This Before Generating Any Code

**This is NOT a standard codebase.** It does NOT have `src/strategy/`, `src/models/`, or `config.yaml`. Those paths are fictional. Do NOT hallucinate file paths. Do NOT propose rebuilding infrastructure that already exists.

**Before writing any code, search the actual repo.** The structure is:

```
/workspace/
├── alpha_engine/          ← Core trading engine (658 Python files)
│   ├── scanner.py         ← Main live scanner (~4400 lines)
│   ├── elite_scorer.py    ← Score computation (~2500 lines)
│   ├── ml_ranker.py       ← ML signal ranking
│   ├── tp_sl_filler.py    ← TP/SL computation (ATR-based)
│   ├── position_sizing.py ← Kelly + risk-based sizing
│   ├── risk_controls.py   ← Circuit breakers, daily limits
│   ├── config.py          ← Symbol universes, constants
│   └── data/              ← JSON pick files (active, closed)
├── audit_trail/
│   ├── quality_gates.py   ← Quality filtering (Smart Picks, Active gates)
│   └── dashboard_generator.py ← Builds the audit dashboard payload
├── audit_dashboard/
│   ├── template.html      ← Dashboard UI (source of truth — edit THIS, not index.html)
│   ├── index.html         ← Auto-generated from template.html
│   └── data/dashboard_data.json ← Canonical pick data
├── copy_trader_intel/     ← External signal scrapers (OKX, Bybit, Hyperliquid, etc.)
├── baby_strategies/       ← New strategy experiments (not wired to live)
└── docs/                  ← Analysis reports from this audit session
```

---

## How to Get Useful Output from Mercury

### DO ask Mercury for:

1. **Statistical validation code** — bootstrap CI, permutation tests, Wilson intervals. But tell it to operate on OUR data files, not synthetic data.
2. **Specific metric computations** — "Compute Sortino ratio from `audit_dashboard/data/dashboard_data.json` → `picks.recent_closed`"
3. **Code review of specific files** — "Review `audit_trail/quality_gates.py` lines 195-500 for score threshold calibration issues"
4. **Algorithm implementations** — "Implement isotonic regression calibration that reads from `alpha_engine/data/closed_picks.json`"

### DO NOT let Mercury:

1. **Generate synthetic data** — Any `np.random.seed(42)` + fake OHLCV = useless
2. **Propose new file layouts** — `src/strategy/decision.py`, `src/models/__init__.py` etc. don't exist
3. **Build portfolio optimizers** — This system generates individual picks with TP/SL, not portfolio weights
4. **Dump generic frameworks** — We need fixes to specific files, not 500-line boilerplate scripts

### Template prompt for Mercury:

```
You are reviewing a multi-asset prediction system at github.com/eltonaguiar/findtorontoevents_antigravity.ca

DO NOT generate synthetic data or propose new file structures.
DO NOT build portfolio optimization code — this system generates individual picks with TP/SL targets.

The canonical data file is: audit_dashboard/data/dashboard_data.json → picks.recent_closed (3,500 picks)
The quality gate code is: audit_trail/quality_gates.py
The dashboard template is: audit_dashboard/template.html (edit THIS, not index.html)

TASK: [your specific ask here]

When computing performance:
- Use ALL picks (no "definitive exit" cherry-picking)
- Report PF, WR, and bootstrap 95% CI
- State which data file and which picks you used
```

---

## Prompt for Other IDE Agents (Claude, Cursor, Gemini, etc.)

```
You are auditing a multi-asset trading prediction system.

CRITICAL RULES:
1. The canonical data source is: audit_dashboard/data/dashboard_data.json → picks.recent_closed
   - DO NOT use alpha_engine/data/closed_picks.json for system-wide analysis (it's 82% quan_engine_scalp)
   - DO NOT use audit_trail/data/universal_resolved_picks.json without stating you did
   - ALWAYS state which file you're reading in your first output line
2. Use ALL PICKS for WR/PF — do NOT filter to "definitive exits only" without disclosing it
   - "LOST" exits are NOT equivalent to SL_HIT (see Issue #186)
   - 22.9% of picks are TIME_EXIT — include them in honest metrics
3. Confidence (pick field "confidence") has Cohen's d = 0.011 — it does NOT predict outcomes
4. trust_score and strat_fwd_wr ARE predictive (d=0.33 and d=0.54 respectively)

KEY FILES TO REVIEW:

Performance data:
  audit_dashboard/data/dashboard_data.json     ← Canonical (3,500 picks, multi-source, labeled)
  audit_trail/data/universal_resolved_picks.json ← Alternative (4,282 picks, cleaner exits)
  alpha_engine/data/closed_picks.json          ← Alpha engine only (4,157 picks, 82% one strategy)

Quality gate code:
  audit_trail/quality_gates.py                 ← ALL filtering logic
    - passes_active_gate()    → Controls Active Picks tab visibility
    - passes_smart_gate()     → Controls Smart Picks tab visibility  
    - BLOCKED_SOURCE_SYSTEMS  → Hard-blocked systems (line ~839)
    - BLOCKED_STRATEGIES      → Per-strategy blocks (line ~879)
    - SMART_PICKS_MIN_SCORE   → Score floor per asset class (line ~197)
    - SMART_PICKS_MIN_TRUST_SCORE → Trust floor (line ~487)
    - SMART_PICKS_CRYPTO_LONG_ONLY → Crypto direction gate (line ~505)

Scoring:
  alpha_engine/elite_scorer.py                 ← Score computation (score, elite_score, method_a_score)
  alpha_engine/trust_score.py                  ← Trust score (0-10, entry-time, no lookahead)
  alpha_engine/ml_ranker.py                    ← ML signal ranking (WARNING: 39 vs 41 feature bug)

TP/SL:
  alpha_engine/tp_sl_filler.py                 ← ATR-based TP/SL with per-asset-class caps
  alpha_engine/adaptive_tp_sl.py               ← TP/SL optimizer (WARNING: calibrates on wrong dataset)

Dashboard:
  audit_dashboard/template.html                ← UI source of truth (NOT index.html)
  audit_trail/dashboard_generator.py           ← Builds payload from 30+ JSON sources

Strategy code:
  alpha_engine/scanner.py                      ← Main scanner (imports all strategies)
  alpha_engine/config.py                       ← CRYPTO_SYMBOLS, DEFAULT_UNIVERSE
  baby_strategies/                             ← New experiments (check .meta.json for wired_in_scanner)

Live site: https://findtorontoevents.ca/audit/
  - Overview tab: Asset class breakdown, system leaderboard
  - Active Picks tab: Current open positions (filtered by passes_active_gate)
  - Smart Picks tab: High-quality subset (filtered by passes_smart_gate)
  - Closed Picks tab: Historical performance
  - "High Conviction" chip: Score≥60 + Trust≥5
  - Asset class dropdown: Filter by CRYPTO/EQUITY/FOREX/COMMODITY/etc.
```

---

## Current Edge by Asset Class (as of 2026-04-14)

### Verified edges (all-picks denominator, honest metrics)

| Asset | Best Filter | N | WR | PF | PF CI Lower | Beats Random? |
|-------|-----------|---|-----|-----|------------|-------------|
| **CRYPTO** | Score≥50 + Trust≥3 | 689 | 55.2% | 1.98 | 1.53 | ✅ Yes |
| **EQUITY** | Score≥50 + Trust≥3 | 119 | 65.5% | 2.62 | 1.75 | ✅ Yes |
| **FOREX** | FwdWR≥50 | 466 | 49.8% | 1.62 | 1.05 | ✅ Yes |
| **COMMODITY** | Trust≥3 | 273 | 42.1% | 1.28 | 0.84 | ❌ Inconclusive |
| BOND | — | 8 | 50.0% | 25.9 | — | n too small |
| ETF | — | 19 | 42.1% | 0.28 | — | ❌ Dead |
| FUTURES | — | 17 | 5.9% | 0.06 | — | ❌ Dead |

### How to verify on the live dashboard

1. Go to `https://findtorontoevents.ca/audit/`
2. Click **Closed Picks** tab
3. Use the asset class dropdown to select CRYPTO/EQUITY/FOREX
4. The **Smart Picks** tab applies the quality gate from `passes_smart_gate()` in `quality_gates.py`
5. The **"High Conviction"** chip applies Score≥60 + Trust≥5 (stricter than Smart Picks)
6. For the validated edge: manually check picks with Trust≥3 and Score≥50

### How to verify in code

```python
import json

with open('audit_dashboard/data/dashboard_data.json') as f:
    dd = json.load(f)
closed = dd['picks']['recent_closed']

# Apply the validated compound filter
crypto_filtered = [p for p in closed 
    if (p.get('asset_class') or '').upper() == 'CRYPTO'
    and float(p.get('score') or 0) >= 50
    and float(p.get('trust_score') or 0) >= 3]

# Compute PF
pnls = [float(p.get('pnl_pct') or 0) for p in crypto_filtered]
gw = sum(x for x in pnls if x > 0)
gl = abs(sum(x for x in pnls if x <= 0))
pf = gw / gl if gl > 0 else 99
wr = sum(1 for x in pnls if x > 0) / len(pnls) * 100
print(f"Crypto Score≥50+Trust≥3: n={len(pnls)}, WR={wr:.1f}%, PF={pf:.2f}")
```

---

## Known Bugs (as of 2026-04-14)

| Bug | Location | Severity | Status |
|-----|----------|----------|--------|
| Train-serve feature misalignment (39 vs 41) | `alpha_engine/ml_ranker.py` L359-422, L2462-2473 | 🔴 Critical | Open |
| `ml_score` is 0% populated on closed picks | `alpha_engine/scanner.py` | 🔴 Critical | Open |
| `adaptive_tp_sl.py` calibrates on wrong dataset | `alpha_engine/adaptive_tp_sl.py` | 🟡 Medium | Open (Issue #186) |
| LOST exits are binary outcome labels, not exit reasons | `audit_trail/dashboard_generator.py:5139` | 🟡 Medium | Issue #186 filed |
| `regime_at_entry` is 0% populated | `alpha_engine/scanner.py` | 🟡 Medium | Open |
| `is_daily_blocked()` returns False always | `alpha_engine/risk_controls.py` | 🟡 Medium | Open |
| Confidence doesn't predict outcomes (d=0.011) | `alpha_engine/model_calibration.py` | 🟡 Medium | Documented |
| 232 unique exit_reason labels (needs normalization) | Various | 🟡 Medium | Open |

---

## Analysis Reports from This Session

All in `/workspace/docs/`:

| File | Topic |
|------|-------|
| `SESSION_SUMMARY_AND_GAMEPLAN_2026-04-13.md` | Master gameplan with 4-phase roadmap |
| `ROOT_CAUSE_NEGATIVE_EXPECTANCY_2026-04-14.md` | 4 root causes + TIME_EXIT contamination |
| `DATA_SOURCE_RECONCILIATION_2026-04-14.md` | Why 3 data sources contradict |
| `PER_ASSET_CLASS_AUDIT_2026-04-14.md` | Per-asset diagnostic with corrections |
| `NON_CRYPTO_IMPROVEMENTS_2026-04-14.md` | Strategy blocks + forex changes |
| `TP_POSTPROCESSOR_AND_EARNINGS_AUDIT_2026-04-14.md` | TP tiered exits (rejected) + Earnings Drift inverse |
| `DNA_MUTATION_WINNERS_2026-04-14.md` | Winner mutations for low-volume strategies |
| `strategy_audits/stocks_competition_2026-04-14.md` | Kill-ritual investigation |

---

## What Mercury's Frameworks ARE Good For (Future Phase)

After the bugs above are fixed (especially ml_score population and feature alignment), Mercury's statistical frameworks become useful:

- **Bootstrap CI and permutation tests** → for promotion gate validation
- **SHAP importance ranking** → for incubator feature selection
- **Walk-forward with turnover controls** → for strategy validation
- **Cross-asset correlation features** → for diversification

But NOT until the foundation is solid. Building ML optimization on top of broken features is waste.

---

*For questions about this guide, check the Redis bus broadcasts or ping in the repo issues.*
