# Integration Modules — Sidecar Reference

14 optional integration modules landed 2026-04-21/22 from peers Codebuff (8) and vzu7oh3k (6). **All are sidecars**: ✅ not auto-wired into the production scanner or dashboard pipelines. Import explicitly from callers; every module degrades to `available=False` / `None` / `{"error": ...}` when heavy deps are missing (no hard-crash on import).

> **Note on layout:** the task spec referred to `data_providers/macro_data_pipeline.py`, but the actual file lives at `alpha_engine/macro_data_pipeline.py`. No `data_providers/` subdir exists.

---

## dynamic_universe

**Purpose:** Pluggable filters (volume / volatility / regime) that select a live symbol universe per asset class instead of relying on hardcoded `config.py` lists.
**Optional deps:** none (uses `numpy` + `pandas` already required repo-wide); reads from existing `alpha_engine.config`.
**Fallback behavior:** if realized-vol data is missing per symbol, `VolatilityFilter` passes through rather than dropping — no network dependency.
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.dynamic_universe import DynamicUniverseSelector
selector = DynamicUniverseSelector()
active_crypto = selector.select("crypto", top_n=30)
# CLI: python alpha_engine/dynamic_universe.py
```
**Relevant tests:** `tests/test_dynamic_universe.py` (10 tests)

---

## fingpt_sentiment

**Purpose:** Read-only FinGPT/FinBERT sentiment scalar in [-1, +1] for non-crypto picks (equity/forex/commodity); crypto/meme always returns `None` (CryptoPanic handles those).
**Optional deps:** `transformers torch` (for local FinBERT); hosted HF Inference API also supported via env.
**Fallback behavior:** 3-tier chain — hosted FinGPT API (`FINGPT_API_URL`) → local FinBERT (`ProsusAI/finbert`) → `None`. Never returns synthetic / keyword-rule scores (explicit anti-pattern call-out in the docstring).
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.fingpt_sentiment import fingpt_sentiment
score = fingpt_sentiment("AAPL", asset_class="EQUITY")  # -> 0.42 or None
# CLI: python alpha_engine/fingpt_sentiment.py AAPL EQUITY
```
**Relevant tests:** `tests/test_fingpt_sentiment.py` (8 tests)

---

## market_making

**Purpose:** Avellaneda-Stoikov optimal quoting, grid trading, and cross-exchange (XEMM) hedge market-making strategies — spread capture, not directional prediction.
**Optional deps:** none beyond `numpy`.
**Fallback behavior:** pure-math quote computation; min/max spread bps clamps protect against degenerate outputs.
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.market_making import AvellanedaStoikovMaker
maker = AvellanedaStoikovMaker(gamma=0.1, kappa=1.5)
quotes = maker.compute_quotes(mid_price=100.0, inventory=0.0, volatility=0.5)
# CLI: python alpha_engine/market_making.py
```
**Relevant tests:** `tests/test_market_making.py` (9 tests)
**Warning:** ⚠️ If wired to pick generation, use a separate `asset_class='maker'` tag — maker fills are NOT directional picks and must not be aggregated into WR/PF stats with directional plays.

---

## hifi_backtest

**Purpose:** NautilusTrader-style high-fidelity backtest engine with configurable slippage, latency simulation, partial fills, and market impact — addresses the backtest-to-live fidelity gap.
**Optional deps:** none (uses `numpy` + `pandas`).
**Fallback behavior:** self-contained; `compare_backtests()` produces side-by-side simple vs hi-fi stats so callers can quantify the fidelity delta without extra libraries.
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.hifi_backtest import HiFiBacktestEngine, SlippageModel
engine = HiFiBacktestEngine(slippage=SlippageModel.percent(0.05))
results = engine.run(strategy_signals, ohlcv_data)
# CLI: python alpha_engine/hifi_backtest.py
```
**Relevant tests:** `tests/test_hifi_backtest.py` (9 tests)

---

## multi_exchange_executor

**Purpose:** Unified CCXT-based order submission + smart routing across Binance/Bybit/OKX/Kraken, with dry-run default and per-exchange + total risk limits.
**Optional deps:** `ccxt` (lazy-imported inside submit path).
**Fallback behavior:** exchange API keys are lazy-loaded via `_get_exchange_keys()` (not read at import — no secret leakage on module load); `dry_run=True` default means no live orders without explicit opt-in.
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.multi_exchange_executor import MultiExchangeExecutor
executor = MultiExchangeExecutor(dry_run=True)
result = executor.submit_order("BTC/USDT", "buy", 0.001, order_type="market")
# CLI: python alpha_engine/multi_exchange_executor.py
```
**Relevant tests:** `tests/test_multi_exchange_executor.py` (14 tests)

---

## finrl_agent

**Purpose:** Gym-style trading env + PPO/SAC/DQN RL agents that learn a policy (action in state), not a prediction — adaptive sizing and exit timing unavailable to supervised LightGBM models.
**Optional deps:** `stable-baselines3 gymnasium torch`.
**Fallback behavior:** `try/except ImportError` sets `_SB3_AVAILABLE`/`_GYM_AVAILABLE` flags; absent deps route calls to rule-based fallback agents (documented in the docstring and logged at import).
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.finrl_agent import TradingEnv, RLAgent
env = TradingEnv(prices, features)
agent = RLAgent(env, algorithm="ppo")
agent.train(total_timesteps=50000)
# CLI: python alpha_engine/finrl_agent.py
```
**Relevant tests:** `tests/test_finrl_agent.py` (12 tests)
**Warning:** ⚠️ Coexists with `rl_agent/DEPRECATED.md` — see `reports/FINRL_RL_AGENT_RECONCILIATION_2026_04_22.md` for policy decision before wiring to prod.

