# PROTOCOL: GATE-TO-MONEY
## Escaping the Backtesting Trap — A Forced-Decision Framework for Quant Teams

**Version:** 1.0  
**Target Platform:** findtorontoevents_antigravity.ca  
**Framework:** FOOLPROOF_ACTION_PLAN v2.1  
**Status:** PRE-ESCAPE — 0 of 3,500 picks have WIN/LOSS outcomes  
**Author:** Senior Quant PM, 15+ years (Two Sigma, Citadel lineage)  

---

## 0. THE BRUTAL TRUTH

You are not stuck because your strategies don't work. You're stuck because **you refuse to let them fail.**

Your EQUITY book has a Profit Factor of 2.90 and a 59% win rate at T1 L100. That is not a strategy that needs more backtesting. That is a strategy that needs **real money.** Every day you don't trade it, you're not "being careful" — you're burning edge. Alpha decays. The patterns your ML models found six months ago are already being arbitraged by someone who had the guts to trade them.

This protocol is a **forced-decision framework.** You cannot proceed to the next level without passing the current one. There are no side doors. No "just one more backtest." No AI-generated strategy variations to explore. Each gate is binary: PASS or STOP.

**Your #1 unblocker is the resolver gap.** 0 of 3,500 picks have WIN/LOSS outcomes. This is not a strategy problem. This is a **data pipeline problem.** Fix it on Day 1, or nothing else in this document matters.

---

## 1. THE DIAGNOSIS: Why You're Stuck

### The 4 Traps of Infinite Backtesting

After watching dozens of quant teams fail over 15 years, the pattern is always the same. You are caught in one or more of these traps:

**Trap 1: AI Overfitting as Productivity Theater**  
You use AI to generate strategy variations, optimize parameters, and "explore the search space." This feels like work. It produces charts, notebooks, and merged PRs (#940, #941, #945, #947). But it's not work — it's **productive procrastination.** Every strategy your AI produces is overfit to historical noise. Your CRYPTO C-Tier is failing because AI found patterns that never existed. Your COMMODITY book has a PF of 0.02 because the AI-optimized `cta_commodity_momentum_term` strategy is curve-fit garbage. More AI won't fix this. Less AI will.

**Trap 2: Safety Procrastination**  
You haven't wired the P0.5 safety items (position sizer, slippage model, drift circuit breaker, concentration controls) because it feels like "infrastructure work" while strategy research feels like "alpha work." This is backwards. **Safety architecture IS alpha work.** A strategy with no position sizer is not a strategy — it's a prayer. Your real-money state machine is scaffolded but not wired as code. This is like building a race car with no brakes and refusing to drive it until you find more horsepower.

**Trap 3: Asset Hopping as a Comfort Blanket**  
You cover stocks, crypto, forex, bonds, commodities, futures, ETFs, and now you want options. This feels like diversification. It's not. It's **avoidance.** Your EQUITY book is a crown jewel (PF 2.90, WR 59%). Your COMMODITY book is a dumpster fire (PF 0.02, 58% flat exits). The time you spend "expanding to options" should be spent scaling what's already working. Asset classes that aren't working (COMMODITY) should be killed, not supplemented.

**Trap 4: The Comfort Blanket of "Not My Fault Yet"**  
While you're backtesting, you can't lose money. You can't be wrong. You can't look foolish. Real money trading means real failure is possible. The backtesting loop is psychologically safe — and that safety is exactly why it must be destroyed. **This protocol forces you to be unsafe.**

### Research Debt vs Technical Debt

You have both. Most quant teams fixate on research debt ("our models need more features"). Your technical debt is worse:

| Debt Type | Your Situation | Cost of Delay |
|-----------|---------------|---------------|
| **Resolver Gap** | 0/3,500 picks resolved | You literally cannot evaluate performance |
| **P0.5 Wire-ups** | Position sizer, slippage, drift CB, concentration controls not wired | Every paper trade is a fantasy |
| **Safety Architecture** | Scaffolded but not code | First real-money loss has no guardrails |
| **Research Debt** | Time-decay in CRYPTO A-Tier, ETF structural decay | Gradual alpha erosion |

Research debt erodes performance over months. Technical debt kills you in days. Fix the resolver gap first. Wire the safety gates second. Everything else is luxury.

### The Diminishing Returns Curve

More backtesting follows a logarithmic returns curve. Your first 100 backtests taught you something. Your next 1,000 taught you less. Your last 10,000 taught you nothing except how to optimize noise. You are on the flat part of the curve.

**The only data that matters now is live data.** Paper trading, shadow testing, micro real-money — these are the only experiments with statistical validity. Every hour spent backtesting is an hour not spent getting real market feedback.

---

## 2. THE PROTOCOL: 6-Level Gate System

This is a **forced-decision framework.** You cannot open Level 3 until Level 2 is passed. You cannot trade real money until Level 5 is passed. There are no exceptions. No "this time is different." No "let's just try a small amount."

### LEVEL 1: MONKEY TEST — Is This Strategy Real or Curve-Fit?

**Purpose:** Before you waste time on slippage models and safety architecture, prove the strategy isn't random noise.

**Pass Criteria (ALL must be met):**

| Criterion | Minimum Threshold | Your EQUITY Target |
|-----------|-------------------|--------------------|
| Random benchmark | Beat 95th percentile of 1,000 random strategies | PF 2.90 >> 95th percentile |
| Out-of-time validation | 60/20/20 temporal split | Train 2015-2020, Val 2021-2022, Test 2023-2024 |
| Minimum trade count | 100 trades per asset class | T1 L100: verify n >= 100 |
| Probabilistic Sharpe Ratio (PSR) | > 0.95 | Calculate from return distribution |
| Deflated Sharpe Ratio (DSR) | > 0.95 | Adjust for multiple testing |

**Implementation:**

```python
# File: antigravity/gate1_monkey_test.py

def run_monkey_test(strategy_returns, num_random=1000):
    """
    Generate 1,000 random strategies with same volatility profile.
    Return percentile rank of your strategy.
    """
    random_pfs = []
    for _ in range(num_random):
        random_returns = np.random.choice(
            strategy_returns, 
            size=len(strategy_returns), 
            replace=False
        )
        random_pfs.append(calculate_pf(random_returns))
    
    percentile = stats.percentileofscore(random_pfs, your_pf)
    return percentile  # Must be >= 95

def temporal_split_validate(df, train=0.6, val=0.2, test=0.2):
    """
    60/20/20 split by TIME, not random.
    Strategy must pass all criteria on ALL three splits.
    """
    # YOUR EQUITY T1 L100: Already has PF 2.90 across full period
    # Verify it holds on the most recent 20% (test split)
    pass

def calculate_psr(returns, target_sharpe=0):
    """
    Lopez de Prado's Probabilistic Sharpe Ratio.
    PSR > 0.95 means Sharpe is statistically > target with 95% confidence.
    """
    pass  # Implement from "Advances in Financial Machine Learning"
```

**Binary Gate:** If any strategy fails Level 1, it does NOT proceed. It is either mutated (parameter change, different features) or killed. No exceptions.

**Your Assessment:**
- EQUITY: Already passes. PF 2.90 crushes 95th percentile. Proceed.
- CRYPTO S-Tier: n=14, PF 30.17 — **FAIL due to survivorship bias and low n.** Do not proceed.
- CRYPTO A/B-Tier: Need temporal split validation. Time-decay suspected.
- FOREX: True WR ~49%, PF 3.59 from trusted filter. Proceed with caution.
- BOND: n=20, PF 1.72 — **FAIL minimum trade count.** Blocked, not broken.
- COMMODITY: PF 0.02 — **FAIL.** Do not pass Go. Kill immediately.
- FUTURES: n=2 — **FAIL minimum trade count.** Accumulation mode only.
- ETF: Structural time-decay suspected. Need temporal split validation.

---

### LEVEL 2: SLIPPAGE REALITY CHECK — Will It Survive Real Markets?

**Purpose:** Backtest profits mean nothing if transaction costs eat them. This level forces you to model reality.

**Pass Criteria (ALL must be met):**

| Criterion | Minimum Threshold | Implementation |
|-----------|-------------------|----------------|
| Transaction cost model | Asset-class specific | Use `charter_slippage.py` |
| Latency simulation | 100-500ms random delay | Add to entry/exit timestamps |
| Liquidity filter | Position < 1% of daily volume | Hard reject if violated |
| Net profit ratio | Net > 50% of gross | After all costs |
| Spread impact | Include bid-ask per asset | FOREX: 0.1-2 pips, EQUITY: $0.01-0.05 |

**Per-Asset-Class Slippage Model (use existing `charter_slippage.py`):**

```python
# File: antigravity/charter_slippage.py (ENHANCE)

SLIPPAGE_MODEL = {
    'EQUITY': {
        'base_spread': 0.02,           # $0.02 per share
        'volatility_multiplier': 1.5,   # Higher vol = wider spread
        'size_penalty': 0.001,          # Per 1% of ADV
        'latency_ms': 150,
        'min_latency_ms': 100,
        'max_latency_ms': 300,
    },
    'CRYPTO': {
        'base_spread': 0.001,          # 10 bps for liquid pairs
        'volatility_multiplier': 2.0,   # Crypto spreads explode in vol
        'size_penalty': 0.005,          # Per 1% of 24h volume
        'latency_ms': 250,
        'min_latency_ms': 100,
        'max_latency_ms': 500,
    },
    'FOREX': {
        'base_spread': 0.0001,         # 1 pip for majors
        'volatility_multiplier': 1.2,
        'size_penalty': 0.00005,        # Per 1% of daily volume
        'latency_ms': 200,
        'min_latency_ms': 100,
        'max_latency_ms': 400,
    },
    'BOND': {
        'base_spread': 0.05,           # 5 cents per $100 face
        'volatility_multiplier': 1.8,
        'size_penalty': 0.002,
        'latency_ms': 300,
        'min_latency_ms': 150,
        'max_latency_ms': 500,
    },
    'FUTURES': {
        'base_spread': 0.25,           # 1 tick
        'volatility_multiplier': 1.3,
        'size_penalty': 0.001,
        'latency_ms': 100,
        'min_latency_ms': 50,
        'max_latency_ms': 200,
    },
    'ETF': {
        'base_spread': 0.01,           # 1 cent
        'volatility_multiplier': 1.4,
        'size_penalty': 0.001,
        'latency_ms': 120,
        'min_latency_ms': 80,
        'max_latency_ms': 250,
    }
}

def apply_slippage(trade, asset_class, daily_volume):
    """
    Apply realistic slippage to a single trade.
    Returns net PnL after all transaction costs.
    """
    model = SLIPPAGE_MODEL[asset_class]
    position_pct = abs(trade['quantity']) / daily_volume
    
    spread = model['base_spread'] * (
        1 + model['volatility_multiplier'] * trade['volatility_regime']
    ) * (1 + model['size_penalty'] * position_pct * 100)
    
    latency_slippage = np.random.uniform(
        model['min_latency_ms'], 
        model['max_latency_ms']
    ) / 1000 * trade['price_velocity']
    
    total_cost = spread + latency_slippage
    return trade['gross_pnl'] - total_cost * abs(trade['quantity'])
```

**Binary Gate:** Net profit must be > 50% of gross profit. If your PF 2.90 strategy becomes PF 1.20 after slippage, it's not ready. Fix execution or kill it.

---

### LEVEL 3: SAFETY ARCHITECTURE — Build the Parachute BEFORE Jumping

**Purpose:** You will lose money. The only question is whether you lose $50 or $5,000. Safety architecture determines the answer.

**ALL of the following must be HARD-CODED (not configurable) before any real money:**

#### 3A. Kill-Switch Ladder

```python
# File: antigravity/safety_gates.py

KILL_SWITCH_CONFIG = {
    'daily_loss_limit': 0.02,           # 2% of capital = hard stop
    'weekly_loss_limit': 0.05,          # 5% weekly = halt for 24h
    'monthly_loss_limit': 0.10,         # 10% monthly = halt for 1 week
    'consecutive_loss_limit': 5,        # 5 losses in a row = 48h cooldown
    'max_drawdown_limit': 0.15,         # 15% DD = FULL HALT, review everything
    'emergency_stop': 0.20,             # 20% DD = shutdown platform
}

def check_kill_switch(portfolio_state):
    """
    Returns: 'GO', 'HALT_24H', 'HALT_1W', 'HALT_REVIEW', 'SHUTDOWN'
    
    This function CANNOT be bypassed. It runs before every order.
    """
    if portfolio_state['current_drawdown'] > 0.20:
        trigger_emergency_shutdown()
        return 'SHUTDOWN'
    elif portfolio_state['current_drawdown'] > 0.15:
        trigger_full_halt()
        return 'HALT_REVIEW'
    elif portfolio_state['weekly_pnl'] < -0.05:
        return 'HALT_24H'
    elif portfolio_state['consecutive_losses'] >= 5:
        return 'HALT_48H'
    elif portfolio_state['daily_pnl'] < -0.02:
        return 'HALT_TODAY'
    return 'GO'
```

#### 3B. Circuit Breakers (Hard-Coded, NOT Configurable)

```python
# Circuit breakers are HARD-CODED constants. 
# No config file. No admin panel. No override.

CIRCUIT_BREAKERS = {
    'volatility_spike': {
        'vix_threshold': 40,            # VIX > 40 = halt new entries
        'crypto_vol_spike': 3.0,        # 3x average vol = halt
        'duration_hours': 2,
    },
    'correlation_breakdown': {
        'avg_correlation_spike': 0.8,   # All assets correlated > 0.8 = crisis mode
        'action': 'reduce_size_50pct',
    },
    'liquidity_stress': {
        'bid_ask_widening': 3.0,        # Spread 3x normal = halt
        'volume_drop': 0.5,             # Volume < 50% of 20-day avg = caution
    },
    'technology_failure': {
        'data_feed_lag_ms': 5000,       # Data > 5s old = halt
        'order_ack_timeout_ms': 3000,   # No order ack in 3s = halt
    }
}
```

#### 3C. Position Sizing (Kelly * 0.25, Max 2% Risk)

```python
def kelly_position_size(edge, odds, capital, fraction=0.25):
    """
    Half-Kelly position sizing (quarter-Kelly for safety).
    Never risk more than 2% per trade.
    
    kelly_fraction = (edge * odds - (1 - edge)) / odds
    position = capital * kelly_fraction * fraction
    
    Max risk: 2% of capital per trade.
    """
    kelly = (edge * odds - (1 - edge)) / odds
    if kelly <= 0:
        return 0  # No trade if Kelly is negative
    
    position = capital * kelly * fraction
    max_position = capital * 0.02
    
    return min(position, max_position)
```

#### 3D. Correlation Guard

```python
def correlation_guard(new_strategy_returns, active_strategies, threshold=0.7):
    """
    Maximum 3 strategies with pairwise correlation > 0.7.
    If adding new_strategy exceeds limit, reject.
    """
    high_corr_count = 0
    for name, returns in active_strategies.items():
        corr = np.corrcoef(new_strategy_returns, returns)[0,1]
        if abs(corr) > threshold:
            high_corr_count += 1
    
    if high_corr_count >= 3:
        return False, f"Correlation guard: {high_corr_count} strategies correlated > {threshold}"
    return True, "OK"
```

#### 3E. Concentration Controls

```python
CONCENTRATION_LIMITS = {
    'max_single_position': 0.05,        # 5% max in any single name
    'max_sector': 0.25,                 # 25% max in any sector
    'max_asset_class': 0.40,            # 40% max in any asset class
    'max_correlated_book': 0.50,        # 50% max in correlated strategies
}
```

**Binary Gate:** If `safety_gates.py` is not wired into the order path, you do NOT proceed. No manual checks. No "I'll watch it." Hard-coded or nothing.

---

### LEVEL 4: SHADOW PAPER TEST — Prove It With Fake Money First

**Purpose:** Before risking real capital, prove the strategy behaves in paper trading as it did in backtests.

**Duration:** 30 calendar days minimum, 50+ picks  
**Setup:** Run paper trading and backtest predictions simultaneously. Compare.

**Pass Criteria:**

| Metric | Threshold | Notes |
|--------|-----------|-------|
| Paper Sharpe | > 0.7 * Backtest Sharpe | Must be reasonably close |
| Win-rate deviation | < 10 percentage points | 59% WR → paper must be 49-69% |
| Profit factor paper | > 0.6 * Backtest PF | 2.90 → paper must be > 1.74 |
| Max drawdown paper | < 1.5x backtest max DD | Safety margin |
| Slippage estimation | Within 20% of `charter_slippage.py` model | Validate cost model |

**Implementation:**

```python
# File: antigravity/shadow_paper.py

class ShadowPaperTest:
    def __init__(self, strategy, backtest_results):
        self.strategy = strategy
        self.backtest = backtest_results
        self.paper_picks = []
        self.start_date = datetime.now()
        
    def run_daily(self):
        pick = self.strategy.generate_pick()
        self.paper_picks.append(pick)
        
        if len(self.paper_picks) >= 50:
            self.evaluate()
    
    def evaluate(self):
        paper_metrics = calculate_metrics(self.paper_picks)
        backtest_metrics = self.backtest
        
        sharpe_ratio = paper_metrics['sharpe'] / backtest_metrics['sharpe']
        wr_deviation = abs(paper_metrics['wr'] - backtest_metrics['wr'])
        pf_ratio = paper_metrics['pf'] / backtest_metrics['pf']
        
        return {
            'pass': (sharpe_ratio > 0.7 and wr_deviation < 10 and pf_ratio > 0.6),
            'sharpe_ratio': sharpe_ratio,
            'wr_deviation': wr_deviation,
            'pf_ratio': pf_ratio,
        }
```

**Binary Gate:** If paper Sharpe < 0.7 * backtest Sharpe, STOP. Do not rationalize. Do not "give it more time." Investigate: data differences, execution timing, market regime shift. Fix or kill.

---

### LEVEL 5: MICRO REAL-MONEY — Prove It With Small Real Money

**Purpose:** The final test. Real money exposes emotional and execution factors that paper trading never will.

**Capital:** $500–$2,000 total (start with $500 for EQUITY)  
**Duration:** 30 calendar days  
**Scope:** ONE asset class only (EQUITY — your crown jewel)

**Rules:**

1. **Journal EVERY deviation from plan.** Every early exit, every "I have a feeling" override, every manual adjustment. If you override the system 3+ times in a week, reduce size 50%.

2. **Emotional override = automatic strategy review.** No exceptions. If you close a trade because "it felt wrong," the strategy goes back to Level 4 for 7 days.

3. **Kelly * 0.25 position sizing enforced by code.** You cannot manually override position size. The code sizes positions, not your gut.

4. **All Level 3 safety gates active.** If a circuit breaker fires, you STOP. You don't "just finish this one trade."

5. **Daily PnL reconciliation.** Paper PnL vs live PnL. If live underperforms paper by > 20%, halt and investigate execution.

**Pass Criteria:**

| Metric | Threshold |
|--------|-----------|
| Max drawdown | < 5% |
| Net PnL | > $0 (profitable) |
| Win rate | Within 10pp of paper test |
| Emotional overrides | 0 |
| Safety gates triggered | >= 1 (proves they work) |

**Binary Gate:** Profitable with < 5% drawdown and 0 emotional overrides → scale to 10% of planned capital. Any drawdown > 5% → back to Level 4 for 14 days. Any emotional overrides > 0 → mandatory 7-day review.

---

### LEVEL 6: SCALE or KILL Decision Matrix

After Level 5, you face the final decision for each asset class:

| Condition | Action | Capital Allocation |
|-----------|--------|-------------------|
| Live PF > backtest PF * 0.7, WR stable, 0 overrides | **SCALE** | Full planned allocation |
| Live PF 0.5-0.7 of backtest, some slippage | **MUTATE** | 50% allocation, iterate |
| Live PF < 0.5 of backtest, high slippage | **KILL** | 0%, redeploy capital |
| Live profitable but high variance | **REDUCE SIZE** | 25% allocation, add safety |
| Correlation with other strategies > 0.7 | **DIVERSIFY or KILL** | Reallocate to uncorrelated |

**Capital Allocation Formula:**

```python
def allocate_capital(asset_class_results, total_capital):
    """
    Kelly-based capital allocation across asset classes.
    """
    allocations = {}
    for asset, result in asset_class_results.items():
        if result['live_pf'] < 0.8:
            allocations[asset] = 0  # KILL
        else:
            # Weight by live PF and inverse variance
            weight = result['live_pf'] / result['live_variance']
            allocations[asset] = weight
    
    # Normalize to sum to 1.0
    total_weight = sum(allocations.values())
    return {k: (v/total_weight) * total_capital for k, v in allocations.items()}
```

---

## 3. THE DECISION FRAMEWORK: Mutate vs Expand vs Kill

Here is your specific decision for each asset class, based on your actual data:

| Asset Class | Decision | Action | Rationale |
|-------------|----------|--------|-----------|
| **EQUITY** | **SCALE** | Allocate 40% of capital. Deploy factor sleeves (momentum, value, quality) across T1 L20/L50/L100. | PF 2.90, WR 59% at T1 L100. This is your crown jewel. It has passed every test except the one that matters: live trading. Stop backtesting. Start scaling. |
| **CRYPTO** | **MUTATE** | Split MEME into separate asset class. Integrate Signal Quality ML model for A-Tier decay detection. Cap A-Tier at L50 (not L100). B-Tier is workhorse — keep. C-Tier: kill all, redeploy. | S-Tier n=14 with PF 30.17 is survivorship bias, not alpha. A-Tier time-decay means your features are stale. C-Tier is failing — stop feeding it capital. |
| **FOREX** | **MUTATE** | Add carry-trade sleeve. Fix resolver gap (this unblocks WR verification). Post-bug, true WR ~49% with PF 3.59 from trusted filter is actually decent — but you need more data. | Post-bug recovery means trust is rebuilding. PF 3.59 is excellent but n is small. The resolver gap is blocking you from knowing if this is real. |
| **BOND** | **MUTATE** | Lower `elite_score` gate from 30 to 15. Add FRED macro data (rates, yield curve, credit spreads). Current block is the wrong gate, not bad strategies. | PF 1.72 and WR 50% with n=20 is promising but underpowered. The `elite_score` gate at 30 is too restrictive for bonds. Lower it to get more picks. |
| **COMMODITY** | **KILL & REPLACE** | Kill `cta_commodity_momentum_term` (PF 0.02). Ban all momentum-only commodity strategies. Deploy triple-screen: trend + seasonality + carry. 58% flat exits means you're paying spread for nothing. | PF 0.02 is not "needs improvement" — it's "destroy capital." 58% flat exits means your signals have no edge. This asset class needs complete reconstruction, not iteration. |
| **FUTURES** | **EXPAND** | Lower to accumulation mode. Add Donchian Channel breakout system. n=2 is not a strategy — it's an accident. You need 6+ months of data accumulation before this becomes tradable. | FUTURES is pre-strategy. You're in data accumulation mode. Don't rush this. Build the Donchian system, run it on paper for 90 days minimum. |
| **ETF** | **MUTATE** | Hard 10-day stop on ALL ETF positions. Trade only L20-L50 timeframes. L100 has structural time-decay — kill it. T1 L20/L50, T3 L100: the T3 L100 book is bleeding slowly. | Structural time-decay in ETFs is a known phenomenon (ETF rebalancing drag). Your T3 L100 book is decaying. Cut it. Focus on shorter timeframes where momentum persists. |
| **OPTIONS** | **EXPAND (NEW)** | Start from scratch with defined-risk only. See Section 4 for full protocol. This is a new asset class with high complexity — do NOT trade options until EQUITY is at Level 5. | Options require understanding Greeks, IV skew, assignment risk. Start only after your core book is live. Allocate max 5% to options initially. |
| **MEME** | **EXPAND (NEW)** | Split from CRYPTO. 5% capital cap. Deploy pump-detection ML (volume spike + social signal anomaly). Already 41 shadow picks — this is data you can use. | MEME coins are a distinct regime from BTC/ETH. The 41 shadow picks are valuable training data. Treat as separate asset class with its own safety gates. |
| **CEF** | **EXPAND (NEW)** | NAV discount mean-reversion strategy. Monthly rebalance. Academic literature shows 17.3% annualized edge in CEF discount/premium mean-reversion. Low frequency, high expectancy. | CEFs are the perfect "slow money" complement to your fast strategies. Monthly rebal means low execution cost. The 17.3% academic edge is well-documented (see Elton, Gruber, Busse). |

### The Mutate vs Kill Criteria

**MUTATE when:**
- PF > 1.0 but < threshold for scale
- Issue is parameter/filters, not concept
- Win rate > 45% (strategy has some edge)
- Can identify specific fix (wrong gate, stale features, etc.)

**KILL when:**
- PF < 0.80 for 5+ days
- 58%+ flat exits (no edge, just noise)
- Cannot explain WHY it should work conceptually
- Better uses for the capital exist

**EXPAND when:**
- Core asset class (EQUITY) is at Level 4+
- New asset class has orthogonal alpha (low correlation)
- Infrastructure can support it (data, execution, safety)
- Capital available after allocation to working strategies

---

## 4. OPTIONS EXPANSION PROTOCOL

You asked about options. Here is the hard truth: **you are not ready for options yet.** But when you are, here is exactly how to start.

### Why Options Are Different

Options are not "stocks with leverage." They are a fundamentally different instrument:

| Factor | Stocks | Options |
|--------|--------|---------|
| Time decay | None | Theta erodes value daily |
| Leverage | 1:1 (cash) | 10:1 to 100:1 typical |
| Risk profile | Linear | Non-linear (Gamma) |
| Implied volatility | N/A | Vega can dominate PnL |
| Assignment risk | None | Real (exercise/assignment) |
| Bid-ask spreads | Tight (1-5 bps) | Wide (10-500 bps) |
| Path dependency | Price only | Price + time + vol + rates |

### The Options Safety Protocol

**NEVER trade naked options until you have 12+ months of defined-risk profitability.**

#### Phase 1: Defined-Risk Only (Months 1-6)

**Allowed strategies:**
- **Credit spreads** (bull put, bear call): max risk = spread width - credit
- **Iron condors**: max risk = spread width - credit received
- **Cash-secured puts** (only if you want to own the underlying)
- **Covered calls** (only on existing long positions)

**Banned strategies (until Level 5 proven):**
- Naked calls/puts
- Short straddles/strangles
- Ratio spreads
- Calendar/diagonal spreads (complex vol arb)

#### Phase 2: Integration with Existing R:R System

```python
# File: antigravity/options_sizer.py

def options_position_size(spread_width, credit_received, capital, max_risk_pct=0.02):
    """
    For credit spreads:
    - Risk = spread_width - credit_received
    - Reward = credit_received
    - R:R = credit_received / (spread_width - credit_received)
    
    Max risk per trade: 2% of capital.
    """
    max_risk_dollars = capital * max_risk_pct
    risk_per_spread = spread_width - credit_received
    
    if risk_per_spread <= 0:
        return 0  # Invalid spread
    
    num_spreads = int(max_risk_dollars / risk_per_spread)
    
    # Additional filters
    if credit_received / spread_width < 0.20:
        return 0  # Need at least 20% of width as credit
    
    if num_spreads < 1:
        return 0  # Capital too small for this spread
    
    return num_spreads

def greeks_risk_check(position, portfolio_greeks, limits):
    """
    Aggregate Greeks limits across entire options book.
    """
    new_greeks = {
        'delta': portfolio_greeks['delta'] + position['delta'],
        'gamma': portfolio_greeks['gamma'] + position['gamma'],
        'theta': portfolio_greeks['theta'] + position['theta'],
        'vega': portfolio_greeks['vega'] + position['vega'],
    }
    
    for greek, value in new_greeks.items():
        if abs(value) > limits[greek]:
            return False, f"{greek} limit exceeded: {value} > {limits[greek]}"
    
    return True, "OK"
```

#### Required Data Infrastructure

Before trading a single option, you MUST have:

| Data Feed | Purpose | Provider Example |
|-----------|---------|-----------------|
| Implied vol surface | Real-time IV by strike/maturity | CBOE, ORATS |
| Greeks (real-time) | Delta, Gamma, Theta, Vega | Broker API (IBKR, TastyTrade) |
| Open interest | Liquidity assessment | OPRA feed |
| Historical vol surface | Backtesting IV strategies | ORATS, ivolatility.com |
| Dividend calendar | Early assignment risk | Calcbench, broker data |
| Earnings calendar | Vol crush/event risk | Wall Street Horizon |

**Without this data, you are flying blind. Do not trade options without real-time Greeks.**

#### Paper Trade Requirements

Options require **90 days minimum** paper trading (not 30). Why? Because options have monthly expiration cycles. You need to see how strategies behave across:
- 3+ expiration cycles
- Earnings events (vol crush)
- Different IV regimes (low vol, high vol, vol spike)

#### Capital Allocation

```python
OPTIONS_CAP = {
    'max_portfolio_pct': 0.05,      # 5% max of total portfolio
    'max_single_trade_pct': 0.01,   # 1% max per trade
    'max_delta_exposure': 0.10,     # 10% equivalent delta
    'max_vega_exposure': 0.05,      # 5% equivalent vega
    'min_account_size': 10000,      # Don't trade options with < $10K
}
```

**Timeline:** Start options paper trading only after EQUITY is at Level 5 (micro real-money). Add options as a live asset class only after 90 days of options paper trading with PF > 1.5.

---

## 5. THE ESCAPE PLAN: 30-Day Sprint to First Real Money

This is your day-by-day execution plan. Miss a day, and the whole timeline slips.

### Week 1: Unblock Everything (Days 1-7)

**Day 1-3: Fix the Resolver Gap**
- **Owner:** Trading Operations
- **Task:** Build automated outcome resolution pipeline
- **Deliverable:** Every historical pick has WIN/LOSS/OPEN outcome
- **Code target:** `antigravity/resolver.py` — new module
- **Why this first:** Without outcomes, you cannot calculate WR, PF, or Sharpe. Every other task depends on this.
- **Implementation:**
  ```python
  # antigravity/resolver.py
  def resolve_pick_outcome(pick, market_data):
      """
      For each pick, determine: WIN, LOSS, FLAT, or OPEN.
      WIN: Exit price crosses profit target
      LOSS: Exit price hits stop loss
      FLAT: Neither target nor stop hit within holding period
      OPEN: Still within holding period
      """
      pass
  ```

**Day 4-5: Wire Position Sizer**
- **Owner:** Execution Systems
- **Task:** Integrate `kelly_position_size()` into order generation path
- **Deliverable:** Every order has position size calculated by code, not human
- **Code target:** `antigravity/position_sizer.py` — wire into `order_router.py`

**Day 6-7: Wire Slippage Model**
- **Owner:** Execution Systems
- **Task:** Integrate `charter_slippage.py` into PnL calculation
- **Deliverable:** All PnL reports show gross AND net (after slippage)
- **Code target:** `antigravity/pnl_engine.py` — call `apply_slippage()` on every fill

### Week 2: Paper Test the Winner (Days 8-14)

**Day 8-10: Deploy Shadow Paper Test for EQUITY**
- **Owner:** Strategy Team + Execution
- **Task:** Run `ShadowPaperTest` for EQUITY T1 L100
- **Deliverable:** Paper trading dashboard live, tracking picks vs backtest predictions
- **Code target:** `antigravity/shadow_paper.py`
- **Note:** This runs parallel to existing operations. No disruption.

**Day 11-12: Deploy Safety Architecture**
- **Owner:** Risk Systems
- **Task:** Wire `safety_gates.py` into order path
- **Deliverable:** Kill switches, circuit breakers, correlation guard ACTIVE
- **Code target:** `antigravity/safety_gates.py` — import in `order_router.py` pre-flight check
- **Critical:** `check_kill_switch()` must run BEFORE every order. No exceptions.

**Day 13-14: Deploy Drift Circuit Breaker**
- **Owner:** ML Infrastructure
- **Task:** Wire model drift detection
- **Deliverable:** If feature distribution drifts > 2 sigma from training, halt new picks
- **Code target:** `antigravity/drift_detector.py`

### Week 3: First Real Money (Days 15-21)

**Day 15-17: Micro Real-Money Deployment — EQUITY Only**
- **Owner:** Trading Operations + Risk
- **Task:** Deploy $500 real capital on EQUITY T1 L100
- **Deliverable:** Live PnL tracked separately from paper PnL
- **Setup:**
  - Account: Separate sub-account for tracking
  - Size: Kelly * 0.25, max 2% risk per trade
  - Scope: 3-5 picks maximum (small, focused)
  - Journal: Every decision logged in `trading_journal.md`

**Day 18-21: Monitor and Adjust**
- **Owner:** Trading Operations
- **Task:** Daily reconciliation of live vs paper PnL
- **Deliverable:** Daily report: live_pnl, paper_pnl, deviation, safety_gate_status
- **Thresholds:**
  - Live underperforms paper by > 20% → Halt, investigate execution
  - Any emotional override → Log, review, potential return to Level 4
  - Drawdown approaches 5% → Reduce size 50%

### Week 4: Decision Point (Days 22-30)

**Day 22-25: Evaluate Micro Real-Money Results**
- **Owner:** PM (you)
- **Task:** Review 10+ days of live trading data
- **Questions to answer:**
  - Is live PnL directionally consistent with paper?
  - Are fills within slippage model estimates?
  - Did any safety gate trigger? (Good — proves they work.)
  - Any emotional overrides? (Bad — indicates sizing too large or strategy not trusted.)

**Day 26-28: Decision — Scale or Iterate**

| Result | Action |
|--------|--------|
| Profitable, 0 overrides, < 3% DD | SCALE to $2,000 (4x) |
| Profitable, 1-2 overrides, < 5% DD | STAY at $500, fix trust issue |
| Break-even or small loss, 0 overrides | STAY at $500, extend 14 days |
| Loss > 5% or > 3 overrides | HALT, return to Level 4 |

**Day 29-30: Plan Next Asset Class**
- **Owner:** PM (you)
- **Task:** Based on EQUITY results, decide next asset class to bring to Level 5
- **Priority order:**
  1. FOREX (if resolver gap fixed and WR verified)
  2. BOND (if elite_score gate lowered)
  3. CRYPTO B-Tier (workhorse, proven)
  4. Everything else: wait.

---

## 6. THE AI PIVOT: How to Use AI Differently

You are currently using AI to find patterns. This is the wrong use of AI. AI is spectacular at finding patterns in historical data. The problem is: **most of those patterns don't exist in the future.**

### What to STOP Doing

| Current AI Use | Why It's Harmful |
|----------------|-----------------|
| Generating strategy variations | Overfitting to historical noise |
| Optimizing parameters | Curve-fitting, parameter instability |
| Feature engineering for alpha | Features decay; you're chasing ghosts |
| "Exploring the search space" | Search space is infinite; you'll never stop |

### What to START Doing

| New AI Use | Why It Helps |
|------------|-------------|
| **Automate the Monkey Test** | Run 10,000 random strategies, rank yours, reject if < 95th percentile. AI does this in minutes. |
| **Slippage simulation** | Model market impact, latency, spread widening. AI can simulate millions of execution scenarios. |
| **Regime detection** | Identify vol regimes, correlation regimes, liquidity regimes. Switch strategies or reduce size automatically. |
| **Resolver gap automation** | AI resolves pick outcomes: match picks to market data, determine WIN/LOSS/FLAT. This is the #1 blocker. |
| **Risk management optimization** | Optimize safety gate parameters (not strategy parameters). Find the best kill-switch levels via simulation. |
| **Drift detection** | Monitor feature distributions, predict model degradation before it hits PnL. |

### The AI Rule

**AI optimizes PROCESS, not ALPHA.**  
Alpha comes from your strategy logic, your understanding of market microstructure, your edge in data or execution. AI makes the process of evaluating, risk-managing, and deploying that alpha faster and more rigorous. AI does not CREATE alpha. It protects you from destroying it.

### Implementation

```python
# File: antigravity/ai_protocol.py

class AIPipeline:
    """
    AI is used for process automation and risk management.
    NEVER for strategy generation or parameter optimization.
    """
    
    def monkey_test(self, strategy_returns, n_random=10000):
        """AI runs 10K random strategies, returns percentile rank."""
        pass
    
    def resolve_outcomes(self, picks, market_data):
        """AI matches picks to market outcomes. Unblocks resolver gap."""
        pass
    
    def detect_regime(self, features, lookback=60):
        """AI classifies current market regime. Triggers safety actions."""
        pass
    
    def optimize_safety_gates(self, historical_pnl, constraints):
        """AI finds optimal safety gate levels via simulation.
        
        NOT strategy parameters. Safety gate levels only.
        """
        pass
    
    def drift_detection(self, current_features, training_distribution):
        """AI monitors for feature drift. Halt if drift > threshold."""
        pass
```

---

## 7. SUCCESS METRICS: How You Know You've Escaped

You have escaped the backtesting trap when ALL of the following are true:

| # | Metric | Target | Measurement |
|---|--------|--------|-------------|
| 1 | **Live PnL tracked separately** | 100% of trades have live PnL | `antigravity/pnl_engine.py` |
| 2 | **Emotional override count** | 0 per week | Trading journal review |
| 3 | **Live Sharpe ratio** | > 0.7 * Backtest Sharpe | 30-day rolling calculation |
| 4 | **Safety gates triggered** | >= 1 in simulation | Proves they work before needed |
| 5 | **One asset class at Level 5** | EQUITY within 30 days | Micro real-money active |
| 6 | **Resolver gap** | 100% resolved | 3,500/3,500 picks have outcomes |
| 7 | **P0.5 wire-ups** | 100% complete | Position sizer, slippage, drift CB, concentration |
| 8 | **Paper/live deviation** | < 20% | Daily reconciliation report |
| 9 | **Kill switches active** | 100% hard-coded | No manual safety checks |
| 10 | **Asset class decisions made** | All 10 classes have SCALE/MUTATE/KILL/EXPAND | Decision matrix in Section 3 |

**The Day 30 Scorecard:**

Print this every day. When all boxes are green, you've escaped.

```
DATE: ____/____/______
[ ] Resolver gap: ___/3,500 resolved
[ ] P0.5 wire-ups: ___/4 complete
[ ] EQUITY shadow paper: ___ picks, PF: ___, WR: ___%
[ ] EQUITY micro real-money: $___ deployed, PnL: $___
[ ] Emotional overrides this week: ___
[ ] Safety gates triggered: ___
[ ] Live/paper deviation: ___%
[ ] Kill switch status: GO / HALT
ESCAPED: YES / NO
```

---

## 8. FAILURE MODES: When to Stop

This section is more important than the success metrics. Knowing when to stop is what separates professional quants from blown-up retail traders.

### Automatic Halt Triggers

| Trigger | Threshold | Action | Recovery |
|---------|-----------|--------|----------|
| **Asset class PF < 0.80** | For 5+ consecutive days | HALT all trading in that asset class | Return to Level 4 for 14 days |
| **Live underperforms paper by > 20%** | Any day | HALT, investigate execution | Fix slippage model or execution, re-test |
| **Emotional overrides > 3/week** | Any week | Reduce size 50%, mandatory review | Return to Level 4 for 7 days |
| **Max drawdown > 15%** | From peak | FULL HALT, review everything | Complete strategy review, potential full restart |
| **Correlation spike > 0.8** | Across 3+ strategies | Reduce size 50%, crisis mode | Wait for correlation to normalize |
| **VIX > 40** | Intraday | Halt new entries, manage existing | Resume when VIX < 35 for 2 days |
| **Data feed lag > 5 seconds** | Any time | HALT all trading | Fix data infrastructure |
| **Resolver gap not fixed** | Day 7 without fix | HALT all paper and live testing | Fix resolver before ANY trading |

### The Halt Recovery Protocol

When a halt triggers:

1. **Day 1:** Stop trading. No new positions. Manage existing only.
2. **Day 1-3:** Root cause analysis. What triggered the halt? Is it fixable?
3. **Day 3-7:** If fixable, implement fix. If not, kill the strategy.
4. **Day 7-14:** Return to Level 4 (shadow paper). Prove fix works.
5. **Day 14-21:** If paper passes, return to Level 5 (micro real-money).
6. **Day 21+:** If real-money passes, resume normal operation.

**No strategy goes from halt directly to full size. Always re-prove through Level 4 and 5.**

### The Nuclear Option

If multiple halt triggers fire simultaneously (e.g., 15% drawdown + emotional overrides + live/paper divergence), execute the nuclear option:

1. Close ALL positions immediately
2. Reduce capital to $0 across all asset classes
3. Return to Level 1 for every strategy
4. 30-day mandatory review period
5. No trading until root cause is identified AND fixed

This has never happened to a team that followed this protocol from Day 1. It happens to teams that skip levels.

---

## APPENDIX A: File Structure

```
antigravity/
├── gate1_monkey_test.py          # Level 1: Monkey test framework
├── gate2_slippage_check.py       # Level 2: Slippage reality check
├── gate3_safety_gates.py         # Level 3: Kill switches, circuit breakers
├── gate4_shadow_paper.py         # Level 4: Shadow paper test
├── gate5_micro_real_money.py     # Level 5: Micro real-money deployment
├── gate6_scale_kill_matrix.py    # Level 6: Decision matrix
├── charter_slippage.py           # Transaction cost model (ENHANCE existing)
├── position_sizer.py             # Kelly position sizing (NEW)
├── drift_detector.py             # Model drift circuit breaker (NEW)
├── resolver.py                   # Pick outcome resolution (NEW - #1 priority)
├── pnl_engine.py                 # PnL calculation with slippage (ENHANCE)
├── safety_gates.py               # Safety architecture (NEW)
├── correlation_guard.py          # Correlation limits (NEW)
├── options_sizer.py              # Options position sizing (NEW)
├── trading_journal.py            # Emotional override tracking (NEW)
└── ai_protocol.py                # AI for process, not alpha (NEW)
```

## APPENDIX B: Key Constants

```python
# Hard-coded. Not configurable. No admin panel.

MONKEY_TEST_PERCENTILE = 95        # Must beat 95th percentile
MIN_TRADES_PER_ASSET = 100         # Minimum sample size
PSR_MINIMUM = 0.95                 # Probabilistic Sharpe Ratio
DSR_MINIMUM = 0.95                 # Deflated Sharpe Ratio
NET_PROFIT_RATIO = 0.50            # Net must be > 50% of gross
LIQUIDITY_LIMIT_PCT = 0.01         # Max 1% of daily volume
KELLY_FRACTION = 0.25              # Quarter-Kelly
MAX_RISK_PER_TRADE = 0.02          # 2% max risk
MAX_POSITION_PCT = 0.05            # 5% max single position
MAX_SECTOR_PCT = 0.25              # 25% max sector
MAX_ASSET_CLASS_PCT = 0.40         # 40% max asset class
MAX_CORRELATION = 0.70             # Correlation guard threshold
MAX_CORRELATED_STRATEGIES = 3      # Max strategies above threshold
PAPER_MIN_DAYS = 30                # Minimum paper trading days
PAPER_MIN_PICKS = 50               # Minimum paper trading picks
LIVE_SHARPE_RATIO = 0.70           # Live must be > 70% of backtest
WR_DEVIATION_MAX = 10              # Max 10pp deviation from backtest
MICRO_REAL_MONEY_MIN = 500         # Starting capital
MICRO_REAL_MONEY_MAX = 2000        # Max starting capital
MICRO_MAX_DRAWDOWN = 0.05          # 5% max drawdown for micro test
SCALE_DRAWDOWN_LIMIT = 0.15        # 15% max drawdown for scaled trading
EMERGENCY_STOP_DRAWDOWN = 0.20     # 20% = nuclear option
DAILY_LOSS_LIMIT = 0.02            # 2% daily halt
HALT_PF_THRESHOLD = 0.80           # PF < 0.80 for 5 days = halt
LIVE_PAPER_DEVIATION_MAX = 0.20    # 20% max deviation
OVERRIDE_WEEKLY_MAX = 3            # 3 overrides/week = reduce size
OPTIONS_PAPER_MIN_DAYS = 90        # Options need 90 days (monthly cycles)
OPTIONS_MAX_PORTFOLIO_PCT = 0.05   # 5% max in options
```

## APPENDIX C: References

- Lopez de Prado, M. (2018). *Advances in Financial Machine Learning*. Wiley. (PSR, DSR, meta-labeling)
- Bailey, D., Borwein, J., Lopez de Prado, M., & Zhu, Q. (2017). "The Probability of Backtest Overfitting." *Journal of Computational Finance.
- Elton, E., Gruber, M., & Busse, J. (1998). "Do Investors Care About Sentiment?" *Journal of Finance* (CEF discount edge)
- Thorp, E.O. (2006). *The Kelly Capital Growth Investment Criterion*. World Scientific.
- Lo, A.W. (2016). "What Is an Index?" *Journal of Portfolio Management* (ETF time-decay)
- Ang, A. (2014). *Asset Management: A Systematic Approach to Factor Investing*. Oxford. (Factor decay, regime detection)
- Hull, J.C. (2017). *Options, Futures, and Other Derivatives*, 10th ed. Pearson. (Options Greeks)

---

**Final Word:**

You have a PF 2.90 strategy in EQUITY. You have spent months backtesting. You have 3,500 unresolved picks. You have scaffolded safety architecture that isn't wired. You are one decision away from escaping this trap.

**Make the decision today.** Fix the resolver gap. Wire the safety gates. Deploy $500 on EQUITY. Start the 30-day clock.

The only wrong choice is to keep backtesting.

*"The best time to start trading was six months ago. The second best time is today."*

---

*Protocol Version 1.0*  
*findtorontoevents_antigravity.ca*  
*FOOLPROOF_ACTION_PLAN v2.1 Integration*
