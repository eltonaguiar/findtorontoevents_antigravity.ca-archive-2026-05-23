# CHOPPY Regime LONG-Bias Gate Audit

## 1. Regime Detection — Where & How

**Two parallel detectors** create a backend/frontend split.

**Backend (Python — used by `score_pick()`):**
- `alpha_engine/regime_detector.py:84-92` — CHOPPY when `adx_proxy < 20` (14-day directional moves). Splits into:
  - `CHOPPY_TIGHT` if `vol_ratio < 0.85` (L87)
  - `CHOPPY_WIDE` if `vol_ratio > 1.15` (L89)
  - `MEAN_REVERTING` otherwise (L91)
- L128: `direction_suggested = "BOTH"` for all three — **no LONG/SHORT preference in CHOPPY**.
- 60-bar series detector, **not real-time**, no BTC 4H input.

**Dashboard (frontend, used by template scoring multiplier):**
- `alpha_engine/regime_flip_detector.py:9-11` — CHOPPY = BTC 24h ∈ [-2%, +2%]
- `classify_regime()` L231-243 refines with rsi_4h, sma_slope, drawdown, adx → BULLISH/BEARISH/WEAKENING_BULL/.../CHOPPY
- Current state: BTC 24h +1.6% → CHOPPY (correct)

**Fast microstructure (per-symbol scoring):**
- `alpha_engine/fast_regime_detector.py:401-434` — CHOPPY = ensemble score 0 or ±1
- L605-608: blocks `trend_following`/`breakout`, allows `mean_reversion`/`range`. **No LONG/SHORT gate.**

## 2. Current Gate Behavior

### LONG-in-CHOPPY: penalty, NOT hard reject

**Frontend penalty (display only):**
- `audit_dashboard/template.html:6233-6234` — `dirPenalty = 0.90` (10% penalty, not 15%)
- `template.html:7118-7119` — tooltip says "-15%" but code applies -10% (**stale tooltip — discrepancy**)

**Backend score reduction (not rejection):**
- `smart_picks_engine.py:1141-1143` — CHOPPY gives `direction_score = 4/25` (BULL gives 25)
- `smart_picks_engine.py:1317-1318` — `if direction_score==0 and score<45: filt="wrong_direction"` — CHOPPY gives 4 (not 0), so this gate **does not fire**

**Existing regime_direction_gate.py:**
- L113: `if not cfg.get("enabled"): return None` — **DISABLED** (`config/regime_direction_gates.json:4` `enabled:false`)
- `weak_regime_substrings`: `["bear","weak","ranging","crash","crisis","downtrend"]` — **"choppy" absent**

| Layer | Mechanism | Effect |
|---|---|---|
| `regime_detector.py:128` | direction_suggested="BOTH" | None |
| `smart_picks_engine.py:1141` | direction_score=4/25 | -17% on regime component |
| `smart_picks_engine.py:1317` | needs score=0 | No fire |
| `regime_direction_gate.py:113` | enabled:false | Off |
| `template.html:6233` | dirPenalty=0.90 | -10% display only |
| **Hard reject for LONG+CHOPPY+red BTC 4H** | **NONE** | **LONGs flow through** |

## 3. LONG-Only Source Inventory

| Source | File:line | LONG-only | Regime-aware |
|---|---|---|---|
| altcoin_season_rotation | `altcoin_season_detector.py:321` | Yes — `"signal_type":"BUY"` hardcoded | No |
| bitget_copy_trader | `bitget_scraper.py:816` | Yes — default BUY on parse failure | No |
| bingx/gateio_copy_trader | `bingx_gateio_scrapers.py:664,1383` | Conditional BUY default | No |
| okx_copy_trading | `copy_trader_analyzer.py:383` | Bidirectional but LONG-dominant | No |
| cryptopanic_feargreed (non-contrarian) | `cryptopanic_feargreed.py:347,485` | Yes — BUY only | No |
| fear_greed_dca | `smart_picks_engine.py:1859` | Yes — DCA accumulation | Partial (FGI<15) |
| bybit_scraper unknown-side default | `bybit_scraper.py:825` | Conditional BUY default | No |

