#!/usr/bin/env python3
"""End-to-end composition demo for the 11 next-phase integration modules.

Runs synthetic OHLCV through every integrator in a realistic ML / backtest
pipeline. Each section is isolated: one failure does not abort the script.

Usage:
    py tools/demo_next_phase_integrations.py
"""
from __future__ import annotations

import logging
import os
import sys
import time
import warnings

import numpy as np
import pandas as pd

# Repo root on sys.path so `alpha_engine.*` imports work when invoked directly.
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(_HERE)
if _REPO not in sys.path:
    sys.path.insert(0, _REPO)

logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
warnings.filterwarnings("ignore")

from alpha_engine.tsfresh_integration import get_tsfresh_integrator
from alpha_engine.interpret_integration import get_interpret_integrator
from alpha_engine.skforecast_integration import get_skforecast_integrator
from alpha_engine.flaml_integration import get_flaml_integrator
from alpha_engine.pyod_integration import get_pyod_integrator
from alpha_engine.bt_integration import get_bt_integrator
from alpha_engine.skfolio_integration import get_skfolio_integrator
from alpha_engine.feature_engine_integration import get_feature_engine_integrator
from alpha_engine.imbalanced_learn_integration import get_imbalanced_learn_integrator
from alpha_engine.mlfinlab_integration import get_mlfinlab_integrator
from alpha_engine import purged_cv_core

RNG = np.random.default_rng(seed=42)
SUMMARY: list[tuple[str, str, str]] = []


def _synthetic_ohlcv(symbols: list[str], n_bars: int) -> pd.DataFrame:
    """Generate GBM-ish hourly OHLCV for multiple symbols in long format."""
    start = pd.Timestamp("2026-01-01", tz="UTC")
    frames = []
    for sym in symbols:
        rets = RNG.normal(loc=0.0002, scale=0.01, size=n_bars)
        close = 100.0 * np.exp(np.cumsum(rets))
        high = close * (1.0 + np.abs(RNG.normal(scale=0.003, size=n_bars)))
        low = close * (1.0 - np.abs(RNG.normal(scale=0.003, size=n_bars)))
        open_ = np.concatenate([[close[0]], close[:-1]])
        vol = RNG.lognormal(mean=10.0, sigma=0.3, size=n_bars)
        ts = pd.date_range(start, periods=n_bars, freq="h", tz="UTC")
        frames.append(pd.DataFrame({
            "symbol": sym, "timestamp": ts, "open": open_, "high": high,
            "low": low, "close": close, "volume": vol,
        }))
    return pd.concat(frames, ignore_index=True)


def _quick_features(ohlcv: pd.DataFrame) -> pd.DataFrame:
    """Compute a small panel of technical features per symbol."""
    out = []
    for sym, g in ohlcv.groupby("symbol", sort=False):
        g = g.sort_values("timestamp").reset_index(drop=True).copy()
        g["log_ret"] = np.log(g["close"]).diff()
        g["roll_vol_20"] = g["log_ret"].rolling(20, min_periods=5).std()
        delta = g["close"].diff()
        up = delta.clip(lower=0).rolling(14, min_periods=5).mean()
        dn = (-delta.clip(upper=0)).rolling(14, min_periods=5).mean()
        rs = up / dn.replace(0, np.nan)
        g["rsi_14"] = 100.0 - 100.0 / (1.0 + rs)
        g["mom_10"] = g["close"].pct_change(10)
        g["hl_range"] = (g["high"] - g["low"]) / g["close"]
        g["vol_z"] = (g["volume"] - g["volume"].rolling(50, min_periods=10).mean()) / (
            g["volume"].rolling(50, min_periods=10).std().replace(0, np.nan)
        )
        g["fwd_ret_1"] = g["close"].pct_change().shift(-1)
        out.append(g)
    return pd.concat(out, ignore_index=True).dropna().reset_index(drop=True)


def _run(name: str, label: str, fn):
    print(f"=== Section {label}: {name} ===")
    try:
        status, metric = fn()
        SUMMARY.append((name, status, metric))
    except Exception as exc:
        print(f"  [skipped] {exc}")
        SUMMARY.append((name, "FAIL", f"{type(exc).__name__}: {exc}"))


