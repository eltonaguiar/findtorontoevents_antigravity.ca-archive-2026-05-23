# risk_parity_researcher — HRP degenerate without date-pivoted matrix

_Generated: 2026-05-02T19:05:53.327558+00:00_

**Question:** rp_001 — Does HRP beat equal-weight?

**Result:** Returned [('cta_replicator', 0.8871341733077068), ('multi_asset_copytrader', 0.11253952551212222), ('unknown', 0.000236542617380328), ('quan_engine', 7.275855900872607e-05), ('rapid_fire', 1.7000003781945863e-05)] — exact equal-weight by accident. Per-source-trade-stream representation has near-zero pairwise correlations; HRP needs a date-aligned matrix.

**Wire-up:** in `alpha_engine/regime_position_sizer.py`, build `pd.DataFrame(index=dates, columns=sources, values=daily_pnl)` before calling `hrp_allocate`.

