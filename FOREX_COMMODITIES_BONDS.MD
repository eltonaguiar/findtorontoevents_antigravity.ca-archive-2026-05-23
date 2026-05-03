# FOREX / COMMODITY / BOND — Poor-Performance Autopsy & Fix Plan

**Author:** Copilot Task Agent
**Date:** 2026-05-03
**Goal alignment:** AGENTS.md MAJOR GOAL #1 — phenomenal performance across **ALL** asset classes on `findtorontoevents.ca/audit`.
**Source of truth:** `audit_dashboard/data/dashboard_data.json::performance.asset_class_health` (snapshot 2026-05-03T00:06Z, post resolver-v2 + v2.1 noise filter) + companion docs in `reports/` (see References).
**Status:** PLAN ONLY — no production wiring changes in this commit. Every action below is gated by the `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` and `docs/MUTATION_THREE_AXIS_PROTOCOL.md` protocols. **Mutate-before-kill is mandatory.**

---

## TL;DR — what's broken, what's actually fine, what to do this month

| Class | n (resolved) | WR | PF | Sum PnL % | Verdict | Headline action |
|---|---:|---:|---:|---:|---|---|
| **FOREX** | 1,169 | 46.4% | **0.27** | **−986.3** | **Genuinely sub-floor** — but past A/B replay shows JPY sub-book PF 2.08 and non-JPY PF 1.41. The system-wide −986% is dominated by current-resolver noise + non-JPY drag, **not** by missing edge in every cohort. | Mutate (sub-book gating) before kill. Block non-JPY emissions, keep JPY, deep-dive other cohorts. |
| **COMMODITY** | 750 | 46.9% | **1.78** | +167.19 | **Meets Tier-2 PF**, lift WR target. Avg-win 1.08 vs avg-loss 0.54 → asymmetric R is doing the work. | Keep, tune. Lift WR via symbol allowlist + entry-timing fix. |
| **BOND** | 18 | 55.6% | **1.72** | +3.41 | **Meets Tier-2 PF and WR**, but **n=18 < 50 charter floor** → cannot promote. | Grow data, do not size up yet. Add 2–3 BOND-specialist sources. |

> **Companion concern (out of scope here, but feeds the same goal):** CRYPTO sub-T2 (PF 1.24) is largely a `quan_engine` (PF 0.70, ~18% volume) + `unknown` (PF 0.35, ~7% volume) drag pulling elite strategies (PF 2.34–3.97) down — covered in `reports/HEDGE_FUND_AUDIT_REPORT_2026_05_02.md`, not in this plan.

The pattern across all three classes: **we have signal, our sample/source/resolver hygiene is what's killing the headline numbers.** Treat this as a data-hygiene + sub-book-gating exercise first, an external-alpha sourcing exercise second, and a "kill source" exercise only as a last resort.

---

## 1. FOREX — Diagnosis

### 1.1 The headline numbers are real, but not what they look like

Live snapshot (`asset_class_health.FOREX`, post resolver-v2.1):

```
n=1169  WR=46.4%  PF=0.27  sum_pnl=-986.3%  status=stressed
```

But `reports/forex_resolver_ab_2026-02-01_2026-04-29.md` replayed the same window with two resolvers and two sub-books. After noise filter `|pnl| ≥ 5bp`:

| Cohort | n | WR | PF | Sharpe |
|---|---:|---:|---:|---:|
| overall (Sub-B) | 253 | **56.5%** | **1.586** | **2.491** |
| non_jpy (Sub-B) | 156 | 58.3% | 1.406 | 1.830 |
| jpy (Sub-B) | 97 | 53.6% | **2.082** | **4.216** |

> **Interpretation:** the ledger contains real edge (JPY sub-book is Tier-2 to Tier-1 quality), but the live `asset_class_health` number aggregates it with a much larger volume of non-edge picks (the 533 trades dropped by the 5bp filter were resolver noise; the 916 picks not in the A/B window are not yet bisected). **Killing FOREX wholesale would discard a Sharpe-4 sub-book.** That violates the mutate-before-kill protocol.

