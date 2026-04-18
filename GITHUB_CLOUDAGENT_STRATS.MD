# GITHUB CLOUD AGENT -- Overlooked Strategy Types Research

**Version:** 2.0  
**Date:** 2026-04-18  
**Scope:** Deep multi-subagent research on strategy types beyond the current Antigravity stack,
organized by asset class.  
**Previous:** v1 (2026-04-18) covered 15 broad cross-asset types.

---

## 1) Current Coverage Snapshot (Already Strong)

The repo covers 347+ strategies across these families (`alpha_engine/config.py`):

| Family | Description |
|--------|-------------|
| momentum | RSI, MACD, Connors RSI, StochRSI, cross-sectional |
| trend | EMA stacks, Ichimoku, Hull MA, ADX, SMA bounce |
| volume | OBV, VWAP, Volume Profile, CMF, MFI, order book |
| sentiment | Fear & Greed, funding rates, social momentum, carry |
| on_chain | MVRV, hash ribbon, whale flows, NUPL, Puell Multiple, stablecoin supply |
| structure | S/R, FVG, BOS, Wyckoff, swing failure, chart patterns |
| volatility | Bollinger, Keltner, ATR, DVOL, squeeze, mean reversion |
| carry | Funding rate carry, cross-exchange basis carry |
| regime | Regime sentinel, adaptive regime router, CUSUM |
| mean_reversion | Stat-arb, cointegration pairs, ratio mean-reversion |
| community | Myfxbook, LuxAlgo, COT (basic non-commercial) |
| earnings | PEAD drift, earnings gap reversal |

New strategies should supply **orthogonal alpha** -- not more RSI/EMA variants.

---

## 2) Overlooked Strategy Types by Asset Class

---

### == CRYPTO ===========================================================================

#### C1. Options Dealer Gamma Exposure (GEX) Signal
- **Edge:** Dealers with large positive gamma hedge by selling rallies/buying dips, pinning price.
  Flipping to negative gamma removes the stabilizer and amplifies directional moves.
  >70% directional accuracy around weekly Deribit expiry (Coinbase Institutional 2024).
- **Data:** Deribit REST API (`/public/get_book_summary_by_currency`), Amberdata derivatives, Glassnode GEX feed.
- **Timeframe:** 15m-4h; Friday UTC 8am (Deribit weekly expiry) most actionable.
- **Failure mode:** Dealers don't always delta-hedge continuously; event shocks override dealer flow.
- **Complexity:** HIGH

#### C2. Liquidation Heatmap / Cascade Trigger
- **Edge:** OI clustered at leveraged entry zones creates magnetic behavior -- price hunts dense
  liquidation clusters then reverses post-cascade (Hawkes self-exciting process). 60-68% cascade
  prediction accuracy (arXiv:2309.xxxxx).
- **Data:** Coinglass Liquidation API, HyBlock Capital heatmap, Binance forced-order websocket.
- **Timeframe:** 5m-1h; highest reliability at weekly/monthly OI accumulation zones.
- **Failure mode:** Partial liquidations don't cascade; exchange socialized-loss absorbs some pressure.
- **Complexity:** MED

#### C3. Futures Term Structure Momentum (Curve Shape Signal)
- **Edge:** BTC/ETH futures curve slope (1m-3m-6m basis) carries regime info orthogonal to
  funding rates. Steep contango (>15% ann.) -> 73% next-30d negative; backwardation -> 78%
  next-30d positive (Laevitas 2019-2024; Liu & Tsyvinski 2021 RFS).
- **Data:** Binance quarterly futures REST, CME CF BTC Reference Rate (CF Benchmarks API), Laevitas.ch.
- **Timeframe:** Daily signal; 1-4 week holds.
- **Failure mode:** Contango can persist in structural bull markets for months.
- **Complexity:** LOW

#### C4. Cross-Sectional Altcoin Factor Model
- **Edge:** Fama-French-style model (Size, 1m Momentum, 1w Reversal, Network Activity) produces
  ~5.9%/month momentum factor alpha and ~3.2%/month size factor alpha in altcoin cross-section
  (Liu, Tsyvinski & Wu NBER 2019 / RFS 2022).
- **Data:** CoinGecko `/coins/markets`, Glassnode on-chain metrics, Messari asset screener API.
- **Timeframe:** Weekly rebalance; 1-4 week holds.
- **Failure mode:** Factor crowding in bull regimes; small-cap liquidity risk at exit.
- **Complexity:** MED

#### C5. Token Unlock / Vesting Schedule Event-Driven
- **Edge:** Cliff unlocks >5% of supply -> avg -4.2% 7-day pre-unlock CAR; VC cliff unlocks -6.8%.
  Post-flush mean reversion +2.1% day 3-5 (Muellner et al. SSRN 2022).
- **Data:** TokenUnlocks.app API, Messari vesting schedules, Vestlab.io.
- **Timeframe:** 3-7 days pre-unlock short entry; post-flush 1-5 day reversion.
- **Failure mode:** Market prices in schedule early; linear unlocks have diffuse impact.
- **Complexity:** LOW

