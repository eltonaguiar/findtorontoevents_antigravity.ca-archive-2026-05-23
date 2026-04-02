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

# --- Early exit: nothing to push ---
LOCAL_HEAD=$(git rev-parse HEAD 2>/dev/null || echo "")
REMOTE_HEAD=$(git rev-parse origin/main 2>/dev/null || echo "")
if [ -n "$LOCAL_HEAD" ] && [ "$LOCAL_HEAD" = "$REMOTE_HEAD" ]; then
    echo "Nothing to push — local HEAD matches origin/main"
    exit 0
fi

# --- Auth token injection ---
# Auto-inject PAT into origin URL if available (fixes 403 for workflows without explicit token)
_TOKEN="${TOKEN_FOR_PUSH:-${GH_PAT:-}}"
if [ -z "$REMOTE_URL" ] && [ -n "$_TOKEN" ] && [ -n "${GITHUB_REPOSITORY:-}" ]; then
    git remote set-url origin "https://x-access-token:${_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" 2>/dev/null || true
    echo "  (remote URL updated with push token)"
fi

# Helper: sanitize output to prevent token leakage in logs
_sanitize() {
    if [ -n "$_TOKEN" ]; then
        sed "s/${_TOKEN}/***TOKEN***/g"
    else
        cat
    fi
}

backoff=$INITIAL_BACKOFF
for attempt in $(seq 1 $MAX_RETRIES); do
    echo "=== Push attempt $attempt/$MAX_RETRIES ==="

    # Remember our commit before pull so we can detect if rebase dropped it
    PRE_PULL_HEAD=$(git rev-parse HEAD 2>/dev/null)

    # Pull latest before push — rebase keeps history linear
    pull_ok=true
    git pull --rebase --no-recurse-submodules origin main 2>&1 | _sanitize || {
        pull_ok=false
        echo "Rebase failed, aborting rebase and trying merge strategy..."
        git rebase --abort 2>/dev/null || true
        # Use -X ours to preserve our local commits over remote on conflict
        if ! git pull --no-rebase --no-recurse-submodules -X ours origin main 2>&1 | _sanitize; then
            echo "WARNING: Merge pull also failed on attempt $attempt"
        fi
    }

    # Safety check: if rebase silently dropped our commit, reset and retry
    POST_PULL_HEAD=$(git rev-parse HEAD 2>/dev/null)
    if [ "$pull_ok" = true ] && [ "$PRE_PULL_HEAD" != "$POST_PULL_HEAD" ]; then
        # Verify our original commit is still in the history
        if ! git merge-base --is-ancestor "$PRE_PULL_HEAD" HEAD 2>/dev/null; then
            # Rebase dropped the commit — check if it's because the content is already upstream
            CURRENT_REMOTE_HEAD=$(git rev-parse origin/main 2>/dev/null || echo "")
            if [ -n "$CURRENT_REMOTE_HEAD" ] && [ "$POST_PULL_HEAD" = "$CURRENT_REMOTE_HEAD" ]; then
                echo "Commit already present on remote — push successful"
                exit 0
            fi
            echo "WARNING: Rebase dropped local commit $PRE_PULL_HEAD — resetting and retrying"
            git reset --hard "$PRE_PULL_HEAD" 2>/dev/null || true
            # Skip push on this attempt, go to next retry
            jitter=$((RANDOM % 4))
            wait_time=$((backoff + jitter))
            sleep $wait_time
            backoff=$((backoff * 2))
            continue
        fi
    fi

    # Check again if there's anything to push after pull
    LOCAL_HEAD=$(git rev-parse HEAD 2>/dev/null || echo "")
    REMOTE_HEAD=$(git rev-parse origin/main 2>/dev/null || echo "")
    if [ -n "$LOCAL_HEAD" ] && [ "$LOCAL_HEAD" = "$REMOTE_HEAD" ]; then
        echo "Already up to date after pull — nothing to push"
        exit 0
    fi

    # Attempt push — sanitize output to avoid leaking tokens
    push_output=""
    push_rc=0
    if [ -n "$REMOTE_URL" ]; then
        push_output=$(git push "$REMOTE_URL" HEAD:main 2>&1) || push_rc=$?
    else
        push_output=$(git push origin main 2>&1) || push_rc=$?
    fi

    echo "$push_output" | _sanitize

    if [ $push_rc -eq 0 ]; then
        echo "Pushed successfully on attempt $attempt"
        exit 0
    fi

    # Detect fatal auth errors — no point retrying these
    if echo "$push_output" | grep -qiE "403|401|Authentication|Permission denied|could not read Username"; then
        echo "ERROR: Authentication/permission failure — aborting (no retry)"
        exit 1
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
