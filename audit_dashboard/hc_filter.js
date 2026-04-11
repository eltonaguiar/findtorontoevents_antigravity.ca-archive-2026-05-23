/**
 * HIGH CONVICTION preset filter v3 — shared hard gates + stamped HF tier / per-class contract.
 * Node: loads config/hc_gate_params.json at require time. Browser: fetches same JSON on init (see initHcGateParamsForAudit).
 * Optional override: window.__HC_GATE_PARAMS__ (shallow merge).
 */
/* eslint-disable no-var */

function hcMergeShallow(base, over) {
  var out = {};
  var k;
  for (k in base) {
    if (Object.prototype.hasOwnProperty.call(base, k)) out[k] = base[k];
  }
  if (over) {
    for (k in over) {
      if (Object.prototype.hasOwnProperty.call(over, k)) out[k] = over[k];
    }
  }
  return out;
}

/** Embedded defaults — keep in sync with config/hc_gate_params.json */
var HC_GATE_PARAMS_EMBEDDED = {
  scoreAbsoluteFloor: 40,
  scoreCompoundFloor: 50,
  scoreCompoundTrustMin: 8,
  trustTierBlacklist: ['SANDBOX', 'UNPROVEN', 'PROBATION', 'DEMOTED'],
  trustScoreMinCrypto: 6,
  trustScoreMinOther: 5,
  forwardTradesMin: 5,
  forwardWRMinPct: 45,
  confidenceMax: 0.90,
  confidenceFwdTradesMax: 20,
  confidenceExtremeMax: 0.95,
  confidenceExtremeFwdTradesMax: 30,
  longBlockedInBear: true,
  bearRegimes: ['bear', 'trending_down', 'crash', 'distribution'],
  shortBlockedInBull: true,
  bullRegimes: ['bull', 'trending_up', 'strong_bull'],
  shortInBullRequiresProven: true,
  rejectWalkForwardFailing: true,
  independentGroupsMin: 3,
  tierSABypassIndependentConsensus: true,
  signalGroups: {
    ml_engine: [
      'alpha_engine', 'alpha_engine_fast', 'ml_crypto_pred', 'ml_crypto_pred_v12',
      'mercury2', 'predictions', 'crypto_ml_edge', 'dna_winner_picks',
    ],
    technical: [
      'luxalgo_filters', 'rapid_fire', 'breakout_b_ml', 'breakout_c_spike',
      'baby_strats_forward', 'tsmom_strategy', 'super_signals',
    ],
    regime_group: [
      'regime_terminal', 'battleground', 'quan_engine', 'fear_greed_contrarian',
    ],
    prediction_market: [
      'pm_whale_signals', 'pm_kalshi_signals', 'prediction_market_consensus',
      'pm_momentum_signals',
    ],
    copy_trader: [
      'copy_trader_highscore', 'copy_trader_intel', 'copy_trader_clones',
      'copy_trader_consensus',
    ],
    ai_challenge: [
      'ai_challenge_antigravity', 'ai_challenge_grok', 'ai_challenge_mercury',
      'claude_gainer_st', 'chatgpt_combined', 'kimi_riseoftheclaw',
    ],
    fundamentals: [
      'pead_earnings_drift', 'quality_minus_junk', 'quality_value', 'earnings_drift',
    ],
  },
  corrPairs: {
    ETHUSDT: ['SOLUSDT', 'AVAXUSDT', 'NEARUSDT'],
    SOLUSDT: ['ETHUSDT', 'AVAXUSDT', 'NEARUSDT'],
    BTCUSDT: ['ETHUSDT', 'BNBUSDT'],
    BNBUSDT: ['BTCUSDT'],
    AVAXUSDT: ['ETHUSDT', 'SOLUSDT'],
    NEARUSDT: ['ETHUSDT', 'SOLUSDT'],
  },
  // 2026-04-11 v3.3: ROLLBACK of v3.2 because normalize_pnl_units had the
  // unit convention backwards (Antigravity peer commit fc79cd60ae). Gate 10
  // restored to v2 with 3 paths active. Pre-hygiene PERCENT-form numbers:
  //   score>=70   PF 21.29  WR 88.2% (n=212)
  //   elite>=80   PF 18.36  WR 87.0% (n=269)
  //   conf>=0.75  PF 1.65   WR 54.7% (n=1120)
  eliteScoreFloor: 60,
  confidenceEdgeFloor: 0.75,
  scoreEliteFloor: 70,
  // 2026-04-11 Gate 10 v3.4 — 4th path: RECENT_PROVEN strategies.
  // Gate 10 v3.3 (3 paths) admits only ~3.7% of active picks even though HC
  // closed PF 7.83 WR 81.2% vs baseline. 4th path surfaces picks from
  // strategies that are leaderboard-proven with recent fwd + decay-aware
  // last10_wr >= recentProvenMinLast10Wr, fwd_pf >= recentProvenMinPf,
  // fwd_trades >= recentProvenMinTrades. Strategy list is built nightly from
  // dashboard_data.json.leaderboard (see config/hc_gate_params.json).
  recentProvenMinLast10Wr: 60,
  recentProvenMinPf: 3,
  recentProvenMinTrades: 30,
  recentProvenStrategies: [],
  // 2026-04-11 Gate 10 v3.5 — 5th path: DIVERSIFICATION whitelist.
  // Addresses agent:opus-hc-audit:edge-bucket-concentration finding that
  // Gate 10 v3.3 buckets are 95.5% st_fear_greed_contrarian. These 4 are
  // tier-2 non-st_*, non-LONG-only goldmines from different families.
  // Pre-vetted at config time — no per-pick threshold check (which would
  // trigger the strat_fwd_* lookahead bias). See:
  //   config/hc_diversification_strategies.json
  //   tools/find_diversification_candidates.py
  diversificationStrategies: [
    'MeanReversionBB',
    'claude_ml_moderate_mut',
    'strong consensus (alpha_engine, ml_crypto_pred)',
    'quality-minus-junk',
  ],
  // 2026-04-11 Gate 10 v3.6 — drain exclusion for conf-only path.
  // Peer agent:opus-hc-audit:confidence-inversion-SOLVED found these 5
  // strategies are admitted EXCLUSIVELY via conf>=0.75 (none pass score
  // /elite/method_a). They drag the conf bucket WR by ~1.35pp and -109%
  // PnL. Excluding from conf path doesn't affect the goldmines.
  confidenceEdgeExcludeStrategies: [
    'ML Ranker',
    'claude_gainer_1h',
    'extreme_oversold_bounce',
    'connors_rsi2',
    'hyperopt_connors_rsi2',
  ],
};

