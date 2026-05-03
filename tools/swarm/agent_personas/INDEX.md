# Asset-Class Specialist Personas — Index

Six per-asset-class personas for the quant pick swarm. Each file is a self-contained agent definition (YAML frontmatter + edge sources, tests, kill rules, benchmarks, blocked patterns). Source briefing: `swarm_runs/briefing_asset_class_audit.md`. Source consensus: `swarm_runs/20260503T132558Z/CONSENSUS.md`. Forward-edge data: `reports/forward_edge_audit_2026-05-02.md`. Tier framework: `reports/HEDGE_FUND_AUDIT_REPORT_2026_05_02.md`.

| Persona | File | One-line description | When to invoke |
|---|---|---|---|
| equity-specialist | `equity_specialist.md` | US single-stock RS-breakout / vol-contraction / factor-momentum reviewer. | Single-name US equity picks, factor exposure changes, anything touching `asset_class_health.EQUITY` (PF 1.41 / WR 52.9% / n=420, T2-candidate). |
| crypto-specialist | `crypto_specialist.md` | Sentiment-regime + ATR-percentile + mutated-MACD/RSI gatekeeper; volume-concentration auditor. | All CRYPTO picks, source-system audits, anything touching `asset_class_health.CRYPTO` (PF 1.24 / WR 44.6% / n=8188, sub-T2 from volume dilution). |
| forex-specialist | `forex_specialist.md` | FOREX rescue-protocol owner; mutate-before-kill enforcer; JPY-cross gate steward. | All FX picks, JPY-cross routing, carry/term-structure proposals, anything touching `asset_class_health.FOREX` (PF 0.27 / WR 46.4% / n=1169, genuinely sub-floor). |
| commodity-specialist | `commodity_specialist.md` | COT-commercial + term-structure futures gatekeeper. | All futures picks (GC=F, SI=F, HG=F, CT=F, KC=F, ZC=F, etc.), anything touching `asset_class_health.COMMODITY` (PF 1.78 / WR 46.9% / n=750, meets T2 PF). |
| etf-specialist | `etf_specialist.md` | Sector-rotation + intermarket-flow reviewer; charter-floor (n<100) escalator. | Sector / thematic ETF picks (XLK, XLE, IWM, MTUM, RSP), anything touching `asset_class_health.ETF` (PF 1.24 / WR 55.2% / n=87 — still below charter floor, but 30d window is best in system). |
| bond-specialist | `bond_specialist.md` | Thin-sample steward; merge-to-ETF default; documents the DeepSeek/xAI dissent (DeepSeek "merge until n>=100" wins). | Treasury futures, yield-curve trades, anything touching `asset_class_health.BOND` (n=18, thin_sample). Default action: route to ETF. |

## Cross-cutting protocol references

- Mutate-before-kill: `docs/MUTATION_THREE_AXIS_PROTOCOL.md` and `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md`.
- Resolver-v2 thresholds: CRYPTO 0.1bp / non-crypto 5bp (`alpha_engine/outcome_resolver.py:115-126`).
- Concentration cap: 15% per strategy (20% for ETF) of asset-class volume, enforced at execution layer.
- Forward-edge gates: after-cost mean PnL > 0 AND Wilson 95% LB on WR >= 50% AND n>=10. Currently 5 strategies system-wide pass both.
- Tier framework: T1 = PF>2 / WR>55 / MDD<10; T2 = PF>1.5 / WR>50 / MDD<20; T3 = PF>1.2 / WR>48 / MDD<30. Charter floor n>=100 for any tier verdict.