### 1.2 Where the bleed actually comes from

From `performance.by_asset_class.FOREX`:
- Avg win 0.67%, avg loss 2.15% → **R ≈ 0.31** (winners give back ⅓ of what losers take).
- Expectancy −0.84% per trade → at n≈1,200, that's the −986% headline.
- Top symbol drag (Sub-A): **UUP, NZDUSD=X, EURJPY=X, FXB**. UUP and FXB are **dollar/pound ETF wrappers** masquerading as FX inside the resolver.

### 1.3 Likely root causes (ranked)

1. **Asset-class mis-tagging.** UUP, FXB, EUO, FXE, etc. are FX-themed ETFs but should be resolved as ETF, not FOREX. Their stop logic and tick size are equity-grade. See `audit_trail/asset_class_classifier.py` (verify mapping).
2. **Asymmetric R on the non-JPY cohort.** Stops are 3× wider than profit targets on average — entry timing is OK (WR 51%) but exit logic is leaking. Likely a static stop in pips that doesn't adapt to ATR.
3. **Resolver noise** still present on the non-JPY cohort. Even after v2 (5bp threshold), 297 of 453 non-JPY picks dropped → the underlying generator is firing far too often relative to real edge.
4. **No carry-overlay.** Pro FX desks have a carry/momentum overlay (G10 carry trade) that gates direction. We have none — we go long high-yielders into rate-cut cycles and lose the carry buffer.

---

## 2. COMMODITY — Diagnosis

### 2.1 Surprisingly close to investable

Live snapshot:

```
n=750  WR=46.9%  PF=1.78  sum_pnl=+167.19%  status=stable
```

PF 1.78 **clears the Tier-2 floor (1.5)**. The "problem" is WR < 50%, but with avg_win 1.08% / avg_loss 0.54% the **expected value is positive (+0.22%/trade)** and the strategy is structurally a trend-follower (low WR, big tails). That is the standard CTA shape — Winton, AHL, Man AHL all trade 35–45% WR.

### 2.2 Where the upside is

- Avg win 2× avg loss → exits already do their job.
- 167% sum on n=750 over the closed window is roughly 0.22% / trade, well above slippage assumptions.
- The 5-active book is small enough that vol-targeting could double exposure without ruining MDD.

### 2.3 Where the bleed is

- WR 46.9% means **~53% of trades are stopped before the trend confirms** — entry timing or pyramid logic is suboptimal.
- No per-commodity-bucket breakdown live in `asset_class_health` — must export and bucket by **energy / metals / softs / grains** before any sizing change.
- `cta_replicator` source-system flagged in 2026-04-27 review as having only 1 clean win on n=105 — needs a second look post resolver-v2.

---

## 3. BOND — Diagnosis

### 3.1 We can't fix what we can't measure

Live snapshot:

```
n=18  WR=55.6%  PF=1.72  sum_pnl=+3.41%  status=thin_sample
```

Both PF and WR clear Tier-2. **The single failure mode is sample size.** Charter floor is n ≥ 50 (`min_stable_n: 50` in the dashboard payload). At current ingestion rate we will hit that floor in ~Q3 2026 — too slow for goal #1.

### 3.2 Why we have so few

- No BOND-specialist source-systems registered.
- `multi_asset_copytrader` and a few generic equity systems contribute the 18 picks; nothing is purpose-built for fixed income.
- BOND ETFs (TLT, IEF, SHY, LQD, HYG) are eligible but rarely surface in any scanner's universe.

### 3.3 What "good" looks like

A real BOND book has **duration + credit + curve** legs. PIMCO / BlackRock benchmarks:
- Duration: TLT/IEF rotation by 10y yield momentum + Fed-policy regime.
- Credit: HYG/LQD spread compression vs Treasuries.
- Curve: 2s10s steepener/flattener triggered by macro regime.

We have **none of these** as named generators today.

---

## 4. The Fix Plan

### Operating principles