/** Mirrors config/hf_conviction_tiers.json — stamped-tier contract (per-class). */
var HF_TIER_CONTRACT = {
  fearGreedSubstrings: ['fear_greed_contrarian'],
  tierSSymbols: ['DOTUSDT', 'SUIUSDT', 'LTCUSDT', 'NEARUSDT', 'XRPUSDT'],
  tierAExtraSymbols: ['LINKUSDT', 'ATOMUSDT', 'AVAXUSDT', 'SOLUSDT', 'ADAUSDT', 'BNBUSDT'],
  tierBMajors: ['BTCUSDT', 'ETHUSDT'],
  nonCryptoTierAStrats: ['pead_earnings_drift', 'quality_value'],
  nonCryptoTierBStrats: [
    'pead_earnings_drift', 'quality_minus_junk', 'quality_value', 'earnings_drift',
  ],
};

var _HC_PARAMS_CACHE = null;

function resetHcGateParamsCache() {
  _HC_PARAMS_CACHE = null;
}

function _loadFileParamsNode() {
  if (typeof require === 'undefined' || typeof __dirname === 'undefined') return null;
  try {
    var fs = require('fs');
    var path = require('path');
    var fp = path.join(__dirname, '..', 'config', 'hc_gate_params.json');
    var raw = fs.readFileSync(fp, 'utf8');
    var j = JSON.parse(raw);
    delete j._doc;
    return j;
  } catch (e) {
    return null;
  }
}

function getHcGateParams() {
  if (_HC_PARAMS_CACHE) return _HC_PARAMS_CACHE;
  var fileP = _loadFileParamsNode();
  var merged = hcMergeShallow(HC_GATE_PARAMS_EMBEDDED, fileP);
  if (typeof window !== 'undefined' && window.__HC_GATE_PARAMS__) {
    merged = hcMergeShallow(merged, window.__HC_GATE_PARAMS__);
  }
  _HC_PARAMS_CACHE = merged;
  return merged;
}

/**
 * Browser: fetch deployed config/hc_gate_params.json and merge into runtime params.
 * Tries URL relative to current page (audit_dashboard/index.html -> ../config/...).
 */
