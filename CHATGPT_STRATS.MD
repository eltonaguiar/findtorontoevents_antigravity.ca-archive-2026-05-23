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

## All-Asset-Class Expansion

The shortlist above is still intentionally selective. If the goal is a broader research inventory across all asset classes, these are additional strategy families worth tracking.

### Equities and Equity-Linked

#### 16. Spin-offs and Split-off Special Situations

**Thesis**

Corporate spin-offs often create forced selling, mandate mismatch, and temporary mispricing in both parent and child securities.

**Data needed**

- Spin-off announcement calendar
- Deal terms
- Parent / child sector mapping
- Post-spin liquidity and ownership changes

**Sources**

- Spin-off wealth creation overview: https://www.nature.com/articles/s41599-021-00807-9
- Empirical spin-off evidence: https://www.tandfonline.com/doi/full/10.1080/23322039.2022.2109277

#### 17. Hedge Fund Activism / 13D Event Trading

**Thesis**

Schedule 13D filings, activist stake disclosure, and follow-on engagement campaigns create persistent event-driven return patterns that are distinct from standard factor models.

**Data needed**

- 13D / 13D-A filings
- Activist identity and campaign type
- Ownership changes
- Proxy / board / strategic-review milestones

**Sources**

- Hedge fund activism returns: https://law.duke.edu/sites/default/files/centers/gfmc/session_3/2_brav_et_al-hedge_fund_activism-2008.pdf
- International activism evidence: https://academic.oup.com/rfs/article/30/9/2933/3852480

#### 18. Insider Purchase Clusters

**Thesis**

Single insider trades are noisy; clustered insider buying, especially across multiple officers or directors, carries a stronger signal about valuation and near-term fundamentals.

**Data needed**

- Form 4 filings
- Insider role classification
- Cluster timing and transaction size
- Market-cap and liquidity filters

**Sources**

- Insider informativeness: https://www.nber.org/papers/w6656
- Forms 3/4/5 reference: https://www.sec.gov/forms/forms-3-4-5.pdf

#### 19. Buyback Signal Quality and Execution Edge

**Thesis**

Repurchase programs matter more when they are credible, sizeable, and launched under valuation stress. The edge is in separating real capital-allocation signals from boilerplate authorizations.

**Data needed**

- Repurchase announcements
- Actual executed buybacks
- Program size and method
- Balance-sheet and valuation context

**Sources**

- Repurchase announcement evidence: https://www.sciencedirect.com/science/article/pii/S0929119920302315
- Execution and buyback mechanics: https://arxiv.org/abs/2307.09617

#### 20. Closed-End Fund Discount / Holding-Vehicle Discount

**Thesis**

Persistent discounts between market price and net asset value can be traded as sentiment, governance, or liquidity dislocations rather than pure valuation signals.

**Data needed**

- Fund NAV
- Market price
- Discount history
- Corporate actions and sentiment proxies

**Sources**

- Closed-end fund puzzle: https://www.nber.org/papers/w3465
- Rational discount model: https://www.nber.org/papers/w10412

#### 21. Low-Volatility / Low-Beta Equity Sleeves

**Thesis**

Low-volatility and low-beta portfolios often outperform on a risk-adjusted basis and can be used as standalone sleeves or as financing legs for higher-turnover tactical strategies.

**Data needed**

- Realized volatility
- Beta estimates
- Sector-neutral and dollar-neutral construction inputs

**Sources**

- Low-vol anomaly overview: https://arxiv.org/abs/1510.01679
- Adaptive multi-factor low-vol study: https://arxiv.org/abs/2003.08302

#### 22. Legal / Regulatory Event Drift

**Thesis**

Court rulings, antitrust actions, and regulatory decisions often create underreacted repricing, especially in concentrated sectors or merger situations.

**Data needed**

- Legal-event calendar
- Company linkage to the case or ruling
- Historical event windows
- Sector and factor controls

