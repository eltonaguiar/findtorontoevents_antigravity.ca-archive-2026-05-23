"""Model training, validation (DSR/PSR), and persistence.

Models:
  3x XGBoost classifiers (conservative/aggressive/balanced) — day-trade ensemble
  1x LightGBM regressor — top-gainer next-day return predictor

Validation:
  DSR (Deflated Sharpe Ratio) — Bailey & Lopez de Prado 2014
  PSR (Probabilistic Sharpe Ratio) — probability true Sharpe > target
"""
import json
import logging
import numpy as np
import pandas as pd
import xgboost as xgb
import lightgbm as lgb
from scipy import stats
from . import config

logger = logging.getLogger(__name__)


def compute_cost(symbol):
    """Total round-trip cost = fee + 2x slippage."""
    sl = config.SLIPPAGE_MAP.get(symbol, config.DEFAULT_SLIPPAGE)
    return config.ROUND_TRIP_FEE + 2 * sl


# Cursor audit C3 (2026-04-11): DSR was computed on prediction probabilities
# (meaningless). Rewritten per Bailey & Lopez de Prado (2014) to use realized
# strategy returns and apply multiple-testing deflation via the expected
# maximum Sharpe of N independent trials.
def deflated_sharpe_ratio(returns, n_trials=1, annualization_factor=1.0):
    """Deflated Sharpe Ratio probability (Bailey & Lopez de Prado 2014).

    Parameters
    ----------
    returns : array-like
        Realized per-period strategy returns (NOT probabilities).
    n_trials : int
        Number of independent strategies / model configurations tested.
        N=1 means no multiple-testing deflation.
    annualization_factor : float
        Multiplier to annualize the Sharpe (e.g. sqrt(252) for daily).
        Default 1.0 leaves Sharpe in native per-period units.

    Returns
    -------
    float
        Phi(DSR) in [0, 1] — probability that the true Sharpe > 0 after
        adjusting for selection bias across n_trials candidates.
    """
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    n = len(r)
    if n < 3:
        return 0.0
    mu = float(np.mean(r))
    sigma = float(np.std(r, ddof=1))
    if sigma <= 0:
        return 0.0
    sr = (mu / sigma) * float(annualization_factor)

    # Higher moments of the return distribution (not of the Sharpe estimator).
    skew = float(stats.skew(r, bias=False)) if n > 2 else 0.0
    kurt = float(stats.kurtosis(r, fisher=False, bias=False)) if n > 3 else 3.0

    # Expected maximum Sharpe from N i.i.d. standard-normal trials
    # (Bailey & Lopez de Prado 2014, eq. for E[max SR]).
    N = max(1, int(n_trials))
    if N > 1:
        euler_gamma = 0.5772156649015329
        e = np.e
        emax_sr = (
            (1.0 - euler_gamma) * stats.norm.ppf(1.0 - 1.0 / N)
            + euler_gamma * stats.norm.ppf(1.0 - 1.0 / (N * e))
        )
    else:
        emax_sr = 0.0

    # DSR standard error uses the Mertens (2002) variance of the Sharpe
    # estimator under non-normal returns.
    denom_var = (1.0 - skew * sr + ((kurt - 1.0) / 4.0) * sr * sr) / (n - 1)
    if denom_var <= 0:
        return 0.0
    dsr_z = (sr - emax_sr) / np.sqrt(denom_var)
    return float(stats.norm.cdf(dsr_z))


def probabilistic_sharpe_ratio(sharpe_hat, n, target=None):
    """PSR — probability that true Sharpe exceeds the target.

    A PSR of 0.75 means 75% confidence that the model's true Sharpe
    ratio is above the target (default 2.0).
    """
    if target is None:
        target = config.TARGET_SR
    se = np.sqrt((1 + sharpe_hat ** 2 / 2) / max(1, n))
    return float(stats.norm.cdf((sharpe_hat - target) / se))


