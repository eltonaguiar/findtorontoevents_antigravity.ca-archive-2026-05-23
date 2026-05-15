---
tags: "#update"
aliases: ["Retry Logic Template"]
created: 2026-05-14
source: updates/workflow-fixes-2026-05-14/RETRY_LOGIC_TEMPLATE.md
---

# RETRY_LOGIC_TEMPLATE — Adding Retry to Workflow Steps

**Template for:** Retry Injector Agent in `agents/AGENTS_WORKFLOW_RESILIENCE.md`

---

## When to Add Retry

Add retry when a step:
- Calls an external API (HTTP requests can fail transiently)
- Queries a database (connection drops, timeouts)
- Runs flaky tests (intermittent failures)
- Depends on network I/O (package installs, artifact downloads)

## When NOT to Add Retry

Skip retry when:
- The step is idempotent but side-effectful (e.g., creating a resource — retry may create duplicates)
- The step writes to a database without transaction safety
- Retrying would compound the original error (e.g., OOM on large files)
- The step already has built-in retry in the script itself

## Fix Pattern: `nick-fields/retry`

### Before
```yaml
- name: Fetch prices from API
  run: python tools/fetch_prices.py
```

### After
```yaml
- name: Fetch prices from API
  uses: nick-fields/retry@v3
  with:
    timeout_minutes: 5
    max_attempts: 3
    retry_wait_seconds: 30
    retry_on: error  # retry on any non-zero exit code
    command: python tools/fetch_prices.py
```

## Advanced Patterns

### Selective retry (only on specific exit codes)
```yaml
- name: API call with selective retry
  uses: nick-fields/retry@v3
  with:
    timeout_minutes: 5
    max_attempts: 3
    retry_wait_seconds: 60
    retry_on: error
    warning_on_retry: true
    command: |
      python tools/fetch_prices.py
      EXIT_CODE=$?
      # Only retry on network errors (exit codes 2, 7, 28 from curl)
      if [ $EXIT_CODE -eq 2 ] || [ $EXIT_CODE -eq 7 ] || [ $EXIT_CODE -eq 28 ]; then
        exit 1  # trigger retry
      fi
      exit 0  # all other errors are terminal
```

### Exponential backoff (shell-level)
```yaml
- name: API call with exponential backoff
  shell: bash
  run: |
    for i in 1 2 3 4 5; do
      python tools/fetch_prices.py && break
      sleep $((2**i))
      echo "Retry $i..."
    done
```

### Skipping retry for specific errors
```yaml
- name: Fetch with abort on auth error
  uses: nick-fields/retry@v3
  with:
    timeout_minutes: 5
    max_attempts: 3
    retry_wait_seconds: 30
    command: |
      RESPONSE=$(python tools/fetch_prices.py 2>&1)
      EXIT_CODE=$?
      # Don't retry on 401/403 (auth errors)
      if echo "$RESPONSE" | grep -q "401\|403\|Unauthorized\|Forbidden"; then
        echo "AUTH ERROR - aborting, will not retry"
        exit 0  # exit 0 = don't retry (nick-fields/retry treats 0 as success)
      fi
      exit $EXIT_CODE
```

## Common Retry Configurations

| Scenario | max_attempts | retry_wait_seconds | timeout_minutes |
|----------|-------------|-------------------|-----------------|
| Fast API (REST, <1s) | 3 | 10 | 2 |
| Medium API (DB, 1-5s) | 3 | 30 | 5 |
| Slow API (ML inference) | 2 | 120 | 15 |
| Flaky test suite | 2 | 0 | 10 |
| Package install (pip/npm) | 3 | 15 | 5 |
| Git operations | 3 | 10 | 3 |

## Validation

1. Test with a simulated failure: add `exit 1` temporarily, verify retry triggers
2. Check GitHub Actions logs: look for "Retry attempt 2/3" messages
3. Verify idempotency: run the workflow twice, confirm no duplicate side effects

---

**Related:** `TIMEOUT_FIXES.md`, `API_FALLBACK_PATTERN.md`
