# Manual Strategy System - Complete Summary

**Created**: 2026-05-06  
**Location**: `/mnt/c/findtorontoevents_antigravity.ca/manual-strategies/`

---

## What Is This?

A "manual strategy" system that runs scheduled jobs, collects predictions from multiple AI models (via OpenRouter free tier), and generates trading signals based on pattern detection. Over time, it tracks:

1. **Which individual AI models are "geniuses"** for specific asset classes
2. **Are "bunch of AIs" collectively smarter** (consensus performance)
3. **Pattern effectiveness** by market regime
4. **Cross-asset correlations** for strategy discovery

---

## File Structure

```
manual-strategies/
├── README.md                          # Full setup instructions
├── schema.sql                         # MySQL database schema
├── runner.py                          # Main orchestration script
├── cron-setup.sh                      # WSL cron setup
├── resolution_engine.py               # TP/SL resolution + genius tracking
├── run_summary.json                   # Latest run output
├── .github/
│   └── workflows/
│       └── manual-strategy-daily.yml  # GitHub Actions workflow
├── patterns/
│   ├── ai_consensus_breakout.py       # Multi-AI vote aggregation
│   └── social_velocity_spike.py       # Reddit/CoinGecko trending spikes
└── reports/
    └── latest.md                      # Generated human-readable report
```

---

## Pattern IDs (manual-{pattern})

| ID | Pattern | Signals | Free Data Sources | AI Consensus? |
|----|---------|---------|-------------------|---------------|
| manual-ai-consensus-breakout | Multi-AI predictions | Long/Short/Neutral | OpenRouter APIs | ✅ Yes - tracks which AI voted |
| manual-social-velocity-spike | Social mentions spike | Long (early discovery) | Reddit + CoinGecko | ❌ No - uses social data |

---

## How It Works

### Phase 1: Signal Generation (Daily)
```
GitHub Actions/Cron → runner.py → Pattern.run(tickers) → MySQL manual_signals
```

### Phase 2: Resolution (Every 6 hours)
```
resolution_engine.py → Check TP/SL prices → Update outcome → Genius tracking
```

### Phase 3: Analysis (Weekly)
```
SQL Queries → Genius reports → Pattern optimization
```

---

## The "Genius" Question

The system tracks:

### Individual AI Performance
```sql
SELECT model_name, asset_class, accuracy_percent, is_genius
FROM ai_genius_tracker
WHERE is_genius = 1;
```

**Genius threshold**: 
- >60% accuracy 
- ≥20 trades  
- PF > 1.5

### Consensus Performance
```sql
SELECT consensus_type, asset_class, win_rate, profit_factor
FROM consensus_performance
ORDER BY win_rate DESC;
```

**Consensus types tracked**:
- `unanimous_long` - All AIs voted long
- `unanimous_short` - All AIs voted short
- `majority_long` - 60%+ voted long
- `majority_short` - 60%+ voted short
- `split` - Mixed votes

---

## Running It

### Option 1: GitHub Actions (Recommended)
```bash
# Runs automatically:
# - Weekdays 6 PM EST
# - Sundays 11 AM EST
# - Manual trigger: Actions tab

# Required secrets:
Settings → Secrets →
  - DB_USER=ejaguiar1_stocks
  - DB_PASS=***
  - OPENROUTER_API_KEY=sk-or-v1-***
```

### Option 2: Local/WSL Cron
```bash
# Setup
cd /mnt/c/findtorontoevents_antigravity.ca
cat manual-strategies/cron-setup.sh | crontab -

# Run once manually to test
python manual-strategies/runner.py daily
```

---

## Database Schema

### manual_signals (main table)
- Stores every generated signal
- Tracks: entry, target, stop, confidence, AI votes
- Resolved with: outcome, PnL, holding days

### ai_genius_tracker
- Per-model performance by asset class
- Recalculated on each resolution
- Genius flag = >60% accuracy + PF>1.5

### consensus_performance
- Are groups of AIs smarter?
- Track by consensus_type + asset_class

---

## Pattern Logic

### ai-consensus-breakout
1. Query 3-4 free AI models via OpenRouter
2. Each makes prediction: LONG/SHORT/NEUTRAL + confidence
3. Calculate consensus (unanimous/majority/split)
4. If confidence > 0.6: Generate signal
5. Track which AIs were correct

### social-velocity-spike
1. Check Reddit mentions for crypto tickers
2. Compare to baseline (3x = spike)
3. Check CoinGecko trending
4. If social spike + price hasn't moved yet: Early discovery signal
5. No AI consensus tracking (pure data-driven)

---

## Asset Classes Covered

| Class | Patterns | Data Sources | Genius Tracking |
|-------|----------|--------------|-----------------|
| Crypto | ai-consensus, social-velocity | CoinGecko, Reddit, OpenRouter | ✅ |
| Stocks | ai-consensus | Yahoo Finance, OpenRouter | ✅ |
| Forex | ai-consensus | Yahoo Finance, OpenRouter | ✅ |
| Meme Coins | social-velocity | Reddit, CoinGecko, DexScreener | ❌ |

---

## Free API Limits

| Source | Limit | Pattern Use |
|--------|-------|-------------|
| OpenRouter (Free) | ~10 req/min | 4 AIs × N tickers |
| CoinGecko | 10-30 calls/min | Prices, trending |
| Reddit API | 100 calls/10min | Social mentions |
| Yahoo Finance | ~2000/hr | Stock prices |

**Rate limit strategy**: Cache aggressively, batch queries

---

## Questions This System Answers

### Primary Question
> "Which AI is a genius for crypto/stocks/forex? Or is a bunch of AIs collectively a genius?"

**Tracking**:
- Individual AI accuracy by asset class → `ai_genius_tracker.is_genius`
- Consensus type performance → `consensus_performance.win_rate`
- Which patterns work for which AIs → `pattern_regime_performance`

### Secondary Questions
- Do AI models have specific strengths? (Claude for fundamentals, Hy3 for crypto)
- Does unanimous consensus outperform majority?
- Which assets benefit most from consensus?
- Can we predict which AIs will be right based on pattern?

---

## Next Steps

1. **Setup database**: Run `schema.sql` on MySQL
2. **Add secrets**: GitHub or local `.env`
3. **Test**: `python runner.py run --pattern ai-consensus-breakout --limit 2`
4. **Schedule**: Enable GitHub Actions or WSL cron
5. **Monitor**: Check `manual_strategies/reports/latest.md`
6. **Analyze**: After 30+ signals, query `ai_genius_tracker`

---

## Extending

To add new patterns:

1. Create `patterns/your_pattern.py`
2. Implement `class YourPattern: def run(tickers, asset_class) -> List[signal]`
3. Add to `AVAILABLE_PATTERNS` in `runner.py`
4. (Optional) Add to `PATTERN_UNIVERSES` for auto-tickers
5. (Optional) Update GitHub Actions for new schedule

---

## Summary

✅ **109 documents** migrated to Obsidian vault  
✅ **Free data sources** catalogued by asset class  
✅ **Manual strategy system** built for consensus tracking  
✅ **GitHub Actions** workflow for scheduled runs  
✅ **Genius tracking** to identify AI model strengths  

**Question this answers**: "Is ChatGPT better than Claude for crypto? Is a group of AIs smarter than individuals?"  
**How it answers**: Tracks every prediction → resolution → accuracy ranking.

---

*System ready for deployment: 2026-05-06*
