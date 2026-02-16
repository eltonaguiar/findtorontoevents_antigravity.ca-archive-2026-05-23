<?php
/**
 * Kimi's Claw - Database Schema
 * Tables for algorithm competition tracking
 */

function _kc_setup_schema($conn) {
    // Main algorithms table
    $sql = "CREATE TABLE IF NOT EXISTS kc_algorithms (
        id INT AUTO_INCREMENT PRIMARY KEY,
        algorithm_name VARCHAR(100) NOT NULL,
        algorithm_type VARCHAR(50) DEFAULT 'Custom',
        status ENUM('active', 'paused', 'retired') DEFAULT 'active',
        starting_value DECIMAL(12,4) DEFAULT 10000.00,
        current_value DECIMAL(12,4) DEFAULT 10000.00,
        total_return_pct DECIMAL(8,4) DEFAULT 0.0000,
        total_wins INT DEFAULT 0,
        total_losses INT DEFAULT 0,
        win_rate DECIMAL(5,2) DEFAULT 0.00,
        sharpe_ratio DECIMAL(6,4) DEFAULT 0.0000,
        max_drawdown_pct DECIMAL(8,4) DEFAULT 0.0000,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY unique_algo_name (algorithm_name)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci";
    $conn->query($sql);
    
    // Portfolio history - daily snapshots
    $sql = "CREATE TABLE IF NOT EXISTS kc_portfolio_history (
        id INT AUTO_INCREMENT PRIMARY KEY,
        algorithm_id INT NOT NULL,
        snapshot_date DATE NOT NULL,
        portfolio_value DECIMAL(12,4) DEFAULT 10000.00,
        daily_return_pct DECIMAL(8,4) DEFAULT 0.0000,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY unique_algo_date (algorithm_id, snapshot_date),
        FOREIGN KEY (algorithm_id) REFERENCES kc_algorithms(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci";
    $conn->query($sql);
    
    // Algorithm picks - individual trades
    $sql = "CREATE TABLE IF NOT EXISTS kc_algorithm_picks (
        id INT AUTO_INCREMENT PRIMARY KEY,
        algorithm_id INT NOT NULL,
        ticker VARCHAR(20) NOT NULL,
        company_name VARCHAR(200) DEFAULT '',
        pick_date DATE NOT NULL,
        close_date DATE DEFAULT NULL,
        entry_price DECIMAL(10,4) DEFAULT 0.0000,
        current_price DECIMAL(10,4) DEFAULT 0.0000,
        return_pct DECIMAL(8,4) DEFAULT 0.0000,
        result ENUM('win', 'loss', 'pending') DEFAULT 'pending',
        status ENUM('open', 'closed') DEFAULT 'open',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY unique_algo_ticker_date (algorithm_id, ticker, pick_date),
        FOREIGN KEY (algorithm_id) REFERENCES kc_algorithms(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci";
    $conn->query($sql);
    
    // Competition events - for audit trail
    $sql = "CREATE TABLE IF NOT EXISTS kc_competition_events (
        id INT AUTO_INCREMENT PRIMARY KEY,
        event_type VARCHAR(50) NOT NULL,
        algorithm_id INT DEFAULT NULL,
        ticker VARCHAR(20) DEFAULT '',
        event_data TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (algorithm_id) REFERENCES kc_algorithms(id) ON DELETE SET NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci";
    $conn->query($sql);
    
    return true;
}

// Auto-setup on include
if (isset($conn) && $conn) {
    _kc_setup_schema($conn);
}
