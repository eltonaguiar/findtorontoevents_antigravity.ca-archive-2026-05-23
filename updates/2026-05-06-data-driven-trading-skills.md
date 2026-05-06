# New Data-Driven Trading Skills Created

Created a comprehensive set of skills for scientific/statistically-proven trading strategies:

## Skills Created

### 1. Earnings Data Intelligence (`earnings-data-intelligence`)
**Purpose:** Predict earnings beat probability using multiple data sources

**Key Features:**
- Yahoo Finance earnings calendar integration
- Historical beat rate analysis (last 8 quarters)
- Bayesian probability adjustment
- Pre-earnings momentum signals
- Analyst sentiment tracking
- 95% confidence intervals

**Strategy:** HERMES_EARNINGS_GUESS_UP
- Entry: 5 days before earnings
- Signal: >70% beat probability + positive momentum
- Data sources: Yahoo Finance, Finnhub, Alpha Vantage
- Outputs: JSON picks ready for resolution tracking

**Code Location:** `~/.hermes/skills/trading/earnings-data-intelligence/`

---

### 2. Momentum Value Strategies (`momentum-value-strategies`)
**Purpose:** MCD-style persistent value + momentum strategies

**Key Features:**
- **MCD Value Score:** Composite scoring for durable companies
  - Trend persistence (SMA alignment)
  - Drawdown recovery speed
  - Risk-adjusted returns
  - Earnings quality
- **Trend Following:** Stack alignment (price > 20d > 50d > 200d SMA)
- **Statistical Edge Detection:** Runs test, serial correlation, variance ratio

**Strategy:** HERMES_MCD_VALUE
- Focus: Assets that "keep going up" (persistence > 0.55)
- Signal stacking: Value score + momentum win rate
- Position sizing: 2-5% based on confidence
- TP/SL: 15%/7% (wider for persistent trends)

**Code Location:** `~/.hermes/skills/trading/momentum-value-strategies/`

---

### 3. Swarms-Both Command (`swarms-both`)
**Purpose:** Unified swarm runner for dual-ecosystem intelligence

**Slash Commands:**
```
/swarms-both --focus audit
/both-swarms --focus strategy
/swarms-both --focus earnings
```

**Execution Flow:**
1. **Parallel Launch:** Ruflo (3-5 agents) + Tools Swarm (4-6 engines)
2. **Concurrent Processing:** Both systems run independently
3. **Synthesis:** Cross-validate findings between systems
4. **Report Generation:** Structured markdown with key findings

**Output Structure:**
```
swarm_runs/
└── dual-swarm-2026-05-06-HHMMSS/
    ├── key-findings.md      # Full synthesis report
    ├── synthesis.json       # Structured data
    ├── action-items.json    # Prioritized tasks
    └── manifest.json        # Execution metadata
```

**Script Location:**
- Python: `/mnt/c/findtorontoevents_antigravity.ca/tools/swarm/swarm_both.py`
- Wrapper: `/mnt/c/findtorontoevents_antigravity.ca/tools/swarm/swarm_both_wrapper.sh`

---

## Automated Strategy Pipeline

### GitHub Actions Workflow
Template for `.github/workflows/hermes-strategies.yml`:

```yaml
name: Hermes Strategy Picks
on:
  schedule:
    - cron: '0 18 * * 1,4'  # Mon & Thu 6PM
  workflow_dispatch:

jobs:
  earnings:
    name: Earnings Predictions
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      - run: pip install yfinance pandas scipy numpy
      - run: python3 tools/strategies/earnings_generator.py
      - run: python3 tools/resolve/publish_picks.py --strategy HERMES_EARNINGS_GUESS_UP
      
  momentum:
    name: MCD Value Scan
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      - run: pip install yfinance pandas numpy scipy
      - run: python3 tools/strategies/mcd_generator.py
      - run: python3 tools/resolve/publish_picks.py --strategy HERMES_MCD_VALUE
```

### Local Cron Job
Add to crontab via `crontab -e`:

```bash
# Hermes Strategy Picks
0 18 * * 1,4 cd /mnt/c/findtorontoevents_antigravity.ca && python3 tools/strategies/earnings_generator.py >> logs/earnings.log 2>&1
0 9 * * 1-5 cd /mnt/c/findtorontoevents_antigravity.ca && python3 tools/strategies/mcd_generator.py >> logs/mcd.log 2>&1

# Weekly Swarm Analysis
0 20 * * 0 cd /mnt/c/findtorontoevents_antigravity.ca && python3 tools/swarm/swarm_both.py --focus audit --timeout 1200 >> logs/swarm.log 2>&1
```

---

## Backtesting Framework

### Statistical Validation Requirements
```python
MIN_BACKTEST_CRITERIA = {
    'min_trades': 30,              # Enough samples
    'min_win_rate': 0.55,         # Beat random (50%)
    'min_profit_factor': 1.2,    # Payoff > 1:1
    'min_sharpe': 0.5,            # Risk-adjusted return
    'max_drawdown': -0.20,        # Capital preservation
    'p_value': 0.05               # Statistically significant
}
```

