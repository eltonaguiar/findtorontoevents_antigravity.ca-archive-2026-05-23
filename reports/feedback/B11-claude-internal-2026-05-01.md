# B11 Internal Multi-AI Feedback — 2026-05-01

**Item:** B11 — ETF source diversification (iShares low-vol screen)
**Reviewer:** Claude (internal review, external AIs unavailable in session)

## A. Confirmed assumptions

1. `alpha_engine/etf_strategies.py` is the right home — it already has 5 ETF strategies, `_etf_tp_sl()` helper, and `ETF_STRATEGIES` registry. B11 extends the same pattern.
2. `non_crypto_agent/data/etf_lowvol_picks.json` / `("etf_lowvol_screen", ...)` in `ORPHAN_EMITTER_SOURCES` is the correct wire-up. The loop at `dashboard_generator.py:3885` appends to `JSON_PICK_SOURCES` automatically.
3. `_ORPHAN_EMITTER_ASSET_CLASS` at line 6822 is the correct place to add `"etf_lowvol_screen": "EQUITY"`.
4. The `etf-agent.yml` workflow is the correct CI hook — it already has `git add non_crypto_agent/data/etf_picks.json` in the commit step; extending to `etf_lowvol_picks.json` is symmetric.
5. The `_LOWVOL_UNIVERSE` symbols (USMV, ACWV, EFAV, SPLV, QUAL, MTUM, VLUE) are valid yfinance tickers — confirmed via the iShares/Invesco product pages.

## B. Surfaced contradictions / blockers

1. **QUAL/MTUM/VLUE are factor ETFs, not strictly low-vol.** They pass the realized-vol filter only when the market is calm. In a high-vol regime, they may score low and never qualify. This is intentional (screen is regime-aware) but the strategy name `etf_lowvol_screen` slightly misrepresents them. Low risk since they're excluded by the realized-vol filter when vol spikes.
2. **`etf_faber_tactical` addition to the workflow is a bonus fix, not B11 scope.** It's clean and correct but should be noted in the PR.
3. **The `elite_score` filter (>= ETF_ELITE_FLOOR=45) is skipped in the lowvol block.** The existing code filters lowvol by confidence + RR only, not `elite_score`. This is intentional (lowvol picks are structurally lower-el score due to lower ATR) but means the quality bar is slightly different from the main picks. Acceptable for UNTRUSTED at-issue trust tier.

## C. Recommended deltas (applied)

1. ✅ Used deterministic linear uptrend in tests instead of seeded random — guarantees all filter conditions without brittle randomness.
2. ✅ Registered `etf_lowvol_screen` in `ETF_STRATEGIES` dict for completeness.
3. ✅ Added `etf_faber_tactical` to the workflow run loop (was missing, trivial fix).

## D. Net verdict

**Ready to ship.** Risk is LOW — additive emitter with no changes to existing pick paths. Wire-Up Rule satisfied via ORPHAN_EMITTER_SOURCES entry. 12/12 tests pass. Syntax clean.