1. **Mutate-before-kill** (`docs/MUTATION_THREE_AXIS_PROTOCOL.md`). Every "block" is a sub-book gate first, a hard kill last.
2. **Document every fix** in `updates/YYYY-MM-DD-*.md` (per AGENTS.md "Document Every Fix" rule).
3. **Goal #1 acceptance:** sustained ≥ Tier-2 (PF≥1.5 / WR≥50% on n≥100 post-noise) on all three classes by end of 90-day window.
4. **No sizing changes** until acceptance criteria verified on a held-out window.
5. **Push-trigger registry:** any new pipeline script ships with its path added to `.github/workflows/audit-dashboard.yml` `paths:` list (per AGENTS.md "Audit Dashboard Push Trigger" rule).

### 4.1 Phase 0 — Investigation gate (Days 0–7, MANDATORY before any block/kill)

**Owner:** rotating; first agent picks up.

For each of FOREX / COMMODITY / BOND, produce `reports/deep_dive_<class>_2026_05_*.md` containing:

1. **Per-source autopsy** — table of (source_system, n, WR, PF, sum_pnl) for every system contributing ≥10 picks. Use `audit_trail/data/dashboard_payload.json` and `tools/mutation_analysis.py`.
2. **Per-symbol autopsy** — top-20 winners / top-20 losers by sum_pnl, with sample size.
3. **Sub-book bisection** — for FOREX: JPY / non-JPY / EM / scandies. For COMMODITY: energy / metals / softs / grains. For BOND: duration / credit / curve.
4. **External-replication options** with due-diligence notes (Darwinex, MyFXBook, KMLM, DBMF, QMOM, Hyperliquid HLP, PIMCO BOND, etc. — see `reports/hedge_fund_performance_review_summary_2026_04_27.md` table).
5. **Risk register** — what breaks if we ship the proposed mutation? What's the worst-case sample bias?
6. **Acceptance criteria** for each proposed mutation: minimum n, minimum PF, minimum WR, maximum MDD, held-out window length.

> **Gate:** no path in §4.2 below ships without its corresponding deep-dive `.md` merged.

### 4.2 Phase 1 — Surgical fixes (Days 7–30)

#### FOREX

| # | Action | Code touch-points | Acceptance |
|---|---|---|---|
| F1 | **Asset-class re-tag** UUP / FXB / FXE / EUO / UDN and similar FX ETFs from FOREX → ETF in the classifier. Re-resolve historical picks. | `audit_trail/asset_class_classifier.py`; `alpha_engine/outcome_resolver.py` re-run; new `reports/forex_retag_replay_*.md`. | Live `asset_class_health.FOREX.n` drops by ~5–10%; `ETF.n` rises by same; `FOREX.pf` should rise materially. |
| F2 | **Block non-JPY sub-book emissions** (matrix gate, not source kill). Keep JPY. Re-evaluate non-JPY after F3+F4. | `audit_trail/quality_gates.py` (matrix gate via `alpha_engine/data/matrix_symbol_gates.json`), regenerate via `python tools/matrix_rules_from_csv.py`. | Forward 30-day FOREX cohort: n≥50, PF≥1.5, WR≥50%. |
| F3 | **ATR-based stops** on FX picks (replace any static-pip stops). Avg_loss should fall toward avg_win. | `alpha_engine/forward_validator.py`, FX-specific exit module if present. | Avg_loss/avg_win ratio rises from 0.31 → ≥0.7 on next 30-day cohort. |
| F4 | **G10 carry overlay** — gate LONG bias to currencies with positive 1y rate-differential vs USD; SHORT bias to negative. Document in `reports/g10_carry_overlay_design.md`. | New `alpha_engine/fx_carry_overlay.py`; wire into FX strategy emit path. **Add path to audit-dashboard workflow.** | At least 1 paper-traded variant, n≥50, PF≥1.4, before promoting to live. |
| F5 | **External alpha eval** — paper-mirror a Darwinex DARWIN factor portfolio for 30 days as a benchmark. **No wire-up** to live until benchmark beats internal post-F1–F4. | New `copy_trader_intel/darwinex_*` (paper-only). | Standalone PF≥1.5 on benchmark window; no live capital until acceptance. |

#### COMMODITY

