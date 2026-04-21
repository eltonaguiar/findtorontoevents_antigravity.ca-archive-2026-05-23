# Skill-vs-Luck Statistical Filter — Findings + Polymarket Integration Path

**Author:** Claude Opus 4.7 (1M context)
**Date:** 2026-04-21
**Status:** EXPERIMENTAL. No production files changed.
**Branch:** `exp/skill-vs-luck-polymarket`

---

## Ask (from user)

> analyze polymarket wallets and find people whose edge isn't luck. then integrate.

## What was built

1. **`tools/skill_vs_luck_filter.py`** — asset-class-agnostic statistical filter that takes a trader's per-trade return series and classifies them as **skill-verified** or **not** using three gates:
   - **Sample size**: n ≥ min_n (default 30)
   - **Bonferroni-corrected z-score**: mean return significantly > 0 at α / n_traders_tested
   - **Deflated Sharpe Ratio** (Bailey-Prado 2014): accounts for skew, kurtosis, sample size, and multiple-testing selection bias. DSR > 0.95 required.

2. **`tools/polymarket_wallet_fetcher.py`** — skeleton fetcher that pulls trade history from `gamma-api.polymarket.com` and `data-api.polymarket.com` per-wallet, maps trades to per-trade returns using resolved outcomes.

3. **`tests/test_skill_vs_luck_filter.py`** — 13 unit tests, all passing.

## Polymarket integration: what's possible vs blocked

**Works now (probed and verified):**
- `gamma-api.polymarket.com/markets?limit=N` — market metadata + resolution outcomes ✓
- `data-api.polymarket.com/positions?user=0x...` — per-wallet positions ✓
- `data-api.polymarket.com/activity?user=0x...` — per-wallet trade history ✓

**Blocked: wallet-discovery at scale.** There is **no public Polymarket leaderboard endpoint** — probed `/leaderboard`, `/rankings`, `/top`, `/pnl/top`, `/users/top`, all return 404. So top-wallet discovery requires one of:
1. Polymarket subgraph on The Graph (requires a Graph API key)
2. Dune Analytics query (requires Dune subscription or a public shared dashboard)
3. Scraping `polymarket.com/leaderboard` UI page (brittle)
4. Onchain Polygon indexing of the CTF exchange contract trade events

The fetcher skeleton works in **seed-list mode**: given a list of wallet addresses, it produces per-trade returns for each. Finding the top wallets first requires one of the four options above — that's a separate engineering task (~1 day) and out of scope for this PR.

## Key finding: applied to our OWN data

Ran the filter against:
- **174 distinct strategies** in `dashboard_payload.json::recent_closed` (grouping by `strategy` field)
- **37 distinct source-systems** (copy-trader proxy, grouping by `source_system` field)

**Result: ZERO strategies and ZERO source-systems pass all three skill-verification gates.**

### Why

At 174 strategies tested, Bonferroni floor = 0.05 / 174 = **0.000287**. To pass, a strategy needs a 2-sided z-test p-value below that. Only extreme-confidence results qualify.

Source-systems breakdown (37 tested, Bonferroni floor 0.00135):
- 14 pass sample size (n ≥ 30)
- 1 passes Bonferroni (just barely: `mega_mutation` with n=10 fails sample size)
- 0 pass Deflated Sharpe

Top unverified candidates (most-plausible-but-unconfirmed skill):

| Source / Strategy | n | cum PnL | z | DSR | Status |
|---|---|---|---|---|---|
| `kimi_riseoftheclaw` | 271 | +175.5% | 2.51 | 0.000 | closest to skill-verified; p≈0.012 vs 0.00135 bar |
| `stocks_competition` | 173 | +82.9% | 1.51 | 0.000 | n large enough, Sharpe too thin |
| `multi_asset_copytrader` | 960 | +44.4% | 1.64 | 0.000 | biggest sample, thinnest edge (SR 0.053/trade) |
| `baby_strats_forward` | 142 | +16.8% | 1.50 | 0.000 | within our incubator — n growing |
| `alpha_engine` | 507 | +31.9% | 1.14 | 0.000 | positive but too diffuse |
| `mega_mutation` | 10 | +45.0% | 7.54 | 0.616 | very high z but n=10 → needs more data |

Observed positive cum PnL across several months doesn't meet the strict skill-verification bar. **This is not a claim that these strategies are random** — it says the available data doesn't yet distinguish them from random at standard academic-grade rigor.

## Implications for production picks

This is actionable in three ways:

### 1. Graduation policy for `baby_strats_forward` → promoted strategies

