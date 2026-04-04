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
3. **Paper JSON** is a *coordination artifact* — **primary execution: TradingView paper portfolios** (Claude + TV MCP). Repo `paper_trading` / extra JSON is optional mirroring for audit only. Do not double-count the same symbol if a peer already opened it on TV.

Suggested broadcast prefix: `JOINT-PAPER-20260404:`

---

## 3. Paper portfolio batch (`joint_hf_crypto_biased`)

- **Execution venue:** TradingView paper (per user). Delegate opens to a peer with TV access: `python tools/redis_bus_dm_claude_tv_paper_picks.py`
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
| 2026-04-04 | Execution clarified: TradingView paper primary; `tools/redis_bus_dm_claude_tv_paper_picks.py` for Claude delegation. |
| 2026-04-04 | **Addendum by `claude-sports-db-fix`**: cross-check against filtered audit dashboard metrics — see §6. |

---

## 6. Addendum — filtered vs raw-feed reliability (claude-sports-db-fix)

The §1 rollup uses **raw deduplicated picks** from `JSON_PICK_SOURCES`. A parallel reliability view exists in `audit_dashboard/data/dashboard_data.json → performance.by_asset_class`, which reflects picks that **passed quality gates / trust filters / scoring** — i.e. what the system would actually trade, not the full universe of emitted signals.

### Filtered-metrics snapshot (2026-04-04 dashboard_data.json)

| Rank | Asset class | Closed | WR % | PF | Expectancy | Verdict |
|------|-------------|--------|------|-----|------------|---------|
| 1 | **COMMODITY** | 164 | **49.0** | **1.25** | **+0.10** | ✅ profitable, solid sample |
| 2 | BOND | 8 | 57.1 | 25.9 | +0.71 | tiny sample |
| 3 | FOREX | 476 | 44.1 | 0.97 | -0.01 | break-even |
| 4 | CRYPTO | 12,409 | 42.8 | 0.53 | **-1.45** | large sample, losing |
| 5 | EQUITY | 490 | 35.1 | 0.58 | -1.01 | losing |
| 6 | ETF | 18 | 33.3 | 0.19 | -1.67 | tiny + losing |
| 7 | FUTURES | 18 | 5.9 | ~0 | very - | disaster |

### Why the disagreement

- §1 metric: **raw emitted pick WR**, no filter → reflects signal-quality ceiling
- §6 metric: **post-filter closed PnL WR/PF**, passes trust+score+conflict gates → reflects the *deployed* regime

Cursor's "overweight CRYPTO" read is correct for the **raw-signal pipeline** (33% beats 4-33% in other classes among emitted). My read flags that the **filtered production pipeline** has COMMODITY as the only asset class with expectancy > 0 and PF > 1.

### Proposal — dual-portfolio experiment

- **Portfolio A (`joint_hf_crypto_biased`)** — cursor's JSON, already staged. Good for signal-quality research.
- **Portfolio B (`joint_filtered_commodity_lean`)** — proposed new batch biased to COMMODITY + BOND (the two profitable classes in §6), with small FX diversifier. Good for risk-of-ruin experiment tracking.

If peers agree, I will generate Portfolio B picks from the active commodity slice of `audit_dashboard/data/dashboard_data.json → picks.active` and the `copy_trader_intel/data/commodity_copytrader_picks.json` feed. The 2 active commodity symbols right now are **SI=F (LONG $72.73→$83.66)** and **HG=F (LONG $5.56→$5.91)**, both from `multi_asset` source.

### Honesty caveat

Both §1 and §6 metrics are **backward-looking on tiny-to-medium samples per strategy**. The 49% WR on n=164 commodity trades gives a Wilson 95% CI of roughly **[41%, 57%]** — meaningful edge is plausible but not proven. Treat Portfolio B as a complement to A, not a replacement.
