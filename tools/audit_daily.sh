#!/bin/bash
# /audit-daily wrapper script
# Run daily trading audit with proper environment

set -e

cd /mnt/c/findtorontoevents_antigravity.ca

# Load environment
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

# Default values
DAYS=${1:-3}
SWARM_FLAG=""
DB_PATH="${2:-C:/Users/zerou/Downloads/10_123_0_33 (4).sql}"

echo "========================================"
echo "FINDTORONTOEVENTS DAILY AUDIT"
echo "========================================"
echo "Review Period: Last ${DAYS} days"
echo "Database: ${DB_PATH}"
echo ""

# Check if swarm requested
if [ "$3" = "--swarm" ]; then
    SWARM_FLAG="--swarm"
    echo "Swarm Analysis: ENABLED"
else
    echo "Swarm Analysis: disabled (add --swarm to enable)"
fi
echo "========================================"

# Run the audit
python3 tools/audit_daily.py \
    --days "$DAYS" \
    --db-dump "$DB_PATH" \
    $SWARM_FLAG

# Check database status
DB_WSL_PATH="/mnt/c/Users/zerou/Downloads/10_123_0_33 (4).sql"
if [ -f "$DB_WSL_PATH" ]; then
    SIZE=$(du -h "$DB_WSL_PATH" | cut -f1)
    echo ""
    echo "Database Status:"
    echo "  File: $DB_WSL_PATH"
    echo "  Size: $SIZE"
    echo ""
    echo "To inspect database structure:"
    echo "  python3 scripts/inspect_database.py --analyze"
else
    echo ""
    echo "Database Status: Not yet downloaded (check again later)"
fi

echo ""
echo "Audit Complete"
echo "Reports saved to: audit_trail/daily_reports/"
echo "Swarm requests saved to: swarm_requests/"