function initHcGateParamsForAudit() {
  if (typeof window === 'undefined' || !window.fetch) return;
  var path = window.location.pathname || '/';
  var urlA = new URL('../config/hc_gate_params.json', window.location.origin + path).toString();
  var urlB = new URL('config/hc_gate_params.json', window.location.origin + path).toString();
  var urls = [urlA, urlB];
  var idx = 0;
  function tryNext() {
    if (idx >= urls.length) return;
    var u = urls[idx++];
    window
      .fetch(u, { credentials: 'same-origin' })
      .then(function (r) {
        if (!r.ok) throw new Error('bad status');
        return r.json();
      })
      .then(function (j) {
        if (!j || typeof j !== 'object') throw new Error('bad json');
        delete j._doc;
        window.__HC_GATE_PARAMS__ = hcMergeShallow(window.__HC_GATE_PARAMS__ || {}, j);
        resetHcGateParamsCache();
      })
      .catch(function () {
        tryNext();
      });
  }
  tryNext();
}

function _normalizeAssetClass(pick) {
  var assetClass = String(pick.asset_class || pick.asset_class_type || '').toUpperCase();
  if (assetClass === 'STOCKS' || assetClass === 'PENNY_STOCK' || assetClass === 'EQUITIES') assetClass = 'EQUITY';
  if (assetClass === 'COMMODITIES') assetClass = 'COMMODITY';
  if (!assetClass) assetClass = 'CRYPTO';
  return assetClass;
}

/**
 * Stamped hf_conviction_tier (S/A/B) must match per-class contract (aligns with conviction_stack classify).
 */
function passesPerAssetTierContract(pick) {
  var tier = String(pick.hf_conviction_tier || '').toUpperCase();
  if (tier !== 'S' && tier !== 'A' && tier !== 'B') return false;
  var ac = _normalizeAssetClass(pick);
  var sym = String(pick.symbol || '').toUpperCase();
  var strat = String(pick.strategy || '').toLowerCase();
  var C = HF_TIER_CONTRACT;
  if (ac !== 'CRYPTO') {
    var frags = tier === 'A' ? C.nonCryptoTierAStrats : C.nonCryptoTierBStrats;
    if (tier === 'A' || tier === 'B') {
      for (var i = 0; i < frags.length; i++) {
        if (strat.indexOf(frags[i]) !== -1) return true;
      }
    }
    return false;
  }
  var fear = false;
  var fi;
  for (fi = 0; fi < C.fearGreedSubstrings.length; fi++) {
    if (strat.indexOf(C.fearGreedSubstrings[fi]) !== -1) {
      fear = true;
      break;
    }
  }
  if (tier === 'S' && fear && C.tierSSymbols.indexOf(sym) !== -1) return true;
  if (
    tier === 'A' &&
    fear &&
    (C.tierSSymbols.indexOf(sym) !== -1 || C.tierAExtraSymbols.indexOf(sym) !== -1)
  ) {
    return true;
  }
  if (tier === 'B' && C.tierBMajors.indexOf(sym) !== -1) return true;
  if (tier === 'B' && String(pick.trade_timeframe || pick.timeframe || '').toUpperCase() === 'INTRADAY') {
    return true;
  }
  return false;
}

function hasBypassTierReason(pick) {
  var raw = pick && pick.hf_conviction_reasons;
  var reasons = Array.isArray(raw) ? raw : raw ? [raw] : [];
  for (var i = 0; i < reasons.length; i++) {
    var reason = String(reasons[i] || '').toLowerCase();
    if (reason.indexOf('bypass_tier_a_') === 0 || reason.indexOf('bypass_tier_b_') === 0) {
      return true;
    }
  }
  return false;
}

function countIndependentGroups(pick, groups) {
  var raw = pick.source_systems || pick.agreeing_sources || '';
  var sources;
  if (Array.isArray(raw)) {
    sources = raw.map(function (s) {
      return s.trim().toLowerCase().replace(/_(standalone|live_signals|signal_tracking)$/, '');
    });
  } else {
    sources = String(raw)
      .split(/[,;|]/)
      .map(function (s) {
        return s.trim().toLowerCase();
      })
      .filter(Boolean);
  }
  if (sources.length === 0) return 0;
  var seen = {};
  var gname, members, gi, si, src, m;
  for (si = 0; si < sources.length; si++) {
    src = sources[si];
    for (gname in groups) {
      if (!Object.prototype.hasOwnProperty.call(groups, gname)) continue;
      if (seen[gname]) continue;
      members = groups[gname];
      for (gi = 0; gi < members.length; gi++) {
        m = String(members[gi]).toLowerCase();
        if (src.indexOf(m) !== -1) {
          seen[gname] = 1;
          break;
        }
      }
    }
  }
  return Object.keys(seen).length;
}

