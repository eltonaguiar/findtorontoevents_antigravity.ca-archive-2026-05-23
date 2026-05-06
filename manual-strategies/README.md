# Manual Strategy System - Setup Instructions

## Quick Start

### 1. Database Setup (MySQL)

Run the schema on your MySQL database:

```bash
mysql -h mysql.50webs.com -u ejaguiar1_stocks -p ejaguiar1_stocks < manual-strategies/schema.sql
```

### 2. Environment Variables

Create `.env` file in `manual-strategies/`:

```bash
# Database
DB_USER=ejaguiar1_stocks
DB_PASS=your_password_here

# OpenRouter (for multi-AI consensus)
OPENROUTER_API_KEY=sk-or-v1-...

# Optional: Additional APIs
COINGECKO_API_KEY=your_key_here  # Optional, works without
```

### 3. Install Python Dependencies

```bash
pip install mysql-connector-python requests python-dotenv yfinance
```

---

## Running Modes

### Option A: GitHub Actions (Recommended for Daily)

1. Fork/secrets: Add to GitHub repo secrets:
   - `DB_USER`
   - `DB_PASS`
   - `OPENROUTER_API_KEY`

2. Workflow runs automatically:
   - Weekdays at 6 PM EST
   - Sundays at 11 AM EST
   - Via manual trigger: Actions → Manual Strategy Daily Run → Run workflow

3. Artifacts: Reports saved as artifacts, committed to `manual-strategies/reports/`

### Option B: WSL/Cron (Local Control)

Add to crontab:

```bash
# Edit crontab
crontab -e

# Add lines (runs at 11 PM UTC weekdays, 4 PM Sundays)
0 22 * * 1-5 cd /mnt/c/findtorontoevents_antigravity.ca && python manual-strategies/runner.py daily >> manual-strategies/cron.log 2>&1
0 16 * * 0 cd /mnt/c/findtorontoevents_antigravity.ca && python manual-strategies/runner.py daily >> manual-strategies/cron.log 2>&1

# Resolution run (every 6 hours)
0 */6 * * * cd /mnt/c/findtorontoevents_antigravity.ca && python manual-strategies/runner.py resolve >> manual-strategies/cron.log 2>&1
```

---

## Pattern List

| Pattern Name | ID | Description | Asset Classes |
|--------------|----|-------------|---------------|
| AI Consensus Breakout | ai-consensus-breakout | Multi-AI vote aggregation | All |
| Social Velocity Spike | social-velocity-spike | Reddit/twitter mentions spike | Crypto, Memes |
| Trending Divergence | trending-divergence | Trend rank vs price divergence | Crypto |
| Prediction Market Arb | pm-arb | Polymarket vs Sportsbook odds | Sports |
| Earnings Momentum | earnings-momentum | Post-earnings drift | Stocks |

---

## Commands

```bash
# Run specific pattern
python runner.py run --pattern ai-consensus-breakout --asset-class crypto --limit 5

# Run all daily patterns
python runner.py daily

# Run resolution (check TP/SL)
python runner.py resolve

# Generate report
python runner.py report
```

---

## Architecture Decision: GitHub Actions vs Local

### Use GitHub Actions When:
- ✅ Simple API calls only (CoinGecko, OpenRouter)
- ✅ Daily/scheduled runs fine
- ✅ Artifacts/history needed
- ✅ Multiple collaborators

### Use Local When:
- ✅ Need MySQL database access (your MySQL is external, so both work)
- ✅ Scraping required (Scrapling, browser automation)
- ✅ Sensitive strategies (avoid exposing API keys to GitHub)
- ✅ Real-time monitoring (cron every hour vs Actions daily)

### Recommended Hybrid:
- **GitHub Actions**: Daily consensus pattern runs, reports
- **Local**: Real-time scraping patterns, proprietary data sources

---

## AI Genius Tracking

The system tracks which AI models are "geniuses" for which asset classes:

```sql
-- See genius models for crypto
SELECT model_name, accuracy_percent, is_genius
FROM ai_genius_tracker
WHERE asset_class = 'crypto' AND is_genius = 1
ORDER BY accuracy_percent DESC;

-- See consensus performance
SELECT consensus_type, asset_class, win_rate, profit_factor
FROM consensus_performance
ORDER BY win_rate DESC;
```

---

## Signal ID Format

```
manual-{pattern}-{timestamp}

Examples:
- manual-ai-consensus-breakout-20260506143000
- manual-social-velocity-spike-20260506120000
```

---

## Database Tables

- `manual_signals` - All generated signals
- `ai_genius_tracker` - Model performance per asset class
- `consensus_performance` - Consensus type effectiveness
- `strategy_runs` - Log of each pattern execution
- `pattern_regime_performance` - Pattern success by market regime

---

## Extending

To add a new pattern:

1. Create `manual-strategies/patterns/my_pattern.py`
2. Implement `.run(tickers, asset_class)` method
3. Add to `AVAILABLE_PATTERNS` in `runner.py`
4. Add universe in `PATTERN_UNIVERSES`
5. Run: `python runner.py run --pattern my-pattern`

---

## Monitoring

GitHub Actions: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions

Local: Check `manual-strategies/cron.log`

---

*Setup complete: 2026-05-06*
