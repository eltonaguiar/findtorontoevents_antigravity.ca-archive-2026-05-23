import sys

with open('E:/findtorontoevents_antigravity.ca/TESTING_PROTOCOL.MD', 'r', encoding='utf-8') as f:
    content = f.read()

# ---- Edit 3: add stress_pass to strategy_test_runs ----
old3 = (
    '  pass_flag TINYINT(1) DEFAULT 0,\n'
    '  metadata_json JSON NULL,\n'
    '  created_at DATETIME NOT NULL\n'
    ');\n'
    '\n'
    'CREATE TABLE IF NOT EXISTS strategy_symbol_coverage'
)
new3 = (
    '  pass_flag TINYINT(1) DEFAULT 0,\n'
    '  stress_pass TINYINT(1) DEFAULT 0,\n'
    '  metadata_json JSON NULL,\n'
    '  created_at DATETIME NOT NULL\n'
    ');\n'
    '\n'
    'CREATE TABLE IF NOT EXISTS strategy_symbol_coverage'
)
assert old3 in content, 'Edit 3 pattern not found'
content = content.replace(old3, new3, 1)
print('Edit 3 applied.')

# ---- Edit 4: add approved_by and digital_signature to strategy_status_history ----
old4 = (
    '  reason TEXT NULL,\n'
    '  changed_at DATETIME NOT NULL,\n'
    '  FOREIGN KEY (strategy_id) REFERENCES strategy_registry(strategy_id) ON DELETE RESTRICT\n'
    ');'
)
new4 = (
    '  reason TEXT NULL,\n'
    '  approved_by VARCHAR(128) NULL,\n'
    '  digital_signature VARCHAR(256) NULL,\n'
    '  changed_at DATETIME NOT NULL,\n'
    '  FOREIGN KEY (strategy_id) REFERENCES strategy_registry(strategy_id) ON DELETE RESTRICT\n'
    ');'
)
assert old4 in content, 'Edit 4 pattern not found'
content = content.replace(old4, new4, 1)
print('Edit 4 applied.')

# ---- Edit 2: replace existing indexes+FK block with new tables + indexes + constraints ----
old2 = (
    '-- Required indexes for analytical queries\n'
    'CREATE INDEX idx_test_runs_strategy_layer ON strategy_test_runs(strategy_id, test_layer, created_at);\n'
    'CREATE INDEX idx_test_runs_pass_layer ON strategy_test_runs(pass_flag, test_layer);\n'
    'CREATE INDEX idx_test_runs_asset ON strategy_test_runs(test_layer, asset_class);\n'
    'CREATE INDEX idx_positions_strategy ON test_portfolio_positions(strategy_id, status);\n'
    'CREATE INDEX idx_whatif_strategy ON strategy_whatif_results(strategy_id, variant_type);\n'
    '\n'
    '-- Foreign key constraints\n'
    'ALTER TABLE strategy_test_runs ADD FOREIGN KEY (strategy_id) REFERENCES strategy_registry(strategy_id) ON DELETE RESTRICT;\n'
    'ALTER TABLE test_portfolio_positions ADD FOREIGN KEY (strategy_id) REFERENCES strategy_registry(strategy_id) ON DELETE RESTRICT;\n'
    'ALTER TABLE strategy_whatif_results ADD FOREIGN KEY (strategy_id) REFERENCES strategy_registry(strategy_id) ON DELETE RESTRICT;'
)
new2 = (
    'CREATE TABLE IF NOT EXISTS market_regime (\n'
    '  regime_date DATE PRIMARY KEY,\n'
    '  regime_label VARCHAR(32) NOT NULL,\n'
    '  vix DECIMAL(10,4) NULL,\n'
    '  usd_index DECIMAL(10,4) NULL,\n'
    '  metadata_json JSON NULL\n'
    ');\n'
    '\n'
    'CREATE TABLE IF NOT EXISTS shadow_validation (\n'
    '  shadow_id BIGINT AUTO_INCREMENT PRIMARY KEY,\n'
    '  strategy_id VARCHAR(128) NOT NULL,\n'
    '  shadow_start DATE NOT NULL,\n'
    '  shadow_end DATE NULL,\n'
    '  shadow_sharpe DECIMAL(10,4) NULL,\n'
    '  forward_sharpe DECIMAL(10,4) NULL,\n'
    '  drift_pct DECIMAL(8,4) NULL,\n'
    '  pass_flag TINYINT(1) DEFAULT 0,\n'
    '  created_at DATETIME NOT NULL,\n'
    '  FOREIGN KEY (strategy_id) REFERENCES strategy_registry(strategy_id) ON DELETE RESTRICT\n'
    ');\n'
    '\n'
    '-- Required indexes for analytical queries\n'
    'CREATE INDEX idx_test_runs_strategy_layer ON strategy_test_runs(strategy_id, test_layer, created_at);\n'
    'CREATE INDEX idx_test_runs_pass_layer ON strategy_test_runs(pass_flag, test_layer);\n'
    'CREATE INDEX idx_test_runs_asset ON strategy_test_runs(test_layer, asset_class);\n'
    'CREATE INDEX idx_positions_strategy ON test_portfolio_positions(strategy_id, status);\n'
    'CREATE INDEX idx_whatif_strategy ON strategy_whatif_results(strategy_id, variant_type);\n'
    'CREATE INDEX idx_shadow_strategy ON shadow_validation(strategy_id, pass_flag);\n'
    '\n'
    '-- Foreign key constraints\n'
    'ALTER TABLE strategy_test_runs ADD FOREIGN KEY (strategy_id) REFERENCES strategy_registry(strategy_id) ON DELETE RESTRICT;\n'
    'ALTER TABLE test_portfolio_positions ADD FOREIGN KEY (strategy_id) REFERENCES strategy_registry(strategy_id) ON DELETE RESTRICT;\n'
    'ALTER TABLE strategy_whatif_results ADD FOREIGN KEY (strategy_id) REFERENCES strategy_registry(strategy_id) ON DELETE RESTRICT;'
)
assert old2 in content, 'Edit 2 pattern not found'
content = content.replace(old2, new2, 1)
print('Edit 2 applied.')

