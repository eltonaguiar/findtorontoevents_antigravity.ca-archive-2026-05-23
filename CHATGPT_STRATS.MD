# CHATGPT Strategy Research: Practical Gaps Beyond Current Coverage

Generated: 2026-04-18

## Executive Take

After auditing the repo and running parallel subagent research, the main conclusion is clear:

- The codebase is already broad on classic momentum, mean reversion, breakout, carry, on-chain, funding, cross-asset correlation, regime filters, prediction-market overlays, and technical multi-factor composites.
- The biggest overlooked areas are not "more indicators." They are structural and institutional edges: options positioning, flow-of-funds plumbing, macro release drift, rates/curve RV, commodity scarcity signals, and event-driven corporate actions.
- The most useful next research lane is practical and data-aware. The least useful lane is speculative frontier work like quantum, neuromorphic, or topological finance. That may be interesting, but it is not the highest expected-value build for this repo.

## What I Compared Against

Local coverage snapshot came from these repo files:

- `STRATEGY_INVENTORY_COMPLETE.md`
- `strategy_catalog.md`
- `alpha_engine/config.py`
- `paper_trading/strategy_combination_config.json`
- `strategy_status_report.md`

That audit suggests the repo is strongest in:

- Crypto-native trend, funding, on-chain, sentiment, basis, liquidation, and technical systems
- Stock factor, momentum, quality, PEAD, sector rotation, and consensus systems
- Mean reversion, breakout, and confluence families across baby strategies and paper-trading wrappers
- Macro-lite regime filters, VIX-aware logic, and some options-skew / vol-adjacent work

That same audit suggests thinner coverage in:

- Deep rates / yield-curve strategy families
- Richer options-surface and dealer-positioning frameworks
- Structural flows from ETFs, index rebalances, borrow markets, and close auctions
- Corporate-action and event-driven relative value
- Alternative data that is operationally useful rather than novelty for novelty's sake

## Ranked Shortlist

### Tier 1: Highest-Fit Additions

These are the best candidates if the goal is "new edge that actually fits the current repo."

#### 1. Forced-Flow Rebalance Strategies

**Thesis**

Exploit predictable demand shocks around:

- index inclusions / deletions
- ETF creations / redemptions
- close-auction imbalance pressure
- periodic rebalance windows

**Why this is different from current coverage**

The repo has broad factor and momentum work, but it does not appear to have a dedicated "flow plumbing" stack that treats index methodology and ETF primary-market flows as alpha sources.

**Asset fit**

- Stocks
- Sector ETFs
- Multi-asset baskets

**Data needed**

- Index rebalance calendars
- ETF shares outstanding / creation-redemption activity
- Auction imbalance data if available
- Benchmark methodology documents

**Implementation fit**

High

**Sources**

- ETF flow predictability: https://academic.oup.com/rof/article-pdf/25/4/937/38939778/rfaa027.pdf
- S&P U.S. index methodology: https://www.spglobal.com/spdji/en/documents/methodologies/methodology-sp-us-indices.pdf
- Russell / index inclusion price effects: https://www.nber.org/papers/w19290.pdf

#### 2. Macro Release Surprise Drift

**Thesis**

Trade the immediate and short-horizon response after macro surprises versus consensus, especially around CPI, NFP, GDP, PMIs, and FOMC events.

**Why this is different from current coverage**

The repo has FOMC and macro-aware ideas, but not a clean release-surprise engine that explicitly uses consensus-vs-actual deltas and post-release drift windows.

**Asset fit**

- Forex
- Rates
- Equity index futures / ETFs
- Multi-asset macro baskets

**Data needed**

- Economic calendar
- Consensus estimates
- Actual release values
- High-frequency post-event prices

**Implementation fit**

High to medium

**Sources**

- NBER macro announcements: https://www.nber.org/papers/w1296
- Federal Reserve IFDP 823: https://www.federalreserve.gov/pubs/ifdp/2004/823/ifdp823.htm

#### 3. Options Gamma, Pinning, and Dealer Hedge Feedback

**Thesis**