def train_xgb_ensemble(df, features=None):
    """Train 3 XGBoost classifiers with walk-forward split.

    Returns: (models_dict, features_list, validation_dict)
    """
    if features is None:
        features = config.FEATURES

    # Only use features that exist in the DataFrame
    available = [f for f in features if f in df.columns]

    # Cursor audit C6 (2026-04-11): row-index splits leak across time when
    # multiple symbols are pooled (same symbol at different timestamps could
    # appear in both train and test). Split by a GLOBAL timestamp quantile so
    # the test window is strictly after the train window across ALL symbols,
    # and apply a 30-day embargo (purge) buffer before the cut to avoid
    # look-ahead leakage through overlapping labels/features.
    df_sorted = df.sort_index()  # ts is the DatetimeIndex
    ts = pd.to_datetime(df_sorted.index)
    split_ts = ts[int(0.8 * len(df_sorted))] if len(df_sorted) else None
    embargo = pd.Timedelta(days=30)
    train_mask = ts < (split_ts - embargo)
    test_mask = ts >= split_ts
    X_all = df_sorted[available]
    y_all = df_sorted["label"]
    X_train = X_all[train_mask]
    y_train = y_all[train_mask]
    X_test = X_all[test_mask]
    y_test = y_all[test_mask]
    test_future_ret = (
        df_sorted["future_ret"][test_mask]
        if "future_ret" in df_sorted.columns
        else None
    )

    if len(X_test) < 50:
        logger.warning(f"Test set too small ({len(X_test)} rows), using 70/30 split")
        split_ts = ts[int(0.7 * len(df_sorted))]
        train_mask = ts < (split_ts - embargo)
        test_mask = ts >= split_ts
        X_train = X_all[train_mask]
        y_train = y_all[train_mask]
        X_test = X_all[test_mask]
        y_test = y_all[test_mask]
        test_future_ret = (
            df_sorted["future_ret"][test_mask]
            if "future_ret" in df_sorted.columns
            else None
        )

    # Class weighting to balance bullish/bearish bias in imbalanced markets
    n_pos = int(y_train.sum())
    n_neg = len(y_train) - n_pos
    scale_pos = n_neg / n_pos if n_pos > 0 else 1.0
    logger.info(f"  Class weighting: scale_pos_weight={scale_pos:.3f} "
                f"(pos={n_pos}, neg={n_neg})")

    models = {}
    for name, params in config.XGB_CONFIGS.items():
        model = xgb.XGBClassifier(
            **params,
            scale_pos_weight=scale_pos,
            use_label_encoder=False,
            eval_metric="logloss",
            early_stopping_rounds=config.EARLY_STOPPING_ROUNDS,
            verbosity=0,
        )
        model.fit(
            X_train, y_train,
            eval_set=[(X_test, y_test)],
            verbose=False,
        )
        models[name] = model
        train_acc = model.score(X_train, y_train)
        test_acc = model.score(X_test, y_test)
        overfit = train_acc - test_acc
        logger.info(f"  {name}: train={train_acc:.3f}, test={test_acc:.3f}, "
                     f"overfit_gap={overfit:.3f}, best_iter={model.best_iteration}")

    # Ensemble probability on test set
    probs = np.mean(
        [m.predict_proba(X_test)[:, 1] for m in models.values()],
        axis=0,
    )

    # Cursor audit C3 (2026-04-11): compute realized per-period strategy
    # returns for DSR/PSR — long when the ensemble is bullish, flat otherwise.
    # Falls back to zero-return series if future_ret wasn't materialized (keeps
    # the function total, matching prior failure mode of returning 0.0).
    if test_future_ret is not None and len(test_future_ret) == len(probs):
        signal = (probs > 0.5).astype(float)
        strat_returns = signal * test_future_ret.to_numpy()
    else:
        strat_returns = np.zeros(len(probs))

    # Validation metrics — deflate for the 3 XGB configs tested.
    n_trials = len(config.XGB_CONFIGS)
    dsr = deflated_sharpe_ratio(strat_returns, n_trials=n_trials)
    mu = float(np.mean(strat_returns))
    sd = float(np.std(strat_returns, ddof=1)) if len(strat_returns) > 1 else 0.0
    sharpe_hat = (mu / sd) if sd > 0 else 0.0
    psr_val = probabilistic_sharpe_ratio(sharpe_hat, len(strat_returns))
    p_mean = float(np.mean(probs))

    validation = {
        "dsr": round(dsr, 4),
        "psr": round(psr_val, 4),
        "sharpe": round(sharpe_hat, 4),
        "prob_mean": round(p_mean, 4),
        "train_size": len(X_train),
        "test_size": len(X_test),
        "label_balance": round(float(y.mean()), 4),
        "dsr_pass": dsr >= config.DSR_GATE,
        "psr_pass": psr_val >= config.PSR_GATE,
    }

    status = "PASS" if validation["dsr_pass"] else "FAIL"
    logger.info(f"Validation: DSR={dsr:.3f} ({status}), PSR={psr_val:.3f}, Sharpe={sharpe_hat:.2f}")

    return models, available, validation


