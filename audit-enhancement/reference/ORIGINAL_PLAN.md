---
name: Per-asset audit quality
overview: Implement per-asset-class quality gating and dashboard reporting so `/audit` only surfaces high-quality picks across CRYPTO, EQUITY, FOREX, COMMODITY, FUTURES, BOND, and ETF with CI enforcement.
todos:
  - id: baseline-per-class-metrics
    content: Collect baseline per-asset-class quality metrics from current dashboard payload and monitor script
    status: pending
  - id: implement-per-class-smart-gates
    content: Apply class-specific thresholds in quality_gates smart gate path and tune penalty stacking
    status: pending
  - id: emit-payload-summaries
    content: Add smart_picks_by_asset and asset_class_summary fields in dashboard generator output
    status: pending
  - id: update-audit-ui
    content: Wire per-class smart pick counts/badges/tooltips in template.html
    status: pending
  - id: enforce-ci-quality-gates
    content: Add per-asset-class quality failure checks to audit-dashboard GitHub workflow
    status: pending
  - id: verify-and-rollout
    content: Run local validation, confirm payload/UI behavior, then ship via GitHub pipeline
    status: pending
isProject: false
---

# Per-Asset-Class Audit Quality Plan – Implementation Guide

## Role and Objective
Design and deliver a production-ready per-asset-class quality gating system for `findtorontoevents.ca/audit` that:
- enforces class-specific quality thresholds,
- publishes class-level summaries in payload,
- blocks regressions in CI,
- keeps UI filter compatibility,
- avoids starvation for low-volume classes.

## In-Scope Files
- [E:/findtorontoevents_antigravity.ca/audit_trail/quality_gates.py](E:/findtorontoevents_antigravity.ca/audit_trail/quality_gates.py)
- [E:/findtorontoevents_antigravity.ca/audit_trail/dashboard_generator.py](E:/findtorontoevents_antigravity.ca/audit_trail/dashboard_generator.py)
- [E:/findtorontoevents_antigravity.ca/audit_dashboard/template.html](E:/findtorontoevents_antigravity.ca/audit_dashboard/template.html)
- [E:/findtorontoevents_antigravity.ca/audit_trail/quality_monitor.py](E:/findtorontoevents_antigravity.ca/audit_trail/quality_monitor.py)
- [E:/findtorontoevents_antigravity.ca/.github/workflows/audit-dashboard.yml](E:/findtorontoevents_antigravity.ca/.github/workflows/audit-dashboard.yml)

---

## Phase 1: Baseline and Threshold Calibration

### 1.1 Extraction Steps (real corpus, no synthetic data)
1. Read current payload from `audit_dashboard/data/dashboard_data.json`.
2. Normalize class labels (`COMMODITIES->COMMODITY`, `BONDS->BOND`, `ETFS->ETF`).
3. Compute per class:
   - `active_count`
   - `smart_count`
   - score quantiles (`min`, `p25`, `p50`, `p75`, `max`)
   - forward WR quantiles (`min`, `p25`, `p50`, `p75`, `max`)
   - `corrupted_rows` count
4. Save output to `reports/per_asset_quality_baseline_<date>.md`.

### 1.2 Baseline extraction script (Python outline)
```python
import json
from pathlib import Path

classes = ["CRYPTO","EQUITY","FOREX","COMMODITY","FUTURES","BOND","ETF"]
data = json.loads(Path("audit_dashboard/data/dashboard_data.json").read_text())
active = data.get("picks", {}).get("active", [])
smart = data.get("picks", {}).get("smart", [])

def norm_ac(row):
    ac = str(row.get("asset_class","")).upper().strip()
    return {"COMMODITIES":"COMMODITY","BONDS":"BOND","ETFS":"ETF"}.get(ac, ac)

def quantiles(values):  # return min/p25/p50/p75/max
    ...

for ac in classes:
    arows = [r for r in active if norm_ac(r) == ac]
    srows = [r for r in smart if norm_ac(r) == ac]
    # compute metrics...
```

