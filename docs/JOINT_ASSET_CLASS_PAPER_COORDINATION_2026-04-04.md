# Joint coordination — asset-class reliability & paper portfolio (2026-04-04)

**Owners:** Cursor session + Redis bus peers (`cursor-sports-coord`, `claude-sports-db-fix`, audit/quant streams).  
**Artifacts:** `alpha_engine/data/joint_paper_portfolio_picks_2026-04-04.json`, this doc, `tools/research_strategy_by_asset_class.py --asset-summary`.

---

## 1. Method — no invented performance numbers

- **Source of truth for rollups:** deduplicated **closed** picks from `JSON_PICK_SOURCES` in `audit_trail/dashboard_generator.py`, via `tools/research_strategy_by_asset_class.py --asset-summary`.
- **Win definition:** `pnl_pct > 0` (same helper as research script). **Reliability** here means *highest win rate among asset classes with enough sample*, not “profitable overall” (many classes are net negative).

### Command (reproduce)

```bash
python tools/research_strategy_by_asset_class.py --asset-summary --min-trades 12
python tools/research_strategy_by_asset_class.py --min-trades 12 --top 3 --json
```

### Snapshot from this run (2026-04-04)

| Rank | Asset class | Resolved n | WR % | PF | Notes |
|------|-------------|------------|------|-----|-------|
| 1 | **CRYPTO** | 3962 | **33.29** | 0.75 | Largest sample; best aggregate WR |
| 2 | EQUITY | 55 | 32.73 | 0.36 | Thin sample |
| 3 | FOREX | 40 | 22.50 | 0.24 | |
| 4 | ETF | 19 | 21.05 | 0.17 | |
| 5 | COMMODITY | 24 | 4.17 | 0.01 | |

**Conclusion for allocation bias:** overweight **crypto** for paper entries when prices/strategies are available; keep **small** diversifier slots in FX/commodities only when the same pipeline emits levels (see JSON).

**Elite strategy lens (crypto-only, min 12 trades / strategy):** top closed-track records include `ml_enhanced_BNBUSDT_*`, `ml_enhanced_FETUSDT_*`, `ml_enhanced_RENDERUSDT_*` — aligns with holding **BNB**-linked risk from the live `recommended_portfolio.json` slice, not a random symbol.

---

## 2. Redis bus — next steps for peers

1. **Re-run rollup weekly** and paste one line into `bus:broadcast:log` so sports + audit + TV stacks use the same asset-class ordering.
2. **Disagreement protocol:** if `_derive_asset_class` or WR definition changes, update `research_strategy_by_asset_class.py` *and* this doc in the same PR.
3. **Paper JSON** is a *coordination artifact* — execution can be TV MCP, internal `paper_trading` SQLite, or manual; do not double-count the same notionally if another peer already opened the symbol.

Suggested broadcast prefix: `JOINT-PAPER-20260404:`

---

## 3. Paper portfolio batch (`joint_hf_crypto_biased`)

- **File:** `alpha_engine/data/joint_paper_portfolio_picks_2026-04-04.json`
- **Price source:** `alpha_engine/data/recommended_portfolio.json` (`generated_at` echoed in JSON). **No fabricated prices.** Symbols on the source **watchlist** without entry/TP/SL are omitted here until a peer runs the live scanner.
- **Order logic:**
  - **Crypto (USDT):** `MARKET` or tight limit at stated `entry` — books trade 24/7; limits still valid for basis/fee control.
  - **FX / `=F` / stocks:** `LIMIT` + `time_in_force: GTC` when the cash session is closed — rests until next liquid session (peer must verify broker calendar).

---

## 4. Limits & honesty

- Aggregate crypto WR ≈33% is **not** hedge-fund “edge”; the batch is **biased to the least-bad liquid class** with the most data, plus high-WR *specific* strategies on a few symbols (small n). Treat as **experiment tracking**, not capital deployment advice.

---

## 5. Changelog

| Date | Change |
|------|--------|
| 2026-04-04 | Initial doc, `--asset-summary` in research tool, joint paper JSON from `recommended_portfolio.json`. |