/**
 * Shared gates 1–9. If opt.skipIndependentConsensus, Gate 8 is skipped (stamped S/A/B tier path).
 */
function evaluateHcGates1to9(pick, opt) {
  opt = opt || {};
  var skipIndependentConsensus = !!opt.skipIndependentConsensus;
  var p = pick || {};
  var params = getHcGateParams();

  var sc = Number(p.score || 0);
  var trust = Number(p.trust_score || p.trust_score_1 || 0);
  var trustTier = String(p.trust_tier || '').toUpperCase();
  if (!trustTier && typeof getTrustTier === 'function') {
    trustTier = String(getTrustTier(p).tier || '').toUpperCase();
  }
  var fwdWr = Number(p.strat_fwd_wr || p.forward_wr || 0);
  if (fwdWr > 1.5) fwdWr = fwdWr / 100;
  var fwdN = parseInt(
    String(p.strat_fwd_trades != null ? p.strat_fwd_trades : p.forward_trades || 0),
    10
  ) || 0;
  var cf = Number(p.confidence || 0);
  if (cf > 1) cf = cf / 100;
  var direction = String(p.direction || p.signal_type || 'LONG').toUpperCase();
  var regime = String(p.regime_at_entry || p.market_regime || p.regime || '').toLowerCase();
  var assetClass = _normalizeAssetClass(p);

  if (sc < (params.scoreAbsoluteFloor || 40)) return false;
  if (sc < (params.scoreCompoundFloor || 50) && trust < (params.scoreCompoundTrustMin || 8)) return false;

  var ttu = trustTier;
  var bl = params.trustTierBlacklist || [];
  for (var i = 0; i < bl.length; i++) {
    if (ttu === String(bl[i] || '').toUpperCase()) return false;
  }

  if (fwdN < (params.forwardTradesMin || 5)) return false;
  if (fwdWr < (Number(params.forwardWRMinPct) || 45) / 100) return false;

  var trustFloor =
    assetClass === 'CRYPTO'
      ? params.trustScoreMinCrypto || 6
      : params.trustScoreMinOther || 5;
  if (trust < trustFloor) return false;

  var cxMax = params.confidenceExtremeMax || 0.95;
  var cxFwd = params.confidenceExtremeFwdTradesMax || 30;
  if (cf > cxMax && fwdN < cxFwd) return false;
  var cMax = params.confidenceMax || 0.90;
  var cFwd = params.confidenceFwdTradesMax || 20;
  if (cf > cMax && fwdN < cFwd) return false;

  var bearList = params.bearRegimes || ['bear', 'trending_down', 'crash', 'distribution'];
  var bullList = params.bullRegimes || ['bull', 'trending_up', 'strong_bull'];
  if (params.longBlockedInBear && direction === 'LONG') {
    for (var bi = 0; bi < bearList.length; bi++) {
      if (regime.indexOf(bearList[bi]) !== -1) return false;
    }
  }
  if (params.shortBlockedInBull && direction === 'SHORT') {
    for (var ui = 0; ui < bullList.length; ui++) {
      if (regime.indexOf(bullList[ui]) !== -1) {
        if (params.shortInBullRequiresProven && ttu !== 'PROVEN') return false;
      }
    }
  }

  var wf = String(p.wf_verdict || p.wf_verdict_class || p.walk_forward_verdict || '').toUpperCase();
  if (params.rejectWalkForwardFailing && wf === 'FAILING') return false;

  var igMin = Number(params.independentGroupsMin) || 0;
  if (!skipIndependentConsensus && igMin > 0) {
    var sources = p.source_systems || p.agreeing_sources || '';
    var hasSources = Array.isArray(sources) ? sources.length > 0 : String(sources).trim().length > 0;
    if (hasSources) {
      var ngrp = countIndependentGroups(p, params.signalGroups || {});
      if (ngrp < igMin) return false;
    }
  }

  var corrPairs = params.corrPairs || {};
  var symU = String(p.symbol || '').toUpperCase();
  var reg =
    typeof globalThis !== 'undefined' &&
    globalThis._hcPassedSyms &&
    typeof globalThis._hcPassedSyms === 'object'
      ? globalThis._hcPassedSyms
      : null;
  if (reg && symU && Object.prototype.hasOwnProperty.call(corrPairs, symU)) {
    var neighbors = corrPairs[symU];
    if (Array.isArray(neighbors)) {
      for (var nj = 0; nj < neighbors.length; nj++) {
        var other = String(neighbors[nj] || '').toUpperCase();
        if (reg[other] === direction) return false;
      }
    }
  }

  // GATE 10 — Edge field requirement (2026-04-11, refined against newer data)
  // Diagnostic on 3,500 closed picks (audit_dashboard/data/dashboard_data.json,
  // post-resolver-fix) revealed the real edge filters in order of strength:
  //   score >= 70:        n=212  WR 88.2% PF 21.29 (+40pp lift) ← strongest
  //   elite_score >= 60:  n=397  WR 79.3% PF 8.65  (+31pp lift)
  //   confidence >= 0.75: n=1120 WR 54.7% PF 1.65  (+6pp lift)  ← weakest
  // Gate 10 admits a pick if it passes ANY of: scoreEliteFloor, eliteScoreFloor,
  // confidenceEdgeFloor. Each floor can be set to 0 to disable that path.
  // First version (confidence-only) shipped in commit 5517183eee — this is the
  // refined version after peer cross-check using the live ledger.
  // See: alpha_engine/data/hc_lookback_bias_report_v2.json
  var elite = Number(p.elite_score || 0);
  var rawScore = sc;  // already loaded above
  var eliteFloor = Number(params.eliteScoreFloor || 0);
  var confEdgeFloor = Number(params.confidenceEdgeFloor || 0);
  var scoreEliteFloor = Number(params.scoreEliteFloor || 0);
  // Gate 10 v3.4 — 4th path: recent-proven strategy list (decay-aware).
  var provenList = params.recentProvenStrategies || [];
  var provenMinL10 = Number(params.recentProvenMinLast10Wr || 0);
  var provenMinPf = Number(params.recentProvenMinPf || 0);
  var provenMinN = Number(params.recentProvenMinTrades || 0);
  var passesProven = false;
  if (Array.isArray(provenList) && provenList.length > 0) {
    var pStrat = String(p.strategy || '');
    var inList = false;
    for (var pli = 0; pli < provenList.length; pli++) {
      if (String(provenList[pli]) === pStrat) { inList = true; break; }
    }
    if (inList) {
      var stratL10 = Number(
        p.strat_fwd_last10_wr != null ? p.strat_fwd_last10_wr :
        (p.fwd_last10_wr != null ? p.fwd_last10_wr : 0)
      );
      if (stratL10 > 0 && stratL10 <= 1.5) stratL10 = stratL10 * 100;
      var stratPf = Number(
        p.strat_fwd_pf != null ? p.strat_fwd_pf :
        (p.fwd_pf != null ? p.fwd_pf : 0)
      );
      var stratN = parseInt(
        String(p.strat_fwd_trades != null ? p.strat_fwd_trades : (p.fwd_trades || 0)),
        10
      ) || 0;
      if (stratL10 >= provenMinL10 && stratPf >= provenMinPf && stratN >= provenMinN) {
        passesProven = true;
      }
    }
  }
  // Gate 10 v3.5 — 5th path: diversification whitelist for non-st_* goldmines.
  // Addresses peer agent:opus-hc-audit:edge-bucket-concentration finding:
  // Gate 10 v3.3 buckets are 95.5% dominated by st_fear_greed_contrarian.
  // Whitelist 4 tier-2 strategies from different families (mean reversion,
  // ML, consensus, equity factor) so the HC bucket isn't a single-strategy
  // concentration. Unlike recentProvenStrategies, this path does NOT use
  // strat_fwd_* fields (which are structurally look-ahead biased per
  // agent:opus-hc-audit:lookahead-bias-CONFIRMED). Pre-vetted at config time.
  // See: config/hc_diversification_strategies.json
  var diversList = params.diversificationStrategies || [];
  var passesDiversification = false;
  if (Array.isArray(diversList) && diversList.length > 0) {
    var dStrat = String(p.strategy || '');
    for (var dli = 0; dli < diversList.length; dli++) {
      if (String(diversList[dli]) === dStrat) {
        passesDiversification = true;
        break;
      }
    }
  }

  // Gate 10 v3.6 — confidence-path drain exclusion (2026-04-11).
  // Peer agent:opus-hc-audit:confidence-inversion-SOLVED found 5 drain
  // strategies dominate the conf>=0.85 inverted-edge bucket and ALL of
  // them are admitted EXCLUSIVELY via the conf>=0.75 path (none pass
  // score>=70 / elite>=60 / method_a>=70). Excluding them from the conf
  // path drops 62 picks (5.7% of bucket) and recovers +109% PnL +1.35pp
  // WR. Drains can still pass via score/elite/method_a if they qualify.
  // See: tools/audit_confidence_inversion.py + commit 2147214506
  var confExcludeList = params.confidenceEdgeExcludeStrategies || [];
  var stratForConfPath = String(p.strategy || '');
  var confPathExcluded = false;
  if (Array.isArray(confExcludeList) && confExcludeList.length > 0) {
    for (var ci = 0; ci < confExcludeList.length; ci++) {
      if (String(confExcludeList[ci]) === stratForConfPath) {
        confPathExcluded = true;
        break;
      }
    }
  }

  if (eliteFloor > 0 || confEdgeFloor > 0 || scoreEliteFloor > 0 || passesProven || passesDiversification) {
    var passesScore = scoreEliteFloor > 0 && rawScore >= scoreEliteFloor;
    var passesElite = eliteFloor > 0 && elite >= eliteFloor;
    var passesConf = confEdgeFloor > 0 && cf >= confEdgeFloor && !confPathExcluded;
    if (!passesScore && !passesElite && !passesConf && !passesProven && !passesDiversification) return false;
  }

  return true;
}