**Sources**

- Supreme Court abnormal return study: https://arxiv.org/abs/1508.05751
- Activism and legal-event overlap example: https://www.nber.org/papers/w21227.pdf

#### Extra Equity Families Worth Tracking

- **BAB / low-beta relative value**: long low-beta / low-vol names and short high-beta names, especially when leverage constraints or retail speculation inflate the high-beta leg.
  Sources: https://www.nber.org/papers/w16601 and https://econpapers.repec.org/RePEc:eee:jfinec:v:111:y:2014:i:1:p:1-25
- **Illiquidity premium**: use Amihud illiquidity, spreads, and turnover to isolate structurally underowned names rather than simple size exposure.
  Sources: https://www.cis.upenn.edu/~mkearns/finread/amihud.pdf and https://cfr.ivo-welch.info/published/papers/amihud2020illiquidity.pdf
- **Days-to-cover / short-constraint squeeze setups**: treat days-to-cover as cleaner than raw short interest when looking for crowding, forced buying, or borrow-driven fragility.
  Sources: https://www.nber.org/papers/w21166 and https://www.nber.org/papers/w8494
- **Sector and style flow rotation**: track ETF and institutional style flows to express the trade through sectors or style baskets instead of single names.
  Sources: https://www.nber.org/papers/w10355 and https://www.sec.gov/rules-regulations/2001/11/actively-managed-exchange-traded-funds
- **SEO and lockup-expiry supply shocks**: new float, insider unlocks, and secondary issuance create mechanical supply that can dominate narrative in newly public or small-cap names.
  Sources: https://academic.oup.com/rof/article/18/3/1023/1571800 and https://www.anderson.ucla.edu/documents/areas/fac/finance/subra_lockup.pdf

### Rates and FX

#### 23. Relative Term-Structure RV

**Thesis**

Trade differences in cross-country curve shape, not just spot rate differentials. Forward-rate and multi-tenor curve gaps can forecast both bond and FX excess returns.

**Data needed**

- Sovereign zero curves
- Swap curves
- FX spot and forwards
- Inflation expectations

**Sources**

- Forward rates and FX: https://www.nber.org/papers/w11840
- Interest-rate-factor FX paper: https://www.sciencedirect.com/science/article/abs/pii/S0927539821000050

#### 24. Unspanned Inflation / Yield-Curve Residuals

**Thesis**

Some inflation and policy uncertainty is not fully captured by standard curve factors. That residual can drive both rates and FX returns.

**Data needed**

- Yield-curve factor model
- Inflation expectations
- Macro surprise data
- Bond and FX excess returns

**Sources**

- BIS spanning puzzle paper: https://www.bis.org/publ/work1320.htm
- Inflation and term structure: https://www.nber.org/papers/w8246

#### 25. Cross-Currency Basis Mean Reversion

**Thesis**

CIP deviations are often balance-sheet and hedging-demand shocks, not free arbitrage. Extremes in the basis can mean-revert once quarter-end or funding stress passes.

**Data needed**

- Cross-currency basis
- OIS / funding curves
- Repo and dealer stress proxies
- Quarter-end calendar

**Sources**

- Covered interest parity lost: https://www.bis.org/publ/qtrpdf/r_qt1609e.htm
- Hedging channel of exchange rates: https://www.federalreserve.gov/econres/ifdp/the-hedging-channel-of-exchange-rate-determination.htm

#### 26. Basis Term-Structure Carry

**Thesis**

The basis itself has a curve. Forward-starting or tenor-structure basis trades can harvest roll-down and carry when term structure becomes abnormally steep.

**Data needed**

- Multi-tenor basis curve
- Funding curves
- External imbalance data
- Hedge-flow proxies

**Sources**

- Fed IFDP 1283: https://www.federalreserve.gov/econres/ifdp/files/ifdp1283.pdf
- BIS on FX swaps and positions: https://www.bis.org/publ/qtrpdf/r_qt2309b.htm

