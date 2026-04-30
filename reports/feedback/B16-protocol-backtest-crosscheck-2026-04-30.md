# B16 Multi-AI Feedback — Reviewer: protocol_closed_pick_backtest cross-check
# (Internal cross-check against existing similar tool — tools/protocol_closed_pick_backtest.py)
# Date: 2026-04-30

This review verifies B16 against the existing `tools/protocol_closed_pick_backtest.py`
to ensure B16 is not duplicating existing work, and to surface reuse opportunities.

---

## A. Confirmed Assumptions

1. **`protocol_closed_pick_backtest.py` exists and covers similar ground.** It reads
   `dashboard_data.json:recent_closed`, computes Wilson lb, strategy edge tables,
   and writes to `tools/data/protocol_backtest_report.json`. However, it does NOT
   compute:
   - **After-cost net PnL** (only paper PnL)
   - **Per-strategy capacity** (picks/week)
   - **Symbol concentration** (top-3 share)
   - **Separate daily artifact** written to `reports/`
   So B16 is additive, not duplicative. ✅

2. **B16 uses `universal_resolved_picks.json`** (5000 picks, 2 months back) while
   `protocol_closed_pick_backtest.py` uses `dashboard_data.json:recent_closed`
   (3500 picks, rolling window). The universal resolver's dataset is the more
   authoritative source for historical analysis because it captures ALL resolved
   picks, not just the ones the dashboard chooses to surface.

3. **Wilson lb in `protocol_closed_pick_backtest.py:51`** is a clean stdlib
   implementation. B16 should import it OR copy the same 8-line pattern to keep
   the tool stdlib-only.

4. **Existing test**: `tests/test_data_integrity_wilson.py` covers
   `tools/data_integrity/win_rate_wilson_ci.py`. B16's test file should use the
   same numerical test values for cross-validation.

---

## B. Surfaced Contradictions / Blockers

1. **Two Wilson implementations with slightly different signatures:**
   - `tools/protocol_closed_pick_backtest.py:51` — `wilson_lb(wins, n, z=1.96) → float|None`
   - `audit_trail/guide_band_activation.py:30` — `wilson_lower_bound(wins, n, z=1.96) → float`
   - `tools/data_integrity/win_rate_wilson_ci.py:27` — returns `(lo, hi, width)` tuple
   B16 should use the `wilson_lb` pattern (returns scalar lower bound) to keep
   the output simple.

2. **`alpha_engine` source_system ambiguity** confirmed: `universal_resolved_picks.json`
   shows `alpha_engine` maps to both COMMODITY (via dashboard mapping) and CRYPTO
   (from `_is_alpha_engine_pick()` in the resolver). Must use per-pick symbol-based
   classification.

3. **`pnl_pct` in `universal_resolved_picks.json`** is computed by the resolver from
   exit_price vs entry_price. For CRYPTO margin trades this is gross PnL without
   leverage costs. The after-cost deduction is additive (subtract fixed bps per
   side), which is a conservative estimate but acceptable for a "daily honest read."

---

## C. Recommended Deltas

1. Reuse `wilson_lb` function by copying the 8-line implementation into the new
   tool (keeping it stdlib-only, no import from other tools).
2. Write JSON artifact to `tools/data/forward_edge_audit_latest.json` in addition
   to `reports/forward_edge_audit_<date>.md`, so `dashboard_generator.py` can read
   it without parsing Markdown.
3. The `asset_class_inference` logic: symbol ending in `USDT` → CRYPTO; symbol
   containing `=F` → COMMODITY; `=X` → FOREX; otherwise EQUITY. Add as a
   standalone function `_infer_asset_class(symbol, source_system)`.

---

## D. Net Verdict

**ready-to-ship** — no duplication with existing tools; clear reuse of Wilson lb
pattern; JSON artifact output is the right interface for dashboard_generator.