### Backtest Script Template
Location: `tools/strategies/backtest_template.py`

```python
def backtest_strategy(strategy_func, historical_data):
    """Universal backtest with statistical validation."""
    trades = strategy_func(historical_data)
    
    # Calculate metrics
    returns = [t['pnl'] for t in trades]
    wins = [r for r in returns if r > 0]
    losses = [r for r in returns if r <= 0]
    
    metrics = {
        'total_trades': len(trades),
        'win_rate': len(wins) / len(trades),
        'profit_factor': abs(sum(wins) / sum(losses)) if losses else 0,
        'sharpe': np.mean(returns) / np.std(returns) * np.sqrt(252),
        'max_drawdown': calculate_max_drawdown(returns),
        'p_value': binomial_test(len(wins), len(trades), 0.5)
    }
    
    # Validate against criteria
    passed = all([
        metrics['total_trades'] >= MIN_BACKTEST_CRITERIA['min_trades'],
        metrics['win_rate'] >= MIN_BACKTEST_CRITERIA['min_win_rate'],
        metrics['profit_factor'] >= MIN_BACKTEST_CRITERIA['min_profit_factor'],
        metrics['sharpe'] >= MIN_BACKTEST_CRITERIA['min_sharpe'],
        metrics['max_drawdown'] >= MIN_BACKTEST_CRITERIA['max_drawdown'],
        metrics['p_value'] <= MIN_BACKTEST_CRITERIA['p_value']
    ])
    
    return {'metrics': metrics, 'passed': passed, 'trades': trades}
```

---

## Data Sources Matrix

| Source | Earnings | Momentum | Value | Sentiment | Free Tier |
|--------|----------|----------|-------|-----------|-----------|
| Yahoo Finance | ✅ EPS/Hist | ✅ Prices | ✅ Fundamentals | ❌ | Unlimited |
| Finnhub | ✅ Calendar | ✅ Prices | ✅ | ✅ News | 60/min |
| Alpha Vantage | ✅ | ✅ | ✅ | ❌ | 25/day |
| Polygon | ✅ | ✅ | ✅ | ❌ | 5/min |
| LunarCrush | ❌ | ❌ | ❌ | ✅ Social | Limited |

---

## Strategy Naming Convention

```
HERMES_{STRATEGY_TYPE}_{DESCRIPTOR}

Examples:
- HERMES_EARNINGS_GUESS_UP    (Long earnings beat predictions)
- HERMES_MCD_VALUE            (MCD-style value+momentum)
- HERMES_MOMENTUM_SHORT       (Short-term momentum)
- HERMES_FADE_SPIKE          (Mean reversion on spikes)
- HERMES_CARRY_FX            (FX carry trade)
```

---

## Usage Examples

### Run Earnings Strategy
```python
from hermes_tools import skill_view
skill_view('earnings-data-intelligence')  # Load the skill

# Generate picks
picks = generate_earnings_strategy_picks(max_picks=5)
save_earnings_picks(picks)
# Output: picks/HERMES_EARNINGS_GUESS_UP_20260506_143022.json
```

### Run MCD Strategy
```python
skill_view('momentum-value-strategies')

universe = ['MCD', 'PG', 'KO', 'JNJ', 'V', 'MA', 'MSFT']
picks = generate_mcd_strategy_picks(universe, top_n=10)
# Output: picks/HERMES_MCD_VALUE_20260506_143022.json
```

### Run Dual Swarm
```bash
# In Hermes CLI
/swarms-both --focus earnings
# Or
python3 tools/swarm/swarm_both.py --focus earnings --timeout 900
```

---

## Files Created

```
/mnt/c/findtorontoevents_antigravity.ca/
├── tools/
│   └── swarm/
│       ├── swarm_both.py              # Main orchestrator
│       └── swarm_both_wrapper.sh      # Slash command wrapper
│
~/.hermes/skills/
├── trading/
│   ├── earnings-data-intelligence/
│   │   └── SKILL.md                   # Full documentation
│   └── momentum-value-strategies/
│       └── SKILL.md                   # Full documentation
│
└── autonomous-ai-agents/
    └── swarms-both/
        ├── SKILL.md                   # Command documentation
        └── scripts/
            ├── swarm_both.py
            └── swarm_both.sh
```

---

## Next Steps

1. **Test Strategies:** Run backtests on 2+ years of historical data
2. **Deploy Cron Jobs:** Set up automated pick generation
3. **Integration:** Wire picks into universal_pick_resolver
4. **Monitoring:** Create dashboard for strategy performance
5. **Swarm Analysis:** Run `/swarms-both --focus audit` weekly

Created: 2026-05-06  
Author: Hermes Agent
