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
