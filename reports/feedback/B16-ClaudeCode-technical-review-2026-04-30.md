# B16 Multi-AI Feedback — Reviewer: ClaudeCode (autonomous loop technical review)
# Date: 2026-04-30

Prompt used: §5 of `reports/REMAINING_ACTION_ITEMS_2026_04_30.md`, item B16
"Forward-only edge audit + per-strategy capacity report (daily honest readout)"

---

## A. Confirmed Assumptions

1. **`audit_trail/data/universal_resolved_picks.json` exists** (5,000 rows, fields:
   `id, symbol, direction, entry_price, take_profit, stop_loss, timestamp, strategy,
   source_system, exit_price, pnl_pct, exit_reason, status, resolved_at,
   current_price_at_resolve`). This is the right data source for forward-only closed
   picks — all rows are live-emitted (no `_backfilled=true` markers found).

2. **`audit_trail/data/strategy_promotion_log.json` does NOT exist.**
   B16 anticipated this and says "derive from `kill_list_unblocks` history" — but
   that path also does not exist. The correct fallback: treat the **earliest closed
   pick per strategy** as its observation start. Since all picks in
   `universal_resolved_picks.json` are live-system emissions, this is honest.

3. **63 strategies have n ≥ 10 closed picks.** B16's acceptance criterion is met;
   the tool can emit meaningful Wilson lower-bound stats.

4. **Date range: 2026-02-20 → 2026-04-30** (~70 days / 10 weeks). This is
   sufficient to compute picks/week capacity for most strategies.

5. **`asset_class` field absent from most resolved picks** (only 460/5000 have it).
   Use `source_system → asset_class` mapping derived from
   `audit_dashboard/data/dashboard_data.json` recent_closed (33 known mappings).
   For unmapped source systems, classify via symbol pattern:
   `*USDT / BTC / ETH → CRYPTO`, `=F → COMMODITY`, `=X → FOREX`, else `EQUITY`.

6. **Wilson implementation exists** in `tools/protocol_closed_pick_backtest.py:51`
   and `audit_trail/guide_band_activation.py:30` — reuse `tools/` one (stdlib-only).

7. **Transaction cost bps config** does not exist (`tools/data/transaction_costs.json`
   absent). Must create as part of this PR.

---

## B. Surfaced Contradictions / Blockers

1. **No real "promotion date"** — the "forward-only" framing in B16 implies
   filtering to picks emitted AFTER a strategy's promotion. Without the promotion
   log, this degrades to "all closed picks" being forward. This is honest, but
   the report should clearly note "no promotion log; all picks treated as forward-
   tested." Do NOT invent promotion dates.

2. **`source_system` ≠ `asset_class` for `alpha_engine`** — The `alpha_engine`
   source system appears for both CRYPTO and EQUITY picks (and COMMODITY) depending
   on what the alpha_engine emitted at that time. This mapping is not 1:1. The
   best approach: derive asset_class per-symbol (USDT suffix → CRYPTO, etc.) as a
   fallback when source_system is ambiguous.

3. **`pnl_pct` represents raw paper PnL** (from the resolver's price-check). After-
   cost net = `pnl_pct - cost_bps/100`. For a losing trade `pnl_pct = -1.91%`,
   after-cost = `-1.91% - 0.30% = -2.21%`. The sign doesn't flip; costs make it
   worse. This is straightforward.

4. **`dashboard_generator.py` integration** (adding `picks.forward_edge_audit`
   section) should be **scoped to reading the artifact JSON** only, not re-computing.
   The tool writes `tools/data/forward_edge_audit_latest.json`; the generator loads
   it. This avoids running expensive analysis inside the dashboard cron.

5. **Wire-Up Rule check:** `tools/forward_edge_audit.py` is a new tool. The
   dashboard_generator integration (reading the artifact) IS the production caller
   — it surfaces the data in the `/audit` payload. The PR should include at least
   a stub `picks.forward_edge_audit` key in the generator that loads the artifact,
   even if the template rendering panel is deferred to B17.

---

## C. Recommended Deltas to the Action-Item Doc

1. Clarify that "forward-only" = "all resolved picks" (no promotion log exists;
   note this in the tool output).
2. Add `tools/data/transaction_costs.json` to the files list.
3. Add "derive asset_class from symbol pattern when source_system is ambiguous"
   as implementation note.
4. Dashboard generator integration: scope to JSON load + `picks.forward_edge_audit`
   key stub. Full rendering panel goes to B17.
5. Test plan: extend `tests/test_protocol_closed_pick_backtest.py` for Wilson lb
   math (already has `wilson_lb` function). New test file only for tool-specific
   schema validation and cost-deduction math.

---

## D. Net Verdict

**ready-to-ship** — all data sources confirmed, Wilson implementation exists for
reuse, transaction_costs.json is straightforward to create, and the fallback for
missing promotion log is sound. Dashboard integration stub is low-risk. Tests are
scoped to unit math and artifact schema (no live data dependency).

Risk is LOW as stated: read-only analytics, no scoring/gating changes.