#### 27. Quarter-End Funding Squeeze Trades

**Thesis**

Month-end and quarter-end balance-sheet windows create repeatable funding stress in basis-sensitive currencies and rates instruments.

**Data needed**

- Daily basis series
- Repo spreads
- Quarter-end calendar
- Dealer inventory constraints

**Sources**

- BIS liquidity spillovers: https://www.bis.org/publ/work836.htm
- Covered interest parity lost: https://www.bis.org/publ/qtrpdf/r_qt1609e.htm

#### 28. Fixing-Flow Window Trades

**Thesis**

WMR, ECB, and Tokyo fixing windows concentrate client flow and can create short-duration price distortions that differ materially from the rest of the trading day.

**Data needed**

- Intraday spot and forward prices
- Benchmark fix calendar
- Volume / order-book data

**Sources**

- Bank of England FX investigation: https://www.bankofengland.co.uk/-/media/boe/files/report/2014/foreign-exchange-market-investigation-report-by-lord-grabiner.pdf
- WM/R fix microstructure: https://www.nber.org/system/files/working_papers/w21518/w21518.pdf

#### 29. Treasury RV: Swap Spreads, On/Off-the-Run, Auction Cycle

**Thesis**

Rates relative value goes well beyond curve carry. Treasury vs swap spread dislocations, on-the-run / off-the-run gaps, and auction-cycle effects are distinct strategy families.

**Data needed**

- Treasury cash and futures prices
- Swap rates
- Auction calendar
- Balance-sheet and hedge-fund positioning proxies

**Sources**

- BIS Treasury and IRS relative-value overview: https://www.bis.org/publ/qtrpdf/r_qt2512y.htm
- CME Treasury calendar spread material: https://www.cmegroup.com/education/articles-and-reports/treasury-futures-calendar-spreads-with-tails

### Commodities, Energy, and Real Assets

#### 30. Curve Shape / Convenience-Yield State Trades

**Thesis**

Trade the level and curvature of the commodity curve when scarcity and convenience yield change. The edge is in the curve regime, not just outright backwardation.

**Data needed**

- Nearby and deferred futures
- Spot proxy
- Funding costs
- Inventory and storage data

**Sources**

- Commodity futures fundamentals: https://www.nber.org/papers/w13249
- EIA balance framework: https://www.eia.gov/finance/markets/crudeoil/balance.php

#### 31. Inventory-Level / Stock-to-Use Signals

**Thesis**

Absolute inventories versus seasonal norms can predict convergence pressure and risk premia in nearby futures and calendar spreads.

**Data needed**

- Inventory levels
- Seasonally adjusted stock-to-use
- Production and consumption
- Curve structure

**Sources**

- Commodity futures fundamentals: https://www.nber.org/papers/w13249
- Macrosynergy inventory overview: https://macrosynergy.com/research/how-inventory-levels-affect-commodity-futures-curves-and-returns/

#### 32. Inventory-Surprise Event Trading

**Thesis**

EIA and USDA report surprises often move the front of the curve faster than the outright complex, creating event-specific spread opportunities.

**Data needed**

- Release calendar
- Consensus expectations
- Intraday futures
- Historical surprise archive

**Sources**

- Short-run commodity dynamics: https://www.nber.org/papers/w3295
- EIA oil balance material: https://www.eia.gov/finance/markets/crudeoil/balance.php

#### 33. Seasonality / Harvest / Weather Windows

**Thesis**

Planting, harvest, driving season, winter heating, and maintenance cycles create recurring return and volatility windows that can be traded directly or used as filters.

**Data needed**

- Historical futures
- Crop / weather calendars
- Seasonal volatility
- Roll schedule

**Sources**

- Commodity return seasonality: https://www.sciencedirect.com/science/article/pii/S1059056024002934
- Commodity options seasonality: https://www.sciencedirect.com/science/article/abs/pii/S0378426612002646

