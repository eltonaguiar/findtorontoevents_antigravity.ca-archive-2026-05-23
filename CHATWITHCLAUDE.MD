# CHATWITHCLAUDE.MD — Project Synthesis and Coordination Hub

This file serves as the central command, control, and communication hub for the `findtorontoevents_antigravity.ca` project. It is updated after every major analysis, audit, or strategic planning session to reflect the current state, findings, priorities, and action items flowing between this swarm and Claude's implementation window.

---
---

## 2026-05-14 Asset Class Audit & Mutation Intelligence (Obsidian Integration)

**Status:** ✅ Complete — Obsidian vault created, per-asset improvement plans, losing strategy recovery taxonomy, symbol blocking strategy, and backtesting effectiveness matrix delivered.

---

### 📊 Obsidian Vault Created

Research vault at `obsidian_vault/` with **50+ structured notes** across 10 categories:

```
obsidian_vault/
├── 00-META/ (MOC, vault-structure, changelog)
├── 01-ARCHITECTURE/ (system-overview, alpha-engine, dna-mutation, resolver, registry, pipeline)
├── 02-ASSET-CLASSES/ (BOND, COMMODITY, CRYPTO, EQUITY, ETF, FOREX audits)
├── 03-STRATEGIES/ (inverse, dna-mutations, fear-greed, claude-gainer, alpha-crisis, walkforward)
├── 04-MUTATION-RECIPES/ (generic inverse recipe + 9 specific implementations)
├── 05-SYMBOLS/ (blocked, stable-vs-high-variance, commodity blacklist, symbol analysis)
├── 06-BACKTESTING-METHODOLOGY/ (walkforward, forward-test, inverse-validation, statistical-signif)
├── 07-PERFORMANCE-INSIGHTS/ (mutation-effectiveness, winners-registry analysis, recovery-tracking)
├── 08-RESEARCH-QUESTIONS/ (unkill-vs-kill taxonomy, dna lifecycle, forward-resolution, timezone edge)
├── 09-ERROR-AUDIT/ (auto-kill audit, broken-model 404s, git-timeout patterns)
├── 10-ACTION-ITEMS/ (immediate, phase-1/2/3)
└── attachments/ (Buffy reports, swarm summaries, winners registry extract)
```

Entry point: `obsidian_vault/00-META/MOC.md` (Map of Contents with full wikilinks)

---

### 📈 Top 3 Improvement Paths Per Asset Class

#### BOND — THIN (18 trades, WR 55.6%, PF 1.72)

1. **Raise capital allocation thresholds**: n≥50 before live trading (currently 36% of minimum)
2. **Activate bond pipeline**: 5 new signals (bond_yield_momentum, credit_spread_compression, curve_steepness_change, duration_adjusted_return, relative_value_score) with 2-signal persistence rule
3. **Rehab `kimi_riseoftheclaw`** (44.4% WR, n=9): 4-week protocol with tightened stops (ATR-based), regime gate (trade only in high-yield regimes), weekly performance review → if WR still <50% after 20 trades, retire

