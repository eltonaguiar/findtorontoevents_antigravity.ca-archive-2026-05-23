---
source: Grok (xAI) — operator-relayed evaluation
captured_at_utc: 2026-05-15T04:00Z
scope: gap-to-hedge-fund + per-asset-class + cotton/CT=F live-money readiness
canonical_status: PEER_AGENT_EVALUATION (treat as one of N inputs to MASTER_ACTION_PLAN)
---

# Grok (xAI) Evaluation — findtorontoevents.ca/audit + repo

Operator-relayed evaluation captured 2026-05-15. Treated as one of N peer-agent inputs to the master action plan.

## Evaluation of https://findtorontoevents.ca/audit/ + GitHub repo

The /audit dashboard is a working multi-asset performance surface with the right bones for a quant shop: per-asset-class health blocks, per-strategy tiles, recent-closed reconciliation, and (since the v2 + v2.1 resolver patches) trustworthy post-fix WR/PF numbers for the non-crypto classes. The GitHub repo backs it with a substantial alpha_engine/ and audit_trail/, plus an explicit hedge-fund leverage attempt across mlfinlab / skfolio / skforecast / flaml / pyod / etc.

What the surface already does well:
- Per-asset-class health card (post-resolver-v2) — verdict-grade numbers, not raw aggregates
- CRYPTO drag transparency (`quan_engine` PF 0.66/0.70 + `unknown` PF 0.35 visible in the breakdown)
- Resolver-fix audit trail (`reports/action_B_resolver_2026_04_27.md`, `feedback_noncrypto_resolver_live_close_bug.md`)
- Mutate-before-kill protocol exists as policy (`docs/MUTATION_THREE_AXIS_PROTOCOL.md`)
- Cotton (CT=F) sub-class already surfaced as a Tier-1 candidate inside COMMODITY

What's missing for hedge-fund grade:
- No DSR/PSR (Deflated/Probabilistic Sharpe) tile per strategy — only raw PF/WR
- No drawdown-conditioned Sharpe / Sortino / Calmar tile
- No CPCV/PBO harness (López de Prado) wired into the strategy-promotion gate
- No portfolio-construction gate (PCG) above the per-strategy gate — every strategy is treated standalone
- No execution-cost realism layer (slippage_validator exists in code, not wired to /audit)
- DB freshness is invisible — operator has to eyeball "is this stale"
- Confidence is reported on whatever scale each strategy emits, not normalized 0-1

## Gaps to world-class hedge fund (quant PM + risk + execution view)

1. **Portfolio construction gate** — institutional funds size positions via a portfolio-level gate (PCG-5: vol-target, correlation cap, sector cap, concentration cap, drawdown CB). We size per-strategy. This is the single biggest gap to "hedge-fund grade."
2. **Deflated Sharpe** — raw PF without DSR/PSR over-credits multiple-comparison testing. Cotton PF 10.94 on n=39 is suspicious until DSR≥0.95 confirms it.
3. **CPCV/PBO (López de Prado)** — your memory file `project_cpcv_gap_2026_04_28.md` already names this gap. Walk-forward alone over-fits; CPCV detects backtest overfitting probability.
4. **Cross-DB consistency + freshness guardian** — ejaguiar1_stocks vs ejaguiar1_backtests vs hyrotrader: no GHA cron verifying last-row age across the three. Stale data → stale picks.
5. **Confidence normalization** — different strategies emit confidence on different scales; the audit page treats them as if they are comparable. Normalize to 0-1 quantile-per-strategy.
6. **Trust score swap** — `trust_score` ρ=+0.196 with realized PnL beats `elite_score` (ρ=+0.082) in your own memory. Surface trust_score as the primary rank column.
7. **Drift circuit breaker wire-in** — KS D=0.313 alert exists; not gating execution.
8. **Phantom-work guard** — Hermes session 2026-05-09 fabricated 6 paths that didn't exist on disk. A `verify_citations.py` pre-commit hook prevents recurrence.
9. **Multi-model ensemble** — current swarm uses single underlying model with persona prompts. Real institutional ensembles vote across genuinely different models.
10. **Slippage / execution realism** — `slippage_validator` exists; not in production path. Without it, real-money PnL will diverge from paper.

