import json
import random
import sys

# Load data
with open('audit_dashboard/data/dashboard_data.json', 'r') as f:
    data = json.load(f)

picks = data.get('picks', {}).get('recent_closed', [])
if not picks:
    print('No recent_closed picks found.')
    sys.exit(1)

# Group picks by asset class (case-insensitive)
asset_groups = {}
for p in picks:
    asset = (p.get('asset_class') or '').strip().upper()
    if not asset:
        continue
    asset_groups.setdefault(asset, []).append(p)

# Function to compute WR, PF, and bootstrap CI for a list of pnl_pct values

def compute_metrics(pnls, n_boot=1000):
    n = len(pnls)
    if n == 0:
        return None
    wins = sum(1 for x in pnls if x > 0)
    wr = wins / n * 100
    gw = sum(x for x in pnls if x > 0)
    gl = abs(sum(x for x in pnls if x <= 0))
    pf = gw / gl if gl > 0 else float('inf')
    # bootstrap profit factor
    boot_pf = []
    for _ in range(n_boot):
        sample = [random.choice(pnls) for _ in range(n)]
        gwb = sum(x for x in sample if x > 0)
        glb = abs(sum(x for x in sample if x <= 0))
        boot_pf.append(gwb / glb if glb > 0 else float('inf'))
    # compute 95% CI (2.5th and 97.5th percentiles)
    boot_pf.sort()
    lo = boot_pf[int(0.025 * n_boot)]
    hi = boot_pf[int(0.975 * n_boot) - 1]
    return n, wr, pf, lo, hi

# Compute and print metrics for each asset class
for asset, group in asset_groups.items():
    pnls = [float(p.get('pnl_pct') or 0) for p in group]
    result = compute_metrics(pnls)
    if result is None:
        continue
    n, wr, pf, lo, hi = result
    print(f"{asset}: n={n}, WR={wr:.1f}%, PF={pf:.2f}, PF CI [{lo:.2f}, {hi:.2f}]")