def train_top_gainer_regressor(df, features=None):
    """Train LightGBM regressor for next-day return prediction.

    Returns: (model, features_list, precision_at_5)
    """
    if features is None:
        features = config.TOP_GAINER_FEATURES

    df = df.copy()
    if "pair_id" not in df.columns:
        df["pair_id"] = pd.factorize(df["symbol"])[0]

    # Target: next 24h return
    df["next_ret"] = df["close"].shift(-24) / df["close"] - 1
    df = df.dropna(subset=["next_ret"])

    available = [f for f in features if f in df.columns]

    # Cursor audit C6 (2026-04-11): global timestamp split with 30-day embargo
    # so pooled multi-symbol panel cannot leak across time.
    df_sorted = df.sort_index()
    ts = pd.to_datetime(df_sorted.index)
    split_ts = ts[int(0.8 * len(df_sorted))] if len(df_sorted) else None
    embargo = pd.Timedelta(days=30)
    train_mask = ts < (split_ts - embargo)
    test_mask = ts >= split_ts
    X_all = df_sorted[available]
    y_all = df_sorted["next_ret"]
    X_train, X_test = X_all[train_mask], X_all[test_mask]
    y_train, y_test = y_all[train_mask], y_all[test_mask]

    reg = lgb.LGBMRegressor(**config.LGB_CONFIG, verbosity=-1)
    reg.fit(
        X_train, y_train,
        eval_set=[(X_test, y_test)],
        callbacks=[lgb.early_stopping(30, verbose=False)],
    )

    # Precision@5 sanity check
    pred = reg.predict(X_test)
    k = min(5, len(y_test))
    true_top = set(np.argsort(y_test.values)[-k:])
    pred_top = set(np.argsort(pred)[-k:])
    precision_k = len(true_top & pred_top) / k if k > 0 else 0

    logger.info(f"Top-gainer regressor: Precision@{k} = {precision_k:.0%}")

    return reg, available, precision_k


def save_models(xgb_models, lgb_model=None):
    """Save models to disk."""
    config.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for name, model in xgb_models.items():
        path = config.MODEL_DIR / f"xgb_{name}.json"
        model.save_model(str(path))
        logger.info(f"Saved {path.name}")
    if lgb_model is not None:
        path = config.MODEL_DIR / "lgb_top_gainer.txt"
        lgb_model.booster_.save_model(str(path))
        logger.info(f"Saved {path.name}")


def load_models():
    """Load saved models. Returns (xgb_dict, lgb_booster) or (None, None)."""
    xgb_models = {}
    for name in config.XGB_CONFIGS:
        path = config.MODEL_DIR / f"xgb_{name}.json"
        if not path.exists():
            logger.warning(f"Model not found: {path}")
            return None, None
        model = xgb.XGBClassifier()
        model.load_model(str(path))
        xgb_models[name] = model

    lgb_model = None
    lgb_path = config.MODEL_DIR / "lgb_top_gainer.txt"
    if lgb_path.exists():
        lgb_model = lgb.Booster(model_file=str(lgb_path))

    return xgb_models, lgb_model