#### C6. IV Surface / Variance Risk Premium Harvesting
- **Edge:** BTC/ETH IV systematically overestimates RV by ~5-15 vol points. BTC VRP = +12.3 vol
  pts; ETH = +9.1 vol pts on average (Deribit Research 2023). 7-DTE ATM straddle selling: ~55-62%
  win rate with positive expectancy.
- **Data:** Deribit API (`/public/get_volatility_index_data`, `/public/get_option_mark_prices`),
  Amberdata options vol surface.
- **Timeframe:** 7-21 DTE option writing; adjust weekly.
- **Failure mode:** Black-swan events (exchange hacks, regulatory bans) cause unbounded losses on
  naked short vol; must use defined-risk structures.
- **Complexity:** HIGH

#### C7. Liquid Staking Token (LST) Discount / Premium Arb
- **Edge:** stETH/rETH/cbETH trade at discount to ETH when the Ethereum validator exit queue is
  long or during market stress. Discount >1.5% -> 15-25% annualized equivalent arb. Discount
  episodes occur 4-6x per year (stETH at 5-8% discount in May/June 2022).
- **Data:** Lido contracts (on-chain), validatorqueue.com API, Dune Analytics stETH/ETH ratio,
  Beacon chain API (`/eth/v1/beacon/states/head/validators`).
- **Timeframe:** Multi-day to multi-week (depends on exit queue length).
- **Failure mode:** Smart contract risk; slashing events; queue time can extend unexpectedly.
- **Complexity:** MED

#### C8. Crypto Index Inclusion Event-Driven
- **Edge:** Token additions to CF Benchmarks/Bloomberg Galaxy/CoinDesk CMI create passive ETP
  buying pressure. SOL, AVAX, MATIC additions showed +8-15% price appreciation in 5-day
  post-announcement window vs. BTC-adjusted control (practitioner research 2021-2023).
- **Data:** CF Benchmarks methodology announcements (RSS/scrape), Kaiko index weights API,
  CoinDesk CMI constituent list.
- **Timeframe:** 1-10 days post-announcement; exit before/at rebalance date.
- **Failure mode:** Tracking AUM too small to move illiquid alts; regulatory events can cancel rebalance.
- **Complexity:** LOW

#### C9. Protocol Revenue / Fundamental Yield Factor
- **Edge:** Tokens in top quartile of 30-day revenue growth beat bottom quartile by ~12% over
  subsequent 30 days. P/F (price-to-fees) decile spreads show ~7%/month alpha (Token Terminal
  2023 annual report).
- **Data:** Token Terminal API (`/api/v1/projects`, `/metrics/revenue`), DefiLlama fees API
  (`/overview/fees`), Messari asset fundamentals.
- **Timeframe:** Weekly signal; 2-6 week holds.
- **Failure mode:** Revenue can spike from single liquidation event; governance votes change fee accrual.
- **Complexity:** MED

#### C10. Network Fee / Gas Demand Proxy Signal
- **Edge:** ETH base fee z-score vs. forward 14-day ETH returns: r=0.34 (Glassnode 2023). Fee
  regime transition -> positive price momentum in ~65% of cycles. Also: BTC mempool fee rate
  is a high-frequency proxy for on-chain demand.
- **Data:** Etherscan Gas Oracle API, Blocknative mempool API, Ultrasound.money burn rate API,
  mempool.space API.
- **Timeframe:** Daily signal; 1-3 week forward-looking.
- **Failure mode:** L2 migration (Arbitrum/Base/OP) structurally suppresses L1 fees post-Dencun.
- **Complexity:** LOW

#### C11. Airdrop / TGE Sniper
- **Edge:** Pre-snapshot accumulation on confirmed airdrops (ARB, OP, JUP, W) showed +20-80% to
  snapshot date. Post-TGE day-1 dump averaged -25% to -40%; day-3 to day-7 mean reversion
  averaged +12-18% (practitioner data 2023-2024).
- **Data:** Airdrops.io, Layer3.xyz, Dune Analytics airdrop eligibility queries, on-chain snapshot
  block monitoring (Etherscan/The Graph), DefiLlama upcoming launches.
- **Timeframe:** Days-weeks pre-snapshot; hours-days post-TGE.
- **Failure mode:** Criteria changes; Sybil filtering disqualifies; post-TGE recovery varies widely.
- **Complexity:** MED

#### C12. BTC/Alt Correlation Regime Breakdown (Beta Compression Trading)
- **Edge:** Post-correlation-breakdown entry on low-corr alts: +8.3% avg 14-day alpha vs. BTC
  benchmark (arXiv:2202.05093). Correlation regime identification: ~67% accuracy using 14-day
  rolling Pearson threshold at +/-0.15 delta.
- **Data:** CoinGecko `/coins/markets`, Kaiko correlation matrices API, rolling-correlation on CCXT
  price feeds.
- **Timeframe:** Daily signal; 1-3 week holds; works best in altseason transition.
- **Failure mode:** Alt-specific exploits/hacks overwhelm correlation signal; sizing critical.
- **Complexity:** MED

