Sports Betting Pick Quality Enhancement Plan via Prediction Markets
===========================================================================

## Investigation Summary

The current sports betting system at findtorontoevents.ca/live-monitor/sports-betting.html
has excellent infrastructure but lacks integration with prediction market intelligence
that could significantly improve pick quality.

## Current System Strengths

1. **Multi-Sport Coverage**: NBA, NHL, NFL, MLB, CFL, MLS, NCAAF, NCAAB
2. **Canadian Book Coverage**: 9 legal sportsbooks with line shopping
3. **Situation Intelligence**: B2B fatigue, rest advantage, injuries, turnover margin, team ERA
4. **Professional Grading**: A+ to D scoring system with STRONG TAKE validation
5. **Risk Management**: Kelly Criterion sizing, circuit breakers, paper trading simulation

## Missing Integration Opportunities

### 1. Sports-Specific Prediction Markets

**Current Coverage (from `polymarket_signals.py`):**
- ❌ Sports markets explicitly filtered out (REJECT_KEYWORDS includes "nba", "nfl", "mlb", "nhl", etc.)
- ⚠️ Prediction market system focuses on crypto/equities/macros

**Missing High-Value Integration:**

#### A. Championship/Futures Markets
```python
# Examples of sports prediction markets available on Polymarket/Kalshi:
- "Will [Team] win the NBA Championship?"
- "Will [Player] win MVP?"
- "Will [Team] make the playoffs?"
- "Over/Under [Team] total wins"
- "Will Super Bowl 2026 exceed 50 million viewers?"
```

**Integration Strategy:**
- Create sports-market-friendly signal generators that don't filter sports keywords
- Map championship probabilities to moneyline opportunities
- Use futures markets as sentiment indicators for regular-season bets

#### B. Game Outcome Prediction Markets
```python
# Polymarket Yes/No markets for specific games:
- "Will the Warriors beat the Celtics on 2026-04-26?"
- "Will the total score exceed 220.5 points?"
```

**Quality Assessment Framework:**
- High volume + >70% consensus = STRONG TAKE confirmation
- Low liquidity + <60% consensus = Avoid (signal validation)

### 2. Cross-Market Arbitrage Detection

```php
// Architecture: Compare prediction market probabilities vs. sportsbook implied probabilities
$prediction_market_prob = get_polymarket_probability($event); // e.g., 0.75
$sportsbook_implied = 1 / $sportsbook_odds; // e.g., 0.60
$edge = ($prediction_market_prob - $sportsbook_implied) * $sportsbook_o; // EV calculation
```

**Use Cases:**
- Prediction market says 75% for Team A, sportsbook offers +200 (+EV)
- Sharp money indicator: Large whale positions on prediction markets
- Retail disconnect: Public betting percentages vs. prediction market consensus

### 3. Whale Tracking Integration

**Current Infrastructure:** `polymarket_whale_tracker.py` already exists
- Top 15 traders tracked
- Historical win rates (Bayesian posterior)
- Position analysis for conviction

**Missing Integration:**
- Map crypto whale activity to sports betting opportunities
- Track correlation: do traders who win on crypto also win on sports markets?
- Risk-on/risk-off sentiment: Use crypto prediction markets as macro sentiment

## Proposed Integration Architecture

### Phase 1: Sports Market Signal Infrastructure