| # | Action | Code touch-points | Acceptance |
|---|---|---|---|
| C1 | **Bucket and report** — split closes by energy/metals/softs/grains; identify any bucket with PF<1.0 and gate it via matrix. | `tools/mutation_analysis.py` extension or new `tools/commodity_bucket_report.py`; `alpha_engine/data/matrix_symbol_gates.json`. | Per-bucket report committed; ≥1 bucket gate applied if warranted. |
| C2 | **Lift WR via entry-confirmation filter** (e.g., wait for trend-confirmation candle; require regime≠ranging from `alpha_engine/regime_flip_detector.py`). | `alpha_engine/antigravity_strategies.py` commodity emitters; regime gate wiring. | WR rises from 46.9% → ≥50% on next 30-day cohort, PF stays ≥1.5. |
| C3 | **Re-evaluate `cta_replicator`** post-resolver-v2 — the 2026-04-27 review's "1 clean win on n=105" verdict pre-dates the resolver fix. Three-axis autopsy. | `tools/mutation_analysis.py --strategy cta_replicator`. | Either rehab plan committed or hard-block PR with autopsy citation. |
| C4 | **Add 1 CTA-specialist source** (DBMF or KMLM signal mirror; or seasonal/term-structure module) — paper-only. | New module under `alpha_engine/`; opt-in sidecar with wiring plan per AGENTS.md "Wire-Up Rule". | Paper PF≥1.5 on 60-day window before any live wiring. |

#### BOND

| # | Action | Code touch-points | Acceptance |
|---|---|---|---|
| B1 | **Add BOND universe** to existing scanners (TLT, IEF, SHY, IEI, LQD, HYG, EMB, TIP). | `alpha_engine/non_crypto_policy.py` symbol universes; `etf_strategies.py`. | n≥30 BOND closes within 30 days of merge. |
| B2 | **Build duration-rotation generator** — TLT/IEF/SHY rotation by 10y yield momentum + Fed-meeting calendar. | New `alpha_engine/bond_duration_rotator.py`; opt-in sidecar with wiring plan. | Backtest PF≥1.4 on 2y history before live wiring. |
| B3 | **Build credit-spread generator** — HYG/LQD spread vs Treasuries (mean-reversion). | New `alpha_engine/bond_credit_spread.py`; opt-in sidecar. | Backtest PF≥1.4 on 2y history before live wiring. |
| B4 | **Add PIMCO/BlackRock benchmark** — daily mirror of a known fixed-income factor portfolio for comparison. | `copy_trader_intel/bond_benchmark_mirror.py`. | Benchmark PF tracked alongside internal; internal must beat benchmark by 60 days post launch to size up. |

### 4.3 Phase 2 — Validation & sizing (Days 30–60)

1. **Held-out forward window:** all Phase-1 mutations sit in SANDBOX trust for the first 30 days post-merge (per `TESTING_PROTOCOL.MD §7`).
2. **Acceptance review:** at Day 60, score each mutation against its acceptance criteria. Any that fails goes to mutate-again or hard-kill (with `reports/` autopsy).
3. **Sizing:** only mutations that meet acceptance get `Kelly tier=quarter` exposure for another 30 days; promotion to half-Kelly requires 90-day clean record.
4. **Dashboard verification:** `asset_class_health` for FOREX must move from `stressed` → `stable`; COMMODITY WR must lift; BOND `n` must clear the 50 floor.

### 4.4 Phase 3 — Scale or escalate (Days 60–90)

If acceptance is met:
- Lift sizing per the 2026-04-07 quant audit precedent (half-Kelly).
- Add the new generator paths to `.github/workflows/audit-dashboard.yml` `paths:` list (registry maintenance per AGENTS.md).
- Document on `updates/index.html` as proven edge with `reports/` citation.

If acceptance is **not** met for FOREX after F1–F4:
- Trigger formal kill PR with `reports/forex_kill_autopsy_*.md` covering all four axes (sub-book, source, symbol, direction).
- Block the failed cohort in `BLOCKED_SOURCE_SYSTEMS` / matrix gates.
- Pivot exclusively to external-alpha (Darwinex, MyFXBook) for FX exposure.