Maps to memory's "7 LONG-only sources" claim.

## 4. Gap vs feedback_long_source_bias.md

1. **No rejection exists** for LONG-only sources in CHOPPY or red BTC 4H.
2. **"choppy" not in `weak_regime_substrings`** — even enabling gate wouldn't catch it.
3. **`btc_4h_red` is not a parameter** anywhere in backend. `regime_flip_detector.py` computes `rsi_4h` and `sma_slope` but no boolean.
4. **Dashboard tooltip wrong** — says -15%, code is -10%, frontend display only.
5. **luxalgo SHORT fallback NOT wired.** `luxalgo_signal_generator.py:253-255` emits SELL on bearish RSI but writes to `battleground/data/luxalgo_active_picks.json` independently — main aggregator doesn't ingest. Dashboard labels as "39.6% WR FAILING".
6. **dna_winner Inverse mutation** in `genome/dna_winner_mutations.py` exists but SANDBOX tier (0.3 weight), not wired as fallback.

## 5. Proposed Hard Gate (Concrete Patch)

**Target:** `alpha_engine/regime_direction_gate.py` (insert after L139)

```python
_LONG_ONLY_SOURCES: frozenset[str] = frozenset({
    "altcoin_season_rotation",
    "bitget_copy_trader",
    "bingx_copy_trader",
    "gateio_copy_trader",
    "cryptopanic_feargreed",
    "fear_greed_dca",
    "bybit_copy_trader",
})

def choppy_long_hard_gate(pick, direction, regime, btc_4h_red):
    """Reject LONG-only sources when CHOPPY + red BTC 4H."""
    if (direction or "").upper() not in ("LONG","BUY"): return None
    r = (regime or "").lower()
    if not any(x in r for x in ("choppy","ranging","mean_rev")): return None
    if not btc_4h_red: return None
    src = str(pick.get("source_system") or pick.get("source") or "").lower()
    strat = str(pick.get("strategy") or "").lower()
    for s in _LONG_ONLY_SOURCES:
        if s in src or s in strat:
            return "long_choppy_red_btc_gate"
    return None
```

**Caller in `smart_picks_engine.py` before L1317:**
```python
if not filt:
    _btc_4h_red = regime_data.get("btc_4h_red", False)
    from alpha_engine.regime_direction_gate import choppy_long_hard_gate
    _g = choppy_long_hard_gate(pick, direction, regime, _btc_4h_red)
    if _g: filt = _g
```

**Required: `regime_flip_detector.py` must write `btc_4h_red`** into regime_report.json.

**Config edit `config/regime_direction_gates.json`:**
```json
{
  "enabled": true,
  "weak_regime_substrings": ["bear","weak","ranging","crash","crisis","downtrend",
                              "choppy","choppy_tight","choppy_wide"]
}
```

## 6. SHORT Fallback Wiring

**luxalgo:** capability exists, NOT wired as fallback. Writes to `battleground/data/luxalgo_active_picks.json` independently. To enable: aggregator must add this file as a regime-conditioned source. SHORT-only sub-WR unaudited (overall 39.6% WR may be dragged by LONGs).

**dna_winner:** Inverse mutation exists, SANDBOX 0.3 weight, writes to `genome/data/dna_winner_picks.json`, not in main aggregator.

**Required to wire SHORT fallbacks:**
1. Add both files to aggregator source list
2. Regime-conditioned routing (CHOPPY/BEARISH only)
3. Promote luxalgo from FAILING after SHORT-only WR audit

## 7. Open Questions

1. Tooltip "-15%" vs code "-10%" discrepancy — which is authoritative?
2. `btc_4h_red` flag does not exist as structured output — must be added to regime_flip_detector first.
3. CHOPPY not in `weak_regime_substrings` — enabling alone is insufficient.
4. luxalgo SHORT-direction sub-WR is unverified (39.6% includes failed LONGs).
5. dna_winner SANDBOX promotion pathway needed.
6. Copy trader scrapers default to BUY on unknown side — should drop, not assume.
7. `regime_direction_gate.py` cache invalidation on config change — process-level cache.
