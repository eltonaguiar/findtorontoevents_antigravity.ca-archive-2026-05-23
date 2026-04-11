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

// ── GATE 10 v3.2 — Score-only edge filter (2026-04-11 post-hygiene) ──
// After 3-pass closed_picks_hygiene, only score>=70 has PF>1.4 on the live
// ledger. confidence>=0.75 (PF 1.00) and elite_score>=60 (PF 1.13) had no
// real edge, so eliteScoreFloor and confidenceEdgeFloor are now 0 by default.
delete globalThis._hcPassedSyms;

test('GATE 10 v3.2: score>=70 passes (the only edge filter post-hygiene)', () => {
  delete globalThis._hcPassedSyms;
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',  // not in corrPairs
        score: 75,
        confidence: 0.50,
        elite_score: 0,
      })
    ),
    true
  );
});

test('GATE 10 v3.2: score<70 FAILS even with high confidence (post-hygiene: conf has no edge)', () => {
  delete globalThis._hcPassedSyms;
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        score: 65,
        confidence: 0.90,
        elite_score: 100,
      })
    ),
    false
  );
});

test('GATE 10 v3.2: score=69 just below floor FAILS', () => {
  delete globalThis._hcPassedSyms;
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        score: 69,
      })
    ),
    false
  );
});

test('GATE 10 v3.2: score=70 exactly at floor PASSES', () => {
  delete globalThis._hcPassedSyms;
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        score: 70,
      })
    ),
    true
  );
});

test('GATE 10 v3.2: legacy paths can still be enabled via config override', () => {
  delete globalThis._hcPassedSyms;
  // Re-enable confidence path for backwards-compat scenarios
  global.window = { __HC_GATE_PARAMS__: { confidenceEdgeFloor: 0.75, scoreEliteFloor: 0 } };
  resetHcGateParamsCache();
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
        score: 60,
        confidence: 0.85,
        elite_score: 0,
      })
    ),
    true
  );
  delete global.window;
  resetHcGateParamsCache();
});

test('GATE 10 v3.2: disabled when all three floors=0 in config', () => {
  delete globalThis._hcPassedSyms;
  global.window = { __HC_GATE_PARAMS__: { eliteScoreFloor: 0, confidenceEdgeFloor: 0, scoreEliteFloor: 0 } };
  resetHcGateParamsCache();
  assert.strictEqual(
    passesHighConvictionPick(
      basePick({
        symbol: 'DOGEUSDT',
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

console.log('\nAll HC filter regression tests passed.');
