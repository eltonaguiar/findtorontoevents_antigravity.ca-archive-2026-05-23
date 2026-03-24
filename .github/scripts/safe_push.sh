#!/bin/bash
# safe_push.sh — Push-only exponential backoff (for workflows that already add+commit)
# Usage: bash .github/scripts/safe_push.sh [remote_url]
#
# If remote_url is provided, pushes to that URL instead of "origin main".
# Handles: pull --rebase before push, exponential backoff on failure
# Designed for GitHub Actions where many workflows push to main concurrently.
# For full add+commit+push, use safe_commit_push.sh instead.

set -uo pipefail

MAX_RETRIES=5
INITIAL_BACKOFF=3  # seconds: 3, 6, 12, 24, 48

REMOTE_URL="${1:-}"

backoff=$INITIAL_BACKOFF
for attempt in $(seq 1 $MAX_RETRIES); do
    echo "=== Push attempt $attempt/$MAX_RETRIES ==="

    # Pull latest before push
    git pull --rebase --no-recurse-submodules origin main 2>/dev/null || {
        echo "Rebase failed, trying merge strategy..."
        git rebase --abort 2>/dev/null || true
        git pull --no-rebase --no-recurse-submodules -X theirs origin main 2>/dev/null || true
    }

    # Attempt push
    if [ -n "$REMOTE_URL" ]; then
        if git push "$REMOTE_URL" HEAD:main 2>&1; then
            echo "Pushed successfully on attempt $attempt"
            exit 0
        fi
    else
        if git push origin main 2>&1; then
            echo "Pushed successfully on attempt $attempt"
            exit 0
        fi
    fi

    echo "Push failed on attempt $attempt, backing off ${backoff}s..."
    sleep $backoff
    backoff=$((backoff * 2))
done

echo "ERROR: All $MAX_RETRIES push attempts failed"
exit 1
