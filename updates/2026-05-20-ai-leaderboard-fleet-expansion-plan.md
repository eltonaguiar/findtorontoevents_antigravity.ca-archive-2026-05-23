# AI Leaderboard Fleet Expansion Plan — 2026-05-20

## Current State Assessment

### What Exists Now

| Component | Current | Target |
|-----------|---------|--------|
| Engines on leaderboard | **1** (claude-opus-4-7) | **20+** |
| Research candidates | 4 (cerebras, deepseek, xai, textbook_seed) | Convert to live |
| Data cells in leaderboard JSON | **0** | 100+ per run |
| multi_model_vote providers | 4 (deepseek, groq, cerebras, openrouter) | **12+** |
| swarm_models endpoints | 15 registered, ~10 callable | **15** (enable disabled) |
| swarm_run engines | **22** in ALL_ENGINES | Wire all free ones |
| Free OpenRouter models known | **8** in idea_harvest_mega.py | **15+** available |
| Local Ollama models | 0-5 (varies) | Pull 5 small models |

### The Infrastructure Already Exists — Just Not Wired

The codebase has a **massive AI swarm infrastructure** already built. The problem is the AI leaderboard only sees engines that appear in `swarm_picks.json` → `audit_dashboard/data/ai_leaderboard/ai_leaderboard_index.json`. Currently only claude-opus-4-7 flows through.

```
✅ tools/swarm_models.py          — 15 provider endpoints
✅ tools/swarm/swarm_run.py       — 22 engines, 8 presets
✅ tools/idea_harvest_mega.py     — 14 free model jobs across 5 providers
✅ tools/ai_consult_orchestrator.py — 3-phase consultation orchestrator
✅ tools/ai_attribution/multi_model_vote.py — multi-model consensus voting
✅ tools/ai_attribution/build_ai_leaderboard.py — auto-discovers engines from picks
❌ Only 1 engine's picks flow into swarm_picks.json
```

---

## Free Cloud AI Models Available (No API Changes Needed)

### Tier 1: Already READY with API Keys (✅ 9 callable RIGHT NOW)

**Verified 2026-05-20 via `python tools/swarm_models.py`:** 9/11 endpoints have API keys.

| # | Engine | Model | Cost | Tier | Status |
|---|--------|-------|------|------|--------|
| 1 | deepseek | deepseek-reasoner | **FREE** (500 RPD) | smart | ✅ READY |
| 2 | groq | llama-3.3-70b-versatile | **FREE** (30 RPM) | fast | ✅ READY |
| 3 | cerebras | llama-3.3-70b | **FREE** (30 RPM) | fast | ✅ READY |
| 4 | xai-grok | grok-3 | ⚠️ PAID ($5/1M in) | smart | ✅ READY |
| 5 | openrouter | deepseek/deepseek-chat | **FREE** (200 RPD) | smart | ✅ READY |
| 6 | kimi | moonshot-v1-32k | ⚠️ PAID | smart | ✅ READY |
| 7 | mistral | mistral-large-latest | **FREE** (1 RPS) | smart | ✅ READY |
| 8 | mistral-codestral | codestral-latest | **FREE** (1 RPS) | fast | ✅ READY |
| 9 | llm7 | qwen2.5-coder-32b | **FREE** (120 RPM) | fast | ✅ READY |
| 10 | chutes | GLM-5-TEE | **FREE** (needs credits) | smart | ❌ DISABLED (402) |
| 11 | ovh-qwen3-coder | Qwen3-Coder-30B | **FREE** (2 RPM anon) | fast | ❌ NO KEY |

**Additional engines in swarm_run.py (not in swarm_models.py):**

| # | Engine | Cost | Status |
|---|--------|------|--------|
| 12 | gemini_api | **FREE** (1,500 RPD) | Need GEMINI_API_KEY |
| 13 | github_models | **FREE** (GitHub users) | Need GITHUB_TOKEN |
| 14 | pollinations | **FREE** (no key!) | Auto-works |
| 15 | ofox | **FREE** (OpenRouter fork) | Need OFOX_API_KEY |

