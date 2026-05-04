# PR4: Polymarket Alpha Ingestion for External Signal Weighting

> Enhancement #4 from ENHANCEMENTS_ROADMAP_V2.md
> Effort: 1-2 hours | Impact: MEDIUM-HIGH | Status: PROPOSED

## Problem

No connection between internal predictions and prediction market signals. When Polymarket prices 51.5% chance of "China invades Taiwan by 2027" or Bitcoin $200K at 4.2%, these are externally vetted probability estimates that should inform asset class exposure decisions. Currently these signals are invisible to the audit system.

## Solution

Integrate Polymarket API (via `polymarket` skill) to:
1. Fetch live prediction market prices for macro/crypto events
2. Extract implied probabilities as external alpha signals
3. Weight internal picks based on alignment with prediction markets

### What Polymarket Provides

- Decentralized prediction market with real money at stake
- Implied probabilities backed by liquidity (not just surveys)
- Markets on: crypto prices, Fed decisions, geopolitical events, tech milestones
- Free API access via polymarket skill

### Architecture

```
Current:  MySQL picks → universal_pick_resolver → audit_trail → dashboard (no external validation)

Proposed: MySQL picks ─┐
                       ├→ universal_pick_resolver → audit_trail → dashboard
        Polymarket ───┘            ↓
                            External Signal Weighting (NEW)
                                     ↓
                        Alignment Score: how well does this pick align
                        with prediction market consensus?
```

### New Files

```
tools/alpha/
├── polymarket_fetch.py       # Polymarket API wrapper
├── polymarket_config.yaml    # Tracked markets, refresh interval
└── alignment_scorer.py       # Score pick alignment with Polymarket consensus

data/external/
└── polymarket_prices.json    # Cached market prices (refreshed every 4h)
```

### Implementation Steps

1. Load `polymarket` skill: `skill_view(name='polymarket')`
2. Identify key markets to track:
   - Bitcoin price targets: >$200K by Dec 2025 (~4.2%)
   - Fed rate decisions: Cut in June (~0.0%)
   - Geopolitical: China/Taiwan invasion 2027 (~51.5%)
   - Ethereum merge successor events
3. Create `polymarket_config.yaml`:
   ```yaml
   markets:
     - id: "bitcoin-200k-2025"
       query: "Bitcoin above $200,000 by end of 2025"
       asset_classes: [crypto]
       refresh_hours: 4
     - id: "fed-cut-june"
       query: "Federal Reserve cut rates in June"
       asset_classes: [bonds, equities]
       refresh_hours: 4
     - id: "china-taiwan-2027"
       query: "China invades Taiwan by 2027"
       asset_classes: [equities, commodities]
       refresh_hours: 24
   ```
4. Create `alignment_scorer.py`:
   - If pick is "long BTC" and Polymarket shows 60% chance of $200K → alignment_boost = +0.15
   - If pick is "long equities" and Polymarket shows 51% invasion → alignment_boost = -0.10
5. Wire output into `universal_pick_resolver` as `polymarket_alignment` field
6. Display in `/audit` dashboard as "Market Consensus" column

### Integration Points

- `polymarket` skill: fetch markets, prices, orderbooks
- `cronjob` tool: refresh prices every 4 hours
- `trading-audit-system` skill: add `polymarket_alignment` to pick schema

### Verification

- Fetch live prices: `curl` test from polymarket skill
- Verify alignment scoring logic with test cases
- Check price cache refreshes on schedule

### Live Test Results (2026-05-04)

```
Bitcoin $200K by 2025:      4.2% (very low — market skeptical)
Fed rate cut June:          0.0% (virtually impossible)
China invades Taiwan 2027:  51.5% (coin flip — significant geopolitical risk)
BTC top gainer June 6:      100% (already resolved)
```

These prices inform strategy:
- Low Fed cut odds → avoid rate-sensitive bond plays
- High invasion odds → consider defensive equities, commodities
- Low BTC $200K → treat ultra-bullish crypto picks skeptically

### Risks

- Polymarket API rate limits — cache aggressively
- Market liquidity affects price accuracy — filter by volume
- Correlation may be spurious — validate with historical data

---

### PR Checklist

- [ ] Create `tools/alpha/polymarket_fetch.py`
- [ ] Create `tools/alpha/polymarket_config.yaml` with initial markets
- [ ] Create `tools/alpha/alignment_scorer.py`
- [ ] Add cron job for price refresh
- [ ] Integrate alignment score into `universal_pick_resolver`
- [ ] Display in `/audit` dashboard
- [ ] Add tests: `tests/alpha/test_polymarket_fetch.py`
- [ ] Document in CHATWITHCLAUDE.MD