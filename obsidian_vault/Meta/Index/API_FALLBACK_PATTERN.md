---
tags: "#update"
aliases: ["Api Fallback Pattern"]
created: 2026-05-14
source: updates/workflow-fixes-2026-05-14/API_FALLBACK_PATTERN.md
---

# API_FALLBACK_PATTERN — Graceful Degradation for API-Dependent Workflows

**Template for:** Workflow Resilience Agent in `agents/AGENTS_WORKFLOW_RESILIENCE.md`

---

## When to Add Fallbacks

Add fallback when a workflow step:
- Calls a single external API with no alternative data source
- The API has known uptime issues or rate limits
- Failing the step breaks the entire workflow
- The data is "nice to have" but not strictly required

## When NOT to Add Fallbacks

Skip fallback when:
- The data is mission-critical and stale/partial data is worse than no data
- The API has 99.9%+ uptime SLA and the workflow can tolerate rare failures
- Adding a fallback would silently degrade data quality (users wouldn't know)

---

## Pattern 1: Try Primary → Fallback to Secondary

```yaml
- name: Fetch market data
  id: market_data
  run: |
    # Try primary source
    if python tools/fetch_market_data.py --source=primary 2>/dev/null; then
      echo "SOURCE=primary" >> $GITHUB_OUTPUT
      echo "STATUS=✅ Primary" >> $GITHUB_OUTPUT
    # Fallback to secondary
    elif python tools/fetch_market_data.py --source=secondary 2>/dev/null; then
      echo "SOURCE=secondary" >> $GITHUB_OUTPUT
      echo "STATUS=⚠️ Fallback" >> $GITHUB_OUTPUT
    # Last resort: use cached data
    else
      echo "SOURCE=cache" >> $GITHUB_OUTPUT
      echo "STATUS=🔴 Stale cache" >> $GITHUB_OUTPUT
      cp data/cache/latest.json data/output.json
      exit 0  # non-fatal, but flag the degraded state
    fi
```

## Pattern 2: Multi-Source Fan-Out (First Success Wins)

```yaml
- name: Fetch with multi-source fan-out
  run: |
    SOURCES=("primary" "secondary" "tertiary")
    for src in "${SOURCES[@]}"; do
      echo "Trying $src..."
      if python tools/fetch_prices.py --source="$src" --timeout=30 2>/tmp/fetch_err.txt; then
        echo "✅ Got data from $src"
        exit 0
      fi
      echo "❌ $src failed: $(cat /tmp/fetch_err.txt | head -3)"
    done
    echo "FATAL: All sources failed"
    exit 1
```

## Pattern 3: Stale Cache with TTL

```yaml
- name: Fetch or use cache
  run: |
    CACHE_FILE="data/cache/prices_$(date +%Y%m%d).json"
    CACHE_MAX_AGE_HOURS=6

    # Try live fetch
    if python tools/fetch_prices.py --output="$CACHE_FILE" 2>/dev/null; then
      echo "✅ Live data fetched"
      exit 0
    fi

    # Find most recent cache file within TTL
    RECENT=$(find data/cache/ -name "prices_*.json" -mmin -$((CACHE_MAX_AGE_HOURS * 60)) | sort -r | head -1)
    if [ -n "$RECENT" ]; then
      echo "⚠️ Using cached data from $(basename $RECENT) (age: $(stat -c%y "$RECENT"))"
      cp "$RECENT" data/output.json
      exit 0
    fi

    echo "FATAL: No live data and no fresh cache"
    exit 1
```

## Pattern 4: Degraded Mode (Partial Data OK)

```yaml
- name: Fetch all data sources (degraded mode)
  run: |
    FAILURES=0
    TOTAL=0

    # Each source is independent
    for src in source_a source_b source_c source_d; do
      TOTAL=$((TOTAL + 1))
      if ! python tools/fetch_$src.py 2>/dev/null; then
        FAILURES=$((FAILURES + 1))
        echo "⚠️ $src failed"
      fi
    done

    # Fail only if too many sources are down
    FAILURE_RATE=$((FAILURES * 100 / TOTAL))
    if [ $FAILURE_RATE -gt 50 ]; then
      echo "FATAL: $FAILURES/$TOTAL sources failed ($FAILURE_RATE%)"
      exit 1
    fi

    echo "⚠️ Degraded: $FAILURES/$TOTAL sources failed, proceeding with partial data"
```

## Sports Betting Workflow Example (Existing)

The `sports-betting-refresh.yml` already implements this pattern:
```yaml
# Simplified from actual workflow
- name: NBA/NHL primary
  run: python fetch_nba.py || true
- name: NBA/NHL fallback (inject mode)
  if: failure()
  run: python fetch_nba.py --inject
- name: Multi-source fallback
  if: failure()
  run: python fetch_all_sources.py --all
- name: BALLDONTLIE fallback
  if: failure()
  run: python fetch_balldontlie.py
```

---

## Validation Checklist

- [ ] Primary source fails → fallback activates within 30s
- [ ] Fallback data is marked/flagged as degraded (QA can audit later)
- [ ] All sources failing → workflow fails explicitly (not silently)
- [ ] Cache files have TTL and don't grow unbounded
- [ ] Fallback path is tested periodically (not just when primary fails)
- [ ] Discord/webhook notification on fallback activation

---

**Related:** `TIMEOUT_FIXES.md`, `RETRY_LOGIC_TEMPLATE.md`
