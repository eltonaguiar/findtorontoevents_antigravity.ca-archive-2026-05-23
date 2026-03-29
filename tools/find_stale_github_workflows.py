#!/usr/bin/env python3
"""List repo workflows whose latest run is missing or older than N days."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def gh_api_json(path: str) -> dict:
    r = subprocess.run(
        ["gh", "api", path],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(r.stdout)


def main() -> None:
    min_days = float(sys.argv[1]) if len(sys.argv) > 1 else 30.0
    now = datetime.now(timezone.utc)
    workflows: list[dict] = []
    page = 1
    while True:
        data = gh_api_json(
            f"repos/eltonaguiar/findtorontoevents_antigravity.ca/actions/workflows?per_page=100&page={page}"
        )
        batch = data.get("workflows") or []
        workflows.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    stale = []
    never = []
    for w in workflows:
        wid = w["id"]
        path = w.get("path", "")
        state = w.get("state", "")
        name = w.get("name", path)
        try:
            runs = gh_api_json(
                f"repos/eltonaguiar/findtorontoevents_antigravity.ca/actions/workflows/{wid}/runs?per_page=1"
            )
        except subprocess.CalledProcessError as e:
            stale.append((name, path, state, f"api_error: {e.stderr[:200]}"))
            continue
        items = runs.get("workflow_runs") or []
        if not items:
            never.append((name, path, state))
            continue
        created = items[0].get("created_at", "")
        conc = items[0].get("conclusion") or ""
        status = items[0].get("status") or ""
        try:
            t = datetime.fromisoformat(created.replace("Z", "+00:00"))
        except ValueError:
            continue
        days = (now - t).total_seconds() / 86400
        if days >= min_days:
            stale.append(
                (name, path, state, f"{days:.1f}d ago", conc, status, created[:10])
            )

    never.sort(key=lambda x: x[1])
    stale.sort(key=lambda x: str(x[3]))

    print(f"Total workflows on GitHub: {len(workflows)}")
    print(f"Never run: {len(never)}")
    print(f"Latest run >= {min_days} days ago: {len(stale)}")
    print()
    if never:
        print("=== Never run ===")
        for row in never[:80]:
            print(f"  {row[2]:8} {row[1]}")
        if len(never) > 80:
            print(f"  ... and {len(never) - 80} more")
        print()
    if stale:
        print(f"=== Stale (>={min_days}d) ===")
        for row in stale[:80]:
            print("  " + "\t".join(str(x) for x in row))
        if len(stale) > 80:
            print(f"  ... and {len(stale) - 80} more")


if __name__ == "__main__":
    main()
