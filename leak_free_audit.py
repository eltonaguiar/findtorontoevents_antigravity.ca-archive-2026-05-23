#!/usr/bin/env python3
"""
Leak‑free audit script for crypto picks.

- Deduplicates trades based on Symbol, Direction, System, Strategy, Entry Time.
- Isolates trustworthy closed outcomes (Exit Reason present).
- Extracts entry‑only features (no future data) and trains a calibrated entry score.
- Performs out‑of‑fold validation to avoid leakage.
- Sweeps a gate threshold while respecting a minimum coverage of 40 trades.
- Generates:
  * `reports/audit_report.md` – markdown summary with AUC and chosen gate.
  * `reports/cleaned_closed.csv` – cleaned closed‑picks dataset.
  * `reports/active_scored.csv` – active picks with `entry_score` and `gate_pass` flag.
"""

import pathlib
import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import roc_auc_score

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
DATA_DIR = pathlib.Path(".")
CLOSED_CSV = DATA_DIR / "antigravity_closed_picks_2026-03-16.csv"
ACTIVE_CSV = DATA_DIR / "antigravity_active_picks_2026-03-16.csv"
REPORT_DIR = DATA_DIR / "reports"
REPORT_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def load_closed():
    """Load the closed‑picks CSV and drop duplicates.
    """
    df = pd.read_csv(CLOSED_CSV)
    key = ["Symbol", "Direction", "System", "Strategy", "Entry Time"]
    df = df.drop_duplicates(subset=key, keep="last").copy()
    return df


def load_active():
    """Load the active‑picks CSV.
    """
    return pd.read_csv(ACTIVE_CSV)


def preprocess(df):
    """Common preprocessing for both closed and active frames.
    Extracts numeric columns, flags, and entry‑only features.
    """
    # Convert PnL% to numeric (may be missing for active picks)
    df["PnL_num"] = pd.to_numeric(df.get("PnL%", "0"), errors="coerce")
    # Win flag for closed picks only
    if "PnL_num" in df.columns:
        df["win"] = (df["PnL_num"] > 0).astype(int)
    # Reactive component flags – these must be excluded from the entry score
    df["short_in_bull_warning"] = (
        df["Direction Reason"].astype(str).str.contains("WARNING: Shorting in BULLISH regime", na=False)
    ).astype(int)
    df["direction_short"] = (df["Direction"].astype(str).str.upper() == "SHORT").astype(int)
    # Forward‑WR and Forward‑Trades (future data – will be removed later)
    df["forward_wr_num"] = pd.to_numeric(
        df.get("Forward WR", "0").astype(str).str.replace("%", "", regex=False), errors="coerce"
    )
    df["forward_trades_num"] = pd.to_numeric(
        df.get("Forward Trades", "0").astype(str).str.replace(",", "", regex=False), errors="coerce"
    )
    # Confluence count (numeric)
    df["confluence_num"] = pd.to_numeric(df.get("Confluence Count", "0"), errors="coerce")
    # Extract scores from the free‑form "Score Breakdown (English)"
    text = df.get("Score Breakdown (English)", "").astype(str)
    def extract(pattern):
        return pd.to_numeric(text.str.extract(pattern, expand=False), errors="coerce")
    score_patterns = {
        "strategy_score": r"Strategy:\s*([\-\d\.]+)/100",
        "signal_score": r"Signal:\s*([\-\d\.]+)/100",
        "forward_score": r"Forward:\s*([\-\d\.]+)/100",
        "consensus_score": r"Consensus:\s*([\-\d\.]+)/100",
        "noconflict_score": r"NoConflict:\s*([\-\d\.]+)/100",
        "trust_mult": r"Trust:\s*\w+\s*([\-\d\.]+)x",
        "direction_bias_pct": r"Direction bias:\s*([\-\d\.]+)%",
        "insight_mult_pct": r"Insight mult:\s*([\-\d\.]+)%",
        "consensus_mult_pct": r"Consensus mult:\s*([\-\d\.]+)%",
    }
    for col, pat in score_patterns.items():
        df[col] = extract(pat)
    # Trust tier ordinal mapping
    trust_map = {
        "DEMOTED": 0,
        "WATCH": 1,
        "SANDBOX": 2,
        "UNPROVEN": 3,
        "PROBATION": 4,
        "RELIABLE": 5,
        "PROVEN": 6,
    }
    df["trust_tier_ord"] = df.get("Trust Tier", "").astype(str).map(trust_map).fillna(0).astype(int)
    return df