**Free-only engines (skip xai-grok + kimi for cost-free fleet): 13/15 are free.**

### Tier 2: OpenRouter Free Models (via existing openrouter provider + model override)

These use the existing `openrouter` provider with `:free` model IDs. 8 already known; expandable to 15+.

| # | Model ID | Model Family | Context |
|---|----------|-------------|---------|
| 1 | `openrouter/free` | Auto-routed best free | Auto |
| 2 | `inclusionai/ring-2.6-1t:free` | Ring 2.6 1T | 128K |
| 3 | `meta-llama/llama-3.3-70b-instruct:free` | Llama 3.3 70B | 128K |
| 4 | `qwen/qwen-2.5-72b-instruct:free` | Qwen 2.5 72B | 128K |
| 5 | `google/gemma-2-9b-it:free` | Gemma 2 9B | 8K |
| 6 | `mistralai/mistral-small-3.1-24b-instruct:free` | Mistral Small 24B | 128K |
| 7 | `nvidia/nemotron-3-nano-30b-a3b:free` | Nemotron Nano 30B | 128K |
| 8 | `deepseek/deepseek-r1:free` | DeepSeek R1 | 128K |
| 9 | `google/gemini-2.0-flash-exp:free` | Gemini Flash | 1M |
| 10 | `google/gemini-2.5-pro-exp-03-25:free` | Gemini Pro Exp | 1M |
| 11 | `inclusionai/ling-2.6-1t:free` | Ling 2.6 1T | 128K |
| 12 | `nvidia/nemotron-3-super-120b-a12b:free` | Nemotron Super 120B | 128K |
| 13 | `minimax/minimax-m2.5:free` | MiniMax M2.5 | 128K |
| 14 | `tencent/hy3-preview:free` | Hunyuan 3 Preview | 128K |
| 15 | `qwen/qwen3-coder-480b-a35b-instruct:free` | Qwen3 Coder 480B | 128K |

### Tier 3: Groq Free Models (via existing groq provider)

| # | Model ID | Notes |
|---|----------|-------|
| 1 | `llama-3.3-70b-versatile` | Default, already configured |
| 2 | `mixtral-8x7b-32768` | Fast MoE |
| 3 | `gemma2-9b-it` | Lightweight |
| 4 | `deepseek-r1-distill-llama-70b` | Reasoning (may need paid) |

### Tier 4: Google Gemini API Free Models

| # | Model ID | Notes |
|---|----------|-------|
| 1 | `gemini-2.0-flash` | 1M context, free tier 1,500 RPD |
| 2 | `gemini-2.5-flash-lite-preview` | Cheapest/fastest |
| 3 | `gemini-2.5-pro-exp-03-25` | Strongest free, 50 RPD |

---

## Local AI Run Options

### Tier 5: Ollama Local (already supported)

Small models to pull (existing infra via `tools/ollama_import_gguf.py`):

| # | Model | Size | Load Time | Quality |
|---|-------|------|-----------|---------|
| 1 | `gemma3:4b` | ~3.5 GB | Fast | Good |
| 2 | `llama3.2:1b` | ~1.5 GB | Instant | Basic |
| 3 | `qwen2.5:3b` | ~2.5 GB | Fast | Good for code |
| 4 | `smollm2:1.7b` | ~1.2 GB | Instant | Basic |
| 5 | `phi4-mini` | ~2.5 GB | Fast | Good reasoning |

Pull command: `python tools/idea_harvest_mega.py --pull-small`

### Tier 6: LM Studio (future)

- GUI + local API server at `localhost:1234`
- Supports GGUF models > 7B (qwen2.5:7b, llama3.1:8b, deepseek-coder-v2)
- OpenAI-compatible endpoint at `http://localhost:1234/v1`
- Needs: LM Studio installed, model downloaded via UI