```python
# File: prediction_market_agents/sports_polymarket_signals.py

class SportsMarketGenerator:
    """Generate sports picks from Polymarket without rejecting sports keywords"""

    SPORT_ACCEPT_KEYWORDS = (
        "championship", "finals", "playoffs", "mvp", "super bowl",
        "world series", "stanley cup", "nba finals", "game 7",
    )

    def normalize_sport_event(self, market_question):
        """Map "Will the Lakers win tonight?" -> Lakers moneyline pick"""
        # Extract team names, venue, date
        # Map to standard sports event format
        pass

    def calculate_ev_from_prediction_probability(self, pred_prob, sportsbook_odds):
        """Calculate EV if prediction market is more accurate than sportsbooks"""
        sportsbook_implied = 1 / sportsbook_odds
        edge = (pred_prob - sportsbook_implied) * sportsbook_odds
        return edge

    @staticmethod
    def convert_prediction_to_sports_pick(market, sportsbook_odds):
        """Create lm_sports_daily_picks row from prediction market data"""
        return {
            'sport': market['sport_type'],
            'home_team': market['home_team'],
            'away_team': market['away_team'],
            'market': 'moneyline',
            'outcome_name': market['predicted_winner'],
            'best_book': 'prediction_market_converted',
            'best_odds': sportsbook_odds,
            'ev_pct': market['calculated_ev'],
            'kelly_bet': calculate_kelly(market['calculated_ev'], sportsbook_odds),
            'algorithm': 'prediction_market_sports_v1',
            'prediction_market_confidence': market['probability'],
            'prediction_market_volume': market['volume'],
        }
```

### Phase 2: Cross-Market Consensus Integration

```python
# File: prediction_market_agents/cross_sports_prediction_consensus.py

def build_sports_consensus(sports_event_id):
    """
    Combine multiple prediction signals for the same sports event:
    1. Traditional value analysis (existing EV% calculation)
    2. Prediction market probability (Polymarket/Kalshi)
    3. Whale tracker positions (if traders also active in sports markets)
    4. Sharp bookmaker movement (Pinnacle vs. retail books)
    """

    consensus_score = 0.0
    sources = []

    # Source 1: Traditional EV%
    ev_signal = calculate_traditional_ev(sports_event_id)
    if ev_signal['ev_pct'] > 5.0:
        consensus_score += ev_signal['ev_pct'] * 0.4  # 40% weight
        sources.append('traditional_ev')

    # Source 2: Prediction market probability
    pm_signal = get_prediction_market_signal(sports_event_id)
    if pm_signal:
        consensus_score += pm_signal['edge'] * 0.3  # 30% weight
        sources.append('prediction_market')

    # Source 3: Whale tracker (if available for this market)
    whale_signal = get_whale_tracker_sports_positions(sports_event_id)
    if whale_signal:
        consensus_score += whale_signal['conviction'] * 0.2  # 20% weight
        sources.append('whale_tracker')

    # Source 4: Sharp movement signal
    sharp_signal = get_sharp_line_movement(sports_event_id)
    if sharp_signal:
        consensus_score += sharp_signal['movement'] * 0.1  # 10% weight
        sources.append('sharp_movement')

    return {
        'event_id': sports_event_id,
        'consensus_score': consensus_score,
        'sources': sources,
        'recommendation': calculate_final_recommendation(consensus_score),
    }
```

### Phase 3: Database Integration

```sql
-- Add prediction market columns to existing tables
ALTER TABLE lm_sports_daily_picks ADD COLUMN (
    prediction_market_source VARCHAR(50),
    prediction_market_confidence DECIMAL(5,4),
    prediction_market_volume DECIMAL(15,2),
    prediction_market_updated_at TIMESTAMP,
    consensus_score DECIMAL(5,4)
);

-- New table for sports-specific prediction market mapping
CREATE TABLE lm_sports_prediction_markets (
    id INT AUTO_INCREMENT PRIMARY KEY,
    event_id VARCHAR(50) NOT NULL UNIQUE,
    polymarket_id VARCHAR(100),
    kalshi_id VARCHAR(100),
    sport VARCHAR(50),
    question TEXT,
    yes_probability DECIMAL(5,4),
    no_probability DECIMAL(5,4),
    volume_usd DECIMAL(15,2),
    whale_positions JSON,
    updated_at TIMESTAMP,
    INDEX (event_id),
    INDEX (sport),
    INDEX (volume_usd)
);

-- Update sports_picks.php to include prediction market augmentation
-- File: live-monitor/api/sports_picks.php modification:
function sports_action_today_with_pm($mysqli) {
    // Load traditional picks
    $traditional_picks = sports_action_today($mysqli);

    // Load prediction market signals
    $pm_signals = $mysqli->query("SELECT * FROM lm_sports_prediction_markets
                                   WHERE updated_at > DATE_SUB(NOW(), INTERVAL 2 HOUR)");

    // Merge and recalculate EV with prediction market probability
    foreach ($pm_signals as $signal) {
        $pm_ev = ($signal['yes_probability'] - traditional_implied) * sportsbook_odds;
        if ($pm_ev > traditional_ev) {
            // Use prediction market-enhanced EV
            update_pick_consensus_score($signal['event_id'], $pm_ev);
        }
    }
}
```