### 1.3 Observed distribution table (current payload snapshot)
| Asset Class | Active | Smart | Score Min | Score P25 | Score P50 | Score P75 | Score Max | FWR Min | FWR P25 | FWR P50 | FWR P75 | FWR Max | Corrupted |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| CRYPTO | 10 | 0 | 0.000 | 9.750 | 68.000 | 96.500 | 100.000 | 0.000 | 0.628 | 0.642 | 0.708 | 1.000 | 0 |
| EQUITY | 5 | 0 | 20.000 | 40.000 | 40.000 | 40.000 | 57.000 | 0.200 | 0.200 | 0.551 | 0.551 | 0.760 | 0 |
| FOREX | 3 | 0 | 0.000 | 20.000 | 40.000 | 50.000 | 60.000 | 0.459 | 0.459 | 0.459 | 0.502 | 0.545 | 0 |
| COMMODITY | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 |
| FUTURES | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 |
| BOND | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 |
| ETF | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 |

### 1.4 Recommended threshold strategy (data-driven)
Because current sample is sparse for 4 classes, use a dual policy:
- **Evidence classes (have active rows):** set floor from quantiles.
- **Sparse classes (0 active):** set provisional floor from non-crypto baseline median and run in CI warn mode until enough volume.

| Class | smart min score (phase-1) | min forward WR | max corrupted rows | Quantile rationale |
|---|---:|---:|---:|---|
| CRYPTO | 65 | 0.62 | 0 | score floor near p50; WR floor near p25 |
| EQUITY | 40 | 0.50 | 0 | score floor at p50; WR floor below p50 to avoid starvation |
| FOREX | 40 | 0.46 | 0 | score floor at p50; WR floor at min observed |
| COMMODITY | 40 (warn mode) | 0.50 (warn mode) | 0 | insufficient volume, provisional |
| FUTURES | 45 (warn mode) | 0.50 (warn mode) | 0 | insufficient volume, provisional |
| BOND | 35 (warn mode) | 0.50 (warn mode) | 0 | insufficient volume, provisional |
| ETF | 40 (warn mode) | 0.50 (warn mode) | 0 | insufficient volume, provisional |

---

## Phase 2: Backend Gate Logic Updates

### 2.1 `passes_smart_gate()` class-specific enforcement
```python
ASSET_THRESHOLDS = {
    "CRYPTO":   {"min_score": 65, "min_fwr": 0.62, "min_trades": 10},
    "EQUITY":   {"min_score": 40, "min_fwr": 0.50, "min_trades": 5},
    "FOREX":    {"min_score": 40, "min_fwr": 0.46, "min_trades": 3},
    "COMMODITY":{"min_score": 40, "min_fwr": 0.50, "min_trades": 0},
    "FUTURES":  {"min_score": 45, "min_fwr": 0.50, "min_trades": 0},
    "BOND":     {"min_score": 35, "min_fwr": 0.50, "min_trades": 0},
    "ETF":      {"min_score": 40, "min_fwr": 0.50, "min_trades": 0},
}

def passes_smart_gate(pick):
    if not passes_active_gate(pick):
        return False

    ac = norm_asset_class(pick.get("asset_class"))
    cfg = ASSET_THRESHOLDS.get(ac, ASSET_THRESHOLDS["CRYPTO"])
    score = _float(pick.get("score", 0))
    fwr = _effective_forward_wr_ratio(pick)
    trades = _effective_forward_trades(pick)

    reasons = []
    if score < cfg["min_score"]:
        reasons.append(f"score<{cfg['min_score']}")
    if fwr > 0 and fwr < cfg["min_fwr"]:
        reasons.append(f"forward_wr<{cfg['min_fwr']}")
    if trades < cfg["min_trades"]:
        reasons.append(f"forward_trades<{cfg['min_trades']}")

    if reasons:
        pick["_smart_reject_reasons"] = reasons
        return False
    return True
```

### 2.2 `passes_active_gate()` permissive tuning plus hard safety
```python
def passes_active_gate(pick):
    # preserve hard safety blocks
    if not pick.get("symbol"):
        return False
    if _is_corrupted_outcome_row(pick):
        return False
    if _missing_required_trade_geometry(pick):
        return False
    if _blocked_symbol_or_strategy_pair(pick):
        return False

    # keep permissive: avoid strict score/WR floors here
    # active gate should filter catastrophes, not enforce smart-quality thresholds
    return True
```

