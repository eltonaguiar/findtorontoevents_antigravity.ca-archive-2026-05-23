# Briefing: Asset-Class Methodology & Performance Audit

You are an external second-opinion AI consulting on a quantitative pick-generation system at `findtorontoevents.ca/audit`. Your client asks two questions. Answer both with structured JSON at the end.

## Context

- Surface: `audit_dashboard/data/dashboard_data.json` powers the live `/audit` page.
- North star: hedge-fund-grade ("Tier 2 minimum: PF>1.5 / WR>50% / MDD<20% / n>=100; Tier 1 target: PF>2.0 / WR>55% / MDD<10%").
- 3,500 closed trades across CRYPTO, EQUITY, FOREX, COMMODITY, ETF, BOND. Resolver-v2 noise filter applied (CRYPTO 0.1bp, others 5bp threshold).
- The system is multi-strategy, multi-source: LuxAlgo confluence, alpha_engine, ml_crypto_pred, quan_engine, fear_greed_contrarian, atr_percentile_gate, mega_mutation_macd_rsi, ensemble, plus copy-trader/CEX clones.
- Performance is heterogeneous: some strategies are Tier 1, some are PF<0.5 drains. Volume is concentrated (top-2 strategies often >40% of class volume).

## Snapshot — current asset-class health (2026-05-03 06:00Z)

Source: `audit_dashboard/data/dashboard_data.json::performance.asset_class_health`.

| Asset | n | WR% | PF | Status | Verdict |
|---|---:|---:|---:|---|---|
| EQUITY | 420 | 52.9 | 1.41 | stable | T2 candidate, just below PF floor |
| CRYPTO | 8188 | 44.6 | 1.24 | watch | Sub-T2; volume-diluted by losers |
| FOREX | 1169 | 46.4 | 0.27 | stressed | Genuinely sub-floor; mutation/rescue protocol |
| COMMODITY | 750 | 46.9 | 1.78 | stable | Meets T2 PF, WR below |
| ETF | 87 | 55.2 | 1.24 | stable | n still below charter floor of 100 |
| BOND | 18 | 55.6 | 1.72 | thin_sample | Best PF but n too thin |
| SPORTS | 0 | – | – | insufficient_data | Pre-launch |
| FUTURES | 2 | – | – | insufficient_data | Killed without replacement |

## Forward-only edge audit (n>=10, after round-trip cost, Wilson 50% LB gate)

Source: `reports/forward_edge_audit_2026-05-02.md`. Strategies that pass BOTH gates:

| Strategy | AC | n | WR | Wilson LB | PF | $ after-cost / trade |
|---|---|---:|---:|---:|---:|---:|
| st_fear_greed_contrarian | CRYPTO | 96 | 75.0 | 65.5 | 4.22 | +0.45% |
| cftc_cot_commercial_signal | COMMODITY | 32 | 68.8 | 51.4 | 3.50 | +1.05% |
| atr_percentile_gate | CRYPTO | 22 | 95.5 | 78.2 | 13.51 | +0.12% |
| rs-breakout-scout | EQUITY | 18 | 77.8 | 54.8 | 6.70 | +2.48% |
| mega_mutation_macd_rsi_m048 | CRYPTO | 17 | 88.2 | 65.7 | 11.53 | +4.34% |

## Notable draggers (kill or mutate candidates)

| Strategy | AC | n | WR | PF | after-cost sum |
|---|---|---:|---:|---:|---|
| forex_rsi2_mean_reversion | FOREX | 616 | 46.4 | 1.52 | -32.2% |
| futures_momentum | COMMODITY | 504 | 43.3 | 0.78 | -95.4% |
| quan_engine | CRYPTO | 314 | 30.3 | 0.66 | -118.2% |
| forex_carry_momentum | FOREX | 66 | 6.1 | 0.02 | -32.2% |
| unknown | CRYPTO | 73 | 17.8 | 0.40 | -77.2% |

## Methodology constraints (must be respected)

