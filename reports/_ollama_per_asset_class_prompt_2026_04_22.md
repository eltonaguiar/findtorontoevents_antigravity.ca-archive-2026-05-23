# Per-Asset-Class Performance Review — 2026-04-22

You are a senior quant. Review the live per-asset-class performance of a multi-strategy system and recommend concrete rebalance actions. **Keep response under 700 words.** Be specific, cite numbers, rank by likelihood. No hedging, no throat-clearing.

## The snapshot (ground truth — from `audit_dashboard/data/dashboard_data.json.picks.recent_closed[]`, status-enum counts)

**System-wide: 3,500 closed picks**

| Class | n | WON | LOST | EXPIRED | WR%¹ | cum PnL%² | % of volume |
|---|---:|---:|---:|---:|---:|---:|---:|
| CRYPTO | 1659 | 549 | 1108 | 0 | **33.1** | **-1281.68** | 47.4% |
| FOREX | 831 | 385 | 404 | 23 | 48.8 | -23.99 | 23.7% |
| COMMODITY | 567 | 238 | 311 | 12 | 43.4 | +2.08 | 16.2% |
| EQUITY | 348 | 174 | 164 | 9 | **51.5** | **+218.39** | 9.9% |
| ETF | 75 | 35 | 37 | 2 | 48.6 | +0.60 | 2.1% |
| BOND | 17 | 8 | 8 | 0 | 50.0 | +2.84 | 0.5% |
| UNKNOWN | 3 | 3 | 0 | 0 | 100.0 | +0.23 | 0.1% |

¹ WR = WON / (WON + LOST), status-enum-based
² cumulative sum of per-pick pnl_pct, raw

**Active picks right now: 196**
- CRYPTO 141 (72% concentration), FOREX 20, EQUITY 23, COMMODITY 6, FUTURES 3, ETF 2, SPORTS 1

## Critical context you MUST apply

1. **Non-crypto resolver bug (confirmed).** `alpha_engine/outcome_resolver.py:384-405` closes non-crypto picks at **live yfinance spot** at resolver-run time (not at TP/SL touch). Threshold at `:97` is 1 basis point. This mislabels ~1700+ non-crypto picks. Crypto path via `forward_validator.py` is unaffected. **Implication: FOREX/COMMODITY/EQUITY/ETF/BOND WR and cum PnL numbers above are partially noise — "wins" may be drift-classified, "cum PnL" may be near-flat random.** PR #301 is open to fix this but not yet merged.

2. **Cycle10 aggregator unit-bug (separate).** `.planning/cycle10/results.json` treats forex/commodity fractional pnl_pct as integer percent with a `>0.01` win threshold. False 0% WR on `non_crypto_consensus` (true status-enum WR 51.7%). Unrelated to the above but compounds pollution risk for downstream cycle reports.

3. **Status-enum vs cum PnL mismatch pattern.** Even where status-enum WR looks "real" (e.g., 51.5% for EQUITY), cum PnL % sums pnl_pct values that may be noise-drift. Status-enum is more trustworthy than pnl_pct for non-crypto currently.

4. **EQUITY consistency.** +218.39% cum PnL on 348 picks is ~+0.63%/pick — consistent with a real positive edge even under generous noise assumptions. Matches independent "bright spot" observation from 5-agent consensus earlier today.

## Your task — 5 questions, concrete

### Q1 — CRYPTO drag explanation
CRYPTO is 47.4% of volume, 33.1% WR (below random), and drives 100%+ of the book loss at -1281%. The crypto resolver is KNOWN GOOD. So these numbers are real. What are the top 3 structural causes? Rank by likelihood. Each cause cites one datum.

### Q2 — EQUITY expansion — safe or overfit?
EQUITY = 348 picks, 51.5% WR, +218%, 9.9% volume share. If we doubled EQUITY allocation (to ~20% of volume) by reducing CRYPTO (to ~37%), what breaks first: (a) we overfit to a small-sample class, (b) we run out of quality equity signals, (c) we expose ourselves to equity-specific regimes (earnings, FOMC) that we're not monitoring, or (d) nothing breaks — just do it? Give one concrete pre-condition that would change your answer.

### Q3 — Non-crypto resolver bug — which numbers above should I trust?
Given `outcome_resolver.py:384-405` mislabels non-crypto via live-price close + 1bp win threshold, which of FOREX/COMMODITY/EQUITY/ETF/BOND rows should I TRUST vs DISCOUNT vs IGNORE until PR #301 merges? Use this exact format:
```
FOREX: {TRUST|DISCOUNT|IGNORE} — {1 sentence why}
COMMODITY: ...
EQUITY: ...
ETF: ...
BOND: ...
```

### Q4 — Active pick concentration (141 crypto / 196 total = 72%)
Given crypto's 33.1% WR and -1281% cum drag, we're STILL running 72% crypto-concentrated active picks. What's the single highest-impact asymmetric bet: (a) cap crypto at 40% of active picks, (b) require a tightened filter (e.g., elite_score >= 75) for new crypto picks, (c) rotate the 141 crypto slots entirely to EQUITY-tier candidates, or (d) something else? Justify with a number.

### Q5 — This week's 3-action playbook
Based on everything above, list the 3 concrete actions to take this week, ranked by expected edge improvement (in WR-points or PnL-dollars) / implementation-risk ratio. Each action must name the file or config key being changed. No vague "improve monitoring" answers.

## Output format

```
### Q1 — CRYPTO drag
{takeaway}
{3 ranked causes with cited datums}

### Q2 — EQUITY expansion
{verdict a/b/c/d}
{precondition}

### Q3 — Resolver-bug trust
{5-line format above, verbatim}

### Q4 — Concentration asymmetric bet
{verdict a/b/c/d}
{number-backed justification}

### Q5 — 3-action playbook this week
1. ...
2. ...
3. ...

### Final one-liner
{the single most important thing to say at the meeting}
```