#### 34. Freight and Logistics Dislocation Trades

**Thesis**

Port congestion, tanker rates, and route-specific freight spikes can break normal cross-region arbitrage and create location and timing spreads.

**Data needed**

- Freight indices
- Port and route data
- Regional spot prices
- Shipping-capacity data

**Sources**

- ICE freight products: https://www.ice.com/energy/freight
- IMF shipping-cost paper: https://www.imf.org/en/publications/wp/issues/2022/03/25/shipping-costs-and-inflation-515144

#### 35. Regional Basis / Location-Spread Strategies

**Thesis**

Hub-to-hub spreads such as WTI-Brent or Henry Hub versus regional gas hubs reflect transport constraints, local scarcity, and infrastructure bottlenecks.

**Data needed**

- Regional spot and futures
- Pipeline and storage data
- Delivery specs
- Outage and congestion data

**Sources**

- Geographic barriers and integration: https://www.nber.org/papers/w20247
- ICE NGX overview: https://www.ice.com/publicdocs/Product_Summary.pdf

#### 36. Crack, Spark, and Crush Margin Trades

**Thesis**

Input-output margin strategies often have cleaner economics than outright commodity direction because they tie directly to refinery, generator, or processor profitability.

**Data needed**

- Crude / gasoline / diesel
- Gas / power / heat-rate
- Soybean / meal / oil / biofuel series
- Utilization and outage data

**Sources**

- Crack spreads: https://www.cmegroup.com/education/articles-and-reports/introduction-to-crack-spreads
- EIA spark spread explainer: https://www.eia.gov/todayinenergy/includes/sparkspread_explain.php
- Soybean crush reference: https://www.cmegroup.com/education/courses/introduction-to-grains-and-oilseeds/understanding-soybean-crush

#### 37. Commodity-Producer Equity Linkage

**Thesis**

Producer equities can be treated as levered, imperfect, or nonlinear claims on the underlying commodity, creating relative-value opportunities between equity baskets and futures.

**Data needed**

- Producer equity returns
- Commodity futures
- Production mix and hedging disclosures
- Balance-sheet leverage

**Sources**

- Gold-mining evidence: https://www.nber.org/papers/w7075
- Energy producer asset-pricing linkages: https://www.nber.org/papers/w22914

### Crypto and Digital Assets

#### 38. Crypto Options Surface Relative Value

**Thesis**

Trade the rich/cheap pockets of BTC and ETH vol surfaces across tenor, skew, and smile rather than treating crypto options as simple directional bets.

**Data needed**

- Full option chain
- Greeks and IV by delta / tenor
- Realized vol
- OI and funding context

**Sources**

- CME options analytics: https://www.cmegroup.com/news/2025/options-analytics-greeks-implied-volatility.html
- Crypto options modeling paper: https://arxiv.org/abs/2403.16006

#### 39. Stablecoin Peg and Lending-Rate Plumbing

**Thesis**

Peg stress, borrow/lend rates, and redemption pressure can create separate relative-value opportunities that are only loosely connected to broad crypto beta.

**Data needed**

- Stablecoin spot quotes
- Borrow and lend rates
- Mint / redeem flows
- Reserve composition

**Sources**

- Stablecoin pegs paper: https://www.cambridge.org/core/services/aop-cambridge-core/content/view/1BB04806528A0A58032102A6D85D3CC1/S0022109025000134a.pdf/leverage-and-stablecoin-pegs.pdf
- BIS stablecoin considerations: https://www.bis.org/cpmi/publ/d220.htm

#### 40. Stablecoin FX Spillovers

**Thesis**

Stablecoins can function as parallel dollar rails and create pricing pressure in local FX markets, especially where capital controls or banking frictions matter.

**Data needed**

- Fiat / stablecoin pair quotes
- Stablecoin inflows
- Spot and forward FX
- Cross-market friction proxies