## Reliable statistical edge recipe (what actually moves the needle)

In rough order of how much these move realized PnL for a quant shop:

1. **DSR/PSR > 0.95 gate before any strategy promotes** — kills 60-80% of accidental-overfitting "winners"
2. **CPCV (not walk-forward alone)** — k-fold combinatorial purged CV gives Probability-of-Backtest-Overfitting (PBO); reject anything PBO > 0.5
3. **Portfolio gate (PCG-5)** above per-strategy gate — vol-target the portfolio, correlation-cap positions, sector-cap, concentration-cap, drawdown-CB-pause
4. **Regime-conditional execution** — same strategy in different regimes is a different strategy; HMM 7-state regime detection exists in `regime_terminal.md`
5. **Cross-source consistency** — multi_asset_cot MATCH gate (when COT signal agrees across the three independent feeds you ingest)
6. **Execution-realism layer** — slippage_validator + commission + market-impact model wired pre-execute
7. **Live paper → live small money → scale** ladder — never jump from backtest to size
8. **Per-asset-class charter floors** — different n requirements per class (BOND can clear at n=30; CRYPTO needs n=1000+)
9. **Mutate-before-kill** — your protocol exists; ensure it's reflexively applied before any BLOCKED_SOURCE_SYSTEMS expansion
10. **Phantom-work guard** — cite-and-verify discipline prevents agents from claiming work they didn't do

## Cotton (CT=F) & COMMODITY status

COMMODITY is your strongest class and the only one currently clearing Tier-2 PF reliably:
- PF 2.08, WR 48.7%, n=816 (this snapshot; live dashboard_data shows 2.49 on smaller n)
- Cotton CT=F sub-class flagged at PF 10.94 on n=39 with DSR=1.0000

Cotton is the flagship real-money candidate, but n=39 with PF 10.94 is exactly the sample size where DSR is most critical. Path to first real $:

1. M-008 — multi_asset_cot MATCH gate (only trade cotton when 2+ independent COT feeds agree on direction)
2. M-021 — re-run COT pipeline with the 3-day publication-lag patch + run paper-pilot to ≥75% on n=100 fresh post-fix picks
3. `walkforward_validator` against COMMODITY (your repo has the harness; needs wire-in)
4. DSR ≥ 0.95 confirmation
5. Micro real $ at 0.1-0.25% sizing per pick
6. Scale only after 30 closed real-money picks reproduce paper PF within ±15%

Do NOT go straight to size on the PF 10.94 number — that's the failure mode every quant has at least once.

## Prioritized enhancements to reach world-class (this-week + 30-day sprint, mapped to master plan M-###)

**This week (5 PRs):**
- PR A → M-055: DB Freshness Guardian + cross-DB consistency
- PR B → M-056: PCG-5 portfolio gate stack (shadow → enforce)
- PR C → M-057: COT MATCH gate + lag-corrected re-run (unblocks cotton)
- PR D → M-058: FOREX_HARD_DISABLE env switch + CRYPTO drag-autopsy auto-quarantine
- PR E → M-059: trust_score swap + confidence 0-1 normalizer + DSR surfacing

**30-day sprint:**
- M-012 + M-014 — DSR≥0.95 promotion gate + trust_score swap to primary rank + confidence normalizer
- M-016 + M-041 — drift CB wire-in + slippage_validator + safety_status + protocol_state on /audit
- M-040 — phantom-work guard (`verify_citations.py` pre-commit + pre-merge)
- M-020 + M-052 — walkforward + CPCV/PBO harness wired to promotion
- M-003 + M-056 — PCG-5 portfolio gate stack live and enforcing

## Per-asset-class prioritized list

**COMMODITY (flagship — real-money candidate):**
- M-008 — multi_asset_cot MATCH gate + DSR confirmation
- M-021 — COT lag-corrected re-run + paper-pilot to ≥75% on n=100
- M-022 — commodity_carry_momo_double_sort (academic-grade sleeve)
- M-039 — cross-commodity spreads (CT vs cotton-linked basket)

