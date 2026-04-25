-- Sports Prediction Market Integration Database Schema
-- ==================================================
-- This SQL adds necessary tables and columns to integrate
-- prediction market data with the existing sports betting system.

-- Table 1: Sports-specific prediction market mapping
-- Tracks prediction market data for sports events
CREATE TABLE IF NOT EXISTS lm_sports_prediction_markets (
    id INT AUTO_INCREMENT PRIMARY KEY,
    event_id VARCHAR(50) NOT NULL COMMENT 'Sports event identifier',
    polymarket_id VARCHAR(100) COMMENT 'Polymarket market ID (if applicable)',
    kalshi_id VARCHAR(100) COMMENT 'Kalshi market ID (if applicable)',
    sport VARCHAR(50) NOT NULL COMMENT 'Sport type: basketball_nba, icehockey_nhl, etc.',
    market_type VARCHAR(50) DEFAULT 'moneyline' COMMENT 'Type of market: moneyline, spread, total, futures',
    question TEXT COMMENT 'Original prediction market question',
    outcome_name VARCHAR(100) COMMENT 'Winning outcome name',

    -- Probability data
    yes_probability DECIMAL(5,4) NOT NULL COMMENT 'Yes outcome probability (0-1)',
    no_probability DECIMAL(5,4) NOT NULL COMMENT 'No outcome probability (0-1)',
    prediction_confidence DECIMAL(5,4) COMMENT 'Overall confidence in prediction (0-1)',

    -- Volume and liquidity
    volume_usd DECIMAL(15,2) DEFAULT 0.00 COMMENT 'Trading volume in USD',
    liquidity_score DECIMAL(5,4) COMMENT 'Liquidity quality (0-1)',

    -- Whale and trader data
    whale_positions JSON COMMENT 'Top trader positions and conviction',
    trader_count INT DEFAULT 0 COMMENT 'Number of unique traders',
    sharp_consent DECIMAL(5,4) COMMENT 'Consensus among top traders',

    -- Event details
    home_team VARCHAR(100) COMMENT 'Home team (normalized name)',
    away_team VARCHAR(100) COMMENT 'Away team (normalized name)',
    commence_time DATETIME COMMENT 'Event start time',
    resolution_date DATETIME COMMENT 'Prediction market resolution date',

    -- Calculated betting metrics
    sportsbook_implied_prob DECIMAL(5,4) COMMENT 'Sportsbook implied probability',
    prediction_edge DECIMAL(5,4) COMMENT 'Edge: prediction_prob - sportsbook_implied',
    calculated_ev_pct DECIMAL(5,2) COMMENT 'Calculated Expected Value %',
    kelly_fraction DECIMAL(5,4) COMMENT 'Recommended Kelly fraction',

    -- Status and flags
    status VARCHAR(20) DEFAULT 'active' COMMENT 'active, expired, resolved, invalid',
    is_high_confidence TINYINT(1) DEFAULT 0 COMMENT 'Flag for high-confidence picks',
    is_arbitrage TINYINT(1) DEFAULT 0 COMMENT 'Flag for arbitrage opportunities',

    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT 'First seen',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'Last update',
    resolved_at TIMESTAMP NULL COMMENT 'When prediction market resolved',

    -- Indexes
    UNIQUE KEY uk_event_type (event_id, market_type),
    INDEX idx_sport (sport),
    INDEX idx_status (status),
    INDEX idx_volume (volume_usd),
    INDEX idx_confidence (prediction_confidence),
    INDEX idx_commence (commence_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Sports prediction market mapping table';

-- Table 2: Cross-market signal aggregation
-- Combines traditional EV, prediction market, and other signals
CREATE TABLE IF NOT EXISTS lm_sports_cross_market_signals (
    id INT AUTO_INCREMENT PRIMARY KEY,
    event_id VARCHAR(50) NOT NULL COMMENT 'Sports event identifier',
    sport VARCHAR(50) NOT NULL,

    -- Signal components
    traditional_ev_pct DECIMAL(5,2) COMMENT 'EV% from traditional value analysis',
    prediction_market_signal DECIMAL(5,4) COMMENT 'Signal from prediction markets (-1 to +1)',
    whale_tracker_signal DECIMAL(5,4) COMMENT 'Signal from whale tracker positions',
    sharp_movement_signal DECIMAL(5,4) COMMENT 'Signal from sharp bookmaker movement',

    -- Aggregated consensus
    consensus_score DECIMAL(5,2) COMMENT 'Weighted combined score (-100 to +100)',
    consensus_level VARCHAR(20) COMMENT 'Classification: strong_take, take, lean, skip',
    signal_sources JSON COMMENT 'List of contributing sources and weights',

    -- Final pick recommendations
    recommended_action VARCHAR(20) COMMENT 'LONG, SHORT, or SKIP',
    recommended_sizing DECIMAL(5,4) COMMENT 'Suggested position size (0-1)',
    confidence_score DECIMAL(5,4) COMMENT 'Overall confidence (0-1)',

    -- Performance tracking
    actual_result VARCHAR(20) COMMENT 'Actual outcome when resolved',
    actual_pnl DECIMAL(10,2) COMMENT 'Actual profit/loss when resolved',
    roi_pct DECIMAL(5,2) COMMENT 'Return on investment %',

    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP NULL,

    -- Indexes
    UNIQUE KEY uk_event (event_id),
    INDEX idx_sport (sport),
    INDEX idx_consensus (consensus_score),
    INDEX idx_action (recommended_action),
    INDEX idx_confidence (confidence_score)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Cross-market signal aggregation';

-- Table 3: Sports prediction market performance tracking
-- Tracks accuracy of prediction market vs traditional methods
CREATE TABLE IF NOT EXISTS lm_sports_pm_performance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    prediction_market_id VARCHAR(100) COMMENT 'Original PM market ID',
    event_id VARCHAR(50) COMMENT 'Associated sports event',

    -- Prediction accuracy
    predicted_outcome VARCHAR(100) COMMENT 'Yes/No or team name',
    predicted_probability DECIMAL(5,4) COMMENT 'Market probability at pick time',
    actual_outcome VARCHAR(100) COMMENT 'Win/lose or team name',
    outcome_correct TINYINT(1) COMMENT '1 if prediction was correct',

    -- Betting performance
    entry_odds DECIMAL(5,2) COMMENT 'Sportsbook odds at entry',
    bet_amount DECIMAL(10,2) DEFAULT 0.00 COMMENT 'Amount bet (paper)',
    potential_payout DECIMAL(10,2) COMMENT 'Potential payout',
    actual_pnl DECIMAL(10,2) DEFAULT 0.00 COMMENT 'Actual profit/loss',
    roi_pct DECIMAL(5,2) COMMENT 'Return on investment %',

    -- Market quality metrics
    market_volume_usd DECIMAL(15,2) COMMENT 'Volume when pick was made',
    trader_count INT COMMENT 'Number of traders',
    sharp_consensus DECIMAL(5,4) COMMENT 'Sharp trader consensus',

    -- Timing
    pick_timestamp TIMESTAMP COMMENT 'When pick was made',
    event_timestamp TIMESTAMP COMMENT 'When event occurred',
    resolution_timestamp TIMESTAMP COMMENT 'When market resolved',

    -- Comparative analysis
    comparison_source VARCHAR(50) COMMENT 'traditional_ev or other_method',
    comparison_accuracy DECIMAL(5,4) COMMENT 'Accuracy of comparison method',
    comparison_roi_pct DECIMAL(5,2) COMMENT 'ROI of comparison method',
    improvement_over_comparison DECIMAL(5,2) COMMENT 'PM accuracy minus comparison accuracy',

    -- Metadata
    notes TEXT COMMENT 'Additional context or analysis',
    tags JSON COMMENT 'Categorization tags',

    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_market_id (prediction_market_id),
    INDEX idx_event (event_id),
    INDEX idx_correct (outcome_correct),
    INDEX idx_roi (roi_pct),
    INDEX idx_pick_time (pick_timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Prediction market performance tracking';

-- Table 4: Sports event to prediction market mapping normalization
-- Handles team name aliases and event matching
CREATE TABLE IF NOT EXISTS lm_sports_event_normalization (
    id INT AUTO_INCREMENT PRIMARY KEY,

    -- Sportsbook event identifier
    sportsbook_event_id VARCHAR(50) NOT NULL,
    sportsbook_source VARCHAR(50) DEFAULT 'the_odds_api',

    -- Normalized team names
    sport VARCHAR(50) NOT NULL,
    normalized_home_team VARCHAR(100) NOT NULL,
    normalized_away_team VARCHAR(100) NOT NULL,

    -- Original team names (as received)
    original_home_team VARCHAR(100),
    original_away_team VARCHAR(100),

    -- Prediction market mapping
    polymarket_event_id VARCHAR(100),
    kalshi_event_id VARCHAR(100),

    -- Event timing
    commence_time DATETIME NOT NULL,
    date_window_start DATETIME COMMENT 'Matching window start',
    date_window_end DATETIME COMMENT 'Matching window end',

    -- Confidence in mapping
    mapping_confidence DECIMAL(5,4) COMMENT 'How confident we are in the mapping (0-1)',
    mapping_method VARCHAR(50) COMMENT 'manual, fuzzy_match, date_team_match, etc.',

    -- Status
    status VARCHAR(20) DEFAULT 'active' COMMENT 'active, expired, resolved',

    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    -- Indexes
    UNIQUE KEY uk_sportsbook_event (sportsbook_event_id),
    INDEX idx_teams (normalized_home_team, normalized_away_team),
    INDEX idx_polymarket (polymarket_event_id),
    INDEX idx_kalshi (kalshi_event_id),
    INDEX idx_time (commence_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Event normalization and mapping table';

-- Table 5: Prediction market arbitraged opportunities
-- Tracks situations where prediction market and sportsbook odds diverge significantly
CREATE TABLE IF NOT EXISTS lm_sports_arbitrage_opportunities (
    id INT AUTO_INCREMENT PRIMARY KEY,
    event_id VARCHAR(50) NOT NULL,
    sport VARCHAR(50) NOT NULL,
    event_time DATETIME NOT NULL,

    -- Odds comparison
    sportsbook_team VARCHAR(100) COMMENT 'Team from sportsbook',
    sportsbook_odds DECIMAL(5,2) COMMENT 'Sportsbook decimal odds',
    sportsbook_implied_prob DECIMAL(5,4) COMMENT 'Sportsbook implied probability',

    prediction_market_probability DECIMAL(5,4) COMMENT 'PM probability',
    prediction_market_team VARCHAR(100) COMMENT 'Team from PM question',

    -- Arbitrage metrics
    price_difference_pct DECIMAL(5,2) COMMENT 'Percentage price difference',
    arbitrage_potential DECIMAL(5,4) COMMENT 'Calculated arbitrage profit',
    arbitrage_score DECIMAL(5,2) COMMENT 'Score indicating arbitrage quality',

    -- Volume and trust
    pm_volume_usd DECIMAL(15,2) COMMENT 'PM trading volume',
    confidence_score DECIMAL(5,4) COMMENT 'Overall confidence in arbitrage',

    -- Action taken
    action_taken VARCHAR(50) COMMENT 'pick_generated, placed, skipped, etc.',
    action_timestamp TIMESTAMP,
    pick_id VARCHAR(100) COMMENT 'Related pick ID if action taken',

    -- Performance if acted upon
    outcome_correct TINYINT(1),
    actual_pnl DECIMAL(10,2),
    roi_pct DECIMAL(5,2),

    -- Metadata
    description TEXT COMMENT 'Human-readable description of opportunity',
    market_question TEXT COMMENT 'Original PM question',

    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    -- Indexes
    INDEX idx_event (event_id),
    INDEX idx_arbitrage_score (arbitrage_score),
    INDEX idx_time (event_time),
    INDEX idx_action (action_taken)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Arbitrage opportunity tracker';

-- Add prediction market fields to existing sports_bets table
ALTER TABLE lm_sports_bets
ADD COLUMN IF NOT EXISTS prediction_market_id VARCHAR(100) COMMENT 'Associated prediction market ID',
ADD COLUMN IF NOT EXISTS prediction_market_prob DECIMAL(5,4) COMMENT 'PM probability at pick time',
ADD COLUMN IF NOT EXISTS pm_enhanced_ev_pct DECIMAL(5,2) COMMENT 'EV including PM data',
ADD COLUMN IF NOT EXISTS pm_consent_score DECIMAL(5,2) COMMENT 'Consensus score including PM',
ADD COLUMN IF NOT EXISTS pm_sources JSON COMMENT 'List of PM sources used';

-- Add prediction market fields to existing sports_daily_picks table
ALTER TABLE lm_sports_daily_picks
ADD COLUMN IF NOT EXISTS prediction_market_source VARCHAR(50) COMMENT 'PM source (polymarket, kalshi, etc.)',
ADD COLUMN IF NOT EXISTS prediction_market_confidence DECIMAL(5,4) COMMENT 'PM confidence (0-1)',
ADD COLUMN IF NOT EXISTS prediction_market_volume DECIMAL(15,2) COMMENT 'PM trading volume USD',
ADD COLUMN IF NOT EXISTS prediction_market_updated_at TIMESTAMP COMMENT 'When PM data was last updated',
ADD COLUMN IF NOT EXISTS consensus_score DECIMAL(5,2) COMMENT 'Cross-market consensus score',
ADD COLUMN IF NOT EXISTS is_pm_enhanced TINYINT(1) DEFAULT 0 COMMENT 'Flag if PM data was used';

-- Views for common queries

-- View 1: High-confidence sports picks combining all signals
CREATE OR REPLACE VIEW vw_sports_high_confidence_picks AS
SELECT
    p.id,
    p.sport,
    p.home_team,
    p.away_team,
    p.best_odds,
    p.ev_pct,
    p.recommendation,
    p.rating_grade,
    p.kelly_bet,
    p.commence_time,

    pm.question,
    pm.yes_probability,
    pm.volume_usd,
    pm.whale_positions,
    pm.predicted_ed_pct,
    pm.calculation_ev_pct,

    cs.consensus_score,
    cs.consensus_level,
    cs.recommended_action,
    cs.confidence_score

FROM lm_sports_daily_picks p
LEFT JOIN lm_sports_prediction_markets pm ON p.event_id = pm.event_id
LEFT JOIN lm_sports_cross_market_signals cs ON p.event_id = cs.event_id
WHERE
    p.status = 'pending'
    AND (p.ev_pct >= 6.0 OR pm.calculated_ev_pct >= 6.0)
ORDER BY
    cs.consensus_score DESC,
    p.ev_pct DESC
LIMIT 50;

-- View 2: Arbitrage opportunities (price differences > 5%)
CREATE OR REPLACE VIEW vw_sports_arbitrage_opportunities AS
SELECT
    ao.id,
    ao.event_id,
    ao.sport,
    ao.sportsbook_team,
    ao.sportsbook_odds,
    ao.prediction_market_probability,
    ao.price_difference_pct,
    ao.arbitrage_potential,
    ao.arbitrage_score,
    ao.pm_volume_usd,
    ao.confidence_score,
    ao.created_at

FROM lm_sports_arbitrage_opportunities ao
WHERE
    ao.price_difference_pct >= 5.0
    AND ao.confidence_score >= 0.65
    AND ao.pm_volume_usd >= 10000.0
    AND ao.action_taken IN ('pick_generated', NULL)
ORDER BY
    ao.arbitrage_score DESC,
    ao.pm_volume_usd DESC;

-- View 3: Prediction market performance summary
CREATE OR REPLACE VIEW vw_sports_pm_performance_summary AS
SELECT
    sport,
    market_type,
    avg(predicted_probability) as avg_probability,
    avg(outcome_correct) as accuracy,
    count(*) as total_picks,
    sum(case when outcome_correct = 1 then 1 else 0 end) as wins,
    avg(roi_pct) as avg_roi,
    avg(improvement_over_comparison) as avg_improvement

FROM lm_sports_pm_performance
GROUP BY
    sport,
    market_type
ORDER BY
    avg_accuracy DESC,
    avg_roi DESC;

-- Insert initial sample data for testing
INSERT IGNORE INTO lm_sports_event_normalization (
    sportsbook_event_id,
    sport,
    normalized_home_team,
    normalized_away_team,
    commence_time
) VALUES
    ('sample_nba_game_001', 'basketball_nba', 'Los Angeles Lakers', 'Boston Celtics', '2026-04-26 23:30:00'),
    ('sample_nhl_game_001', 'icehockey_nhl', 'Edmonton Oilers', 'Boston Bruins', '2026-04-27 19:00:00'),
    ('sample_nfl_game_001', 'americanfootball_nfl', 'Kansas City Chiefs', 'Philadelphia Eagles', '2026-02-09 18:30:00');

-- Grant permissions (adjust for your database user)
-- GRANT SELECT, INSERT, UPDATE, DELETE ON ejaguiar1_sportsbet.lm_sports_prediction_markets TO 'sports_user'@'localhost';
-- GRANT SELECT, INSERT, UPDATE, DELETE ON ejaguiar1_sportsbet.lm_sports_cross_market_signals TO 'sports_user'@'localhost';
-- GRANT SELECT, INSERT, UPDATE, DELETE ON ejaguiar1_sportsbet.lm_sports_pm_performance TO 'sports_user'@'localhost';
-- GRANT SELECT, INSERT, UPDATE, DELETE ON ejaguiar1_sportsbet.lm_sports_event_normalization TO 'sports_user'@'localhost';
-- GRANT SELECT, INSERT, UPDATE, DELETE ON ejaguiar1_sportsbet.lm_sports_arbitrage_opportunities TO 'sports_user'@'localhost';

-- Add indexes for better performance
ALTER TABLE lm_sports_prediction_markets ADD INDEX idx_outcome_name (outcome_name);
ALTER TABLE lm_sports_prediction_markets ADD INDEX idx_is_high_confidence (is_high_confidence);
ALTER TABLE lm_sports_prediction_markets ADD INDEX idx_is_arbitrage (is_arbitrage);

-- Add constraints (optional)
-- ALTER TABLE lm_sports_prediction_markets ADD CONSTRAINT chk_yes_no_prob CHECK (yes_probability >= 0 AND yes_probability <= 1 AND no_probability >= 0 AND no_probability <= 1);
-- ALTER TABLE lm_sports_prediction_markets ADD CONSTRAINT chk_prob_sum CHECK (yes_probability + no_probability <= 1.0);

COMMIT;

-- End of schema