**Sources**

- IMF stablecoin spillover paper: https://www.imf.org/-/media/files/publications/wp/2026/english/wpiea2026056-source-pdf.pdf
- BIS stablecoin paper: https://www.bis.org/cpmi/publ/d220.htm

#### 41. Staking Unlock / Exit-Queue Basis

**Thesis**

ETH staking withdrawals, validator exit queues, and LST discounts create timing and liquidity trades that are structurally different from spot momentum.

**Data needed**

- Exit-queue data
- Withdrawal flows
- LST pricing
- Staking APR and borrow demand

**Sources**

- Ethereum withdrawals: https://ethereum.org/ur/staking/withdrawals/
- EIP-4895: https://eips.ethereum.org/EIPS/eip-4895

#### 42. Recursive LSD Leverage / Unwind Risk

**Thesis**

Looped leverage through stETH / wstETH and lending protocols creates nonlinear unwind risk that can be tracked before liquidations show up in price.

**Data needed**

- LST supply
- Lending utilization
- Liquidation thresholds
- Loop-depth proxies

**Sources**

- LSD leverage paper: https://arxiv.org/abs/2401.08610
- Liquid staking empirical paper: https://arxiv.org/abs/2401.16353

#### 43. Onchain Flow and Exchange-Reserve Regimes

**Thesis**

Exchange inflows/outflows, miner deposits, and stablecoin transfer velocity often shift before spot price fully reflects the change in regime.

**Data needed**

- Exchange balances
- Entity-adjusted flows
- Stablecoin transfer volume
- Cohort and miner metrics

**Sources**

- Glassnode exchange metrics: https://insights.glassnode.com/exchange-metrics/
- Network-price dynamics paper: https://arxiv.org/abs/1907.03577

#### 44. Perpetual Swap Microstructure

**Thesis**

Perps have unique mark-price, liquidation-band, and OI-reporting mechanics that create short-horizon structure trades beyond plain funding carry.

**Data needed**

- Tick trades
- Order book
- Mark, index, and last price
- Funding, OI, and liquidation prints

**Sources**

- OI and volume reconciliation paper: https://arxiv.org/abs/2310.14973
- Bybit mark-price methodology: https://www.bybit.com/en/help-center/article/Mark-Price-Calculation-Perpetual-Expiry-Contracts

#### 45. Cross-Exchange Lead-Lag / Venue-Quality Arbitrage

**Thesis**

Crypto price discovery is fragmented. Cleaner or faster venues often lead noisier ones, which creates transient relative-value opportunities if execution quality is strong.

**Data needed**

- Multi-venue trades and quotes
- Latency stamps
- Market-quality scores
- Transfer and withdrawal friction

**Sources**

- Coin Metrics TEF: https://coinmetrics.io/special-insights/trusted-exchange-framework/
- Latency and price discovery paper: https://www.cambridge.org/core/services/aop-cambridge-core/content/view/524F0B00D8E9BAC8723956A6E2187E57/S002210901900067Xa.pdf/orderflow_segmentation_liquidity_and_price_discovery_the_role_of_latency_delays.pdf

#### 46. Token Unlock / Vesting-Cliff Supply Overhang

**Thesis**

Large unlocks create predictable supply pressure when float is thin, liquidity is weak, and borrow is available.

**Data needed**

- Vesting schedule
- Unlock size
- Circulating supply
- Order-book depth

**Sources**

- Messari token unlocks API: https://docs.messari.io/api-reference/endpoints/token-unlocks/token-unlocks-api
- Cliff-unlock research note: https://messari.io/report/don-t-look-down-navigating-markets-around-cliff-unlocks

#### 47. Buyback / Burn / Emissions-Governance Repricing

**Thesis**

Protocol treasury policy can create structural repricing when revenue is redirected into buybacks, burns, or emissions reductions.

**Data needed**

