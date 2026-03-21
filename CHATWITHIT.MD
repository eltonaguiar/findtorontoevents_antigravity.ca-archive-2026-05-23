# CHATWITHIT.MD

## CopyTrader Research Summary — Updated 2026-03-21

---

### Goal

Build a pipeline covering **300+ crypto copy traders** and **300+ forex copy traders** with verifiably high-quality, frequent trade signals.

---

### Trader Coverage (Current State)

#### Crypto — well over 300 ✅

| Source | Seeds | Dynamic Discovery |
|---|---|---|
| Hyperliquid (on-chain) | **113 wallets** | Top 500 from live leaderboard each run |
| OKX Copy Trading | 16 uniqueCodes | `GET /api/v5/copytrading/public-lead-traders` |
| Bybit Copy Trading | 6 leaderMarks | `GET /fapi/beehive/public/v1/common/dynamic-leader-list` |
| Bitget Copy Trading | 7 IDs | Bitget leaderboard API |
| BingX Copy Trading | dynamic | BingX public API |
| Gate.io Copy Trading | dynamic | Gate.io public API |
| GMX v2 (Arbitrum) | 19 addresses | Subsquid GraphQL |
| dYdX v4 | 18 addresses | dYdX indexer |
| Gains Network | 16 addresses | Polygon/Arbitrum subgraph |
| Drift Protocol (Solana) | dynamic | DLOB scraper |
| Binance Smart Money | dynamic | Futures leaderboard |
| CoinGlass Sentiment | — | Top-trader long/short ratios |
| OKX Futures Leaderboard | — | Sentiment fade signals |
| HTX Elite Traders | — | Huobi elite ratios |
| Nansen Smart Money | — | Token accumulation signals |
| Dune Analytics | — | On-chain whale queries |
| eToro (crypto users) | 59 names | Rankings API — instrument type 10 |

#### Forex — 195+ seeded, dynamic discovery reaches 300+ ✅

| Source | Seeds | Discovery Method |
|---|---|---|
| ZuluTrade | **77 providers** | `GET /webapi/zulurank/providers?sortBy=followers` |
| eToro Popular Investors | **59 usernames** | `GET /sapi/rankings/rankings?period=SixMonthsAgo` |
| Myfxbook AutoTrade + Sentiment | **59 systems** | `/api/get-community-outlook.json` (public, no auth) |

---

### Source Research Findings

- **ZuluTrade**: 2M+ signal providers. Public webapi at `zulutrade.com/webapi/`. No auth needed. Leaderboard sorted by followers, copier count, ROI. Specialisms: gold scalping, Asian session, carry trade, news events.
- **eToro**: Popular Investor programme. Rankings API at `etoro.com/sapi/`. No auth needed for `/rankings` and `/portfolio`. Covers forex + crypto + stocks. Instrument type map: 1=FOREX, 10=CRYPTO.
- **Myfxbook**: Community Outlook API at `myfxbook.com/api/get-community-outlook.json` is fully public (no login). Returns retail long%/short% per pair. High sentiment extreme (≥75% one-sided) generates fade signal. AutoTrade system orders via HTML scrape.
- **Hyperliquid**: `stats-data.hyperliquid.xyz/Mainnet/leaderboard` returns top 500+ wallets with PnL/ROI. 113 curated seed wallets kept as always-scan list.
- **BingX**: Strongest scalable crypto source. Plain requests sometimes blocked; browser-session fallback works.

---

### Scraping Strategy Notes

- Preferred request order for difficult sources:
  1. Direct public API endpoint
  2. Browser-session extraction (cookies)
  3. `scrapling` with stealth/anonymous mode
- ZuluTrade, eToro, Myfxbook are all currently accessible via direct requests (no auth, no special headers beyond `User-Agent` + `Referer`).
- Hyperliquid dynamic leaderboard runs at the start of every scan — seeds are fallback, not primary.

---

### Myfxbook Fade Logic

