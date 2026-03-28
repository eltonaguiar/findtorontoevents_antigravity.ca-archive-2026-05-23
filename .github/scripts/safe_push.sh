#!/bin/bash
# safe_push.sh — Push-only exponential backoff (for workflows that already add+commit)
# Usage: bash .github/scripts/safe_push.sh [remote_url]
#
# If remote_url is provided, pushes to that URL instead of "origin main".
# Handles: pull --rebase before push, exponential backoff on failure
# Designed for GitHub Actions where many workflows push to main concurrently.
# For full add+commit+push, use safe_commit_push.sh instead.

set -uo pipefail

MAX_RETRIES=7
INITIAL_BACKOFF=2  # seconds

REMOTE_URL="${1:-}"

# Auto-inject PAT into origin URL if available (fixes 403 for workflows without explicit token)
_TOKEN="${TOKEN_FOR_PUSH:-${GH_PAT:-}}"
if [ -z "$REMOTE_URL" ] && [ -n "$_TOKEN" ] && [ -n "${GITHUB_REPOSITORY:-}" ]; then
    git remote set-url origin "https://x-access-token:${_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" 2>/dev/null || true
    echo "  (remote URL updated with push token)"
fi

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

    # Add jitter (0-3s random) to backoff to reduce thundering herd
    jitter=$((RANDOM % 4))
    wait_time=$((backoff + jitter))
    echo "Push failed on attempt $attempt, backing off ${wait_time}s..."
    sleep $wait_time
    backoff=$((backoff * 2))
done

echo "ERROR: All $MAX_RETRIES push attempts failed"
exit 1