/**
 * Stamped HF tier path: backend attach_hf_conviction_tiers_to_picks + per-class contract;
 * may skip Gate 8 when tierSABypassIndependentConsensus (see hc_gate_params.json).
 */
function passesStampedTierSupplementalPath(pick) {
  var p = pick || {};
  var tier = String(p.hf_conviction_tier || '').toUpperCase();
  if (tier !== 'S' && tier !== 'A' && tier !== 'B') return false;
  if (!passesPerAssetTierContract(p) && !hasBypassTierReason(p)) return false;
  var params = getHcGateParams();
  var bypass = !!params.tierSABypassIndependentConsensus;
  var skip8 = bypass && (tier === 'S' || tier === 'A');
  if (tier === 'B') skip8 = false;
  return evaluateHcGates1to9(p, { skipIndependentConsensus: skip8 });
}

function passesHighConvictionPick(p) {
  if (evaluateHcGates1to9(p, {})) return true;
  return passesStampedTierSupplementalPath(p);
}

function filterHighConvictionOrdered(picks) {
  if (typeof globalThis !== 'undefined') {
    globalThis._hcPassedSyms = {};
  }
  var out = [];
  var i;
  var pick;
  var sym;
  var dir;
  for (i = 0; i < picks.length; i++) {
    pick = picks[i];
    if (passesHighConvictionPick(pick)) {
      out.push(pick);
      if (typeof globalThis !== 'undefined' && globalThis._hcPassedSyms) {
        sym = String((pick && pick.symbol) || '').toUpperCase();
        dir = String((pick && (pick.direction || pick.signal_type)) || 'LONG').toUpperCase();
        if (sym) globalThis._hcPassedSyms[sym] = dir;
      }
    }
  }
  return out;
}

if (typeof window !== 'undefined' && typeof document !== 'undefined') {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initHcGateParamsForAudit);
  } else {
    initHcGateParamsForAudit();
  }
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    passesHighConvictionPick: passesHighConvictionPick,
    filterHighConvictionOrdered: filterHighConvictionOrdered,
    evaluateHcGates1to9: evaluateHcGates1to9,
    passesStampedTierSupplementalPath: passesStampedTierSupplementalPath,
    passesPerAssetTierContract: passesPerAssetTierContract,
    initHcGateParamsForAudit: initHcGateParamsForAudit,
    getHcGateParams: getHcGateParams,
    resetHcGateParamsCache: resetHcGateParamsCache,
    countIndependentGroups: countIndependentGroups,
    hcMergeShallow: hcMergeShallow,
    HC_GATE_PARAMS_EMBEDDED: HC_GATE_PARAMS_EMBEDDED,
  };
}
