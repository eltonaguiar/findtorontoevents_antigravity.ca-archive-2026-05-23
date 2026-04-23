#!/usr/bin/env python3
"""What-if trade analysis for 2026-04-23.

Answers:
  1. If we had traded yesterday's and the last-20 closed picks, which asset
     classes would have won?
  2. What's the realized performance under the current HC-button filters per
     AC (CRYPTO/EQUITY/FOREX/COMMODITY/BOND/ETF)?
  3. For BOND (NO_DATA, n=19) and ETF (DEAD, PF 0.28 on n=19): is there ANY
     filter combo that produces positive realized PF? Or is the sample truly
     too broken to trade?
  4. What's the IDEAL per-AC filter if the UI could surface anything — even
     combinations the current HC button can't express?

Data source: `audit_dashboard/data/dashboard_data.json`
  - picks.recent_closed — historical realized outcomes for simulation
  - picks.active — today's live candidates

Current HC filters (from user's screenshot, 2026-04-23):
  - CRYPTO:   FWD WR >= 45% + Score >= 55 + Trust >= 6   (WR 60.3% n=562 +9.7pp)
  - EQUITY:   FWD WR >= 55% + Score >= 50 + Trust >= 5   (WR 68.1% n=72  +29.0pp)
  - FOREX:    FWD WR >= 55% (50% if N<20) + Score >= 40 + Trust >= 2 (WR 65.8% n=73 +17.8pp)
  - COMMODITY:Trust >= 5   (PF 1.28 n=273 — weak, not gated)
  - BOND:     no filter    (n=19, no data)
  - ETF:      no filter    (PF 0.28 n=19 — dead)

Writes `reports/WHAT_IF_TRADE_ANALYSIS_2026_04_23.md` with the full drill-down.
"""
from __future__ import annotations

import itertools
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
DASHBOARD = REPO / "audit_dashboard" / "data" / "dashboard_data.json"
REPORT = REPO / "reports" / "WHAT_IF_TRADE_ANALYSIS_2026_04_23.md"

# Current HC filters per the user's screenshot. Format: (min_fwd_wr, min_score, min_trust)
# Use None to disable a dimension.
CURRENT_HC_FILTERS = {
    "CRYPTO":    {"min_fwd_wr": 0.45, "min_score": 55, "min_trust": 6},
    "EQUITY":    {"min_fwd_wr": 0.55, "min_score": 50, "min_trust": 5},
    "FOREX":     {"min_fwd_wr": 0.55, "min_score": 40, "min_trust": 2, "fwd_wr_relax_below_n": 20, "fwd_wr_relaxed": 0.50},
    "COMMODITY": {"min_trust": 5},
    "BOND":      {},  # no filter
    "ETF":       {},  # no filter
}


def _wr_pf(pnl: pd.Series) -> dict:
    if len(pnl) == 0:
        return {"n": 0, "wr": 0.0, "pf": None, "total_pnl_pct": 0.0, "mean_pnl_pct": 0.0}
    wins = int((pnl > 0).sum())
    losses = int((pnl < 0).sum())
    gp = pnl[pnl > 0].sum()
    gl = -pnl[pnl < 0].sum()
    pf = float(gp / gl) if gl > 0 else (float("inf") if wins > 0 else 0.0)
    return {
        "n": int(len(pnl)),
        "wins": wins,
        "losses": losses,
        "wr": round(float(wins / len(pnl)), 4),
        "pf": round(pf, 4) if np.isfinite(pf) else None,
        "mean_pnl_pct": round(float(pnl.mean()), 4),
        "total_pnl_pct": round(float(pnl.sum()), 4),
    }