### 2.3 Over-stacking penalty reduction
- Current risk: penalties from unrelated contexts accumulate and zero valid rows.
- Change:
  - cap total penalty per logical bucket (`direction`, `confidence`, `staleness`, `trust`),
  - apply most severe penalty per bucket (not sum of all in bucket),
  - add floor clamp so one row cannot be annihilated by correlated penalties.

```python
penalty_bucket = defaultdict(int)
penalty_bucket["direction"] = min(penalty_bucket["direction"], -8)  # strongest only
...
total_penalty = sum(penalty_bucket.values())
total_penalty = max(total_penalty, -35)  # cap collapse
score += total_penalty
```

### 2.4 Threshold rationale
- CRYPTO: high sample and wider score spread; floor aligned to observed median quality.
- EQUITY/FOREX: lower sample; floor near observed center to prevent starvation.
- Low-volume classes: provisional floors with CI warn mode until volume stabilizes.

---

## Phase 3: Dashboard Payload Enhancement

### 3.1 Schema additions
```json
{
  "assetClassSummary": {
    "<CLASS>": {
      "activeCount": 0,
      "smartCount": 0,
      "avgScore": 0.0,
      "forwardWR": 0.0,
      "thresholdPass": false,
      "lastUpdated": "2026-05-02T06:03:00Z"
    }
  },
  "smartPicksByAsset": {
    "<CLASS>": [
      { "id": "pick-id", "asset_class": "CRYPTO", "score": 72.0, "forward_wr": 0.66 }
    ]
  }
}
```

### 3.2 Realistic payload snippet (from current baseline shape)
```json
{
  "assetClassSummary": {
    "CRYPTO": {
      "activeCount": 10,
      "smartCount": 0,
      "avgScore": 56.1,
      "forwardWR": 0.627,
      "thresholdPass": false,
      "lastUpdated": "2026-05-02T06:03:00Z"
    },
    "EQUITY": {
      "activeCount": 5,
      "smartCount": 0,
      "avgScore": 39.4,
      "forwardWR": 0.452,
      "thresholdPass": false,
      "lastUpdated": "2026-05-02T06:03:00Z"
    }
  },
  "smartPicksByAsset": {
    "CRYPTO": [],
    "EQUITY": []
  }
}
```

### 3.3 `dashboard_generator.py` code outline
```python
asset_classes = ["CRYPTO","EQUITY","FOREX","COMMODITY","FUTURES","BOND","ETF"]
payload["assetClassSummary"] = {}
payload["smartPicksByAsset"] = {}

for ac in asset_classes:
    active_rows = [p for p in active if norm_asset_class(p.get("asset_class")) == ac]
    smart_rows = [p for p in active_rows if passes_smart_gate(dict(p))]
    payload["smartPicksByAsset"][ac] = smart_rows

    payload["assetClassSummary"][ac] = {
        "activeCount": len(active_rows),
        "smartCount": len(smart_rows),
        "avgScore": mean_or_zero([_float(p.get("score")) for p in active_rows]),
        "forwardWR": mean_or_zero([_fwr(p) for p in active_rows if _fwr(p) is not None]),
        "thresholdPass": class_threshold_pass(ac, active_rows, smart_rows),
        "lastUpdated": generated_at_iso,
    }
```

---

## Phase 4: UI Surface and Labeling

### 4.1 `template.html` additions
```html
<div class="asset-quality-badge pass" title="Thresholds: score>=65, fwr>=0.62. Updated 2026-05-02T06:03:00Z">
  CRYPTO: 0 smart picks | 56.1 avg quality
</div>
<div class="asset-quality-badge warn" title="Thresholds: score>=40, fwr>=0.50. Updated 2026-05-02T06:03:00Z">
  EQUITY: 0 smart picks | 39.4 avg quality
</div>
```

### 4.2 Badge status rules
- Green: `thresholdPass=true`
- Yellow: class active but below threshold (or warn mode class)
- Red: meaningful volume and zero smart picks under hard mode