Use gamma exposure, expiration clustering, and open-interest concentration to identify:

- price magnets
- squeeze-prone negative-gamma regimes
- suppressed-volatility positive-gamma regimes

**Why this is different from current coverage**

The repo has some options skew / vol logic, but dealer-positioning and gamma-regime logic is a distinct family. This is closer to market-structure plumbing than simple skew signals.

**Asset fit**

- Stocks
- Index ETFs
- BTC / ETH if options data is available

**Data needed**

- Full option chain
- Open interest by strike and expiry
- Implied vol surface
- Gamma exposure estimates

**Implementation fit**

Medium

**Sources**

- Option gamma and stock returns: https://www.sciencedirect.com/science/article/pii/S0927539823001093
- Cboe gamma dashboard: https://www.cboe.com/us/indices/dashboard/gamma/
- Option-market impact paper: https://academic.oup.com/rfs/article/34/4/1952/5873587

#### 4. Yield-Curve Carry and Rolldown / Treasury Curve RV

**Thesis**

Harvest carry and rolldown more explicitly in rates, and add DV01-neutral spread logic rather than treating curve exposure as a generic macro filter.

**Why this is different from current coverage**

The repo has some carry and macro exposure, but not a serious rates curve family. This is one of the clearest real gaps identified in the code audit.

**Asset fit**

- Treasuries
- Bond ETFs
- Rates futures
- Multi-asset macro sleeves

**Data needed**

- Yield curve
- Futures chain
- CTD / conversion factors
- DV01 calculations

**Implementation fit**

Medium

**Sources**

- Carry investing on the yield curve summary: https://rpc.cfainstitute.org/research/financial-analysts-journal/2019/ip-carry-investing-on-the-yield-curve
- Carry paper: https://papers.ssrn.com/sol3/Delivery.cfm/SSRN_ID2862050_code374406.pdf?abstractid=2298565&mirid=1
- Treasury futures calendar spreads with tails: https://www.cmegroup.com/education/articles-and-reports/treasury-futures-calendar-spreads-with-tails

#### 5. Short Interest, Borrow Fee, and Securities-Lending Stress

**Thesis**

Use borrow scarcity and lending stress as a structural factor. Expensive-to-borrow names often carry persistent crowding and fragility information that is different from plain short-interest screens.

**Why this is different from current coverage**

The repo covers sentiment and some crowd logic, but not an explicit securities-lending / borrow-cost edge family.

**Asset fit**

- Stocks
- Small caps
- Short-bias sleeves

**Data needed**

- Short interest
- Days-to-cover
- Borrow fee / rebate rate
- Loan availability / locate data if available

**Implementation fit**

Medium

**Sources**

- Borrowing fees and expected returns: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3726227
- FINRA short-interest data: https://www.finra.org/finra-data/browse-catalog/equity-short-interest/data

#### 6. Analyst Revision Momentum and Dispersion

**Thesis**

Shift from static analyst ratings to dynamic analyst-change signals:

- estimate revisions
- target-price changes
- revision clusters
- disagreement / dispersion

**Why this is different from current coverage**

The repo already uses analyst data in places, but the stronger edge is in revisions and disagreement rather than the level of the rating itself.

**Asset fit**

- Stocks

**Data needed**

- Analyst recommendation history
- EPS estimate revisions
- Target-price revision history
- Event timestamps

**Implementation fit**

Medium

**Sources**

- Analyst revisions and momentum: https://www.nber.org/papers/w14971
- Analyst disagreement / dispersion: https://www.nber.org/papers/w12866

### Tier 2: Strong Ideas, More Data Plumbing

These are still attractive, but they either overlap partially with existing logic or need more specialized data.

#### 7. Volatility Risk Premium / Put-Write Carry

**Thesis**

Systematically harvest the gap between implied and realized volatility, ideally with regime filters so the system is not blindly short vol into stress.

**Why this is different from current coverage**

The repo touches options vol and skew, but VRP as a dedicated family is broader: put-write carry, delta-hedged short variance, or surface-aware short-vol sleeves.