def apply_hc_filter(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Return sub-df that passes the HC-button filter for this asset class."""
    sub = df.copy()
    if "min_score" in cfg:
        sub = sub[sub["score"].fillna(0) >= cfg["min_score"]]
    if "min_trust" in cfg:
        sub = sub[sub["trust_score"].fillna(0) >= cfg["min_trust"]]
    if "min_fwd_wr" in cfg:
        # FOREX relaxation: if strat_fwd_trades < relax_n_threshold, use relaxed wr
        if "fwd_wr_relax_below_n" in cfg:
            relax_n = cfg["fwd_wr_relax_below_n"]
            relaxed_wr = cfg["fwd_wr_relaxed"]
            cond_main = (sub["strat_fwd_trades"].fillna(0) >= relax_n) & (sub["strat_fwd_wr"].fillna(0) >= cfg["min_fwd_wr"] * 100)
            cond_relaxed = (sub["strat_fwd_trades"].fillna(0) < relax_n) & (sub["strat_fwd_wr"].fillna(0) >= relaxed_wr * 100)
            sub = sub[cond_main | cond_relaxed]
        else:
            sub = sub[sub["strat_fwd_wr"].fillna(0) >= cfg["min_fwd_wr"] * 100]
    return sub


def load_closed() -> pd.DataFrame:
    raw = json.loads(DASHBOARD.read_text(encoding="utf-8"))
    rows = raw.get("picks", {}).get("recent_closed", [])
    df = pd.DataFrame(rows)
    df["pnl_pct"] = pd.to_numeric(df.get("pnl_pct"), errors="coerce")
    df = df.dropna(subset=["pnl_pct"]).copy()
    df["score"] = pd.to_numeric(df.get("score") if "score" in df.columns else df.get("elite_score"), errors="coerce")
    if "trust_score" not in df.columns:
        df["trust_score"] = pd.to_numeric(df.get("trust_score"), errors="coerce")
    else:
        df["trust_score"] = pd.to_numeric(df["trust_score"], errors="coerce")
    df["strat_fwd_wr"] = pd.to_numeric(df.get("strat_fwd_wr"), errors="coerce")
    df["strat_fwd_trades"] = pd.to_numeric(df.get("strat_fwd_trades"), errors="coerce")
    df["closed_at"] = pd.to_datetime(df.get("closed_at"), errors="coerce", utc=True)
    df["asset_class"] = df.get("asset_class").astype(str).str.upper().replace({
        "ETFS": "ETF", "BONDS": "BOND", "COMMODITIES": "COMMODITY", "STOCKS": "EQUITY", "EQUITIES": "EQUITY",
    })
    return df


def window_slices(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Last-20, last-50, last-100, last-200 + today (last 24h) + yesterday."""
    s = df.sort_values("closed_at", ascending=False)
    now = pd.Timestamp.utcnow().tz_convert("UTC") if s["closed_at"].dt.tz is not None else pd.Timestamp.utcnow()
    today_cutoff = now - pd.Timedelta(hours=24)
    yesterday_cutoff = now - pd.Timedelta(hours=48)
    return {
        "last_20": s.head(20),
        "last_50": s.head(50),
        "last_100": s.head(100),
        "last_200": s.head(200),
        "all_time": s,
        "today_24h": s[s["closed_at"] >= today_cutoff],
        "yesterday_24h": s[(s["closed_at"] < today_cutoff) & (s["closed_at"] >= yesterday_cutoff)],
    }


def per_ac_window_table(df: pd.DataFrame, asset_classes: list[str]) -> pd.DataFrame:
    """Per-AC × window stats (baseline, no filter)."""
    rows = []
    for ac in asset_classes:
        sub = df[df["asset_class"] == ac]
        for win_name, win_df in window_slices(sub).items():
            stats = _wr_pf(win_df["pnl_pct"])
            stats["asset_class"] = ac
            stats["window"] = win_name
            rows.append(stats)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)[["asset_class", "window", "n", "wins", "losses", "wr", "pf", "mean_pnl_pct", "total_pnl_pct"]]


def hc_filter_simulation(df: pd.DataFrame) -> pd.DataFrame:
    """For each AC, apply current HC filter and report realized performance."""
    rows = []
    for ac, cfg in CURRENT_HC_FILTERS.items():
        sub = df[df["asset_class"] == ac]
        n_all = len(sub)
        filtered = apply_hc_filter(sub, cfg) if cfg else sub
        baseline_stats = _wr_pf(sub["pnl_pct"])
        filtered_stats = _wr_pf(filtered["pnl_pct"])
        rows.append({
            "asset_class": ac,
            "filter": str(cfg) or "NO FILTER",
            "n_total": n_all,
            "n_filtered": filtered_stats["n"],
            "reject_rate": round(1 - (filtered_stats["n"] / n_all if n_all else 0), 4),
            "wr_baseline": baseline_stats["wr"],
            "wr_filtered": filtered_stats["wr"],
            "pf_baseline": baseline_stats["pf"],
            "pf_filtered": filtered_stats["pf"],
            "pnl_baseline_pct": baseline_stats["total_pnl_pct"],
            "pnl_filtered_pct": filtered_stats["total_pnl_pct"],
        })
    return pd.DataFrame(rows)


def sweep_filter_combos(df: pd.DataFrame, ac: str, min_n: int = 10) -> pd.DataFrame:
    """Sweep score, trust_score, strat_fwd_wr thresholds for an AC (esp. useful for BOND/ETF).

    Returns top combos by realized PF that pass n >= min_n."""
    sub = df[df["asset_class"] == ac].copy()
    if len(sub) < min_n:
        return pd.DataFrame()

    score_grid = [None, 30, 40, 50, 55, 60, 70]
    trust_grid = [None, 2, 3, 4, 5, 6]
    fwr_grid = [None, 30, 40, 45, 50, 55, 60]  # percent, matches strat_fwd_wr column

    results = []
    for s_min, t_min, f_min in itertools.product(score_grid, trust_grid, fwr_grid):
        sub2 = sub.copy()
        if s_min is not None:
            sub2 = sub2[sub2["score"].fillna(0) >= s_min]
        if t_min is not None:
            sub2 = sub2[sub2["trust_score"].fillna(0) >= t_min]
        if f_min is not None:
            sub2 = sub2[sub2["strat_fwd_wr"].fillna(0) >= f_min]
        if len(sub2) < min_n:
            continue
        stats = _wr_pf(sub2["pnl_pct"])
        stats["score_ge"] = s_min
        stats["trust_ge"] = t_min
        stats["strat_fwd_wr_ge"] = f_min
        results.append(stats)
    if not results:
        return pd.DataFrame()
    out = pd.DataFrame(results).sort_values(["pf", "wr", "n"], ascending=[False, False, False])
    return out


