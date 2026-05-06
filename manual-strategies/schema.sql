-- Manual Strategy Consensus Tracking Schema
-- Tracks AI predictions, manual pattern signals, and resolution outcomes

-- Main table: Pattern-based signals with AI consensus
CREATE TABLE manual_signals (
    id INT AUTO_INCREMENT PRIMARY KEY,
    signal_id VARCHAR(50) UNIQUE NOT NULL,  -- manual-{pattern}-{timestamp}
    pattern_name VARCHAR(100) NOT NULL,     -- e.g., "ai-consensus-breakout", "social-velocity-spike"
    asset_class ENUM('crypto', 'stocks', 'forex', 'futures', 'sports', 'events', 'meme') NOT NULL,
    
    -- Signal specifics
    ticker VARCHAR(50),
    direction ENUM('long', 'short', 'neutral') DEFAULT 'long',
    entry_price DECIMAL(18, 8),
    target_price DECIMAL(18, 8),
    stop_loss DECIMAL(18, 8),
    confidence_score DECIMAL(5, 2),  -- 0.00-1.00 aggregated
    
    -- AI Consensus tracking
    ai_models_used JSON,  -- ["gemini", "hy3", "claude", "gpt-4o"]
    ai_consensus_vote VARCHAR(20),  -- 'unanimous', 'majority', 'split', 'contrarian'
    ai_individual_scores JSON,  -- {"gemini": 0.82, "hy3": 0.75, ...}
    ai_genius_detection VARCHAR(50),  -- which AI(s) historically accurate
    
    -- Pattern metadata
    signal_sources JSON,  -- {"coingecko": true, "reddit": true, ...}
    pattern_parameters JSON,  -- pattern-specific config
    
    -- Lifecycle tracking
    status ENUM('active', 'resolved', 'expired', 'cancelled') DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expected_resolution DATE,  -- when we expect to know outcome
    resolved_at TIMESTAMP NULL,
    
    -- Outcome (filled after resolution)
    outcome ENUM('win', 'loss', ' breakeven', 'expired') NULL,
    exit_price DECIMAL(18, 8) NULL,
    pnl_percent DECIMAL(8, 4) NULL,
    max_drawdown DECIMAL(8, 4) NULL,
    holding_days INT NULL,
    
    -- Performance tracking by AI/model
    ai_accuracy_post_fact JSON NULL,  -- {"gemini": "correct", "hy3": "wrong", ...}
    
    -- Pattern performance over time
    pattern_cumulative_wr DECIMAL(5, 2) NULL,  -- win rate for this pattern
    pattern_cumulative_pf DECIMAL(5, 2) NULL,  -- profit factor for this pattern
    
    INDEX idx_pattern_name (pattern_name),
    INDEX idx_asset_class (asset_class),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at),
    INDEX idx_expected_resolution (expected_resolution)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Track which AIs are "geniuses" for which asset classes
CREATE TABLE ai_genius_tracker (
    id INT AUTO_INCREMENT PRIMARY KEY,
    model_name VARCHAR(50) NOT NULL,
    asset_class ENUM('crypto', 'stocks', 'forex', 'futures', 'sports', 'events', 'meme') NOT NULL,
    
    -- Performance metrics
    total_predictions INT DEFAULT 0,
    correct_predictions INT DEFAULT 0,
    accuracy_percent DECIMAL(5, 2) GENERATED ALWAYS AS (
        CASE WHEN total_predictions > 0 
        THEN (correct_predictions / total_predictions * 100) 
        ELSE 0 END
    ) STORED,
    
    -- Advanced metrics
    avg_return_when_correct DECIMAL(8, 4),
    avg_loss_when_wrong DECIMAL(8, 4),
    profit_factor DECIMAL(5, 2),
    sharpe_ratio DECIMAL(5, 2),
    
    -- Specific pattern performance
    best_pattern VARCHAR(100),
    worst_pattern VARCHAR(100),
    
    -- Time decay (recent performance matters more)
    last_30_accuracy DECIMAL(5, 2),
    last_90_accuracy DECIMAL(5, 2),
    
    -- Genius threshold: >60% accuracy, >20 trades, PF > 1.5
    is_genius BOOLEAN GENERATED ALWAYS AS (
        accuracy_percent > 60 AND total_predictions >= 20 AND profit_factor > 1.5
    ) STORED,
    
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    UNIQUE KEY unique_model_asset (model_name, asset_class),
    INDEX idx_is_genius (is_genius),
    INDEX idx_accuracy (accuracy_percent)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Consensus performance: Are "bunch of AIs" collectively smarter?
CREATE TABLE consensus_performance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    consensus_type VARCHAR(50) NOT NULL,  -- "unanimous", "majority", "2of3", etc.
    asset_class ENUM('crypto', 'stocks', 'forex', 'futures', 'sports', 'events', 'meme') NOT NULL,
    
    -- Performance
    total_signals INT DEFAULT 0,
    wins INT DEFAULT 0,
    losses INT DEFAULT 0,
    win_rate DECIMAL(5, 2),
    avg_return DECIMAL(8, 4),
    profit_factor DECIMAL(5, 2),
    
    -- Best/worst configurations
    best_ai_combination JSON,
    worst_ai_combination JSON,
    
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    UNIQUE KEY unique_consensus_asset (consensus_type, asset_class)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Track individual strategy runs
CREATE TABLE strategy_runs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    run_id VARCHAR(50) UNIQUE NOT NULL,
    pattern_name VARCHAR(100) NOT NULL,
    run_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    assets_scanned INT,
    signals_generated INT,
    signals_with_consensus INT,
    avg_consensus_score DECIMAL(5, 2),
    top_signal_ticker VARCHAR(50),
    top_signal_confidence DECIMAL(5, 2),
    data_sources JSON,
    ai_models_used JSON,
    execution_time_seconds INT,
    notes TEXT,
    
    INDEX idx_pattern_name (pattern_name),
    INDEX idx_run_date (run_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Pattern effectiveness by market regime
CREATE TABLE pattern_regime_performance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    pattern_name VARCHAR(100) NOT NULL,
    regime VARCHAR(50) NOT NULL,  -- "bull", "bear", "volatile", "range", etc.
    asset_class ENUM('crypto', 'stocks', 'forex', 'futures', 'sports', 'events', 'meme') NOT NULL,
    
    win_rate DECIMAL(5, 2),
    profit_factor DECIMAL(5, 2),
    sample_size INT,
    avg_trade_duration_days INT,
    
    UNIQUE KEY unique_pattern_regime (pattern_name, regime, asset_class)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Resolution audit log (for detailed outcome tracking)
CREATE TABLE resolution_log (
    id INT AUTO_INCREMENT PRIMARY KEY,
    signal_id VARCHAR(50) NOT NULL,
    resolved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolution_type ENUM('tp_hit', 'sl_hit', 'expired', 'manual_close'),
    outcome ENUM('win', 'loss', 'breakeven'),
    exit_price DECIMAL(18, 8),
    pnl_percent DECIMAL(8, 4),
    holding_days INT,
    resolution_source VARCHAR(50),  -- 'price_api', 'manual', 'resolution_engine'
    notes TEXT,
    processed_by VARCHAR(50) DEFAULT 'resolution_engine',
    
    INDEX idx_signal_id (signal_id),
    INDEX idx_resolved_at (resolved_at),
    FOREIGN KEY (signal_id) REFERENCES manual_signals(signal_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Add any missing indexes on main table
ALTER TABLE manual_signals 
    ADD INDEX idx_ticker (ticker),
    ADD INDEX idx_outcome (outcome);