## Implementation Roadmap

### Week 1-2: Infrastructure Setup
- [ ] Create `sports_polymarket_signals.py` without sports filtering
- [ ] Parse sports markets (championship, MVP, game outcomes)
- [ ] Map prediction markets to sports events (team names, dates, venues)
- [ ] Database schema additions (lm_sports_prediction_markets table)

### Week 3-4: Signal Generation
- [ ] Implement prediction market → sports pick conversion
- [ ] EV calculation using prediction market probabilities
- [ ] Integration with existing Kell Criterion sizing
- [ ] Whale filtering for sports markets only

### Week 5-6: Consensus Building
- [ ] Cross-market consensus engine for sports
- [ ] Weighted scoring (40% traditional %, 30% PM %, 20% whale %, 10% sharp %)
- [ ] Backtest on historical prediction market data vs. sportsbook odds
- [ ] Evaluate improvement in win rate / ROI

### Week 7+: Production Deployment
- [ ] Live monitoring of prediction market vs. sportsbook divergences
- [ ] Alert system for high-confidence arbitrage opportunities
- [ ] Dashboard visualization (prediction market probability alongside traditional EV)
- [ ] A/B testing: PM-enhanced picks vs. traditional-only picks

## Expected Quality Improvements

**Hypothesis:** Prediction markets are more efficient than retail sportsbooks
- Retail sportsbooks include "vig" and are influenced by public betting bias
- Prediction markets (especially with whale tracking) reflect sharp money more accurately
- Divergences can identify "sharp v. retail" arbitrage opportunities

**Key Metrics to Track:**
1. Win rate improvement (currently ~22% on small sample)
2. ROI improvement (currently +19.87% on 9 settled bets)
3. STRONG TAKE accuracy rate
4. False positive reduction (fewer losing STRONG TAKE picks)

## Risks and Mitigations

**Risk 1: Low liquidity on sports prediction markets**
- Mitigation: Only use markets with >$10,000 volume
- Fallback: Revert to traditional EV% if PM liquidity insufficient

**Risk 2: Event mapping failures (team name mismatches)**
- Mitigation: Comprehensive team name alias system (ESPN IDs, teamcodes, common nicknames)
- Manual review for mapping confidence <80%

**Risk 3: Prediction market manipulation or low-quality data**
- Mitigation: Cross-validate with sharp bookmaker movements
- Exclude single-trader markets (diversified whale tracker requirement)

## Technical Requirements

- PHP 5.2+ for API compatibility
- Python 3.8+ for prediction market scraping
- MySQL database with JSON columns for whale data
- Cron jobs for: PM scraping (every 30 min), consensus building (every 15 min), pick generation (hourly)

## Next Steps

1. **Immediate (Today)**:
   - Audit current sports prediction market availability on Polymarket/Kalshi
   - Test market scraping for a sample of NBA/NHL games
   - Map team name normalization for major leagues

2. **This Week**:
   - Deploy sports-aware prediction market scraper
   - Create lm_sports_prediction_markets table
   - Implement basic PM → sports pick conversion

3. **This Month**:
   - Integrate with existing sports_picks.php
   - Deploy cross-market consensus engine
   - Backtest on historical data (February 2026 audit baseline)

---

**Generated:** 2026-04-25
**System Version:** Sports Betting v1.0 + Prediction Market Aggregation v2.0
**Target:** Increase STRONG TAKE accuracy from current baseline using prediction market intelligence