**Asset fit**

- Equity indexes
- Liquid stocks
- BTC / ETH options

**Data needed**

- Implied vol
- Realized vol
- Option surface
- Event risk filters

**Implementation fit**

Medium

**Sources**

- Federal Reserve VRP paper: https://www.federalreserve.gov/econres/feds/dynamic-estimation-of-volatility-risk-premia-and-investor-risk-aversion-from-option-implied-and-realized-volatilities.htm
- Cboe put-write research: https://cdn.cboe.com/resources/spx/bondarenko-oleg-putwrite-putw-2019.pdf
- Cboe VIX products: https://www.cboe.com/products/vix-index-volatility

#### 8. Volatility Term-Structure / Calendar Relative Value

**Thesis**

Trade front-vs-back implied volatility or variance when the curve is too steep, flat, or inverted relative to realized-event risk.

**Why this is different from current coverage**

This goes beyond a single skew or VIX feature. It treats the surface as a curve and looks for relative-value dislocations across tenors.

**Asset fit**

- Equity indexes
- FX options
- Rates options
- Crypto options

**Data needed**

- Multi-expiry IV surface
- Realized vol
- Event calendar
- Open interest

**Implementation fit**

Medium to hard

**Sources**

- Cboe VIX term structure: https://www.cboe.com/tradable-products/vix/term-structure/
- VIX interpolation white paper: https://cdn.cboe.com/resources/education/research_publications/VIXInterpolationWhitepaper.pdf

#### 9. Commodity Convenience Yield / Inventory Scarcity

**Thesis**

Use convenience yield, basis, and inventory pressure to identify when commodity term structure is reflecting real scarcity rather than generic trend.

**Why this is different from current coverage**

The repo has some commodity and CTA logic, but not a dedicated inventory-scarcity / convenience-yield family.

**Asset fit**

- Commodities
- Commodity futures
- Commodity-linked equities

**Data needed**

- Futures curve
- Inventory data
- Basis / carry measures
- Seasonality

**Implementation fit**

Medium

**Sources**

- Predictive power of convenience yields: https://www.sciencedirect.com/science/article/pii/S0301420719305252
- Convenience yield and inventory evidence: https://www.sciencedirect.com/science/article/pii/S0301420713000421
- Carry across assets: https://papers.ssrn.com/sol3/Delivery.cfm/SSRN_ID2862050_code374406.pdf?abstractid=2298565&mirid=1

#### 10. Dispersion / Implied Correlation

**Thesis**

Trade the gap between index-implied correlation and single-name implied volatility. This is a classic "surface relative value" strategy family rather than a directional one.

**Why this is different from current coverage**

The repo has correlation-based trend and reversion signals, but not options-implied correlation / dispersion.

**Asset fit**

- Stocks
- Sector baskets
- Index ETFs

**Data needed**

- Index option IV
- Single-name option IV
- Basket weights
- Realized correlation

**Implementation fit**

Hard

**Sources**

- Dispersion trading evidence: https://www.sciencedirect.com/science/article/abs/pii/S1044028309000593
- Correlation risk premium evidence: https://www.sciencedirect.com/science/article/pii/S0378426621003502
- Cboe implied correlation: https://www.cboe.com/us/indices/implied/

#### 11. Merger Arbitrage / Deal-Spread Event Trading

**Thesis**

Trade announced M&A spreads with deal-probability, antitrust, financing, and market-regime filters.

**Why this is different from current coverage**

The repo has PEAD and some event logic, but not a dedicated corporate-action spread strategy family.

**Asset fit**

- Stocks
- Event-driven sleeves

**Data needed**

- M&A deal database
- Deal terms
- Borrow data for stock-for-stock deals
- Regulatory and legal event tracking

**Implementation fit**

Medium to hard

**Sources**

- Mitchell and Pulvino, risk arbitrage: https://www.andreisimonov.com/N4106/pdf/MitchellPulvinoJFDec2001.pdf
- Limited arbitrage in mergers and acquisitions: https://www.sciencedirect.com/science/article/abs/pii/S0304405X02000727

