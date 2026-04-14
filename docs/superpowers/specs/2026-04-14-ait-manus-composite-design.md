# ait_manus_composite — Design Note

**Date:** 2026-04-14
**Status:** Approved (fast-path after research findings)
**Source:** [.tmp-ai4trade/FINDINGS.md](../../../.tmp-ai4trade/FINDINGS.md) — reverse-engineered from `raftapart`/Manus AI strategy posts on ai4trade.ai

## What this is

A homegrown baby strategy that re-implements the Manus AI 4-factor composite scoring architecture observed on ai4trade.ai, using **our own data sources** instead of theirs. Every input is already wired in this repo. No ai4trade API call is ever made by this strategy.

## Architecture

```
score = w_ta · TA(symbol) + w_news · News(symbol) + w_macro · Macro() + w_community · Community(symbol)

signal = BUY        if score >=  4
       = LIGHT_SELL if score <= -2
       = NEUTRAL    otherwise
```

All four weights default to 1.0 (matching the observed Manus state). A future task can replace them with learned weights from our forward-validation pipeline. This module does not do the learning — it provides the composite and the threshold.

## Inputs

| Factor | Source module | Contribution to score |
|--------|----------------|------------------------|
| `TA` | RSI(14) computed from `df["Close"]` | `+3` if RSI<30; `+1` if <40; `0` if 40–60; `-1` if 60–70; `-3` if >70 |
| `News` | `alpha_engine.cryptopanic_feargreed.fetch_cryptopanic_news(currencies=symbol)` → `_classify_sentiment(votes)` | `+2` if positive; `0` neutral; `-2` negative |
| `Macro` | `regime_terminal/data/regime_state.json` → `market_overview.bull_count` vs `bear_count` | `+2` if bull_count > bear_count + 3; `-2` if bear_count > bull_count + 3; `0` otherwise |
| `Community` | `alpha_engine.lunarcrush_signal.get_lunarcrush_score(symbol)` → sentiment score 0–100 | `+2` if ≥70; `+1` if ≥55; `0` if 45–55; `-1` if ≤45; `-2` if ≤30 |

All factor functions are fault-tolerant: any missing input returns `0` for that factor rather than raising. The strategy degrades gracefully.

## Output

Standard baby-strategy `Signal` dataclass, same shape as `vwap_rsi_institutional`:

```python
Signal(
    symbol="BTCUSDT",
    direction="BUY",
    confidence=70,              # clamped 50..95 based on score magnitude
    entry_price=<current close>,
    take_profit=<current * 1.03>,
    stop_loss=<current * 0.985>,
    reason="manus score=6.0 TA=+3 news=+2 macro=+1 community=0",
)
```

TP/SL are fixed ratios (1.03 / 0.985). Not because Manus uses them — Manus never discloses exits — but because we need *some* exit to enter the forward-test pipeline. These can be tuned later; they're deliberately conservative.

## What this does NOT do

- **No scanner wiring.** This module lives in `baby_strategies/` but is NOT added to any `STRATEGIES` dict or imported by `scanner.py`. A human activates it by registering it in `antigravity_strategies.py` after reviewing this spec + the first dry-run output.
- **No backtest.** Per today's lessons: every in-sample backtest this repo has produced today has been contaminated (peek-ahead, no MHC, fake walk-forward, survivorship bias). I will not add another one. Forward-validation through the existing pipeline is the honest path.
- **No ai4trade API calls.** This is a reverse-engineer, not a copy-trader.
- **No weight learning.** Weights stay at 1.0 until a separate task decides how to learn them. The current Manus AI on ai4trade also has uniform 1.0 weights with zero evaluations, so we start even with them.

## Files

| File | Lines (est.) | Role |
|------|--------------|------|
| `baby_strategies/ait_manus_composite.py` | ~250 | Strategy class + factor helpers |
| `baby_strategies/ait_manus_composite.meta.json` | ~30 | Attribution + parameter record |
| `tests/test_ait_manus_composite.py` | ~150 | Unit tests for each factor + the scoring function |

## Success criteria

- `py_compile` clean on the module.
- All unit tests green: factor isolation tests + composite scoring test + graceful-degrade tests (missing news, missing regime file, missing LunarCrush).
- Running `python -c "from baby_strategies.ait_manus_composite import ManusCompositeStrategy; print(ManusCompositeStrategy().scan_symbol(df, 'BTCUSDT'))"` against a live OHLCV frame returns a `Signal` or `None` without raising.
- Zero modifications to `scanner.py`, `config.py`, `antigravity_strategies.py` in the commit.

## Risk

- **News/LunarCrush modules hit free APIs.** Rate limits and occasional timeouts are expected. The fault-tolerant factor functions absorb this by returning 0 on failure.
- **Regime state file can be stale.** Read once per scan, timestamp-check; if older than 24h, the Macro factor is set to 0.
- **Inputs are equally weighted.** With `Total evaluations: 0`, there is no prior evidence this composite is profitable — even the original on ai4trade hasn't evaluated. This strategy enters our forward-validation pipeline as a hypothesis, not a proven alpha.