---

## Root Cause: Why Only 1 Engine Shows on the Leaderboard

**The pipeline gap:** `multi_model_vote.py` already calls 4 providers (deepseek, groq, cerebras, openrouter), but their votes never reach the AI leaderboard. Here's why:

```
multi_model_vote.py  ──votes──▶  multi_model_pick_gen.py  ──candidates──▶  swarm_pick_candidates.json
                                                                           (operator review needed!)
                                                                                 │
                                                                                 ▼ NOT automatic
                                                                           swarm_picks.json
                                                                                 │
                                                                                 ▼
                                                                           build_ai_leaderboard.py
                                                                                 │
                                                                                 ▼
                                                                           ai_leaderboard_index.json
```

**The bottleneck:** Candidates from multi_model_vote are written to `swarm_pick_candidates.json` for **manual operator review**. They are NOT automatically promoted to `swarm_picks.json`. So the leaderboard builder never sees them.

**Fix needed:** Add automatic promotion for candidates that meet consensus threshold (≥2 agreeing engines, confidence ≥ 50%), OR run multi_model_vote DIRECTLY during the production scan so votes land in swarm_picks.json immediately.

**Important limitation:** Current `multi_model_vote` reports `underlying_model` as the provider's default model (e.g., "llama-3.3-70b-versatile" for groq). If we want per-variant tracking (e.g., separate rows for `groq/llama-3.3-70b` vs `groq/mixtral-8x7b`), the vote module needs `underlying_model` tagging support. This is Phase 2 work.

---

## Implementation Plan — 4 Phases

### Phase 1: Cloud Models First (THIS WEEK — Highest Impact, Zero Cost)

**Goal:** Get 10+ free cloud AI models flowing into swarm_picks.json → leaderboard.

#### Step 1.0 — Verify Current State (ALREADY DONE ✅)

```bash
python tools/swarm_models.py
# Result 2026-05-20: 9 READY, 2 DISABLED
# deepseek, groq, cerebras, xai-grok, openrouter, kimi, mistral, mistral-codestral, llm7
```

**9 of 11 swarm_models endpoints are READY with API keys.** No new keys needed for the core fleet.

#### Step 1.1 — Trace the Pipeline Gap (CRITICAL — do before adding providers)

Before expanding to 15+ providers, fix why the existing 4-9 don't reach the leaderboard:
1. Check if `swarm_pick_candidates.json` has entries from multi_model_vote runs
2. Check if any candidates get manually promoted to `swarm_picks.json`
3. Check `build_ai_leaderboard.py` — does it scan `swarm_picks.json` correctly?
4. Verify `models_consulted[].underlying_model` field is present on picks

**Expected fix:** Either auto-promote high-consensus candidates, or run multi_model_vote inline during the production scan so votes land in swarm_picks.json directly.

Check which of these are already configured:
- DEEPSEEK_API_KEY
- GROQ_API_KEY  
- CEREBRAS_API
- XAI_API_KEY
- OPENROUTER (or OPENROUTER_API_KEY)
- GEMINI_API_KEY (Google AI Studio — free!)
- GITHUB_TOKEN (for github_models)
- LLM7_API_KEY_FREE (free signup at llm7.io)
- MISTRA_API_KEY_FREE (free signup at console.mistral.ai)
- OFOX_API_KEY

#### Step 1.2 — Expand multi_model_vote.py Provider List

Current: `DEFAULT_PROVIDERS = ["deepseek", "groq", "cerebras", "openrouter"]`

Add all free providers that have keys:
```python
DEFAULT_PROVIDERS = [
    "deepseek", "groq", "cerebras", "openrouter",
    "xai", "kimi", "mistral", "mistral-codestral",
    "llm7", "gemini_api", "github_models", "pollinations", "ofox"
]
```

#### Step 1.3 — Add OpenRouter Free Model Variants

