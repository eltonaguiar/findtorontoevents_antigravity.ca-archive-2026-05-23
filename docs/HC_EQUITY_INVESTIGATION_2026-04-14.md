# High-Conviction Equity Investigation — 2026-04-14

**Question:** Why does clicking the High Conviction button on findtorontoevents.ca/audit produce only 1-3 picks, all CRYPTO, despite ~50 EQUITY picks in `picks.active`?

**Triple-confirmed verdict:** None of the 50 EQUITY picks pass `hc_filter.js` Gate 1-9, so `passesValidatedEdgePerClass` (the new per-class layer) never gets to evaluate them. The HC layer I added is *not* the rejection mechanism. The blockers are entirely upstream.

This document captures the full investigation, the data fixes shipped today, the data-integrity fact they expose, and the levers that remain for further improvement.

## Triple confirmation of the verdict

Three independent analyses converged:

| Analysis | Method | HC pass count | Conclusion |
|---|---|---|---|
| My Playwright + Python parity (live `dashboard_data.json`) | Live JS filter on every active pick | 6 picks pass `passesHighConvictionPick`, all CRYPTO | non-crypto rejected at gate 1/2/4 |
| Cursor's Python parity (`tools/dashboard_hc_rules.py`) | Same numeric gates as `hc_filter.js` on checked-in JSON | 4 picks pass, all CRYPTO; 43/49 equity fail `scoreAbsoluteFloor`, 6/49 fail compound | same |
| Antigravity's parity script | Same as Cursor's | 4 picks pass, all CRYPTO | same |

All three agree: equity rows fail before reaching `passesValidatedEdgePerClass`.

## Per-source breakdown of equity blockers

| Equity source | n picks today | Blocking gate | Fixable via |
|---|---|---|---|
| `goldmine_stocks` | 34 | Gate 4 (`fwdN < 5`) + Gate 1/2 (score depression bug) | **Forward tracking pipeline** + score penalty timing |
| `regime_terminal` | 5 | Gate 5 (`fwdWR = 40% < 45%`) | Strategy quality (40% WR is below validated edge) |
| `super_signals` | 2 | Gate 5 (`fwdWR ≈ 35%`) | Strategy quality |
| `non_crypto_consensus` | 1 | Gate 4 / Gate 6 (trust) | Forward tracking + trust |

**Single config tweak unlocks meaningful equity HC picks today:** none. The only real lever is upstream pipeline work plus strategy quality improvements.

## Goldmine forward-tracking gap — root cause

The dashboard generator's source map already wires goldmine to a closed-trades file:

```python
("goldmine_stocks", "data/goldmine/stock_picks.json", "data/goldmine/closed_trades.json"),
```

The closed file exists, has 85 trades, and uses this schema:

```json
{"trades": [{"ticker": "MARA", "direction": "LONG", "entry_price": 8.94,
             "final_return_pct": -1.66, "outcome": "LOSS", ...}], "updated_at": "..."}
```

But the loader at `audit_trail/dashboard_generator.py:_extract_picks` did not recognize either of:

1. The top-level `"trades"` key (it looked for `picks`, `consensus_picks`, `activePicks`, etc. — but never `trades`)
2. The `final_return_pct` PnL field (it looked for `pnl_pct`, `actual_pnl_pct`, `plPercent`, `unrealized_pnl_pct`, `_resolved_pnl_pct`, `pnl_dollar` — but never `final_return_pct`)

Result: every nightly dashboard run silently dropped 100% of goldmine's closed trades. The strategy leaderboard never saw `goldmine_stocks`, so `strat_fwd_trades` defaulted to 0 and `strat_fwd_wr` to None on every active goldmine pick. That's why all 34 goldmine picks fail `forwardTradesMin = 5`.

## Goldmine score depression — separate timing bug

