/**
 * Regression tests for passesHighConvictionPick v3 (audit_dashboard/hc_filter.js).
 * Run: node tests/test_hc_filter.js
 */
'use strict';

const assert = require('assert');
const path = require('path');
const hcPath = path.join(__dirname, '..', 'audit_dashboard', 'hc_filter.js');
const { passesHighConvictionPick, filterHighConvictionOrdered, resetHcGateParamsCache } = require(
  hcPath
);

/** v3: score drives gate 1 (not elite). Min score 50 or 40–49 with trust >= 8. */
function basePick(overrides) {
  return Object.assign(
    {
      symbol: 'BTCUSDT',
      asset_class: 'CRYPTO',
      strategy: 'keltner',
      trust_score: 6,
      strat_fwd_wr: 0.55,
      strat_fwd_trades: 10,
      elite_score: 50,
      trust_tier: 'PROVEN',
      direction: 'LONG',
      regime: 'neutral',
      confidence: 0.80,
      score: 75,  // post-hygiene Gate 10: scoreEliteFloor=70 (the only edge filter)
    },
    overrides || {}
  );
}

function test(name, fn) {
  try {
    fn();
    console.log('ok —', name);
  } catch (e) {
    console.error('FAIL —', name);
    throw e;
  }
}

test('v3 PROVEN pick passes all gates', () => {
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        trust_tier: 'PROVEN',
      })
    ),
    true
  );
});

test('SANDBOX trust tier blocked', () => {
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        trust_tier: 'SANDBOX',
      })
    ),
    false
  );
});

test('fwdTrades < 5 fails', () => {
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        strat_fwd_trades: 3,
        trust_tier: 'PROVEN',
      })
    ),
    false
  );
});

test('score below absolute floor fails', () => {
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        score: 35,
        trust_tier: 'PROVEN',
      })
    ),
    false
  );
});

test('crypto DOTUSDT fear_greed passes (no source_systems)', () => {
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOTUSDT',
        strategy: 'st_fear_greed_contrarian_v1',
      })
    ),
    true
  );
});

test('EQUITY NVDA passes same v3 gates', () => {
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'NVDA',
        asset_class: 'EQUITY',
        strategy: 'other',
      })
    ),
    true
  );
});

test('SHORT in bull without PROVEN fails', () => {
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        direction: 'SHORT',
        regime: 'strong_bull',
        trust_tier: 'DEVELOPING',
      })
    ),
    false
  );
});

test('overconfidence high conf + low trades fails', () => {
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        confidence: 0.95,
        strat_fwd_trades: 10,
        trust_tier: 'PROVEN',
      })
    ),
    false
  );
});

test('wf_verdict FAILING blocked', () => {
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        wf_verdict: 'FAILING',
        trust_tier: 'PROVEN',
      })
    ),
    false
  );
});

test('independentGroupsMin=3 when source_systems present', () => {
  global.window = { __HC_GATE_PARAMS__: { independentGroupsMin: 3 } };
  resetHcGateParamsCache();
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        source_systems: 'alpha_engine, luxalgo_filters, regime_terminal',
      })
    ),
    true
  );
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        source_systems: 'alpha_engine, luxalgo_filters',
      })
    ),
    false
  );
  delete global.window;
  resetHcGateParamsCache();
});

test('stamped tier A path bypasses Gate 8 independent consensus when contract matches', () => {
  global.window = { __HC_GATE_PARAMS__: { independentGroupsMin: 3, tierSABypassIndependentConsensus: true } };
  resetHcGateParamsCache();
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'LINKUSDT',
        strategy: 'st_fear_greed_contrarian_v1',
        hf_conviction_tier: 'A',
        source_systems: 'alpha_engine',
      })
    ),
    true
  );
  delete global.window;
  resetHcGateParamsCache();
});

test('stamped tier B path still enforces Gate 8 independent consensus', () => {
  global.window = { __HC_GATE_PARAMS__: { independentGroupsMin: 3, tierSABypassIndependentConsensus: true } };
  resetHcGateParamsCache();
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'BTCUSDT',
        hf_conviction_tier: 'B',
        source_systems: 'alpha_engine',
      })
    ),
    false
  );
  delete global.window;
  resetHcGateParamsCache();
});