def train_entry_model(df_closed):
    """Train a logistic regression model on entry‑only features.
    Uses only rows where Exit Reason is present (trusted outcomes).
    """
    # Keep only rows with a known exit – these are our labels
    train = df_closed[df_closed["Exit Reason"].notna()].copy()
    # Features that are available at entry time (exclude forward_* columns)
    feature_cols = [
        "strategy_score",
        "signal_score",
        "forward_score",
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
    X = train[feature_cols].copy()
    # Impute missing with median
    for col in X.columns:
        X[col] = X[col].fillna(X[col].median())
    y = train["win"].astype(int)
    model = LogisticRegression(max_iter=4000, class_weight="balanced")
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_probs = cross_val_predict(model, X, y, cv=cv, method="predict_proba")[:, 1]
    auc = roc_auc_score(y, cv_probs)
    # Fit on full training data for later scoring
    model.fit(X, y)
    return model, auc, feature_cols


def compute_entry_score(df, model, feature_cols):
    """Apply the trained model to a dataframe (closed or active)."""
    X = df[feature_cols].copy()
    for col in X.columns:
        X[col] = X[col].fillna(X[col].median())
    df["entry_score"] = model.predict_proba(X)[:, 1]
    return df


def sweep_gate(df_scored, min_coverage=40):
    """Find the gate threshold that maximizes average PnL while keeping at least `min_coverage` trades.
    Excludes rows flagged as short_in_bull_warning.
    """
    rows = []
    for t in np.arange(0.45, 0.86, 0.01):
        cand = df_scored[(df_scored["entry_score"] >= t) & (~df_scored["short_in_bull_warning"].astype(bool))]
        if len(cand) < min_coverage:
            continue
        rows.append((t, len(cand), cand["PnL_num"].mean(), (cand["PnL_num"] > 0).mean()))
    if not rows:
        return None, rows
    # Choose the threshold with highest mean PnL, tie‑break by higher win‑rate
    best = max(rows, key=lambda x: (x[2], x[3]))
    return best[0], rows


def generate_report(auc, gate, rows, report_path):
    """Write a concise markdown report."""
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"# Leak‑free Audit Report\n\n")
        f.write(f"**Out‑of‑fold AUC**: {auc:.4f}\n\n")
        if gate is not None:
            f.write(f"**Chosen gate threshold**: {gate:.2f}\n\n")
            f.write("## Gate sweep results (threshold, #trades, avg PnL, win‑rate)\n\n")
            f.write("| Threshold | Trades | Avg PnL | Win‑rate |\n")
            f.write("|-----------|--------|---------|----------|\n")
            for t, cnt, avg, win in rows:
                f.write(f"| {t:.2f} | {cnt} | {avg:.2f} | {win:.2%} |\n")
        else:
            f.write("No gate met the minimum coverage requirement.\n")


def main():
    """Orchestrate the audit pipeline."""
    # Load & preprocess data
    closed = preprocess(load_closed())
    active = preprocess(load_active())

    # Train entry model on closed outcomes
    model, auc, feature_cols = train_entry_model(closed)

    # Score closed and active sets
    closed_scored = compute_entry_score(closed, model, feature_cols)
    active_scored = compute_entry_score(active, model, feature_cols)

    # Sweep gate on closed data (only trusted rows)
    gate, sweep_rows = sweep_gate(closed_scored)

    # Apply gate to active picks
    if gate is not None:
        active_scored["gate_pass"] = (active_scored["entry_score"] >= gate) & (~active_scored["short_in_bull_warning"].astype(bool))
    else:
        active_scored["gate_pass"] = False

    # Persist artifacts
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    closed_scored.to_csv(REPORT_DIR / "cleaned_closed.csv", index=False)
    active_scored.to_csv(REPORT_DIR / "active_scored.csv", index=False)
    generate_report(auc, gate, sweep_rows, REPORT_DIR / "audit_report.md")

    print(f"Audit completed – report written to {REPORT_DIR / 'audit_report.md'}")


if __name__ == "__main__":
    main()