When considering which baby strategies get promoted to the main active book, use the skill-vs-luck filter as a gate. Current winners with n<30 should NOT be promoted on raw PnL alone — they need n ≥ 30 AND Bonferroni p-value < α/N_tested AND DSR ≥ 0.95. This closes a common pipeline failure mode where early-lucky strategies get promoted and then regress.

### 2. Anti-overfitting guard for mutation proposals

Cycle 8/9 perf-review proposes DNA mutations per `MUTATION_THREE_AXIS_PROTOCOL.md`. When backtesting variants (parameter sweep / regime gate / inverse), each variant counts as a trial. With 3 axes × multiple sweep values × ~15 mutation candidates, we're easily testing 100+ variants. **Bonferroni-corrected acceptance at N=100 requires each variant's p-value below 0.0005.** Without this correction, promoted variants will disproportionately be noise winners.

### 3. Copy-trader portfolio construction

Instead of emitting picks from every source_system equally, weight them by their skill-verification state. Source-systems at DSR ≥ 0.9 get full weight; DSR 0.5-0.9 get half; DSR < 0.5 get capital haircut until more data accumulates. This is a direct path to a genuinely hedge-fund-grade pick feed.

## Polymarket-specific integration (follow-up)

Once wallet discovery is solved (via subgraph or Dune), the next integration hook is:

### A. BTC/ETH-denominated prediction market prices → sentiment signal

For each resolved Polymarket question about BTC or ETH (e.g., "BTC > $X by date Y"), compute: `implied_probability = current_ask_price`. Feed as an **additional signal into the sentiment agent** of the AutoHedge committee (PR #298). If Polymarket implies 70% probability of BTC up by month-end but our sentiment agent's crypto regime says BEAR, that's a conflict worth down-weighting.

### B. Skill-verified Polymarket wallets → proxy for informed flow

If we identify the top 20 Polymarket wallets whose edge is statistically verified, their recent BETS on BTC/ETH questions become a signal. Wallets who were +300% cum, n≥100, DSR 0.95+ are likely proxies for informed flow (insiders, quant funds with crypto desks). Cross-check their positioning against our active direction signal.

### C. Wallet-to-Polygon-crypto-wallet linkage (most speculative)

If a skill-verified Polymarket wallet also trades crypto on-chain (same Polygon address, or linked via chain-abstraction tooling), their crypto moves become directly copy-trade-able. This requires on-chain analytics tooling (Nansen, Arkham, or Etherscan + Polygonscan scraping) that we don't currently have.

## Files in this PR

- `tools/skill_vs_luck_filter.py` — 220 LOC, Bonferroni + Deflated Sharpe filter
- `tools/polymarket_wallet_fetcher.py` — 150 LOC, public-API fetcher skeleton
- `tests/test_skill_vs_luck_filter.py` — 13 unit tests, all pass
- `updates/2026-04-21-skill-vs-luck-polymarket-research.md` — this report

No production files modified. `audit_trail/quality_gates.py` untouched. Acceptance = engineer review of the "zero verified" finding and decision on whether to:
1. Wire the filter into `baby_strats_forward` graduation policy
2. Add Bonferroni correction to `walk_forward_backtester.py` (this would make PR #293 redundant/resolved)
3. Invest in a Polymarket subgraph/Dune integration for wallet discovery

## Reproduce

```bash
# Unit tests (13/13 pass)
python -m unittest tests.test_skill_vs_luck_filter -v

# Apply to our strategies
python tools/skill_vs_luck_filter.py --source our_strategies --min-n 30

# Apply to copy-trader proxy (source_systems)
python tools/skill_vs_luck_filter.py --source our_copy_traders --min-n 30

# Apply to Polymarket wallets (seed-list mode)
python tools/polymarket_wallet_fetcher.py --wallets 0xabc... 0xdef...
```

## Caveats

- **Deflated Sharpe pathology:** the Bailey-Prado formula's variance denominator can go negative when excess kurtosis < 1 and Sharpe is large (common with our strategies' return distributions). Implementation falls back to the i.i.d. Gaussian approximation `var(SR) = (1 + SR²/2) / (n-1)` in that case. Conservative.
- **Rolling window bias:** `recent_closed` is a rolling sample. Strategies that emit slowly may be underrepresented; strategies that emit a lot may dominate.
- **FORCE_CLOSED picks included:** non_crypto_consensus has n=88 all at pnl=0 — creates a degenerate return distribution. The filter correctly categorizes it as non-skilled but it pollutes the count. Pre-filtering to OPEN→CLOSED picks only would tighten the findings.