# ---- Edit 1: append sections 13-16 at end of file ----
section13_16 = (
    '\n'
    '---\n'
    '\n'
    '## 13) Live-Shadow Validation\n'
    '\n'
    'Deploy a shadow instance of every PRODUCTION strategy on real-time market data (no orders sent).\n'
    '\n'
    '### Shadow metrics\n'
    '- Capture same metrics as backtest: win-rate, PF, Sharpe, drawdown, Sortino, CVaR.\n'
    '- Compare to most recent forward-test baseline.\n'
    '\n'
    '### Shadow-drift threshold\n'
    '- Flag for re-evaluation if live Sharpe deviates > 15% from forward-test Sharpe.\n'
    '- Shadow period: minimum 30 calendar days before any strategy can enter PRODUCTION.\n'
    '- **Shadow Sharpe must be >= 80% of forward-test Sharpe** to pass.\n'
    '\n'
    '---\n'
    '\n'
    '## 14) Stress-Test Calendar\n'
    '\n'
    '### Schedule\n'
    '- First Monday of each month: inject synthetic shock scenarios.\n'
    '- Scenarios: 30% sudden drop, 10% rapid rally, flash crash (5-min -15% spike), liquidity drain (ADV drops 80%).\n'
    '\n'
    '### Execution\n'
    '- Inject shocks into price series before running the forward test.\n'
    '- Record `stress_pass` flag in `strategy_test_runs`.\n'
    '- **Require 2 consecutive stress-pass results** before promotion to PRODUCTION.\n'
    '\n'
    '---\n'
    '\n'
    '## 15) Cross-Asset Regime Classification Service\n'
    '\n'
    '### Architecture\n'
    '- Micro-service ingesting macro indicators: VIX, CPI, USD-index, commodity spreads.\n'
    '- Output: daily regime label (bull, bear, sideways, high-vol) for the whole market.\n'
    '\n'
    '### Integration\n'
    "- Store label per day in `market_regime` table.\n"
    "- Reference in `strategy_test_runs` via `metadata_json->>'$.regime_label'`.\n"
    '- Enables single-query verification: ">=3 symbols across >=2 asset classes in 3 regimes."\n'
    '\n'
    '---\n'
    '\n'
    '## 16) CI/CD Pipeline Integration\n'
    '\n'
    '### Pipeline-as-Code\n'
    '- Each layer (data ingest, Layer 0 sanity, Layer 1 backtest, ...) runs as a containerised job.\n'
    '- Trigger full test stack on every PR that changes strategy code or parameters.\n'
    "- Store pipeline run ID in `metadata_json->>'$.ci_run_id'` for traceability.\n"
    '\n'
    '### Failure handling\n'
    '- Non-zero exit code aborts the layer and blocks promotion.\n'
    '- Per-strategy error isolation: individual strategy failures logged but don\'t abort the batch.\n'
    '- Retry with exponential backoff for transient DB/API failures.\n'
)

content = content.rstrip('\n') + '\n' + section13_16

with open('E:/findtorontoevents_antigravity.ca/TESTING_PROTOCOL.MD', 'w', encoding='utf-8') as f:
    f.write(content)

print('Edit 1 (sections 13-16) appended.')
print('All 4 edits applied successfully.')
