# PR2: Blogwatcher RSS Alpha Signal Ingestion

> Enhancement #2 from ENHANCEMENTS_ROADMAP_V2.md
> Effort: 1-2 hours | Impact: MEDIUM-HIGH | Status: PROPOSED

## Problem

Trading signals are sourced solely from internal MySQL data and ChatGPT/AI-generated picks. There's no external signal ingestion from financial blogs, alpha newsletters, or macro research feeds. This creates blind spots when market-moving narratives emerge from alternative sources.

## Solution

Use `blogwatcher` skill to monitor RSS/Atom feeds for alpha-relevant content. Blogwatcher can track:
- Financial blogs (ZeroHedge, FT, Bloomberg Opinion)
- Alpha newsletters and Substacks
- Central bank RSS feeds (Fed, ECB, BOJ)
- Crypto research newsletters

### What Blogwatcher Does

- Monitors RSS/Atom feeds for new posts
- Extracts structured content (title, content, images)
- Can run on schedule via cron or webhook
- Outputs to markdown/JSON for downstream processing

### Architecture

```
Current:  MySQL DB → universal_pick_resolver → audit_trail → dashboard (internal-only signals)

Proposed: MySQL DB ─┐
                    ├→ universal_pick_resolver → audit_trail → dashboard
        RSS Feeds ──┘                    ↓
                                     Alpha Correlation Engine (NEW)
                                             ↓
                                       External signal weight in audit
```

### New Files

```
tools/alpha/
├── rss_ingest.py              # Blogwatcher wrapper → structured JSON
├── rss_config.yaml            # Feed URLs, schedule, extraction rules
└── alpha_correlation.py       # Correlate external posts with pick performance

data/external/
├── rss_archive/               # Raw blogwatcher output (timestamped .md files)
└── alpha_signals.json         # Extracted signals (asset_class, sentiment, confidence)
```

### Implementation Steps

1. `pip install blogwatcher-cli` (or use skill directly)
2. Create `rss_config.yaml` with priority feeds:
   ```yaml
   feeds:
     - url: https://www.zerohedge.com/rss.xml
       category: macro
       extract: [headlines, gold, bonds, fed]
     - url: https://api.rss2json.com/v1/api.json?rss_url=https://medium.com/feed/@cobie
       category: crypto
       extract: [btc, eth, alts, regulatory]
     - url: https://www.ecb.europa.eu/rss/press.html
       category: rates
       extract: [rate_decisions, forward_guidance]
   ```
3. Create cron job: `hermes cronjob add --skill blogwatcher --schedule "0 */4 * * *"`
4. Wire `alpha_correlation.py` to check if posts correlate with:
   - Next-day asset_class returns
   - Unusual volume in picks
   - VIX regime changes
5. Surface in `/audit` dashboard as "External Alpha" panel

### Integration Points

- `blogwatcher` skill: load and call for feed monitoring
- `cronjob` tool: schedule 4-hourly RSS fetch
- `trading-audit-system` skill: add external_signal_weight to pick confidence

### Verification

- Confirm blogwatcher successfully fetches from test feed
- Verify JSON output format matches alpha_correlation.py schema
- Check cron job appears in `hermes cronjob list`

### Risks

- RSS feeds may rate-limit or change structure — wrap in retry logic
- Alpha signal extraction requires NLP or keyword matching — start simple, iterate
- Correlation analysis needs lookback window — prevent overfitting to recent news

---

### PR Checklist

- [ ] Create `tools/alpha/rss_config.yaml` with initial feed list
- [ ] Create `tools/alpha/rss_ingest.py` 
- [ ] Create `tools/alpha/alpha_correlation.py`
- [ ] Create `data/external/` directory structure
- [ ] Add cron job for RSS fetch
- [ ] Update `/audit` dashboard to show External Alpha panel
- [ ] Add tests: `tests/alpha/test_rss_ingest.py`
- [ ] Document in CHATWITHCLAUDE.MD