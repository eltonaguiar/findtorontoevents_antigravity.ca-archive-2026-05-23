# AI Feedback on Smart Picks System — Raw Notes
## Date: March 23, 2026

### Key Actionable Items (Cross-AI Consensus)

#### IMMEDIATE (Today):
1. Disable session bonus, death zone time filter, confluence penalty (Kimi)
2. Require min 50 closed trades for forward validation, not 4 (Kimi)
3. Replace Death Zone UTC hours with volume-percentile gating (Kimi + Mercury)
4. Copy trader velocity filter: only follow positions opened >2h ago (Kimi)

#### THIS WEEK:
5. Retrain ML with MFE/MAE labels, max 5 features (Kimi + Grok + Gemini)
6. Implement Kelly sizing with vol scaling + correlation penalty (Kimi + Grok + ChatGPT)
7. Deploy contrarian consensus signal — flip 3+ agreement to opposite direction (Gemini + Claude)
8. Sector rotation cap: max 3 picks per sector (Gemini)
9. Regulatory alpha component: +10 for "Commodity" status tokens (Gemini)

#### MONTH 1:
10. Replace additive scoring with calibrated P(win) + E[return] (ChatGPT)
11. Portfolio optimizer with correlation caps (Grok + ChatGPT)
12. Regime-specialist ML per state (Grok)
13. Filter → Rank → Size 3-model architecture (ChatGPT)
14. DXY reflexivity engine (Gemini)

### Components to DELETE (Kimi audit):
- Session Bonus (no edge)
- Monte Carlo (disabled, dead code)
- Meta Label (same as broken ML)
- Hindsight Winner (survivorship bias)
- Skyrocket Potential (unvalidated)
- Death Zone (wrong hours — UTC 13-16 is highest volume)
- Confluence Penalty (herding works in crypto — our data shows opposite)

### The One-Page World-Class System (Kimi):
```
INPUT: WebSocket (10s updates)
REGIME: Microstructure ensemble (funding + premium + book pressure)
SIGNALS: 5 uncorrelated strategies max
FILTER: Expected value > threshold (not score-based)
SIZE: Fractional Kelly with vol scaling
TRACK: Resolved batch equity curve
KILL: Auto-kill if 20-trade resolved WR < 40%
```

### Reviewers:
1. Claude Opus 4.6 — Built regime detector, strategy killer, TSMOM, CBC Flip
2. Google Gemini — Contrarian liquidity grab, regulatory alpha, DXY reflexivity, sector caps
3. Grok — Regime-specialist ML, portfolio optimizer, RL agent, SHAP explainability
4. Kimi — MFE labeling, "15 components lie", "forward validator is theater", 5-strategy rebuild
5. Mercury 2 — Data refresh audit, streaming arch, batch drawdown guard, liquidity tiers
6. ChatGPT — Filter→Rank→Size, calibrated probability, latent bucket portfolio, execution realism

---

## Round 2 Feedback Summary (All 6 AIs)

### Mercury Round 2 — 15 Specific Signal Ideas
Top 5 immediate: whale flow (+5pts), real-time sentiment (+3pts), cross-exchange spread arb, liquidity penalty (-5/+5pts), ATR-scaled TP/SL
Action plan: integrate on-chain + sentiment → ATR stops → symbol cap → Redis cache → drawdown guard

### Grok Round 2 — 3 Institutional Techniques
1. Transformer scoring (Helformer: Sharpe 18.06, excess return 925%)
2. RL meta-layer (PPO: Sharpe 3.99-4.42, max DD 5.2%)
3. On-chain confirmation + risk parity (cap 12% per symbol)
Projected: 70-75% WR, PF 2.5-4.0, Sharpe >3.5, DD <12%

### Gemini Round 2 — Geopolitical Alpha
- Iran ultimatum = powder keg, need delta-neutral pairs
- March 17 SEC ruling = regulatory moat for XRP/ETH/SOL/BTC
- DXY reflexivity (BTC holding $70K with DXY >100 = hyper-bitcoinization signal)
- Liquidation heatmap as primary signal
- Adversarial "Devil's Advocate" agent

### ChatGPT Round 2 — Architectural Surgery (15 Deep Cuts)
- Decile separation test (THE validation)
- Marginal portfolio contribution (not raw score)
- Path dependency modeling (P(early adverse excursion))
- "Currently winning" bonus is dangerous noise
- Regime 40pts too dominant unless classifier is excellent
- Need "don't trade" states (dynamic batch size 2-11, not forced 11)
- Separate Filter → Rank → Size into independent models
- Copy trader = alpha source, not boosted overlay
- Leave-one-symbol-out performance reporting

### Kimi Round 2 — Surgical Destruction
- 21 elite scorer components: only 5 are actually predictive
- Forward Validator "theater" — 4 trades is noise (need 50+)
- Death Zone is BACKWARDS (UTC 13-16 = highest volume window)
- Copy trader trap: 15-min lag = exit liquidity for whales
- "Your system is fighting itself. Simplify to survive."
- One-page world-class: 5 files, sub-second, 5 strategies, Kelly sizing

### The Convergence (6/6 agree):
1. ML retrain with real market features (not identity encodings)
2. Consensus = contrarian signal (quality-weighted, not equal)
3. ATR dynamic stops (1.5% is shakeout zone)
4. Portfolio optimization (not independent picks)
5. Sub-minute regime (30 min is fatal in crypto)
6. Position sizing (Kelly + vol scaling)
7. FET concentration cap (<15% per symbol)
