#!/usr/bin/env python3
"""Trace the full pipeline to find trapped strategies."""
import json
from pathlib import Path

# --- 1. Check alpha_engine active picks ---
ae_active = Path("alpha_engine/data/active_picks.json")
with open(ae_active) as f:
    active = json.load(f)

ml_picks = [p for p in active if "ml_enhanced" in str(p.get("strategy", ""))]
print("=== alpha_engine/data/active_picks.json ===")
print("ml_enhanced in active_picks:", len(ml_picks))
for p in ml_picks:
    print(" ", p.get("strategy"), "|", p.get("symbol"), "|", p.get("direction"))

print()

# --- 2. What does the audit dashboard read? ---
audit_data = Path("audit_dashboard/data")
print("=== audit_dashboard/data - which files have ml_enhanced? ===")
for fname in sorted(audit_data.glob("*.json")):
    try:
        with open(fname) as f:
            d = json.load(f)
        picks = d if isinstance(d, list) else d.get("picks", d.get("active_picks", d.get("data", [])))
        if not isinstance(picks, list):
            continue
        ml_strats = [str(x.get("strategy", "")) for x in picks if "ml_enhanced" in str(x.get("strategy", ""))]
        if ml_strats:
            print(fname.name + ":", len(ml_strats), "ml_enhanced picks")
    except Exception:
        pass

print()

# --- 3. Check what the dashboard_generator reads from ---
audit_trail = Path("audit_trail")
if audit_trail.exists():
    dg = audit_trail / "dashboard_generator.py"
    if dg.exists():
        with open(dg) as f:
            content = f.read()
        # Find source data paths
        import re
        paths = re.findall(r'["\']([^"\']*active_picks[^"\']*)["\']', content)
        print("=== dashboard_generator.py reads from: ===")
        for p in set(paths):
            print(" ", p)

# --- 4. Check .github/workflows for what triggers the dashboard ---
wf_dir = Path(".github/workflows")
if wf_dir.exists():
    for wf in sorted(wf_dir.glob("*.yml")):
        with open(wf) as f:
            content = f.read()
        if "dashboard" in content.lower() or "audit" in content.lower():
            print("=== Workflow:", wf.name, "===")
            # Find what scripts it runs
            lines = [l.strip() for l in content.splitlines() if "python" in l.lower() and ("dashboard" in l.lower() or "audit" in l.lower() or "ml_enhanced" in l.lower() or "active_picks" in l.lower())]
            for l in lines[:15]:
                print(" ", l)
            print()