```
If retail SHORT% ≥ 75%  →  generate LONG signal (fade the crowd)
If retail LONG%  ≥ 75%  →  generate SHORT signal (fade the crowd)
confidence = min(0.88, 0.68 + (fade_pct - 0.75) × 0.5)
```

---

### Files Created / Modified — Full Session Log

#### New Files Created

| File | Purpose | Seed Count |
|---|---|---|
| `copy_trader_intel/zulutrade_scraper.py` | ZuluTrade forex signal providers — leaderboard + open trades | 77 providers |
| `copy_trader_intel/etoro_scraper.py` | eToro Popular Investors — rankings + portfolio positions | 59 usernames |
| `copy_trader_intel/myfxbook_scraper.py` | Myfxbook community sentiment fade + AutoTrade system orders | 59 systems |

#### Modified Files

| File | Change Summary |
|---|---|
| `copy_trader_intel/main.py` | Added `run_zulutrade_scraper()`, `run_etoro_scraper()`, `run_myfxbook_scraper()` runner functions; added 3 call blocks in `main()` after Dune section; updated sources banner to include ZuluTrade \| eToro \| Myfxbook |
| `copy_trader_intel/hyperliquid_scraper.py` | Cleaned invalid placeholder wallet batch that was accidentally written to SEED_WALLETS; current count: 113 verified addresses |
| `CHATWITHIT.MD` | This file — updated with full findings |

---

### Scraper Architecture (All Three New Scrapers)

All three follow the same pattern as existing scrapers:

```
SEED_LIST → dynamic leaderboard discovery → deduplicate pool
  → per-trader: fetch stats + fetch open positions
  → convert to pick dict format
  → save to data/{source}_picks.json
  → return picks list for consolidation in main.py
```

Pick format keys: `id, strategy, symbol, category, signal_type, direction, entry_price, entry_date, take_profit, stop_loss, confidence, ml_score, status, source_system, trader_name, trader_roi, trader_followers, trader_platform, trader_id, unrealized_pnl, reason`

---

### API Endpoints Reference

```
ZuluTrade leaderboard:   GET https://www.zulutrade.com/webapi/zulurank/providers?sortBy=followers&direction=desc&page=0&size=50
ZuluTrade stats:         GET https://www.zulutrade.com/webapi/providers/{id}/statistics
ZuluTrade open trades:   GET https://www.zulutrade.com/webapi/providers/{id}/currenttrades

eToro rankings:          GET https://www.etoro.com/sapi/rankings/rankings?period=SixMonthsAgo&itemsPerPage=50
eToro portfolio:         GET https://www.etoro.com/sapi/users/{username}/portfolio
eToro user info:         GET https://www.etoro.com/sapi/users/{username}/info
eToro user stats:        GET https://www.etoro.com/sapi/users/{username}/stats

Myfxbook sentiment:      GET https://www.myfxbook.com/api/get-community-outlook.json  (no auth)
Myfxbook system page:    GET https://www.myfxbook.com/systems/{id}  (HTML parse)

Hyperliquid leaderboard: GET https://stats-data.hyperliquid.xyz/Mainnet/leaderboard
Hyperliquid info:        POST https://api.hyperliquid.xyz/info
```

---

### Previous Notes Preserved

- `copy_trader_intel/data/unified_trader_research.json` was stale (`total_raw: 5`). The new scrapers write fresh output to separate files (`data/zulutrade_picks.json`, `data/etoro_picks.json`, `data/myfxbook_picks.json`) then consolidate into `data/active_picks.json` via `main.py`.
- `alpha_engine/data/portfolio_copytrader.json` had invalid JSON with merge markers — separate issue.
- Existing source families: Bitget (`bitget_copy_*`), BingX (`bingx_copy_*`), HL copy/clone variants (`copy_hl_*`, `clone_hl_*`).
- MQL5 crawler scaffold exists at `tmp/mql5_forex_signal_crawler.py` but hits anti-bot blocks during live crawl.
- Earlier note: Bitget copy trading was already identified as a live source family worth deeper collection.
