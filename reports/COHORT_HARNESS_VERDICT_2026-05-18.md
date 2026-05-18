# Cohort Harness Verdict — 2026-05-18

Validates the 5 "Tier 1 deploy" cohorts from `updates/edge_analysis_2026-05-17.md`
against the **canonical** `audit_dashboard/data/pf_registry.json` (policy-clean,
deduped, net-of-slippage). Two parallel subagents: cohort validation +
`edge_stability/*.json` inspection.

## Verdict: 0 of 5 cohorts ADMISSIBLE. ALL KILLED.

| cohort | claimed PF / n | canonical | verdict | reason |
|--------|---------------|-----------|---------|--------|
| CRYPTO 7-family LONG | 3.73 / n=372 | class PF 1.25 / n=1949 | **KILLED** | un-deduped; whole-class PF<1.0 in 6 of 7 walk-forward windows; named families not isolable (no `direction` key in canonical views) |
| EQUITY elite≥60 LONG | 5.67 / n=44 | class PF 0.72 / **n=31** | **KILLED — inflated** | claimed cohort n=44 **EXCEEDS the entire canonical EQUITY class n=31** — impossible; one window collapses to PF 0.00 |
| COMMODITY SHORT conf≥0.6 | 2.10 / n=62 | class n=47 | **KILLED — inflated** | claimed n=62 **EXCEEDS canonical COMMODITY class n=47**; driver `cftc_cot_commercial_signal` is COT-leakage (killed M-095), absent from clean view; last window PF 0.16 |
| FOREX rsi-ema-scout | 1.68 / n=22 | class PF 0.18 | **KILLED** | strategy `forex-rsi-ema-scout` **does not exist** in any canonical view; FOREX class PF 0.18 / WR 12.8%; OOS PF 0.65 |
| ETF base filter | 1.32 / n=105 | — | **KILLED — untestable** | **no ETF asset class exists in `pf_registry.json`** at all |

## Why every cohort failed

1. **Computed on the un-deduped pre-policy ledger.** `pf_registry` dedup
   collapsed 11,959 → 7,129 rows, then policy-filtered to 2,366 clean. The
   `edge_analysis` numbers were never run on the clean ledger.
2. **2 cohorts are arithmetically impossible** — a filtered cohort (EQUITY
   n=44, COMMODITY n=62) cannot exceed its own whole canonical class (n=31,
   n=47). That is a data bug, not an edge.
3. **3 cohorts reference strategies/classes that don't exist** in the canonical
   registry — `forex-rsi-ema-scout`, `cftc_cot_commercial_signal`,
   `rs-breakout-scout`, the entire ETF class.
4. **"Walk-forward" in `edge_analysis` ≠ the harness.** It is a 2-bucket IS/OOS
   PF split. `cot_positioning` passed that and was still killed leakage.

## On `audit_dashboard/data/edge_stability/*.json`

These exist (precomputed 2026-05-12) but are written by a **separate, looser
tool** — `tools/edge/edge_stability.py` — NOT `edge_stability_harness.py`. They
carry a `STABLE_EDGE / DECAYING_EDGE / NO_EDGE` taxonomy with **no
`admissible` field** and no PBO/DSR/multiple-testing correction. `STABLE_EDGE`
there = loose PF≥1.5/WR≥50 floor only. Under that weak bar COMMODITY + EQUITY
are tagged `STABLE_EDGE` — but COMMODITY's two `STABLE_EDGE` strategies are
`cftc_cot_commercial_signal` + `cot_positioning`, both COT-leakage (killed
M-095). The formal-harness "0/8 admissible" verdict stands; nothing in these
files is admissible.

## Bottom line

The `edge_analysis_2026-05-17.md` "Tier 1 — deploy immediately" plan is the
**9th post-hoc overfitting iteration** on the exhausted ledger. **No cohort may
be turned into production code.** This is consistent with `EDGE_VERDICT_2026-05-18`
and `ROADMAP_TO_EDGE_2026-05-18` — any future edge claim must clear
`edge_stability_harness.is_admissible()` on the **canonical deduped** ledger,
with a pre-registered causal hypothesis, not a post-hoc family+direction scan.

Allowed to proceed as standalone hygiene (additive, not edge claims): regime
filter, risk-adjusted sizing ≤1.5%/trade, non-crypto resolver fix,
`CRYPTO_MIN_SOURCE_CONSENSUS=3` enforcement, paper-only.

*Method: 2 parallel subagents vs `pf_registry.json` canonical views +
`edge_stability/*.json`. Verdict reconciled against `EDGE_VERDICT_2026-05-18.md`.*