def main() -> None:
    t0 = time.time()

    # 1 — synthetic OHLCV.
    symbols = ["AAA", "BBB", "CCC"]
    ohlcv = _synthetic_ohlcv(symbols, n_bars=500)
    print(f"=== Data: {len(symbols)} symbols x 500 bars = {len(ohlcv)} rows ===")

    # 2 — quick features.
    feats = _quick_features(ohlcv)
    print(f"=== Features: {feats.shape[0]} rows x {feats.shape[1]} cols ===")

    # ---------------- Section A: tsfresh ----------------
    def sec_tsfresh():
        integ = get_tsfresh_integrator()
        if not integ.available:
            return "UNAVAILABLE", "tsfresh missing"
        sub = ohlcv[["symbol", "timestamp", "close", "volume"]].copy()
        feat_df = integ.extract_ohlcv_features(sub, profile="minimal")
        if feat_df is None or feat_df.empty:
            return "FAIL", "no features extracted"
        target = pd.Series(
            RNG.integers(0, 2, size=len(feat_df)), index=feat_df.index
        )
        sel = integ.select_relevant(feat_df, target, fdr_level=0.5)
        print(f"  tsfresh raw={feat_df.shape}, selected={sel.shape}")
        return "OK", f"{feat_df.shape[0]}x{feat_df.shape[1]} raw"

    _run("tsfresh", "A", sec_tsfresh)

    # ---------------- Section B: feature_engine ----------------
    def sec_feature_engine():
        integ = get_feature_engine_integrator()
        if not integ.available:
            return "UNAVAILABLE", "feature_engine missing"
        num = feats.select_dtypes(include="number").copy()
        wz, _ = integ.winsorize_outliers(num)
        dc, dropped_corr = integ.drop_correlated_features(wz, threshold=0.95)
        dc2, dropped_const = integ.drop_constant_features(dc)
        print(f"  winsorized={wz.shape}, dropped_corr={dropped_corr}, dropped_const={dropped_const}")
        return "OK", f"{dc2.shape[1]} cols kept"

    _run("feature_engine", "B", sec_feature_engine)

    # Build a shared ML sample (after feature_engine would ideally be used;
    # here we build from the raw feats to keep sections independent).
    feat_cols = ["log_ret", "roll_vol_20", "rsi_14", "mom_10", "hl_range", "vol_z"]
    X_all = feats[feat_cols].to_numpy()
    y_all = (feats["fwd_ret_1"].to_numpy() > 0).astype(int)
    times_all = pd.Series(
        feats["timestamp"].to_numpy(), index=np.arange(len(feats))
    )

    # ---------------- Section C: imbalanced_learn ----------------
    def sec_imb():
        integ = get_imbalanced_learn_integrator()
        dist_before = integ.class_distribution(y_all)
        if not integ.available:
            return "UNAVAILABLE", f"class dist {dist_before['counts']}"
        X_res, y_res = integ.smote_oversample(X_all, y_all)
        dist_after = integ.class_distribution(y_res)
        print(f"  before={dist_before['counts']} ratio={dist_before['ratio']:.2f}")
        print(f"  after ={dist_after['counts']} ratio={dist_after['ratio']:.2f}")
        return "OK", f"{len(y_all)} -> {len(y_res)} rows"

    _run("imbalanced_learn", "C", sec_imb)

    # ---------------- Section D: pyod regime filter ----------------
    def sec_pyod():
        integ = get_pyod_integrator()
        df_idx = feats.reset_index(drop=True)
        mask = integ.regime_filter(df_idx, feat_cols, contamination=0.05)
        n_anom = int(mask.sum()) if hasattr(mask, "sum") else 0
        print(f"  anomalous bars flagged: {n_anom}/{len(df_idx)}")
        # Filter them out for downstream sections.
        keep_idx = df_idx.index[~mask.to_numpy(dtype=bool)] if hasattr(mask, "to_numpy") else df_idx.index
        global _FILTERED
        _FILTERED = df_idx.loc[keep_idx].reset_index(drop=True)
        status = "OK" if integ.available else "UNAVAILABLE"
        return status, f"{n_anom} anomalies removed"

    _FILTERED: pd.DataFrame = feats.copy()
    _run("pyod", "D", sec_pyod)

    # Rebuild ML sample from filtered rows (fallbacks to original if empty).
    if _FILTERED is None or _FILTERED.empty:
        _FILTERED = feats.copy()
    X_f = _FILTERED[feat_cols].to_numpy()
    y_f = (_FILTERED["fwd_ret_1"].to_numpy() > 0).astype(int)
    times_f = pd.Series(_FILTERED["timestamp"].to_numpy(), index=np.arange(len(_FILTERED)))

    # ---------------- Section E: purged_cv_core.PurgedKFold ----------------
    def sec_purged():
        pkf = purged_cv_core.PurgedKFold(n_splits=5, pct_embargo=0.01)
        folds = list(pkf.split(X_f, y_f, times=times_f))
        sizes = [(len(tr), len(te)) for tr, te in folds]
        print(f"  fold train/test sizes: {sizes}")
        return "OK", f"{len(folds)} folds"

    _run("purged_cv_core", "E", sec_purged)

    # ---------------- Section F: mlfinlab overfit guard ----------------
    def sec_mlfinlab():
        integ = get_mlfinlab_integrator()
        if not integ.available:
            return "UNAVAILABLE", "core missing"
        try:
            from sklearn.ensemble import RandomForestClassifier
            model = RandomForestClassifier(n_estimators=30, random_state=42, n_jobs=1)
        except Exception as exc:
            return "FAIL", f"sklearn missing: {exc}"
        res = integ.prevent_overfitting_in_edge_calculation(
            pd.DataFrame(X_f, columns=feat_cols), y_f, times=times_f, model=model
        )
        scores = res.get("cv_scores") or []
        mean = res.get("mean_cv_score")
        print(f"  backend={res.get('backend')} folds={len(scores)} mean_acc={mean:.4f}")
        print(f"  overfit_detected={res.get('overfitting_detected')}")
        return "OK", f"mean_cv={mean:.3f}"

    _run("mlfinlab", "F", sec_mlfinlab)

    # ---------------- Section G: interpret EBM ----------------
    def sec_interpret():
        integ = get_interpret_integrator()
        if not integ.available:
            return "UNAVAILABLE", "interpret missing"
        ebm = integ.fit_ebm_classifier(
            pd.DataFrame(X_f, columns=feat_cols), y_f, interactions=0
        )
        if ebm is None:
            return "FAIL", "EBM fit returned None"
        imp = integ.global_importance(ebm)
        top5 = imp.head(5)
        for _, row in top5.iterrows():
            print(f"  {row['feature']:30s} {row['importance']:.5f}")
        return "OK", f"top={top5.iloc[0]['feature']}"

    _run("interpret", "G", sec_interpret)

    # ---------------- Section H: flaml AutoML ----------------
    def sec_flaml():
        integ = get_flaml_integrator()
        if not integ.available:
            return "UNAVAILABLE", integ.import_error or "flaml missing"
        res = integ.autotune_classifier(
            pd.DataFrame(X_f, columns=feat_cols), y_f,
            time_budget=5, metric="roc_auc", eval_method="cv", n_splits=3, seed=42,
        )
        if "error" in res:
            return "FAIL", res["error"]
        print(f"  best_estimator={res.get('best_estimator')} best_loss={res.get('best_loss'):.4f}")
        return "OK", f"est={res.get('best_estimator')}"

    _run("flaml", "H", sec_flaml)

    # ---------------- Section I: skforecast ----------------
    def sec_skforecast():
        integ = get_skforecast_integrator()
        if not integ.available:
            return "UNAVAILABLE", f"skforecast {integ.version}"
        try:
            from sklearn.linear_model import LinearRegression
        except Exception as exc:
            return "FAIL", f"sklearn missing: {exc}"
        sym = symbols[0]
        series = ohlcv[ohlcv["symbol"] == sym].sort_values("timestamp")
        y_ser = pd.Series(
            series["close"].to_numpy(),
            index=pd.DatetimeIndex(series["timestamp"]).tz_localize(None),
        ).asfreq("h")
        forecaster = integ.build_autoreg(LinearRegression(), lags=6)
        preds = integ.fit_forecast(forecaster, y_ser, steps=12)
        if preds is None:
            return "FAIL", "fit_forecast returned None"
        print(f"  forecast {sym} steps={len(preds)} first={float(preds.iloc[0]):.3f} last={float(preds.iloc[-1]):.3f}")
        return "OK", f"{len(preds)}-step fc"

    _run("skforecast", "I", sec_skforecast)

    # ---------------- Section J: bt ----------------
    def sec_bt():
        integ = get_bt_integrator()
        if not integ.available:
            return "UNAVAILABLE", "bt missing"
        pivot = ohlcv.pivot(index="timestamp", columns="symbol", values="close")
        pivot.index = pd.DatetimeIndex(pivot.index).tz_localize(None)
        pivot = pivot.sort_index().ffill().dropna()
        strat = integ.equal_weight_strategy("EW-Monthly", rebalance="monthly")
        result = integ.run_backtest(strat, pivot)
        if result is None:
            return "FAIL", "run_backtest None"
        stats = integ.extract_stats(result)
        cagr = stats.get("cagr")
        sharpe = stats.get("sharpe")
        tr = stats.get("total_return")
        print(f"  CAGR={cagr} Sharpe={sharpe} TotalRet={tr}")
        return "OK", f"CAGR={cagr:.3f}" if cagr is not None else "ran"

    _run("bt", "J", sec_bt)

    # ---------------- Section K: skfolio HRP ----------------
    def sec_skfolio():
        integ = get_skfolio_integrator()
        if not integ.available:
            return "UNAVAILABLE", "skfolio missing"
        pivot = ohlcv.pivot(index="timestamp", columns="symbol", values="close")
        pivot.index = pd.DatetimeIndex(pivot.index).tz_localize(None)
        pivot = pivot.sort_index().ffill().dropna()
        rets = pivot.pct_change().dropna()
        est = integ.hierarchical_risk_parity(rets)
        if est is None:
            return "FAIL", "HRP returned None"
        weights = getattr(est, "weights_", None)
        if weights is None:
            return "FAIL", "no weights_ attr"
        wmap = dict(zip(rets.columns, np.asarray(weights).ravel()))
        for sym, w in wmap.items():
            print(f"  {sym}: {float(w):.4f}")
        return "OK", "HRP weights set"

    _run("skfolio", "K", sec_skfolio)

    # ---------------- Summary ----------------
    elapsed = time.time() - t0
    print()
    print("=" * 64)
    print(f"{'module':<22s} {'status':<14s} {'rows/metric'}")
    print("-" * 64)
    for name, status, metric in SUMMARY:
        print(f"{name:<22s} {status:<14s} {metric}")
    print("=" * 64)
    print(f"OK  ({elapsed:.2f}s elapsed, {len(SUMMARY)} modules exercised)")


if __name__ == "__main__":
    main()
