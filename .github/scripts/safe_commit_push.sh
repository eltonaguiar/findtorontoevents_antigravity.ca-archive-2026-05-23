#!/bin/bash
# safe_commit_push.sh — Robust commit + push with exponential backoff
# Usage: safe_commit_push.sh "commit message" [files_to_add...]
#
# Handles: pull conflicts, push race conditions, exponential backoff
# Designed for GitHub Actions where many workflows push to main concurrently.

set -euo pipefail

MAX_RETRIES=5
INITIAL_BACKOFF=3  # seconds

commit_msg="$1"
shift
files_to_add=("$@")

if [ ${#files_to_add[@]} -eq 0 ]; then
    echo "ERROR: No files specified to commit"
    exit 1
fi

git config user.name "github-actions[bot]"
git config user.email "github-actions[bot]@users.noreply.github.com"

# Auto-inject PAT into origin URL if available (fixes 403 for workflows without explicit token)
_TOKEN="${TOKEN_FOR_PUSH:-${GH_PAT:-}}"
if [ -n "$_TOKEN" ] && [ -n "${GITHUB_REPOSITORY:-}" ]; then
    git remote set-url origin "https://x-access-token:${_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" 2>/dev/null || true
fi

# Stage files
for f in "${files_to_add[@]}"; do
    git add "$f" 2>/dev/null || true
done

# Check if anything to commit
if git diff --cached --quiet; then
    echo "No changes to commit"
    exit 0
fi

# Stash staged changes so we can pull cleanly
git stash 2>/dev/null || true

backoff=$INITIAL_BACKOFF
for attempt in $(seq 1 $MAX_RETRIES); do
    echo "=== Push attempt $attempt/$MAX_RETRIES ==="

    # Fresh pull before each attempt
    git pull --rebase -X theirs origin main 2>/dev/null || {
        echo "Rebase failed, trying merge strategy..."
        git rebase --abort 2>/dev/null || true
        git checkout --theirs -- . 2>/dev/null || true
        git add . 2>/dev/null || true
        git pull --no-rebase -X theirs origin main 2>/dev/null || true
    }

    # Restore our stashed changes
    if [ "$attempt" -eq 1 ]; then
        git stash pop 2>/dev/null || {
            echo "Stash pop conflict — keeping our generated files"
            for f in "${files_to_add[@]}"; do
                git checkout --theirs -- "$f" 2>/dev/null || true
            done
            git diff --name-only --diff-filter=U 2>/dev/null | xargs -r git checkout --theirs -- 2>/dev/null || true
            git diff --name-only --diff-filter=U 2>/dev/null | xargs -r git add 2>/dev/null || true
            git stash drop 2>/dev/null || true
        }
    fi

    # Re-stage our target files and commit
    for f in "${files_to_add[@]}"; do
        git add "$f" 2>/dev/null || true
    done

    if git diff --cached --quiet; then
        echo "No changes after pull — already up to date"
        exit 0
    fi

    # Only commit if HEAD doesn't already have our message (avoid duplicate commits)
    git diff --cached --quiet || git commit -m "$commit_msg" 2>/dev/null || true

    # Push (disable set -e for this command so retry loop continues)
    set +e
    git push origin main 2>/dev/null
    push_rc=$?
    set -e
    if [ $push_rc -eq 0 ]; then
        echo "Pushed successfully on attempt $attempt"
        exit 0
    fi

    echo "Push failed on attempt $attempt, backing off ${backoff}s..."
    sleep $backoff
    backoff=$((backoff * 2))  # exponential backoff: 3, 6, 12, 24, 48
done

echo "ERROR: All $MAX_RETRIES push attempts failed"
exit 1