### 4.3 Filter compatibility checklist
- [ ] Existing date-range filters still work.
- [ ] Existing score filters still work.
- [ ] Existing asset dropdown (`f-asset`) still works.
- [ ] Smart Picks asset filters work with `smartPicksByAsset`.
- [ ] Missing/sparse classes render gracefully (no JS errors).

---

## Phase 5: CI Quality Gate Implementation

### 5.1 Workflow changes (`audit-dashboard.yml`)
```yaml
- name: Validate per-asset quality gates
  run: |
    python audit_trail/quality_monitor.py --check-per-asset
    python audit_trail/check_asset_quality_gate.py
```

### 5.2 Check logic (explicit, auditable floors)
```python
MIN_ACTIVE_FOR_ENFORCEMENT = 10
QUALITY_GATE_MODE = os.getenv("QUALITY_GATE_MODE", "warn")  # warn|hard
FLOORS = {
    "CRYPTO": {"min_avg_score": 65, "min_forward_wr": 0.62},
    "EQUITY": {"min_avg_score": 40, "min_forward_wr": 0.50},
    "FOREX":  {"min_avg_score": 40, "min_forward_wr": 0.46},
    "COMMODITY": {"min_avg_score": 40, "min_forward_wr": 0.50},
    "FUTURES": {"min_avg_score": 45, "min_forward_wr": 0.50},
    "BOND": {"min_avg_score": 35, "min_forward_wr": 0.50},
    "ETF": {"min_avg_score": 40, "min_forward_wr": 0.50},
}
```

Violation rules:
- if `activeCount >= MIN_ACTIVE_FOR_ENFORCEMENT` and `smartCount == 0` -> violation.
- if `avgScore < min_avg_score` or `forwardWR < min_forward_wr` -> violation.
- if `QUALITY_GATE_MODE=hard` and any violation exists -> exit 1.
- if `QUALITY_GATE_MODE=warn` -> emit warnings and pass.

### 5.3 Verification and rollout sequence
1. `py_compile` changed Python files.
2. run `quality_monitor.py` with per-asset report.
3. validate payload contains all 7 `assetClassSummary` keys.
4. local UI spot-check badges and filters.
5. push branch and observe CI quality gate behavior.
6. promote `warn -> hard` once stable for one full cycle.

---

## Risk Mitigation and Notes
- **Single-trade/zero-volume classes**
  - Always emit summary objects; skip hard failures until `activeCount >= N`.
- **Thresholds too strict**
  - Roll back to previous floor constants via one config change; keep historical baseline files for quick restore.
- **Post-deployment starvation**
  - Monitor `smartCount/activeCount` per class daily; auto-open tuning task if class is zero for 3 consecutive cycles.
- **Corrupted rows**
  - Hard reject in active and smart paths for all classes.

## Self-Check
- [ ] All seven classes covered in tables and thresholds.
- [ ] Thresholds derived from observed payload distributions.
- [ ] `passes_smart_gate()` and `passes_active_gate()` updates included with rationale.
- [ ] Payload schema includes `activeCount`, `smartCount`, `avgScore`, `forwardWR`, `thresholdPass`.
- [ ] CI hard/warn behavior explicit and auditable.
- [ ] UI compatibility and rollback strategy documented.

---

## Audit-Engine Blueprint Addendum

### A) End-to-End Architecture (implementation mapping)
```text
Repo Scanner -> Metadata Extractor -> Backtest Runner -> KPI/Classification Engine
-> Strategy Health + Gap Analysis -> Payload/Report Generator -> CI Quality Gate
```

### B) Module Contract Plan (production paths)
- **Scanner layer**
  - `audit_trail/strategy_scanner.py`
  - Responsibilities:
    - discover strategy files,
    - extract `STRATEGY_CONFIG` and docstring metadata,
    - emit `strategies_meta.json`.
- **Backtest adapter layer**
  - `audit_trail/backtest_harness.py`
  - Responsibilities:
    - run strategy in sandboxed process,
    - enforce no-lookahead data slicing,
    - emit standardized trades and PnL outputs.
