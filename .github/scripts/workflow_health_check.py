#!/usr/bin/env python
"""Workflow Health Check - monitors all workflows for failures."""
import subprocess, json, sys, os

# Force UTF-8 output
if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from datetime import datetime, timezone

def gh(cmd):
    r = subprocess.run(f"gh {cmd}", shell=True, capture_output=True, text=True)
    if r.returncode != 0:
        return []
    try:
        return json.loads(r.stdout)
    except Exception:
        return []

def main():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"\n{'='*55}")
    print(f"  Workflow Health Check -- {now}")
    print(f"{'='*55}\n")

    # Get recent failures
    failures = gh('run list --status failure --limit 50 --json workflowName,databaseId,createdAt')
    if not failures:
        print("No recent failures. All clear!")
        return 0

    # Unique workflow names (preserving order)
    seen = {}
    for r in failures:
        name = r["workflowName"]
        if name not in seen:
            seen[name] = r["databaseId"]

    broken = []
    fixed = []
    pending = []

    for wf_name, fail_id in seen.items():
        recent = gh(f'run list -w "{wf_name}" --limit 3 --json conclusion,databaseId,createdAt')
        if not recent:
            pending.append((wf_name, "no recent runs"))
            continue

        latest = recent[0]
        conclusion = latest.get("conclusion", "unknown")

        if conclusion == "success":
            fixed.append(wf_name)
            print(f"  [OK] {wf_name} -- FIXED")
        elif conclusion == "failure":
            rid = latest["databaseId"]
            err_r = subprocess.run(
                f"gh run view {rid} --log-failed",
                shell=True, capture_output=True, text=True
            )
            err_lines = []
            for line in err_r.stdout.splitlines():
                low = line.lower()
                if any(k in low for k in ["error", "exception", "modulenot", "keyerror", "not connected", "importerror", "no module"]):
                    cleaned = line.split("\t")[-1].strip()
                    if cleaned and "except" not in cleaned.lower():
                        err_lines.append(cleaned)
            err_summary = "; ".join(err_lines[:2]) if err_lines else "unknown error"
            broken.append((wf_name, err_summary))
            print(f"  [FAIL] {wf_name} -- STILL FAILING")
            print(f"         Error: {err_summary[:150]}")
        elif conclusion == "cancelled":
            pending.append((wf_name, "cancelled"))
            print(f"  [SKIP] {wf_name} -- CANCELLED")
        else:
            pending.append((wf_name, conclusion))
            print(f"  [????] {wf_name} -- {conclusion}")

    print(f"\n{'='*55}")
    print(f"  Summary: {len(fixed)} fixed | {len(broken)} broken | {len(pending)} pending")
    print(f"{'='*55}\n")

    if broken:
        print("BROKEN WORKFLOWS:")
        for name, err in broken:
            print(f"  - {name}: {err[:200]}")
        print()

    return len(broken)

if __name__ == "__main__":
    sys.exit(main())
