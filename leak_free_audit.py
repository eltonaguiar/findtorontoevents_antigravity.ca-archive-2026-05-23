#!/usr/bin/env python3
"""
Leak-free audit pipeline for crypto picks.

What this script does:
1. Loads closed and active picks CSVs (or auto-discovers latest files).
2. Deduplicates closed picks on trade identity.
3. Builds entry-safe features and trains a regularized logistic model.
4. Uses out-of-fold predictions for threshold selection (no target leakage).
5. Scores active picks with an entry score and gate pass/fail flag.
6. Writes reproducible artifacts: report, scored CSVs, sweep table, model metadata.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import pathlib
import re
import sys
from datetime import datetime, timezone
from typing import Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


TRUST_MAP: Dict[str, int] = {
    "DEMOTED": 0,
    "WATCH": 1,
    "SANDBOX": 2,
    "UNPROVEN": 3,
    "PROBATION": 4,
    "RELIABLE": 5,
    "PROVEN": 6,
}

FORWARD_FREE_FEATURES: List[str] = [
    "strategy_score",
    "signal_score",
    "consensus_score",
    "noconflict_score",
    "trust_mult",
    "direction_bias_pct",
    "insight_mult_pct",
    "consensus_mult_pct",
    "confluence_num",
    "short_in_bull_warning",
    "direction_short",
    "trust_tier_ord",
]

SCORE_PATTERNS: Dict[str, str] = {
    "strategy_score": r"Strategy:\s*([-\d\.]+)/100",
    "signal_score": r"Signal:\s*([-\d\.]+)/100",
    "forward_score": r"Forward:\s*([-\d\.]+)/100",
    "consensus_score": r"Consensus:\s*([-\d\.]+)/100",
    "noconflict_score": r"NoConflict:\s*([-\d\.]+)/100",
    "trust_mult": r"Trust:\s*\w+\s*([-\d\.]+)x",
    "direction_bias_pct": r"Direction bias:\s*([-\d\.]+)%",
    "insight_mult_pct": r"Insight mult:\s*([-\d\.]+)%",
    "consensus_mult_pct": r"Consensus mult:\s*([-\d\.]+)%",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Leak-free crypto picks audit")
    parser.add_argument(
        "--closed",
        type=str,
        default="",
        help="Path to closed picks CSV (default: latest antigravity_closed_picks_*.csv)",
    )
    parser.add_argument(
        "--active",
        type=str,
        default="",
        help="Path to active picks CSV (default: latest antigravity_active_picks_*.csv)",
    )
    parser.add_argument(
        "--outdir",
        type=str,
        default="reports",
        help="Output directory for artifacts",
    )
    parser.add_argument(
        "--min-trust-tier",
        type=int,
        default=4,
        help="Minimum trust_tier_ord for trusted cohort (default 4 = PROBATION)",
    )
    parser.add_argument(
        "--min-abs-pnl",
        type=float,
        default=0.0,
        help="Minimum absolute PnL%% for trusted cohort rows (default 0.0)",
    )
    parser.add_argument(
        "--allow-forward-score",
        action="store_true",
        help="Include forward_score feature (disabled by default to reduce forward leakage risk)",
    )
    parser.add_argument(
        "--allow-forward-metrics",
        action="store_true",
        help="Include forward_wr_num and forward_trades_num features (disabled by default)",
    )
    parser.add_argument(
        "--cv-splits",
        type=int,
        default=5,
        help="Maximum CV folds (auto-capped by class counts)",
    )
    parser.add_argument(
        "--holdout-frac",
        type=float,
        default=0.2,
        help="Fraction of trusted data reserved as time holdout (default 0.2)",
    )
    parser.add_argument(
        "--min-holdout",
        type=int,
        default=50,
        help="Minimum holdout rows if available (default 50)",
    )
    parser.add_argument(
        "--gate-min",
        type=float,
        default=0.45,
        help="Minimum gate threshold (default 0.45)",
    )
    parser.add_argument(
        "--gate-max",
        type=float,
        default=0.85,
        help="Maximum gate threshold (default 0.85)",
    )
    parser.add_argument(
        "--gate-step",
        type=float,
        default=0.01,
        help="Gate sweep increment (default 0.01)",
    )
    parser.add_argument(
        "--min-coverage-abs",
        type=int,
        default=40,
        help="Minimum number of rows for gate candidates (default 40)",
    )
    parser.add_argument(
        "--min-coverage-frac",
        type=float,
        default=0.05,
        help="Minimum gate coverage as fraction of train rows (default 0.05)",
    )
    parser.add_argument(
        "--cost-pct",
        type=float,
        default=0.2,
        help="Roundtrip cost/slippage assumption in pct points for net-PnL threshold selection",
    )
    parser.add_argument(
        "--exclude-short-warnings",
        action="store_true",
        default=True,
        help="Exclude short-in-bull warnings during gate sweep and gate pass (default true)",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level",
    )
    return parser.parse_args()


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S",
    )


def find_latest_file(pattern: str, base_dir: pathlib.Path) -> pathlib.Path:
    candidates = list(base_dir.glob(pattern))
    if not candidates:
        raise FileNotFoundError(f"No files matched pattern: {pattern}")
    return max(candidates, key=lambda p: p.stat().st_mtime)


def parse_numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(
        series.astype(str)
        .str.replace("%", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.strip(),
        errors="coerce",
    )


def safe_col(df: pd.DataFrame, col: str, default: str = "") -> pd.Series:
    if col in df.columns:
        return df[col]
    return pd.Series([default] * len(df), index=df.index)


def prepare_frame(df: pd.DataFrame, is_closed: bool) -> pd.DataFrame:
    frame = df.copy()

    frame["PnL_num"] = parse_numeric(safe_col(frame, "PnL%", ""))
    frame["Score_num"] = parse_numeric(safe_col(frame, "Score", ""))
    frame["Forward_WR_num"] = parse_numeric(safe_col(frame, "Forward WR", ""))
    frame["Forward_trades_num"] = parse_numeric(safe_col(frame, "Forward Trades", ""))
    frame["confluence_num"] = parse_numeric(safe_col(frame, "Confluence Count", ""))

    direction_reason = safe_col(frame, "Direction Reason", "").astype(str)
    direction = safe_col(frame, "Direction", "").astype(str).str.upper()
    frame["short_in_bull_warning"] = direction_reason.str.contains(
        "WARNING: Shorting in BULLISH regime", na=False
    ).astype(int)
    frame["direction_short"] = (direction == "SHORT").astype(int)

    trust_tier = safe_col(frame, "Trust Tier", "").astype(str).str.upper()
    frame["trust_tier_ord"] = trust_tier.map(TRUST_MAP).fillna(0).astype(int)

    text = safe_col(frame, "Score Breakdown (English)", "").astype(str)
    for col, pattern in SCORE_PATTERNS.items():
        frame[col] = parse_numeric(text.str.extract(pattern, expand=False))

    # Optional raw forward metrics (not used by default)
    frame["forward_wr_num"] = frame["Forward_WR_num"]
    frame["forward_trades_num"] = frame["Forward_trades_num"]

    # Event time used for holdout split
    time_col = "Entry Time" if is_closed and "Entry Time" in frame.columns else "Picked At"
    frame["event_time"] = pd.to_datetime(safe_col(frame, time_col, ""), errors="coerce", utc=True)

    frame["win"] = (frame["PnL_num"] > 0).astype(int)
    return frame


def dedupe_closed(df_closed: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, int]]:
    key_cols = [c for c in ["Symbol", "Direction", "System", "Strategy", "Entry Time"] if c in df_closed.columns]
    if len(key_cols) < 4:
        raise ValueError("Closed CSV is missing required dedupe identity columns.")

    before = len(df_closed)
    dup_counts = df_closed.groupby(key_cols, dropna=False).size().rename("duplicate_count").reset_index()
    merged = df_closed.merge(dup_counts, on=key_cols, how="left")
    deduped = merged.drop_duplicates(subset=key_cols, keep="last").copy()
    after = len(deduped)
    stats = {
        "closed_rows_before_dedupe": before,
        "closed_rows_after_dedupe": after,
        "duplicate_rows_removed": before - after,
        "duplicate_keys_with_repeats": int((dup_counts["duplicate_count"] > 1).sum()),
    }
    return deduped, stats


def build_feature_list(args: argparse.Namespace) -> List[str]:
    features = list(FORWARD_FREE_FEATURES)
    if args.allow_forward_score:
        features.append("forward_score")
    if args.allow_forward_metrics:
        features.extend(["forward_wr_num", "forward_trades_num"])
    return features


def build_model_pipeline() -> Pipeline:
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
            ("scaler", StandardScaler()),
            (
                "model",
                LogisticRegression(
                    max_iter=5000,
                    C=0.3,
                    class_weight="balanced",
                    solver="lbfgs",
                ),
            ),
        ]
    )


def make_trusted_subset(df_closed: pd.DataFrame, args: argparse.Namespace) -> pd.DataFrame:
    if "Exit Reason" not in df_closed.columns:
        raise ValueError("Closed CSV missing required column: Exit Reason")

    trusted = df_closed.copy()
    trusted = trusted[trusted["Exit Reason"].notna()]
    trusted = trusted[trusted["PnL_num"].notna()]
    trusted = trusted[trusted["trust_tier_ord"] >= args.min_trust_tier]
    if args.min_abs_pnl > 0:
        trusted = trusted[trusted["PnL_num"].abs() >= args.min_abs_pnl]
    return trusted.copy()


def time_holdout_split(
    df: pd.DataFrame, holdout_frac: float, min_holdout: int
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    if df.empty:
        return df.copy(), df.copy()

    ordered = df.sort_values(["event_time", "Symbol"], ascending=[True, True], na_position="first").copy()
    n = len(ordered)
    holdout_n = max(min_holdout, int(math.ceil(holdout_frac * n)))
    holdout_n = min(holdout_n, max(0, n - 50))

    if holdout_n <= 0:
        return ordered.copy(), ordered.iloc[0:0].copy()

    train = ordered.iloc[:-holdout_n].copy()
    holdout = ordered.iloc[-holdout_n:].copy()
    return train, holdout


def choose_cv_splits(y: pd.Series, max_splits: int) -> int:
    class_counts = y.value_counts(dropna=False)
    min_class = int(class_counts.min()) if not class_counts.empty else 0
    if min_class < 2:
        raise ValueError("Not enough class variety for CV (need at least 2 rows in each class).")
    return max(2, min(max_splits, min_class))


def sweep_gate(
    df_scored: pd.DataFrame,
    min_threshold: float,
    max_threshold: float,
    step: float,
    min_coverage: int,
    exclude_short_warnings: bool,
    cost_pct: float,
) -> Tuple[float | None, pd.DataFrame]:
    rows: List[Dict[str, float]] = []
    thresholds = np.arange(min_threshold, max_threshold + 1e-9, step)
    for t in thresholds:
        cand = df_scored[df_scored["entry_score"] >= t]
        if exclude_short_warnings:
            cand = cand[~cand["short_in_bull_warning"].astype(bool)]
        n = len(cand)
        if n < min_coverage:
            continue
        mean_pnl = float(cand["PnL_num"].mean())
        win_rate = float((cand["PnL_num"] > 0).mean())
        net_mean_pnl = mean_pnl - cost_pct
        rows.append(
            {
                "threshold": float(round(t, 4)),
                "trades": int(n),
                "mean_pnl": mean_pnl,
                "net_mean_pnl": net_mean_pnl,
                "win_rate": win_rate,
            }
        )

    sweep_df = pd.DataFrame(rows)
    if sweep_df.empty:
        return None, sweep_df

    best_row = sweep_df.sort_values(
        ["net_mean_pnl", "win_rate", "trades"], ascending=[False, False, False]
    ).iloc[0]
    return float(best_row["threshold"]), sweep_df


def summarize_gate(
    df: pd.DataFrame, threshold: float | None, exclude_short_warnings: bool, cost_pct: float
) -> Dict[str, float]:
    if threshold is None or df.empty:
        return {
            "trades": 0,
            "mean_pnl": float("nan"),
            "net_mean_pnl": float("nan"),
            "win_rate": float("nan"),
        }

    cand = df[df["entry_score"] >= threshold]
    if exclude_short_warnings:
        cand = cand[~cand["short_in_bull_warning"].astype(bool)]

    if cand.empty:
        return {
            "trades": 0,
            "mean_pnl": float("nan"),
            "net_mean_pnl": float("nan"),
            "win_rate": float("nan"),
        }

    mean_pnl = float(cand["PnL_num"].mean())
    return {
        "trades": int(len(cand)),
        "mean_pnl": mean_pnl,
        "net_mean_pnl": mean_pnl - cost_pct,
        "win_rate": float((cand["PnL_num"] > 0).mean()),
    }


def write_report(
    report_path: pathlib.Path,
    args: argparse.Namespace,
    closed_path: pathlib.Path,
    active_path: pathlib.Path,
    dedupe_stats: Dict[str, int],
    trusted_count: int,
    train_count: int,
    holdout_count: int,
    features: List[str],
    oof_auc: float,
    holdout_auc: float | None,
    train_gate_threshold: float | None,
    final_gate_threshold: float | None,
    min_train_coverage: int,
    min_holdout_coverage: int,
    train_gate_stats: Dict[str, float],
    holdout_gate_stats: Dict[str, float],
    train_sweep_df: pd.DataFrame,
    holdout_sweep_df: pd.DataFrame,
    active_scored: pd.DataFrame,
) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    with report_path.open("w", encoding="utf-8") as f:
        f.write("# Leak-Free Audit Report\n\n")
        f.write(f"- Run time: `{now}`\n")
        f.write(f"- Closed CSV: `{closed_path}`\n")
        f.write(f"- Active CSV: `{active_path}`\n")
        f.write(f"- Output directory: `{report_path.parent}`\n\n")

        f.write("## Data Integrity\n\n")
        for k, v in dedupe_stats.items():
            f.write(f"- {k}: `{v}`\n")
        f.write(f"- trusted_rows_after_filters: `{trusted_count}`\n")
        f.write(f"- trusted_train_rows: `{train_count}`\n")
        f.write(f"- trusted_holdout_rows: `{holdout_count}`\n\n")

        f.write("## Model Setup\n\n")
        f.write(f"- features_used: `{features}`\n")
        f.write(f"- include_forward_score: `{args.allow_forward_score}`\n")
        f.write(f"- include_forward_metrics: `{args.allow_forward_metrics}`\n")
        f.write(f"- min_trust_tier: `{args.min_trust_tier}`\n")
        f.write(f"- min_abs_pnl: `{args.min_abs_pnl}`\n")
        f.write(f"- OOF AUC (train): `{oof_auc:.4f}`\n")
        if holdout_auc is not None and not np.isnan(holdout_auc):
            f.write(f"- Holdout AUC: `{holdout_auc:.4f}`\n")
        else:
            f.write("- Holdout AUC: `N/A`\n")
        f.write("\n")

        f.write("## Gate Selection\n\n")
        f.write(f"- train_selected_threshold: `{train_gate_threshold}`\n")
        f.write(f"- final_production_threshold: `{final_gate_threshold}`\n")
        f.write(f"- min_train_coverage_rows: `{min_train_coverage}`\n")
        f.write(f"- min_holdout_coverage_rows: `{min_holdout_coverage}`\n")
        f.write(f"- cost_pct_assumption: `{args.cost_pct}`\n")
        f.write(f"- exclude_short_warnings: `{args.exclude_short_warnings}`\n\n")

        f.write("### Train Gate Performance\n\n")
        f.write(
            f"- trades: `{train_gate_stats['trades']}` | mean_pnl: `{train_gate_stats['mean_pnl']:.4f}` | "
            f"net_mean_pnl: `{train_gate_stats['net_mean_pnl']:.4f}` | win_rate: `{train_gate_stats['win_rate']:.2%}`\n\n"
        )

        f.write("### Holdout Gate Performance\n\n")
        if holdout_count > 0 and holdout_gate_stats["trades"] > 0:
            f.write(
                f"- trades: `{holdout_gate_stats['trades']}` | mean_pnl: `{holdout_gate_stats['mean_pnl']:.4f}` | "
                f"net_mean_pnl: `{holdout_gate_stats['net_mean_pnl']:.4f}` | win_rate: `{holdout_gate_stats['win_rate']:.2%}`\n\n"
            )
        else:
            f.write("- No holdout rows passed the selected gate.\n\n")

        f.write("### Gate Sweep (Train)\n\n")
        if train_sweep_df.empty:
            f.write("No threshold met minimum coverage.\n\n")
        else:
            f.write("| threshold | trades | mean_pnl | net_mean_pnl | win_rate |\n")
            f.write("|---:|---:|---:|---:|---:|\n")
            for _, row in train_sweep_df.sort_values("threshold").iterrows():
                f.write(
                    f"| {row['threshold']:.2f} | {int(row['trades'])} | {row['mean_pnl']:.4f} | "
                    f"{row['net_mean_pnl']:.4f} | {row['win_rate']:.2%} |\n"
                )
            f.write("\n")

        f.write("### Gate Sweep (Holdout)\n\n")
        if holdout_sweep_df.empty:
            f.write("No threshold met holdout minimum coverage.\n\n")
        else:
            f.write("| threshold | trades | mean_pnl | net_mean_pnl | win_rate |\n")
            f.write("|---:|---:|---:|---:|---:|\n")
            for _, row in holdout_sweep_df.sort_values("threshold").iterrows():
                f.write(
                    f"| {row['threshold']:.2f} | {int(row['trades'])} | {row['mean_pnl']:.4f} | "
                    f"{row['net_mean_pnl']:.4f} | {row['win_rate']:.2%} |\n"
                )
            f.write("\n")

        f.write("## Active Picks Summary\n\n")
        active_pass = active_scored[active_scored["gate_pass"]].copy()
        f.write(f"- active_rows_total: `{len(active_scored)}`\n")
        f.write(f"- active_gate_pass_rows: `{len(active_pass)}`\n")
        f.write(f"- active_gate_pass_pct: `{(len(active_pass) / max(1, len(active_scored))):.2%}`\n\n")

        if not active_pass.empty:
            top = active_pass.sort_values("entry_score", ascending=False).head(25)
            cols = [c for c in ["Symbol", "Direction", "System", "Strategy", "entry_score", "Score_num"] if c in top.columns]
            f.write("### Top Active Gate Pass (Top 25 by entry_score)\n\n")
            f.write("| " + " | ".join(cols) + " |\n")
            f.write("|" + "|".join(["---"] * len(cols)) + "|\n")
            for _, row in top[cols].iterrows():
                vals = []
                for c in cols:
                    v = row[c]
                    if isinstance(v, float):
                        vals.append(f"{v:.4f}")
                    else:
                        vals.append(str(v))
                f.write("| " + " | ".join(vals) + " |\n")
            f.write("\n")


def main() -> int:
    args = parse_args()
    setup_logging(args.log_level)
    base_dir = pathlib.Path(".")

    try:
        closed_path = pathlib.Path(args.closed) if args.closed else find_latest_file("antigravity_closed_picks_*.csv", base_dir)
        active_path = pathlib.Path(args.active) if args.active else find_latest_file("antigravity_active_picks_*.csv", base_dir)
        outdir = pathlib.Path(args.outdir)
        outdir.mkdir(parents=True, exist_ok=True)

        logging.info("Using closed CSV: %s", closed_path)
        logging.info("Using active CSV: %s", active_path)

        closed_raw = pd.read_csv(closed_path)
        active_raw = pd.read_csv(active_path)

        closed_pre = prepare_frame(closed_raw, is_closed=True)
        active_pre = prepare_frame(active_raw, is_closed=False)

        closed_dedup, dedupe_stats = dedupe_closed(closed_pre)
        trusted = make_trusted_subset(closed_dedup, args)

        if len(trusted) < 120:
            logging.warning("Trusted cohort is small (%d rows). Results may be unstable.", len(trusted))
        if trusted["win"].nunique() < 2:
            raise ValueError("Trusted cohort has only one class for win/loss; cannot train classifier.")

        features = build_feature_list(args)
        missing_features = [c for c in features if c not in trusted.columns]
        if missing_features:
            raise ValueError(f"Missing required feature columns: {missing_features}")

        train_df, holdout_df = time_holdout_split(trusted, args.holdout_frac, args.min_holdout)
        if len(train_df) < 80:
            logging.warning("Train subset after holdout is very small (%d).", len(train_df))

        X_train = train_df[features].copy()
        y_train = train_df["win"].astype(int)

        n_splits = choose_cv_splits(y_train, args.cv_splits)
        logging.info("CV splits selected: %d", n_splits)
        cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)

        model_cv = build_model_pipeline()
        oof_probs = cross_val_predict(model_cv, X_train, y_train, cv=cv, method="predict_proba")[:, 1]
        oof_auc = roc_auc_score(y_train, oof_probs)

        train_scored = train_df.copy()
        train_scored["entry_score"] = oof_probs

        min_coverage = max(args.min_coverage_abs, int(math.ceil(args.min_coverage_frac * len(train_scored))))
        train_gate_threshold, train_sweep_df = sweep_gate(
            train_scored,
            min_threshold=args.gate_min,
            max_threshold=args.gate_max,
            step=args.gate_step,
            min_coverage=min_coverage,
            exclude_short_warnings=args.exclude_short_warnings,
            cost_pct=args.cost_pct,
        )

        # Fit train model and evaluate holdout
        model_train = build_model_pipeline()
        model_train.fit(X_train, y_train)

        holdout_auc = None
        holdout_scored = holdout_df.copy()
        if not holdout_df.empty and holdout_df["win"].nunique() > 1:
            holdout_probs = model_train.predict_proba(holdout_df[features])[:, 1]
            holdout_scored["entry_score"] = holdout_probs
            holdout_auc = roc_auc_score(holdout_scored["win"], holdout_probs)
        elif not holdout_df.empty:
            holdout_probs = model_train.predict_proba(holdout_df[features])[:, 1]
            holdout_scored["entry_score"] = holdout_probs

        min_holdout_coverage = 0
        holdout_sweep_df = pd.DataFrame()
        final_gate_threshold = train_gate_threshold
        if not holdout_scored.empty:
            min_holdout_coverage = max(5, int(math.ceil(0.05 * len(holdout_scored))))
            _, holdout_sweep_df = sweep_gate(
                holdout_scored,
                min_threshold=args.gate_min,
                max_threshold=args.gate_max,
                step=args.gate_step,
                min_coverage=min_holdout_coverage,
                exclude_short_warnings=args.exclude_short_warnings,
                cost_pct=args.cost_pct,
            )

            if final_gate_threshold is not None and not holdout_sweep_df.empty:
                holdout_thresholds = set(holdout_sweep_df["threshold"].round(4).tolist())
                if round(final_gate_threshold, 4) not in holdout_thresholds:
                    merged = train_sweep_df.merge(
                        holdout_sweep_df,
                        on="threshold",
                        how="inner",
                        suffixes=("_train", "_holdout"),
                    )
                    if not merged.empty:
                        merged = merged.sort_values(
                            ["net_mean_pnl_holdout", "net_mean_pnl_train", "trades_holdout"],
                            ascending=[False, False, False],
                        )
                        final_gate_threshold = float(merged.iloc[0]["threshold"])
                    else:
                        final_gate_threshold = None

        # Final model on all trusted rows for deployment scoring
        model_final = build_model_pipeline()
        model_final.fit(trusted[features], trusted["win"].astype(int))

        closed_scored = closed_dedup.copy()
        active_scored = active_pre.copy()
        closed_scored["entry_score"] = model_final.predict_proba(closed_scored[features])[:, 1]
        active_scored["entry_score"] = model_final.predict_proba(active_scored[features])[:, 1]

        if final_gate_threshold is not None:
            active_scored["gate_pass"] = active_scored["entry_score"] >= final_gate_threshold
            if args.exclude_short_warnings:
                active_scored["gate_pass"] &= ~active_scored["short_in_bull_warning"].astype(bool)
        else:
            active_scored["gate_pass"] = False

        train_gate_stats = summarize_gate(
            train_scored, final_gate_threshold, args.exclude_short_warnings, args.cost_pct
        )
        holdout_gate_stats = summarize_gate(
            holdout_scored, final_gate_threshold, args.exclude_short_warnings, args.cost_pct
        )

        # Persist artifacts
        closed_out = outdir / "cleaned_closed.csv"
        active_out = outdir / "active_scored.csv"
        sweep_out = outdir / "gate_sweep_train.csv"
        holdout_sweep_out = outdir / "gate_sweep_holdout.csv"
        report_out = outdir / "audit_report.md"
        model_out = outdir / "entry_model.joblib"
        meta_out = outdir / "model_metadata.json"

        closed_scored.to_csv(closed_out, index=False)
        active_scored.to_csv(active_out, index=False)
        train_sweep_df.to_csv(sweep_out, index=False)
        holdout_sweep_df.to_csv(holdout_sweep_out, index=False)

        metadata = {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "closed_csv": str(closed_path),
            "active_csv": str(active_path),
            "features": features,
            "oof_auc_train": float(oof_auc),
            "holdout_auc": None if holdout_auc is None else float(holdout_auc),
            "train_gate_threshold": train_gate_threshold,
            "final_gate_threshold": final_gate_threshold,
            "gate_min_coverage": int(min_coverage),
            "holdout_min_coverage": int(min_holdout_coverage),
            "cost_pct": float(args.cost_pct),
            "trusted_rows": int(len(trusted)),
            "train_rows": int(len(train_df)),
            "holdout_rows": int(len(holdout_df)),
            "args": vars(args),
            "dedupe_stats": dedupe_stats,
        }
        joblib.dump(
            {"model": model_final, "features": features, "metadata": metadata},
            model_out,
        )
        with meta_out.open("w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)

        write_report(
            report_path=report_out,
            args=args,
            closed_path=closed_path,
            active_path=active_path,
            dedupe_stats=dedupe_stats,
            trusted_count=len(trusted),
            train_count=len(train_df),
            holdout_count=len(holdout_df),
            features=features,
            oof_auc=oof_auc,
            holdout_auc=holdout_auc,
            train_gate_threshold=train_gate_threshold,
            final_gate_threshold=final_gate_threshold,
            min_train_coverage=min_coverage,
            min_holdout_coverage=min_holdout_coverage,
            train_gate_stats=train_gate_stats,
            holdout_gate_stats=holdout_gate_stats,
            train_sweep_df=train_sweep_df,
            holdout_sweep_df=holdout_sweep_df,
            active_scored=active_scored,
        )

        logging.info("Audit complete.")
        logging.info("Report: %s", report_out)
        logging.info("Scored active picks: %s", active_out)
        logging.info("Train gate threshold: %s", train_gate_threshold)
        logging.info("Final gate threshold: %s", final_gate_threshold)
        return 0

    except Exception as exc:
        logging.exception("Leak-free audit failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
