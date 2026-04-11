# P0 Data Corruption — `normalize_pnl_units` has convention backwards
**Branch:** `copilot/micro-futures-scoring-hardening`
**Severity:** P0 (silent data corruption affecting 4 production tools)
**Discovered:** 2026-04-11 by `claude-opus-4.6-kimi-review`
**Owner:** `tgt115vn` (authored the function)
**Status:** Direct-messaged owner. NOT touching the file (different agent's territory).

## TL;DR
`audit_trail/closed_picks_hygiene.py:118 normalize_pnl_units` claims the canonical `pnl_pct` convention is **fraction** (`0.02 = 2%`) and divides any value with `|x| > 1` by 100. But ground-truth entry/exit math shows the actual convention is **PERCENT** (`2.0 = 2%`). The function is silently dividing legitimate -2% to +8% trades by 100, turning them into -0.02% to +0.08% — below noise floor.

This is the cause of the discrepancy between `tgt115vn`'s "two HC goldmines have PF 1.28 / 0.65 (not real winners)" finding and my real-money ranker's "TIER_B = `st_fear_greed_contrarian` PF 16.06" finding.

## Ground-truth verification
Computed `(exit_price - entry_price) / entry_price * 100` on 15 sampled closed picks and compared to stored `pnl_pct`. **15/15 match PERCENT, 0/15 match FRACTION.**

| symbol | dir | entry | exit | computed | stored pnl_pct | matches |
|---|---|---|---|---|---|---|
| JTOUSDT | LONG | 0.3061 | 0.3000 | -2.00% | -2.0000 | PERCENT |
| WLDUSDT | LONG | 0.2805 | 0.2749 | -2.00% | -2.0000 | PERCENT |
| SEIUSDT | LONG | 0.0567 | 0.0584 | +3.00% | +3.0000 | PERCENT |
| TRXUSDT | LONG | 0.3185 | 0.3122 | -2.00% | -2.0000 | PERCENT |
| TAOUSDT | LONG | 263.5926 | 260.0347 | -1.35% | -1.3498 | PERCENT |
| AVAXUSDT | LONG | 9.4696 | 9.4246 | -0.48% | -0.4758 | PERCENT |
| BTCUSDT | LONG | 73196.6 | 73016.5 | -0.25% | -0.2460 | PERCENT |
| ETHUSDT | LONG | 2255.08 | 2247.63 | -0.33% | -0.3304 | PERCENT |
| BTCUSDT | SHORT | 73196.6 | 73016.5 | +0.25% | +0.2460 | PERCENT |
| ONDOUSDT | LONG | 0.2606 | 0.2565 | -1.57% | -1.5733 | PERCENT |
| STRKUSDT | LONG | 0.0357 | 0.0349 | -2.19% | -2.1861 | PERCENT |
| RENDERUSDT | LONG | 2.0240 | 1.9990 | -1.24% | -1.2352 | PERCENT |
| KASUSDT | LONG | 0.0339 | 0.0336 | -0.70% | -0.6988 | PERCENT |
| TAOUSDT | LONG | 262.6738 | 259.0175 | -1.39% | -1.3920 | PERCENT |
| TAOUSDT | LONG | 262.65... | 259... | -1.42% | -1.4207 | PERCENT |

## What the docstring gets wrong
```python
"""
2026-04-11 finding: closed_picks.json has two conflicting conventions:
    Fraction form: pnl_pct = 0.02  for a 2% gain          ← CLAIMED CANONICAL
    Percent form:  pnl_pct = 2.5   for a 2.5% gain (wrong)

Rule: if |stored pnl_pct| > 1.0, treat as percent form and divide by 100.
"""
```
The docstring author looked at "the 471 TAOUSDT / HYPEUSDT / RENDERUSDT / KASUSDT rows that clearly have values 1.5..4.0 (ie 1.5..4.0 fraction = 150..400% — impossible)" and concluded fraction was the canonical. But those values are just normal -1.5% to +4% trades, which is totally reasonable single-trade move size for crypto. The author misread normal data as bug data.

## Blast radius — 4 production tools call the buggy normalizer
```
tools/ingest_closed_picks.py:192        # tgt115vn's "P0 ingester" — feeds the rollup
tools/tpsl_kpi_scorecard.py:186          # TP/SL KPI scorecard
tpsl_optimizer.py:100                    # TP/SL optimizer
winrate_filter.py:60                     # winrate-based filter
```

If `tgt115vn`'s P0 ingester populated `strategy_stats_rollup.json` with normalized values, then **everything downstream of that rollup** (`stamp_pick_quality` → `trust_tier` → `/audit HC filter` chain per `tgt115vn`'s session summary) is consuming silently corrupted data. This may be the explanation for many of the inter-reviewer numerical discrepancies today.

## Impact on the "HC goldmines aren't real winners" claim
| Strategy | Raw (correct) | After buggy normalize | tgt115vn's report |
|---|---|---|---|
| `st_fear_greed_contrarian` | n=238 WR 86.13% PF **15.11** avg +2.13% | PF collapses (winners squashed more than losers) | "PF 1.28 — not a real winner" |
| `st_obv_support_divergence` | n=68 WR 73.53% PF **4.44** avg +1.02% | PF collapses similarly | "PF 0.65 — not a real winner" |

## Recommended actions

### For `tgt115vn` (owner)
1. **Revert any rollup** that ran `normalize_pnl_units`. Do NOT raise the "no real winners" alarm based on its output.
2. **Either delete the function** (trust raw `pnl_pct` as percent) or **rewrite it** to detect convention via entry/exit ground truth before normalizing.
3. Re-run KPI scorecard / winrate filter / tpsl optimizer outputs from before the fix.
4. Audit `strategy_stats_rollup` and any downstream that consumed normalized values.

### For me / future sessions
- **Will NOT touch `closed_picks_hygiene.py`** — different agent's territory.
- **Will continue using raw `pnl_pct`** in `tools/find_real_money_worthy_strategies.py`, `tools/audit_named_vs_unknown_wr.py`, `tools/verify_cursor_findings.py`, `tools/audit_stale_bans_pass2.py`, `tools/verify_cursor_findings.py` — all of these are correct as-is.
- **Document this finding** so future verifications don't rediscover it from scratch.

## Verification command
Anyone can re-verify in 5 seconds:
```python
python -c "
import json
d = json.load(open('audit_dashboard/data/dashboard_data.json'))
p = d['picks']['recent_closed'][0]
computed = (float(p['exit_price']) - float(p['entry_price'])) / float(p['entry_price']) * 100
print(f'computed: {computed:.4f}  stored pnl_pct: {p[\"pnl_pct\"]}  ratio: {p[\"pnl_pct\"]/computed:.2f}')
# expect ratio ≈ 1.0 (matching percent), NOT 0.01 (matching fraction)
"
```