- No single Binance endpoint: fallback chain Binance(api/api1/api2/api3) → CoinGecko → KuCoin → CryptoCompare.
- Mutate-before-kill protocol applies before demoting strategies: try DNA mutation, inverse polarity, or symbol rotation first.
- Resolver-v2 fix: CRYPTO uses 0.1bp WIN threshold, others use 5bp. Use `asset_class_health` (post-fix) for verdicts, not raw `by_asset_class`.
- Forward-only edge requires post-promotion picks; promotion-log is missing → "forward" label is approximate.
- Concentration risk: any one strategy must not exceed 15% of asset-class volume.
- After-cost net edge is the canonical ranker: `net_edge_bps` in `audit_dashboard/data/forex_futures_picks.json`.

## Two questions

### Q1 — Best statistically-proven approach per asset class

For EACH of {EQUITY, CRYPTO, FOREX, COMMODITY, ETF, BOND}, recommend the single most defensible methodology to predict directional moves with a real edge (not coin-flip luck). Constraints:

- Must be statistically testable (Wilson LB on WR or DSR / PSR / SPA on PF, with stated minimum n).
- Must have a documented external benchmark (e.g., DBMF for COMMODITY/CTA, KMLM, MyFXBook public verifications for FOREX, Hyperliquid HLP for CRYPTO, Renaissance/AQR factor literature for EQUITY).
- Must explicitly identify the edge mechanism (microstructure, sentiment regime, term-structure, factor mispricing, etc.) — no hand-wavy "machine learning will figure it out".
- Must have a kill rule (hard threshold at which the approach is abandoned).

### Q2 — Foolproof rescue plan for a failing prediction system

The FOREX class has 1,169 closed trades, PF 0.27, WR 46.4% — clearly sub-floor. The CRYPTO class has 8,067 trades but is dragged sub-T2 by `quan_engine` (18% volume share, PF 0.70) and `unknown` source (PF 0.35) hiding genuine T1 strategies.

Provide a rescue plan with:

- A 30 / 60 / 90-day milestone roadmap with measurable acceptance gates.
- A risk register naming the top 5 things that could derail the rescue.
- A "do not optimize" list — common pitfalls that look like progress but are noise (overfit walk-forward, surviving 5/100 random seeds, p-hacked strategy-symbol pairs, etc.).
- An exit ramp: under what conditions to abandon the asset class entirely vs. continue rescue.

## Output format

Return ONE JSON object exactly as below. No prose outside the JSON. No code fences.

```
{
  "engine": "<your engine/model id>",
  "q1_per_class": {
    "EQUITY":   {"approach": "...", "edge_mechanism": "...", "test": "...", "min_n": <int>, "external_benchmark": "...", "kill_rule": "..."},
    "CRYPTO":   {"approach": "...", "edge_mechanism": "...", "test": "...", "min_n": <int>, "external_benchmark": "...", "kill_rule": "..."},
    "FOREX":    {"approach": "...", "edge_mechanism": "...", "test": "...", "min_n": <int>, "external_benchmark": "...", "kill_rule": "..."},
    "COMMODITY":{"approach": "...", "edge_mechanism": "...", "test": "...", "min_n": <int>, "external_benchmark": "...", "kill_rule": "..."},
    "ETF":      {"approach": "...", "edge_mechanism": "...", "test": "...", "min_n": <int>, "external_benchmark": "...", "kill_rule": "..."},
    "BOND":     {"approach": "...", "edge_mechanism": "...", "test": "...", "min_n": <int>, "external_benchmark": "...", "kill_rule": "..."}
  },
  "q2_rescue_plan": {
    "30d": [{"task": "...", "acceptance_gate": "..."}],
    "60d": [{"task": "...", "acceptance_gate": "..."}],
    "90d": [{"task": "...", "acceptance_gate": "..."}],
    "risk_register": [{"risk": "...", "likelihood": "low|med|high", "mitigation": "..."}],
    "do_not_optimize": ["pitfall 1", "..."],
    "exit_ramp": "..."
  },
  "confidence": "LOW | MEDIUM | HIGH",
  "caveats": "anything you cannot verify from the briefing alone"
}
```

Be terse. Concrete. No filler. If a class has no defensible approach with current public state-of-the-art, say so explicitly in the kill_rule field.