def symbol_filter_sweep(df: pd.DataFrame, ac: str, min_n: int = 5) -> pd.DataFrame:
    """For low-sample ACs (BOND, ETF), find per-symbol edge."""
    sub = df[df["asset_class"] == ac]
    rows = []
    for sym, group in sub.groupby("symbol"):
        if len(group) < min_n:
            continue
        stats = _wr_pf(group["pnl_pct"])
        stats["symbol"] = sym
        rows.append(stats)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values("pf", ascending=False)


def strategy_filter_sweep(df: pd.DataFrame, ac: str, min_n: int = 5) -> pd.DataFrame:
    sub = df[df["asset_class"] == ac]
    rows = []
    for strat, group in sub.groupby("strategy"):
        if len(group) < min_n:
            continue
        stats = _wr_pf(group["pnl_pct"])
        stats["strategy"] = strat
        rows.append(stats)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values("pf", ascending=False)


def write_markdown(sections: dict[str, Any]) -> None:
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# What-if trade analysis — 2026-04-23\n"]
    lines.append("**Ask:** If we had traded today's + yesterday's + recent closed picks under the current HC-button filter, which asset classes would have won? And what's the IDEAL filter — especially for BOND (NO DATA) and ETF (DEAD)?\n")
    lines.append(f"**Source:** `audit_dashboard/data/dashboard_data.json` (`picks.recent_closed` for realized outcomes).\n")
    lines.append("**Current HC filters (from `hc_filter.js` via user's 2026-04-23 screenshot):**")
    for ac, cfg in CURRENT_HC_FILTERS.items():
        lines.append(f"  - **{ac}**: `{cfg}`" if cfg else f"  - **{ac}**: (no filter)")
    lines.append("")

    for title, body in sections.items():
        lines.append(f"\n## {title}\n")
        if isinstance(body, pd.DataFrame):
            if body.empty:
                lines.append("_empty_\n"); continue
            try: lines.append(body.to_markdown(index=False))
            except ImportError: lines.append("```\n" + body.to_string(index=False) + "\n```")
            lines.append("")
        elif isinstance(body, dict):
            lines.append("```json\n" + json.dumps(body, indent=2, default=str) + "\n```")
        else:
            lines.append(str(body) + "\n")
    REPORT.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    df = load_closed()
    print(f"Loaded {len(df):,} closed picks")

    asset_classes = ["CRYPTO", "EQUITY", "FOREX", "COMMODITY", "BOND", "ETF"]
    print(f"\nPer-AC window baselines (no filter):")
    win_tbl = per_ac_window_table(df, asset_classes)
    print(win_tbl.to_string(index=False))

    print(f"\nCurrent HC filter simulation:")
    hc_sim = hc_filter_simulation(df)
    print(hc_sim.to_string(index=False))

    sections: dict[str, Any] = {
        "Baseline: per-AC × window (no filter)": win_tbl,
        "Current HC filter simulation (baseline vs filtered realized PF/WR)": hc_sim,
    }

    print("\nFilter-combo sweep for BOND and ETF (the unvalidated classes):")
    for ac in ("BOND", "ETF", "COMMODITY"):
        print(f"\n--- {ac} sweep ---")
        sweep = sweep_filter_combos(df, ac, min_n=5)
        print(sweep.head(10).to_string(index=False) if not sweep.empty else "  (no combos pass min_n=5)")
        sections[f"{ac} — filter-combo sweep (min_n=5, sorted by PF)"] = sweep.head(15)
        print(f"\n--- {ac} per-symbol ---")
        sym = symbol_filter_sweep(df, ac, min_n=3)
        print(sym.head(10).to_string(index=False) if not sym.empty else "  (no symbols with n>=3)")
        sections[f"{ac} — per-symbol edge (min_n=3)"] = sym.head(15)
        print(f"\n--- {ac} per-strategy ---")
        strat = strategy_filter_sweep(df, ac, min_n=3)
        print(strat.head(10).to_string(index=False) if not strat.empty else "  (no strategies with n>=3)")
        sections[f"{ac} — per-strategy edge (min_n=3)"] = strat.head(15)

    # For comparison — sweep also the validated classes to show the "IDEAL" ceiling
    print("\n\nSweep on VALIDATED classes to surface ceiling edge:")
    for ac in ("CRYPTO", "EQUITY", "FOREX"):
        sweep = sweep_filter_combos(df, ac, min_n=30)
        top_row = sweep.iloc[0].to_dict() if not sweep.empty else None
        print(f"  {ac} best combo (min_n=30): {top_row}")
        sections[f"{ac} — top-10 filter combos (min_n=30, IDEAL ceiling)"] = sweep.head(10)

    write_markdown(sections)
    print(f"\nReport -> {REPORT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