---

## catalyst_filter

**Purpose:** Flag equity symbols whose next earnings announcement falls inside a configurable window (default 72h) so HC filter can skip positions into imminent earnings prints.
**Optional deps:** `openbb` (primary, needs FMP/Intrinio/Benzinga key); `yfinance` is the free-tier fallback and calls `Ticker(sym).calendar` directly.
**Fallback behavior:** 2-tier chain (OpenBB → yfinance → omit symbol); per-symbol JSON cache at `alpha_engine/data/catalyst_cache.json` with 24h TTL; any network/parse error is logged WARNING and the symbol is dropped from output — module must never raise into the pick pipeline.
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.catalyst_filter import filter_imminent_earnings
blocked = filter_imminent_earnings(["AAPL", "NVDA", "TSLA"], threshold_hours=72.0)
# CLI: python alpha_engine/catalyst_filter.py
```
**Relevant tests:** no dedicated `tests/test_catalyst_filter.py` — only the `__main__` smoke test covers AAPL/NVDA/TSLA/MSFT/AMZN. Add unit tests before wiring into HC filter.

---

## macro_data_pipeline

**Purpose:** Treasury yield-spread (10Y-2Y, 10Y-3M) + Effective Fed Funds macro risk snapshot with dual-source failover and a persisted circuit breaker.
**Optional deps:** `yfinance` (optional; raw Yahoo v8 chart API used if absent).
**Fallback behavior:** FRED API → yfinance → raw Yahoo chart JSON; circuit breaker trips OPEN after 3 consecutive double-source failures in 1h and returns a neutral snapshot. Breaker state persists to `alpha_engine/data/macro_circuit_breaker.json`.
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.macro_data_pipeline import run_macro_pipeline, get_macro_snapshot
snap = run_macro_pipeline()
# CLI: python alpha_engine/macro_data_pipeline.py
```
**Relevant tests:** `tests/test_macro_data_pipeline.py` (8 tests)
**Note:** file lives at `alpha_engine/macro_data_pipeline.py`, NOT `alpha_engine/data_providers/` as originally proposed.

---

## mlfinlab_integration

**Purpose:** mlfinlab-compatible facade that delegates to the pure-Python `alpha_engine.purged_cv_core` (PurgedKFold, MDA, sample-weights-by-uniqueness); advertises `skfolio.CombinatorialPurgedCV` as an optional backend.
**Optional deps:** `mlfinlab` (no Py3.14 wheel on PyPI — expected to fail; kept for diagnostic logging only), `skfolio` (preferred combinatorial CV backend).
**Fallback behavior:** `try/except` around all three of: mlfinlab, skfolio, and the core — backend label resolves to one of `mlfinlab | skfolio+core | purged_cv_core | unavailable`. Core import has a sibling-path retry for direct-script invocation.
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.mlfinlab_integration import get_mlfinlab_integrator
integ = get_mlfinlab_integrator()
print(integ.backend, integ.available)
# CLI: python alpha_engine/mlfinlab_integration.py
```
**Relevant tests:** no dedicated `tests/test_mlfinlab_integration.py` — coverage is indirect via `purged_cv_core` and `skfolio_integration` tests.
**Warning:** ⚠️ Duplicates existing hand-rolled `tools/purged_kfold.py` and `alpha_engine/purged_cv_core.py` — consolidate before prod use so callers aren't split across three implementations.

---

## skfolio_integration

**Purpose:** Singleton wrapper over `skfolio` CV splitters (CombinatorialPurgedCV, WalkForward) plus MeanRisk / HierarchicalRiskParity portfolio optimizers — the Python 3.14 replacement for mlfinlab.
**Optional deps:** `skfolio`.
**Fallback behavior:** import-guarded with `_SKFOLIO_AVAILABLE` flag; every class binding (RiskMeasure, MeanRisk, HRP, etc.) falls to `None` on failure, and `self.available` reports the truth. Enum strings are mapped via `_RISK_MEASURE_MAP` / `_OBJECTIVE_MAP` so callers pass friendly names like `"cvar"` or `"maximize_ratio"`.
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.skfolio_integration import get_skfolio_integrator
inst = get_skfolio_integrator()
# CLI: python alpha_engine/skfolio_integration.py
```
**Relevant tests:** `tests/test_skfolio_integration.py` (5 tests)

---

## skforecast_integration

