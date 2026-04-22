"""
Prototype: Optuna sweep over High Conviction (HC) gate threshold parameters.

Training signal: closed-pick realized outcomes from
`audit_trail/data/universal_resolved_picks.json` (5000 crypto picks, CLOSED).

What this script does
---------------------
1.  Loads closed picks and enriches them with reasonable defaults for the HC-required
    fields not stored in the resolved-picks snapshot (score, trust_score,
    source_systems list, wf_verdict, hf_conviction_tier). Real values from the
    dataset (confidence, forward_trades, forward_wr, trust_tier, regime,
    source_system) are kept whenever present.
2.  Defines an Optuna study over 11 threshold parameters (per-asset score floors,
    per-asset forward-WR floors, forex-relaxed WR, confidenceMax,
    independentGroupsMin, trust-score floors).
3.  For each trial, monkey-patches
    `tools.dashboard_hc_rules.get_hc_gate_params()` to return the candidate
    params, invalidates the param cache, then re-runs the HC predicate over the
    enriched dataset.
4.  Measures realized metrics on retained picks: WR, profit factor, total
    pnl_pct, n_retained. A constraint of n_retained >= 100 is enforced via
    heavy penalty.
5.  Objective: a weighted sum that rewards PF + a soft log(n_retained) bonus so
    the sweep does not collapse to a trivial tiny sample.
6.  Runs N trials (default 100), prints top-5, writes best params to a tmp JSON.

IMPORTANT: This is a *prototype*. It does NOT modify
`config/hc_gate_params.json`, `tools/dashboard_hc_rules.py`, or `hc_filter.js`.
Results are NOT forward-tested and must not be auto-applied (see
`project memory: Confidence is not Edge`).

Run
---
    python tools/optimize_hc_thresholds.py              # 100 trials (default)
    python tools/optimize_hc_thresholds.py --trials 30  # quick sanity run
    python tools/optimize_hc_thresholds.py --trials 100 --out /tmp/hc_best.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import optuna  # noqa: E402

# We import the module, not the symbols, so we can monkey-patch the function.
from tools import dashboard_hc_rules as hc  # noqa: E402

DATASET_PATH = REPO / "audit_trail" / "data" / "universal_resolved_picks.json"

# Parameters we hold fixed (use defaults loaded from config + embedded defaults),
# only swapping the ones listed in SEARCH_SPACE per-trial.
SEARCHABLE_KEYS = {
    "scoreFloorCrypto",
    "scoreFloorEquity",
    "scoreFloorForex",
    "forwardWRMinPctCrypto",
    "forwardWRMinPctEquity",
    "forwardWRMinPctForex",
    "forexRelaxedWRMinPct",
    "confidenceMax",
    "independentGroupsMin",
    "trustScoreMinCrypto",
    "trustScoreMinOther",
}


def _infer_asset_class(symbol: str) -> str:
    s = str(symbol or "").upper()
    if s.endswith("USDT") or s.endswith("USDC") or s.endswith("BUSD") or s.endswith("USD"):
        return "CRYPTO"
    if "/" in s and len(s.replace("/", "")) <= 7:
        return "FOREX"
    return "EQUITY"


def _infer_source_systems(pick: dict) -> list[str]:
    """Produce a best-effort `source_systems` list so Gate 8 (independent consensus)
    can actually evaluate. Real data only has `source_system` (singular, one per
    pick) — so we fall back to that and optionally fold in `strategy` if it looks
    like another source name. This biases toward FEWER groups, which is
    conservative (more picks get filtered, lower n_retained)."""
    srcs: list[str] = []
    ss = pick.get("source_system")
    if ss:
        srcs.append(str(ss))
    strat = str(pick.get("strategy") or "")
    # If strategy looks like a known source-system name, include it; otherwise
    # skip it (avoids leaking non-sources into the group count).
    known_src_fragments = (
        "ml_crypto", "alpha_engine", "mercury", "dna_winner", "luxalgo", "rapid_fire",
        "regime_terminal", "battleground", "quan_engine", "fear_greed_contrarian",
        "copy_trader", "ai_challenge", "claude_gainer", "chatgpt", "kimi",
        "pead_earnings", "quality_minus_junk", "quality_value", "earnings_drift",
        "pm_whale", "pm_kalshi", "pm_momentum", "prediction_market",
    )
    if any(frag in strat.lower() for frag in known_src_fragments):
        srcs.append(strat)
    return srcs


def load_enriched_picks() -> list[dict[str, Any]]:
    raw = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise RuntimeError(f"Unexpected dataset shape at {DATASET_PATH}")
    enriched: list[dict[str, Any]] = []
    for p in raw:
        if not isinstance(p, dict):
            continue
        if p.get("status") != "CLOSED":
            continue
        if not isinstance(p.get("pnl_pct"), (int, float)):
            continue
        sym = str(p.get("symbol") or "")
        ac = _infer_asset_class(sym)
        ep = dict(p)
        # ---- Asset class -------------------------------------------------
        ep.setdefault("asset_class", ac)
        # ---- Score  ------------------------------------------------------
        # Prefer any stored score; otherwise use a neutral 55 so per-class
        # score floors (35..60 search range) exercise the gate.
        if ep.get("score") is None:
            ep["score"] = ep.get("elite_score") or ep.get("ml_composite_score") or 55
        # ---- Trust score/tier --------------------------------------------
        if ep.get("trust_score") is None:
            ep["trust_score"] = 6  # above both default floors; sweep will move the floor
        if not ep.get("trust_tier"):
            ep["trust_tier"] = "CANDIDATE"  # NOT on blacklist
        # ---- Forward stats ------------------------------------------------
        if ep.get("strat_fwd_trades") is None:
            ep["strat_fwd_trades"] = ep.get("forward_trades") or 30
        if ep.get("strat_fwd_wr") is None:
            fw = ep.get("forward_wr")
            if fw is None:
                # Use realized WR for this source_system as a proxy floor; if we
                # don't have it yet, default to 0.50 (neutral — right on the
                # boundary so the sweep has real signal to cut with).
                ep["strat_fwd_wr"] = 0.50
            else:
                ep["strat_fwd_wr"] = fw
        # ---- Confidence ---------------------------------------------------
        if ep.get("confidence") is None:
            ep["confidence"] = 0.70  # mid-range, below confidenceMax default 0.90
        # ---- Regime -------------------------------------------------------
        if not ep.get("regime"):
            ep["regime"] = "neutral"  # not in bear/bull lists -> gates 6a/6b skipped
        # ---- Walk-forward verdict ----------------------------------------
        if not ep.get("wf_verdict"):
            ep["wf_verdict"] = "PASSING"
        # ---- Source systems list -----------------------------------------
        if not ep.get("source_systems"):
            ep["source_systems"] = _infer_source_systems(ep)
        enriched.append(ep)
    return enriched


def compute_metrics(retained: list[dict]) -> dict[str, float]:
    n = len(retained)
    if n == 0:
        return {"n": 0, "wr": 0.0, "pf": 0.0, "total_pnl": 0.0, "avg_pnl": 0.0}
    pnls = [float(p.get("pnl_pct") or 0.0) for p in retained]
    wins = [x for x in pnls if x > 0]
    losses = [x for x in pnls if x < 0]
    gross_profit = sum(wins)
    gross_loss = -sum(losses)
    if gross_loss <= 0:
        pf = 99.0 if gross_profit > 0 else 0.0
    else:
        pf = gross_profit / gross_loss
    return {
        "n": n,
        "wr": len(wins) / n,
        "pf": pf,
        "total_pnl": sum(pnls),
        "avg_pnl": sum(pnls) / n,
    }


def evaluate_params(params: dict[str, Any], picks: list[dict]) -> dict[str, float]:
    # Build a fresh merged params dict (baseline cache-loaded first, then override).
    hc.reset_params_cache()
    base = hc.get_hc_gate_params()
    merged = dict(base)
    for k, v in params.items():
        merged[k] = v
    # Monkey-patch: from now on get_hc_gate_params() returns our merged dict.
    original_getter = hc.get_hc_gate_params
    try:
        hc._PARAMS_CACHE = merged  # short-circuit the cache
        hc.get_hc_gate_params = lambda _m=merged: _m  # type: ignore[assignment]
        retained = hc.filter_high_conviction_ordered(picks)
    finally:
        hc.get_hc_gate_params = original_getter  # type: ignore[assignment]
        hc.reset_params_cache()
    return compute_metrics(retained)


def make_objective(picks: list[dict], min_retained: int = 100):
    def objective(trial: optuna.trial.Trial) -> float:
        params = {
            "scoreFloorCrypto":      trial.suggest_int("scoreFloorCrypto", 35, 65),
            "scoreFloorEquity":      trial.suggest_int("scoreFloorEquity", 35, 65),
            "scoreFloorForex":       trial.suggest_int("scoreFloorForex", 30, 60),
            "forwardWRMinPctCrypto": trial.suggest_int("forwardWRMinPctCrypto", 30, 65),
            "forwardWRMinPctEquity": trial.suggest_int("forwardWRMinPctEquity", 40, 70),
            "forwardWRMinPctForex":  trial.suggest_int("forwardWRMinPctForex", 40, 70),
            "forexRelaxedWRMinPct":  trial.suggest_int("forexRelaxedWRMinPct", 40, 60),
            "confidenceMax":         trial.suggest_float("confidenceMax", 0.70, 0.99),
            "independentGroupsMin":  trial.suggest_int("independentGroupsMin", 1, 4),
            "trustScoreMinCrypto":   trial.suggest_int("trustScoreMinCrypto", 2, 8),
            "trustScoreMinOther":    trial.suggest_int("trustScoreMinOther", 3, 9),
        }
        m = evaluate_params(params, picks)
        trial.set_user_attr("n_retained", m["n"])
        trial.set_user_attr("wr", m["wr"])
        trial.set_user_attr("pf", m["pf"])
        trial.set_user_attr("total_pnl", m["total_pnl"])
        trial.set_user_attr("avg_pnl", m["avg_pnl"])
        # Constraint: if retained sample too small, heavy penalty.
        if m["n"] < min_retained:
            # Scale penalty with deficit so Optuna still gets gradient info.
            return -10.0 + (m["n"] / max(min_retained, 1))
        # Objective: PF + small log(n) bonus so we don't collapse to tiny samples.
        # PF is capped at 99 internally. log bonus normalized by log(len(picks)).
        pf = m["pf"]
        n_bonus = math.log(m["n"]) / math.log(max(len(picks), 2))
        return pf + 0.25 * n_bonus
    return objective


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--trials", type=int, default=100)
    ap.add_argument("--min-retained", type=int, default=100)
    ap.add_argument(
        "--out",
        type=str,
        default=str(Path(tempfile.gettempdir()) / "hc_best_params_2026-04-21.json"),
    )
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    picks = load_enriched_picks()
    print(f"[dataset] Loaded {len(picks)} closed picks from {DATASET_PATH}")

    # ----- Baseline: current params (no override) -----
    baseline = evaluate_params({}, picks)
    print(
        f"[baseline-current-params] n={baseline['n']} WR={baseline['wr']:.3f} "
        f"PF={baseline['pf']:.3f} total_pnl={baseline['total_pnl']:.2f} "
        f"avg_pnl={baseline['avg_pnl']:.3f}"
    )
    # Structural baseline: dataset stores only `source_system` (singular), so
    # Gate 8 with indGrps=3 trivially rejects 100% of picks here. A fair
    # apples-to-apples baseline loosens JUST indGrps to 1 so the *other* gates
    # can be evaluated on this dataset.
    baseline_ig1 = evaluate_params({"independentGroupsMin": 1}, picks)
    print(
        f"[baseline-indGrps=1]       n={baseline_ig1['n']} WR={baseline_ig1['wr']:.3f} "
        f"PF={baseline_ig1['pf']:.3f} total_pnl={baseline_ig1['total_pnl']:.2f} "
        f"avg_pnl={baseline_ig1['avg_pnl']:.3f}"
    )

    # ----- Study -----
    sampler = optuna.samplers.TPESampler(seed=args.seed)
    study = optuna.create_study(direction="maximize", sampler=sampler)
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    study.optimize(make_objective(picks, args.min_retained), n_trials=args.trials)

    # ----- Top-5 report -----
    finished = [t for t in study.trials if t.state == optuna.trial.TrialState.COMPLETE]
    finished.sort(key=lambda t: t.value or -1e9, reverse=True)
    print("\n===== Top 5 trials (sorted by objective) =====")
    header = (
        "rank  obj      n     WR     PF     total_pnl  avg_pnl  "
        "scoreFlCR scoreFlEQ scoreFlFX  fwdWRcr fwdWReq fwdWRfx fxRlx  "
        "confMx  indGrps  trustCR trustOT"
    )
    print(header)
    for i, t in enumerate(finished[:5]):
        p = t.params
        a = t.user_attrs
        print(
            f"{i+1:<4}  {t.value:<7.3f} {a['n_retained']:<5} "
            f"{a['wr']:.3f} {a['pf']:.3f}  {a['total_pnl']:<9.2f} {a['avg_pnl']:<7.3f}  "
            f"{p['scoreFloorCrypto']:<9} {p['scoreFloorEquity']:<9} "
            f"{p['scoreFloorForex']:<9} "
            f"{p['forwardWRMinPctCrypto']:<7} {p['forwardWRMinPctEquity']:<7} "
            f"{p['forwardWRMinPctForex']:<7} {p['forexRelaxedWRMinPct']:<5}  "
            f"{p['confidenceMax']:<6.3f}  {p['independentGroupsMin']:<7}  "
            f"{p['trustScoreMinCrypto']:<7} {p['trustScoreMinOther']:<7}"
        )

    # ----- Write best to JSON -----
    best = finished[0] if finished else None
    payload = {
        "generated_at_utc": "2026-04-21",
        "dataset": str(DATASET_PATH),
        "n_picks_enriched": len(picks),
        "n_trials": args.trials,
        "min_retained_constraint": args.min_retained,
        "objective": "PF + 0.25 * log(n)/log(total_n)",
        "baseline_current_params": baseline,
        "baseline_indGrps_1_reference": baseline_ig1,
        "best_value": best.value if best else None,
        "best_params": best.params if best else None,
        "best_metrics": (best.user_attrs if best else None),
        "top5": [
            {"rank": i + 1, "value": t.value, "params": t.params, "metrics": t.user_attrs}
            for i, t in enumerate(finished[:5])
        ],
        "warning": "DO NOT auto-apply. Past-only fit; not forward-tested.",
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    # Validate JSON
    json.loads(out_path.read_text(encoding="utf-8"))
    print(f"\n[wrote] {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