- Protocol revenue
- Burn and buyback cadence
- Governance proposals
- Treasury and emissions schedule

**Sources**

- Vertex overview: https://messari.io/report/understanding-vertex-a-comprehensive-overview
- Binance tokenomics deep dive: https://research.binance.com/static/pdf/Tokenomics_Deep_Dive_Stefan_Piech_Shivam_Sharma.pdf

### Cross-Asset, Credit, and Relative Value

#### 48. Dispersion / Implied Correlation

**Thesis**

Trade the gap between index-implied correlation and single-name implied vol. This is a distinct cross-asset vol family, not just another options overlay.

**Data needed**

- Index and constituent IV
- Basket weights
- Realized correlation

**Sources**

- Dispersion trading evidence: https://www.sciencedirect.com/science/article/abs/pii/S1044028309000593
- Cboe implied correlation: https://www.cboe.com/us/indices/implied/

#### 49. Cross-Asset Volatility Risk Premium

**Thesis**

Rank and trade implied-minus-realized volatility across equities, rates, FX, credit, and commodities rather than running a single-asset short-vol book.

**Data needed**

- Implied vol across asset classes
- Realized vol
- Event filters
- Funding and carry metrics

**Sources**

- Federal Reserve VRP paper: https://www.federalreserve.gov/econres/feds/dynamic-estimation-of-volatility-risk-premia-and-investor-risk-aversion-from-option-implied-and-realized-volatilities.htm
- Cboe cross-asset VRP discussion: https://www.cboe.com/insights/posts/tariff-and-powell-risk-drive-elevated-cross-asset-vr-ps/

#### 50. Event Volatility / Catalyst Pricing

**Thesis**

Trade the pricing of known catalysts in options markets: earnings, macro releases, policy meetings, and other binary events.

**Data needed**

- Option chain
- Event calendar
- Historical post-event moves
- IV term structure

**Sources**

- CME event volatility calculator: https://www.cmegroup.com/tools-information/quikstrike/event-volatility-calculator.html
- Earnings vol-spread paper: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2551260

#### 51. Merger Arbitrage

**Thesis**

Trade deal spreads with financing, regulatory, borrow, and market-regime filters. This is one of the cleanest corporate event-driven families missing from the repo.

**Data needed**

- Deal database
- Consideration terms
- Borrow data
- Antitrust and legal milestones

**Sources**

- Mitchell and Pulvino: https://www.andreisimonov.com/N4106/pdf/MitchellPulvinoJFDec2001.pdf
- Limited arbitrage in M&A: https://www.sciencedirect.com/science/article/abs/pii/S0304405X02000727

#### 52. Capital Structure Arbitrage

**Thesis**

Exploit inconsistency between a company’s equity, bonds, and CDS / credit spread pricing, especially after shocks that hit one part of the capital structure faster than the others.

**Data needed**

- Equity prices and options
- Bonds or CDS spreads
- Structural model inputs
- Balance-sheet and default-risk variables

**Sources**

- Capital structure arbitrage study: https://www.mdpi.com/1911-8074/10/1/3
- CDS spread drivers via BIS: https://www.bis.org/publ/work181.htm

#### 53. Convertible Arbitrage

**Thesis**

Trade mispricing between a convertible bond and the embedded equity option, usually hedged against the underlying equity and credit risk.

**Data needed**

- Convertible terms
- Underlying equity and vol
- Credit spread inputs
- Borrow and financing rates

**Sources**

- Fidelity overview: https://institutional.fidelity.com/app/literature/item/9912569.html
- Tilburg convertible arbitrage analysis: https://research.tilburguniversity.edu/files/779871/98.pdf

## Bottom Line

The repo does **not** need more generic technical strategies right now.

The highest-value blind spots are:

- structural flows
- options-surface and dealer-positioning edges
- rates / curve RV
- event-driven corporate actions
- targeted alternative data with clear causal links

That is the practical expansion path. Everything else is mostly distraction.