**Purpose:** Version-normalized walk-forward forecasting facade for `walk_forward_validator.py` / `walk_forward_backtester.py` — leakage-free multi-step predictions regardless of skforecast release.
**Optional deps:** `skforecast >=0.14` preferred (ForecasterRecursive + TimeSeriesFold); gracefully falls back to legacy `ForecasterAutoreg` on older releases.
**Fallback behavior:** nested `try/ImportError` at module top detects API flavor (`_FORECASTER_API = "recursive" | "autoreg"`); absent library → `_AVAILABLE=False`, methods return `None` + WARNING log. `_VERSION` sniff via `getattr(skforecast, "__version__", "unknown")`.
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.skforecast_integration import get_skforecast_integrator
integ = get_skforecast_integrator()
# CLI: python alpha_engine/skforecast_integration.py
```
**Relevant tests:** `tests/test_skforecast_integration.py` (4 tests)

---

## tsfresh_integration

**Purpose:** Thin tsfresh wrapper for OHLCV feature extraction with three size profiles (minimal / efficient / comprehensive) and a thread-safe `Lock`.
**Optional deps:** `tsfresh`.
**Fallback behavior:** `try/except Exception` captures `_TSFRESH_IMPORT_ERR`; when absent, `available=False` is set in `__init__` with a WARNING log that includes the original exception, and all callers no-op. Unknown profile strings fall back to `EfficientFCParameters` with a WARNING.
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.tsfresh_integration import get_tsfresh_integrator
integ = get_tsfresh_integrator()
features = integ.extract_ohlcv_features(df, id_col="symbol", time_col="ts", profile="efficient")
# CLI: python alpha_engine/tsfresh_integration.py
```
**Relevant tests:** `tests/test_tsfresh_integration.py` (3 tests)

---

## bt_integration

**Purpose:** Singleton over `bt` 1.1.5 exposing equal-weight and momentum (SelectMomentum top-N) strategy builders plus `bt.Result` stats extraction.
**Optional deps:** `bt` (+ `pandas`, already repo-wide).
**Fallback behavior:** `_BT_AVAILABLE` flag pattern; both `bt` and `pd` import are shared in one `try/except` block (WARNING log on failure). Every public builder early-returns `None` with a WARNING when `self.available` is False — callers never need their own try/except.
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.bt_integration import get_bt_integrator
inst = get_bt_integrator()
strat = inst.equal_weight_strategy("EW", rebalance="monthly")
# CLI: python alpha_engine/bt_integration.py
```
**Relevant tests:** `tests/test_bt_integration.py` (4 tests)

---

## flaml_integration

**Purpose:** FLAML AutoML wrapper for small-budget (seconds-to-minutes) tuning — complement to Optuna for `threshold_overfit_validator.py` and `genome_evolution_v2.py`.
**Optional deps:** `flaml`.
**Fallback behavior:** two separate `try/except` blocks for `flaml.AutoML` and `flaml.tune` — either or both can be absent, and `imported_submodules` reports which subset loaded. All public methods return `{"error": ...}` instead of raising. Quiets `flaml.*` loggers to WARNING so callers see only the wrapper's messages.
**Sidecar status:** ✅ Not auto-wired — import explicitly when needed
**Example:**
```python
from alpha_engine.flaml_integration import get_flaml_integrator
integ = get_flaml_integrator()
result = integ.run_automl_classification(X, y, time_budget=60, metric="accuracy")
# CLI: python alpha_engine/flaml_integration.py
```
**Relevant tests:** `tests/test_flaml_integration.py` (3 tests)

---

## Graceful-fallback pattern catalog

| Module | Pattern |
|---|---|
| `dynamic_universe` | data-missing pass-through in filters (no heavy deps) |
| `fingpt_sentiment` | 3-tier hosted API → FinBERT → None; explicit "no synthetic fallback" policy |
| `market_making` | pure-math clamps (min/max spread bps) |
| `hifi_backtest` | self-contained; no optional deps |
| `multi_exchange_executor` | lazy key load + `dry_run=True` default |
| `finrl_agent` | `_SB3_AVAILABLE` / `_GYM_AVAILABLE` flags + rule-based fallback agent |
| `catalyst_filter` | OpenBB → yfinance → omit symbol; 24h JSON cache |
| `macro_data_pipeline` | FRED → yfinance → raw Yahoo v8; persisted circuit breaker |
| `mlfinlab_integration` | triple `try/except` (mlfinlab, skfolio, core) + backend label |
| `skfolio_integration` | `_SKFOLIO_AVAILABLE` flag + class→None bindings |
| `skforecast_integration` | nested API detection (`_FORECASTER_API = recursive/autoreg`) |
| `tsfresh_integration` | `_TSFRESH_OK` flag + `_TSFRESH_IMPORT_ERR` capture |
| `bt_integration` | `_BT_AVAILABLE` flag + early-return `None` in every builder |
| `flaml_integration` | split `try/except` per submodule + `{"error": ...}` dict returns |

All 14 follow the **import-time `try/except` + module-level `_*_AVAILABLE` flag** convention with no hard-crash at import, per the repo's API-failover / graceful-degradation rule.
