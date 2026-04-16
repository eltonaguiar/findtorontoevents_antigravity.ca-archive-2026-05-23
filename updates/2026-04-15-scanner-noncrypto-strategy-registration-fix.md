# Scanner: non-crypto strategy registration fix (2026-04-15)

## Executive summary

**Completed fix:** `alpha_engine/scanner.py` — commodity, futures, ETF, and bond strategy packs were never merged into the active strategy map on full scans because four `if` conditions used **unquoted identifiers** (`all`, `commodity`, …), causing an immediate **`NameError`** and skipping those entire strategy families.

**Finding:** The **symbol universe expansion** in `config.py` (futures, ETFs, bonds) was already present; the pipeline could fetch data for those symbols, but **`run_strategies(..., "all")` did not register the corresponding strategy modules**, so those books stayed artificially thin compared with crypto / equity / forex.

**Enhancement:** None beyond this correctness fix; behavior now matches the intended design (all asset-class strategy dicts participate when `strategy_filter` is `"all"` or the specific class).

---

## What was broken

| Location | Issue |
|----------|--------|
| `run_strategies()` ~L1979–1988 | `strategy_filter in (all, commodity)` etc. — `all` was the built-in function; `commodity` / `futures` / `etf` / `bond` were undefined names. |

**Call path affected:** `forward_validator.run_generation()` → `run_strategies(data, context)` (default `"all"`), used by `production_scanner.run_full_cycle()`.

---

## What changed

Replaced with string literals:

- `("all", "commodity")`, `("all", "futures")`, `("all", "etf")`, `("all", "bond")`

so `COMMODITY_STRATEGIES`, `FUTURES_STRATEGIES`, `ETF_STRATEGIES`, and `BOND_STRATEGIES` are actually loaded.

---

## Verification

- `python -m py_compile alpha_engine/scanner.py` — exit 0.
- Before fix: `run_strategies(..., "all")` failed at the commodity line with `NameError: name 'commodity' is not defined`. After fix: execution proceeds past strategy registration.

---

## Expected benefits and results

| Area | Expected effect |
|------|------------------|
| **Signal volume** | More **raw signals** from futures, ETF, bond, and commodity strategies on each full scan, since those modules now register. |
| **Active / closed picks** | **Gradual** increase in opens and over time in closes for those asset classes, subject to `rank_and_filter_signals`, `MAX_OPEN_PICKS`, kill lists, risk controls, and HC gates — not necessarily a large jump in a single hourly cycle. |
| **Dashboard** | Non-crypto cards (futures, ETFs, bonds, commodities) should **better reflect** the expanded `config.py` universe once the fixed code runs in CI/production. |
| **Win rate** | **Not guaranteed to improve** globally. Thin futures history with very low WR was partly driven by **strategy quality** (e.g. EMA-stack / `futures_ema_stack_momentum` already flagged elsewhere). This fix addresses **missing coverage**, not bad edges. Follow-up: strategy gates, demotion, or mutation analysis per project protocol. |

---

## Deployment note

Dashboard and pick JSON update only after the environment that runs `production_scanner` / `run_full_cycle` uses a build that includes this `scanner.py` commit (e.g. `main` on GitHub Actions). Until then, behavior is unchanged.