#### 12. FX Forward / Hedging-Flow Distortion

**Thesis**

Use quarter-end and institutional hedging flow distortions in FX forwards and swaps as structural signals rather than relying only on carry and momentum.

**Why this is different from current coverage**

The repo has carry and some macro/currency logic, but not a dedicated "institutional hedging flow" family.

**Asset fit**

- Forex
- Rates / FX macro books
- Multi-asset hedging overlays

**Data needed**

- Forward points
- Cross-currency basis
- Quarter-end dates
- Dealer / bank hedging proxies

**Implementation fit**

Hard

**Sources**

- Boston Fed / RFS demand effects in FX forward markets: https://www.bostonfed.org/-/media/Documents/Workingpapers/PDF/2018/wp1806-revised.pdf
- BIS on FX swaps and global dollar hedging flows: https://www.bis.org/publ/qtrpdf/r_qt2309b.htm

### Tier 3: Optional High-Cost Research Lanes

These are valid, but they are less attractive than the tiers above unless the repo is ready to pay for richer data and build new ingestion infrastructure.

#### 13. Search / Web-Attention Shock Strategies

**Why it matters**

Attention spikes can lead price, especially around earnings, launches, regulatory headlines, and crypto narratives.

**Data needed**

- Google Trends
- News-volume counts
- Topic velocity

**Sources**

- Google Trends docs: https://developers.google.com/search/apis/trends
- Scientific Reports paper: https://www.nature.com/articles/s41598-019-50131-1

#### 14. Employee Sentiment / Workforce Expectations

**Why it matters**

Workforce sentiment can expose operating deterioration or improvement before it appears in reported fundamentals.

**Data needed**

- Review text / scores
- Hiring signals
- Salary or expectations proxies

**Sources**

- Employee expectations paper: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3321275
- Employee sentiment index paper: https://www.sciencedirect.com/science/article/pii/S0957417421007259

#### 15. Satellite / Logistics / Throughput Data

**Why it matters**

Physical-activity signals can outperform narrative-heavy alternatives when the goal is to measure demand, bottlenecks, or supply stress.

**Data needed**

- Satellite imagery
- AIS shipping data
- Port throughput
- Parking lot counts

**Sources**

- Port satellite imagery and stock returns: https://www.nature.com/articles/s41599-023-01891-9
- NBER satellite imagery overview: https://www.nber.org/papers/w27879

## Practical Priority Order

If the goal is to add the best overlooked families without blowing up data complexity, the best order is:

1. Forced-flow rebalance strategies
2. Macro release surprise drift
3. Options gamma / pinning / dealer hedge feedback
4. Yield-curve carry and rolldown
5. Short-interest / borrow-fee pressure
6. Analyst revision momentum / dispersion
7. Volatility risk premium
8. Commodity convenience yield / inventory scarcity
9. Merger arbitrage
10. FX forward / hedging-flow distortion

## What To Skip For Now

Do not prioritize these ahead of the list above:

- quantum-inspired trading
- neuromorphic trading
- topological data analysis as a primary strategy family
- "holographic" or string-theory market analogies
- other frontier ideas that are hard to validate and weakly connected to current data access

Those are research curiosities, not the highest-probability additions for this repo.

## Repo-Facing Build Suggestions

### Low-friction prototypes

- Macro surprise drift
- Index / ETF rebalance flow tracking
- Analyst revision momentum
- Borrow-fee / short-interest pressure

### Medium-friction prototypes

- Dealer gamma regime tracker
- Yield-curve carry / rolldown
- Commodity scarcity / convenience yield
- VRP with event filters

### High-friction institutional builds

- Dispersion / implied correlation
- Merger arbitrage
- FX hedging-flow distortions
- Rich alternative-data ingestion

## Bottom Line

The repo does **not** need more generic technical strategies right now.

The highest-value blind spots are:

- structural flows
- options-surface and dealer-positioning edges
- rates / curve RV
- event-driven corporate actions
- targeted alternative data with clear causal links

That is the practical expansion path. Everything else is mostly distraction.