test('stamped tier B bypass reason is accepted even when symbol is not in legacy contract list', () => {
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'ARBUSDT',
        hf_conviction_tier: 'B',
        hf_conviction_reasons: ['bypass_tier_b_3of5_criteria_conf0.82'],
      })
    ),
    true
  );
});

test('GATE 9: second correlated LONG blocked after first passes (registry)', () => {
  globalThis._hcPassedSyms = {};
  const eth = basePick({ symbol: 'ETHUSDT', trust_tier: 'PROVEN' });
  const sol = basePick({ symbol: 'SOLUSDT', trust_tier: 'PROVEN' });
  assert.strictEqual(passesHighConvictionPick(eth), true);
  globalThis._hcPassedSyms.ETHUSDT = 'LONG';
  assert.strictEqual(passesHighConvictionPick(sol), false);
  delete globalThis._hcPassedSyms;
});

test('GATE 9: opposite direction on neighbor does not block', () => {
  globalThis._hcPassedSyms = {};
  const eth = basePick({ symbol: 'ETHUSDT', trust_tier: 'PROVEN' });
  const solShort = basePick({
    symbol: 'SOLUSDT',
    trust_tier: 'PROVEN',
    direction: 'SHORT',
    regime: 'neutral',
  });
  assert.strictEqual(passesHighConvictionPick(eth), true);
  globalThis._hcPassedSyms.ETHUSDT = 'LONG';
  assert.strictEqual(passesHighConvictionPick(solShort), true);
  delete globalThis._hcPassedSyms;
});

test('filterHighConvictionOrdered drops second correlated same-direction pick', () => {
  const out = filterHighConvictionOrdered([
    basePick({ symbol: 'ETHUSDT', trust_tier: 'PROVEN' }),
    basePick({ symbol: 'SOLUSDT', trust_tier: 'PROVEN' }),
  ]);
  assert.strictEqual(out.length, 1);
  assert.strictEqual(out[0].symbol, 'ETHUSDT');
});

// ── GATE 10 v3.3 — 3-path edge filter (2026-04-11 normalize_pnl_units rollback) ──
// v3.3 restores Gate 10 v2 semantics after Antigravity peer commit fc79cd60ae
// proved closed_picks_hygiene.normalize_pnl_units had the unit convention
// backwards. The "post-hygiene" Gate 10 v3.2 ratchet was based on corrupted
// data. Real PERCENT-form numbers show all 3 paths positive:
//   score>=70   PF 21.29 (n=212)
//   elite>=80   PF 18.36 (n=269)
//   conf>=0.75  PF 1.65  (n=1120)
delete globalThis._hcPassedSyms;

test('GATE 10 v3.3: score>=70 alone passes (score path)', () => {
  delete globalThis._hcPassedSyms;
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        score: 75,
        confidence: 0.50,
        elite_score: 0,
      })
    ),
    true
  );
});

test('GATE 10 v3.3: confidence>=0.75 alone passes (confidence path)', () => {
  delete globalThis._hcPassedSyms;
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        score: 60,
        confidence: 0.80,
        elite_score: 0,
      })
    ),
    true
  );
});

test('GATE 10 v3.3: elite_score>=60 alone passes (elite path)', () => {
  delete globalThis._hcPassedSyms;
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        score: 60,
        confidence: 0.50,
        elite_score: 65,
      })
    ),
    true
  );
});

test('GATE 10 v3.3: all three below floors FAILS', () => {
  delete globalThis._hcPassedSyms;
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        score: 60,
        confidence: 0.50,
        elite_score: 50,
      })
    ),
    false
  );
});

test('GATE 10 v3.3: score=70 boundary passes', () => {
  delete globalThis._hcPassedSyms;
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        score: 70,
        confidence: 0.50,
        elite_score: 0,
      })
    ),
    true
  );
});