- **KPI and classification layer**
  - `audit_trail/quality_monitor.py` (extended)
  - Responsibilities:
    - compute Sharpe/Sortino/Calmar/MaxDD/WR,
    - map to classifications (`active`, `smart`, `closed`, `high_conviction`, `dna_mutate`).
- **Payload and UI layer**
  - `audit_trail/dashboard_generator.py`, `audit_dashboard/template.html`
  - Responsibilities:
    - publish per-class summaries and segmented smart picks,
    - display class badges and drill-down tooltips.
- **CI enforcement layer**
  - `.github/workflows/audit-dashboard.yml`
  - Responsibilities:
    - run quality monitor/check scripts,
    - fail on hard regressions with explicit floors.

### C) Concrete repository scanner example (`STRATEGY_CONFIG` extraction)
```python
import ast
from pathlib import Path

def find_strategy_files(root: Path) -> list[Path]:
    return list(root.rglob("strategies/**/*.py"))

def parse_strategy_meta(path: Path) -> dict:
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(path))
    meta = {
        "file": str(path),
        "name": path.stem,
        "asset_class": None,
        "horizon": None,
        "signals": [],
        "version": None,
    }

    # module-level docstring fallback
    doc = ast.get_docstring(tree) or ""
    for line in doc.splitlines():
        if ":" not in line:
            continue
        k, v = [x.strip() for x in line.split(":", 1)]
        lk = k.lower().replace(" ", "_")
        if lk in meta:
            meta[lk] = v

    # STRATEGY_CONFIG (preferred source)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "STRATEGY_CONFIG":
                    cfg = ast.literal_eval(node.value)
                    if isinstance(cfg, dict):
                        meta.update(cfg)
    return meta
```

### D) Market and benchmark data source plan
- **Primary market data**
  - Use existing repository historical data first (`data/`, `audit_dashboard/data/`, strategy-native feeds).
  - Canonical format in pipeline:
    - columns: `timestamp, symbol, open, high, low, close, volume, asset_class`
    - timezone normalized to UTC.
- **Benchmark mapping (per class)**
  - `EQUITY -> SPY`
  - `CRYPTO -> BTC-USD`
  - `FOREX -> DXY proxy or pair-specific synthetic basket`
  - `COMMODITY -> broad commodity ETF/index proxy`
  - `BOND -> aggregate bond index proxy`
  - `ETF -> SPY/sector benchmark by ETF type`
- **Fallback hierarchy**
  - repo-local cached files -> approved public API adapter -> previous validated snapshot.

### E) Threshold and edge-checklist customization model
- **Config file (auditable)**
  - add `audit_trail/config/per_asset_thresholds.json` with:
    - score floors,
    - forward WR floors,
    - min trade evidence,
    - CI enforcement mode.
- **Hedge-quality edge checklist**
  - Minimum 2-of-N flags per strategy:
    - factor exposure,
    - macro regime filter,
    - alternative data usage,
    - execution advantage.
- **Scoring formula (configurable)**
```python
def hedge_fund_score(info_ratio: float, edge_flags: list[bool]) -> float:
    edge_component = sum(edge_flags) / max(len(edge_flags), 1)
    return 0.5 * info_ratio + 0.5 * edge_component
```

### F) Backtesting protocol hardening checklist
- No-lookahead split enforcement (train/test by timestamp).
- Survivorship bias protection via historical universe snapshot.
- Rolling OOS validation (>= 6 months when data permits).
- Transaction cost and slippage per asset class.
- Liquidity floor (`avg_dollar_volume` minimum).
- Optional Monte-Carlo perturbation confidence bands.

### G) CI orchestration additions
- Add nightly job for full audit-engine run (separate from PR gate).
- Add PR-summary artifact:
  - class-by-class gate result table,
  - top rejection reasons,
  - regression deltas vs previous successful run.
- Keep PR gate lightweight and deterministic; move heavy simulations to scheduled workflow.

### H) Execution priority recommendation
1. Implement scanner + metadata extraction contract first.
2. Implement per-class payload + CI gates second.
3. Integrate optional backtest/health/mutation services third (feature-flagged).