Independent of the forward-tracking gap, goldmine picks suffer from a second issue: the `null_ml_solo_source` penalty (`-20`) at [audit_trail/quality_gates.py:2305-2316](audit_trail/quality_gates.py#L2305-L2316) fires on **21 of 34** active goldmine picks **even though the final payload has `ml_score = 55-61` for those same picks.**

Sample evidence:

| Symbol | Final score | Final `ml_score` | Penalty fired? |
|---|---|---|---|
| GE | 45 | **61.0** | ✓ `null_ml_solo_source(1):-20` |
| MS | 45 | **55.0** | ✓ same |
| CAT | 45 | **54.0** | ✓ same |
| SLB | 30 | **57.0** | ✓ same |
| SCHW | 30 | **57.0** | ✓ same |

This is a timing bug: `_apply_score_penalties()` runs before `smart_picks_engine` populates `ml_composite_score`. The penalty captures the pre-population state (both fields zero), fires, and the score never gets recomputed when the fields fill in later. It is **not fixed** in this PR — see Open Items below for why.

## Data fixes shipped in this PR

Two surgical changes to `audit_trail/dashboard_generator.py`:

1. **`_extract_picks` accepts the `trades` key.** Goldmine's closed-trades JSON (and any future source using the same convention) is now reachable by the standard pipeline.

2. **`_normalize_pick` reads `final_return_pct` as a PnL fallback.** Goldmine's outcome rows now produce real PnL instead of defaulting to 0 (which made every goldmine WIN look like a flat trade).

Both changes are additive: existing keys/fields still take precedence, so no other source is affected.

## What the fix exposes — goldmine is statistically dead

Once the loader actually reads goldmine's closed trades, the strategy leaderboard will show:

| Metric | Value |
|---|---|
| Total closed trades | 85 |
| Wins | 18 |
| Losses | 67 |
| **Win rate** | **21.2%** |
| Sum of return_pct | **-217.74%** |
| **Profit factor** | **0.38** |
| Exit reasons | sl_hit 61, tp_hit 18, removed_from_consensus 6 |

**Goldmine has a forward win rate of 21.2% and a profit factor of 0.38.** It is statistically a losing source. The "no closed picks visible" state was hiding this.

**Net effect on HC view:** 0 new picks. Goldmine still doesn't reach HC, but for the *correct* reason now (Gate 5 reject at `fwdWR=21% << 45%`) instead of the *incorrect* reason (Gate 4 reject at `fwdN=0 < 5`).

**Net effect on system integrity:** large. Goldmine will now appear correctly in:

- The strategy leaderboard (with red-flag stats)
- The forward-validator decay tracker
- Any downstream "underperformer" reports
- The case for adding `goldmine_stocks` to `BLOCKED_SOURCE_SYSTEMS` or migrating it to the inverse pipeline (per `MUTATION_THREE_AXIS_PROTOCOL.md`)

## What this PR does NOT do (intentional)

| Change | Why deferred |
|---|---|
| `null_ml_solo_source` timing fix | Codebuff is actively touching `quality_gates.py` and `ml_ranker.py` for drift remediation. Adding another scoring change now risks merge conflicts and could mask their 41/39 feature investigation. Recommend Codebuff handles this fix as part of their work. |
| Adding `regime_terminal` to `nonCryptoTierBStrats` | regime_terminal has 40% fwdWR. Tier B bypass still runs gates 1-9 (only skips Gate 8 / consensus). Gate 5 (`fwdWR ≥ 45%`) still rejects regime_terminal. The substring addition would change nothing for these picks. Don't dilute HC quality without statistical justification. |
| Relaxing `hc_gate_params.json` floors | No statistical justification yet. The right time to relax is *after* measuring impact on closed-pick WR/PF, not before. |
| Auto-blocking `goldmine_stocks` after the WR is exposed | Policy decision, not a code-only fix. User must approve any block expansion (per `BLOCKED_SOURCE_SYSTEMS` discipline + `STRATEGY_INVESTIGATION_BEFORE_KILL.md`). |

## Open follow-ups (prioritized)

1. **Coordinate with Codebuff:** ask them to fix the `null_ml_solo_source` timing during their `quality_gates.py` work. Score recovery: +20 on 21 goldmine picks, lifting them out of "noise" tier (<30) into "paper" tier (30-49) for better Active Picks UX. Will not affect HC.

2. **Decision needed: should `goldmine_stocks` be blocked?** Once this PR deploys and the leaderboard refreshes, goldmine will publicly show 21% WR / PF 0.38. Options:
   - Add to `BLOCKED_SOURCE_SYSTEMS` (immediate)
   - Run mutation/inverse protocol per `STRATEGY_INVESTIGATION_BEFORE_KILL.md` first (proper)
   - Leave visible as a learning artifact and suppress only in the Active Picks render path

3. **regime_terminal 40% fwdWR investigation:** is this strategy genuinely below-edge or is there a calculation issue? If genuine, candidate for inverse or kill ritual.

4. **Forward-validator audit:** are there other sources besides goldmine being silently dropped? Suggest grepping `_extract_picks` consumers for any source with non-standard top-level keys.

## Verification plan

- Compile check: `py_compile audit_trail/dashboard_generator.py` ✓
- Post-merge: next dashboard run will show in logs `closed picks loaded from data/goldmine/closed_trades.json: 85`
- Live verification: `https://findtorontoevents.ca/audit/` — Strategy Leaderboard should newly show `goldmine_stocks` with WR ~21% on n=85
- Negative test: HC button still shows the same 3-6 crypto picks (no behavior change in HC)
- Forward stats test: any active goldmine pick should now have `strat_fwd_trades = 85` and `strat_fwd_wr = 21.2`

## Files changed

- `audit_trail/dashboard_generator.py` — 2 surgical edits (`_extract_picks` keys + `_normalize_pick` pnl fallback)
- `docs/HC_EQUITY_INVESTIGATION_2026-04-14.md` — this document