test('GATE 10 v3.3: disabled when all three floors=0 in config', () => {
  delete globalThis._hcPassedSyms;
  global.window = { __HC_GATE_PARAMS__: { eliteScoreFloor: 0, confidenceEdgeFloor: 0, scoreEliteFloor: 0 } };
  resetHcGateParamsCache();
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        score: 60,
        confidence: 0.50,
        elite_score: 50,
      })
    ),
    true
  );
  delete global.window;
  resetHcGateParamsCache();
});

// ── GATE 10 v3.4 — 4th path: recent-proven strategy list ──
test('GATE 10 v3.4: recent-proven strategy passes despite low score/elite/conf', () => {
  delete globalThis._hcPassedSyms;
  global.window = {
    __HC_GATE_PARAMS__: {
      recentProvenStrategies: ['st_rsi_vol_bounce'],
      recentProvenMinLast10Wr: 60,
      recentProvenMinPf: 3,
      recentProvenMinTrades: 30,
    },
  };
  resetHcGateParamsCache();
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        strategy: 'st_rsi_vol_bounce',
        // All 3 existing paths below their floors:
        score: 60,
        elite_score: 50,
        confidence: 0.50,
        // But strategy is in RECENT_PROVEN_STRATEGIES with strong fwd stats:
        strat_fwd_last10_wr: 90,
        strat_fwd_pf: 124.95,
        strat_fwd_trades: 40,
        strat_fwd_wr: 0.93,
      })
    ),
    true
  );
  // Sanity: same pick NOT in proven list still fails (below 3 floors).
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        strategy: 'some_other_strat',
        score: 60,
        elite_score: 50,
        confidence: 0.50,
        strat_fwd_last10_wr: 90,
        strat_fwd_pf: 124.95,
        strat_fwd_trades: 40,
      })
    ),
    false
  );
  delete global.window;
  resetHcGateParamsCache();
});

// ── GATE 10 v3.5 — 5th path: diversification whitelist ──
test('GATE 10 v3.5: diversification whitelist passes regardless of score/elite/conf', () => {
  delete globalThis._hcPassedSyms;
  global.window = {
    __HC_GATE_PARAMS__: { diversificationStrategies: ['MeanReversionBB'] },
  };
  resetHcGateParamsCache();
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        strategy: 'MeanReversionBB',
        score: 60,
        confidence: 0.50,
        elite_score: 0,
      })
    ),
    true
  );
  delete global.window;
  resetHcGateParamsCache();
});

test('GATE 10 v3.5: non-whitelist strategy still gated by score/elite/conf', () => {
  delete globalThis._hcPassedSyms;
  global.window = {
    __HC_GATE_PARAMS__: { diversificationStrategies: ['MeanReversionBB'] },
  };
  resetHcGateParamsCache();
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        strategy: 'random_other_strategy',
        score: 60,
        confidence: 0.50,
        elite_score: 0,
      })
    ),
    false
  );
  delete global.window;
  resetHcGateParamsCache();
});

// ── GATE 10 v3.6 — conf-path drain exclusion ──
test('GATE 10 v3.6: drain strategy with high conf is BLOCKED from conf path', () => {
  delete globalThis._hcPassedSyms;
  global.window = {
    __HC_GATE_PARAMS__: { confidenceEdgeExcludeStrategies: ['ML Ranker'] },
  };
  resetHcGateParamsCache();
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        strategy: 'ML Ranker',
        score: 60,
        confidence: 0.85,
        elite_score: 0,
      })
    ),
    false
  );
  delete global.window;
  resetHcGateParamsCache();
});

test('GATE 10 v3.6: drain strategy can still pass via score>=70 path', () => {
  delete globalThis._hcPassedSyms;
  global.window = {
    __HC_GATE_PARAMS__: { confidenceEdgeExcludeStrategies: ['ML Ranker'] },
  };
  resetHcGateParamsCache();
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        strategy: 'ML Ranker',
        score: 75,           // passes scoreEliteFloor
        confidence: 0.85,    // would pass confEdge but excluded
        elite_score: 0,
      })
    ),
    true
  );
  delete global.window;
  resetHcGateParamsCache();
});

console.log('\nAll HC filter regression tests passed.');
