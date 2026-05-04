# PR5: Send Message Alerting for Audit Events

> Enhancement #5 from ENHANCEMENTS_ROADMAP_V2.md
> Effort: 30min-1hr | Impact: MEDIUM | Status: PROPOSED

## Problem

Audit insights are reactive — you must manually check `/audit` dashboard or read CHATWITHCLAUDE.MD. Critical events go unnoticed:
- Stale strategies exceeding threshold
- Win rate drops below 55%
- New picks from emerging strategies
- Portfolio concentration in single asset class

## Solution

Use `send_message` to push real-time alerts to configured platforms:
- Telegram (primary)
- Discord (secondary)
- Signal (private alerts)

### What send_message Does

- Broadcasts to any connected platform
- Supports MEDIA: attachments for charts/reports
- Integrates with cron jobs for scheduled digests
- Free (uses existing platform APIs)

### Architecture

```
Current:  audit_trail → MySQL → dashboard → manual check (passive)

Proposed: audit_trail → MySQL → dashboard
                             ↓
                       Alert Rules Engine (NEW)
                             ↓
                       send_message(alert_text)
                             ↓
                       Telegram / Discord / Signal
```

### New Files

```
tools/alerting/
├── alert_rules.yaml          # Define what triggers alerts
├── alert_engine.py           # Monitor conditions, fire alerts
└── templates/
    ├── stale_strategy.md     # Template for stale strategy alert
    ├── wr_drop.md            # Template for win rate drop alert
    └── daily_digest.md       # Template for daily summary
```

### Implementation Steps

1. Add Telegram/Discord platform to Hermes config (if not already)
2. Create `alert_rules.yaml`:
   ```yaml
   alerts:
     - name: stale_strategy
       condition: "days_since_last_pick > 30"
       frequency: daily
       message_template: "templates/stale_strategy.md"
       platforms: [telegram]
       
     - name: wr_below_threshold
       condition: "win_rate < 0.55 AND n > 20"
       frequency: realtime
       message_template: "templates/wr_drop.md"
       platforms: [telegram, signal]
       
     - name: daily_digest
       condition: "time == '09:00 UTC'"
       frequency: daily
       message_template: "templates/daily_digest.md"
       platforms: [telegram, discord]
   ```
3. Create `alert_engine.py`:
   - Runs as cron job every hour
   - Queries MySQL for condition matches
   - Formats message from template
   - Calls `send_message(platform, message)`
4. Register `send_message` platform in Hermes config
5. Create message templates with placeholders:
   ```markdown
   ⚠️ STALE STRATEGY ALERT
   
   Strategy: {strategy_name}
   Last Pick: {last_pick_date}
   Win Rate: {win_rate}
   Days Since Active: {days_inactive}
   
   Recommendation: Review or mark for MUTATE/KILL.
   ```
6. Test with `send_message(action='send', target='telegram', message='Test alert')`

### Integration Points

- `send_message` tool: broadcast alerts
- `cronjob` tool: schedule alert_engine.py
- `trading-audit-system` skill: reference alerting in audit workflow

### Verification

- Trigger stale strategy → confirm Telegram message received
- Schedule daily digest → confirm delivery at 09:00 UTC
- Test MEDIA: attachment → verify chart renders in Telegram

### Risks

- Alert fatigue — limit to high-signal events only
- Platform rate limits — batch non-critical alerts into digest
- API key management — store securely in Hermes config

---

### PR Checklist

- [ ] Configure Telegram/Discord in Hermes config
- [ ] Create `tools/alerting/alert_rules.yaml`
- [ ] Create `tools/alerting/alert_engine.py`
- [ ] Create message templates in `tools/alerting/templates/`
- [ ] Add cron job for alert monitoring
- [ ] Test send_message to Telegram
- [ ] Add tests: `tests/alerting/test_alert_engine.py`
- [ ] Document in CHATWITHCLAUDE.MD