In `multi_model_vote.py`, add a model rotation that cycles through free OpenRouter models:
```python
OPENROUTER_FREE_MODELS = [
    "openrouter/free",
    "meta-llama/llama-3.3-70b-instruct:free",
    "qwen/qwen-2.5-72b-instruct:free",
    "google/gemma-2-9b-it:free",
    "mistralai/mistral-small-3.1-24b-instruct:free",
    "deepseek/deepseek-r1:free",
    "google/gemini-2.0-flash-exp:free",
    "inclusionai/ring-2.6-1t:free",
]
```

Each model gets its own `underlying_model` tag so the leaderboard shows e.g. `openrouter/qwen-2.5-72b:free` vs `openrouter/llama-3.3-70b:free`.

#### Step 1.4 — Run Full Fleet Vote Daily

Add a scheduled daily run that:
1. Loads today's top symbols (from scanner)
2. Fans out to ALL 12+ providers
3. Each provider votes LONG/SHORT/PASS
4. Captures `models_consulted[]` per pick
5. Promotes consensus picks to `swarm_picks.json`

Script exists: `tools/ai_attribution/multi_model_pick_gen.py`
Needs: scheduled trigger + expanded providers

#### Step 1.5 — Verify Leaderboard Auto-Populates

After first fleet run:
- Check `audit_dashboard/data/ai_leaderboard/ai_leaderboard_index.json`
- Should see 10+ engines in the engines array
- Should see cells with WR/PF/expectancy per engine
- Verify https://findtorontoevents.ca/audit/ai_leaderboard.html renders all engines

### Phase 2: Groq Model Variants (THIS WEEK)

**Goal:** Groq can serve multiple models — register each as a separate engine.

```python
GROQ_MODELS = [
    ("groq", "llama-3.3-70b-versatile"),
    ("groq", "mixtral-8x7b-32768"),
    ("groq", "gemma2-9b-it"),
]
```

Each combo gets `underlying_model: "groq/llama-3.3-70b"` for separate leaderboard rows.

### Phase 3: Enable Local Ollama (NEXT WEEK)

**Goal:** Get 3-5 local models voting alongside cloud models.

#### Step 3.1 — Pull Small Models
```bash
python tools/idea_harvest_mega.py --pull-small
```

#### Step 3.2 — Add Ollama to multi_model_vote
Ollama is already in swarm_models.py (`ollama_local`). Add to DEFAULT_PROVIDERS list.

Local models run via `ollama run <model> <prompt>` — no API key needed.

### Phase 4: Leaderboard UI Improvements (NEXT WEEK)

**Goal:** Make the leaderboard informative and actionable.

#### Step 4.1 — Add Provider/Mode Column
- `Cloud Free` vs `Cloud Paid` vs `Local` vs `CLI`
- Color code: green = free, blue = paid, orange = local

#### Step 4.2 — Add Model-Specific Filtering
- Filter by provider (OpenRouter, Groq, DeepSeek, etc.)
- Filter by tier (free only, all)
- Sort by WR, PF, rank score

#### Step 4.3 — Per-Engine Drill-Down
Already partially implemented in `ai_leaderboard.html` (drill div exists). Expand to show:
- Per-asset-class WR/PF breakdown
- Per-timeframe (short/medium/long) breakdown
- Last N picks with outcomes

#### Step 4.4 — Add "Engine Health" Status
- ✅ Green = API key found, responding
- ⚠️ Yellow = last call failed
- ❌ Red = no API key configured
- 🔒 Gray = disabled

---

## Key Files to Modify

