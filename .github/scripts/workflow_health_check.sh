#!/usr/bin/env bash
# Workflow Health Check — monitors all workflows for failures
# Usage: bash .github/scripts/workflow_health_check.sh [--fix]
#
# Checks all recently-failed workflows, reports which are still broken,
# and optionally triggers re-runs for stuck ones.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$REPO_DIR"

echo "============================================"
echo "  Workflow Health Check — $(date -u '+%Y-%m-%d %H:%M UTC')"
echo "============================================"
echo ""

# Get all unique workflows that failed in last 24h
FAILURES=$(gh run list --status failure --limit 50 --json workflowName,databaseId,createdAt,headBranch 2>/dev/null)

if [ -z "$FAILURES" ] || [ "$FAILURES" = "[]" ]; then
  echo "No recent failures found. All clear!"
  exit 0
fi

# Extract unique workflow names
WORKFLOW_NAMES=$(echo "$FAILURES" | python -c "
import json, sys
runs = json.load(sys.stdin)
seen = set()
for r in runs:
    name = r['workflowName']
    if name not in seen:
        seen.add(name)
        print(name)
")

BROKEN=0
FIXED=0
AWAITING=0

echo "Checking $(echo "$WORKFLOW_NAMES" | wc -l | tr -d ' ') workflows with recent failures..."
echo ""

while IFS= read -r wf_name; do
  # Get last 3 runs for this workflow
  RECENT=$(gh run list -w "$wf_name" --limit 3 --json conclusion,createdAt,databaseId 2>/dev/null || echo "[]")

  LATEST_CONCLUSION=$(echo "$RECENT" | python -c "
import json, sys
runs = json.load(sys.stdin)
if runs:
    print(runs[0].get('conclusion', 'unknown'))
else:
    print('no_runs')
" 2>/dev/null || echo "unknown")

  LATEST_ID=$(echo "$RECENT" | python -c "
import json, sys
runs = json.load(sys.stdin)
if runs:
    print(runs[0].get('databaseId', ''))
" 2>/dev/null || echo "")

  if [ "$LATEST_CONCLUSION" = "success" ]; then
    echo "  ✅ $wf_name — FIXED (latest run succeeded)"
    FIXED=$((FIXED + 1))
  elif [ "$LATEST_CONCLUSION" = "failure" ]; then
    echo "  ❌ $wf_name — STILL FAILING"
    # Get error summary
    if [ -n "$LATEST_ID" ]; then
      ERROR=$(gh run view "$LATEST_ID" --log-failed 2>/dev/null | grep -E "Error|error|Exception|ModuleNotFoundError|KeyError|ImportError|Not connected" | head -3 | sed 's/^.*\t/    /')
      if [ -n "$ERROR" ]; then
        echo "$ERROR"
      fi
    fi
    BROKEN=$((BROKEN + 1))
  elif [ "$LATEST_CONCLUSION" = "cancelled" ]; then
    echo "  ⚠️  $wf_name — CANCELLED (may need manual re-run)"
    AWAITING=$((AWAITING + 1))
  else
    echo "  🔄 $wf_name — IN PROGRESS or UNKNOWN ($LATEST_CONCLUSION)"
    AWAITING=$((AWAITING + 1))
  fi
done <<< "$WORKFLOW_NAMES"

echo ""
echo "============================================"
echo "  Summary: ✅ $FIXED fixed | ❌ $BROKEN broken | 🔄 $AWAITING pending"
echo "============================================"

exit $BROKEN