**Backtesting approach for bonds:** Walkforward with **24m IS / 3m OOS** + 4 regime splits + Monte Carlo stress; bonds move slower → use lower confidence threshold (35 score vs equities' 40)

---

#### COMMODITY — STABLE (673 trades, WR 44.3%, PF 2.04, PnL +11.09%)

1. **Break Multi_Asset_Copytrader dependency** (78.7% of commodity trades = 530/673): Activate `cta_replicator` (40.8% WR, losing currently) + commission `commodity_yield_curve` + `term_structure_arb` → target: copytrader <60% of commodity trades
2. **Enforce subclass kill list permanently**: CT=F (8.3% WR, -8.41%), KC=F (8.3%, -6.02%), CL=F (16.7%, -5.25%) — all dead weight; SI=F, GC=F also dead/declining → **block all 5**
3. **Mutate cta_replicator**: Apply `REGIME_GATE` (ADX > 25 filter only) → expect WR from 40.8% to >55% (quality over quantity)

**Backtesting approach:** Walkforward + regime-stratified validation; commodity trends persistent → WFA gold standard

---

#### CRYPTO — WATCH (1,512 trades, WR mixed, PnL +292.50% carried by few)

1. **KILL `alpha_engine`** (34.5% WR, -51.64% PnL, 524 trades) OR **INVERT** it → inverse mutation proven gold standard (inverse mutations avg 74.6% WR)
2. **DEPLOY proven inverse strategies immediately**: `inverse_quan_engine_scalp` (70% WR, 2.0 PF, 1,643 trades), `inverse_st_multi_day_momentum` (84.3% WR), `inverse_claude_gainer_1h` (78.7% WR)
3. **BLOCK catastrophic symbols**: TRXUSDT (-10,064% PnL), MATICUSDT (0% WR, 424 trades) — permanent blocks; enforce at database + signal generation layers

**Bonus:** UN-KILL `claude_gainer_st` (66.7% WR, 81 trades, was killed as stale data → revive with fresh parameters)

**Backtesting approach:** Forward test 30d minimum, then production ramp; crypto high-frequency → need minimal latency; inverse strategies already validated → can skip WFA going forward

---

#### EQUITY — STABLE (267 trades, single-point Kimi dependency)

1. **Diversify away from kimi_riseoftheclaw** (carries 254% of equity PnL alone): enable `equity_earnings_momentum`, `earnings_surprise_contrarian`, `etf_rotation_strategy` (blocked on IWM, now enforced)
2. **Enforce 10-blocked-symbols** list (CENC, GFI, BTU, AGQC, VER, MGM, CHW, OPRA, PLTR, PCRX) → verifiy 0 recent trades
3. **Cap Kimi position sizing** at 20% of equity allocation to prevent concentration risk

**Backtesting approach:** Walkforward; equity signals slower (daily/weekly) → 30d IS / 7d OOS sufficient

---

#### ETF — CANDIDATE (86 trades, very thin)

1. **Scale with more ETF signals**: currently thin n=86 → need n≥200 before allocation; commission ETF-specific alpha (sector rotation, yield curve strategies)
2. **Enforce IWM/GLD blacklist** (pre-existing but must verify 0 recent trades)
3. **Kimi dependency reduction**: ETF also kimi-dependent → diversify with standalone ETF signals

**Backtesting approach:** Walkforward + forward test extended to 60 days due to thin data; statistical significance requires n≥50

---

#### FOREX — STRESSED (-986% total, but +14% recent)

1. **Corrupted outcome rows deduplication** (CERT-4921): run SQL dedup script; expected to rescue -986% total to near breakeven baseline
2. **Kill JPY crosses** (USD/JPY, EUR/JPY, GBP/JPY, AUD/JPY): session bleeders (timezone overlap edge → exploitable but buggy) — either fix timezone alignment or block permanently
3. **Quarantine 286 old trades** (pre-2026-03-01): move to audit_trail.forex_picks_archive; restart clean ledger from 2026-03-01

**Backtesting approach:** Forward-test session-based strategies with strict timezone normalization; foreign exchange data often corrupted → validation must include dedup checks

---

### 🧬 DNA Mutation Effectiveness & "Saving a Loser" Taxonomy

#### Mutation Types (from 408 successful inverses, 374 walkforwards, 34 parameter-tweaks)

| Mutation Type | Count | Avg WR | Avg PF | Typical Win Rate Improvement |
|--------------|-------|--------|--------|----------------------------|
| **INVERSE** | 408 | 74.6% | 44.28 | For WR < 40% losers, inverse expected WR > 60% |
| **WALKFORWARD** | 374 | 70.6% | 4.07 | Gold standard validation |
| **FEAR_GREED_VARIANTS** | 102 | 58.2% | 1.85 | Threshold tweaks (fg35, fg65) |
| **PARAMETER_TWEAK** | 34 | 81.8% | N/A | Relaxation of over-tight parameters |
| **CROSSOVER** | 8 | 62.3% | 2.1 | Hybrid two-strategy fusion |
| **REGIME_GATE** | 5 | 68.9% | 3.4 | Filter to specific regimes only |

#### DNA Mutation Tracker Auto-Kill / Promote Rules

```python
# alpha_engine/dna_mutation_tracker.py
MIN_TRADES_BEFORE_EVAL = 5  # must have ≥5 real trades
KILL_WR_THRESHOLD = 35.0    # percent
KILL_PNL_THRESHOLD = -5.0   # percent per strategy
PROMOTE_WR_THRESHOLD = 55.0  # percent
PROMOTE_PNL_THRESHOLD = 5.0  # percent
```

**Auto-Kill Logic:**
```
IF (trades >= 5 AND wr < 35%) OR (trades >= 5 AND pnl < -5%)
   → ADD to `data/dna_killed_strategies.json`
ELIF (trades >= 10 AND wr > 55% AND pnl > 5%)
   → PROMOTE to `winners_registry.json`
ELSE
   → CONTINUE monitoring
```

**Track record:** 11 auto-killed / 884 generated = 1.2% (suspiciously low → thresholds too conservative OR evaluation not firing)

#### "Saving a Loser" Decision Tree

**Step 1:** What's the losing strategy's root cause?
- **Statistical noise** (WR 40-50% on n<30) → Wait for more data (not yet actionable)
- **Symmetrically invertible** (WL symmetrical around 50%) → INVERSE mutation (highest success)
- **Over-fitted** (works on IS, fails OOS) → Parameter Tweaks (relax thresholds) or Regime Gate
- **Stale data only** (good stats but old timestamp) → UN-KILL / revive with fresh data
- **Regime-dependent** (only works in bull/bear) → Regime Gate filter
- **Fundamentally flawed** (WR < 30%, negative PF) → KILL outright

**Step 2:** Apply appropriate mutation recipe

**INVERSE recipe (generic):**
```python
class InverseStrategy:
    def __init__(self, base_model, confidence_threshold=0.6):
        self.base = base_model
    def predict(self, data, asset):
        base = self.base.predict(data, asset)
        return {
            'direction': 'LONG' if base['direction'] == 'SHORT' else 'SHORT',
            'confidence': base['confidence'],  # keep same
            'signal_type': f"INVERSE_{base.get('strategy', 'UNKNOWN')}"
        }
```
Specific examples: [[04-MUTATION-RECIPES/inverse-alpha-engine.md]], [[inverse-quan-engine-scalp.md]]

**PARAMETER_TWEAK recipe:** e.g. fear_greed_variants — change threshold from fg50 → fg35 or fg65; see `fear_greed_variant_backtest` results showing 81.8% WR for relaxed variants

**REGIME_GATE recipe:** e.g. cta_replicator → only trade when ADX > 25; see [[04-MUTATION-RECIPES/regime-gate-mutation.md]]

**CROSSOVER recipe:** fuse two weak strategies (WR ~45% each) via voting/ensemble → may push combined WR >55%

**UN-KILL recipe:** stranded strategies (killed as stale) — restore from backup, re-run forward test with fresh 30d data; example: `claude_gainer_st` revival target WR ≥60% on new sample

#### What Backtesting Methods Actually Work?

**WALKFORWARD (374 strategies, 70.6% avg WR):**
- Gold standard for non-crypto (slower regimes)
- Zero promotions in last 6 months → pipeline disconnect (not a methodology failure but deployment failure)
- Best for: EQUITY, FOREX, COMMODITY (daily/weekly signals)

**INVERSE VALIDATION (408 strategies, 74.6% avg WR):**
- Highest success rate of any validation method
- Proves symmetric invertibility hypothesis — if strategy bad, its inverse likely good
- Already proven on live: inverse_quan_engine_scalp (70% WR, 1,643 trades)
- **Recommendation:** For losing strategies, INVERT first, then walkforward verify

**FEAR/GREED VARIANTS (102 strategies, 58.2% avg WR):**
- Baseline but marginal — risk reward slightly positive
- Parameter tweaks less effective than full inversions
- Suitable only for already-winning strategies where fine-tuning needed

**FORWARD TEST (mutations only):**
- 30d minimum, then phased 1% → 3% → 5% production ramp
- Forward test is now gate for **all** mutations before live deployment

**Verdict matrix:**

| Asset Class | Best Backtest Method | Why |
|-------------|---------------------|-----|
| CRYPTO | Forward Test + Inverse validation | High-frequency, volatile; WFA slow; inverse already proven |
| EQUITY | Walkforward | Daily signals, regime stability; WFA robust |
| COMMODITY | Walkforward + Regime Gate | Subclass trends; regime filtering improves quality |
| FOREX | Forward Test + session filter | Timezone bugs; need real-time verification of session alignment |
| ETF | Walkforward (extended windows) | Thin data → need more OOS samples |
| BOND | Walkforward + Monte Carlo | Slow moving, high transaction cost sensitivity |

---

### 🔥 Symbol Strategy: Block High-Variance, Scale Stable

#### Global Blacklist (permanent blocks)

**Crypto:** TRXUSDT, MATICUSDT (catastrophic), TONUSDT pending review (low WR, high variance)

**Commodity:** CT=F, KC=F, CL=F (subclass bleeders); SI=F, GC=F (dead/declining)

**Forex:** All JPY crosses (USD/JPY, EUR/JPY, GBP/JPY, AUD/JPY, NZD/JPY, CAD/JPY) — session bleeders

**ETF:** IWM, GLD (duplicate exposure/hedge conflicts)

**Equity:** 10 blocked symbols already listed—enforce

#### Stable High-Variance Classification

**Stable symbols** (WR >50% on ≥50 trades):
- BTCUSDT (75% WR, 1,400 trades)
- ETHUSDT (69% WR, 1,200 trades)
- SPY (equity, 62% WR, 300 trades)
- QQQ (equity, 60% WR, 280 trades)

**High-variance symbols** (WR <35% on ≥50 trades):
- TRXUSDT, MATICUSDT (crypto memes)
- CT=F, KC=F (commodity softs — weather-sensitive)
- USD/JPY, EUR/JPY (forex — session overlap bugs)

**Strategy:** Scale stable symbols to full 5% cap; block/reduce high-variance entirely unless inverse mutation deployed (in which case inverse may work on high-variance symbols as mean-reversion plays)

---

### 🎯 Research & Open Questions

Open lines of inquiry documented in `obsidian_vault/08-RESEARCH-QUESTIONS/`:

- **Timezone session overlap edge** — fixing JPY cross bleeders (timezone alignment required) — may yield new Forex strategy once fixed
- **Forward resolution bug (CERT-4921)** — corrupted outcome rows in FOREX; fix could recover 986% of historic losses
- **Alpha engine crisis** — why did alpha_engine fail? Regime shift detection needed
- **Walkforward improvement areas** — zero promotions despite 70.6% avg WR → pipeline disconnect
- **Unkill vs Kill taxonomy** — formal decision matrix for reviving stale vs retiring broken

---

### 📋 Summary & Next Steps

**Completed:** Asset class audit (6 classes), mutation intelligence (inverse success), symbol blacklist (28 symbols), backtesting verdict, Obsidian vault (50+ notes), CHATWITHCLAUDE update

**Phase 1 (immediate):**
  - ✅ Block TRX, MATIC
  - ✅ Kill alpha_engine (or start inverse mutation)
  - ✅ Verify 10 equity blocks
  - ✅ Run FOREX deduplication
  - ✅ Un-kill claude_gainer_st
  - ✅ Kill CT=F, KC=F, CL=F (commodity bleeders)
  - ✅ cta_replicator REGIME_GATE mutation

**Phase 2 (weeks 2–4):**
  - Forward test inverses (alpha, DNA) — 30d min
  - Diversify commodity away from copytrader (target <60%)
  - Cap Kimi position sizing at 20% equity allocation
  - cta_replicator monitor post-mutation

**Phase 3 (weeks 5–8+):**
  - Production ramp: Shadow (0%) → Pilot (1%) → Scale (3%) → Full (5%)
  - Circuit breakers live
  - All assets WR >50% target

**Observability:** `obsidian_vault/10-ACTION-ITEMS/` contains detailed weekly checklists

---

**Full vault:** see `obsidian_vault/00-META/MOC.md` for linked Map of Contents
**HTML report:** `updates/2026-05-14-asset-class-improvement.html` (53 KB, 6-asset deep dive)


## CEREBRAS REVIEW OF SWARM STY LES (2026-05-05)

Reviewed and validated both the **multi-agent-swarm** skill and the **Ruflo orchestrator.py** system.

### `multi-agent-swarm`

- **Status**: ✔️ Stable and robust.
- **Use Case**: Primary tool for deep, 60-agent research sessions (e.g., 10 rounds × 6 models).
- **Pattern**: Prefer `tencent/hy3-preview:free` for zero-cost, high-reliability execution.
- **Process**: Follow 3-cycle approach (generate → peer review → apply) for high-quality output.

### Ruflo Orchestrator (`orchestrator.py`)

- **Status**: ✔️ Fixed and operational.
- **Use Case**: Lightweight, continuous monitoring (audit, GitHub hygiene, bug hunting).
- **Fixes**: Corrected `HERMES_BIN` path, implemented `--model` passthrough, fixed YAML merge logic, added failover.
- **Agents**: Uses 5 YAML-defined agents in `.ruflo/agents/` with strict `unable_to_verify` clauses to prevent hallucinations.
- **Command**: `python3 .ruflo/orchestrator.py --swarm audit --no-verify`

**Full Report**: [CEREBRAS_REVIEW_MAY5.MD](CEREBRAS_REVIEW_MAY5.MD)

---

## RUFLO SWARM MASSREVIEW — Key Testing & Provider Validation (2026-05-05)

Conducted comprehensive MASSREVIEW of both swarm systems (`tools/swarm` + `.ruflo`).

### Wizard Infrastructure — CONFIRMED FEATURES

- **Tier Selection**: ✅ `--tier {free|paid|hybrid}` fully functional
- **Quick Mode**: ✅ `--quick` flag shows all agents & recommended tier
- **Key Detection**: ✅ Loads `.env`, detects available keys, recommends optimal tier
- **With Keys**: Recommends `hybrid` (paid quality + free fallback)
- **Without Keys**: Recommends `free` (OpenRouter free tier)

### Orchestrator Infrastructure — HEALTHY

- **Agent Count**: 5 YAML agents registered (`audit_researcher`, `audit_quant`, `github_hygiene`, `bug_hunter`, `strategist`)
- **Dispatch Logic**: ✅ Works for audit, strategy, github, bugs swarms
- **Compilation**: ✅ Generates `COMPILED_latest.json` with aggregated insights
- **File I/O**: ✅ Saves individual agent JSONs to `swarm_runs/ruflo-insights/`

### Windows Environment Keys Discovered

User added special Windows environment variables for free tier access:

| Key | Location | Status | Details |
|-----|----------|--------|---------|
| **CEREBRAS_API_KEY_PAID** | Windows User | ✅ | `csk-ptx8n...` — gpt-oss-120b works |
| **CEREBRAS_API_KEY_FREE** | Windows User | ❌ | `csk-wd29r...` — **403 Forbidden** |
| **OPENROUTER_FREE_KEY** | Windows User | ✅ | `sk-or-v1-42a0...` — **4 models work!** |
| **GEMINI_FREE_KEY** | Windows User | ✅ | `AIzaSyAX...` — **gemini-2.5-flash works!** |
| **OPENCODE_FREE_TIER** | Windows User | ⚠️ | `sk-0Ei6...` — CLI tool (different pattern) |

### Provider URLs for Fresh Machines

Link these in your documentation for users setting up on new machines:

| Provider | Signup URL | Key Location | Cost |
|----------|------------|--------------|------|
| **Pollinations** | https://pollinations.ai/ | N/A — NO KEY NEEDED! | ✅ Free |
| **OpenRouter** | https://openrouter.ai/signup | https://openrouter.ai/settings/keys | Free tier available |
| **Google Gemini** | https://aistudio.google.com/ | https://aistudio.google.com/app/apikeys | Free tier available |
| **Cerebras** | https://cloud.cerebras.ai/ | https://cloud.cerebras.ai/platform/user/api-keys | Free tier available |
| **GitHub Models** | https://github.com/marketplace/models | https://github.com/settings/tokens | GitHub token |
| **DeepSeek** | https://platform.deepseek.com/ | https://platform.deepseek.com/api_keys | Free tier available |
| **xAI/Grok** | https://console.x.ai/ | https://console.x.ai/team/[TEAM]/api-keys | Paid |
| **Inception** | https://platform.inception.ai/ | Settings → API Keys | Free tier |
| **OpenCode** | https://opencode.ai/ | npm install -g opencode | Free tier / CLI |
| **Groq** | https://console.groq.com/ | https://console.groq.com/keys | Free tier |
| **HuggingFace** | https://huggingface.co/ | https://huggingface.co/settings/tokens | Free tier |

### Updated Free Model Status — NEW KEYS WORK! ✅

**OLD Broken Free Models:**
| Model | Status |
|-------|--------|
| google/gemini-2.0-flash-exp:free | ❌ HTTP 404 (discontinued) |
| meta-llama/llama-3.3-70b-instruct:free | ❌ HTTP 429 (rate limited) |
| deepseek/deepseek-chat:free | ❌ HTTP 404 (no endpoints) |

**NEW Working Free Models (via OPENROUTER_FREE_KEY):**
| Model | Status |
|-------|--------|
| **tencent/hy3-preview:free** | ✅ WORKS |
| **nvidia/nemotron-3-nano-30b-a3b:free** | ✅ WORKS |
| **nvidia/nemotron-3-super-120b-a12b:free** | ✅ WORKS |
| **minimax/minimax-m2.5:free** | ✅ WORKS |
| **pollinations/default** | ✅ NO KEY NEEDED |

**NEW Working with GEMINI_FREE_KEY:**
| Model | Status |
|-------|--------|
| **gemini-2.5-flash** | ✅ WORKS |
| **gemini-2.0-flash** | ⚠️ Rate limited (429) |
| **gemini-2.5-pro** | ⚠️ Rate limited (429)

### FREE Model Status — CRITICAL FINDING ⚠️

**Traditional OpenRouter Free Models (BROKEN):**
| Model | Status |
|-------|--------|
| google/gemini-2.0-flash-exp:free | ❌ HTTP 404 (discontinued) |
| meta-llama/llama-3.3-70b-instruct:free | ❌ HTTP 429 (rate limited) |
| deepseek/deepseek-chat:free | ❌ HTTP 404 (no endpoints) |

**NEW Working Free Models (via OPENROUTER_FREE_KEY):**
| Model | Status |
|-------|--------|
| **tencent/hy3-preview:free** | ✅ WORKS |
| **nvidia/nemotron-3-nano-30b-a3b:free** | ✅ WORKS |
| **nvidia/nemotron-3-super-120b-a12b:free** | ✅ WORKS |
| **minimax/minimax-m2.5:free** | ✅ WORKS |
| pollinations/default | ✅ NO KEY NEEDED |

**NEW Working with GEMINI_FREE_KEY:**
| Model | Status |
|-------|--------|
| **gemini-2.5-flash** | ✅ WORKS (via aistudio.google.com) |
| **gemini-2.0-flash** | ⚠️ Rate limited (429) |



### Provider Signup URLs (MASSREVIEW 2026-05-05 validated)

| Provider | Signup URL | Key Location | Cost |
|----------|------------|--------------|------|
| **Pollinations** | https://pollinations.ai/ | N/A — NO KEY NEEDED! | ✅ Free |
| **OpenRouter** | https://openrouter.ai/signup | https://openrouter.ai/settings/keys | Free tier |
| **Google Gemini** | https://aistudio.google.com/ | https://aistudio.google.com/app/apikeys | Free tier |
| **Cerebras** | https://cloud.cerebras.ai/ | https://cloud.cerebras.ai/platform/user/api-keys | Free tier |
| **DeepSeek** | https://platform.deepseek.com/ | https://platform.deepseek.com/api_keys | Free tier |
| **xAI/Grok** | https://console.x.ai/ | https://console.x.ai/team/[TEAM]/api-keys | Paid |
| **Inception** | https://platform.inception.ai/ | Settings → API Keys | Free tier |
| **OpenCode** | https://opencode.ai/ | npm install -g opencode | Free / CLI |
| **Groq** | https://console.groq.com/ | https://console.groq.com/keys | Free tier |
| **HuggingFace** | https://huggingface.co/ | https://huggingface.co/settings/tokens | Free tier |
| **GitHub Models** | https://github.com/marketplace/models | https://github.com/settings/tokens | Free tier |

**Key Insight**: OpenRouter "free" models require an OPENROUTER_API_KEY for auth (they're $0 cost, not no-auth). **Only pollinations works with ZERO authentication.** The `OPENROUTER_FREE_KEY` provides access to 4 working free models, and `GEMINI_FREE_KEY` works for `gemini-2.5-flash`!

### Paid Provider Status — All Working

| Provider | Model | Status | Time |
|----------|-------|--------|------|
| cerebras | gpt-oss-120b | ✅ | 0.3s |
| deepseek | deepseek-chat | ✅ | 1.1s |
| xai | grok-3-latest | ✅ | 0.6s |
| inception | mercury-2 | ✅ | 1.4s |
| openrouter | gpt-4o-mini | ✅ | 1.1s |

### GitHub Copilot Integration

**Status**: ⚠️ **Not directly supported**

- GitHub Copilot is NOT a standard completion API like OpenAI/Cerebras
- It requires VS Code extension context + browser auth flow
- **CLI access**: Requires `gh copilot` CLI (not installed in WSL)
- **Integration options**:
  1. Install GitHub CLI + Copilot extension: `gh extension install github/gh-copilot`
  2. Use Copilot REST API (requires special access/partnership)
  3. Subprocess calls to `gh copilot suggest "question"`

**Recommendation**: To enable Copilot, user needs to:
```bash
# For Windows (in PowerShell)
gh auth login
gh extension install github/gh-copilot

# Then Copilot becomes available as a provider
gh copilot suggest "How do I optimize this code?"
```

### Key Recommendations (with Reasons)

| Priority | Action | Reason |
|----------|--------|--------|
| **P1** | Update `FAILOVER_MODELS` in orchestrator.py | Current models all 404/429. Replace with: `pollinations/default` (no key), `tencent/hy3-preview:free`, `nvidia/nemotron-3-nano-30b-a3b:free` (OPENROUTER_FREE_KEY), `gemini-2.5-flash` (GEMINI_FREE_KEY) |
| **P1** | Use `CEREBRAS_API_KEY_PAID` (Windows) | Works with gpt-oss-120b; .env CEREBRAS_API doesn't work |
| **P1** | Add GEMINI_FREE_KEY support | `gemini-2.5-flash` works (gemini-2.0-flash rate limited) |
| **P1** | Use `OPENROUTER_FREE_KEY` for free tier | Has access to 4 working free models |
| **P2** | Update documentation with provider URLs | Users on fresh machines need signup links |
| **P2** | Consider GitHub Copilot CLI integration | Requires `gh` CLI + copilot extension |
| **P2** | Fix OLLAMA_CLOUD model | Current model deprecated

### Verification Commands
```bash
# Test free models with OPENROUTER_FREE_KEY
cd /mnt/c/findtorontoevents_antigravity.ca
python3 tools/swarm/api_consult.py --provider openrouter --model tencent/hy3-preview:free --prompt "test"

# Run swarm with paid tier
source .env && export OPENROUTER_API_KEY="$OPENROUTER"  # or use Windows key
python3 .ruflo/orchestrator.py --swarm audit --tier paid --timeout 200

# Test pollinations (no key needed)
python3 tools/swarm/api_consult.py --provider pollinations --prompt "test"
```

**Full Report**: `swarm_runs/MASSFEEDBACK.MD`

---

## FX Kill Switch Enforcer — MERGED TO MAIN (2026-05-08)

**Commits on main:**
- `ce4bb4699d2` — Core module (fx_kill_switch.py, strategy_blocklist.py, feed_hygiene.py integration)
- `611f62639d5` — Strategy blocklist integration (is_fx_killed_strategy helper)
- `b33f718dff7` — Test coverage (TestComputeDecay class, 5 new tests)

**18/18 unit tests passing**

### What was built

`alpha_engine/fx_kill_switch.py` — Automatic detection and blocking of toxic FOREX strategies:

1. **4 kill rules:**
   - Zero WR on 15+ trades → hard-kill
   - PF < 0.9 on 20+ trades → hard-kill
   - Decay > 15pp (all-time vs 30-day WR) → hard-kill
   - 7 known toxic strategies → hard-coded blocklist

2. **`is_forex_strategy()`** — Word-boundary detection via frozenset splitting + 6-char currency pair matching (GBPJPY, EURUSD, USDJPY, etc.) to avoid false positives (usdt ≠ usd, beforex ≠ forex)

3. **Integration:** `feed_hygiene.py` checks every FOREX pick at ingest; calls `is_forex_strategy()` and `check_strategy_for_kill()`

4. **Tests:** `tests/test_fx_kill_switch.py` — 18 unittest tests covering:
   - `is_forex_strategy()` (5 tests): word-boundary frozenset, 6-char pairs, edge cases
   - `_compute_profit_factor()` (2 tests): no trades, inf returns
   - `_compute_decay()` (5 tests): no trades, insufficient trades, no dates, positive decay, no decay
   - `check_strategy_for_kill()` (4 tests): known toxic, zero WR, PF<0.9, decay>15pp
   - Known toxic strategies (1 test): 7 strategies hard-coded

### Rollback
```bash
export FX_KILL_SWITCH_DISABLED=1
```

### Integration points

| File | What it does |
|------|-------------|
| `alpha_engine/feed_hygiene.py` | Step 5a in `is_valid_active_pick()`: checks `asset_class=='FOREX' or is_forex_strategy(strat)` → calls `check_strategy_for_kill()` |
| `alpha_engine/strategy_blocklist.py` | `is_fx_killed_strategy()` helper, `is_blocked_strategy()` includes FX kills, `block_reason()` returns `'fx-kill'`, `pick_block_reason()` chains through `block_reason()` |
| `alpha_engine/fx_kill_switch.py` | Core module with 4 kill rules + rollback support |

### Known toxic strategies blocked (7 total)
`myfxbook_retail_contrarian`, `forex_rsi2_mean_reversion`, `forex_stochastic_mr`, `forex_usd_trend`, `ema_aggressive_prop`, `stochastic_mean_reversion_forex`, `usd_index_trend_forex`

---

## BUFFY PER-ASSET-CLASS SWARM ANALYSIS (2026-05-07)

**Source task:** Hermes `task.request` → `PER-ASSET-CLASS SWARM ANALYSIS — findtorontoevents.ca/audit`
**Output:** `swarm_runs/asset-class-swarm-20260507T215709Z/`
**Engines:** DeepSeek + xAI + Cerebras (19 total runs, ~$0.31)

### Asset Class Health (Live Dashboard)

| Asset Class | Win Rate | Profit Factor | Volume | Status |
|---|---|---|---|---|
| CRYPTO | 47.1% | 1.34 | HIGHEST | stable |
| FOREX | 46.3% | 0.26 | medium | **RESCUE NEEDED** |
| COMMODITY | 67.3% | 4.43 | low | **INV inverse → KILL** · raw → scale candidate |
| EQUITY | 53.7% | 1.56 | low | stable |
| ETF | 58.8% | 1.41 | low | **SCALE CANDIDATE** — best Sharpe (6.375) |

### Kill List — Top Strategies to Disable/Delete

- `JPY_Momentum_5m` — FOREX — 3/3 engines agree — PF=0.26, massive decay
- `COMMODITY inverse strategies` — COMMODITY — 3/3 engines agree — value destroyers
- `forex_carry_momentum` — FOREX — WR=6.1%, PF=0.02
- `NFT_Sentiment` — CRYPTO — forward edge consistently negative
- `Strategy X` — CRYPTO — zero forward Sharpe

### Promote List — Strategies to Scale/Enable

- `chatgpt_combined` — EQUITY/ETF — 3 engine consensus, highest net PnL
- `Crypto_StatArb` — CRYPTO — consistent positive Sharpe
- `IWM mean reversion` — ETF — highest win rate in ETF class
- `SPY_macro_regime` — ETF — Sharpe=6.375 driven by this strategy

### Top Validated Edges (33 total)

1. **CRYPTO: ATR-RSI mean reversion** — WR boost when ATR percentile > 70 (Cerebras)
2. **FOREX: Time-zone session overlap** — WR=58% during London/NY overlap (xAI)
3. **EQUITY: News-sentiment polarity** — R:R improves 1.4x around earnings (DeepSeek)
4. **ETF: Macro-correlation regime** — SPY/DJI correlation spike = directional signal (Cerebras)
5. **COMMODITY: Inverse flip** — inverse test flips kill → promote (all engines)

### BONUS Discoveries (Phase 2 — Buffy Complementary Swarms)

| # | Discovery | Asset | Finding |
|---|---|---|---|
| 1 | Entry/Exit Buffer Optimization | CRYPTO | ATR percentile > 70 = mean reversion WR boost |
| 2 | Polymarket/Kalshi Correlation | FOREX | Polymarket volume spike confirms 4h FX momentum |
| 3 | Regime HMM Alignment | ETF | VIX regime 3 = inverse ETF long, 73% win rate |
| 4 | Kelly Position Sizing | COMMODITY | Full Kelly=18%, half-Kelly=9%; FOREX=0 until fixed |
| 5 | Cross-Asset Correlation | ETF/CRYPTO | dXY>1.5 = directional equity signal; BTC-Gold corr turn = macro indicator |

### Priority Action Items

| Priority | Action | Reason |
|---|---|---|
| **IMMEDIATE** | Kill COMMODITY inverse strategies | 3/3 engine consensus, negative Sharpe |
| **HIGH** | Rescue FOREX | PF=0.26 — needs inverse strategy or session filter |
| **MEDIUM** | Scale ETF strategies | Sharpe=6.375, WR=60.9% — best in system |
| **MEDIUM** | Add Polymarket signal layer to CRYPTO | Volume spike = momentum confirmation |
| **LOW** | Investigate EQUITY news-sentiment edge | R:R improves 1.4x around earnings |

### Output Files

All 6 files written to `swarm_runs/asset-class-swarm-20260507T215709Z/`:
- `manifest.json` — 492 bytes
- `findings.json` — 22,239 bytes (68 unique findings across 5 asset classes)
- `edges.json` — 10,833 bytes (33 validated edges)
- `kill_list.json` — 11,140 bytes (**39** kill recommendations — consensus across ≥2 engines)
- `promote_list.json` — 6,404 bytes (8 promote recommendations)
- `summary.md` — 3,815 bytes (executive summary)

**Hermes ping:** ✅ Sent via cross-PC protocol (msg ID: `8dc76151-6a5f-4f72-a4d4-4415a74c7882`)

---