| File | Change | Phase |
|------|--------|-------|
| `tools/ai_attribution/multi_model_vote.py` | Expand DEFAULT_PROVIDERS + add model rotations | Phase 1 |
| `tools/ai_attribution/multi_model_pick_gen.py` | Support multi-model-per-provider (underlying_model tag) | Phase 1 |
| `tools/swarm_models.py` | Enable chutes + ovh endpoints (need credits) | Phase 1 |
| `audit_dashboard/ai_leaderboard.html` | UI improvements: tiers, filtering, health badges | Phase 4 |
| `tools/ai_attribution/build_ai_leaderboard.py` | Already auto-discovers engines — minimal changes needed | Phase 1 |
| New: `.github/workflows/` | Daily fleet-vote CI job | Phase 1 |

---

## Quick Wins (Can Do Right Now — No Code Changes)

### 1. Run swarm_models.py to see what's available
```bash
cd /e/findtorontoevents_antigravity.ca
python tools/swarm_models.py
```
This prints every endpoint with READY/NO KEY status.

### 2. Sign up for free API keys (zero cost, ~10 min each)
| Service | Signup URL | Key Env Var | Models | Rate Limit |
|---------|-----------|-------------|--------|------------|
| Groq | console.groq.com | GROQ_API_KEY | 3 models | 30 RPM free |
| Cerebras | cloud.cerebras.ai | CEREBRAS_API | 2 models | 30 RPM free |
| DeepSeek | platform.deepseek.com | DEEPSEEK_API_KEY | reasoner+chat | 500 RPD free |
| Google AI | aistudio.google.com | GEMINI_API_KEY | 3 models | 1,500 RPD free |
| Mistral | console.mistral.ai | MISTRAL_API_KEY | 2 models | 1 RPS free |
| LLM7 | llm7.io | LLM7_API_KEY_FREE | qwen-coder | 120 RPM free |
| OpenRouter | openrouter.ai/keys | OPENROUTER | 15+ free models | 200 RPD free |

### 3. Run a test vote with all configured providers
```bash
python tools/ai_attribution/multi_model_pick_gen.py \
  --symbols "BTCUSDT,ETHUSDT,SOLUSDT" \
  --asset-class CRYPTO \
  --timeframe 1d \
  --context "Standard daily scan picks" \
  --out test_fleet_vote.json
```

---

## Risk Assessment

| Risk | Mitigation |
|------|-----------|
| Free API rate limits hit | Stagger calls across providers; each has separate quota |
| Some models give nonsense votes | low-confidence votes (< 50%) filtered out in consensus |
| OpenRouter `:free` models disappear | Fall back to `openrouter/free` auto-router |
| Local Ollama models too slow | Only use small models (< 5GB); skip for real-time |
| Pollinations no-auth needed | Already handled — it's in swarm_run with no key required |
| Leaderboard shows too many engines | UI filtering (Phase 4) solves this |

---

## Success Metrics

| Metric | Current | Target After Phase 1 |
|--------|---------|---------------------|
| Engines on leaderboard | 1 | **12+** |
| Unique model families | 1 (Anthropic) | **8+** (Anthropic, DeepSeek, Meta, Google, Qwen, Mistral, xAI, Cerebras) |
| Votes per pick | 1 | **8-12** |
| Consensus confidence | Single-model bias | Multi-vendor triangulation |
| Free vs paid ratio | 0:1 | **10:1** free models |
| Per-pick cost | ~$0.005 (Opus) | **$0.000** (free tier only) |

---

## Summary — What to Do First

1. **Run `python tools/swarm_models.py`** — see which APIs already have keys
2. **Sign up for missing free API keys** (Groq, Cerebras, Google AI Studio, Mistral)
3. **Expand `multi_model_vote.py` DEFAULT_PROVIDERS** to all free providers with keys
4. **Run a test fleet vote** on 3-5 symbols to verify all engines produce valid votes
5. **Promote to daily CI job** — automatically fan out votes to all engines
6. **Check ai_leaderboard.html** auto-populates with 10+ engines

### File This Plan

This document: `updates/2026-05-20-ai-leaderboard-fleet-expansion-plan.md`

---

*Generated 2026-05-20 — Claude Code on findtorontoevents desktop*
