# Multi-Agent Integration Consensus — 2026-04-21

**Inputs:** Codebuff (C1), Cursor (C2), ChatGPT (C3), Roocode (C4), Gemini Antigravity (C5) across 9 tools.

## 1. Nine-Tool Scoring Matrix

| Tool | C1 Codebuff | C2 Cursor | C3 ChatGPT | C4 Roocode | C5 Gemini | Agreement (0-5) | Consensus verdict |
|---|---|---|---|---|---|---|---|
| **OpenBB** | Implement | Optional/thin | Thin sidecar (shipped fix) | Mass-migrate 316 files | Not prioritized | **3** | Implement as **thin optional provider**, reject mass migration |
| **vectorbt** | Implement (CI done) | Research-only, don't replace | Thin bridge | "50% speedup" mass adopt | Skip — Numba JIT instead | **1** | **Contested.** Keep as research-only; Numba on existing engine is the cheaper win |
| **FinGPT** | Implement | Single feature only | Feature contract next | (in plan docs) | #2 priority (non-crypto) | **4** | **Implement as one feature** (hosted/pinned small model), not a platform |
| **Freqtrade** | (via CCXT) | Defer | Webhook sink logical | In plan | Adaptive ML (FreqAI-style) #3 | **3** | Webhook sink + FreqAI-style adaptive retrain; no full bot migration |
| **Hummingbot** | Implement MM | Skip unless MM | JSON export shipped | In plan | **Skip (no MM need)** | **4** | **Keep only the sidecar JSON export already shipped; skip MM** |
| **NautilusTrader** | Implement | Defer / single stack | One isolated adapter max | In plan | **Skip — overkill** | **4** | **Defer.** At most one isolated execution-adapter pilot |
| **QuantConnect LEAN** | (not prioritized) | Skip for prod | One benchmark strategy max | In plan | Not prioritized | **4** | **Defer.** Optional single benchmark, not infra |
| **FinRL** | Implement | **Skip — against project decision** | Not prioritized | In plan | **#4 revive rl_agent** | **1** | **Contested.** Project evidence kills revival (see §4) |
| **AlphaCartel** | — | — | — | — | **Skip — scam** | **1 / unscored** | **Skip by default** until verified |

Legend: 5=all agree, 3=majority+dissent, 1=hotly contested.

## 2. Strongest Consensus (4+ agents agree)

- **Skip Hummingbot market-making** (C2+C3+C5 explicit; C4 plan-only; only C1 dissents). Keep the JSON sidecar C3 already shipped — no MM loop.
- **Defer NautilusTrader / LEAN full adoption.** At most one isolated pilot (C3's framing).
- **FinGPT as a single feature, not a platform.** C2/C3/C5 converge; C1 over-scopes.
- **OpenBB only as a thin optional provider.** C2+C3+C5 align; reject C4's 316-file migration.

## 3. Contested Calls

### vectorbt (agreement 1)
- C1 shipped CI; C4 claims "50% speedup"; C2 says research-only; **C5 says skip, Numba JIT on `alpha_engine/vectorized_backtest.py` gives 10-50x for 1 day of work.**
- **Most defensible: C5 + C2.** Project evidence: `vectorized_backtest.py` already exists and is the hot path. A Numba `@njit` pass on the inner loop dominates any vectorbt rewrite on both effort and speedup. Keep vectorbt as an optional research sweep tool; do not migrate production.

### FinRL / rl_agent revival (agreement 1)
- C5 wants ensemble PPO+A2C+DDPG; C2 says this contradicts project decisions; C1 would implement.
- **Most defensible: C2.** Evidence in `alpha_engine/data/ml_integration_report.md` line 74: *"Verdict: NOT RECOMMENDED NOW … RL training needs millions of steps … could NOT work in our GitHub Actions pipeline."* Evidence in `rl_agent/DEPRECATED.md` (2026-03-16): workflow disabled via `if: false`, removed from `cross_aggregation/aggregator.py`, stale picks were polluting consensus. **Reviving it reintroduces the exact pollution that got it killed 5 weeks ago.**

## 4. Red Flags

- **AlphaCartel:** Only C5 weighed in ("scam"). No agent cited a source. **Action: skip by default.** Before any integration, verify: (a) is there a real repo/company, (b) any security audits, (c) on-chain or SEC-registered, (d) community reports. Until then treat as untrusted.
- **FinRL revival — killed by project evidence.** `ml_integration_report.md:74` + `rl_agent/DEPRECATED.md` together make Gemini's #4 a regression. If anything, the right RL work is **offline portfolio sizing research only**, not reviving the deprecated agent.
- **Roocode's "316 files need migration to OpenBB":** Overreach. The project uses a multi-source failover chain (Binance mirrors -> CoinGecko -> KuCoin -> CryptoCompare) per `CLAUDE.md` API Failover Rule. Replacing 316 call sites with a single OpenBB dependency **removes** the failover that was explicitly mandated. Reject as written. The right shape is C3's thin provider behind the existing failover interface.

## 5. Pragmatic Recommendation — This Week

Ranked by (value x consensus / effort):

1. **Numba JIT on `alpha_engine/vectorized_backtest.py`** — 1 day, 10-50x backtest speedup, no new deps, no CI pressure. (C5; implicit C2 "don't replace until PRO-scale".)
2. **Ship FinGPT as ONE feature** via hosted inference or a pinned small model; wire it into non-crypto sentiment scoring only. One feature contract, not a platform. (C2+C3+C5.)
3. **Keep OpenBB as the thin optional provider C3 already fixed** — behind the existing failover chain, not replacing it. Add one test. (C2+C3.)
4. **Keep Hummingbot JSON sidecar export** (C3's shipped work). No MM loop, no bot. (C2+C3+C5.)
5. **Freqtrade FreqAI-style adaptive retrain pattern** — borrow the *idea* (rolling window retrain on closed trades) into existing ML, do **not** adopt the bot. (C3+C5.)

### Don't Do
- **Don't revive `rl_agent/`** — violates `DEPRECATED.md` and `ml_integration_report.md`.
- **Don't mass-migrate 316 files to OpenBB** — breaks mandated API failover.
- **Don't replace `vectorized_backtest.py` with vectorbt** — Numba is cheaper and keeps the engine.
- **Don't pilot NautilusTrader / LEAN / Hummingbot MM this week** — no execution-stack need established.
- **Don't touch AlphaCartel** until provenance is verified.

## 6. Evidence Cited
- `alpha_engine/data/ml_integration_report.md` (RL deferred; no PyTorch/TF in requirements.txt)
- `rl_agent/DEPRECATED.md` (2026-03-16, workflow disabled, removed from aggregator)
- `alpha_engine/vectorized_backtest.py` (existing hot path — Numba target)
- `CLAUDE.md` API Failover Rule (3+ endpoint fallback mandated)
- `requirements.txt` (no openbb, vectorbt, torch, tensorflow present)
- `TRADING_TOOLS_INTEGRATION_PLAN.md`, `TRADING_TOOLS_INTEGRATION_README.md` (Roocode plan docs)