---

## 5. Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Mis-tagging F1 reclassifies symbols whose stops are still equity-wrong | Med | Med | Keep ETF stop logic identical; only the bucket/reporting changes. Replay before merge. |
| Matrix gate F2 deletes signal we don't yet understand | Med | Low | SANDBOX trust 30 days; A/B against pre-gate ledger. |
| ATR stop F3 widens losses in low-vol regimes | Low | Med | Cap ATR multiplier; backtest on 2y window; escalate to regime-aware ATR. |
| Bond universe B1 dilutes equity scanner edge | Low | Low | New symbols are additive; no existing equity slot is removed. |
| External alpha (Darwinex / DBMF mirror) overfits to vendor history | High | Med | Paper-only first; require independent OOS window before wiring. |
| Push-trigger paths drift (new script not deployed by workflow) | Med | Med | Every PR adding pipeline scripts must include the workflow path edit (rule already in AGENTS.md). |

---

## 6. Open questions (for human / peer review)

1. Do we have appetite to allocate a paper-trading slot to Darwinex/DBMF benchmarks for 30 days? (Required for F5 / C4 acceptance.)
2. Does the FX classifier (`audit_trail/asset_class_classifier.py`) already correctly classify UUP/FXB? Need to verify before F1 — may already be solved.
3. Can we get 10y yield + Fed-funds-futures into the symbol fetch pipeline before B2? (Currently equity-side scrape only.)
4. Is there a regulatory / TOS concern with mirroring Darwinex DARWIN signals for paper trading?

---

## 7. References

### Internal (this repo)
- `audit_dashboard/data/dashboard_data.json` — live `asset_class_health` snapshot.
- `reports/forex_resolver_ab_2026-02-01_2026-04-29.md` — JPY vs non-JPY sub-book bisection.
- `reports/hedge_fund_performance_review_summary_2026_04_27.md` — class-by-class verdict + external-source candidate table.
- `reports/hedge_fund_performance_review_detailed_2026_04_27.md` — per-class strategy inventory + gap analysis.
- `reports/HEDGE_FUND_AUDIT_REPORT_2026_05_02.md` — companion CRYPTO drag analysis.
- `reports/action_B_resolver_2026_04_27.md` — resolver v2 fix (closed crypto WR threshold bug).
- `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` — escalation ladder.
- `docs/MUTATION_THREE_AXIS_PROTOCOL.md` — symbol/direction/timeframe autopsy procedure.
- `docs/PROVEN_TIER_VALIDATION_PROTOCOL.md` — promotion gates.
- `TESTING_PROTOCOL.MD §7` — inverse / mutation / regime / grid stages.
- `AGENTS.md` — Wire-Up Rule (no orphan integration modules), Audit Dashboard Push Trigger registry, Document Every Fix.

### External candidates for due-diligence (no wire-up yet)
- Darwinex DARWIN factor scoring (FX).
- MyFXBook AutoTrade verified track records (FX).
- DBMF / KMLM CTA replicators (commodities + cross-asset trend).
- Hyperliquid HLP (cross-asset, mostly crypto-adjacent).
- PIMCO StocksPLUS / BlackRock factor portfolios (fixed income).
- Research Affiliates RAFI (fundamental factor index — equity, with some bond crossovers).

---

## 8. Acceptance summary (Day-90 target)

| Class | Target |
|---|---|
| FOREX | `asset_class_health.FOREX.status` = `stable`; n≥150 post-mutation; PF≥1.5; WR≥50%; avg_loss/avg_win ≤ 1.5. |
| COMMODITY | PF stays ≥1.5; WR rises to ≥50%; per-bucket PF visible on dashboard; no bucket below PF 1.0. |
| BOND | n≥50 (clears charter floor); PF≥1.5; WR≥50%; ≥2 dedicated BOND generators contributing. |

If all three hit Day-90 acceptance, `findtorontoevents.ca/audit` MAJOR GOAL banner can claim Tier-2 across **all** four primary asset classes (EQUITY, FOREX, COMMODITY, BOND) for the first time.