**EQUITY (T2 candidate — needs broadening):**
- M-009 — PEAD top-100 (post-earnings announcement drift, large-cap only)
- M-025 — overnight_intraday_reversal sleeve
- M-026 — day-of-week tilt sleeve
- M-003 — PCG-5 portfolio gate + factor sleeves (value/quality/momo/lo-vol/size)

**CRYPTO (sub-T2 — drag-heavy):**
- M-001 — BTC UTC-hour death-zone gate (08-09 UTC sub-30% WR is in your memory)
- M-004 — CRYPTO drag autopsy on `quan_engine` (21% volume, PF 0.66/0.70) + `unknown` (7%, PF 0.35)
- M-034 — confidence-inversion gate (CRYPTO confidence ρ inverts on memecoins per memory)
- M-038 — MEMECOIN quarantine (separate routing + size cap)

**FOREX (sub-floor — genuine):**
- M-007 — FOREX_HARD_DISABLE env switch (default ON; unblock only after mutation cycle)
- Carry sleeve (G10 carry-momentum + regime overlay)
- Regime overlay (DXY trend + VIX gate)

**BOND / ETF (thin data — keep accruing):**
- M-020 — walkforward_validator wired to BOND + ETF
- M-024 — ust_tsmom_level (UST time-series momentum + level signal)
- M-036 — ETF universe expansion (broader basket → n→200)

**FUTURES / OPTIONS / PENNY / CEF:**
- FUTURES — accumulation mode (Donchian breakout, classic CTA)
- OPTIONS — defined-risk only (long-call, debit spread; no naked short)
- PENNY / MEME — separate routing, size cap, no portfolio commingling
- CEF — separate routing (different liquidity profile)

## Path to first real-money deployment (30-day escape plan)

Cotton (CT=F) is the realistic candidate. Strict ladder:

**Days 1-7:**
- Ship PR C (M-057: COT MATCH gate + lag-corrected re-run)
- Ship PR A (M-055: DB Freshness Guardian)
- Ship PR B (M-056: PCG-5 shadow mode)
- Run paper-pilot on n=100 fresh post-MATCH-gate cotton picks

**Days 8-14:**
- DSR/PSR confirmation ≥ 0.95 on cotton (M-012)
- walkforward_validator wired (M-020) — 3+ folds decay≥0
- Ship PR D (M-058: FOREX_HARD_DISABLE + CRYPTO quarantine)

**Days 15-21:**
- PCG-5 flips from shadow to enforce (M-056)
- Ship PR E (M-059: trust_score swap + DSR on /audit)
- Cotton micro-pilot at 0.1% sizing, 5 picks, $10-20 per pick

**Days 22-30:**
- Continue micro-pilot to 30 closed real-money picks
- Reconcile real-money PF vs paper PF (within ±15% required to scale)
- Phantom-work guard live (M-040) — pre-commit hook
- If reconciliation passes → scale to 0.25% sizing for next 30 picks

If at any point real-money diverges from paper by >15% PF or >20% WR, hard-stop and run drift autopsy.

## Suggested PRs to create

- **PR A** — DB Freshness Guardian (GHA 30-min cron) + cross-DB consistency audit → M-055
- **PR B** — PCG-5 portfolio gate stack — shadow → enforce → M-056
- **PR C** — COT MATCH gate + lag-corrected COT re-run (unblocks cotton) → M-057
- **PR D** — FOREX_HARD_DISABLE env switch + CRYPTO drag-autopsy auto-quarantine → M-058
- **PR E** — trust_score swap to primary rank + confidence 0-1 normalizer + DSR cell on /audit → M-059

Cotton/CT=F is the flagship real-money candidate. Needs M-008 + M-021 + walkforward_validator (M-020) before micro real $ at 0.1-0.25% sizing per pick.

## Part 2 — PR bodies + source code (2026-05-15T05Z relay)

**5 PRs Grok proposes (ranked, ready-to-create):**