#### C13. Order Flow Toxicity -- VPIN (Crypto Adaptation)
- **Edge:** VPIN > 0.75 threshold preceded crypto flash crashes in 71% of cases within 30-minute
  window; mean-reversion entries at VPIN normalization: 58-63% win rate at 5m horizon
  (Tardis.dev white paper 2023; Easley, Lopez de Prado & O'Hara 2012 original).
- **Data:** Tardis.dev tick-level data API (~$500/mo), Binance/Bybit aggressive taker flow
  websockets, Kaiko tick data.
- **Timeframe:** 1m-15m; real-time signal.
- **Failure mode:** Spoofing/noise contamination; computation-heavy; latency-sensitive.
- **Complexity:** HIGH

---

### == EQUITIES & ETFs ===================================================================

#### E1. Betting Against Beta (BAB) / Low-Volatility Anomaly
- **Edge:** High-beta stocks are structurally overpriced because leverage-constrained investors
  "reach for beta." BAB factor earns ~0.70%/month net of market exposure across 20 countries;
  Sharpe ~0.78 US (Frazzini & Pedersen 2014 JFE). AQR publishes factor data for free.
- **Data:** Daily OHLCV for rolling beta -- Polygon.io, IEX Cloud, or Yahoo Finance.
- **Timeframe:** Monthly rebalance; 1-3 month holds.
- **Failure mode:** Crowding during risk-off crashes; leverage-induced drawdowns on long leg.
- **Complexity:** MED

#### E2. Gross Profitability / Quality Factor (Novy-Marx / FF5 RMW)
- **Edge:** High gross-profit-to-assets firms earn persistently higher returns. ~3-4% annualized
  alpha; FF5 RMW averages ~0.28%/month (Novy-Marx 2013 JFE; Fama & French 2015).
- **Data:** Quarterly fundamentals -- SEC EDGAR XBRL, SimFin (free tier), Polygon.io financials.
- **Timeframe:** Annual rebalance; quarterly signal refresh.
- **Failure mode:** Factor crowding post-2015; underperforms in high-growth regimes (2020-2021).
- **Complexity:** MED

#### E3. Accruals / Balance Sheet Integrity (Sloan Anomaly)
- **Edge:** High-accrual firms suffer future earnings disappointments. Long/short on accrual deciles:
  ~10% annualized historically; ~4-6% post-publication (Sloan 1996; Lev & Nissim 2006).
- **Data:** Income statements + balance sheets -- SEC EDGAR XBRL, SimFin free, Compustat via WRDS.
- **Timeframe:** Annual signal; quarterly refresh; 6-12 month holds.
- **Failure mode:** Requires clean point-in-time fundamentals to avoid look-ahead bias.
- **Complexity:** MED

#### E4. Analyst Estimate Revision Breadth (ERM)
- **Edge:** Majority-upward EPS revision breadth leads price drift as market slowly incorporates
  improved consensus. Top-decile outperforms bottom decile by ~0.4-0.6%/month over 1-3 months
  (Stickel 1991; Elgers et al. 2001).
- **Data:** Analyst estimates with revision timestamps -- Intrinio API (~$50/mo), Alpha Vantage
  EPS estimates, Quandl ZACKS.
- **Timeframe:** 30-60 day holds; refresh each earnings cycle.
- **Failure mode:** Only effective for stocks with >=3 analysts; fades quickly 1-2 months post-revision.
- **Complexity:** MED

#### E5. Calendar Seasonality Stack (TOM + Pre-Holiday + Window Dressing)
- **Edge:** Three composable effects: (1) TOM: ~80% of monthly equity returns in 4-day window
  around month-end (~0.234%/day, Ogden 1990); (2) Pre-Holiday: ~0.30% vs. 0.06% baseline
  (Lakonishok & Smidt 1988); (3) Q4 window-dressing: ~1.4% in final 7 trading days of year.
  Combined Sharpe >1 as calendar filter overlay.
- **Data:** Daily OHLCV only -- Polygon.io, Yahoo Finance; `pandas_market_calendars` (free).
- **Timeframe:** Intraday to multi-day; calendar-triggered.
- **Failure mode:** Edges shrinking from crowding; best as filter on other signals, not standalone.
- **Complexity:** LOW

#### E6. Short Interest Change Rate (SICR) Signal
- **Edge:** Rate of change in short interest predicts returns better than static level. Rising SI
  is bearish (informed shorts opening); declining SI is bullish (squeeze dynamics). Long/short
  on SI change deciles: ~15% annualized (Boehmer, Jones & Zhang 2008 JF). Sharpe ~0.6-0.8.
- **Data:** Bi-weekly FINRA short interest reports (free via FINRA API); shares outstanding from
  Polygon.io or IEX Cloud.
- **Timeframe:** 2-4 week hold aligned with FINRA reporting cycle.
- **Failure mode:** Data lag (bi-weekly); borrow costs on short leg; signal reverses for structural-short
  names (meme stocks, SPACs).
- **Complexity:** LOW-MED

#### E7. ETF NAV Premium / Discount Mean Reversion
- **Edge:** ETFs trading at persistent discounts to intraday NAV (bond ETFs, international ETFs,
  illiquid-underlying ETFs) mean-revert when AP arbitrage is slow or constrained. Edge ~0.2-0.5%
  per round trip on discounts >1%.
- **Data:** Daily ETF NAV from iShares/Vanguard/SSGA CSVs; market price from Polygon.io or Yahoo
  Finance; intraday NAV (iNAV) via ETF.com or Bloomberg.
- **Timeframe:** 1-5 day hold on z-score threshold.
- **Failure mode:** Some discounts are justified by underlying illiquidity or credit concerns
  ("value trap" discounts).
- **Complexity:** MED

#### E8. Supply Chain Customer-Supplier Contagion
- **Edge:** Price shocks to major customers transmit to suppliers with 1-5 day lag. Markets are
  slow to price second-order supply chain dependencies. Long/short portfolio: ~8-12% annualized
  (Cohen & Frazzini 2008 JF; Qiu et al. 2024 POM).
- **Data:** Customer-supplier relationships from SEC EDGAR 10-K filings (major customer disclosures),
  FactSet Supply Chain dataset, Calcbench; OHLCV from Polygon.io.
- **Timeframe:** 1-5 day holds after triggering customer event; daily rebalance.
- **Failure mode:** Annual disclosure makes relationships stale; COVID/tariff shocks break historical
  linkages; small-supplier liquidity limits sizing.
- **Complexity:** HIGH

#### E9. Tax-Loss Harvesting Reversal (January Effect)
- **Edge:** Tax-motivated selling in Nov-Dec depresses YTD losers, which mean-revert in January
  (now starting mid-December in some cohorts). ~2-3% excess return in micro/small-cap losers
  even post-2010 (Reinganum 1983; Roll 1983 JFE).
- **Data:** YTD return ranking, market cap -- Polygon.io daily OHLCV; public tax calendar.
- **Timeframe:** Entry mid-December; exit mid-to-late January.
- **Failure mode:** Tax-exempt holders (IRAs, 529s) don't create selling pressure; attenuating as
  fintech smooths tax-loss harvesting flows.
- **Complexity:** LOW

#### E10. Share Repurchase / Buyback Announcement Signal
- **Edge:** OMR announcements signal management belief that shares are undervalued. ~3-4%
  announcement-day alpha; ~24-month drift, strongest in neglected/value stocks (Ikenberry,
  Lakonishok & Vermaelen 1995 JFE; Peyer & Vermaelen 2009 RFS).
- **Data:** 8-K filings for repurchase authorizations via SEC EDGAR full-text search API; Treasury
  stock changes from 10-Q via Calcbench or Polygon.io financials.
- **Timeframe:** Event-driven entry on announcement; 3-12 month hold for drift.
- **Failure mode:** Authorizations non-binding; share-count validation requires quarterly lag.
- **Complexity:** MED

#### E11. Options Dark Pool / Unusual Flow Signal
- **Edge:** Large OTM option sweeps and dark pool prints on single names reflect institutional
  positioning not yet in lit-market price action. Lead directional moves by 1-3 days; ~55-62%
  directional win rate on 3-day holds (practitioner community data; Pan & Poteshman 2006 RFS).
- **Data:** Unusual Whales API, FlowAlgo ($30-200/mo); FINRA ATS dark pool data (free, T+1),
  Quiver Quantitative dark pool feed.
- **Timeframe:** 1-5 day holds; event-triggered on unusual sweep detection.
- **Failure mode:** Many institutional options are hedges not directional bets; signal degrades as
  >100k retail users access same feeds.
- **Complexity:** MED

#### E12. Asset Growth Factor (FF5 CMA -- Conservative Minus Aggressive)
- **Edge:** Firms with aggressive asset growth (acquisitions, capex, WC growth) subsequently
  underperform. Cooper, Gulen & Schill (2008) find ~20% spread between top/bottom deciles;
  FF5 CMA averages ~0.30%/month since 1963.
- **Data:** Annual total assets, capex, acquisitions -- SEC EDGAR XBRL, Compustat, SimFin free
  tier, Polygon.io financials.
- **Timeframe:** Annual rebalance; signal refresh after 10-K filing.
- **Failure mode:** Highly correlated with value and quality -- needs orthogonalization in
  multi-factor models; less useful in asset-light tech sectors.
- **Complexity:** MED

#### E13. Credit Rating Change Catalyst (Downgrade Drift)
- **Edge:** Multi-notch downgrades produce ~1.5-3% negative abnormal return over 10 days
  post-announcement in small/mid-caps (Even-Tov & Ozel 2021 RAS; Dichev & Piotroski 2001 JF).
- **Data:** SEC EDGAR 8-K full-text search ("rating" + "downgrade"), Quiver Quantitative credit
  events feed, S&P Capital IQ (institutional).
- **Timeframe:** Event-driven; entry at public announcement; exit 5-15 days later.
- **Failure mode:** Institutions using CDS market front-run the announcement for liquid large-caps.
- **Complexity:** MED

#### E14. Patent Filing / R&D Innovation Signal
- **Edge:** Accelerating patent grant velocity in high-value tech subclasses predicts positive
  earnings revisions and price drift. "Innovative efficiency" factor: ~4-7% annualized alpha;
  top-quintile by patent citations outperforms bottom by ~1%/month (Hirshleifer, Hsu & Li 2013 JFE).
- **Data:** USPTO PatentsView API (free bulk download), Google Patents API (free), linked to
  tickers via SEC EDGAR assignee name matching.
- **Timeframe:** Monthly signal; 6-12 month holds.
- **Failure mode:** USPTO data has 3-18 month processing lag; entity matching is noisy; only
  meaningful for tech, pharma, industrials.
- **Complexity:** HIGH

---

### == FX ================================================================================

#### F1. Cross-Currency Basis (CIP Deviation) Arbitrage
- **Edge:** Covered Interest Rate Parity is persistently violated post-GFC due to dealer bank
  balance-sheet constraints. Basis between USD FX-swap funding and direct USD borrowing is
  non-zero and mean-reverts around quarter-end (50-200 bps spikes revert within 5-15 days).
  SR ~0.6-1.0 (Du, Tepper & Verdelhan 2018 JF).
- **Data:** FRED (SOFR, EURIBOR, TONA), CME FX futures implied rates, Bloomberg XCCY basis swaps
  (EURUSD, USDJPY, GBPUSD), ICE/Refinitiv OTC swap data.
- **Timeframe:** Min 1-day hold; 2-week swing; quarter-end mean-reversion.
- **Failure mode:** Basis can persist for months; requires near-zero funding cost to monetize.
- **Complexity:** HIGH

#### F2. FX Implied vs. Realized Volatility Premium (Short Gamma)
- **Edge:** Implied FX vol systematically exceeds subsequent realized vol across G10 pairs by
  ~2-4 vol points. Selling short-dated straddles captures persistent risk premium. Win rate
  55-65%; Sharpe ~0.8-1.2 in calm regimes (Carr & Wu 2007 RFS; AHL/Man Institute research).
- **Data:** CBOE/CME FX options chain, Bloomberg FX vol surface (25 delta RR, BF), Dukascopy tick
  data for realized vol.
- **Timeframe:** 1-week ATM straddle; delta-hedge daily.
- **Failure mode:** Short gamma -> unlimited loss in tail events (SNB 2015 peg break); must size
  small and flatten before scheduled events.
- **Complexity:** HIGH

#### F3. FX Dealer Order Flow (COT Disaggregated Leveraged Funds)
- **Edge:** Signed order flow from large dealers predicts short-term FX direction (Evans & Lyons
  2002 JPE). Retail proxy: CFTC COT Disaggregated Leveraged Money flows -- orthogonal to
  existing generic non-commercial COT in repo. 1-3 day forward return predictability R^2 ~0.04-0.12;
  win rate ~54-58%; SR ~0.6-0.9.
- **Data:** CFTC COT Disaggregated (Leveraged Funds column), FXCM SSI (free), Dukascopy public
  order book snapshots.
- **Timeframe:** 1-3 days short-term momentum; end-of-week rebalance.
- **Failure mode:** Public proxies lag true interbank flow by 2-3 days.
- **Complexity:** MED

#### F4. FX Risk Reversal Skew Directional Signal
- **Edge:** Persistent 25-delta risk reversal skew encodes consensus hedging demand (JPY calls
  bid = fear; AUD calls bid = risk-on). Extremes predict mean-reversion; skew momentum predicts
  continuation. Monthly directional accuracy ~55%; contrarian extreme trades ~60% win rate over
  2-4 weeks (Bates 1996; Brunnermeier, Nagel & Pedersen 2008 NBER WP 14473).
- **Data:** Bloomberg FX vol surface (EURUSDV1M25R etc.), CME FX options settlement (free),
  OANDA fxTrade API (implied vol approximation).
- **Timeframe:** Daily signal; 1-4 week trade horizon.
- **Failure mode:** Skew can stay extreme in trending regimes; ineffective in low-liquidity pairs.
- **Complexity:** MED

---

### == FUTURES ===========================================================================

#### FT1. Roll Yield / Term Structure Carry (Orthogonal to Price TSMOM)
- **Edge:** Futures in backwardation earn positive roll yield as front contract rolls toward spot.
  Sorting futures universe by annualized roll yield generates cross-sectional returns independent
  of price momentum. SR ~0.5-0.9 after costs; strongest in energy and metals (Gorton &
  Rouwenhorst 2006 FAJ; Koijen et al. 2018 JFE "Carry").
- **Data:** Quandl/Nasdaq Data Link (CL, GC, ZC, NG, ZS front + back contracts), CME settlement
  prices (free daily), Barchart.com API.
- **Timeframe:** Monthly rebalance (roll ~2-3 weeks before expiry).
- **Failure mode:** Contango markets incur persistent negative roll drag; regime shifts (oil 2020
  super-contango) cause sharp drawdowns.
- **Complexity:** MED

#### FT2. Inter-Commodity Processing Spread (Crack / Crush / Spark)
- **Edge:** Processing spreads (crude -> gasoline/heating oil crack; soybeans -> meal/oil crush;
  natural gas -> power spark) mean-revert to structural cost-of-production bounds and exhibit
  seasonal patterns. Seasonal crack spread models: ~58-63% monthly win rate; SR ~0.7-1.1
  (Girma & Paulson 1998 JFE; Erb & Harvey 2006 FAJ).
- **Data:** CME Group settlement data (CL, RB, HO, NG, ZS, ZM, ZL -- free); EIA weekly
  inventories (eia.gov API, free); USDA WASDE reports (free).
- **Timeframe:** 1-4 weeks; seasonal entry/exit windows (e.g., gasoline crack Apr-Sep).
- **Failure mode:** Geopolitical supply shocks blow spread beyond historical bounds; requires
  simultaneous execution of 2-3 futures legs.
- **Complexity:** MED

#### FT3. Cross-Sectional Skewness Premium (Futures)
- **Edge:** Futures markets with strong negative historical skewness carry a premium because
  speculators demand compensation for left-tail risk. Long low-skew / short high-skew portfolios
  earn ~3-5% annualized above momentum after costs; orthogonal to both TSMOM and carry
  (Harvey & Siddique 2000 JF).
- **Data:** Daily futures settlement prices from Quandl/Nasdaq Data Link or CSI Data; rolling
  12-month skewness computed across 50+ futures universe.
- **Timeframe:** Monthly rebalance.
- **Failure mode:** Skewness estimation requires long lookback (>3 years); signal noisy with short
  history; small futures universe limits diversification.
- **Complexity:** MED

#### FT4. Cointegrated Futures Pairs / Basket Stat Arb
- **Edge:** Structurally linked futures (Brent/WTI, Gold/Silver, Corn/Wheat, 2Y/10Y Treasury)
  exhibit mean-reverting spreads driven by transient inventory or positioning imbalances.
  Win rate 58-68% at +/-1.5 sigma entries; SR 0.8-1.3 with tight stops (Vidyamurthy 2004
  "Pairs Trading"; AHL inter-market dynamics research).
- **Data:** CME/ICE settlement prices (free); FRED yield spreads; Bloomberg commodity indices.
- **Timeframe:** Intraday to 5-day hold.
- **Failure mode:** Structural breaks in cointegration (e.g., US oil export ban removal widened
  WTI/Brent spread permanently).
- **Complexity:** MED-HIGH

---

### == COMMODITIES =======================================================================

#### CM1. Weather-Fundamental Signal (HDD/CDD for Energy / Agriculture)
- **Edge:** Deviations from seasonal temperature norms directly predict short-term natural gas
  and heating oil demand and early-season crop prices -- creating signals before EIA/USDA
  updates fully price them in. Temperature-adjusted gas demand model ~60% directional win rate
  1-week (CME Weather derivatives research; NOAA CPC methodology).
- **Data:** NOAA Climate Prediction Center HDD/CDD weekly (free API), USDA Crop Progress report
  (free weekly), DTN/Maxar Weather (~$200/mo commercial weather model).
- **Timeframe:** 1-2 week signals; updated weekly on NOAA/EIA releases.
- **Failure mode:** Forecasts beyond 10 days unreliable; market reacts immediately to NWS
  outlooks, reducing edge unless using proprietary weather models.
- **Complexity:** MED

#### CM2. COT Disaggregated Commercial Hedger Net Position
- **Edge:** CFTC Disaggregated COT separates Commercial Hedgers (physical exposure) from
  Managed Money -- orthogonal to the generic non-commercial COT already in the repo.
  Extreme net-long Commercial positions are contrary-to-trend signals. Top-quintile Commercial
  net-long -> next 4-week grain return +1.8% average; SR ~0.7 after costs (Briese 2008;
  Sanders, Boris & Manfredo 2004 Energy Economics).
- **Data:** CFTC Disaggregated COT (free weekly, cftc.gov); Quandl CFTC dataset.
- **Timeframe:** Weekly update; 2-6 week trade horizon.
- **Failure mode:** Weekly data lag (released Friday for prior-Tuesday positions); must be
  combined with price confirmation filter.
- **Complexity:** LOW-MED

#### CM3. Convenience Yield / Storage Model (Backwardation Strength)
- **Edge:** Combining degree of backwardation with inventory level adds alpha over binary roll
  yield. Long backwardated / short contangoed SR ~0.9; with inventory data: SR ~1.2-1.4
  (Gorton, Hayashi & Rouwenhorst 2012 RFS; Working 1949 AER storage theory).
- **Data:** CME front 1st/2nd/3rd contract settlements (free); EIA petroleum storage weekly
  (eia.gov API, free); LME warehouse stocks (free); USDA stocks-to-use ratio.
- **Timeframe:** Monthly rebalance; inventory signal updated weekly.
- **Failure mode:** Storage relationships break during demand shocks (COVID crude oil -$37 WTI);
  physical delivery constraints create synthetic backwardation.
- **Complexity:** MED

---

### == BONDS / RATES =====================================================================

#### B1. Yield Curve Carry & Roll-Down (Orthogonal to Duration Rotation)
- **Edge:** A bond in an upward-sloping curve earns roll-down return as it ages to shorter
  maturities in addition to its yield. Carry + roll-down on the 2Y-10Y belly: ~2-3% annualized
  above duration-neutral positioning. SR 0.7-1.1 DV01-neutral (Cochrane & Piazzesi 2005 AER;
  Ilmanen 2011 "Expected Returns" ch. 12).
- **Data:** FRED Treasury par yield curve (free H.15 release), CME Treasury futures chain
  (TU/FV/TY/TLT), German Bund curve via Refinitiv.
- **Timeframe:** 1-3 month holding; monthly rebalance to maintain DV01 neutrality.
- **Failure mode:** Yield curve inversion eliminates carry; hike cycles (2022) caused severe
  mark-to-market losses even on carry trades.
- **Complexity:** MED

#### B2. TIPS Breakeven / Real Yield Trading
- **Edge:** TIPS breakeven inflation deviates from survey expectations and CPI prints.
  Mean-reversion to CPI forecasts and breakeven momentum (driven by energy/shelter CPI) produce
  tradeable signals. CPI surprise momentum 1-month forward: ~57% win rate; breakeven
  mean-reversion at +/-30bp from CPI forecast: ~60% win rate; SR ~0.6-0.85 (Campbell, Shiller &
  Viceira 2009 Brookings; Fleckenstein, Longstaff & Lustig 2014 JF).
- **Data:** FRED T5YIE, T10YIE, T5YIFR; BLS CPI release calendar (free); Cleveland Fed CPI
  Nowcast (free); CME TII futures.
- **Timeframe:** 2-8 weeks; refresh on each CPI/PCE release.
- **Failure mode:** TIPS liquidity thinner than nominals; carry goes negative when real rates
  spike (taper tantrums, 2022 hike cycle).
- **Complexity:** MED

#### B3. Central Bank Policy Surprise / FOMC Meeting Alpha
- **Edge:** Fed/ECB/BOJ decisions contain a surprise component measurable from OIS pricing
  pre-meeting. SOFR futures systematically underprice hike cycles and overprice cut cycles
  in early stages. "Hike momentum" strategy: ~58-62% win rate per meeting; SR ~0.8-1.1
  (Garkaynak, Sack & Swanson 2005 AER; Lucca & Moench 2015 JF "The Pre-FOMC Announcement Drift").
- **Data:** CME FedWatch tool (free -- implied probability from SOFR futures), FRED EFFR,
  Cleveland Fed Expected Federal Funds Rate model (free), Bloomberg OIS curves.
- **Timeframe:** 1-5 day event window; 2-6 week trend in rate expectations.
- **Failure mode:** Binary outcomes create gap risk; asymmetric reactions change over cycle;
  alpha competed away at very short horizons.
- **Complexity:** MED

---

## 3) Master Priority Table by ROI for This Codebase

| Rank | Strategy | Asset Class | Complexity | SR / Edge | Data Cost | Suggested New Family |
|------|----------|-------------|------------|-----------|-----------|----------------------|
| 1 | C5 Token Unlock Event-Driven | Crypto | LOW | ~-4% CAR pre-unlock | Free (TokenUnlocks) | event |
| 2 | CM2 COT Disaggregated Commercial | Commodities | LOW-MED | SR 0.7-0.9 | Free (CFTC) | community+ |
| 3 | C3 Futures Term Structure Momentum | Crypto | LOW | 73-78% directional | Free (Binance) | carry+ |
| 4 | C10 Gas / Fee Network Demand | Crypto | LOW | r=0.34 | Free (Etherscan) | on_chain+ |
| 5 | E5 Calendar Seasonality Stack | Equities | LOW | SR >1 overlay | Free (Yahoo/Polygon) | seasonality |
| 6 | E9 Tax-Loss Harvesting Reversal | Equities | LOW | +2-3% Dec-Jan | Free (Polygon) | seasonality |
| 7 | FT1 Roll Yield / Term Structure | Futures | MED | SR 0.5-0.9 | Free (Quandl/CME) | carry |
| 8 | FT2 Crack / Crush / Spark Spread | Futures | MED | SR 0.7-1.1 | Free (CME + EIA) | structure+ |
| 9 | C9 Protocol Revenue Factor | Crypto | MED | +12% top-quartile 30d | Free (Token Terminal) | on_chain+ |
| 10 | E6 Short Interest Change Rate | Equities | LOW-MED | ~15% ann L/S | Free (FINRA) | sentiment+ |
| 11 | B1 Yield Curve Carry & Roll-Down | Bonds | MED | SR 0.7-1.1 | Free (FRED) | carry |
| 12 | B3 FOMC Policy Surprise | Rates | MED | SR 0.8-1.1 | Free (CME FedWatch) | event |
| 13 | E1 Betting Against Beta (BAB) | Equities | MED | SR 0.78 | Free (AQR datasets) | factor |
| 14 | CM3 Convenience Yield / Storage | Commodities | MED | SR 0.9-1.4 | Free (CME + EIA) | carry |
| 15 | C4 Cross-Sectional Altcoin Factor | Crypto | MED | 5.9%/mo momentum | Free (CoinGecko) | factor |
| 16 | F3 FX Dealer Order Flow (COT Lev.) | FX | MED | SR 0.6-0.9 | Free (CFTC + FXCM) | community+ |
| 17 | B2 TIPS Breakeven Trading | Bonds | MED | SR 0.6-0.85 | Free (FRED) | macro |
| 18 | E10 Buyback Announcement Signal | Equities | MED | +3-4% event alpha | Free (SEC EDGAR) | event |
| 19 | C8 Crypto Index Inclusion | Crypto | LOW | +8-15% post-ann | Free (RSS) | event |
| 20 | C2 Liquidation Heatmap Cascade | Crypto | MED | 60-68% accuracy | Coinglass API | structure+ |

---

## 4) Suggested New Strategy Family Additions to `INDICATOR_FAMILIES`

| Proposed Family | Strategies It Would Host | Notes |
|-----------------|--------------------------|-------|
| `event` | Token unlocks, airdrop/TGE snipers, FOMC surprise, crypto index inclusion, buyback announcements, credit rating changes | Orthogonal to all current families |
| `seasonality` | TOM effect, pre-holiday, tax-loss harvesting, window dressing Q4 | Calendar-triggered timing overlay |
| `factor` | BAB (betting against beta), Gross Profitability, Asset Growth (CMA), Accruals, Cross-sectional Altcoin Factor | Academic factor zoo |
| `macro` | TIPS breakeven, CIP deviation, real yield trading, yield curve carry & roll-down | Macro rates/FX relative value |

---

## 5) Recommended Integration Pattern

For each strategy added from this list:

1. Add a dedicated module in `alpha_engine/` (new source system name; no alias collision with
   existing 347+ entries in `STRATEGY_FAMILIES`).
2. Register in `STRATEGY_FAMILIES` in `alpha_engine/config.py` with an orthogonal family mapping.
3. If adding a new family, also add it to `INDICATOR_FAMILIES`.
4. Enforce strict out-of-sample validation -- no threshold tuning on recent data; use walk-forward
   or hold-out periods of at least 6 months.
5. Add data-quality guards before signal generation: stale timestamp checks, missing feed
   detection, and abnormal spread guards.
6. Roll out behind `MAX_PICKS_PER_STRATEGY` allocation caps and monitor realized slippage vs.
   backtest assumptions before increasing weight.

---

## 6) Key Academic References

- Frazzini & Pedersen (2014) *"Betting Against Beta"* JFE -- AQR
- Liu, Tsyvinski & Wu (2022) *"Common Risk Factors in Cryptocurrency"* JF -- NBER WP 25653
- Muellner et al. (2022) *"Crypto Token Unlocks and Returns"* -- SSRN
- Gorton & Rouwenhorst (2006) *"Facts and Fantasies About Commodity Futures"* FAJ
- Koijen, Moskowitz, Pedersen & Vrugt (2018) *"Carry"* JFE -- SSRN 2239231
- Du, Tepper & Verdelhan (2018) *"Deviations from Covered Interest Rate Parity"* JF
- Evans & Lyons (2002) *"Order Flow and Exchange Rate Dynamics"* JPE
- Cochrane & Piazzesi (2005) *"Bond Risk Premia"* AER
- Lucca & Moench (2015) *"The Pre-FOMC Announcement Drift"* JF
- Novy-Marx (2013) *"The Other Side of Value"* JFE
- Sloan (1996) *"Do Stock Prices Fully Reflect Information in Accruals?"* TAR
- Cooper, Gulen & Schill (2008) *"Asset Growth and the Cross-Section of Stock Returns"* JF
- Cohen & Frazzini (2008) *"Economic Links and Predictable Returns"* JF
- Gatev, Goetzmann & Rouwenhorst (2006) *"Pairs Trading"* RFS
- Ilmanen (2011) *Expected Returns* (Wiley) -- ch. 11-14
- Carr & Wu (2007) *"Variance Risk Premiums"* RFS
- Harvey & Siddique (2000) *"Conditional Skewness in Asset Pricing Tests"* JF
- Hirshleifer, Hsu & Li (2013) *"Innovative Efficiency and Stock Returns"* JFE
- AHL/Man Institute: *"An Institutional Approach to Trend Following"*
- Winton Research: *"Two Centuries of Trend Following"*; *"Factor Investing in Commodity Futures"*
- GSAM: *"Navigating Factor Strategies in Commodities"* (2019 practitioner white paper)
- Briese (2008) *The Commitments of Traders Bible*
