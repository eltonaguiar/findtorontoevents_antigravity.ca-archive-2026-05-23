import json, sys, os

fp = "audit_trail/data/dashboard_payload.json"
with open(fp, "r", encoding="utf-8") as f:
    d = json.load(f)

print(f"Type: {type(d).__name__}")
if isinstance(d, dict):
    for k, v in d.items():
        raw = json.dumps(v)
        size_kb = len(raw.encode()) / 1024
        if isinstance(v, list):
            print(f"  {k}: list[{len(v)}] = {size_kb:.1f} KB")
            if len(v) > 0 and isinstance(v[0], dict):
                keys = list(v[0].keys())
                print(f"    fields: {keys[:10]}")
        elif isinstance(v, dict):
            print(f"  {k}: dict[{len(v)} keys] = {size_kb:.1f} KB")
        else:
            print(f"  {k}: {type(v).__name__} = {size_kb:.1f} KB")
elif isinstance(d, list):
    print(f"List of {len(d)} items")
    if len(d) > 0 and isinstance(d[0], dict):
        keys = list(d[0].keys())
        print(f"Fields: {keys}")
    raw = json.dumps(d)
    print(f"Total size: {len(raw.encode())/1024/1024:.2f} MB")