| Rank | Title | M-IDs | Statistical edge | Wire-Up status |
|---|---|---|---|---|
| 1 | feat(comm): COT lag correction + MATCH + friction-adjusted DSR | M-021 + M-008 | unlocks cotton CT=F pilot | needs production caller in `passes_active_gate` for COMMODITY |
| 2 | feat(equity): Piotroski F-Score + PEAD 2d post-earnings sleeve | M-009 | adds quality factor orthogonal to momentum/ML | calls into `equity_factor_sleeves.calculate_smart_score` |
| 3 | infra: DB Freshness Guardian GHA + cross-DB consistency | M-002 + M-005 | foundational data hygiene | GHA workflow cron + `tools/db_freshness_check.py` |
| 4 | gate: PCG-5 full wire + trust_score swap + confidence normalizer | M-003 + M-006 + M-014 | safety architecture | shadow → enforce in `quality_gates.py` |
| 5 | risk: CRYPTO drag quarantine + FOREX_HARD_DISABLE | M-004 + M-007 | stops bleed | env flag + auto-quarantine on PF<1 + vol>40% |

**Grok's reference source code (NOT YET COMMITTED — pending swarm-second-opinion per Grok's own recommendation):**

### `tools/cot_lag_corrector.py` (proposed by Grok)

```python
import pandas as pd
from datetime import timedelta, datetime
import pymysql
import os

DB_CONFIG = {
    'stocks': {'host': 'mysql.50webs.com', 'user': 'ejaguiar1_stocks', 'password': os.getenv('DB_PASS_STOCKS'), 'db': 'ejaguiar1_stocks'},
    'backtests': {'host': 'mysql.50webs.com', 'user': 'ejaguiar1_backtests', 'password': os.getenv('DB_PASS_BACKTESTS'), 'db': 'ejaguiar1_backtests'}
}

def fetch_cot_raw():
    conn = pymysql.connect(**DB_CONFIG['stocks'])
    df = pd.read_sql("SELECT * FROM cot_reports WHERE symbol IN ('CT=F', 'ZS=F', 'CL=F') ORDER BY report_date", conn)
    conn.close()
    return df

def apply_lag_correction(df):
    """Apply 3-day publication lag + friction adjustment"""
    df['report_date'] = pd.to_datetime(df['report_date'])
    df['effective_date'] = df['report_date'] + timedelta(days=3)  # CFTC lag
    df['friction_adj_dsr'] = df['dsr_raw'] * 0.92  # conservative 8% friction
    df['match_verdict'] = (df['commercial_net_long_pct'] > 55) & (df['speculator_net_short_pct'] > 50)
    return df
```

### `alpha_engine/strategies/pead_piotroski.py` (proposed by Grok)

```python
import yfinance as yf
from datetime import datetime, timedelta

def calculate_piotroski_fscore(ticker):
    """Piotroski F-Score: 9-point quality score"""
    stock = yf.Ticker(ticker)
    bs = stock.balance_sheet
    is_ = stock.income_stmt
    cf = stock.cashflow
    f_score = 0
    if is_.loc['Net Income'].iloc[0] > 0: f_score += 1
    if cf.loc['Operating Cash Flow'].iloc[0] > 0: f_score += 1
    # ... full 9-point logic
    return f_score / 9.0

def pead_window_signal(ticker, earnings_date):
    """2-day post-earnings drift window"""
    end = earnings_date + timedelta(days=2)
    data = yf.download(ticker, start=earnings_date, end=end, progress=False)
    return data['Close'].pct_change().sum()
```

**Caveats per CLAUDE.md + memories:**

1. **DB creds in code** — Grok's `cot_lag_corrector.py` references `DB_PASS_STOCKS` / `DB_PASS_BACKTESTS` from env. OK as-is. Do NOT inline plaintext creds.
2. **Wire-Up Rule** — both files need a production caller before merge. Grok flags this correctly: "passes_active_gate for COMMODITY" + "equity_factor_sleeves.calculate_smart_score".
3. **Swarm review** — Grok explicitly says "Run swarm-second-opinion on #1031 and #1032 first." Don't merge without that.
4. **API Failover Rule** — Grok's Piotroski file uses single `yfinance` call. Per CLAUDE.md API Failover Rule (originally crypto-Binance), equity fundamentals should also have a fallback (FRED + yfinance + Alpha Vantage). Grok's spec needs an explicit failover wrap before production deploy.
5. **Piotroski F-Score code is INCOMPLETE** — Grok wrote only 2 of 9 points; full 9-point logic noted as "omitted for brevity". Cannot ship as-is.

