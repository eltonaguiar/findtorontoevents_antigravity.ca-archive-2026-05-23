"""One-off: find workflows whose latest run in sample is old (stale)."""
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

runs = json.loads(Path("tmp_runs.json").read_text(encoding="utf-8-sig"))
latest = {}
for r in runs:
    w = r["workflowName"]
    if w not in latest:
        latest[w] = r
now = datetime.now(timezone.utc)
old = []
for w, r in latest.items():
    t = datetime.fromisoformat(r["createdAt"].replace("Z", "+00:00"))
    days = (now - t).total_seconds() / 86400
    if days > 14:
        old.append((w, days, r.get("conclusion") or "n/a", r["createdAt"][:10]))
old.sort(key=lambda x: -x[1])
print(f"Workflows with latest run in last-500 batch older than 14d: {len(old)}")
for row in old[:50]:
    print(f"{row[1]:.1f}d\t{row[2]}\t{row[0]}")
