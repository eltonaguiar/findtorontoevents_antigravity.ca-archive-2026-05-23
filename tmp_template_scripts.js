


// Polyfill: AbortSignal.timeout not supported in Samsung Internet <20
if (!AbortSignal.timeout) {
  AbortSignal.timeout = function(ms) {
    var c = new AbortController();
    setTimeout(function() { c.abort(); }, ms);
    return c.signal;
  };
}
// Function to display detailed strategy performance popup
function showStrategyPopup(iconElem, strategyName) {
  // Find the nearest popup container
  const popup = iconElem.parentElement.querySelector('.strategy-popup');
  if (!popup) return;
  // If already visible, toggle off
  if (popup.style.display === 'block') {
    popup.style.display = 'none';
    return;
  }
  // Gather data for the strategy from the global dashboard data
  const stratData = (window.D && window.D.leaderboard) ? window.D.leaderboard.find(s => s.strategy === strategyName) : null;
  if (!stratData) {
    popup.innerHTML = '<div style="color:#f87171">Data not available</div>';
    popup.style.display = 'block';
    return;
  }
  // Build HTML content with required metrics
  const content = `
    <div style="font-weight:600; margin-bottom:4px;">${strategyName}</div>
    <div style="font-size:12px;">
      <b>Forward Trades:</b> ${stratData.fwd_trades ?? 'n/a'}<br/>
      <b>Forward Win Rate:</b> ${stratData.fwd_wr ?? 'n/a'}%<br/>
      <b>Forward PnL:</b> ${stratData.fwd_pnl_pct ?? 'n/a'}%<br/>
      <b>Forward Max Drawdown:</b> ${stratData.fwd_max_dd ?? 'n/a'}%<br/>
      <b>Sharpe Ratio:</b> ${stratData.sharpe ?? 'n/a'}<br/>
      <b>Avg PnL / Trade:</b> ${stratData.avg_pnl_per_trade ?? 'n/a'}%<br/>
      <b>Profit Factor:</b> ${stratData.profit_factor ?? 'n/a'}<br/>
      <b>W/L Ratio:</b> ${stratData.wl_ratio ?? 'n/a'}<br/>
      <b>Active Picks:</b> ${stratData.active_picks ?? 'n/a'}<br/>
      <b>Last 5 Picks:</b> ${stratData.last_5_picks ?? 'n/a'}<br/>
      <b>Backtest (90d) Win Rate:</b> ${stratData.bt_wr_90d ?? 'n/a'}%<br/>
      <b>Backtest (90d) PnL:</b> ${stratData.bt_pnl_90d ?? 'n/a'}%<br/>
    </div>
  `;
  popup.innerHTML = content;
  popup.style.display = 'block';
  // Position popup near the icon
  const rect = iconElem.getBoundingClientRect();
  popup.style.top = (rect.bottom + window.scrollY) + 'px';
  popup.style.left = (rect.left + window.scrollX) + 'px';
}
// __DASHBOARD_DATA_PLACEHOLDER__
// External data/dashboard_data.json is loaded in init() via async fetch only.
// Sync XHR was removed: it blocked the main thread for seconds on large JSON (mobile "page unresponsive").
let D = window.DASHBOARD_DATA || {};
// 2026-04-12: global SPORTS filter — drop SPORTS picks before any downstream
// render path sees them. Prior approach filtered SPORTS in ~20 individual render
// sites which was error-prone (new render paths leaked SPORTS). Single
// data-load-level filter is safer.
// User directive: "ensure sports is removed from findtorontoevents.ca/audit"
function _applyGlobalSportsFilter() {
  if (!D || !D.picks) return;
  function isSports(p) {
    var ac = String((p && (p.asset_class || p.category)) || '').toUpperCase();
    return ac === 'SPORTS' || ac === 'SPORT' || ac === 'BETTING';
  }
  var filtered = 0;
  if (Array.isArray(D.picks.active)) {
    var beforeA = D.picks.active.length;
    D.picks.active = D.picks.active.filter(function(p) { return !isSports(p); });
    filtered += (beforeA - D.picks.active.length);
  }
  if (Array.isArray(D.picks.recent_closed)) {
    var beforeC = D.picks.recent_closed.length;
    D.picks.recent_closed = D.picks.recent_closed.filter(function(p) { return !isSports(p); });
    filtered += (beforeC - D.picks.recent_closed.length);
  }
  if (Array.isArray(D.picks.active_raw)) {
    D.picks.active_raw = D.picks.active_raw.filter(function(p) { return !isSports(p); });
  }
  if (filtered > 0 && typeof console !== 'undefined' && console.log) {
    console.log('[sports-filter] dropped ' + filtered + ' SPORTS picks at data load');
  }
  if (typeof buildVerifiedEdgeIndex === 'function') buildVerifiedEdgeIndex();
}
_applyGlobalSportsFilter();

/* ============================================================================
 * VERIFIED EDGE INDEX — "Golden Glow" feature
 * ----------------------------------------------------------------------------
 * Builds two indexes from D.picks.recent_closed at load time:
 *
 *   GOLDEN combos: exact (strategy, symbol) pairs with n >= 5 AND WR >= 60%
 *                  AND PF >= 2.0 in the closed ledger, AND the strategy's
 *                  overall record is not net-negative (n>=30 with WR>=50%
 *                  and PF>=1.3). These are picks where we have *both*
 *                  a backtest-equivalent track record (historical closes)
 *                  AND a strategy that survives its own forward test.
 *
 *   VERIFIED strategies: strategies with n >= 30, WR >= 55%, PF >= 1.5
 *                        across all symbols. Looser than GOLDEN — used when
 *                        a currently-active pick uses a proven strategy on
 *                        a symbol that doesn't have enough history yet.
 *
 * Runs once per page load. Active-pick render reads from these indexes.
 * See updates/2026-04-14-strategy-consistency-audit.md for the background —
 * the closed ledger contains 43 golden combos and 5 verified strategies but
 * currently zero active picks match. This feature makes that gap visible.
 * ============================================================================ */
window._verifiedEdgeIndex = null;
function buildVerifiedEdgeIndex() {
  var closed = (D && D.picks && D.picks.recent_closed) || [];
  var combo = {};      // "strategy||symbol" -> [pnl_pct, ...]
  var strat = {};      // "strategy" -> [pnl_pct, ...]
  for (var i = 0; i < closed.length; i++) {
    var p = closed[i];
    var s = String(p.strategy || '');
    var sym = String(p.symbol || '');
    var pnl = Number(p.pnl_pct || 0);
    if (s && sym) {
      var k = s + '||' + sym;
      (combo[k] = combo[k] || []).push(pnl);
    }
    if (s) (strat[s] = strat[s] || []).push(pnl);
  }
  function calcStats(pnls) {
    var n = pnls.length;
    if (!n) return null;
    var wins = 0, losses = 0, flats = 0, gp = 0, gl = 0, sum = 0;
    for (var j = 0; j < n; j++) {
      var v = pnls[j];
      sum += v;
      if (v > 0) { wins++; gp += v; }
      else if (v < 0) { losses++; gl += -v; }
      else { flats++; }
    }
    var wr = wins / n * 100;
    // PF only when at least one loss; all-win samples must not get PF=99 (optimistic GOLDEN).
    var pf = null;
    if (losses > 0) pf = gp / gl;
    else if (wins === 0 && flats === n) pf = 0;
    return { n: n, wins: wins, losses: losses, flats: flats, wr: wr, pf: pf, sum: sum };
  }
  var goldenCombos = {};  // "strategy||symbol" -> stats
  var trackCombos = {};  // combos with 3+ trades that aren't golden
  for (var ck2 in combo) {
    if (!combo.hasOwnProperty(ck2)) continue;
    var tcs = calcStats(combo[ck2]);
    if (tcs && tcs.n >= 3 && tcs.wins >= 1 && !goldenCombos[ck2]) {
      trackCombos[ck2] = tcs;
    }
  }
  var trackStrats = {};  // strategies with 3+ trades that aren't verified
  for (var sk3 in strat) {
    if (!strat.hasOwnProperty(sk3)) continue;
    var tss = calcStats(strat[sk3]);
    if (tss && tss.n >= 3 && tss.wins >= 1 && !verifiedStrats[sk3]) {
      trackStrats[sk3] = tss;
    }
  }
  var verifiedStrats = {}; // strategy -> stats
  for (var ck in combo) {
    if (!combo.hasOwnProperty(ck)) continue;
    var cs = calcStats(combo[ck]);
    if (cs && cs.n >= 5 && cs.losses >= 1 && cs.wr >= 60 && cs.pf != null && cs.pf >= 2.0) {
      goldenCombos[ck] = cs;
    }
  }
  for (var sk in strat) {
    if (!strat.hasOwnProperty(sk)) continue;
    var ss = calcStats(strat[sk]);
    if (ss && ss.n >= 30 && ss.losses >= 1 && ss.wr >= 55 && ss.pf != null && ss.pf >= 1.5) {
      verifiedStrats[sk] = ss;
    }
  }
  // "Strategy not decayed" check — used as a gate on GOLDEN:
  // the strategy overall must have n>=30, WR>=50%, PF>=1.3 OR must be in verifiedStrats
  var stratOverallOk = {};
  for (var sk2 in strat) {
    if (!strat.hasOwnProperty(sk2)) continue;
    var so = calcStats(strat[sk2]);
    if (so && so.n >= 30 && so.losses >= 1 && so.wr >= 50 && so.pf != null && so.pf >= 1.3) {
      stratOverallOk[sk2] = true;
    }
  }
  window._verifiedEdgeIndex = {
    goldenCombos: goldenCombos,
    verifiedStrats: verifiedStrats,
    stratOverallOk: stratOverallOk,
    built_at: new Date().toISOString(),
    n_golden_combos: Object.keys(goldenCombos).length,
    n_verified_strats: Object.keys(verifiedStrats).length,
    trackCombos: trackCombos,
    trackStrats: trackStrats,
    n_track_combos: Object.keys(trackCombos).length,
    n_track_strats: Object.keys(trackStrats).length,
  };
}
buildVerifiedEdgeIndex();

/**
 * Classify a pick's verified edge tier. Returns an object with:
 *   tier: 'GOLDEN' | 'VERIFIED' | null
 *   combo_stats: { n, wr, pf, sum } or null
 *   strat_stats: { n, wr, pf, sum } or null
 *
 * GOLDEN requires both a proven (strategy, symbol) combo AND a non-decayed
 * strategy overall. VERIFIED requires a proven strategy (n>=30, WR>=55, PF>=1.5).
 * Everything else returns tier=null.
 */
function getVerifiedTier(p) {
  // TRACK: combo or strategy has 3+ trades but doesn't qualify for GOLDEN/VERIFIED
  var combo_track = idx.trackCombos ? idx.trackCombos[combo_key] : null;
  if (combo_track) {
    return { tier: 'TRACK', combo_stats: combo_track, strat_stats: null };
  }
  var strat_track = idx.trackStrats ? idx.trackStrats[s] : null;
  if (strat_track) {
    return { tier: 'TRACK', combo_stats: null, strat_stats: strat_track };
  }
  return { tier: null, combo_stats: null, strat_stats: null };
  var idx = window._verifiedEdgeIndex;
  var s = String(p.strategy || '');
  var sym = String(p.symbol || '');
  var combo_key = s + '||' + sym;
  var combo_stats = idx.goldenCombos[combo_key] || null;
  var strat_stats = idx.verifiedStrats[s] || null;
  var overall_ok = !!idx.stratOverallOk[s];
  if (combo_stats && overall_ok) {
    return { tier: 'GOLDEN', combo_stats: combo_stats, strat_stats: strat_stats };
  }
  if (strat_stats) {
    return { tier: 'VERIFIED', combo_stats: null, strat_stats: strat_stats };
  }
  return { tier: null, combo_stats: null, strat_stats: null };
}

let _auditDataSource = (D && D.generated_at) ? 'embedded' : 'none';
let _auditDataSourceNote = (D && D.generated_at) ? 'Using embedded dashboard payload from the page HTML.' : 'No dashboard payload loaded yet.';

function setAuditDataSource(kind, note) {
  _auditDataSource = kind || 'none';
  _auditDataSourceNote = note || '';
  window._auditDataSource = _auditDataSource;
  window._auditDataSourceNote = _auditDataSourceNote;
}

function getAuditDataSourceMeta() {
  if (_auditDataSource === 'site_json') return { label: 'SITE JSON', color: '#22c55e' };
  if (_auditDataSource === 'embedded') return { label: 'EMBEDDED', color: '#f59e0b' };
  return { label: 'UNKNOWN', color: '#94a3b8' };
}

async function loadExternalDashboardDataIfFresher() {
  var usedSiteJson = false;
  try {
    var r = await fetch('data/dashboard_data.json?' + Date.now(), { cache: 'no-store' });
    if (!r.ok) {
      setAuditDataSource(D && D.generated_at ? 'embedded' : 'none', 'Same-origin /audit/data/dashboard_data.json returned HTTP ' + r.status + '.');
      return false;
    }
    var _ext = await r.json();
    if (!_ext || !_ext.generated_at) {
      setAuditDataSource(D && D.generated_at ? 'embedded' : 'none', 'Same-origin /audit/data/dashboard_data.json was missing generated_at.');
      return false;
    }
    var _embedded = D;
    var _extActive = ((_ext.picks || {}).active || []).length;
    var _embActive = ((_embedded.picks || {}).active || []).length;
    if (!_embedded || !_embedded.generated_at || _ext.generated_at > _embedded.generated_at || _extActive > _embActive) {
      window.DASHBOARD_DATA = _ext;
      D = _ext;
      _applyGlobalSportsFilter();
      usedSiteJson = true;
      setAuditDataSource('site_json', 'Loaded from same-origin /audit/data/dashboard_data.json.');
      console.log('[Audit] Using external data (' + _extActive + ' active picks, generated ' + new Date(_ext.generated_at).toLocaleString('en-US', {timeZone:'America/New_York',month:'short',day:'numeric',hour:'numeric',minute:'2-digit',hour12:true}) + ' EST)');
    } else {
      setAuditDataSource('embedded', 'Embedded HTML payload kept because it was at least as fresh as the site JSON.');
      console.log('[Audit] Using embedded data (' + _embActive + ' active picks, generated ' + new Date(_embedded.generated_at).toLocaleString('en-US', {timeZone:'America/New_York',month:'short',day:'numeric',hour:'numeric',minute:'2-digit',hour12:true}) + ' EST)');
    }
  } catch (e) {
    setAuditDataSource(D && D.generated_at ? 'embedded' : 'none', 'Same-origin /audit/data/dashboard_data.json fetch failed: ' + e.message);
    console.warn('[Audit] External data/dashboard_data.json fetch failed:', e.message);
  }
  window.DASHBOARD_DATA = D;
  return usedSiteJson;
}

function yieldToMain() {
  return new Promise(function(resolve) {
    if (typeof requestAnimationFrame === 'function') {
      requestAnimationFrame(function() { setTimeout(resolve, 0); });
    } else {
      setTimeout(resolve, 0);
    }
  });
}

function getEmbeddedSmartPicksFeed() {
  var data = (window.DASHBOARD_DATA || {}).smart_picks_feed || D.smart_picks_feed || null;
  return data && Array.isArray(data.picks) ? data : null;
}

function getEmbeddedSmartSnapshotSummary() {
  return (window.DASHBOARD_DATA || {}).smart_picks_snapshot_summary || D.smart_picks_snapshot_summary || null;
}

function getVerifiedAlphaSummary() {
  return (window.DASHBOARD_DATA || {}).verified_alpha || D.verified_alpha || null;
}

function getResearchReports() {
  const reports = (window.DASHBOARD_DATA || {}).research_reports || D.research_reports || [];
  return Array.isArray(reports) ? reports : [];
}

function isVerifiedAlphaPick(pick) {
  var source = String((pick || {}).source_system || '').toLowerCase();
  var strategy = String((pick || {}).strategy || '').toLowerCase();
  var forward_wr = parseFloat((pick || {}).forward_wr || 0);
  var forward_trades = parseInt((pick || {}).forward_trades || 0, 10);
  
  // Normalize WR: could be stored as 0.60 (60%) or 60 (60%)
  if (forward_wr > 1.5) {
    forward_wr = forward_wr / 100.0;
  }
  
  // Prediction market sources
  var pmSources = ['pm_whale_signals', 'pm_kalshi_signals', 'pm_momentum_signals', 
                   'prediction_market_consensus', 'polymarket_signals', 'pm_high_conviction'];
  if (pmSources.indexOf(source) !== -1) return true;
  
  // Copy trader sources with audit trail
  var copySources = ['copy_trader_intel', 'copy_trader_highscore', 'copy_trader_consensus', 
                     'copy_trader_clones', 'highscore_pick', 'multi_asset_copytrader', 'cta_replicator'];
  if (copySources.indexOf(source) !== -1) return true;
  
  // Verified copy strategy prefixes
  if (strategy.indexOf('copy_pm_') === 0) return true;
  if (strategy.indexOf('clone_hl_') === 0) return true;
  if (strategy.indexOf('copy_hl_') === 0) return true;
  if (strategy.indexOf('hs_') === 0) return true;
  if (strategy.indexOf('consensus_') === 0) return true;
  
  // Multi-asset curated strategies (reverse-engineered + COT + CTA replica)
  if (source === 'multi_asset_copytrader' && (
    strategy === 'forex_rsi2_mean_reversion'
    || strategy === 'stocks_rsi2_pullback'
    || strategy === 'cftc_cot_commercial_signal'
    || strategy === 'cot_positioning'
  )) return true;
  if (source === 'cta_replicator' && (
    strategy === 'cta_commodity_momentum_term'
    || strategy === 'cta_cross_asset_tsmom'
    || strategy === 'cta_golden_cross_200'
  )) return true;
  
  // Picks with strong forward track records
  if (forward_wr >= 0.55 && forward_trades >= 5) return true;

  // v102: Expanded verified-alpha gates
  var history_wr = parseFloat((pick || {}).history_wr || 0);
  if (history_wr > 1.5) history_wr = history_wr / 100.0;
  var history_trades = parseInt((pick || {}).history_trades || 0, 10);
  if (history_wr >= 0.55 && history_trades >= 20) return true;

  var wf_p = parseFloat((pick || {}).wf_p_value || 0);
  if (wf_p > 0 && wf_p < 0.05) return true;

  // v102: Robustness - strat_fwd_wr fallback if primary forward_wr is missing
  var strat_fwd_wr = parseFloat((pick || {}).strat_fwd_wr || (pick || {}).forward_wr || 0);
  if (strat_fwd_wr > 1.5) strat_fwd_wr = strat_fwd_wr / 100.0;
  var strat_fwd_trades = parseInt((pick || {}).strat_fwd_trades || (pick || {}).forward_trades || 0, 10);
  if (strat_fwd_wr >= 0.55 && strat_fwd_trades >= 5) return true;

  var pickScore = parseFloat((pick || {}).score || 0);
  var trustScore = parseFloat((pick || {}).trust_score || 0);
  if (pickScore >= 80 && trustScore >= 6) return true;

  // High-conviction consensus with decent forward history (parity with Python gate)
  var agreementCount = parseInt((pick || {}).agreement_count || 0, 10);
  if (agreementCount >= 3 && strat_fwd_wr >= 0.50 && strat_fwd_trades >= 3) return true;

  return false;
}

/** Symbols called out in Xiaomi Mimo entry-time QC (weak historical edge in audit). */
var _XIAOMI_MIMO_SYMBOL_BLOCKLIST = { 'UUSDT': 1, 'ONDOUSDT': 1, 'XLMUSDT': 1, 'IMXUSDT': 1 };

function normalizePickSymbolKey(pick) {
  var s = String((pick || {}).symbol || '').toUpperCase().replace(/^BINANCE:/, '').replace(/^BYBIT:/, '').trim();
  s = s.replace(/-USD$/i, 'USDT').replace(/[^A-Z0-9]/g, '');
  return s;
}

/** Entry-time-only filter (no live score / PnL). Aligns with Xiaomi Mimo QC criteria. */
function passesXiaomiMimoEntryPick(pick) {
  var p = pick || {};
  if (String(p.regime_alignment || '') !== 'aligned') return false;
  var fwdWr = Number(p.strat_fwd_wr != null ? p.strat_fwd_wr : p.forward_wr) || 0;
  if (fwdWr > 1.5) fwdWr = fwdWr / 100;
  var fwdN = parseInt(String(p.strat_fwd_trades != null ? p.strat_fwd_trades : (p.forward_trades != null ? p.forward_trades : 0)), 10) || 0;
  if (fwdWr < 0.05 || fwdN < 3) return false;
  var acRaw = p.agreement_count != null ? p.agreement_count : p.consensus_count;
  var ac = parseInt(String(acRaw != null ? acRaw : 0), 10) || 0;
  if (ac < 2 || ac > 4) return false;
  var ttRaw = String(p.trust_tier || '').toUpperCase().trim();
  var tt = ttRaw;
  if (!tt && typeof getTrustTier === 'function') tt = String(getTrustTier(p).tier || '').toUpperCase();
  if (tt !== 'WATCH' && tt !== 'PROVEN' && tt !== 'DEVELOPING') return false;
  var tf = String(p.trade_timeframe || p.timeframe || '').toUpperCase().trim();
  if (tf !== 'INTRADAY' && tf !== 'SWING') return false;
  var symKey = normalizePickSymbolKey(p);
  if (_XIAOMI_MIMO_SYMBOL_BLOCKLIST[symKey]) return false;
  var dir = String(p.direction || p.signal_type || '').toUpperCase();
  var tStr = String(p.technical_alignment_str || '').toUpperCase();
  var m = tStr.match(/(\d+)\s*\/\s*(\d+)/);
  if (m) {
    var a = parseInt(m[1], 10) || 0;
    var b = parseInt(m[2], 10) || 0;
    if (a >= 3 && a === b) return true;
  }
  var buyT = parseInt(p.technical_buy_tfs || 0, 10) || 0;
  var sellT = parseInt(p.technical_sell_tfs || 0, 10) || 0;
  if (dir === 'LONG' || dir === 'BUY') return buyT >= 3;
  if (dir === 'SHORT' || dir === 'SELL') return sellT >= 3;
  return false;
}

function getSystemWinRateDisplay(sys) {
  var system = sys || {};
  var basis = String(system.win_rate_basis || '').toLowerCase();
  var realized = Number(system.win_rate);
  var audited = Number(system.audited_wr_pct);
  if (basis === 'audited' && Number.isFinite(audited) && audited > 0) {
    return {
      value: audited,
      text: fmt(Math.min(audited, 100), 1) + '%*',
      color: audited >= 55 ? 'var(--green)' : audited >= 50 ? 'var(--yellow)' : 'var(--red)',
      title: 'Audited upstream WR from verified PM / pro-trader source history. No realized forward closes yet.'
    };
  }
  if (Number.isFinite(realized) && (system.resolved_picks || 0) > 0) {
    return {
      value: realized,
      text: fmt(Math.min(100, realized), 1) + '%',
      color: realized >= 50 ? 'var(--green)' : 'var(--red)',
      title: 'Realized forward win rate from closed trades.'
    };
  }
  return {
    value: null,
    text: 'N/A',
    color: 'var(--text-dim)',
    title: 'No realized win-rate sample yet.'
  };
}

function normalizeVerifiedAlphaWrPct(value) {
  var wr = Number(value);
  if (!Number.isFinite(wr) || wr <= 0) return null;
  if (wr <= 1.5) wr *= 100;
  if (wr > 100) return null;
  return Math.round(wr * 10) / 10;
}

function extractVerifiedAlphaAuditMeta(pick) {
  var p = pick || {};
  var sample = Math.max(
    Number(p.history_trades || 0) || 0,
    Number(p.forward_trades || 0) || 0,
    Number(p.consensus_count || 0) || 0
  );
  var wrFields = ['history_wr_bayes', 'profile_crypto_wr_bayes', 'history_wr', 'profile_crypto_wr', 'forward_wr'];
  for (var i = 0; i < wrFields.length; i++) {
    var field = wrFields[i];
    var wrPct = normalizeVerifiedAlphaWrPct(p[field]);
    if (wrPct == null) continue;
    var weight = Math.min(sample, 20) / 20;
    var shrunk = Math.round((50 + (wrPct - 50) * weight) * 10) / 10;
    return {
      field: field,
      wr_pct: wrPct,
      shrunk_wr_pct: shrunk,
      sample_size: sample
    };
  }
  return null;
}

function computeVerifiedAlphaSubset(activeRows, smartRows, closedRows) {
  var verifiedActive = (activeRows || []).filter(isVerifiedAlphaPick);
  var verifiedSmart = (smartRows || []).filter(isVerifiedAlphaPick);
  var verifiedClosed = (closedRows || []).filter(isVerifiedAlphaPick);
  var sourceMix = {};
  var rawWr = [];
  var shrunkWr = [];
  var weightedSum = 0;
  var weightedWeight = 0;
  var sampleSizes = [];
  var coveredActive = 0;

  verifiedActive.forEach(function(p) {
    var source = String(p.source_system || 'unknown');
    sourceMix[source] = (sourceMix[source] || 0) + 1;
    var auditMeta = extractVerifiedAlphaAuditMeta(p);
    if (!auditMeta) return;
    coveredActive += 1;
    rawWr.push(auditMeta.wr_pct);
    if (auditMeta.shrunk_wr_pct != null) {
      shrunkWr.push(auditMeta.shrunk_wr_pct);
      var weight = Math.max(1, Math.min(auditMeta.sample_size || 0, 20));
      weightedSum += auditMeta.shrunk_wr_pct * weight;
      weightedWeight += weight;
    }
    if (auditMeta.sample_size > 0) sampleSizes.push(auditMeta.sample_size);
  });

  var realizedStats = computeOutcomeStats(verifiedClosed, {
    capPnl: function(v) { return Math.max(-500, Math.min(500, v || 0)); },
    getPnl: function(p) { return Number((p || {}).pnl_pct || 0); }
  });

  var orderedMix = Object.entries(sourceMix).sort(function(a, b) {
    if (b[1] !== a[1]) return b[1] - a[1];
    return a[0].localeCompare(b[0]);
  });

  return {
    active_count: verifiedActive.length,
    smart_count: verifiedSmart.length,
    active_share_pct: activeRows && activeRows.length ? Math.round(verifiedActive.length / activeRows.length * 1000) / 10 : 0,
    smart_share_pct: smartRows && smartRows.length ? Math.round(verifiedSmart.length / smartRows.length * 1000) / 10 : 0,
    unique_sources: orderedMix.length,
    source_mix: Object.fromEntries(orderedMix),
    realized: {
      trades: realizedStats.resolved,
      wins: realizedStats.wins,
      losses: realizedStats.losses,
      flat: realizedStats.flat,
      win_rate: realizedStats.resolved ? Math.round(realizedStats.winRate * 10) / 10 : null,
      total_pnl_pct: Math.round((realizedStats.totalPnl || 0) * 100) / 100,
      expectancy: realizedStats.resolved ? Math.round((realizedStats.expectancy || 0) * 100) / 100 : null
    },
    audited: {
      covered_active_picks: coveredActive,
      avg_wr_pct: rawWr.length ? Math.round(rawWr.reduce(function(a, b) { return a + b; }, 0) / rawWr.length * 10) / 10 : null,
      weighted_wr_pct: weightedWeight > 0 ? Math.round(weightedSum / weightedWeight * 10) / 10 : null,
      median_wr_pct: shrunkWr.length ? shrunkWr.slice().sort(function(a, b) { return a - b; })[Math.floor(shrunkWr.length / 2)] : null,
      avg_sample_size: sampleSizes.length ? Math.round(sampleSizes.reduce(function(a, b) { return a + b; }, 0) / sampleSizes.length * 10) / 10 : null
    },
    status_note: realizedStats.resolved
      ? 'Verified-alpha realized WR reflects only prediction-market and auditable pro-trader rows, separate from the all-systems headline.'
      : 'No resolved verified-alpha trades yet; use audited source WR for upstream edge and the live verified-alpha mix for current portfolio composition.'
  };
}

const sysLinks = {
  // ?? Live pages (verified Mar 13 2026) ??
  'battleground': '/battleground/',
  'alpha_engine': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/alpha/',
  'alpha_engine_fast': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/alpha/',
  'kimi_riseoftheclaw': '/riseoftheclaw.html',
  'kimi_signal_tracking': '/riseoftheclaw.html',
  'kimi_live_signals': '/riseoftheclaw.html',
  'riseoftheclaw': '/riseoftheclaw.html',
  'revival_kimi': '/riseoftheclaw.html',
  'rapid_fire': '/findcryptopairs/now.html',
  'genome': '/findcryptopairs/genome.html',
  'claude_gainer': '/updates/antigravity-ml-gainer.html',
  'claude_gainer_st': '/updates/antigravity-ml-gainer.html',
  'claude_gainer_ml_perf': '/updates/antigravity-ml-gainer.html',
  'crypto_gainer_ml': '/updates/antigravity-ml-gainer.html',
  'aggregated_picks': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/monitor/',
  'signal_aggregator': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/monitor/',
  'claudes_test': '/audit/claudes_test.html',
  // ?? Redirected: dead pages ? closest living alternative ??
  // mercury.html, paper_trading.html, ml_edge.html, ml_predictions.html,
  // crypto_winners.html, signals.html, regime.html ? audit-trail.html
  'paper_trading': '/findcryptopairs/audit-trail.html',
  'mercury2': '/findcryptopairs/audit-trail.html',
  'mercury2_fast': '/findcryptopairs/audit-trail.html',
  'crypto_ml_edge': '/findcryptopairs/audit-trail.html',
  'ml_crypto_pred': '/findcryptopairs/audit-trail.html',
  'predictions': '/findcryptopairs/audit-trail.html',
  'ml_crypto_predictor': '/findcryptopairs/audit-trail.html',
  'crypto_winners': '/findcryptopairs/audit-trail.html',
  'crypto_signal_engine': '/findcryptopairs/audit-trail.html',
  'regime_terminal': '/findcryptopairs/audit-trail.html',
  'super_signals': '/audit_dashboard/index.html',
  'revival_mercury2': '/findcryptopairs/audit-trail.html',
  'revival_paper_trading': '/findcryptopairs/audit-trail.html',
  'revival_signal_engine': '/findcryptopairs/audit-trail.html',
  'signal_engine_mutations': '/findcryptopairs/audit-trail.html',
  // competition.html ? algo-competition-enhanced.html
  'stocks_competition': '/findcryptopairs/algo-competition-enhanced.html',
  'fast_stocks_competition': '/findcryptopairs/algo-competition-enhanced.html',
  'stocks_crypto_comp': '/findcryptopairs/algo-competition-enhanced.html',
  'stocks_forex_comp': '/findcryptopairs/algo-competition-enhanced.html',
  'stocks_penny_comp': '/findcryptopairs/algo-competition-enhanced.html',
  'stocks_meme_comp': '/findcryptopairs/algo-competition-enhanced.html',
  // /spikes/, /coinglass/ don't exist ? pump-watch.html
  'spike_scanner': '/findcryptopairs/pump-watch.html',
  'coinglass': '/findcryptopairs/pump-watch.html',
  // Genome-family systems ? genome.html (exists)
  'contrarian_evolver': '/findcryptopairs/genome.html',
  'ensemble_evolver': '/findcryptopairs/genome.html',
  'failure_evolver': '/findcryptopairs/genome.html',
  'genetic_programmer': '/findcryptopairs/genome.html',
  'hyperparam_dna': '/findcryptopairs/genome.html',
  'mape_evolver': '/findcryptopairs/genome.html',
  'momentum_evolver': '/findcryptopairs/genome.html',
  'multitf_evolver': '/findcryptopairs/genome.html',
  'neat_neural': '/findcryptopairs/genome.html',
  'rl_agent': '/findcryptopairs/genome.html',
  'genome_hyperparam': '/findcryptopairs/genome.html',
  'genome_neat': '/findcryptopairs/genome.html',
  'universal_picks': '/findcryptopairs/genome.html',
  'macd_dna_mutations': '/findcryptopairs/genome.html',
  'mutation_lab': '/findcryptopairs/genome.html',
  'dna_winner_picks': '/findcryptopairs/genome.html',
  'battleground_mutations': '/findcryptopairs/genome.html',
  'pumpwatch_mutations': '/findcryptopairs/genome.html',
  'incubator_gainer': '/findcryptopairs/genome.html',
  'mega_mutation': '/findcryptopairs/genome.html',
  // Revival systems ? genome.html
  'revival_all': '/findcryptopairs/genome.html',
  'revival_breakout_a': '/findcryptopairs/genome.html',
  'revival_breakout_b': '/findcryptopairs/genome.html',
  'revival_ml_system_b': '/findcryptopairs/genome.html',
  'revival_ml_system_c': '/findcryptopairs/genome.html',
  'revival_breakout_spike': '/findcryptopairs/genome.html',
  'revival_crypto_gainer_ml': '/findcryptopairs/genome.html',
  // Battleground family ? /battleground/
  'baby_strats_forward': '/battleground/',
  'ml_bg_system_f': '/battleground/',
  'prop_firm_strategies': '/battleground/',
  'quan_engine': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/quan_engine/dashboard/',
  'revival_battleground': '/battleground/',
  'abc_forward_a': '/battleground/',
  'abc_forward_b': '/battleground/',
  'abc_forward_c': '/battleground/',
  'audit_ensemble': '/audit_dashboard/',
  // Goldmine systems ? now.html (rapid fire)
  'goldmine_unified': '/findcryptopairs/now.html',
  'goldmine_stocks': '/findcryptopairs/now.html',
  'goldmine_meme': '/findcryptopairs/now.html',
  'fc_crypto_pro': '/findcryptopairs/now.html',
  // GitHub Pages hosted
  'multi_asset': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/',
  'multi_asset_institutional': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/',
  'ml_bg_system_a': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/',
  'ml_bg_system_b': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/',
  'ml_bg_system_c': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/',
  'ml_bg_system_d': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/',
  'ml_bg_system_e': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/',
  'ml_bg_ensemble': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/',
  'breakout_a_sr': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/',
  'breakout_b_ml': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/',
  'breakout_c_spike': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/',
  'incubator_battleground': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/',
  'agreement_alpha': 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/',
  // No dashboard yet
  'incubator_fwd': null,
  'smart_money': 'smart_money/',
};

// ?? System Descriptions (for tooltips - what each system/strategy does) ??
const sysDescriptions = {
  'alpha_engine': 'Proven Underdog Portfolio. 100 statistically-validated strategies (Connors RSI-2 75% WR, VIX Spike 72% WR). Scans crypto, forex, equities every 30 min.',
  'alpha_engine_fast': 'Alpha Engine with tighter TP/SL and shorter hold periods for more frequent signals. Same proven strategies, faster exits.',
  'battleground': 'Forward-testing arena. Runs proven winners (VWAP Deviation +332%, RSI ETH +291%) against live market. Gold standard for validation.',
  'kimi_riseoftheclaw': 'KIMI v11.0 - 81 algorithm scanner. Includes crypto acceleration, proven research-backed strategies, ML signal ranking, and elimination engine. Runs every 15 min.',
  'kimi_live_signals': 'KIMI real-time signal feed. Raw live_signals_now.json output from the 81-algorithm scanner. May overlap with kimi_riseoftheclaw active picks.',
  'kimi_signal_tracking': 'KIMI historical signal audit log. Tracks TP/SL validation against real Binance prices via signal_tracker.py.',
  'mercury2': 'Mercury2 XGBoost ML ensemble. Gradient-boosted tree model trained on 100+ technical features. Targets crypto momentum with ML confidence scoring.',
  'mercury2_fast': 'Mercury2 fast variant with shorter timeframes. WARNING: Has shown broken entry prices ($1M+) - on probation.',
  'paper_trading': 'Paper trading portfolio manager. Simulates real trades with virtual capital, tracks equity curves and drawdowns.',
  'crypto_signal_engine': 'Multi-model crypto signal engine. Combines XGBoost day-trade, LightGBM top-gainer, and ML ensemble models.',
  'genetic_programmer': 'DARWIN GP Engine (GENESIS). Evolves trading strategies using genetic programming - buy/sell formulas are expression trees that mutate and crossover. Population of 40, 10+ generations.',
  'audit_ensemble': 'DARWIN Audit Ensemble (NEXUS). Evolves meta-weights for combining audit scores across systems. Optimizes how much to trust each system based on forward performance.',
  'mape_evolver': 'DARWIN MAP-Elites (ATLAS). Quality-Diversity evolution - fills a grid of (volatility x trend) niches with the best strategy for each market condition. Ensures diverse strategies, not just one dominant one.',
  'ensemble_evolver': 'DARWIN Ensemble Coevolution (LEGION). Co-evolves teams of strategies that complement each other. Optimizes portfolio-level metrics (Sharpe, drawdown) not individual signals.',
  'neat_neural': 'DARWIN NEAT Neural Evolution. NeuroEvolution of Augmenting Topologies - evolves neural network topology AND weights simultaneously. Grows network complexity as needed.',
  'hyperparam_dna': 'DARWIN Hyperparameter DNA. Evolves optimal indicator parameters (RSI period, EMA length, ATR multiplier) using genetic algorithms instead of grid search.',
  'failure_evolver': 'DARWIN Failure Evolver. Learns specifically from LOSING picks. Mutates failed strategies to find what went wrong and evolve corrections.',
  'momentum_evolver': 'DARWIN Momentum Evolver. Specialized GP focused on momentum/trend signals. Evolves buy/sell rules optimized for trending markets.',
  'multitf_evolver': 'DARWIN Multi-Timeframe Evolver. Evolves strategies that combine signals across 1h, 4h, 1d timeframes. Higher timeframe confirmation for lower timeframe entries.',
  'contrarian_evolver': 'DARWIN Contrarian Evolver. GP evolved for mean-reversion/contrarian signals. Optimized for oversold bounces and overbought reversals.',
  'ml_bg_system_a': 'ML Battleground System A - Filter-based ML. Applies layered filters (volume, volatility, trend) before ML prediction. Most conservative ML approach.',
  'ml_bg_system_b': 'ML Battleground System B - Regime Detection. Uses Hidden Markov Model to detect market regimes (trending/ranging/volatile) and gates signals accordingly.',
  'ml_bg_system_c': 'ML Battleground System C - Deep Learning. LSTM + attention-based neural network for sequence prediction. WARNING: 0% WR across 5 trades - on probation.',
  'ml_bg_system_d': 'ML Battleground System D - Carry Trade. ML model for identifying carry trade opportunities (funding rate arbitrage). Currently disabled.',
  'ml_bg_system_e': 'ML Battleground System E - Momentum ML. Gradient-boosted momentum classifier. Currently disabled.',
  'ml_bg_system_f': 'ML Battleground System F - Claws of Doom. Proprietary multi-factor ML combining KIMI signals with battleground validation.',
  'ml_bg_ensemble': 'ML Battleground Ensemble - combines predictions from Systems A-F using weighted voting. Only fires when multiple ML systems agree.',
  'breakout_a_sr': 'Breakout Arena A - Pure Support/Resistance. Identifies key S/R levels from price structure and trades breakouts with ATR-based confirmation.',
  'breakout_b_ml': 'Breakout Arena B - ML Breakout Detection. Uses machine learning to score breakout probability at S/R levels. Combines fractal analysis + volume profile.',
  'breakout_c_spike': 'Breakout Arena C - Spike Reverse. Detects price spikes using cosine similarity to historical spike archetypes, then trades the reversal/continuation.',
  'coinglass': 'CoinGlass data strategies. Uses open interest, liquidation, and funding rate data from CoinGlass API for trade signals.',
  'crypto_ml_edge': 'Crypto ML Edge. Specialized ML model for identifying statistical edges in crypto price action using feature engineering.',
  'rl_agent': 'Reinforcement Learning Agent. Uses deep Q-learning to learn optimal trade entry/exit timing from market state observations.',
  'rapid_fire': 'Rapid Fire 1h Scanner (NOW.py). High-frequency crypto scanner on 1h timeframe. WARNING: High-frequency noise, limited proven edge - on probation.',
  'regime_terminal': 'Regime Terminal. Market regime classifier that identifies bull/bear/sideways conditions and adjusts signal generation accordingly.',
  'predictions': 'ML Crypto Predictor. Enhanced ML models for price direction prediction using technical + sentiment features.',
  'ml_crypto_pred': 'ML Crypto Predictor (enhanced models). LSTM/XGBoost predictions with live picks output.',
  'genome': 'DNA Permutation Engine. Core genetic algorithm system - represents strategies as DNA (genes for timeframe, indicators, TP/SL, risk). Combines via crossover + mutation.',
  'super_signals': 'Cross-system consensus super signals. Only fires when multiple independent systems agree on direction + symbol. High-conviction picks.',
  'aggregated_picks': 'Cross-system aggregated picks. Merges picks from all systems with symbol normalization and deduplication.',
  'signal_aggregator': 'Signal Aggregator master tracker. Central registry tracking all picks across all systems with consensus scoring.',
  'claude_gainer': 'Antigravity ML Gainer. Claude-powered ML model identifying top crypto gainers using momentum + volume + social signals.',
  'claude_gainer_st': 'Claude Gainer Short-Term. 1h/4h variant of ML Gainer for faster trades. Tighter TP/SL for intraday holds.',
  'claude_gainer_ml_perf': 'Claude Gainer ML Performance tracker. Monitors and scores ML gainer predictions against actual outcomes.',
  'mutation_lab': 'DNA Mutation Lab. Takes proven winning strategies and creates controlled mutations to find improved variants.',
  'macd_dna_mutations': 'MACD DNA Mutations. Specialized mutations of MACD-based strategies with evolved parameters (fast/slow/signal periods).',
  'dna_winner_picks': 'DNA Winner Picks. Top-scoring strategies from the DNA evolution pipeline, filtered by fitness > 0.7.',
  'battleground_mutations': 'Battleground Mutations. DNA mutations of proven battleground winners (VWAP, RSI) with parameter variations.',
  'pumpwatch_mutations': 'PumpWatch Mutations. Mutations targeting pump/acceleration patterns with evolved detection parameters.',
  'signal_engine_mutations': 'Signal Engine Mutations. DNA variants of crypto signal engine models with evolved hyperparameters.',
  'universal_picks': 'Universal Picks. Cross-strategy consensus picks that appear across multiple DNA evolution systems.',
  'quan_engine': 'QuanEngine Prop Firm. Quant strategies designed for prop firm challenges - strict risk management, max drawdown limits.',
  'mega_mutation': 'Mega Mutation Tournament. 1,000 DNA mutations - 33 crypto symbols with walk-forward validation. Top strategies: MACD+RSI confluence, EMA momentum, volume momentum. 87.5% WR on ENAUSDT.',
  'prop_firm_strategies': 'Prop Firm Strategies. Specialized for FTMO/MFF challenge rules - daily loss limits, profit targets, consistency.',
  'stocks_competition': 'Stocks Competition. Multi-asset competition scanner for equities - scans SPY, QQQ, major stocks.',
  'fast_stocks_competition': 'Fast Stocks Competition. Shorter-timeframe variant of stocks competition with tighter targets.',
  'crypto_winners': 'Crypto Winners. Top momentum crypto picks based on 24h/7d performance rankings.',
  'incubator_fwd': 'Incubator Forward Test. Experimental strategies in forward-testing incubator before promotion to production.',
  'incubator_gainer': 'Incubator Gainer. Early-stage gainer detection model in testing phase.',
  'crypto_gainer_ml': 'Crypto Gainer ML. Machine learning model for detecting top crypto gainers using volume spike + momentum features.',
  // Revival systems
  'revival_all': 'Revival Engine - ALL systems. Consolidated picks from the stale system reviver. Mutates dormant strategies using DNA engine + on-chain bias.',
  'revival_battleground': 'Revival: Battleground. DNA mutations of battleground strategies for when the main system is stale (2+ days without picks).',
  'revival_kimi': 'Revival: KIMI. Mutations of KIMI strategies generated when KIMI scanner is dormant.',
  'revival_mercury2': 'Revival: Mercury2. Mutations of Mercury2 XGBoost strategies for dormant periods.',
  'revival_paper_trading': 'Revival: Paper Trading. Mutations of paper trading strategies during stale periods.',
  'revival_breakout_a': 'Revival: Breakout A. Mutations of S/R breakout strategies during dormancy.',
  'revival_breakout_b': 'Revival: Breakout B. Mutations of ML breakout strategies during dormancy.',
  'revival_signal_engine': 'Revival: Signal Engine. Mutations of crypto signal engine strategies during dormancy.',
  // Stocks & other
  'stocks_crypto_comp': 'Stocks Competition - Crypto division. Competition picks specifically for crypto assets.',
  'stocks_forex_comp': 'Stocks Competition - Forex division. Competition picks for forex pairs (EUR/USD, GBP/USD, etc.).',
  'stocks_penny_comp': 'Stocks Competition - Penny Stocks. High-risk penny stock picks from the competition scanner.',
  'stocks_meme_comp': 'Stocks Competition - Meme Coins. Meme coin picks (DOGE, SHIB, PEPE) from the competition scanner.',
  'goldmine_unified': 'Goldmine Unified. Aggregated picks from the Goldmine multi-source scanner.',
  'goldmine_stocks': 'Goldmine Stocks. Stock picks from the Goldmine scanner.',
  'goldmine_meme': 'Goldmine Meme. Meme coin picks from the Goldmine scanner.',
  'abc_forward_a': 'ABC Forward Test A. ML Battleground forward-test approach A - filter-based validation.',
  'abc_forward_b': 'ABC Forward Test B. ML Battleground forward-test approach B - regime-gated validation.',
  'abc_forward_c': 'ABC Forward Test C. ML Battleground forward-test approach C - ensemble validation.',
  'fc_crypto_pro': 'FC Crypto Pro. Professional crypto signal feed with curated picks.',
  'riseoftheclaw': 'Rise of the Claw (mirror). Legacy KIMI mirror directory - may contain stale data. Primary source is kimi_riseoftheclaw.',
  'multi_asset': 'Multi-Asset Scanner. Forex + equity + crypto scanner with institutional-grade strategies. Uses TimeSeriesSplit validation.',
  'multi_asset_institutional': 'Multi-Asset Institutional. Institutional-grade picks from the multi-asset scanner with larger sizing and stricter filters.',
  'incubator_battleground': 'Battleground Incubator. 9 strategies in forward-testing: tournament winners, DLinear, spike MACD, funding carry, SMC FVG, etc.',
  'agreement_alpha': 'Agreement Alpha. System A+C consensus filter - only fires when both ML filter and deep learning agree.',
  'crypto_gainer_ml': 'Crypto Gainer ML. Machine learning model for identifying top crypto gainers using real Binance training data.',
  // LuxAlgo and additional systems
  'luxalgo_filters': 'LuxAlgo 5-Filter Confluence Engine. Automated signal generator inspired by LuxAlgo TradingView indicators. Runs 5 Python filters hourly via GitHub Actions: (1) Nadaraya-Watson Envelope - kernel regression for dynamic support/resistance, (2) TRAMA - Trend-Adjusted Moving Average for trend direction, (3) Smart Money Concepts - BOS/CHoCH/FVG institutional pattern detection, (4) AI Supertrend - ATR-based trend following with ML confidence, (5) Volume Anomaly - Z-score based volume spike detection. A pick requires 3+ filters to agree (confluence gate). Estimated 30-50% false signal reduction vs single-indicator approaches.',
  'ml_claws_of_doom': 'ML Claws of Doom. Proprietary multi-factor ML model combining KIMI scanner signals with battleground forward-test validation. Uses XGBoost + feature engineering on 50+ technical indicators. 50% WR across 56 trades - $1K?$1,101.',
  'claudes_test': 'Claude\'s Test Dashboard. Experimental sandbox for testing new scoring algorithms, UI features, and data pipeline changes before deploying to the main audit dashboard.',
  'spike_scanner': 'Spike Scanner. Detects sudden price spikes using rate-of-change + volume surge detection. Identifies pump events and trades the continuation/reversal pattern.',
  'ml_crypto_predictor': 'ML Crypto Predictor. Enhanced LSTM + XGBoost ensemble for price direction prediction. Uses technical + on-chain + sentiment features. Currently in forward-test validation.',
  'baby_strats_forward': 'Baby Strategies Forward Test. Large collection (~2,700 trades) of simple strategy variants being forward-tested. WARNING: 41.9% WR with -13,248% cumulative PnL - on probation. Used as a negative benchmark.',
  'ml_filter_a': 'ML Filter A. Machine learning signal filter that gates picks based on market condition classification. WARNING: -100% PnL - zero edge demonstrated. On probation.',
  'genome_hyperparam': 'Genome Hyperparameter. DNA evolution focused on optimizing indicator hyperparameters (RSI periods, EMA lengths, ATR multipliers) using genetic search instead of grid/random search.',
  'genome_neat': 'Genome NEAT. NeuroEvolution of Augmenting Topologies applied to trading - evolves both neural network architecture and weights to find optimal signal processing networks.',
  'revival_ml_system_b': 'Revival: ML System B. DNA mutations of HMM regime-detection strategies generated when ML Battleground System B is dormant.',
  'revival_ml_system_c': 'Revival: ML System C. DNA mutations of deep learning strategies generated during System C dormancy periods.',
  'revival_breakout_spike': 'Revival: Breakout Spike. DNA mutations of spike-based breakout strategies using cosine similarity to historical spike patterns.',
  'revival_crypto_gainer_ml': 'Revival: Crypto Gainer ML. DNA mutations of the ML gainer detection model for periods when the primary gainer scanner is stale.',
  // ?? 4 AI Challenge Curators (Round-based tournament picks) ??
  'ai_challenge_claude': '4 AI Challenge: Claude. Evolutionary Regime Engine - adapts strategy each round based on prior performance. R4 avg +1.51%. Uses MVRV, TVL inflows, scanner ML confluence, and regime reversal awareness.',
  'ai_challenge_grok': '4 AI Challenge: Grok. Keltner Compression Breakout - direction-agnostic volatility squeeze signals. BTC 70.3% historical WR. Tracks Keltner band expansion/compression cycles.',
  'ai_challenge_kimi_moonshot': '4 AI Challenge: KIMI Moonshot. Williams %R + SMA oscillator signals - oversold/overbought detection with SMA trend confirmation. Distinct from KIMI Rise of the Claw scanner.',
  'ai_challenge_antigravity': '4 AI Challenge: Antigravity. Regime-Aware Independent Thinker - 0W-8L lifetime, now pivoted to data-first approach. Follows scanner ML scores instead of contrarian bets.',
  'ai_challenge_mercury': '4 AI Challenge: Mercury. Tight-TP Precision - captures 2-3% moves quickly with tight stop losses. R4 ETH LONG TP HIT at $2135. Edge: speed and precision over magnitude.',
  'ai_challenge_predictable': '4 AI Challenge: Predictable. Highest ML Score ranking - picks the top 3 scanner BUY signals by raw ML confidence. R4 best performer at +1.84% avg. Pure data, no narrative.',
  'ai_challenge_scanner': '4 AI Challenge: Scanner. Alpha Engine ML-ranked signals entered as tournament competitor. R4 avg +2.40%. Uses bollinger_keltner_squeeze, kalman_filter, mvrv_contrarian strategies.',
  'smart_money': 'Smart Money Intelligence - institutional equity signals. Tracks Wall Street analyst ratings, insider buying/selling (MSPR sentiment), and institutional flows for 12 major stocks (AAPL, MSFT, GOOGL, AMZN, NVDA, TSLA, META, JPM, V, JNJ, UNH, XOM). Generates BUY/SELL signals when conviction score exceeds 60 with MODERATE+ confidence.',
};

// ?? Deduplication groups: systems that share underlying engines ??
// Within each group, picks with same symbol+direction count as ONE signal in the agreement matrix
const SYS_DEDUP_GROUPS = {
  'genome_gp': ['genetic_programmer','audit_ensemble','mape_evolver','ensemble_evolver','neat_neural','hyperparam_dna','failure_evolver','momentum_evolver','multitf_evolver','contrarian_evolver','genome','macd_dna_mutations','mutation_lab','pumpwatch_mutations','signal_engine_mutations','dna_winner_picks','battleground_mutations','universal_picks','genome_hyperparam','genome_neat'],
  'kimi': ['kimi_riseoftheclaw','kimi_live_signals','kimi_signal_tracking','riseoftheclaw'],
  'revival': ['revival_all','revival_battleground','revival_breakout_a','revival_breakout_b','revival_signal_engine','revival_kimi','revival_mercury2','revival_paper_trading','revival_ml_system_b','revival_ml_system_c','revival_breakout_spike','revival_crypto_gainer_ml'],
  'aggregators': ['aggregated_picks','signal_aggregator','super_signals'],
  'ai_challenge': ['ai_challenge_claude','ai_challenge_grok','ai_challenge_kimi_moonshot','ai_challenge_antigravity','ai_challenge_mercury','ai_challenge_predictable','ai_challenge_scanner'],
};

// ?? Live Price Updater - multi-API failover, auto-refresh every 30s ??
const PRICE_APIS = [
  {
    name: 'Binance',
    fetch: async () => {
      // Try multiple Binance hosts for geo-block failover
      const hosts = ['data-api.binance.vision','api.binance.com','api1.binance.com','api2.binance.com','api.binance.us'];
      for (const host of hosts) {
        try {
          const r = await fetch(`https://${host}/api/v3/ticker/price`, {signal: AbortSignal.timeout(8000)});
          if (!r.ok) continue;
          const d = await r.json();
          const m = {};
          for (const t of d) m[t.symbol] = parseFloat(t.price);
          if (Object.keys(m).length > 0) return m;
        } catch(e) { /* try next host */ }
      }
      throw new Error('All Binance hosts failed');
    }
  },
  {
    name: 'Bybit',
    fetch: async () => {
      const r = await fetch('https://api.bybit.com/v5/market/tickers?category=spot');
      if (!r.ok) throw new Error(r.status);
      const d = await r.json();
      const m = {};
      for (const t of (d.result?.list || [])) m[t.symbol] = parseFloat(t.lastPrice);
      return m;
    }
  },
  {
    name: 'CoinGecko',
    fetch: async (symbols) => {
      const idMap = {BTC:'bitcoin',ETH:'ethereum',SOL:'solana',XRP:'ripple',BNB:'binancecoin',
        DOGE:'dogecoin',ADA:'cardano',AVAX:'avalanche-2',LINK:'chainlink',DOT:'polkadot',
        NEAR:'near',HBAR:'hedera-hashgraph',OP:'optimism',MATIC:'matic-network',
        TRX:'tron',MANA:'decentraland',SHIB:'shiba-inu',BONK:'bonk',FLOKI:'floki',
        RENDER:'render-token',FET:'fetch-ai',UNI:'uniswap',AAVE:'aave',ARB:'arbitrum',
        SUI:'sui',APT:'aptos',SEI:'sei-network',PEPE:'pepe',WIF:'dogwifcoin',
        TON:'the-open-network',INJ:'injective-protocol',KAS:'kaspa',HYPE:'hyperliquid',
        IP:'story-protocol',TAO:'bittensor',STX:'blockstack',RUNE:'thorchain',
        PENDL:'pendle',TIA:'celestia',GRASS:'grass',GOAT:'goatseus-maximus',
        MOODENG:'moo-deng',POPCAT:'popcat',BRETT:'based-brett',FARTCOIN:'fartcoin',
        ZETA:'zetachain',MON:'monprotocol',MNT:'mantle',DYDX:'dydx',BERA:'berachain',
        INIT:'initia',XMR:'monero',LIT:'litentry',MERL:'merlin-chain',
        VINE:'vine',MAVIA:'heroes-of-mavia',MORPHO:'morpho',PROMPT:'wayfinder',
        ZORA:'zora',MEGA:'megaeth',STABLE:'stable-protocol',MELANIA:'melania-meme',
        GRIFFIN:'griffain',ZEREBRO:'zerebro',CHILLGUY:'just-a-chill-guy',
        AERO:'aerodrome-finance',CC:'lumi-credits',SKR:'sekiro',
        VVV:'venice-token',DOOD:'doodles-official',PURR:'purr',KASUSDT:'kaspa',
        GMX:'gmx',GMT:'stepn',MEME:'memecoin',ORDI:'ordinals',
        SUPER:'superfarm',ACE:'fusionist',ALT:'altlayer',DYM:'dymension',
        MANTA:'manta-network',UMA:'uma',W:'wormhole',STRK:'starknet',
        BOME:'book-of-meme',ETHFI:'ether-fi',SAGA:'saga-2',IO:'io-net',
        ZK:'zksync',HMSTR:'hamster-kombat',SCR:'scroll',BIO:'bio-protocol',
        NIL:'nil',MOVE:'movement',USUAL:'usual',BANANA:'banana-gun',
        TRB:'tellor',ARK:'ark',PEOPLE:'constitutiondao',XAI:'xai-blockchain',
        YGG:'yield-guild-games',TNSR:'tensor',
        REZ:'renzo',MINA:'mina-protocol',PENDLE:'pendle',
        PYTH:'pyth-network',SYRUP:'maple',HEMI:'hemi',
        LINEA:'linea',FOGO:'fogo',MET:'metis-token',
        GRIFFAIN:'griffain',
        NIGHT:'nights-watch',
        BABY:'baby',WCT:'walletconnect',
        HYPER:'hyperion',XPL:'xpl',RLUSD:'rlusd',USDE:'ethena',
        FDUSD:'first-digital-usd',KITE:'kite-ai',
        SIGN:'sign',DEGO:'dego-finance',COS:'contentos',
        ROBO:'robo-global',BARD:'bard-ai',KAT:'kat',
        PIXEL:'pixels',VANRY:'vanar-chain',
        LUNC:'terra-luna',NEIRO:'neiro'};
      const bases = [...new Set(symbols.map(s => s.replace(/USDT$|USD$/,'')))];
      const ids = bases.map(b => idMap[b] || b.toLowerCase()).filter(Boolean).join(',');
      if (!ids) return {};
      const r = await fetch(`https://api.coingecko.com/api/v3/simple/price?ids=${ids}&vs_currencies=usd`);
      if (!r.ok) throw new Error(r.status);
      const data = await r.json();
      const m = {};
      for (const [id, v] of Object.entries(data)) {
        const base = Object.entries(idMap).find(([k,v2]) => v2===id)?.[0] || id.toUpperCase();
        m[base+'USDT'] = v.usd;
        m[base+'USD'] = v.usd;
      }
      return m;
    }
  },
  {
    name: 'CryptoCompare',
    fetch: async (symbols) => {
      const bases = [...new Set(symbols.map(s => s.replace(/USDT$|USD$/,'')))].slice(0,50);
      const r = await fetch(`https://min-api.cryptocompare.com/data/pricemulti?fsyms=${bases.join(',')}&tsyms=USD`);
      if (!r.ok) throw new Error(r.status);
      const data = await r.json();
      const m = {};
      for (const [base, obj] of Object.entries(data)) {
        if (obj.USD) { m[base+'USDT'] = obj.USD; m[base+'USD'] = obj.USD; }
      }
      return m;
    }
  }
];

let _livePriceState = { api: null, lastUpdate: null, updated: 0, total: 0, errors: [] };

// ?? Commodity symbol map (XAGUSDT ? XAG/USD via forex API) ??
const COMMODITY_MAP = {
  'XAGUSDT': {base:'XAG', quote:'USD'},
  'XAUUSDT': {base:'XAU', quote:'USD'},
  'XPTUSDT': {base:'XPT', quote:'USD'},
  'XPDUSDT': {base:'XPD', quote:'USD'},
};

// ?? Forex live price fetcher ??
// Forex =X symbols (EURUSD=X) and commodity USDT symbols need dedicated APIs
async function fetchForexPrices(picks) {
  // Include both =X forex pairs AND commodity USDT symbols
  const forexPicks = picks.filter(p => {
    const sym = p.symbol || '';
    return sym.includes('=X') || COMMODITY_MAP[sym];
  });
  if (!forexPicks.length) return 0;

  // Parse forex symbols: EURUSD=X ? base=EUR, quote=USD; XAGUSDT ? base=XAG, quote=USD
  const forexPairs = {};
  for (const p of forexPicks) {
    // Check commodity map first (XAGUSDT, XAUUSDT, etc.)
    if (COMMODITY_MAP[p.symbol]) {
      forexPairs[p.symbol] = COMMODITY_MAP[p.symbol];
      continue;
    }
    const sym = p.symbol.replace('=X','');
    // Standard 6-char forex pairs: first 3 = base, last 3 = quote
    if (sym.length === 6) {
      const base = sym.substring(0, 3);
      const quote = sym.substring(3, 6);
      forexPairs[p.symbol] = { base, quote };
    }
  }
  if (!Object.keys(forexPairs).length) return 0;

  // Collect unique bases we need rates for (all vs USD)
  const allCurrencies = new Set();
  for (const {base, quote} of Object.values(forexPairs)) {
    allCurrencies.add(base);
    allCurrencies.add(quote);
  }
  allCurrencies.delete('USD');

  // Fetch rates from multiple free APIs
  let usdRates = {}; // currency -> rate vs USD (e.g., EUR -> 1.14)
  usdRates['USD'] = 1.0;

  const forexApis = [
    {
      name: 'ExchangeRate-API',
      fetch: async () => {
        const r = await fetch('https://open.er-api.com/v6/latest/USD', {signal: AbortSignal.timeout(8000)});
        if (!r.ok) throw new Error(r.status);
        const d = await r.json();
        return d.rates || {};
      },
      parse: (rates) => {
        // rates are USD-based: EUR=0.877 means 1 USD = 0.877 EUR, so EURUSD = 1/0.877
        const m = {};
        for (const [cur, rate] of Object.entries(rates)) {
          if (rate > 0) m[cur] = 1.0 / rate; // Convert to "1 unit of currency = X USD"
        }
        m['USD'] = 1.0;
        return m;
      }
    },
    {
      name: 'Frankfurter',
      fetch: async () => {
        const symbols = [...allCurrencies].join(',');
        const r = await fetch(`https://api.frankfurter.app/latest?from=USD&to=${symbols}`, {signal: AbortSignal.timeout(8000)});
        if (!r.ok) throw new Error(r.status);
        const d = await r.json();
        return d.rates || {};
      },
      parse: (rates) => {
        const m = {};
        for (const [cur, rate] of Object.entries(rates)) {
          if (rate > 0) m[cur] = 1.0 / rate;
        }
        m['USD'] = 1.0;
        return m;
      }
    }
  ];

  for (const api of forexApis) {
    try {
      const rawRates = await api.fetch();
      usdRates = api.parse(rawRates);
      if (Object.keys(usdRates).length > 2) {
        console.log(`[FOREX] Got ${Object.keys(usdRates).length} rates from ${api.name}`);
        break;
      }
    } catch(e) {
      console.warn(`[FOREX] ${api.name} failed:`, e.message);
    }
  }

  if (Object.keys(usdRates).length <= 1) return 0;

  // Compute cross rates and apply to picks
  let updated = 0;
  for (const p of forexPicks) {
    const pair = forexPairs[p.symbol];
    if (!pair) continue;
    const baseRate = usdRates[pair.base]; // e.g., EUR = 1.14 USD
    const quoteRate = usdRates[pair.quote]; // e.g., USD = 1.0
    if (!baseRate || !quoteRate) continue;

    // Cross rate: EURUSD = baseRate / quoteRate = 1.14/1.0 = 1.14
    // GBPJPY = GBP_in_USD / JPY_in_USD = 1.30 / 0.0063 = 206.3
    const livePrice = baseRate / quoteRate;
    const entry = parseFloat(p.entry_price) || 0;
    if (!entry || !livePrice) continue;
    // v101: Price sanity check — reject live prices that deviate >50% from entry
    // Prevents -99% PnL from bad API responses (CVX showed -99.11% from wrong price)
    if (entry > 0 && Math.abs(livePrice - entry) / entry > 0.50) {
      console.warn('[Price] Rejected', p.symbol, 'live=', livePrice, 'entry=', entry, 'deviation>', '50%');
      continue; // Keep server-side PnL
    }

    p._livePrice = livePrice;
    p.current_price = livePrice;
    if (p.direction === 'SHORT' || p.direction === 'SELL') {
      p.pnl_pct = parseFloat(((entry - livePrice) / entry * 100).toFixed(4));
    } else {
      p.pnl_pct = parseFloat(((livePrice - entry) / entry * 100).toFixed(4));
    }
    if (Math.abs(p.pnl_pct) > 100) { p.pnl_flagged = true; p.pnl_pct = null; continue; }
    const tp = parseFloat(p.take_profit), sl = parseFloat(p.stop_loss);
    if (tp && sl && entry) {
      const tpDist = Math.abs(tp - entry), slDist = Math.abs(sl - entry);
      const total = tpDist + slDist;
      if (total > 0) {
        if (p.direction === 'SHORT' || p.direction === 'SELL') {
          const progress = (entry - livePrice) / (entry - tp);
          p.tp_remaining_pct = parseFloat(Math.max(0, Math.min(100, (1 - progress) * 100)).toFixed(1));
          const slProgress = (livePrice - entry) / (sl - entry);
          p.sl_remaining_pct = parseFloat(Math.max(0, Math.min(100, (1 - slProgress) * 100)).toFixed(1));
          p.price_position = parseFloat(((entry - livePrice) / total * 100 + slDist/total*100).toFixed(1));
        } else {
          const progress = (livePrice - entry) / (tp - entry);
          p.tp_remaining_pct = parseFloat(Math.max(0, Math.min(100, (1 - progress) * 100)).toFixed(1));
          const slProgress = (entry - livePrice) / (entry - sl);
          p.sl_remaining_pct = parseFloat(Math.max(0, Math.min(100, (1 - slProgress) * 100)).toFixed(1));
          p.price_position = parseFloat(((livePrice - sl) / total * 100).toFixed(1));
        }
      }
    }
    // TP/SL breach detection
    if (tp && entry) {
      if (p.direction === 'SHORT' || p.direction === 'SELL') {
        if (livePrice <= tp * 1.001) p._resolved_live = 'TP_HIT';
        else if (sl && livePrice >= sl * 0.999) p._resolved_live = 'SL_HIT';
      } else {
        if (livePrice >= tp * 0.999) p._resolved_live = 'TP_HIT';
        else if (sl && livePrice <= sl * 1.001) p._resolved_live = 'SL_HIT';
      }
    }
    updated++;
  }
  console.log(`[FOREX] Updated ${updated}/${forexPicks.length} forex picks with live prices`);
  return updated;
}

// ?? Stock/ETF/Futures live price fetcher ??
// Only fetches REAL stocks/ETFs - NOT crypto tokens with bare symbols
const _KNOWN_STOCKS = new Set([
  'SPY','QQQ','AAPL','NVDA','MSFT','AMZN','GOOG','GOOGL','META','TSLA','AMD','AVGO','ADBE','CRM','CSCO','ORCL','IBM','NFLX',
  'JPM','BAC','WFC','GS','MS','SCHW','V','MA',
  'JNJ','PFE','UNH','LLY','MRK','ABBV',
  'XOM','CVX','COP','SLB','XLE',
  'HD','WMT','MCD','NKE','COST','KO','PEP','PG','DIS','UBER',
  'CAT','BA','RTX','GE','HON','LIN','UPS',
  'NEE','SO','PLD','AMT',
  'GLD','SLV','IWM','HYG','XLF','SOXX',
  'NIO','AMC','RIOT','COIN','BB',
  'GC','HG','SI','ZN','YM', // futures
]);
async function fetchStockPrices(picks) {
  // Only pick up symbols that are known stocks/ETFs/futures - NOT crypto
  // Also allow explicit asset_class:'EQUITY' picks (e.g. from AI Battle / Claude Top Picks tabs)
  const stockPicks = picks.filter(p => {
    const sym = (p.symbol || '').replace('=F','');
    if (sym.includes('=X') || sym.endsWith('USDT') || sym.endsWith('USD') || sym.endsWith('-USD')) return false;
    if ((p.asset_class || '').toUpperCase() === 'EQUITY') return true;
    return _KNOWN_STOCKS.has(sym);
  });
  if (!stockPicks.length) return 0;

  const symbolMap = {};
  for (const p of stockPicks) {
    const apiSym = p.symbol.replace('=F','');
    symbolMap[apiSym] = p.symbol;
  }
  const uniqueSymbols = [...new Set(Object.keys(symbolMap))];
  if (!uniqueSymbols.length) return 0;

  console.log(`[STOCKS] Fetching prices for ${uniqueSymbols.length} stock/ETF symbols...`);
  let priceMap = {};

  // Tier 0a: Pre-baked prices from CI pipeline (server-side yfinance, no CORS ever)
  // Written by audit_trail/fetch_stock_prices.py during each workflow run.
  // Served from audit/data/stock_prices.json - same data/ dir as dashboard_payload.json.
  try {
    const r = await fetch('data/stock_prices.json?t=' + Date.now(), {signal: AbortSignal.timeout(8000)});
    if (r.ok) {
      const data = await r.json();
      const baked = data.prices || {};
      let bakedCount = 0;
      for (const [sym, price] of Object.entries(baked)) {
        if (price > 0 && (symbolMap[sym] !== undefined || _KNOWN_STOCKS.has(sym.replace('=F','')))) {
          priceMap[symbolMap[sym] || sym] = price;
          bakedCount++;
        }
      }
      if (bakedCount > 0) {
        console.log(`[STOCKS] Pre-baked CI prices: ${bakedCount}/${uniqueSymbols.length} (updated: ${data.updated_at || '?'})`);
        // If we got the majority of symbols, skip all other tiers and return early
        if (bakedCount >= uniqueSymbols.length * 0.5) {
          let updated = 0;
          for (const p of stockPicks) {
            const livePrice = priceMap[p.symbol];
            if (!livePrice) continue;
            const entry = parseFloat(p.entry_price) || 0;
            if (!entry) continue;
            p._livePrice = livePrice; p.current_price = livePrice;
            const isShort = p.direction === 'SHORT' || p.direction === 'SELL';
            p.pnl_pct = isShort
              ? parseFloat(((entry - livePrice) / entry * 100).toFixed(4))
              : parseFloat(((livePrice - entry) / entry * 100).toFixed(4));
            updated++;
          }
          console.log(`[STOCKS] Early return from pre-baked: ${updated} picks updated`);
          return updated;
        }
      }
    }
  } catch(e) { console.warn('[STOCKS] Pre-baked CI prices failed:', e.message); }

  // Tier 0: Own GitHub Pages JSON (updated every 30 min by production scanner via yfinance)
  // No CORS issues - same origin. Most reliable source.
  // 2026-04-12: path fixed alpha/data/ -> alpha_engine/data/ per
  // .planning/kimi-review/10_frontend_fixes_2026-04-12.md Fix 4 (Option B).
  // The repo has the file at alpha_engine/data/, not alpha/data/.
  try {
    // 2026-04-12: switched to same-origin relative URL (gh-pages has no alpha_engine/ path)
    const ghUrl = 'data/stock_forex_prices.json';
    const r = await fetch(ghUrl + '?t=' + Date.now(), {signal: AbortSignal.timeout(8000)});
    if (r.ok) {
      const data = await r.json();
      const prices = data.prices || {};
      for (const [sym, price] of Object.entries(prices)) {
        if (price > 0) {
          const origSym = symbolMap[sym] || sym;
          if (_KNOWN_STOCKS.has(sym.replace('=F','')) || _KNOWN_STOCKS.has(origSym.replace('=F',''))) {
            priceMap[origSym] = price;
          }
        }
      }
      if (Object.keys(priceMap).length > 0) {
        console.log(`[STOCKS] GitHub Pages JSON: ${Object.keys(priceMap).length} prices (updated ${data.updated_at || '?'})`);
      }
    }
  } catch(e) { console.warn('[STOCKS] GitHub Pages JSON failed:', e.message); }

  // Tier 1: Yahoo Finance v8 spark - single batch request, free, no key needed
  try {
    const syms = uniqueSymbols.join(',');
    const r = await fetch('https://query1.finance.yahoo.com/v8/finance/spark?symbols=' + encodeURIComponent(syms) + '&range=1d&interval=1d', {signal: AbortSignal.timeout(10000)});
    if (r.ok) {
      const data = await r.json();
      (data.spark?.result || []).forEach(item => {
        const close = item.response?.[0]?.meta?.regularMarketPrice;
        if (item.symbol && close) { priceMap[symbolMap[item.symbol] || item.symbol] = close; }
      });
      if (Object.keys(priceMap).length > 0) {
        console.log(`[STOCKS] Yahoo v8: ${Object.keys(priceMap).length}/${uniqueSymbols.length} prices`);
        if (Object.keys(priceMap).length > uniqueSymbols.length * 0.5) { /* fall through to apply */ }
      }
    }
  } catch(e) { console.warn('[STOCKS] Yahoo v8 failed:', e.message); }

  // Tier 2: Yahoo Finance v7 quote - batch, free
  if (Object.keys(priceMap).length <= uniqueSymbols.length * 0.5) {
    try {
      const syms = uniqueSymbols.join(',');
      const r = await fetch('https://query1.finance.yahoo.com/v7/finance/quote?symbols=' + encodeURIComponent(syms), {signal: AbortSignal.timeout(10000)});
      if (r.ok) {
        const data = await r.json();
        (data.quoteResponse?.result || []).forEach(q => {
          if (q.symbol && q.regularMarketPrice) { priceMap[symbolMap[q.symbol] || q.symbol] = q.regularMarketPrice; }
        });
        if (Object.keys(priceMap).length > 0) console.log(`[STOCKS] Yahoo v7: ${Object.keys(priceMap).length}/${uniqueSymbols.length} prices`);
      }
    } catch(e) { console.warn('[STOCKS] Yahoo v7 failed:', e.message); }
  }

  // Tier 3: Yahoo v6 via alternate host (query2)
  if (Object.keys(priceMap).length <= uniqueSymbols.length * 0.5) {
    try {
      const syms = uniqueSymbols.join(',');
      const r = await fetch('https://query2.finance.yahoo.com/v6/finance/quote?symbols=' + encodeURIComponent(syms), {signal: AbortSignal.timeout(10000)});
      if (r.ok) {
        const data = await r.json();
        (data.quoteResponse?.result || []).forEach(q => {
          if (q.symbol && q.regularMarketPrice) { priceMap[symbolMap[q.symbol] || q.symbol] = q.regularMarketPrice; }
        });
        if (Object.keys(priceMap).length > 0) console.log(`[STOCKS] Yahoo v6: ${Object.keys(priceMap).length}/${uniqueSymbols.length} prices`);
      }
    } catch(e) { console.warn('[STOCKS] Yahoo v6 failed:', e.message); }
  }

  // Tier 4: Twelve Data - free tier, 800 req/day, batch up to 12
  {
    const missing4 = uniqueSymbols.filter(s => !priceMap[symbolMap[s] || s]);
    if (missing4.length > 0) {
      try {
        for (let i = 0; i < missing4.length; i += 12) {
          const chunk = missing4.slice(i, i + 12).join(',');
          const r = await fetch('https://api.twelvedata.com/price?symbol=' + encodeURIComponent(chunk) + '&apikey=demo', {signal: AbortSignal.timeout(8000)});
          if (r.ok) {
            const data = await r.json();
            if (data && typeof data === 'object') {
              if (data.price) {
                // Single symbol response
                const price = parseFloat(data.price);
                if (price > 0) priceMap[symbolMap[missing4[i]] || missing4[i]] = price;
              } else {
                for (const [sym, val] of Object.entries(data)) {
                  const price = parseFloat(val?.price || val);
                  if (price > 0) priceMap[symbolMap[sym] || sym] = price;
                }
              }
            }
          }
          if (i + 12 < missing4.length) await new Promise(r => setTimeout(r, 500));
        }
        if (Object.keys(priceMap).length > 0) console.log(`[STOCKS] TwelveData: ${Object.keys(priceMap).length}/${uniqueSymbols.length} prices`);
      } catch(e) { console.warn('[STOCKS] Twelve Data failed:', e.message); }
    }
  }

  // Tier 5: Alpha Vantage - free, 25 req/day, up to 5 remaining gaps
  {
    const missing5 = uniqueSymbols.filter(s => !priceMap[symbolMap[s] || s]).slice(0, 5);
    if (missing5.length > 0) {
      try {
        for (const sym of missing5) {
          const r = await fetch(`https://www.alphavantage.co/query?function=GLOBAL_QUOTE&symbol=${sym}&apikey=demo`, {signal: AbortSignal.timeout(8000)});
          if (r.ok) {
            const d = await r.json();
            const price = parseFloat(d?.['Global Quote']?.['05. price']);
            if (price > 0) priceMap[symbolMap[sym] || sym] = price;
          }
          await new Promise(r => setTimeout(r, 300));
        }
        if (Object.keys(priceMap).length > 0) console.log(`[STOCKS] AlphaVantage: ${Object.keys(priceMap).length}/${uniqueSymbols.length} prices`);
      } catch(e) { console.warn('[STOCKS] AlphaVantage failed:', e.message); }
    }
  }

  // Tier 6: FMP - capped at 5 to avoid 429
  {
    const missing6 = uniqueSymbols.filter(s => !priceMap[symbolMap[s] || s]).slice(0, 5);
    if (missing6.length > 0) {
      try {
        const FMP_KEY = 'iF4K10WedJZINDhUWGXlGAiA57rn4sRD';
        for (const sym of missing6) {
          try {
            const r = await fetch(`https://financialmodelingprep.com/stable/profile?symbol=${sym}&apikey=${FMP_KEY}`, {signal: AbortSignal.timeout(8000)});
            if (r.ok) {
              const data = await r.json();
              const entry = Array.isArray(data) ? data[0] : data;
              if (entry?.price) { priceMap[symbolMap[entry.symbol || sym] || sym] = entry.price; }
            }
          } catch(e) { /* skip individual */ }
          await new Promise(r => setTimeout(r, 200));
        }
        if (Object.keys(priceMap).length > 0) console.log(`[STOCKS] FMP: ${Object.keys(priceMap).length}/${uniqueSymbols.length} prices`);
      } catch(e) { console.warn('[STOCKS] FMP failed:', e.message); }
    }
  }

  // Tier 7: Google Finance scrape via allorigins proxy (last resort, up to 3)
  {
    const missing7 = uniqueSymbols.filter(s => !priceMap[symbolMap[s] || s]).slice(0, 3);
    if (missing7.length > 0) {
      try {
        for (const sym of missing7) {
          const cleanSym = sym.replace('=F', '');
          const r = await fetch('https://api.allorigins.win/raw?url=' + encodeURIComponent('https://www.google.com/finance/quote/' + cleanSym + ':NYSE'), {signal: AbortSignal.timeout(10000)});
          if (r.ok) {
            const html = await r.text();
            const match = html.match(/data-last-price="([0-9.]+)"/);
            if (match) priceMap[symbolMap[sym] || sym] = parseFloat(match[1]);
          }
          await new Promise(r => setTimeout(r, 500));
        }
      } catch(e) { console.warn('[STOCKS] Google scrape failed:', e.message); }
    }
  }

  const _finalMissed = uniqueSymbols.filter(s => !priceMap[symbolMap[s] || s]);
  if (_finalMissed.length > 0) console.warn(`[STOCKS] Still missing after 7 tiers: ${_finalMissed.join(', ')}`);
  console.log(`[STOCKS] Final: ${Object.keys(priceMap).length}/${uniqueSymbols.length} prices resolved`);

  if (!Object.keys(priceMap).length) return 0;

  // Apply prices
  let updated = 0;
  for (const p of stockPicks) {
    const livePrice = priceMap[p.symbol];
    if (!livePrice) continue;
    const entry = parseFloat(p.entry_price) || 0;
    if (!entry) continue;
    p._livePrice = livePrice; p.current_price = livePrice;
    const isShort = p.direction === 'SHORT' || p.direction === 'SELL';
    p.pnl_pct = isShort
      ? parseFloat(((entry - livePrice) / entry * 100).toFixed(4))
      : parseFloat(((livePrice - entry) / entry * 100).toFixed(4));
    if (Math.abs(p.pnl_pct) > 500) { p.pnl_flagged = true; p.pnl_pct = null; continue; }
    const tp = parseFloat(p.take_profit), sl = parseFloat(p.stop_loss);
    if (tp && sl && entry) {
      const tpDist = Math.abs(tp - entry), slDist = Math.abs(sl - entry), total = tpDist + slDist;
      if (total > 0) {
        if (isShort) {
          p.tp_remaining_pct = parseFloat(Math.max(0, Math.min(100, (1-(entry-livePrice)/(entry-tp))*100)).toFixed(1));
          p.sl_remaining_pct = parseFloat(Math.max(0, Math.min(100, (1-(livePrice-entry)/(sl-entry))*100)).toFixed(1));
          p.price_position = parseFloat(((entry-livePrice)/total*100+slDist/total*100).toFixed(1));
        } else {
          p.tp_remaining_pct = parseFloat(Math.max(0, Math.min(100, (1-(livePrice-entry)/(tp-entry))*100)).toFixed(1));
          p.sl_remaining_pct = parseFloat(Math.max(0, Math.min(100, (1-(entry-livePrice)/(entry-sl))*100)).toFixed(1));
          p.price_position = parseFloat(((livePrice-sl)/total*100).toFixed(1));
        }
      }
    }
    if (tp && entry) {
      if (isShort) {
        if (livePrice <= tp * 1.001) p._resolved_live = 'TP_HIT';
        else if (sl && livePrice >= sl * 0.999) p._resolved_live = 'SL_HIT';
      } else {
        if (livePrice >= tp * 0.999) p._resolved_live = 'TP_HIT';
        else if (sl && livePrice <= sl * 1.001) p._resolved_live = 'SL_HIT';
      }
    }
    updated++;
  }
  console.log(`[STOCKS] Updated ${updated}/${stockPicks.length} stock/ETF picks with live prices`);
  return updated;
}

async function fetchLivePrices(isAutoRefresh) {
  const picks = D.picks?.active || [];
  if (!picks.length) return;

  // Fetch forex prices first (dedicated API)
  let nonCryptoUpdated = 0;
  try {
    nonCryptoUpdated = await fetchForexPrices(picks);
  } catch(e) { console.warn('[FOREX] fetch failed:', e.message); }

  // Fetch stock/ETF/futures prices (dedicated API)
  try {
    nonCryptoUpdated += await fetchStockPrices(picks);
  } catch(e) { console.warn('[STOCKS] fetch failed:', e.message); }

  // Apply server-side prices for stock/ETF picks (no free browser API)
  for (const p of picks) {
    const sym = p.symbol || '';
    if (sym.includes('=X') || sym.endsWith('USDT') || sym.endsWith('USD') || sym.endsWith('-USD') || (p.asset_class||'').toUpperCase() === 'CRYPTO') continue;
    const serverPrice = parseFloat(p.current_price) || 0;
    const entry = parseFloat(p.entry_price) || 0;
    if (!entry || !serverPrice || Math.abs(serverPrice - entry) / entry < 0.00001) continue;
    p._livePrice = serverPrice;
    if (p.direction === 'SHORT' || p.direction === 'SELL') {
      p.pnl_pct = parseFloat(((entry - serverPrice) / entry * 100).toFixed(4));
    } else {
      p.pnl_pct = parseFloat(((serverPrice - entry) / entry * 100).toFixed(4));
    }
    if (Math.abs(p.pnl_pct) > 500) { p.pnl_flagged = true; p.pnl_pct = null; continue; }
    nonCryptoUpdated++;
  }

  // ?? Symbol normalizer: maps variant formats to Binance-compatible tickers ??
  // Returns {apiSym, multiplier} - multiplier scales price back to original denomination
  function normalizeCryptoSym(raw) {
    let sym = raw.replace(/-/g, '');
    let mult = 1;
    // kPEPEUSDT / kBONKUSDT ? Hyperliquid 1000x notation ? strip k, price * 1000
    if (/^k[A-Z]/.test(sym)) {
      sym = sym.substring(1);  // kPEPEUSDT ? PEPEUSDT
      mult = 1000;
    }
    // KPEPEUSDT / KBONKUSDT ? uppercase K variant
    if (/^K[A-Z]{3,}USDT$/.test(sym) && !sym.startsWith('KAS') && !sym.startsWith('KDA')) {
      sym = sym.substring(1);
      mult = 1000;
    }
    // 1000PEPEUSDT ? futures format ? strip 1000, price * 1000
    if (sym.startsWith('1000')) {
      sym = sym.substring(4);
      mult = 1000;
    }
    // FLOKI_USDT ? strip underscore
    sym = sym.replace(/_/g, '');
    // Bare tickers need USDT suffix
    if (!sym.endsWith('USDT') && !sym.endsWith('USD')) sym += 'USDT';
    return { apiSym: sym, multiplier: mult };
  }

  // Build unique API symbols and track multipliers per original symbol
  const symMultipliers = {};  // originalSym ? {apiSym, multiplier}
  const cryptoPickSyms = picks
    .filter(p => {
      const sym = p.symbol || '';
      if (COMMODITY_MAP[sym]) return false;
      return sym.endsWith('USDT') || sym.endsWith('USD') || sym.endsWith('-USD') ||
             sym.startsWith('1000') || /^k[A-Z]/.test(sym) || /^K[A-Z]{3,}USDT/.test(sym) ||
             (p.asset_class||'').toUpperCase() === 'CRYPTO';
    })
    .map(p => p.symbol);

  for (const raw of cryptoPickSyms) {
    if (!symMultipliers[raw]) symMultipliers[raw] = normalizeCryptoSym(raw);
  }
  const cryptoSyms = [...new Set(Object.values(symMultipliers).map(v => v.apiSym))];
  if (!cryptoSyms.length) { if (nonCryptoUpdated > 0) renderPicks(); return; }

  let priceMap = {};
  let usedApi = null;
  const errors = [];

  // Try each API in order until one succeeds with data
  for (const api of PRICE_APIS) {
    try {
      const result = await api.fetch(cryptoSyms);
      if (Object.keys(result).length > 0) {
        if (!usedApi) usedApi = api.name;
        const before = Object.keys(priceMap).length;
        Object.assign(priceMap, result);
        const after = Object.keys(priceMap).length;
        if (after > before && usedApi !== api.name) usedApi += '+' + api.name;
        const matched = cryptoSyms.filter(s => priceMap[s] || priceMap[s.replace(/USD$/,'USDT')] || priceMap[s + 'USDT'] || priceMap[s + 'USD']).length;
        if (matched >= cryptoSyms.length * 0.8) break;
      }
    } catch(e) {
      errors.push(`${api.name}: ${e.message}`);
    }
  }

  if (Object.keys(priceMap).length === 0) {
    _livePriceState.errors = errors;
    _updateLiveIndicator();
    return;
  }

  let updated = 0;
  for (const p of picks) {
    const raw = (p.symbol||'');
    const norm = symMultipliers[raw] || normalizeCryptoSym(raw);
    const apiSym = norm.apiSym;
    const rawPrice = priceMap[apiSym] || priceMap[apiSym.replace(/USD$/,'USDT')] || priceMap[apiSym + 'USDT'] || priceMap[apiSym + 'USD'];
    // Apply multiplier: kPEPEUSDT entry is 0.003 (= PEPE*1000), so live price = PEPE * 1000
    const livePrice = rawPrice ? rawPrice * norm.multiplier : null;
    if (!livePrice || !p.entry_price) continue;
    const entry = parseFloat(p.entry_price);
    if (!entry) continue;
    p._livePrice = livePrice;
    if (p.direction === 'SHORT') {
      p.pnl_pct = parseFloat(((entry - livePrice) / entry * 100).toFixed(4));
    } else {
      p.pnl_pct = parseFloat(((livePrice - entry) / entry * 100).toFixed(4));
    }
    if (Math.abs(p.pnl_pct) > 500) {
      p.pnl_flagged = true; p.pnl_raw = p.pnl_pct; p.pnl_pct = null; continue;
    }
    const tp = parseFloat(p.take_profit), sl = parseFloat(p.stop_loss);
    if (tp && sl && entry) {
      const tpDist = Math.abs(tp - entry), slDist = Math.abs(sl - entry);
      const total = tpDist + slDist;
      if (total > 0) {
        if (p.direction === 'SHORT') {
          const progress = (entry - livePrice) / (entry - tp);
          p.tp_remaining_pct = parseFloat(Math.max(0, Math.min(100, (1 - progress) * 100)).toFixed(1));
          const slProgress = (livePrice - entry) / (sl - entry);
          p.sl_remaining_pct = parseFloat(Math.max(0, Math.min(100, (1 - slProgress) * 100)).toFixed(1));
          p.price_position = parseFloat(((entry - livePrice) / total * 100 + slDist/total*100).toFixed(1));
        } else {
          const progress = (livePrice - entry) / (tp - entry);
          p.tp_remaining_pct = parseFloat(Math.max(0, Math.min(100, (1 - progress) * 100)).toFixed(1));
          const slProgress = (entry - livePrice) / (entry - sl);
          p.sl_remaining_pct = parseFloat(Math.max(0, Math.min(100, (1 - slProgress) * 100)).toFixed(1));
          p.price_position = parseFloat(((livePrice - sl) / total * 100).toFixed(1));
        }
      }
    }
    // TP/SL breach detection (0.1% buffer for spread/slippage)
    if (tp && entry) {
      if (p.direction === 'SHORT') {
        if (livePrice <= tp * 1.001) { p._resolved_live = 'TP_HIT'; }
        else if (sl && livePrice >= sl * 0.999) { p._resolved_live = 'SL_HIT'; }
      } else {
        if (livePrice >= tp * 0.999) { p._resolved_live = 'TP_HIT'; }
        else if (sl && livePrice <= sl * 1.001) { p._resolved_live = 'SL_HIT'; }
      }
    }
    updated++;
  }

  updated += nonCryptoUpdated; // Include forex/stock picks in count
  _livePriceState = { api: usedApi || (nonCryptoUpdated > 0 ? 'server-side' : null), lastUpdate: new Date(), updated, total: picks.length, errors };

  if (updated > 0) {
    if (!isAutoRefresh) {
      window._livePriceApi = usedApi;
      _appendLivePnlCards(usedApi);
    }
    _updateLiveIndicator();
    renderPicks();
    renderAgreementMatrix();
    renderOverview();
    renderLeaderboard();
  }
}

// Reusable function to append live PnL cards to summary - called on initial fetch AND after renderSummary()
function _appendLivePnlCards(apiName) {
  const picks = ((D.picks||{}).active||[]);
  const f = typeof getFilters === 'function' ? getFilters() : {};
  const livePicks = picks.filter(p => p._livePrice).filter(p => typeof matchFilter === 'function' ? matchFilter(p, f) : true);
  // Also apply score tier filter
  const scoreTier = (el('f-score-tier') || {}).value || '';
  const filteredLive = livePicks.filter(p => {
    const s = p.score || 0;
    if (scoreTier === 'noise') return s < 30;
    if (scoreTier === 'paper') return s >= 30 && s < 50;
    if (scoreTier === 'trade') return s >= 50;
    if (scoreTier === 'conviction') return s >= 70;
    return true;
  });
  const activePnls = filteredLive.map(p => p.pnl_pct || 0);
  if (activePnls.length > 0) {
    const avgActivePnl = activePnls.reduce((a,b) => a+b, 0) / activePnls.length;
    const positiveCount = activePnls.filter(p => p > 0).length;
    const negativeCount = activePnls.filter(p => p <= 0).length;
    const summaryEl = el('summary-cards');
    if (summaryEl) {
      // Remove existing live cards first to avoid duplication
      summaryEl.querySelectorAll('.live-pnl-card').forEach(c => c.remove());
      const liveCard = document.createElement('div');
      liveCard.className = 'stat-card live-pnl-card';
      liveCard.innerHTML = `<div class="label">Active PnL (Live) <span style="color:#22c55e;font-size:9px">\u26a1</span></div><div class="value ${avgActivePnl >= 0 ? 'positive' : 'negative'}">${avgActivePnl >= 0 ? '+' : ''}${avgActivePnl.toFixed(2)}%</div><div class="sub-detail">${filteredLive.length} picks with live prices</div><div class="card-tip">Average unrealized PnL across all active picks with live price data. Auto-refreshes every 30s via ${apiName||'API'}. Only includes picks matched by current filters.</div>`;
      summaryEl.appendChild(liveCard);
      const liveSplitCard = document.createElement('div');
      liveSplitCard.className = 'stat-card live-pnl-card';
      liveSplitCard.innerHTML = `<div class="label">Active W/L (Live) <span style="color:#22c55e;font-size:9px">\u26a1</span></div><div class="value">${positiveCount} / ${negativeCount}</div><div class="sub-detail">${(positiveCount/(positiveCount+negativeCount)*100).toFixed(0)}% currently green</div><div class="card-tip">Of the ${filteredLive.length} live-priced picks, how many are currently profitable (green) vs underwater (red). This is a snapshot \u2014 picks can flip as prices move.</div>`;
      summaryEl.appendChild(liveSplitCard);
    }
  }
}

function _updateLiveIndicator() {
  let ind = document.getElementById('live-price-indicator');
  if (!ind) {
    ind = document.createElement('div');
    ind.id = 'live-price-indicator';
    ind.style.cssText = 'font-size:11px;padding:6px 12px;background:linear-gradient(135deg,#0d1117cc,#161b22cc);border:1px solid #30363d;border-radius:6px;margin:8px 0;display:flex;align-items:center;gap:8px;flex-wrap:wrap;';
    const bar = document.querySelector('.filter-bar');
    if (bar) bar.parentElement.insertBefore(ind, bar.nextSibling);
    else document.querySelector('.header')?.appendChild(ind);
  }
  const s = _livePriceState;
  if (s.errors.length > 0 && !s.api) {
    ind.innerHTML = `<span style="color:#ef4444">\u274c All price APIs failed</span><span style="color:#666;font-size:10px">${s.errors.join(' | ')}</span>`;
  } else {
    const ts = s.lastUpdate ? s.lastUpdate.toLocaleTimeString('en-US',{hour:'2-digit',minute:'2-digit',second:'2-digit',timeZone:'America/New_York'}) : '?';
    const pulseDot = '<span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:#22c55e;animation:pulse 2s infinite;margin-right:2px"></span>';
    ind.innerHTML = `${pulseDot}<span style="color:#22c55e;font-weight:600">\u26a1 LIVE</span>`
      + `<span style="color:#9ca3af">Prices via <strong style="color:#60a5fa">${s.api}</strong></span>`
      + `<span style="color:#9ca3af">${s.updated}/${s.total} picks</span>`
      + `<span style="color:#666">Updated ${ts} EST</span>`
      + `<span style="color:#666;font-size:10px" id="price-refresh-countdown">Next: 30s</span>`
      + (s.errors.length ? `<span style="color:#f59e0b;font-size:10px">${s.errors.join(', ')}</span>` : '');
  }
  if (!document.getElementById('live-pulse-css')) {
    const style = document.createElement('style');
    style.id = 'live-pulse-css';
    style.textContent = '@keyframes pulse{0%,100%{opacity:1}50%{opacity:.3}}';
    document.head.appendChild(style);
  }
}

// ?? Toast Notification System ??
function showToast(msg, duration) {
  duration = duration || 3000;
  const container = document.getElementById('toast-container');
  if (!container) return;
  const toast = document.createElement('div');
  toast.className = 'toast';
  toast.textContent = msg;
  container.appendChild(toast);
  setTimeout(() => {
    toast.classList.add('toast-out');
    setTimeout(() => { toast.remove(); }, 300);
  }, duration);
}
// Intercept meta-refresh to show toast before page reloads
(function() {
  const metaRefresh = document.querySelector('meta[http-equiv="refresh"]');
  if (metaRefresh) {
    const secs = parseInt(metaRefresh.content, 10) || 300;
    metaRefresh.remove();
    setTimeout(() => {
      showToast('Refreshing data...', 2500);
      setTimeout(() => { location.reload(); }, 2500);
    }, secs * 1000);
  }
})();

// Auto-refresh every 2 minutes (was 30s � 540 picks was crushing mobile)
let _priceRefreshCountdown = 120;
setInterval(() => {
  _priceRefreshCountdown--;
  const el = document.getElementById('price-refresh-countdown');
  if (el) el.textContent = `Next: ${Math.max(0,_priceRefreshCountdown)}s`;
  if (_priceRefreshCountdown <= 0) {
    _priceRefreshCountdown = 120;
    showToast('Updating prices...', 2000);
    fetchLivePrices(true);
  }
}, 1000);

// ?? Performance Alerts ??
function renderPerfAlerts() {
  const alerts = D.performance_alerts || [];
  const el = document.getElementById('perf-alerts-container');
  if (!el) return;
  if (!alerts.length) { el.innerHTML = ''; return; }
  const icons = { CRITICAL: '\u26a0\ufe0f', HIGH: '\u26a0', MEDIUM: '\u25b2', LOW: '\u2139\ufe0f' };
  el.innerHTML = alerts.map(a =>
    `<div class="perf-alert sev-${a.severity}">` +
    `<span class="pa-sev">${icons[a.severity]||''} ${a.severity}</span>` +
    `<span class="pa-msg">${a.message}</span>` +
    `<span class="pa-action">${a.action}</span></div>`
  ).join('');
  // Badge on Overview tab
  const crit = alerts.filter(a => a.severity === 'CRITICAL' || a.severity === 'HIGH').length;
  if (crit > 0) {
    document.querySelectorAll('.tab-btn').forEach(btn => {
      if (btn.textContent.includes('Overview') && !btn.querySelector('.alert-count-badge')) {
        btn.insertAdjacentHTML('beforeend', `<span class="alert-count-badge">${crit}</span>`);
      }
    });
  }
  // Show toggle if more than 3 alerts
  const toggle = document.getElementById('perf-alerts-toggle');
  if (toggle && alerts.length > 3) {
    toggle.style.display = 'block';
    toggle.textContent = `Show all ${alerts.length} alerts \u25BC`;
  }
}
function togglePerfAlerts() {
  const container = document.getElementById('perf-alerts-container');
  const toggle = document.getElementById('perf-alerts-toggle');
  if (!container || !toggle) return;
  const expanded = container.classList.toggle('expanded');
  const count = (D.performance_alerts || []).length;
  toggle.textContent = expanded ? 'Collapse alerts \u25B2' : `Show all ${count} alerts \u25BC`;
}

// ?? Helpers ??
const fmt = (n, d=1) => n != null ? Number(n).toFixed(d) : '-';
const fmtPct = (n) => n != null ? (n >= 0 ? '+' : '') + Number(n).toFixed(2) + '%' : '-';
const pnlClass = (n) => n > 0 ? 'pnl-pos' : n < 0 ? 'pnl-neg' : 'pnl-zero';
const acBadge = (ac) => {
  const a = (ac || '').toUpperCase();
  if (a === 'SPORTS' || a === 'SPORT' || a === 'BETTING') return '';
  return `<span class="badge badge-${(ac||'').toLowerCase()}">${ac||'?'}</span>`;
};
const dirBadge = (d) => `<span class="badge badge-${(d||'').toLowerCase()}">${d||'?'}</span>`;
const statusBadge = (s) => `<span class="badge badge-${s}">${s}</span>`;

function el(id) { return document.getElementById(id); }

function recomputePickAgeHours(pick, nowMs) {
  if (pick && pick.timestamp) {
    try {
      let ts = String(pick.timestamp).trim();
      if (!/[Z+-]\d{2}:?\d{2}$/.test(ts) && !ts.endsWith('Z')) ts += 'Z';
      const ms = Date.parse(ts);
      if (!isNaN(ms)) pick.age_hours = Math.max(0, (nowMs - ms) / 3600000);
    } catch (e) {}
  }
  return pick;
}

function isNonCryptoAssetClass(assetClass) {
  const ac = String(assetClass || '').toUpperCase();
  return ac === 'FOREX' || ac === 'EQUITY' || ac === 'COMMODITY' || ac === 'FUTURES' || ac === 'BOND' || ac === 'ETF';
}

function isResolvedPick(pick) {
  const rl = String((pick || {})._resolved_live || '').toUpperCase();
  const st = String((pick || {}).status || '').toUpperCase();
  const oc = String((pick || {}).outcome || '').toUpperCase();
  return rl === 'TP_HIT' || rl === 'SL_HIT' || st === 'TP_HIT' || st === 'SL_HIT' || oc === 'TP_HIT' || oc === 'SL_HIT';
}

function isTpHitPick(pick) {
  const rl = String((pick || {})._resolved_live || '').toUpperCase();
  const st = String((pick || {}).status || '').toUpperCase();
  const oc = String((pick || {}).outcome || '').toUpperCase();
  return rl === 'TP_HIT' || st === 'TP_HIT' || oc === 'TP_HIT';
}

function getBaseVisibleActivePicks(opts) {
  const options = opts || {};
  const showAll = options.showAll === true || window._showAllPicks === true;
  const nowMs = Date.now();
  // When showAll is ON, use picks.active_raw (pre-gate pool ~170 picks) if available,
  // otherwise fall back to picks.active (~35 filtered picks).
  const _source = showAll
    ? ((D.picks?.active_raw && D.picks.active_raw.length) ? D.picks.active_raw : D.picks?.active)
    : D.picks?.active;
  let picks = (_source || []).map(p => recomputePickAgeHours(p, nowMs));

  // Entry-price sanity check always applied (corrupt data is useless either way)
  picks = picks.filter(p => {
    const entry = parseFloat(p.entry_price) || 0;
    return entry > 0 && entry <= 1000000;
  });

  if (!showAll) {
    picks = picks.filter(p => !isBlockedSystem(p.source_system));

    // Hedge-fund quality gate: reject BANNED/UNTRUSTED trust tiers (copilot-quant-audit)
    picks = picks.filter(p => p.trust_tier !== 'BANNED' && p.trust_tier !== 'UNTRUSTED');

    picks = picks.filter(p => {
      const age = p.age_hours ?? 999;
      const pnl = p.pnl_pct ?? 0;
      const maxAge = isNonCryptoAssetClass(p.asset_class) ? 336 : 72;
      return !(age > maxAge && Math.abs(pnl) < 1);
    });

    picks = picks.filter(p => {
      if ((p.source_system || '').toLowerCase() === 'rapid_fire' && (p.score || 0) < 10) return false;
      return true;
    });
  }

  // When showAll is ON, bypass resolved-pick filter too so user sees the LITERAL
  // active_raw pool count (e.g. 154). Otherwise client strips TP_HIT/SL_HIT picks.
  if (!options.includeResolved && !showAll) {
    picks = picks.filter(p => {
      if (!isResolvedPick(p)) return true;
      if (options.showTpHits && isTpHitPick(p)) return true;
      return false;
    });
  }

  return picks;
}

function getBaseVisibleClosedPicks() {
  return (D.picks?.recent_closed || []).filter(p => !isBlockedSystem(p.source_system));
}

function renderAuditIntegrityWarning(opts) {
  const box = el('audit-integrity-warning');
  if (!box) return;
  if (!opts || !opts.show) {
    box.innerHTML = '';
    box.style.display = 'none';
    return;
  }
  const severity = opts.severity === 'critical' ? 'critical' : 'warning';
  const border = severity === 'critical' ? 'rgba(239,68,68,0.45)' : 'rgba(245,158,11,0.45)';
  const bg = severity === 'critical' ? 'rgba(127,29,29,0.28)' : 'rgba(120,53,15,0.28)';
  const color = severity === 'critical' ? '#fca5a5' : '#fbbf24';
  const sourceMeta = getAuditDataSourceMeta();
  box.style.display = 'block';
  box.innerHTML = `
    <div style="margin:10px 0 14px;padding:12px 14px;background:${bg};border:1px solid ${border};border-radius:10px;line-height:1.45">
      <div style="font-size:12px;font-weight:700;color:${color};margin-bottom:4px">${opts.title || 'Audit integrity warning'}</div>
      <div style="font-size:12px;color:#e5e7eb">${opts.detail || ''}</div>
      <div style="margin-top:6px;font-size:11px;color:#cbd5e1">
        Runtime source:
        <span style="color:${sourceMeta.color};font-weight:700">${sourceMeta.label}</span>
        ${_auditDataSourceNote ? ' — ' + _auditDataSourceNote : ''}
      </div>
    </div>
  `;
}

const FLAT_PNL_THRESHOLD = 0.01;

function getResolvedTradePnl(pick) {
  const raw = pick && pick.net_pnl_pct != null ? pick.net_pnl_pct : (pick ? pick.pnl_pct : 0);
  const pnl = Number(raw);
  return Number.isFinite(pnl) ? pnl : 0;
}

function computeOutcomeStats(trades, opts) {
  const options = opts || {};
  const threshold = options.flatThreshold ?? FLAT_PNL_THRESHOLD;
  const capPnl = typeof options.capPnl === 'function' ? options.capPnl : (v => v);
  const getPnl = typeof options.getPnl === 'function' ? options.getPnl : getResolvedTradePnl;
  let wins = 0, losses = 0, flat = 0;
  let totalPnl = 0, winPnl = 0, lossPnlAbs = 0;

  (trades || []).forEach(p => {
    const pnl = getPnl(p);
    const capped = capPnl(pnl);
    totalPnl += capped;
    if (pnl > threshold) {
      wins++;
      winPnl += capped;
    } else if (pnl < -threshold) {
      losses++;
      lossPnlAbs += Math.abs(capped);
    } else {
      flat++;
    }
  });

  const resolved = wins + losses + flat;
  const totalClosed = wins + losses + flat;
  return {
    wins,
    losses,
    flat,
    resolved,
    totalClosed,
    winRate: resolved > 0 ? (wins / resolved * 100) : null,
    totalPnl,
    winPnl,
    lossPnl: lossPnlAbs,
    avgWin: wins > 0 ? winPnl / wins : 0,
    avgLoss: losses > 0 ? lossPnlAbs / losses : 0,
    expectancy: totalClosed > 0 ? totalPnl / totalClosed : 0,
  };
}

// FIX 2026-04-05: stub definitions for trustBookNarrowed + syncTrustBookUi.
// These were called in resetPickFilters + trust-book toggle IIFE but never defined,
// crashing init() at line 3027 with ReferenceError. Defaults reflect intent:
// "narrowed" = hfTrustBook on OR proven-only filter on (either is a narrowing).
// sync updates the btn-trust-book-toggle button visual state if it exists.
if (typeof trustBookNarrowed !== 'function') {
  window.trustBookNarrowed = function() {
    return !!(window._hfTrustBook || window._provenOnlyFilter);
  };
}
if (typeof syncTrustBookUi !== 'function') {
  window.syncTrustBookUi = function() {
    var btn = (typeof el === 'function') ? el('btn-trust-book-toggle') : null;
    if (!btn) return;
    var narrowed = (typeof trustBookNarrowed === 'function') ? trustBookNarrowed() : !!window._hfTrustBook;
    btn.setAttribute('data-narrowed', narrowed ? '1' : '0');
    btn.style.opacity = narrowed ? '1' : '0.6';
  };
}

function resetPickFilters() {
  // HF-book default: OFF. User wants to see all picks by default, not pre-filtered
  // to PROVEN+DEVELOPING trust tiers. Toggle via HF Book button or Show All Picks.
  window._hfTrustBook = false;
  window._provenOnlyFilter = false;
  window._scoreGateFilter = false;
  window._verifiedAlphaFilter = false;
  window._convictionOnlyFilter = false;
  window._xiaomiMimoEntryFilter = false;
  window._showTpHitPicks = false;
  window._showAllPicks = false;
  window._tradeWorthyFilter = false;
  window._leverageWorthyFilter = false;
  _smartPickState.active = false;
  _smartPickState.keySet = null;
  _smartPickState.liveRows = [];
  _smartPickState.rowMap = null;
  _smartPickState.raw = null;

  const scoreTier = el('f-score-tier');
  if (scoreTier) scoreTier.value = '';
  const leverageLabel = el('score-tier-leverage-label');
  if (leverageLabel) {
    leverageLabel.innerHTML = 'All scores - no filter';
    leverageLabel.style.background = 'rgba(167,139,250,0.15)';
    leverageLabel.style.color = '#a78bfa';
    leverageLabel.style.borderColor = 'rgba(167,139,250,0.3)';
  }

  ['f-asset','f-system','f-status','f-dir','f-pnl','f-conf','f-age','f-tp-rem','f-sort','f-conflicts','f-timeframe'].forEach(id => {
    if (el(id)) el(id).value = '';
  });
  if (el('f-search')) el('f-search').value = '';
  sortCol = null;
  sortAsc = true;
  syncTrustBookUi();
}

function applyDrillFilter(filterKey, filterVal, tab) {
  resetPickFilters();
  if (el(filterKey)) el(filterKey).value = filterVal || '';
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
  const tabBtn = document.querySelector('[data-tab="' + tab + '"]');
  if (tabBtn) tabBtn.classList.add('active');
  const tabPane = el('tab-' + tab);
  if (tabPane) tabPane.classList.add('active');
  renderSummary();
  renderPicks();
}

// Equal-notional geometric compound of capped PnL% (chronological; same cap as headline sum).
function compoundEwCappedPct(picks, capAbs) {
  const cap = capAbs == null ? 500 : capAbs;
  if (!picks || !picks.length) return null;
  const ord = picks.slice().sort((a, b) => (String(a.timestamp || '').localeCompare(String(b.timestamp || ''))) || (String(a.symbol || '').localeCompare(String(b.symbol || ''))));
  let prod = 1;
  for (let i = 0; i < ord.length; i++) {
    const r = Math.max(-cap, Math.min(cap, Number(ord[i].pnl_pct) || 0)) / 100;
    prod *= 1 + r;
  }
  return Math.round((prod - 1) * 10000) / 100;
}

// ?? Summary cards (filter-aware) ??
function renderSummary() {
  const s = D.summary || {};
  const cm = s.clean_metrics || {};
  const purgedPnl = cm.purged_pnl_raw;
  const purgeSummary = cm.purge_summary || '';
  const purgedCount = cm.purged_count || 0;
  const f = typeof getFilters === 'function' ? getFilters() : {};
  const scoreTierVal = (el('f-score-tier') || {}).value || '';
  const hasFilters = f.asset || f.system || f.status || f.dir || f.search || f.pnl || f.conf || f.age || f.tpRem || f.conflicts || window._scoreGateFilter || window._verifiedAlphaFilter || window._convictionOnlyFilter || window._xiaomiMimoEntryFilter || scoreTierVal;
  const showFilterIndicator = hasFilters || !trustBookNarrowed();

  // When filters active, recompute stats from filtered picks
  // When _showAllPicks is ON, also include resolved picks so summary stats match table's raw-pool view
  const baseVisibleActivePicks = getBaseVisibleActivePicks({ showTpHits: window._showTpHitPicks === true, includeResolved: window._showAllPicks === true });
  let activePicks = baseVisibleActivePicks.slice();
  let closedPicks = getBaseVisibleClosedPicks();
  const loadedActiveUniverse = ((D.picks || {}).active || []).length;

  if (hasFilters) {
    activePicks = activePicks.filter(p => matchFilter(p, f));
    closedPicks = closedPicks.filter(p => matchFilter(p, f));
  }
  // Hedge-fund book / proven preset: PROVEN + DEVELOPING only (same as renderPicks)
  // BYPASS when _showAllPicks is ON so summary stats match the table's raw-pool view.
  if (!window._showAllPicks && trustBookNarrowed()) {
    activePicks = activePicks.filter(p => {
      const t = getTrustTier(p);
      return t.tier === 'PROVEN' || t.tier === 'DEVELOPING';
    });
    closedPicks = closedPicks.filter(p => {
      const t = getTrustTier(p);
      return t.tier === 'PROVEN' || t.tier === 'DEVELOPING';
    });
  }
  // Apply score gate filter to summary stats (same as renderPicks)
  if (window._scoreGateFilter) {
    activePicks = activePicks.filter(p => (p.score || 0) >= 24);
    closedPicks = closedPicks.filter(p => (p.score || 0) >= 24);
  }
  // Apply score tier dropdown filter to summary stats
  const summaryScoreTier = (el('f-score-tier') || {}).value || '';
  if (summaryScoreTier === 'noise') { activePicks = activePicks.filter(p => (p.score || 0) < 30); closedPicks = closedPicks.filter(p => (p.score || 0) < 30); }
  else if (summaryScoreTier === 'paper') { activePicks = activePicks.filter(p => { const s=p.score||0; return s>=30&&s<50; }); closedPicks = closedPicks.filter(p => { const s=p.score||0; return s>=30&&s<50; }); }
  else if (summaryScoreTier === 'trade') { activePicks = activePicks.filter(p => (p.score || 0) >= 50); closedPicks = closedPicks.filter(p => (p.score || 0) >= 50); }
  else if (summaryScoreTier === 'conviction') { activePicks = activePicks.filter(p => (p.score || 0) >= 70); closedPicks = closedPicks.filter(p => (p.score || 0) >= 70); }
  if (window._verifiedAlphaFilter) {
    activePicks = activePicks.filter(isVerifiedAlphaPick);
    closedPicks = closedPicks.filter(isVerifiedAlphaPick);
  }
  if (window._convictionOnlyFilter) {
    var _hcFn = window._hcEdgeStrict ? filterHcStrict : filterHighConvictionOrdered;
    activePicks = _hcFn(activePicks);
    closedPicks = _hcFn(closedPicks);
  }
  if (window._xiaomiMimoEntryFilter) {
    activePicks = activePicks.filter(passesXiaomiMimoEntryPick);
    closedPicks = closedPicks.filter(passesXiaomiMimoEntryPick);
  }

  let smartRows = (D.picks?.smart_picks || []).slice();
  if (hasFilters) smartRows = smartRows.filter(p => matchFilter(p, f));
  if (!window._showAllPicks && trustBookNarrowed()) {
    smartRows = smartRows.filter(p => {
      const t = getTrustTier(p);
      return t.tier === 'PROVEN' || t.tier === 'DEVELOPING';
    });
  }
  if (window._scoreGateFilter) smartRows = smartRows.filter(p => (p.score || 0) >= 24);
  if (summaryScoreTier === 'noise') smartRows = smartRows.filter(p => (p.score || 0) < 30);
  else if (summaryScoreTier === 'paper') smartRows = smartRows.filter(p => { const s = p.score || 0; return s >= 30 && s < 50; });
  else if (summaryScoreTier === 'trade') smartRows = smartRows.filter(p => (p.score || 0) >= 50);
  else if (summaryScoreTier === 'conviction') smartRows = smartRows.filter(p => (p.score || 0) >= 70);
  if (window._verifiedAlphaFilter) smartRows = smartRows.filter(isVerifiedAlphaPick);
  if (window._convictionOnlyFilter) smartRows = (window._hcEdgeStrict ? filterHcStrict : filterHighConvictionOrdered)(smartRows);
  if (window._xiaomiMimoEntryFilter) smartRows = smartRows.filter(passesXiaomiMimoEntryPick);

  // Compute filtered stats using the same win/loss/flat treatment as the backend.
  const totalActive = activePicks.length;
  const totalClosed = closedPicks.length;
  const statsFiltered = hasFilters || !trustBookNarrowed();
  // Apply 500% per-trade cap to match backend summary methodology (line 4173 of dashboard_generator.py)
  const _capPnl = v => Math.max(-500, Math.min(500, v || 0));
  const outcomeStats = computeOutcomeStats(closedPicks, { capPnl: _capPnl, getPnl: p => Number(p?.pnl_pct || 0) });
  const wins = outcomeStats.wins;
  const losses = outcomeStats.losses;
  const flat = outcomeStats.flat;
  const resolved = outcomeStats.resolved;
  const winRate = resolved > 0 ? outcomeStats.winRate : (statsFiltered ? 0 : s.overall_win_rate);
  const totalPnl = closedPicks.length > 0 ? outcomeStats.totalPnl : (statsFiltered ? 0 : s.total_pnl_pct);
  const winPnl = outcomeStats.winPnl;
  const lossPnl = outcomeStats.lossPnl;
  const profitFactor = lossPnl > 0 ? winPnl / lossPnl : (winPnl > 0 ? Infinity : 0);
  const avgWin = outcomeStats.avgWin;
  const avgLoss = outcomeStats.avgLoss;
  const expectancy = closedPicks.length > 0 ? outcomeStats.expectancy : 0;
  const uniqueSystems = new Set(activePicks.map(p => p.source_system)).size;

  // Proven vs probation breakdown for active picks
  // Use trust_tier if already set, otherwise classify by system win rate
  const provenPicksList = activePicks.filter(p => {
    if (p.trust_tier) return p.trust_tier === 'PROVEN';
    const sys = (D.systems || []).find(s => s.name === p.source_system);
    return sys && (sys.total_trades || 0) >= 30 && (sys.win_rate || 0) >= 45;
  });
  const provenPicks = provenPicksList.length;
  const probationPicks = totalActive - provenPicks;

  // Build proven breakdown by system for tooltip
  const provenBySystem = {};
  provenPicksList.forEach(p => {
    const sys = p.source_system || 'unknown';
    if (!provenBySystem[sys]) provenBySystem[sys] = { count: 0, symbols: [] };
    provenBySystem[sys].count++;
    if (provenBySystem[sys].symbols.length < 5) provenBySystem[sys].symbols.push(p.symbol);
  });
  const provenBreakdownHtml = Object.entries(provenBySystem)
    .sort((a,b) => b[1].count - a[1].count)
    .map(([sys, info]) => {
      const displaySys = sys.replace(/_/g, ' ');
      const sysData = (D.systems||[]).find(s => s.name === sys);
      const wrInfo = sysData ? ` (${fmt(sysData.win_rate)}% WR)` : '';
      return `${displaySys}${wrInfo}: ${info.count} picks - ${info.symbols.join(', ')}${info.count > 5 ? '-' : ''}`;
    }).join('\n');

  // Use filtered stats when filters or non-default trust book, otherwise use pre-computed summary
  const displayWinRate = statsFiltered ? winRate : (s.overall_win_rate || 0);
  // Institutional PnL: prefer purged (excl. TRXUSDT/KATUSDT/Mercury2) as headline when full book
  const rawTotalPnl = s.total_pnl_pct || 0;
  const usingInstitutionalPnl = !statsFiltered && purgedPnl != null;
  const displayPnl = statsFiltered ? totalPnl : (usingInstitutionalPnl ? purgedPnl : rawTotalPnl);
  const displayPF = statsFiltered ? profitFactor : (s.profit_factor || 0);
  const displayExpectancy = statsFiltered ? expectancy : (s.expectancy || 0);
  const displayAvgWin = statsFiltered ? avgWin : (s.avg_win || 0);
  const displayAvgLoss = statsFiltered ? avgLoss : (s.avg_loss || 0);
  const displayWins = statsFiltered ? wins : (s.wins || 0);
  const displayLosses = statsFiltered ? losses : (s.losses || 0);
  const displayFlat = statsFiltered ? flat : (s.flat_count ?? s.zero_pnl_count ?? 0);
  const displaySystems = statsFiltered ? uniqueSystems : (s.total_systems || 0);
  const verifiedAlpha = (!statsFiltered ? getVerifiedAlphaSummary() : null) || computeVerifiedAlphaSubset(activePicks, smartRows, closedPicks);
  const verifiedMixText = Object.entries((verifiedAlpha || {}).source_mix || {}).slice(0, 4)
    .map(([source, count]) => `${source.replace(/_/g, ' ')} ${count}`)
    .join(' | ') || 'No verified-alpha rows in the current active set.';
  const verifiedAuditedWr = verifiedAlpha?.audited?.weighted_wr_pct;
  const verifiedRealizedWr = verifiedAlpha?.realized?.win_rate;
  const verifiedStatusNote = verifiedAlpha?.status_note || 'Verified-alpha portfolio metrics unavailable.';

  // Recompute clean metrics from filtered data when filters or trust book narrowed
  let cappedPnl, medianPnl, outlierCount, topSymbol, topSymbolPct, concWarning, sharpePerTrade, winLossRatio;
  if (statsFiltered && closedPicks.length > 0) {
    // Capped PnL (10% per-trade cap)
    const _capPnl10 = v => Math.max(-10, Math.min(10, v || 0));
    const cappedPnls = closedPicks.map(p => _capPnl10(p.pnl_pct));
    cappedPnl = cappedPnls.reduce((a, b) => a + b, 0);
    outlierCount = closedPicks.filter(p => Math.abs(p.pnl_pct || 0) > 10).length;
    // Median trade PnL
    const sortedPnls = closedPicks.map(p => p.pnl_pct || 0).sort((a, b) => a - b);
    medianPnl = sortedPnls.length > 0 ? (sortedPnls.length % 2 === 1 ? sortedPnls[Math.floor(sortedPnls.length / 2)] : (sortedPnls[sortedPnls.length / 2 - 1] + sortedPnls[sortedPnls.length / 2]) / 2) : null;
    // Win/Loss ratio
    winLossRatio = avgLoss > 0 ? avgWin / avgLoss : (avgWin > 0 ? Infinity : 0);
    // Sharpe per trade (on capped returns)
    const cappedMean = cappedPnls.length > 0 ? cappedPnls.reduce((a, b) => a + b, 0) / cappedPnls.length : 0;
    const cappedStd = cappedPnls.length > 1 ? Math.sqrt(cappedPnls.reduce((s, v) => s + (v - cappedMean) ** 2, 0) / (cappedPnls.length - 1)) : 0;
    sharpePerTrade = cappedStd > 0 ? cappedMean / cappedStd : null;
    // Top symbol concentration
    const symPnls = {};
    closedPicks.forEach(p => { const sym = p.symbol || '?'; symPnls[sym] = (symPnls[sym] || 0) + _capPnl(p.pnl_pct); });
    const totalAbsPnl = Math.abs(totalPnl) || 1;
    const symEntries = Object.entries(symPnls).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
    topSymbol = symEntries.length > 0 ? symEntries[0][0] : null;
    topSymbolPct = topSymbol ? Math.abs(symPnls[topSymbol] / totalAbsPnl * 100) : 0;
    concWarning = topSymbolPct > 25 ? `Top symbol ${topSymbol} contributes ${topSymbolPct.toFixed(0)}% of total PnL (filtered).` : null;
  } else {
    cappedPnl = cm.total_pnl_capped;
    medianPnl = cm.median_trade_pnl;
    outlierCount = cm.outlier_count || 0;
    topSymbol = cm.top_symbol;
    topSymbolPct = cm.top_symbol_pnl_pct || 0;
    concWarning = cm.concentration_warning;
    sharpePerTrade = cm.sharpe_per_trade;
    winLossRatio = cm.win_loss_ratio;
  }

  const serverCompoundEw = typeof s.total_pnl_pct_compounded_ew === 'number' ? s.total_pnl_pct_compounded_ew : null;
  const displayCompoundEw = statsFiltered ? (closedPicks.length ? compoundEwCappedPct(closedPicks, 500) : null) : serverCompoundEw;
  const totalPnlSubParts = [];
  if (usingInstitutionalPnl) {
    totalPnlSubParts.push(`<span style="color:var(--text-dim);font-size:10px">Raw incl. toxic: <span style="color:var(--red);font-weight:600">${fmtPct(rawTotalPnl)}</span></span>`);
  } else if (cappedPnl != null) {
    totalPnlSubParts.push(`<span style="color:var(--text-dim);font-size:10px">excl. outliers: <span style="color:${cappedPnl >= 0 ? 'var(--green)' : 'var(--red)'};font-weight:600">${fmtPct(cappedPnl)}</span> (${outlierCount} capped)</span>`);
  }
  if (usingInstitutionalPnl && typeof cm.purged_pnl_compounded_ew === 'number') {
    const _pew = cm.purged_pnl_compounded_ew;
    totalPnlSubParts.push(`<span style="font-size:10px;color:var(--text-dim)">Purged EW compound (raw, chrono): <span style="color:${_pew >= 0 ? 'var(--green)' : 'var(--red)'};font-weight:600">${fmtPct(_pew)}</span></span>`);
  } else if (displayCompoundEw != null && !usingInstitutionalPnl) {
    totalPnlSubParts.push(`<span style="font-size:10px;color:var(--text-dim)">EW compound (\u00b1500 cap, chrono): <span style="color:${displayCompoundEw >= 0 ? 'var(--green)' : 'var(--red)'};font-weight:600">${fmtPct(displayCompoundEw)}</span></span>`);
  }
  const totalPnlSubHtml = totalPnlSubParts.join('<br>');

  const cardTips = {
    active: `Total active (open) picks across ${statsFiltered ? 'filtered' : 'all'} systems. ${provenPicks} from proven systems (30+ trades, 45%+ WR) and ${probationPicks} from probation/sandbox systems. Stale picks (>48h with <1% PnL) and broken entries (>$1M) are auto-hidden.\n\n????? PROVEN BREAKDOWN ?????\n${provenBreakdownHtml}`,
    closed: `Recently closed trades ${statsFiltered ? 'matching current filters / trust book' : '(up to 2,000 most recent)'}. Used to calculate Win Rate, PnL, and Profit Factor.`,
    winRate: `Percentage of resolved trades that were profitable. Calculated as wins / (wins + losses + flat) from ${statsFiltered ? totalClosed + ' filtered' : 'all'} closed trades. Above 50% = edge exists.`,
    totalPnl: `Cumulative PnL% across all ${statsFiltered ? totalClosed + ' filtered' : ''} closed trades. Headline: 500%-capped sum (full book) or raw purged sum (institutional). EW compound sub-line matches that population (purged raw chrono vs full book capped chrono).${cappedPnl != null ? '\n\nExcl. Outliers (capped +/-10%): ' + fmtPct(cappedPnl) + '\n' + outlierCount + ' trades had |PnL| > 10% and were capped.' : ''}${concWarning ? '\n\n' + concWarning : ''}`,
    profitFactor: `Total winning PnL / Total losing PnL. PF > 1.0 = making more than losing. PF > 2.0 = strong edge. ${statsFiltered ? 'Computed from filtered data.' : ''}`,
    expectancy: `Average PnL per trade. Positive = each trade makes money on average. Calculated as Total PnL / Number of closed trades.`,
    avgWinLoss: `Average winning trade size vs average losing trade size. Ideally wins should be larger than losses (favorable R:R).`,
    wl: `Resolved trade mix. ${displayWins}W at avg +${fmt(displayAvgWin,2)}% vs ${displayLosses}L at avg -${fmt(displayAvgLoss,2)}% with ${displayFlat} flat outcomes in the denominator.`,
    systems: `Number of unique trading systems with active picks ${statsFiltered ? 'matching current filters / trust book' : ''}. Each system runs different algorithms/strategies.`,
    verifiedAlpha: `Verified prediction-market and auditable pro-trader rows currently visible in the dashboard. ${verifiedStatusNote}\n\nSource mix: ${verifiedMixText}`,
    verifiedAudited: `Audit-weighted upstream source WR across the current verified-alpha active rows. This is sample-shrunk toward 50% when the audit trail is shallow.\n\n${verifiedStatusNote}`,
    verifiedRealized: `Realized forward WR for the current verified-alpha cohort only, excluding the legacy all-systems book. Trades: ${(verifiedAlpha?.realized?.trades || 0)} | W/L/F: ${(verifiedAlpha?.realized?.wins || 0)}/${(verifiedAlpha?.realized?.losses || 0)}/${(verifiedAlpha?.realized?.flat || 0)}.`,
  };

  // Raw pool count (pre-gate) for transparency — user frustration 2026-04-05 re: tile showing
  // only gate-passed count (~33) vs actual candidate pool (~170). Tile now shows both when
  // picks.active_raw is present in payload.
  const _rawPoolCount = (D.picks?.active_raw && D.picks.active_raw.length) ? D.picks.active_raw.length : totalActive;
  const _hasRawPool = _rawPoolCount > totalActive;
  const _activePicksValue = _hasRawPool ? (totalActive + ' <span style="font-size:14px;color:var(--text-dim);font-weight:400">of ' + _rawPoolCount + '</span>') : totalActive;
  const _activePicksSub = _hasRawPool
    ? `<span style="color:var(--green);cursor:help" title="${provenBreakdownHtml.replace(/"/g,'&quot;')}">${provenPicks} proven</span> - <span style="color:var(--yellow)">${probationPicks} sandbox</span> <span style="color:var(--text-dim);font-size:10px">(${_rawPoolCount - totalActive} gated out)</span>`
    : `<span style="color:var(--green);cursor:help" title="${provenBreakdownHtml.replace(/"/g,'&quot;')}">${provenPicks} proven</span> - <span style="color:var(--yellow)">${probationPicks} sandbox</span>`;
  const cards = [
    { label: 'Active Picks', value: _activePicksValue, tip: cardTips.active + (_hasRawPool ? ('\n\nFull candidate pool: ' + _rawPoolCount + ' picks. ' + (_rawPoolCount - totalActive) + ' filtered out by backend quality gates (BANNED trust, blocked systems, staleness, GC=F band, etc). Click Show All Picks on Active tab to view full pool.') : ''),
      sub: _activePicksSub },
    { label: 'Closed Picks', value: statsFiltered ? totalClosed : (s.total_closed_picks || 0), tip: cardTips.closed },
    { label: 'Win Rate', value: fmt(Math.min(displayWinRate, 100)) + '%', cls: displayWinRate >= 50 ? 'positive' : 'negative', tip: cardTips.winRate + ' - Click for drill-down by system, month, and score tier.', clickable: true, clickFn: 'showWrDrillDown' },
    // Smart Picks WR - embedded from dashboard_payload.json so /audit stays on one runtime artifact
    (function() {
      var spSummary = getEmbeddedSmartSnapshotSummary();
      if (!spSummary) {
        return { label: '\u{1F9E0} Smart Snapshot', value: 'N/A', cls: '', tip: 'Smart Picks performance summary is not embedded in this dashboard payload yet.' };
      }
      var metricType = String(spSummary.metric_type || 'snapshot').toLowerCase();
      var isSnapshotMetric = metricType !== 'realized';
      var totalPicks = Number(spSummary.total_picks || 0);
      var wr = Number(spSummary.win_rate || 0);
      var resolvedBatches = Number(spSummary.resolved_batches || 0);
      var tiers = spSummary.tiers || {};
      var scalp = tiers.SCALP || {};
      var swing = tiers.SWING || {};
      var position = tiers.POSITION || {};
      var subParts = [];
      if ((scalp.total || 0) > 0) subParts.push('\u{1F525} Scalp: ' + Math.round(scalp.win_rate || 0) + '% (' + scalp.total + ')');
      if ((swing.total || 0) > 0) subParts.push('\u{26A1} Swing: ' + Math.round(swing.win_rate || 0) + '% (' + swing.total + ')');
      if ((position.total || 0) > 0) subParts.push('\u{1F3AF} Pos: ' + Math.round(position.win_rate || 0) + '% (' + position.total + ')');
      var last3 = spSummary.last_batches || [];
      var last3Parts = last3.map(function(b) {
        return 'Batch ' + (b.batch_id || '?') + ': ' + Math.round(b.win_rate || 0) + '% (' + (b.wins || 0) + '/' + (b.total || 0) + ')';
      });
      var trendTip = last3Parts.length > 0 ? '\n\nLast 3 batches:\n' + last3Parts.join('\n') : '';
      var cardLabel = isSnapshotMetric ? '\u{1F9E0} Smart Snapshot' : '\u{1F9E0} Smart WR';
      var cardTipPrefix = isSnapshotMetric
        ? 'SNAPSHOT metric - not execution-accurate. Based on price at batch resolution time, not actual fill prices.'
        : 'Execution-realized Smart Picks performance.';
      return {
        label: cardLabel,
        value: (function(){ var _af=(document.getElementById('f-asset')||{}).value||''; return (_af&&_af!=='CRYPTO')?'N/A':(totalPicks>0?fmt(wr)+'%':'N/A'); })(),
        cls: wr >= 50 ? 'positive' : wr > 0 ? 'negative' : '',
        tip: cardTipPrefix + ' Embedded from dashboard_payload.json so the page stays on one runtime artifact. Smart Picks performance summary across ' + resolvedBatches + ' batches, ' + totalPicks + ' picks.' + trendTip,
        sub: subParts.length > 0 ? '<span style="font-size:9px;color:var(--text-dim)">' + subParts.join(' | ') + '</span>' : '<span style="font-size:9px;color:var(--text-dim)">' + (isSnapshotMetric ? '24h snapshot tracker - batches resolve after 24h' : 'Realized trade tracker') + '</span>'
      };
    })(),
    {
      label: 'Verified Alpha',
      value: verifiedAlpha?.active_count || 0,
      cls: (verifiedAlpha?.active_count || 0) > 0 ? 'positive' : '',
      tip: cardTips.verifiedAlpha,
      sub: `<span style="font-size:9px;color:var(--text-dim)">${verifiedAlpha?.smart_count || 0} smart - ${fmt(verifiedAlpha?.active_share_pct || 0, 1)}% of active</span>`
    },
    {
      label: 'Audited Source WR',
      value: verifiedAuditedWr != null ? fmt(verifiedAuditedWr) + '%' : 'N/A',
      cls: verifiedAuditedWr != null ? (verifiedAuditedWr >= 55 ? 'positive' : verifiedAuditedWr >= 50 ? '' : 'negative') : '',
      tip: cardTips.verifiedAudited,
      sub: `<span style="font-size:9px;color:var(--text-dim)">${verifiedAlpha?.audited?.covered_active_picks || 0} covered - avg sample ${verifiedAlpha?.audited?.avg_sample_size != null ? fmt(verifiedAlpha.audited.avg_sample_size, 1) : 'N/A'}</span>`
    },
    {
      label: 'Verified Realized WR',
      value: verifiedRealizedWr != null ? fmt(verifiedRealizedWr) + '%' : 'N/A',
      cls: verifiedRealizedWr != null ? (verifiedRealizedWr >= 50 ? 'positive' : 'negative') : '',
      tip: cardTips.verifiedRealized,
      sub: `<span style="font-size:9px;color:var(--text-dim)">${verifiedAlpha?.realized?.trades || 0} trades - ${fmtPct(verifiedAlpha?.realized?.total_pnl_pct || 0)} total</span>`
    },
    { label: usingInstitutionalPnl ? 'Institutional PnL' : 'Total PnL', value: fmtPct(displayPnl), cls: displayPnl >= 0 ? 'positive' : 'negative', tip: (usingInstitutionalPnl ? `Institutional PnL: excludes known toxic/broken assets (TRXUSDT, KATUSDT, Mercury2 — ${purgedCount} purged picks).\n\nRaw total (incl. toxic): ${fmtPct(rawTotalPnl)}\nTop toxic: TRXUSDT alone = 93% of raw total.\n\n` : '') + cardTips.totalPnl + '\n\nClick for concentration & top trades drill-down.', clickable: true, clickFn: 'showPnlDrillDown',
      sub: totalPnlSubHtml },
    ...((!statsFiltered && s.closed_pnl_concentration) ? (function() {
      const conc = s.closed_pnl_concentration;
      const t1 = conc.top1_share_pct != null ? fmt(conc.top1_share_pct) + '%' : 'N/A';
      const topList = (conc.top_sources || []).map(function(r) { return (r.source_system || '?') + ': ' + fmt(r.share_pct) + '%'; }).join('\n');
      const tipConc = 'Share of capped winning closed PnL by source_system (pipeline concentration). High top-1 = single-feed risk.\n\ntop-3: ' + (conc.top3_share_pct != null ? fmt(conc.top3_share_pct) + '%' : 'N/A') + '\n\n' + topList;
      return [{
        label: 'Top-1 PnL share',
        value: t1,
        cls: (conc.top1_share_pct || 0) > 40 ? 'negative' : (conc.top1_share_pct || 0) > 28 ? '' : 'positive',
        tip: tipConc,
        sub: '<span style="font-size:9px;color:var(--text-dim)">' + String(conc.top1_source_system || '').replace(/</g, '') + '</span>'
      }];
    })() : []),
    { label: 'Median Trade', value: medianPnl != null ? fmtPct(medianPnl) : '\u2014', cls: medianPnl != null ? (medianPnl >= 0 ? 'positive' : 'negative') : '', tip: 'Median PnL per trade. Unlike average, the median is NOT affected by outliers. If median is negative but total PnL is positive, a few big winners are masking many small losses. This is the most honest single metric.' },
    { label: 'Profit Factor', value: displayPF === Infinity ? '\u221e' : displayPF != null ? fmt(displayPF, 2) : '\u2014', cls: displayPF >= 1.0 ? 'positive' : 'negative', tip: cardTips.profitFactor },
    { label: 'Expectancy', value: displayExpectancy != null ? (displayExpectancy >= 0 ? '+' : '') + fmt(displayExpectancy, 2) + '%' : '\u2014', cls: displayExpectancy >= 0 ? 'positive' : 'negative', tip: cardTips.expectancy },
    { label: 'Avg Win / Loss', value: `+${fmt(displayAvgWin, 2)}% / -${fmt(displayAvgLoss, 2)}%`, tip: cardTips.avgWinLoss,
      sub: winLossRatio != null ? `<span style="color:var(--text-dim);font-size:10px">W/L Ratio: <span style="color:${winLossRatio >= 1 ? 'var(--green)' : 'var(--red)'}; font-weight:600">${fmt(winLossRatio, 2)}</span></span>` : '' },
    { label: 'W / L / F', value: `${displayWins} / ${displayLosses} / ${displayFlat}`, tip: cardTips.wl },
    { label: 'Systems', value: displaySystems, tip: cardTips.systems },
  ];

  // ?? Concentration Warning Badge ??
  if (concWarning) {
    cards.push({
      label: 'Concentration Risk',
      value: topSymbol ? topSymbol + ' ' + fmt(topSymbolPct, 0) + '%' : 'OK',
      cls: topSymbolPct > 50 ? 'negative' : topSymbolPct > 25 ? '' : 'positive',
      tip: concWarning || 'No concentration issues detected. Top symbol contributes less than 25% of total PnL.',
      sub: topSymbolPct > 25 ? `<span style="color:var(--red);font-size:10px;font-weight:600">${topSymbolPct > 50 ? 'HIGH' : 'MODERATE'} - diversify</span>` : `<span style="color:var(--green);font-size:10px">healthy diversification</span>`
    });
  }

  // ?? Mercury Validation Metrics (filter-aware) ??
  const mDays = s.daily_pnl_days || 0;
  const _mercuryFiltered = statsFiltered && closedPicks.length > 0;

  let mDailyVol, mNetSharpe, mNetSharpeAnnual, mRolling30dDD, mSignalToTrade;
  let mSortino, mSortinoAnnual, mCalmar;
  if (_mercuryFiltered) {
    const _fPnls = closedPicks.map(p => _capPnl(p.pnl_pct));
    const _fMean = _fPnls.length > 0 ? _fPnls.reduce((a, b) => a + b, 0) / _fPnls.length : 0;
    const _fStd = _fPnls.length > 1 ? Math.sqrt(_fPnls.reduce((s, v) => s + (v - _fMean) ** 2, 0) / (_fPnls.length - 1)) : 0;
    mDailyVol = _fStd;
    const _fFee = 0.02;
    const _fNetMean = _fMean - _fFee;
    mNetSharpe = _fStd > 0 ? _fNetMean / _fStd : null;
    mNetSharpeAnnual = mNetSharpe != null ? mNetSharpe * Math.sqrt(252) : null;
    const _fDownPnls = _fPnls.filter(v => v < 0);
    const _fDownDev = _fDownPnls.length > 1 ? Math.sqrt(_fDownPnls.reduce((s, v) => s + v * v, 0) / _fDownPnls.length) : 0;
    mSortino = _fDownDev > 0 ? _fNetMean / _fDownDev : null;
    mSortinoAnnual = mSortino != null ? mSortino * Math.sqrt(252) : null;
    mRolling30dDD = null;
    mCalmar = null;
    const _fSystems = [...new Set(closedPicks.map(p => p.source_system))];
    const _fTotalSignals = _fSystems.reduce((sum, sys) => {
      const sysData = (D.systems || []).find(s => s.name === sys);
      return sum + (sysData ? (sysData.total_signals || sysData.total_trades || 0) : 0);
    }, 0);
    mSignalToTrade = _fTotalSignals > 0 ? (closedPicks.length / _fTotalSignals * 100) : null;
  } else {
    mDailyVol = s.daily_volatility_pct;
    mNetSharpe = s.net_sharpe;
    mNetSharpeAnnual = s.net_sharpe_annual;
    mRolling30dDD = s.rolling_30d_max_dd;
    mSignalToTrade = s.signal_to_trade_pct;
    mSortino = s.sortino_ratio;
    mSortinoAnnual = s.sortino_ratio_annual;
    mCalmar = s.calmar_ratio;
  }
  const mRegimeWR = s.regime_win_rates;
  const _mFilterNote = _mercuryFiltered ? ' (filtered)' : '';

  const mercuryCards = [];
  mercuryCards.push({
    label: 'Daily Vol' + (_mercuryFiltered ? ' *' : ''),
    value: mDailyVol != null ? fmt(mDailyVol, 2) + '%' : '\u2014',
    cls: mDailyVol != null && mDailyVol <= 1.5 ? 'positive' : 'negative',
    tip: (_mercuryFiltered ? '[Filtered: per-trade volatility proxy from ' + closedPicks.length + ' trades] ' : '') + 'Daily Vol = How bumpy your returns are. Target: <=1.5%. Computed from ' + (_mercuryFiltered ? closedPicks.length + ' filtered trades' : mDays + ' trading days') + '.'
  });
  mercuryCards.push({
    label: 'Net Sharpe' + (_mercuryFiltered ? ' *' : ''),
    value: mNetSharpe != null ? fmt(mNetSharpe, 4) + (mNetSharpeAnnual != null ? ' (' + fmt(mNetSharpeAnnual, 2) + ' ann.)' : '') : '\u2014',
    cls: mNetSharpe != null && mNetSharpe > 0 ? 'positive' : 'negative',
    tip: (_mercuryFiltered ? '[Filtered: computed from ' + closedPicks.length + ' trades] ' : '') + 'Net Sharpe = Profit per unit of risk, AFTER fees. Target: >1.0 annualized.'
  });
  mercuryCards.push({
    label: 'Rolling 30d DD',
    value: _mercuryFiltered ? 'N/A' + _mFilterNote : (mRolling30dDD != null ? fmt(mRolling30dDD, 2) + '%' : (mDays < 30 ? '<' + mDays + 'd data' : '\u2014')),
    cls: _mercuryFiltered ? '' : (mRolling30dDD != null && mRolling30dDD <= 5 ? 'positive' : 'negative'),
    tip: (_mercuryFiltered ? '[Requires daily time-series - unavailable when filtered] ' : '') + 'Rolling 30d DD = Worst losing streak in any 30-day window. Target: <5%.'
  });
  mercuryCards.push({
    label: 'Sig-to-Trade',
    value: mSignalToTrade != null ? fmt(mSignalToTrade, 1) + '%' : '\u2014',
    cls: '',
    tip: 'Sig-to-Trade = Percentage of signals that became completed trades.' + (_mercuryFiltered ? ' Computed from filtered systems.' : '')
  });
  if (mRegimeWR && Object.keys(mRegimeWR).length > 0 && !_mercuryFiltered) {
    const regimeParts = Object.entries(mRegimeWR).map(function(e) { return e[0] + ': ' + fmt(e[1].win_rate, 1) + '% (' + e[1].trades + ' trades)'; }).join(' | ');
    mercuryCards.push({
      label: 'Regime WR',
      value: Object.entries(mRegimeWR).map(function(e) { return fmt(e[1].win_rate,1) + '%'; }).join(' / '),
      cls: '',
      tip: 'Win rate by market regime. ' + regimeParts + '. Targets: lowADX >55%, highATR >50%, normal >50%.'
    });
  }

  // ?? Sortino Ratio card ??
  mercuryCards.push({
    label: 'Sortino' + (_mercuryFiltered ? ' *' : ''),
    value: mSortino != null ? fmt(mSortino, 4) + (mSortinoAnnual != null ? ' (' + fmt(mSortinoAnnual, 2) + ' ann.)' : '') : '\u2014',
    cls: mSortinoAnnual != null ? (mSortinoAnnual >= 1.5 ? 'positive' : (mSortinoAnnual >= 1.0 ? '' : 'negative')) : '',
    tip: (_mercuryFiltered ? '[Filtered: computed from ' + closedPicks.length + ' trades] ' : '') + 'Sortino = Like Sharpe but only penalizes downside volatility. >1.0 good, >1.5 excellent.'
  });

  // ?? Calmar Ratio card ??
  mercuryCards.push({
    label: 'Calmar',
    value: _mercuryFiltered ? 'N/A' + _mFilterNote : (mCalmar != null ? fmt(mCalmar, 2) : '\u2014'),
    cls: _mercuryFiltered ? '' : (mCalmar != null ? (mCalmar >= 3.0 ? 'positive' : (mCalmar >= 1.0 ? '' : 'negative')) : ''),
    tip: (_mercuryFiltered ? '[Requires daily time-series - unavailable when filtered] ' : '') + 'Calmar = Annual profit / worst drawdown. Target: 3.0+.'
  });

  // ?? Per-Trade Sharpe card ??
  if (sharpePerTrade != null) {
    mercuryCards.push({
      label: 'Sharpe (per-trade)',
      value: fmt(sharpePerTrade, 4),
      cls: sharpePerTrade > 0 ? 'positive' : 'negative',
      tip: 'Per-trade Sharpe Ratio computed on capped (+/-10%) returns.' + (_mercuryFiltered ? ' Computed from ' + closedPicks.length + ' filtered trades.' : ' Computed from ' + (cm.total_resolved || 0) + ' resolved trades.')
    });
  }

  // ?? Backtest-Forward Correlation card ??
  const mBtFwdCorr = _mercuryFiltered ? null : s.bt_fwd_correlation;
  const mBtFwdN = _mercuryFiltered ? 0 : (s.bt_fwd_correlation_n || 0);
  if (!_mercuryFiltered) {
    mercuryCards.push({
      label: 'BT/FWD Corr',
      value: mBtFwdCorr != null ? fmt(mBtFwdCorr, 3) + ' (n=' + mBtFwdN + ')' : (mBtFwdN < 3 ? '<3 strats' : '\u2014'),
      cls: mBtFwdCorr != null ? (mBtFwdCorr >= 0.5 ? 'positive' : 'negative') : 'negative',
      tip: 'BT/FWD Correlation = Do backtest results predict real performance? Across ' + mBtFwdN + ' strategies.'
    });
  }

  var mercuryHtml = '';
  if (mercuryCards.length > 0) {
    mercuryHtml = '<div style="width:100%;border-top:1px solid rgba(139,92,246,0.3);margin:8px 0;grid-column:1/-1;padding-top:4px"><span style="color:#a78bfa;font-size:11px;font-weight:600">MERCURY VALIDATION</span></div>';
    for (var mi = 0; mi < mercuryCards.length; mi++) {
      var mc = mercuryCards[mi];
      mercuryHtml += '<div class="stat-card" style="border:1px solid rgba(139,92,246,0.25);background:linear-gradient(135deg,rgba(139,92,246,0.08),rgba(59,130,246,0.05))">';
      mercuryHtml += '<div class="label" style="color:#a78bfa">' + mc.label + '</div>';
      mercuryHtml += '<div class="value ' + (mc.cls||'') + '">' + mc.value + '</div>';
      if (mc.tip) mercuryHtml += '<div class="card-tip">' + mc.tip + '</div>';
      mercuryHtml += '</div>';
    }
  }

  el('summary-cards').innerHTML = cards.map(c =>
    `<div class="stat-card" ${c.clickFn ? 'onclick="'+c.clickFn+'()" style="cursor:pointer;border:1px solid rgba(34,211,238,0.3);transition:all 0.2s" onmouseover="this.style.borderColor=\'var(--cyan)\';this.style.boxShadow=\'0 0 12px rgba(34,211,238,0.2)\'" onmouseout="this.style.borderColor=\'rgba(34,211,238,0.3)\';this.style.boxShadow=\'none\'"' : ''}>
      <div class="label">${c.label}${c.clickFn ? ' <span style="font-size:10px;opacity:0.6">(click)</span>' : ''}</div>
      <div class="value ${c.cls||''}">${c.value}</div>
      ${c.sub ? '<div class="sub-detail">' + c.sub + '</div>' : ''}
      ${c.tip ? '<div class="card-tip">' + c.tip + '</div>' : ''}
    </div>`
  ).join('') + mercuryHtml;
  const summaryUniverse = Number(s.total_active_picks || 0);
  const severeCollapse = !hasFilters && loadedActiveUniverse >= 40 && (baseVisibleActivePicks.length <= 15 || baseVisibleActivePicks.length < Math.ceil(loadedActiveUniverse * 0.25));
  const mismatchParts = [];
  if (loadedActiveUniverse > 0 && loadedActiveUniverse !== baseVisibleActivePicks.length) {
    mismatchParts.push(`${loadedActiveUniverse} active picks loaded, ${baseVisibleActivePicks.length} currently visible after dashboard visibility rules.`);
  }
  if (summaryUniverse > 0 && Math.abs(summaryUniverse - loadedActiveUniverse) > Math.max(5, Math.round(summaryUniverse * 0.05))) {
    mismatchParts.push(`Summary metadata says ${summaryUniverse}, but the loaded active feed has ${loadedActiveUniverse}.`);
  }
  renderAuditIntegrityWarning({
    show: severeCollapse,
    severity: baseVisibleActivePicks.length <= 10 ? 'critical' : 'warning',
    title: 'Active-picks count red flag',
    detail: severeCollapse
      ? mismatchParts.join(' ') + ' All-assets should not collapse this hard without an explicit filter; treat this as an audit integrity issue until the visibility rules and runtime data source are re-checked.'
      : ''
  });
  el('last-updated').textContent = D.generated_at ? new Date(D.generated_at).toLocaleString('en-US', { timeZone: 'America/New_York' }) + ' EST' : 'unknown';
  const tvEdge = D.summary && D.summary.tv_crypto_edge;
  const tvEl = el('tv-edge-meta');
  if (tvEl) {
    if (tvEdge && tvEdge.generated_at) {
      tvEl.textContent = ' | Yahoo ' + (tvEdge.period || '?') + '/' + (tvEdge.interval || '?') + ' rule edge: ' + (tvEdge.symbol_count || 0) + ' symbols (regen: ' + new Date(tvEdge.generated_at).toLocaleDateString('en-US', { timeZone: 'America/New_York' }) + ')';
      tvEl.style.display = '';
    } else {
      tvEl.textContent = '';
      tvEl.style.display = 'none';
    }
  }

  // Re-append live PnL cards if live prices have been fetched
  if (window._livePriceApi) _appendLivePnlCards(window._livePriceApi);

  // ?? Active filter indicator ??
  const indicator = el('filter-active-indicator');
  if (indicator) {
    if (showFilterIndicator) {
      const tags = [];
      if (!trustBookNarrowed()) tags.push('<span class="filter-tag" style="background:#0ea5e9;color:#04111f">All trust tiers</span>');
      if (window._provenOnlyFilter) tags.push('<span class="filter-tag" style="background:#22c55e;color:#000">Proven preset</span>');
      if (window._scoreGateFilter) tags.push('<span class="filter-tag" style="background:#a78bfa;color:#000">Score &ge; 24</span>');
      if (window._verifiedAlphaFilter) tags.push('<span class="filter-tag" style="background:#22d3ee;color:#04111f">Verified Alpha</span>');
      if (window._convictionOnlyFilter) tags.push('<span class="filter-tag" style="background:#a855f7;color:#fff">High conviction</span>');
      if (window._xiaomiMimoEntryFilter) tags.push('<span class="filter-tag" style="background:#334155;color:#e2e8f0">Mimo entry QC</span>');
      if (f.timeframe) tags.push('<span class="filter-tag">TF=' + f.timeframe + '</span>');
      if (f.asset) tags.push('<span class="filter-tag">' + f.asset + '</span>');
      if (f.system) tags.push('<span class="filter-tag">' + f.system.replace(/_/g,' ') + '</span>');
      if (f.dir) tags.push('<span class="filter-tag">' + f.dir + '</span>');
      if (f.status) tags.push('<span class="filter-tag">' + f.status + '</span>');
      if (f.pnl) tags.push('<span class="filter-tag">PnL: ' + f.pnl + '</span>');
      if (f.conf) tags.push('<span class="filter-tag">Conf &ge; ' + f.conf + '</span>');
      if (f.age) tags.push('<span class="filter-tag">Age &le; ' + f.age + 'h</span>');
      if (f.tpRem) tags.push('<span class="filter-tag">TP rem &le; ' + f.tpRem + '%</span>');
      if (f.search) tags.push('<span class="filter-tag">Search: ' + f.search + '</span>');
      if (f.conflicts && f.conflicts !== '') tags.push('<span class="filter-tag">' + f.conflicts + '</span>');
      if (scoreTierVal === 'trade') tags.push('<span class="filter-tag" style="background:#a78bfa;color:#000">Score \u2265 50</span>');
      else if (scoreTierVal === 'conviction') tags.push('<span class="filter-tag" style="background:#f59e0b;color:#000">Score \u2265 70</span>');
      else if (scoreTierVal === 'paper') tags.push('<span class="filter-tag" style="background:#6b7280;color:#fff">Score 30-49</span>');
      else if (scoreTierVal === 'noise') tags.push('<span class="filter-tag" style="background:#ef4444;color:#fff">Score &lt; 30</span>');
      indicator.innerHTML = '\u26a0\ufe0f <strong>Filtered view</strong> - metrics above reflect only: ' + tags.join(' ') + ' <span style="color:#6b7280;margin-left:6px">(showing ' + totalActive + ' of ' + (D.picks?.active||[]).length + ' total active picks)</span>';
      indicator.style.display = 'block';
    } else {
      indicator.style.display = 'none';
    }
  }
}

// ?? Non-Crypto Performance Panel ??
// 2026-04-11: kill-list-aware view. The server-computed non_crypto_performance
// aggregates ALL historical closed picks including damage from strategies
// that have since been banned (Value+Quality -243, Consecutive Beats -72,
// Earnings Drift -57, Dividend Aristocrats -49, ML Ranker -32). That's
// ~-453% of historical drain from strategies that are already blocked
// going forward. The default forward-looking view excludes them so users
// see the real ongoing risk, not yesterday's damage.
var _NC_EXCLUDE_KILLED = true;
var _NC_KILLED_STRATEGIES = new Set([
  'value + quality',
  'volume_spike_breakout',
  'consecutive beats',
  'earnings drift',
  'st_bb_squeeze_expansion',
  'ml ranker',
  'dividend aristocrats',
  'futures_mean_reversion',
  'claude_gainer_1h',
  'stochrsi_macd_combo',
  'quan_engine_position',
  'macd_crossover',
  'quan_engine_scalp',
  'enhanced_ml_a_xgboost',
]);
function _isKilledNcStrat(p) {
  var s = String(p.strategy || p.source || '').toLowerCase().trim();
  return _NC_KILLED_STRATEGIES.has(s);
}

// 2026-04-12: CORRUPTED OUTCOME ROWS — 3 fake WON rows from bulk-resolver
// double-stamp bug on 2026-04-10 22:42Z. See
// updates/2026-04-11-forex-data-integrity-spot-check.md
// All 3 rows have id=MISSING, confidence=9.9999 (should be [0,1]), empty
// strategy field, and PnL physically impossible for unleveraged spot FX.
// Their removal changes reported FOREX from PF 2.04 to PF 1.06 (+215% to +12%).
// Tuple: symbol|timestamp|entry_price|direction|source_system|pnl_pct
var _CORRUPTED_OUTCOME_ROWS = new Set([
  'USDCAD=X|2026-03-24 16:54:37|1.37709|BUY|kimi_signal_tracking|40.45',
  'EURUSD=X|2026-03-13 19:07:51|1.14338|BUY|kimi_signal_tracking|66.76',
  'AUDUSD=X|2026-03-13 16:16:18|0.70028|BUY|kimi_signal_tracking|95.58',
]);
function _isCorruptedRow(p) {
  if (!p) return false;
  var entry = parseFloat(p.entry_price);
  var pnl = parseFloat(p.pnl_pct);
  if (!isFinite(entry) || !isFinite(pnl)) return false;
  var key = [
    p.symbol || '',
    p.timestamp || '',
    entry,
    p.direction || '',
    p.source_system || '',
    pnl
  ].join('|');
  return _CORRUPTED_OUTCOME_ROWS.has(key);
}

// ─────────────────────────────────────────────────────────────────────
// Conviction filter bar (2026-04-12) — applies to BOTH crypto + non-crypto panels
// ─────────────────────────────────────────────────────────────────────
// User directive: "add a bunch of filters to let users slice and dice that data further".
// Modes are expressed in plain English with tooltips explaining empirical backing.
// Each mode returns a predicate (pick -> bool) that we apply inside both render fns.
var _PERF_CONVICTION_FILTER = 'all';

function _convictionPredicate(mode) {
  // Returns a function(pick) -> true=KEEP, false=DROP.
  if (mode === 'high-grade') {
    // Drop elite_grade D and F. Empirically grade D is -375% PnL on non-crypto;
    // grade C is +147% (the sweet spot). Keep A/B/C.
    return function(p) {
      var g = String(p.elite_grade || p.grade || '').toUpperCase();
      if (!g) return true; // no grade = keep (don't hide unrated)
      return g === 'A' || g === 'B' || g === 'C';
    };
  }
  if (mode === 'trusted') {
    // Keep only RELIABLE and PROVEN trust tiers. Drops BANNED/UNTRUSTED/WATCH.
    // BANNED historically -220% PnL on non-crypto.
    return function(p) {
      var t = String(p.trust_tier || '').toUpperCase();
      if (!t) return true; // no tier = keep
      return t === 'RELIABLE' || t === 'PROVEN';
    };
  }
  if (mode === 'rr-15') {
    // Drop picks with Risk:Reward < 1.5. Low R:R plays give small wins,
    // big losses — negative asymmetry.
    return function(p) {
      var rr = Number(p.rr_ratio || p.risk_reward || 0);
      if (!isFinite(rr) || rr === 0) return true; // unknown = keep
      return rr >= 1.5;
    };
  }
  if (mode === 'safe-symbols') {
    // Belt-and-braces client-side exclusion of the 6 drain symbols that are
    // also blocked server-side in quality_gates.py (PR #86). Redundant but visible.
    var drain = {'ADBE':1,'CRM':1,'ACN':1,'MSFT':1,'PLTR':1,'TSLA':1};
    return function(p) {
      var s = String(p.symbol || '').toUpperCase();
      return !drain[s];
    };
  }
  // 'all' or unknown mode
  return function(p) { return true; };
}

function renderConvictionBar() {
  var bar = el('perf-conviction-bar');
  if (!bar) return;
  var modes = [
    {id: 'all',          label: 'All picks',     title: 'Show every pick with no filtering applied. Default view.'},
    {id: 'high-grade',   label: 'High-grade',    title: 'Only picks graded A, B, or C on elite_grade. Drops D and F which historically lose -375% PnL on non-crypto (see pattern-mining doc).'},
    {id: 'trusted',      label: 'Trusted',       title: 'Only picks whose strategy carries RELIABLE or PROVEN trust_tier. Drops BANNED/UNTRUSTED/WATCH tiers (historically -220% PnL on non-crypto).'},
    {id: 'rr-15',        label: 'R:R 1.5+',      title: 'Only picks with Risk:Reward ratio >= 1.5. Filters out low-asymmetry setups where small wins are outweighed by big losses.'},
    {id: 'safe-symbols', label: 'Safe symbols',  title: 'Client-side exclusion of ADBE, CRM, ACN, MSFT, PLTR, TSLA — the 6 equity drain symbols blocked server-side in PR #86. -315% PnL recovered.'},
  ];
  var html = '<span style="font-size:10px;color:var(--text-dim);font-weight:500;margin-right:4px">Filter:</span>';
  modes.forEach(function(m) {
    var active = _PERF_CONVICTION_FILTER === m.id;
    var bg = active ? 'rgba(96,165,250,0.2)' : 'rgba(255,255,255,0.03)';
    var color = active ? 'var(--blue)' : 'var(--text-dim)';
    var border = active ? 'var(--blue)' : 'rgba(255,255,255,0.15)';
    html += '<button class="perf-conv-btn" data-conv="' + m.id + '"'
         + ' title="' + m.title.replace(/"/g,'&quot;') + '"'
         + ' style="background:' + bg + ';border:1px solid ' + border + ';color:' + color
         + ';cursor:pointer;border-radius:4px;padding:2px 8px;font-size:11px;font-weight:600">'
         + m.label + '</button>';
  });
  bar.innerHTML = html;
  bar.querySelectorAll('.perf-conv-btn').forEach(function(btn) {
    btn.addEventListener('click', function(e) {
      e.stopPropagation();
      _PERF_CONVICTION_FILTER = btn.getAttribute('data-conv');
      renderConvictionBar();
      renderCryptoPanel();
      renderNonCryptoPanel();
    });
  });
}

function renderNonCryptoPanel() {
  var container = el('non-crypto-panel');
  if (!container) return;

  // Use server-computed non_crypto_performance (computed from FULL resolved_closed,
  // not the capped 1000-pick payload) for accurate stats
  var ncPerf = (D.summary && D.summary.non_crypto_performance) || {};
  var ncCategories = ncPerf.categories || {};
  var ncAggregate = ncPerf.aggregate || {};

  var activePicks = (D.picks && D.picks.active) || [];
  var closedPicks = (D.picks && D.picks.recent_closed) || [];

  // Filter out blocked systems
  activePicks = activePicks.filter(function(p) { return !isBlockedSystem(p.source_system); });
  closedPicks = closedPicks.filter(function(p) { return !isBlockedSystem(p.source_system); });

  // 2026-04-12 corrupted-row filter — drop the 3 fake WON rows from the
  // 2026-04-10 22:42Z bulk-resolver double-stamp bug. Always on (no toggle).
  closedPicks = closedPicks.filter(function(p) { return !_isCorruptedRow(p); });
  activePicks = activePicks.filter(function(p) { return !_isCorruptedRow(p); });

  // 2026-04-11 kill-list filter — exclude picks from now-killed strategies
  // so the displayed stats reflect forward-looking risk, not historical
  // drain already fixed by the bans.
  if (_NC_EXCLUDE_KILLED) {
    closedPicks = closedPicks.filter(function(p) { return !_isKilledNcStrat(p); });
    activePicks = activePicks.filter(function(p) { return !_isKilledNcStrat(p); });
  }

  // 2026-04-12 conviction filter — user-selected chip bar at top of combined
  // perf section. When 'all' this is a no-op; other modes drop picks by grade,
  // trust tier, R:R, or symbol blacklist. See _convictionPredicate() for empirical backing.
  if (_PERF_CONVICTION_FILTER && _PERF_CONVICTION_FILTER !== 'all') {
    var _convPred = _convictionPredicate(_PERF_CONVICTION_FILTER);
    closedPicks = closedPicks.filter(_convPred);
    activePicks = activePicks.filter(_convPred);
  }

  // Define non-crypto asset categories (only categories with real data)
  var categories = [
    {key: 'EQUITY', label: 'Equities & Stocks', icon: '\u{1F4C8}', color: 'var(--cyan)', borderColor: 'rgba(34,211,238,0.3)'},
    {key: 'FOREX', label: 'Forex', icon: '\u{1F4B1}', color: 'var(--blue)', borderColor: 'rgba(96,165,250,0.3)'},
    {key: 'COMMODITY', label: 'Commodities', icon: '\u{1F6E2}', color: 'var(--orange)', borderColor: 'rgba(251,146,60,0.3)'},
    {key: 'FUTURES', label: 'Futures', icon: '\u{1F4CA}', color: 'var(--yellow)', borderColor: 'rgba(245,158,11,0.3)'},
    {key: 'ETF', label: 'ETFs', icon: '\u{1F4E6}', color: 'var(--cyan)', borderColor: 'rgba(34,211,238,0.3)'},
    {key: 'BOND', label: 'Bonds', icon: '\u{1F4DC}', color: 'var(--purple)', borderColor: 'rgba(168,85,247,0.3)'}
  ];

  function matchCategory(pick, catKey) {
    var ac = ((pick.asset_class || '') + '').toUpperCase();
    var cat = ((pick.category || '') + '').toUpperCase();
    var sym = ((pick.symbol || '') + '').toUpperCase();
    if (catKey === 'FOREX') return ac === 'FOREX' || cat === 'FOREX' || sym.includes('=X');
    if (catKey === 'EQUITY') return ac === 'EQUITY' || ac === 'STOCK' || cat === 'EQUITY' || cat === 'STOCK' || cat === 'STOCKS';
    if (catKey === 'COMMODITY') return ac === 'COMMODITY' || cat === 'COMMODITY' || cat === 'COMMODITIES' || sym.startsWith('XAG') || sym.startsWith('XAU');
    if (catKey === 'FUTURES') return ac === 'FUTURES' || ac === 'MICRO_FUTURES' || cat === 'FUTURES' || cat === 'FUTURE';
    if (catKey === 'ETF') return ac === 'ETF' || cat === 'ETF';
    if (catKey === 'BOND') return ac === 'BOND' || ac === 'BONDS' || cat === 'BOND' || cat === 'BONDS';
    return false;
  }

  var hasAnyData = false;
  var cardsHtml = '';

  for (var i = 0; i < categories.length; i++) {
    var cat = categories[i];
    // Use server-computed stats for this category (from full dataset)
    // Also check STOCK alias for EQUITY
    var serverCat = ncCategories[cat.key] || {};
    if (cat.key === 'EQUITY') {
      var stockCat = ncCategories['STOCK'] || {};
      serverCat = {
        active: (serverCat.active || 0) + (stockCat.active || 0),
        closed: (serverCat.closed || 0) + (stockCat.closed || 0),
        wins: (serverCat.wins || 0) + (stockCat.wins || 0),
        losses: (serverCat.losses || 0) + (stockCat.losses || 0),
        flat: (serverCat.flat || 0) + (stockCat.flat || 0),
        resolved: (serverCat.resolved || 0) + (stockCat.resolved || 0),
        total_pnl_pct: (serverCat.total_pnl_pct || 0) + (stockCat.total_pnl_pct || 0),
        win_rate: null
      };
      if (serverCat.resolved > 0) {
        serverCat.win_rate = Math.round(serverCat.wins / serverCat.resolved * 1000) / 10;
      }
    }

    // Prefer server stats; fall back to client-side filtering of the capped arrays
    var catActive = activePicks.filter(function(p) { return matchCategory(p, cat.key); });
    var catClosed = closedPicks.filter(function(p) { return matchCategory(p, cat.key); });

    var wins, losses, flat, resolved, wr, totalPnl, serverActiveCount, serverClosedCount;
    if (_NC_EXCLUDE_KILLED) {
      // Recompute stats from client-side filtered list (excludes killed strategies)
      wins = 0; losses = 0; flat = 0; totalPnl = 0;
      catClosed.forEach(function(p) {
        var pnl = Number(p.pnl_pct || 0);
        var capped = Math.max(-500, Math.min(500, pnl));
        totalPnl += capped;
        if (pnl > 0) wins++;
        else if (pnl < 0) losses++;
        else flat++;
      });
      resolved = wins + losses + flat;
      wr = resolved > 0 ? Math.round(wins / resolved * 1000) / 10 : null;
      serverActiveCount = catActive.length;
      serverClosedCount = catClosed.length;
    } else {
      wins = serverCat.wins || 0;
      losses = serverCat.losses || 0;
      flat = serverCat.flat || 0;
      resolved = serverCat.resolved || 0;
      wr = serverCat.win_rate != null ? serverCat.win_rate : null;
      totalPnl = serverCat.total_pnl_pct || 0;
      serverActiveCount = serverCat.active || catActive.length;
      serverClosedCount = serverCat.closed || catClosed.length;
    }

    if (serverActiveCount === 0 && serverClosedCount === 0) continue;
    hasAnyData = true;

    var wrColor = wr === null ? 'var(--text-dim)' : wr > 50 ? 'var(--green)' : wr >= 40 ? 'var(--yellow)' : 'var(--red)';
    var wrDisplay = wr !== null ? fmt(wr, 1) + '%' : 'N/A';
    var pnlDisplay = serverClosedCount > 0 ? fmtPct(totalPnl) : 'N/A';
    var pnlColor = totalPnl >= 0 ? 'var(--green)' : 'var(--red)';

    cardsHtml += '<div class="nc-card" style="border-color:' + cat.borderColor + '">';
    cardsHtml += '<div class="nc-header">';
    cardsHtml += '<span class="nc-title" style="color:' + cat.color + '">' + cat.icon + ' ' + cat.label + '</span>';
    cardsHtml += '<span style="display:flex;align-items:center;gap:8px">';
    if (resolved > 0) {
      cardsHtml += '<span class="nc-wr" style="color:' + wrColor + '">' + wrDisplay + '</span>';
    }
    cardsHtml += '<button class="nc-drill-btn" data-catkey="' + cat.key + '" title="Drill down into ' + cat.label + ' trades" style="background:none;border:1px solid ' + cat.borderColor + ';color:' + cat.color + ';cursor:pointer;border-radius:5px;padding:2px 6px;font-size:14px;line-height:1;display:flex;align-items:center;justify-content:center;transition:all 0.2s">&#128269;</button>';
    cardsHtml += '</span>';
    cardsHtml += '</div>';

    if (resolved === 0 && serverActiveCount > 0) {
      cardsHtml += '<div class="nc-row"><span class="nc-lbl" title="Open positions in this category after quality gates (published picks.active). Not a strategy count. Unrelated to any ?active= URL on this page." style="cursor:help;text-decoration:underline dotted">Active picks</span><span class="nc-val">' + serverActiveCount + '</span></div>';
      cardsHtml += '<div class="nc-nodata">No closed picks yet</div>';
    } else if (resolved > 0) {
      // Compute unrealized PnL from active positions
      var unrealizedPnl = 0;
      catActive.forEach(function(p) {
        var upnl = p.unrealized_pnl_pct || p._livePnl || 0;
        unrealizedPnl += Math.max(-500, Math.min(500, upnl));
      });
      var overallPnl = totalPnl + unrealizedPnl;
      var unrealizedColor = unrealizedPnl >= 0 ? 'var(--green)' : 'var(--red)';
      var overallColor = overallPnl >= 0 ? 'var(--green)' : 'var(--red)';

      // Compute profit factor
      var grossWins = catClosed.reduce(function(s,p){ var pnl = getResolvedTradePnl(p); return pnl > 0 ? s + pnl : s; }, 0);
      var grossLosses = Math.abs(catClosed.reduce(function(s,p){ var pnl = getResolvedTradePnl(p); return pnl < 0 ? s + pnl : s; }, 0));
      var profitFactor = grossLosses > 0 ? (grossWins / grossLosses) : (grossWins > 0 ? 999 : 0);
      var pfColor = profitFactor >= 1.5 ? 'var(--green)' : profitFactor >= 1.0 ? 'var(--yellow)' : 'var(--red)';

      // Find top strategy
      var stratMap = {};
      catClosed.forEach(function(p) {
        var s = p.source || p.strategy || p.source_system || '?';
        if (!stratMap[s]) stratMap[s] = {w:0,l:0,pnl:0};
        var pnl = getResolvedTradePnl(p);
        stratMap[s].pnl += pnl;
        if (pnl > 0) stratMap[s].w++; else stratMap[s].l++;
      });
      var topStrat = Object.entries(stratMap).sort(function(a,b){ return (b[1].w/(b[1].w+b[1].l)) - (a[1].w/(a[1].w+a[1].l)); })[0];
      var topStratHtml = topStrat ? '<div class="nc-row" style="font-size:10px;color:var(--text-dim);margin-top:2px"><span class="nc-lbl">Top Strategy</span><span class="nc-val" style="color:var(--cyan)" title="' + topStrat[0] + ': ' + topStrat[1].w + 'W/' + topStrat[1].l + 'L, PnL ' + fmt(topStrat[1].pnl,2) + '%">' + topStrat[0].substring(0,22) + (topStrat[0].length>22?'...':'') + '</span></div>' : '';

      cardsHtml += '<div class="nc-row"><span class="nc-lbl" title="Open positions in this category after quality gates (published picks.active). Not a strategy count. Unrelated to any ?active= URL on this page." style="cursor:help;text-decoration:underline dotted">Active</span><span class="nc-val">' + serverActiveCount + '</span></div>';
      cardsHtml += '<div class="nc-row"><span class="nc-lbl">Closed</span><span class="nc-val">' + serverClosedCount + '</span></div>';
      cardsHtml += '<div class="nc-row"><span class="nc-lbl" title="Wins / Losses / Flat (breakeven) trades. A win is any trade with positive PnL. A loss is negative PnL. Flat means exactly 0% PnL." style="cursor:help;text-decoration:underline dotted">W / L / F</span><span class="nc-val">' + wins + ' / ' + losses + ' / ' + flat + '</span></div>';
      var _pfNote = serverClosedCount < 30 ? ' <span style="font-size:9px;color:var(--text-dim)" title="Small sample size — PF unreliable below n=30">(n=' + serverClosedCount + ')</span>' : '';
      cardsHtml += '<div class="nc-row"><span class="nc-lbl" title="Profit Factor = Gross Wins / Gross Losses. n=' + serverClosedCount + ' closed trades. Above 1.0 = profitable. Above 1.5 = strong. PF on small samples (n<30) can be dominated by single outlier trades." style="cursor:help;text-decoration:underline dotted">Profit Factor</span><span class="nc-val" style="color:' + pfColor + '">' + fmt(profitFactor, 2) + _pfNote + '</span></div>';
      cardsHtml += '<div class="nc-row"><span class="nc-lbl" title="Sum of per-trade % returns across all closed trades (not compounded portfolio return). Divide by n for avg per-trade edge." style="cursor:help;text-decoration:underline dotted">Realized PnL</span><span class="nc-val" style="color:' + pnlColor + '">' + pnlDisplay + '</span></div>';
      var avgPnl = resolved > 0 ? totalPnl / resolved : 0;
      var avgPnlColor = avgPnl >= 0.5 ? 'var(--green)' : avgPnl >= 0 ? 'var(--yellow)' : 'var(--red)';
      cardsHtml += '<div class="nc-row"><span class="nc-lbl" title="Average PnL per closed trade. More meaningful than the sum — shows the per-trade edge. +0.5% avg is solid; +1%+ is excellent." style="cursor:help;text-decoration:underline dotted">Avg PnL/trade</span><span class="nc-val" style="color:' + avgPnlColor + '">' + fmt(avgPnl, 2) + '%</span></div>';
      cardsHtml += '<div class="nc-row"><span class="nc-lbl" title="Unrealized PnL from currently open positions (mark-to-market)">Unrealized</span><span class="nc-val" style="color:' + unrealizedColor + '">' + fmtPct(unrealizedPnl) + '</span></div>';
      cardsHtml += '<div class="nc-row" style="border-top:1px solid rgba(255,255,255,0.1);padding-top:2px;margin-top:2px"><span class="nc-lbl" style="font-weight:700" title="Realized + Unrealized PnL combined">Overall PnL</span><span class="nc-val" style="color:' + overallColor + ';font-weight:700">' + fmtPct(overallPnl) + '</span></div>';
      cardsHtml += topStratHtml;
    } else {
      cardsHtml += '<div class="nc-nodata">No data</div>';
    }
    cardsHtml += '</div>';
  }

  if (!hasAnyData) {
    container.innerHTML = '';
    return;
  }

  // Use server-computed aggregate stats (from full resolved_closed, not capped arrays)
  var ncResolved, ncWr, ncPnl, ncActiveTotal, ncClosedTotal;
  if (_NC_EXCLUDE_KILLED) {
    var ncWins = 0, ncLosses = 0, ncFlat = 0;
    ncPnl = 0;
    closedPicks.forEach(function(p) {
      var ac = String(p.asset_class || p.category || '').toUpperCase();
      if (ac === 'CRYPTO' || ac === '' || ac === 'SPORTS') return;
      var pnl = Number(p.pnl_pct || 0);
      var capped = Math.max(-500, Math.min(500, pnl));
      ncPnl += capped;
      if (pnl > 0) ncWins++;
      else if (pnl < 0) ncLosses++;
      else ncFlat++;
    });
    ncResolved = ncWins + ncLosses + ncFlat;
    ncWr = ncResolved > 0 ? Math.round(ncWins / ncResolved * 1000) / 10 : null;
    ncActiveTotal = activePicks.filter(function(p) {
      var ac = String(p.asset_class || p.category || '').toUpperCase();
      return ac !== 'CRYPTO' && ac !== '' && ac !== 'SPORTS';
    }).length;
    ncClosedTotal = ncResolved;
  } else {
    ncResolved = ncAggregate.resolved || 0;
    ncWr = ncAggregate.win_rate != null ? ncAggregate.win_rate : null;
    ncPnl = ncAggregate.total_pnl_pct || 0;
    ncActiveTotal = ncAggregate.active || 0;
    ncClosedTotal = ncAggregate.closed || 0;
  }
  var ncWrColor = ncWr === null ? 'var(--text-dim)' : ncWr > 50 ? 'var(--green)' : ncWr >= 40 ? 'var(--yellow)' : 'var(--red)';

  var headerStats = '';
  if (ncResolved > 0) {
    headerStats = '<span style="font-size:12px;color:var(--text-dim);font-weight:400;margin-left:auto;display:flex;align-items:center;gap:8px">';
    var toggleLbl = _NC_EXCLUDE_KILLED ? '\u2713 Ex-killed' : 'All-time';
    var toggleColor = _NC_EXCLUDE_KILLED ? 'var(--green)' : 'var(--text-dim)';
    var toggleTitle = _NC_EXCLUDE_KILLED
      ? 'Forward-looking view: picks from PERMANENTLY_KILLED_STRATEGIES are excluded (click to show all-time historical)'
      : 'All-time historical view: includes picks from now-banned strategies (click to switch to forward-looking)';
    headerStats += '<button id="nc-toggle-killed" title="' + toggleTitle + '" style="background:rgba(255,255,255,0.05);border:1px solid ' + toggleColor + ';color:' + toggleColor + ';cursor:pointer;border-radius:4px;padding:2px 8px;font-size:11px;font-weight:600">' + toggleLbl + '</button>';
    headerStats += 'Aggregate: <span style="color:' + ncWrColor + ';font-weight:600">' + fmt(ncWr, 1) + '% WR</span>';
    headerStats += ' | <span style="color:' + (ncPnl >= 0 ? 'var(--green)' : 'var(--red)') + ';font-weight:600">' + fmtPct(ncPnl) + ' PnL</span>';
    headerStats += ' | <span title="Open non-crypto positions after quality gates (not # of strategies). Leaderboard has a separate &quot;active only&quot; checkbox; this panel does not use ?active= in the URL.">' + ncActiveTotal + ' active</span>, ' + ncClosedTotal + ' closed';
    headerStats += '</span>';
  }

  container.innerHTML = '<div class="nc-panel">' +
    '<h3 style="display:flex;align-items:center;flex-wrap:wrap">' +
    '<span style="color:var(--blue)">Non-Crypto</span> ' +
    '<span style="font-size:11px;color:var(--text-dim);font-weight:400;margin-left:6px">Equities, Forex, Commodities, Futures, ETFs</span>' +
    headerStats +
    '</h3>' +
    '<div class="nc-grid">' + cardsHtml + '</div>' +
    '</div>';

  // Wire kill-list toggle button (2026-04-11)
  var toggleBtn = document.getElementById('nc-toggle-killed');
  if (toggleBtn) {
    toggleBtn.addEventListener('click', function(e) {
      e.stopPropagation();
      _NC_EXCLUDE_KILLED = !_NC_EXCLUDE_KILLED;
      renderNonCryptoPanel();
      renderCryptoPanel();
    });
  }

  // Wire drill-down buttons
  container.querySelectorAll('.nc-drill-btn').forEach(function(btn) {
    btn.addEventListener('click', function(e) {
      e.stopPropagation();
      showNcDrillDown(btn.getAttribute('data-catkey'));
    });
  });
}

// ─────────────────────────────────────────────────────────────────────
// Crypto Performance Panel (2026-04-12)
// ─────────────────────────────────────────────────────────────────────
// Sibling panel to renderNonCryptoPanel. Groups CRYPTO closed picks
// by a user-selectable dimension: score bucket (default), source system,
// or strategy family. Uses a green/yellow color scheme to visually
// distinguish from the non-crypto panel's blue/cyan palette.
//
// Split modes:
//   'score'    — elite_score buckets (85+, 70-85, 60-70, <60)
//                  empirical: 85-90 bucket = 92% WR, PF 57.67
//   'source'   — top 5 source systems by PnL + "Other"
//   'strategy' — top 5 strategy families by PnL + "Other"
//
// The same hard filters apply as renderNonCryptoPanel:
//   - blocked source systems (isBlockedSystem)
//   - corrupted-row filter (_isCorruptedRow)
var _CRYPTO_SPLIT_MODE = 'score';

function _cryptoTopN(picks, keyFn, n) {
  // Group picks by keyFn, return top-N keys by total PnL desc.
  var groups = {};
  picks.forEach(function(p) {
    var k = keyFn(p) || '(unknown)';
    if (!groups[k]) groups[k] = { n: 0, pnl: 0 };
    groups[k].n++;
    groups[k].pnl += Number(p.pnl_pct || 0);
  });
  var entries = Object.keys(groups).map(function(k) { return [k, groups[k]]; });
  entries.sort(function(a, b) { return b[1].pnl - a[1].pnl; });
  return entries.slice(0, n).map(function(e) { return e[0]; });
}

function _cryptoScoreBucket(p) {
  // Uses p.score (the field the picks table displays) with fallback chain.
  // 2026-04-12: Thresholds recalibrated after Playwright inspection revealed
  // p.score maxes at ~71 on live data (vs elite_score which could reach 90+).
  // Old thresholds (85/70/60) left S-Tier permanently empty on score field.
  // New thresholds based on actual score distribution: max=71, median~42.
  var s = Number(
    p.score != null ? p.score :
    p.elite_score != null ? p.elite_score :
    p.ml_composite_score != null ? p.ml_composite_score :
    0
  );
  if (s >= 70) return 'S-Tier (70+)';
  if (s >= 55) return 'A-Tier (55-70)';
  if (s >= 40) return 'B-Tier (40-55)';
  return 'C-Tier (<40)';
}

function renderCryptoPanel() {
  var container = el('crypto-panel');
  if (!container) return;

  var activePicks = (D.picks && D.picks.active) || [];
  var closedPicks = (D.picks && D.picks.recent_closed) || [];

  // Same hard filters as NC panel
  activePicks = activePicks.filter(function(p) { return !isBlockedSystem(p.source_system); });
  closedPicks = closedPicks.filter(function(p) { return !isBlockedSystem(p.source_system); });
  closedPicks = closedPicks.filter(function(p) { return !_isCorruptedRow(p); });
  activePicks = activePicks.filter(function(p) { return !_isCorruptedRow(p); });

  // 2026-04-12 conviction filter (shared with NC panel via _PERF_CONVICTION_FILTER)
  if (_PERF_CONVICTION_FILTER && _PERF_CONVICTION_FILTER !== 'all') {
    var _convPredC = _convictionPredicate(_PERF_CONVICTION_FILTER);
    closedPicks = closedPicks.filter(_convPredC);
    activePicks = activePicks.filter(_convPredC);
  }

  // Filter to crypto only
  function isCrypto(p) {
    var ac = String(p.asset_class || p.category || '').toUpperCase();
    return ac === 'CRYPTO';
  }
  var cryActive = activePicks.filter(isCrypto);
  var cryClosed = closedPicks.filter(isCrypto);

  if (cryClosed.length === 0 && cryActive.length === 0) {
    container.innerHTML = '';
    return;
  }

  // ───── Determine categories per split mode ─────
  var categories = [];
  var mode = _CRYPTO_SPLIT_MODE;
  if (mode === 'score') {
    categories = [
      { key: 'S-Tier (70+)',    label: 'S-Tier',  sub: 'score 70+',  icon: '\u{1F3C6}', color: 'var(--green)',  borderColor: 'rgba(34,197,94,0.4)' },
      { key: 'A-Tier (55-70)',  label: 'A-Tier',  sub: 'score 55-70', icon: '\u{1F947}', color: 'var(--yellow)', borderColor: 'rgba(245,158,11,0.35)' },
      { key: 'B-Tier (40-55)',  label: 'B-Tier',  sub: 'score 40-55', icon: '\u{1F948}', color: 'var(--orange)', borderColor: 'rgba(251,146,60,0.3)' },
      { key: 'C-Tier (<40)',    label: 'C-Tier',  sub: 'score <40',   icon: '\u{1F53D}', color: 'var(--text-dim)', borderColor: 'rgba(148,163,184,0.25)' },
    ];
  } else if (mode === 'source') {
    var topSources = _cryptoTopN(cryClosed, function(p) { return p.source_system || '?'; }, 5);
    var srcColors = ['var(--green)', 'var(--yellow)', 'var(--cyan)', 'var(--orange)', 'var(--purple)'];
    topSources.forEach(function(src, i) {
      categories.push({
        key: src,
        label: src.length > 22 ? src.substring(0, 20) + '...' : src,
        sub: 'source_system',
        icon: '\u{1F4E1}',
        color: srcColors[i] || 'var(--text-dim)',
        borderColor: 'rgba(34,197,94,0.3)',
      });
    });
    categories.push({ key: '__OTHER__', label: 'Other', sub: 'all other sources', icon: '\u{2026}', color: 'var(--text-dim)', borderColor: 'rgba(148,163,184,0.2)' });
  } else if (mode === 'strategy') {
    var topStrats = _cryptoTopN(cryClosed, function(p) { return p.strategy || '?'; }, 5);
    var strColors = ['var(--green)', 'var(--yellow)', 'var(--cyan)', 'var(--orange)', 'var(--purple)'];
    topStrats.forEach(function(st, i) {
      categories.push({
        key: st,
        label: st.length > 22 ? st.substring(0, 20) + '...' : st,
        sub: 'strategy',
        icon: '\u{1F3AF}',
        color: strColors[i] || 'var(--text-dim)',
        borderColor: 'rgba(34,197,94,0.3)',
      });
    });
    categories.push({ key: '__OTHER__', label: 'Other', sub: 'all other strategies', icon: '\u{2026}', color: 'var(--text-dim)', borderColor: 'rgba(148,163,184,0.2)' });
  }

  // ───── Matcher per mode ─────
  var topKeys = categories.filter(function(c) { return c.key !== '__OTHER__'; }).map(function(c) { return c.key; });
  function matchCatCrypto(pick, catKey) {
    if (catKey === '__OTHER__') {
      if (mode === 'source') {
        var src = pick.source_system || '?';
        return topKeys.indexOf(src) === -1;
      } else if (mode === 'strategy') {
        var st = pick.strategy || '?';
        return topKeys.indexOf(st) === -1;
      }
      return false;
    }
    if (mode === 'score') return _cryptoScoreBucket(pick) === catKey;
    if (mode === 'source') return (pick.source_system || '?') === catKey;
    if (mode === 'strategy') return (pick.strategy || '?') === catKey;
    return false;
  }

  // ───── Build cards ─────
  var cardsHtml = '';
  var hasAnyData = false;

  for (var i = 0; i < categories.length; i++) {
    var cat = categories[i];
    var catClosed = cryClosed.filter(function(p) { return matchCatCrypto(p, cat.key); });
    var catActive = cryActive.filter(function(p) { return matchCatCrypto(p, cat.key); });

    if (catClosed.length === 0 && catActive.length === 0) continue;
    hasAnyData = true;

    var wins = 0, losses = 0, flat = 0, totalPnl = 0;
    catClosed.forEach(function(p) {
      var pnl = Number(p.pnl_pct || 0);
      var capped = Math.max(-500, Math.min(500, pnl));
      totalPnl += capped;
      if (pnl > 0) wins++;
      else if (pnl < 0) losses++;
      else flat++;
    });
    var resolved = wins + losses + flat;
    var wr = resolved > 0 ? Math.round(wins / resolved * 1000) / 10 : null;

    var wrColor = wr === null ? 'var(--text-dim)' : wr > 60 ? 'var(--green)' : wr >= 50 ? 'var(--yellow)' : 'var(--red)';
    var pnlColor = totalPnl >= 0 ? 'var(--green)' : 'var(--red)';

    var unrealizedPnl = 0;
    catActive.forEach(function(p) {
      var upnl = p.unrealized_pnl_pct || p._livePnl || 0;
      unrealizedPnl += Math.max(-500, Math.min(500, upnl));
    });
    var overallPnl = totalPnl + unrealizedPnl;
    var overallColor = overallPnl >= 0 ? 'var(--green)' : 'var(--red)';
    var unrealizedColor = unrealizedPnl >= 0 ? 'var(--green)' : 'var(--red)';

    var grossWins = catClosed.reduce(function(s, p) { var pv = Number(p.pnl_pct || 0); return pv > 0 ? s + pv : s; }, 0);
    var grossLosses = Math.abs(catClosed.reduce(function(s, p) { var pv = Number(p.pnl_pct || 0); return pv < 0 ? s + pv : s; }, 0));
    var pf = grossLosses > 0 ? grossWins / grossLosses : (grossWins > 0 ? 999 : 0);
    var pfColor = pf >= 1.5 ? 'var(--green)' : pf >= 1.0 ? 'var(--yellow)' : 'var(--red)';
    var pfDisplay = pf >= 999 ? '∞' : fmt(pf, 2);

    cardsHtml += '<div class="nc-card" style="border-color:' + cat.borderColor + '">';
    cardsHtml += '<div class="nc-header">';
    cardsHtml += '<span class="nc-title" style="color:' + cat.color + '" title="' + cat.sub + '">' + cat.icon + ' ' + cat.label + '</span>';
    cardsHtml += '<span style="display:flex;align-items:center;gap:8px">';
    if (resolved > 0) {
      cardsHtml += '<span class="nc-wr" style="color:' + wrColor + '">' + fmt(wr, 1) + '%</span>';
    }
    cardsHtml += '</span>';
    cardsHtml += '</div>';

    if (resolved === 0 && catActive.length > 0) {
      cardsHtml += '<div class="nc-row"><span class="nc-lbl">Active</span><span class="nc-val">' + catActive.length + '</span></div>';
      cardsHtml += '<div class="nc-nodata">No closed picks yet</div>';
    } else {
      cardsHtml += '<div class="nc-row"><span class="nc-lbl">Active</span><span class="nc-val">' + catActive.length + '</span></div>';
      cardsHtml += '<div class="nc-row"><span class="nc-lbl">Closed</span><span class="nc-val">' + resolved + '</span></div>';
      cardsHtml += '<div class="nc-row"><span class="nc-lbl" title="Wins / Losses / Flat (breakeven) trades" style="cursor:help;text-decoration:underline dotted">W / L / F</span><span class="nc-val">' + wins + ' / ' + losses + ' / ' + flat + '</span></div>';
      var _cpfNote = resolved < 30 ? ' <span style="font-size:9px;color:var(--text-dim)" title="Small sample — PF unreliable below n=30">(n=' + resolved + ')</span>' : '';
      cardsHtml += '<div class="nc-row"><span class="nc-lbl" title="Profit Factor = Gross Wins / Gross Losses. n=' + resolved + ' closed trades. PF on small samples (n<30) can be dominated by single outlier trades." style="cursor:help;text-decoration:underline dotted">Profit Factor</span><span class="nc-val" style="color:' + pfColor + '">' + pfDisplay + _cpfNote + '</span></div>';
      cardsHtml += '<div class="nc-row"><span class="nc-lbl" title="Sum of per-trade % returns (not compounded portfolio return). Divide by n for avg per-trade edge." style="cursor:help;text-decoration:underline dotted">Realized PnL</span><span class="nc-val" style="color:' + pnlColor + '">' + fmtPct(totalPnl) + '</span></div>';
      var avgPnlC = resolved > 0 ? totalPnl / resolved : 0;
      var avgPnlColorC = avgPnlC >= 0.5 ? 'var(--green)' : avgPnlC >= 0 ? 'var(--yellow)' : 'var(--red)';
      cardsHtml += '<div class="nc-row"><span class="nc-lbl" title="Average PnL per closed trade. +0.5% is solid per-trade edge; +1%+ is excellent. More meaningful than the sum." style="cursor:help;text-decoration:underline dotted">Avg PnL/trade</span><span class="nc-val" style="color:' + avgPnlColorC + '">' + fmt(avgPnlC, 2) + '%</span></div>';
      cardsHtml += '<div class="nc-row"><span class="nc-lbl">Unrealized</span><span class="nc-val" style="color:' + unrealizedColor + '">' + fmtPct(unrealizedPnl) + '</span></div>';
      cardsHtml += '<div class="nc-row" style="border-top:1px solid rgba(255,255,255,0.1);padding-top:2px;margin-top:2px"><span class="nc-lbl" style="font-weight:700">Overall PnL</span><span class="nc-val" style="color:' + overallColor + ';font-weight:700">' + fmtPct(overallPnl) + '</span></div>';
    }
    cardsHtml += '</div>';
  }

  if (!hasAnyData) {
    container.innerHTML = '';
    return;
  }

  // ───── Aggregate header ─────
  var aggWins = 0, aggLosses = 0, aggPnl = 0;
  cryClosed.forEach(function(p) {
    var pnl = Number(p.pnl_pct || 0);
    aggPnl += Math.max(-500, Math.min(500, pnl));
    if (pnl > 0) aggWins++; else if (pnl < 0) aggLosses++;
  });
  var aggResolved = aggWins + aggLosses;
  var aggWr = aggResolved > 0 ? Math.round(aggWins / aggResolved * 1000) / 10 : 0;
  var aggWrColor = aggWr > 55 ? 'var(--green)' : aggWr >= 48 ? 'var(--yellow)' : 'var(--red)';

  // Split-by selector chips
  function splitBtn(modeKey, label, tooltip) {
    var active = mode === modeKey;
    var bg = active ? 'rgba(34,197,94,0.2)' : 'rgba(255,255,255,0.03)';
    var color = active ? 'var(--green)' : 'var(--text-dim)';
    var border = active ? 'var(--green)' : 'rgba(255,255,255,0.15)';
    return '<button class="crypto-split-btn" data-split="' + modeKey + '" title="' + tooltip + '" style="background:' + bg + ';border:1px solid ' + border + ';color:' + color + ';cursor:pointer;border-radius:4px;padding:2px 8px;font-size:11px;font-weight:600;margin-left:4px">' + label + '</button>';
  }

  var splitBar =
    '<span style="font-size:10px;color:var(--text-dim);margin-right:2px">Split by:</span>' +
    splitBtn('score', 'Score', 'Group by elite_score buckets (default; empirical winner on crypto)') +
    splitBtn('source', 'Source', 'Group by top 5 source systems + Other') +
    splitBtn('strategy', 'Strategy', 'Group by top 5 strategy families + Other');

  var headerStats =
    '<span style="font-size:12px;color:var(--text-dim);font-weight:400;margin-left:auto;display:flex;align-items:center;gap:8px">' +
    splitBar +
    '&nbsp;&nbsp;Aggregate: <span style="color:' + aggWrColor + ';font-weight:600">' + fmt(aggWr, 1) + '% WR</span>' +
    ' | <span style="color:' + (aggPnl >= 0 ? 'var(--green)' : 'var(--red)') + ';font-weight:600">' + fmtPct(aggPnl) + ' PnL</span>' +
    ' | ' + cryActive.length + ' active, ' + aggResolved + ' closed' +
    '</span>';

  container.innerHTML = '<div class="nc-panel">' +
    '<h3 style="display:flex;align-items:center;flex-wrap:wrap">' +
    '<span style="color:var(--green)">Crypto</span> ' +
    '<span style="font-size:11px;color:var(--text-dim);font-weight:400;margin-left:6px">Split: ' + mode + '</span>' +
    headerStats +
    '</h3>' +
    '<div class="nc-grid">' + cardsHtml + '</div>' +
    '</div>';

  // Wire split-by buttons
  container.querySelectorAll('.crypto-split-btn').forEach(function(btn) {
    btn.addEventListener('click', function(e) {
      e.stopPropagation();
      _CRYPTO_SPLIT_MODE = btn.getAttribute('data-split');
      renderCryptoPanel();
    });
  });
}

// ?? Non-Crypto Drill-Down Modal ??
function showNcDrillDown(catKey) {
  var activePicks = (D.picks && D.picks.active) || [];
  var closedPicks = (D.picks && D.picks.recent_closed) || [];
  activePicks = activePicks.filter(function(p) { return !isBlockedSystem(p.source_system); });
  closedPicks = closedPicks.filter(function(p) { return !isBlockedSystem(p.source_system); });

  var categories = {
    EQUITY: { label: 'Equities & Stocks', icon: '\u{1F4C8}', color: 'var(--cyan)' },
    FOREX: { label: 'Forex', icon: '\u{1F4B1}', color: 'var(--blue)' },
    COMMODITY: { label: 'Commodities', icon: '\u{1F6E2}', color: 'var(--orange)' },
    FUTURES: { label: 'Futures', icon: '\u{1F4CA}', color: 'var(--yellow)' },
    ETF: { label: 'ETFs', icon: '\u{1F4E6}', color: 'var(--cyan)' },
    BOND: { label: 'Bonds', icon: '\u{1F4DC}', color: 'var(--purple)' }
  };
  var catMeta = categories[catKey] || { label: catKey, icon: '', color: 'var(--text)' };

  // Reuse matchCategory from renderNonCryptoPanel
  function matchCat(pick) {
    var ac = ((pick.asset_class || '') + '').toUpperCase();
    var cat = ((pick.category || '') + '').toUpperCase();
    var sym = ((pick.symbol || '') + '').toUpperCase();
    if (catKey === 'FOREX') return ac === 'FOREX' || cat === 'FOREX' || sym.includes('=X');
    if (catKey === 'EQUITY') return ac === 'EQUITY' || ac === 'STOCK' || cat === 'EQUITY' || cat === 'STOCK' || cat === 'STOCKS';
    if (catKey === 'COMMODITY') return ac === 'COMMODITY' || cat === 'COMMODITY' || cat === 'COMMODITIES' || sym.startsWith('XAG') || sym.startsWith('XAU');
    if (catKey === 'FUTURES') return ac === 'FUTURES' || ac === 'MICRO_FUTURES' || cat === 'FUTURES' || cat === 'FUTURE';
    if (catKey === 'ETF') return ac === 'ETF' || cat === 'ETF';
    if (catKey === 'BOND') return ac === 'BOND' || ac === 'BONDS' || cat === 'BOND' || cat === 'BONDS';
    return false;
  }

  var catActive = activePicks.filter(matchCat);
  var catClosed = closedPicks.filter(matchCat);

  var capPnl = function(v) { return Math.max(-500, Math.min(500, parseFloat(v || 0))); };
  var pnlClr = function(v) { return v > 0 ? '#22c55e' : v < 0 ? '#ef4444' : 'var(--text-dim)'; };
  var fmtP = function(v) { return (v >= 0 ? '+' : '') + v.toFixed(2) + '%'; };
  var getPnl = function(p) { return p.net_pnl_pct != null ? parseFloat(p.net_pnl_pct) : parseFloat(p.pnl_pct || 0); };

  // ?? Summary stats ??
  var catStats = computeOutcomeStats(catClosed, { capPnl: capPnl, getPnl: getPnl });
  var wins = catStats.wins;
  var losses = catStats.losses;
  var flat = catStats.flat;
  var resolved = catStats.resolved;
  var wr = catStats.winRate;
  var totalPnl = catStats.totalPnl;

  // Unrealized PnL from active picks (same field precedence as NC cards: unrealized_pnl_pct, _livePnl, then pnl_pct)
  var unrealizedPnl = catActive.reduce(function(s, p) {
    var raw = p.unrealized_pnl_pct != null ? p.unrealized_pnl_pct : (p._livePnl != null ? p._livePnl : (p.pnl_pct || 0));
    var upnl = parseFloat(raw) || 0;
    return s + Math.max(-500, Math.min(500, upnl));
  }, 0);

  // Best / worst trade
  var bestTrade = null, worstTrade = null;
  catClosed.forEach(function(p) {
    var pnl = getPnl(p);
    if (!bestTrade || pnl > getPnl(bestTrade)) bestTrade = p;
    if (!worstTrade || pnl < getPnl(worstTrade)) worstTrade = p;
  });

  // Avg hold duration
  var totalDurationH = 0, durationCount = 0;
  catClosed.forEach(function(p) {
    var opened = p.timestamp || '';
    var closed = p.closed_at || p.resolved_at || '';
    if (opened && closed) {
      var ms = new Date(closed).getTime() - new Date(opened).getTime();
      if (!isNaN(ms) && ms > 0) { totalDurationH += ms / 3600000; durationCount++; }
    }
  });
  var avgDurationH = durationCount > 0 ? totalDurationH / durationCount : null;

  // Most used strategy
  var stratCounts = {};
  catClosed.concat(catActive).forEach(function(p) {
    var s = p.strategy || p.signal_type || 'default';
    stratCounts[s] = (stratCounts[s] || 0) + 1;
  });
  var topStrat = null, topStratCount = 0;
  Object.keys(stratCounts).forEach(function(s) {
    if (stratCounts[s] > topStratCount) { topStrat = s; topStratCount = stratCounts[s]; }
  });

  // Duration helper
  function fmtDuration(openTs, closeTs) {
    if (!openTs || !closeTs) return '\u2014';
    var ms = new Date(closeTs).getTime() - new Date(openTs).getTime();
    if (isNaN(ms) || ms <= 0) return '\u2014';
    var h = ms / 3600000;
    if (h < 1) return Math.round(h * 60) + 'm';
    if (h < 48) return h.toFixed(1) + 'h';
    return (h / 24).toFixed(1) + 'd';
  }

  function fmtDurationH(h) {
    if (h == null) return '\u2014';
    if (h < 1) return Math.round(h * 60) + 'm';
    if (h < 48) return h.toFixed(1) + 'h';
    return (h / 24).toFixed(1) + 'd';
  }

  // ?? Build HTML ??
  var h = '<div class="trade-modal" style="max-width:1100px">';
  h += '<button class="trade-modal-close" onclick="this.closest(\'.trade-modal-overlay\').remove()">&times;</button>';
  h += '<h3 style="color:' + catMeta.color + ';margin-bottom:14px">' + catMeta.icon + ' ' + catMeta.label + ' \u2014 Full Drill-Down</h3>';

  // Summary stat cards
  h += '<div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px">';
  // W/L/F + WR
  var wrColor = wr === null ? 'var(--text-dim)' : wr >= 50 ? '#22c55e' : wr >= 40 ? 'var(--yellow)' : '#ef4444';
  h += '<div class="nc-drill-stat"><span class="nc-ds-label">Win Rate</span><span class="nc-ds-val" style="color:' + wrColor + '">' + (wr !== null ? wr.toFixed(1) + '%' : 'N/A') + '</span></div>';
  h += '<div class="nc-drill-stat"><span class="nc-ds-label">W / L / F</span><span class="nc-ds-val" style="font-size:16px"><span style="color:#22c55e">' + wins + '</span> / <span style="color:#ef4444">' + losses + '</span>' + (flat > 0 ? ' / <span style="color:var(--text-dim)">' + flat + '</span>' : '') + '</span></div>';
  h += '<div class="nc-drill-stat"><span class="nc-ds-label">Realized PnL</span><span class="nc-ds-val" style="color:' + pnlClr(totalPnl) + '">' + fmtP(totalPnl) + '</span></div>';
  // Profit Factor + Avg PnL in drill-down
  var _ddGrossWin = catClosed.reduce(function(s,p) { var v = getPnl(p); return v > 0 ? s + v : s; }, 0);
  var _ddGrossLoss = Math.abs(catClosed.reduce(function(s,p) { var v = getPnl(p); return v < 0 ? s + v : s; }, 0));
  var _ddPF = _ddGrossLoss > 0 ? _ddGrossWin / _ddGrossLoss : (_ddGrossWin > 0 ? 999 : 0);
  var _ddPFColor = _ddPF >= 1.5 ? '#22c55e' : _ddPF >= 1.0 ? 'var(--yellow)' : '#ef4444';
  var _ddPFNote = resolved < 30 ? ' <span style="font-size:9px;color:var(--text-dim)">(n=' + resolved + ')</span>' : '';
  h += '<div class="nc-drill-stat" title="Profit Factor = Gross Wins / Gross Losses. n=' + resolved + ' trades. PF on small samples (n<30) can be dominated by one outlier."><span class="nc-ds-label">Profit Factor</span><span class="nc-ds-val" style="color:' + _ddPFColor + '">' + (_ddPF >= 999 ? '\u221e' : _ddPF.toFixed(2)) + _ddPFNote + '</span></div>';
  var _ddAvg = resolved > 0 ? totalPnl / resolved : 0;
  var _ddAvgColor = _ddAvg >= 0.5 ? '#22c55e' : _ddAvg >= 0 ? 'var(--yellow)' : '#ef4444';
  h += '<div class="nc-drill-stat" title="Average PnL per closed trade. More meaningful than the sum."><span class="nc-ds-label">Avg PnL/trade</span><span class="nc-ds-val" style="color:' + _ddAvgColor + '">' + _ddAvg.toFixed(2) + '%</span></div>';
  // SL vs TP exit ratio
  var _ddSLCount = catClosed.filter(function(p) {
    var ex = String(p.exit_reason || '').toLowerCase();
    return ex.includes('stop') || ex.includes('sl') || ex === 'lost';
  }).length;
  var _ddTPCount = catClosed.filter(function(p) {
    var ex = String(p.exit_reason || '').toLowerCase();
    return ex.includes('take') || ex.includes('tp') || ex === 'won' || ex === 'win';
  }).length;
  if (_ddSLCount + _ddTPCount > 0) {
    var _ddSLPct = Math.round(100 * _ddSLCount / (_ddSLCount + _ddTPCount));
    var _ddSLColor = _ddSLPct > 60 ? '#ef4444' : _ddSLPct > 50 ? 'var(--yellow)' : '#22c55e';
    h += '<div class="nc-drill-stat" title="Stop-loss exits vs take-profit exits. High SL% suggests stops are too tight. Ideal: <50% SL."><span class="nc-ds-label">SL / TP ratio</span><span class="nc-ds-val" style="color:' + _ddSLColor + ';font-size:14px">' + _ddSLPct + '% SL</span></div>';
  }
  h += '<div class="nc-drill-stat"><span class="nc-ds-label">Unrealized PnL</span><span class="nc-ds-val" style="color:' + pnlClr(unrealizedPnl) + ';font-size:16px">' + fmtP(unrealizedPnl) + '</span></div>';
  h += '<div class="nc-drill-stat"><span class="nc-ds-label">Avg Duration</span><span class="nc-ds-val" style="color:var(--text);font-size:16px">' + fmtDurationH(avgDurationH) + '</span></div>';
  if (bestTrade) {
    h += '<div class="nc-drill-stat"><span class="nc-ds-label">Best Trade</span><span class="nc-ds-val" style="color:#22c55e;font-size:14px">' + (bestTrade.symbol || '?') + ' ' + fmtP(getPnl(bestTrade)) + '</span></div>';
  }
  if (worstTrade && getPnl(worstTrade) < 0) {
    h += '<div class="nc-drill-stat"><span class="nc-ds-label">Worst Trade</span><span class="nc-ds-val" style="color:#ef4444;font-size:14px">' + (worstTrade.symbol || '?') + ' ' + fmtP(getPnl(worstTrade)) + '</span></div>';
  }
  if (topStrat) {
    h += '<div class="nc-drill-stat"><span class="nc-ds-label">Top Strategy</span><span class="nc-ds-val" style="color:var(--cyan);font-size:12px;max-width:120px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="' + topStrat + ' (' + topStratCount + ' trades)">' + topStrat + '</span></div>';
  }
  h += '</div>';

  // ?? Trust tier helper for drill-down ??
  function ncGetTrust(p) {
    var tier = p.trust_tier;
    if (!tier && typeof getTrustTier === 'function') {
      var t = getTrustTier(p);
      tier = t.tier;
    }
    return tier || null;
  }
  var _trustTierOrder = { 'PROVEN': 5, 'DEVELOPING': 4, 'WATCH': 3, 'SANDBOX': 2, 'UNPROVEN': 1, 'PROBATION': 0, 'DEMOTED': 0 };
  function ncTrustColor(tier) {
    if (tier === 'PROVEN') return '#22c55e';
    if (tier === 'DEVELOPING') return '#60a5fa';
    if (tier === 'WATCH') return '#f59e0b';
    if (tier === 'SANDBOX' || tier === 'UNPROVEN') return '#eab308';
    if (tier === 'PROBATION' || tier === 'DEMOTED') return '#ef4444';
    return 'var(--text-dim)';
  }

  // ?? Duration in hours for sorting ??
  function ncDurationHours(openTs, closeTs) {
    if (!openTs || !closeTs) return -1;
    var ms = new Date(closeTs).getTime() - new Date(openTs).getTime();
    return (isNaN(ms) || ms <= 0) ? -1 : ms / 3600000;
  }

  // ?? Sort state per table ??
  var _ncSortState = {};

  // ?? Closed Trades Table ??
  h += '<h4 style="color:#22c55e;margin:12px 0 6px;font-size:13px">Closed Trades (' + catClosed.length + ')</h4>';
  if (catClosed.length > 0) {
    var closedId = 'nc-closed-' + catKey;
    _ncSortState[closedId] = { col: 'pnl', dir: -1 };

    h += '<div style="max-height:40vh;overflow-y:auto;border:1px solid var(--border);border-radius:8px">';
    h += '<table class="nc-drill-tbl" id="' + closedId + '"><thead><tr>';
    var closedCols = [
      { key: 'symbol', label: 'Symbol', type: 'str' },
      { key: 'dir', label: 'Dir', type: 'str' },
      { key: 'strategy', label: 'Strategy', type: 'str' },
      { key: 'entry', label: 'Entry', type: 'num', cls: 'r' },
      { key: 'tp', label: 'TP', type: 'num', cls: 'r' },
      { key: 'sl', label: 'SL', type: 'num', cls: 'r' },
      { key: 'exit', label: 'Exit', type: 'num', cls: 'r' },
      { key: 'pnl', label: 'PnL%', type: 'num', cls: 'r' },
      { key: 'score', label: 'Score', type: 'num', cls: 'r' },
      { key: 'opened', label: 'Opened (EST)', type: 'str' },
      { key: 'closed', label: 'Closed (EST)', type: 'str' },
      { key: 'exit_reason', label: 'Exit Reason', type: 'str' },
      { key: 'trust', label: 'Trust', type: 'trust', cls: 'r' },
      { key: 'duration', label: 'Duration', type: 'num' }
    ];
    closedCols.forEach(function(c) {
      var active = (_ncSortState[closedId].col === c.key) ? ' nc-sort-active' : '';
      var arrow = (_ncSortState[closedId].col === c.key) ? '\u25BC' : '\u25B4';
      h += '<th class="' + (c.cls || '') + active + '" data-col="' + c.key + '" data-type="' + c.type + '" data-table="' + closedId + '">' + c.label + ' <span class="nc-sort-arrow">' + arrow + '</span></th>';
    });
    h += '</tr></thead><tbody></tbody></table></div>';
  } else {
    h += '<div style="text-align:center;color:var(--text-dim);font-size:12px;padding:12px;font-style:italic">No closed trades for ' + catMeta.label + '</div>';
  }

  // ?? Active Picks Table ??
  h += '<h4 style="color:var(--cyan);margin:16px 0 6px;font-size:13px">Active Picks (' + catActive.length + ')</h4>';
  if (catActive.length > 0) {
    var activeId = 'nc-active-' + catKey;
    _ncSortState[activeId] = { col: 'symbol', dir: 1 };

    h += '<div style="max-height:40vh;overflow-y:auto;border:1px solid var(--border);border-radius:8px">';
    h += '<table class="nc-drill-tbl" id="' + activeId + '"><thead><tr>';
    var activeCols = [
      { key: 'symbol', label: 'Symbol', type: 'str' },
      { key: 'dir', label: 'Dir', type: 'str' },
      { key: 'strategy', label: 'Strategy', type: 'str' },
      { key: 'entry', label: 'Entry', type: 'num', cls: 'r' },
      { key: 'tp', label: 'TP', type: 'num', cls: 'r' },
      { key: 'sl', label: 'SL', type: 'num', cls: 'r' },
      { key: 'current', label: 'Current', type: 'num', cls: 'r' },
      { key: 'pnl', label: 'Unreal. PnL%', type: 'num', cls: 'r' },
      { key: 'opened', label: 'Opened (EST)', type: 'str' },
      { key: 'age', label: 'Age', type: 'num' },
      { key: 'confidence', label: 'Confidence', type: 'num', cls: 'r' },
      { key: 'score', label: 'Score', type: 'num', cls: 'r' },
      { key: 'trust', label: 'Trust', type: 'trust', cls: 'r' }
    ];
    activeCols.forEach(function(c) {
      var active = (_ncSortState[activeId].col === c.key) ? ' nc-sort-active' : '';
      var arrow = (_ncSortState[activeId].col === c.key) ? '\u25B2' : '\u25B4';
      h += '<th class="' + (c.cls || '') + active + '" data-col="' + c.key + '" data-type="' + c.type + '" data-table="' + activeId + '">' + c.label + ' <span class="nc-sort-arrow">' + arrow + '</span></th>';
    });
    h += '</tr></thead><tbody></tbody></table></div>';
  } else {
    h += '<div style="text-align:center;color:var(--text-dim);font-size:12px;padding:12px;font-style:italic">No active picks for ' + catMeta.label + '</div>';
  }

  h += '</div>';

  var modal = document.createElement('div');
  modal.className = 'trade-modal-overlay active';
  modal.innerHTML = h;
  modal.addEventListener('click', function(e) { if (e.target === modal) modal.remove(); });
  document.body.appendChild(modal);

  // ?? Row renderers ??
  function renderClosedRow(p) {
    var pnl = getPnl(p);
    var openTs = p.timestamp || '';
    var closeTs = p.closed_at || p.resolved_at || '';
    var tier = ncGetTrust(p);
    var strat = p.strategy || p.signal_type || '\u2014';
    var stratTip = ncStratTooltip(strat, p.direction || '?', p.symbol || '?');
    var trustTip = tier ? ('Trust: ' + tier + '. PROVEN = validated. WATCH = monitoring. PROBATION = recent losses. BANNED = historically toxic strategy.') : '';

    // Score with breakdown tooltip
    var scoreVal = p.score || 0;
    var penalties = p._penalties || [];
    var scoreTip = 'Score: ' + scoreVal;
    if (penalties.length > 0) {
      scoreTip += '\\nBreakdown:\\n' + penalties.slice(0, 8).join('\\n');
      if (penalties.length > 8) scoreTip += '\\n...+' + (penalties.length - 8) + ' more';
    }

    var r = '<tr>';
    r += '<td style="font-weight:600">' + (p.symbol || '?') + '</td>';
    r += '<td style="color:' + (p.direction === 'LONG' ? '#22c55e' : p.direction === 'SHORT' ? '#ef4444' : 'var(--text-dim)') + '">' + (p.direction || '\u2014') + '</td>';
    r += '<td style="color:var(--cyan);max-width:150px;overflow:hidden;text-overflow:ellipsis;cursor:help" title="' + stratTip.replace(/"/g, '&quot;') + '">' + strat + '</td>';
    r += '<td class="r">' + (p.entry_price ? parseFloat(p.entry_price).toPrecision(6) : '\u2014') + '</td>';
    r += '<td class="r" style="color:#22c55e">' + (p.take_profit ? parseFloat(p.take_profit).toPrecision(6) : '\u2014') + '</td>';
    r += '<td class="r" style="color:#ef4444">' + (p.stop_loss ? parseFloat(p.stop_loss).toPrecision(6) : '\u2014') + '</td>';
    r += '<td class="r">' + (p.exit_price ? parseFloat(p.exit_price).toPrecision(6) : '\u2014') + '</td>';
    r += '<td class="r" style="font-weight:700;color:' + pnlClr(pnl) + '">' + fmtP(pnl) + '</td>';
    r += '<td class="r" style="cursor:help;color:' + (scoreVal >= 50 ? '#22c55e' : scoreVal >= 30 ? 'var(--yellow)' : 'var(--text-dim)') + '" title="' + scoreTip.replace(/"/g, '&quot;') + '">' + (scoreVal || '\u2014') + '</td>';
    r += '<td style="font-size:10px">' + toEST(openTs) + '</td>';
    r += '<td style="font-size:10px">' + toEST(closeTs) + '</td>';
    var _er = (p.exit_reason || '').toUpperCase();
    var _erTip = {
      'GRADE_GATE': 'Closed early because the pick failed a grade threshold check (elite_grade too low, score missing, or quality gate flip). Not a TP/SL hit \u2014 the scoring engine killed it mid-flight.',
      'TP_HIT': 'Take profit target hit \u2014 trade closed at target.',
      'SL_HIT': 'Stop loss hit \u2014 trade closed at protective stop.',
      'TP': 'Take profit target hit \u2014 trade closed at target.',
      'SL': 'Stop loss hit \u2014 trade closed at protective stop.',
      'WON': 'Trade closed profitable (graded win, not necessarily TP hit).',
      'LOST': 'Trade closed at loss (graded loss, not necessarily SL hit).',
      'LOSS': 'Trade closed at loss (graded loss, not necessarily SL hit).',
      'WIN': 'Trade closed profitable (graded win, not necessarily TP hit).',
      'EXPIRED': 'Hold window ended without hitting TP or SL. Closed at whatever the prevailing price was.',
      'TIME': 'Time-based exit \u2014 max hold period expired.',
      'TIME_EXIT': 'Time-based exit \u2014 max hold period expired.',
      'TIME_EXIT (7D)': 'Time-based exit after 7 days.',
      'CLOSED': 'Manually closed or closed by an external rule.',
      'FLAT': 'Trade closed at entry price (breakeven).'
    };
    var _erMsg = _erTip[_er] || '';
    if (!_erMsg) {
      if (_er.indexOf('STOP LOSS') === 0 || _er.indexOf('STOP_LOSS') === 0) _erMsg = 'Stop loss triggered.';
      else if (_er.indexOf('TAKE PROFIT') === 0 || _er.indexOf('TAKE_PROFIT') === 0) _erMsg = 'Take profit triggered.';
      else if (_er.indexOf('ATR') === 0) _erMsg = 'ATR-based trailing stop hit.';
    }
    r += '<td style="color:var(--text-dim);' + (_erMsg ? 'cursor:help' : '') + '"' + (_erMsg ? ' title="' + _erMsg.replace(/"/g, '&quot;') + '"' : '') + '>' + (p.exit_reason || '\u2014') + '</td>';
    r += '<td class="r" style="font-weight:700;color:' + ncTrustColor(tier) + ';cursor:help" title="' + trustTip.replace(/"/g, '&quot;') + '">' + (tier || '\u2014') + '</td>';
    r += '<td>' + fmtDuration(openTs, closeTs) + '</td>';
    r += '</tr>';
    return r;
  }

  // Build strategy historical performance lookup from closed picks
  var _ncStratPerf = {};
  closedPicks.forEach(function(p) {
    var s = p.strategy || p.signal_type || '?';
    var dir = p.direction || '?';
    var sym = p.symbol || '?';
    var pnl = getPnl(p);
    // Overall
    if (!_ncStratPerf[s]) _ncStratPerf[s] = {w:0,l:0,pnl:0,byDir:{},bySym:{}};
    _ncStratPerf[s].pnl += pnl;
    if (pnl > 0) _ncStratPerf[s].w++; else _ncStratPerf[s].l++;
    // By direction
    if (!_ncStratPerf[s].byDir[dir]) _ncStratPerf[s].byDir[dir] = {w:0,l:0,pnl:0};
    _ncStratPerf[s].byDir[dir].pnl += pnl;
    if (pnl > 0) _ncStratPerf[s].byDir[dir].w++; else _ncStratPerf[s].byDir[dir].l++;
    // By symbol+direction (key indicator)
    var sdKey = sym + '_' + dir;
    if (!_ncStratPerf[s].bySym[sdKey]) _ncStratPerf[s].bySym[sdKey] = {w:0,l:0,pnl:0};
    _ncStratPerf[s].bySym[sdKey].pnl += pnl;
    if (pnl > 0) _ncStratPerf[s].bySym[sdKey].w++; else _ncStratPerf[s].bySym[sdKey].l++;
  });

  function ncStratTooltip(strat, dir, sym) {
    var sp = _ncStratPerf[strat];
    if (!sp) return strat + ': No historical data';
    var total = sp.w + sp.l;
    var wr = total > 0 ? (sp.w / total * 100).toFixed(1) : '?';
    var tip = strat + '\\nOverall: ' + sp.w + 'W/' + sp.l + 'L (' + wr + '% WR), PnL ' + sp.pnl.toFixed(2) + '%';
    var dd = sp.byDir[dir];
    if (dd) {
      var dTotal = dd.w + dd.l;
      tip += '\\n' + dir + ' only: ' + dd.w + 'W/' + dd.l + 'L (' + (dTotal > 0 ? (dd.w/dTotal*100).toFixed(1) : '?') + '% WR)';
    }
    var sd = sp.bySym[sym + '_' + dir];
    if (sd) {
      var sdTotal = sd.w + sd.l;
      tip += '\\n' + sym + ' ' + dir + ': ' + sd.w + 'W/' + sd.l + 'L (' + (sdTotal > 0 ? (sd.w/sdTotal*100).toFixed(1) : '?') + '% WR) [KEY]';
    }
    return tip;
  }

  function renderActiveRow(p) {
    var pnl = parseFloat(p.pnl_pct || 0);
    var ageH = p.age_hours;
    var ageStr = ageH != null ? fmtDurationH(ageH) : '\u2014';
    var tier = ncGetTrust(p);
    var dupBadge = '';
    if (p._dup && p._dup_icon && p._dup_tooltip) {
      dupBadge = ' <span title="' + p._dup_tooltip.replace(/"/g, '&quot;') + '" style="cursor:help;font-size:' + (p._direction_conflict ? '13' : '12') + 'px;vertical-align:middle">' + p._dup_icon + '</span>';
    }
    if (p._cross_feed_dup) {
      dupBadge += ' <span title="Also in Smart Picks" style="cursor:help;font-size:10px;background:#a78bfa22;color:#a78bfa;border:1px solid #a78bfa55;border-radius:3px;padding:0 3px;margin-left:1px">SP</span>';
    }
    if (p.source_system === 'inverse_mutations') {
      dupBadge += ' <span class="ac-mini ac-mini-inv" style="font-size:9px;padding:0 3px;margin-left:2px" title="Inverse Mutation - reversing consistent losers">INV</span>';
    }
    var strat = p.strategy || p.signal_type || '\u2014';
    var stratTip = ncStratTooltip(strat, p.direction || '?', p.symbol || '?');

    // Confidence tooltip: explain what the number means
    var confVal = p.confidence;
    var confDisplay = '\u2014';
    var confTip = '';
    if (confVal != null) {
      if (confVal > 1) {
        confDisplay = confVal.toFixed(2) + '%';
        confTip = 'Confidence: ' + confVal.toFixed(2) + '% (scale 0-100). This is the strategy model\'s estimated probability that the trade will be profitable. Above 70% = high conviction. 50-70% = moderate. Below 50% = low conviction.';
      } else {
        confDisplay = (confVal * 100).toFixed(1) + '%';
        confTip = 'Confidence: ' + (confVal * 100).toFixed(1) + '% (raw 0-1 scale, shown as %). This is the strategy model\'s estimated win probability. Above 70% = high conviction. WARNING: Our data shows confidence 60-69% is actually the WORST bracket (35.6% WR).';
      }
    }

    // Trust tooltip
    var trustTip = tier ? ('Trust tier: ' + tier + '. PROVEN = validated track record (3+ wins). WATCH = some data, monitoring. PROBATION = recent losses. SANDBOX = new/unproven. BANNED = historically toxic.') : '';

    var r = '<tr>';
    r += '<td style="font-weight:600">' + (p.symbol || '?') + dupBadge + '</td>';
    r += '<td style="color:' + (p.direction === 'LONG' ? '#22c55e' : p.direction === 'SHORT' ? '#ef4444' : 'var(--text-dim)') + '">' + (p.direction || '\u2014') + '</td>';
    r += '<td style="color:var(--cyan);max-width:150px;overflow:hidden;text-overflow:ellipsis;cursor:help" title="' + stratTip.replace(/"/g, '&quot;') + '">' + strat + '</td>';
    r += '<td class="r">' + (p.entry_price ? parseFloat(p.entry_price).toPrecision(6) : '\u2014') + '</td>';
    r += '<td class="r" style="color:#22c55e">' + (p.take_profit ? parseFloat(p.take_profit).toPrecision(6) : '\u2014') + '</td>';
    r += '<td class="r" style="color:#ef4444">' + (p.stop_loss ? parseFloat(p.stop_loss).toPrecision(6) : '\u2014') + '</td>';
    r += '<td class="r">' + (p.current_price ? parseFloat(p.current_price).toPrecision(6) : '\u2014') + '</td>';
    r += '<td class="r" style="font-weight:700;color:' + pnlClr(pnl) + '">' + fmtP(pnl) + '</td>';
    r += '<td style="font-size:10px">' + toEST(p.timestamp) + '</td>';
    r += '<td>' + ageStr + '</td>';
    r += '<td class="r" style="cursor:help" title="' + confTip.replace(/"/g, '&quot;') + '">' + confDisplay + '</td>';
    r += '<td class="r" style="font-weight:600;color:' + ((p.score || 0) >= 50 ? '#22c55e' : (p.score || 0) >= 30 ? 'var(--yellow)' : 'var(--text-dim)') + '">' + (p.score || '\u2014') + '</td>';
    r += '<td class="r" style="font-weight:700;color:' + ncTrustColor(tier) + ';cursor:help" title="' + trustTip.replace(/"/g, '&quot;') + '">' + (tier || '\u2014') + '</td>';
    r += '</tr>';
    return r;
  }

  // ?? Sort value extractor ??
  function ncSortVal(p, col, tableType) {
    if (col === 'symbol') return (p.symbol || '').toUpperCase();
    if (col === 'dir') return (p.direction || '');
    if (col === 'strategy') return (p.strategy || p.signal_type || '').toUpperCase();
    if (col === 'entry') return parseFloat(p.entry_price || 0);
    if (col === 'tp') return parseFloat(p.take_profit || 0);
    if (col === 'sl') return parseFloat(p.stop_loss || 0);
    if (col === 'exit') return parseFloat(p.exit_price || 0);
    if (col === 'current') return parseFloat(p.current_price || 0);
    if (col === 'pnl') return tableType === 'closed' ? getPnl(p) : parseFloat(p.pnl_pct || 0);
    if (col === 'opened') return p.timestamp || '';
    if (col === 'closed') return p.closed_at || p.resolved_at || '';
    if (col === 'exit_reason') return (p.exit_reason || '');
    if (col === 'duration') return ncDurationHours(p.timestamp || '', p.closed_at || p.resolved_at || '');
    if (col === 'age') return p.age_hours != null ? p.age_hours : -1;
    if (col === 'confidence') return p.confidence != null ? p.confidence : -1;
    if (col === 'score') return p.score || 0;
    if (col === 'trust') { var t = ncGetTrust(p); return _trustTierOrder[t] != null ? _trustTierOrder[t] : -1; }
    return 0;
  }

  // ?? Sort + re-render a table ??
  function ncDoSort(tableId, data, colKey, colType, renderFn, tableType) {
    var st = _ncSortState[tableId];
    if (st.col === colKey) { st.dir *= -1; } else { st.col = colKey; st.dir = (colType === 'num' || colType === 'trust') ? -1 : 1; }
    var dir = st.dir;
    var sorted = data.slice().sort(function(a, b) {
      var va = ncSortVal(a, colKey, tableType);
      var vb = ncSortVal(b, colKey, tableType);
      if (typeof va === 'string') return dir * va.localeCompare(vb);
      return dir * ((va > vb ? 1 : va < vb ? -1 : 0));
    });
    var tbl = modal.querySelector('#' + tableId);
    if (!tbl) return;
    var tbody = tbl.querySelector('tbody');
    var rows = '';
    sorted.forEach(function(p) { rows += renderFn(p); });
    tbody.innerHTML = rows;
    tbl.querySelectorAll('th').forEach(function(th) {
      var k = th.getAttribute('data-col');
      if (k === colKey) {
        th.classList.add('nc-sort-active');
        th.querySelector('.nc-sort-arrow').textContent = dir === 1 ? '\u25B2' : '\u25BC';
      } else {
        th.classList.remove('nc-sort-active');
        th.querySelector('.nc-sort-arrow').textContent = '\u25B4';
      }
    });
  }

  // ?? Initial render + wire sort click handlers ??
  if (catClosed.length > 0) {
    var cId = 'nc-closed-' + catKey;
    ncDoSort(cId, catClosed, 'pnl', 'num', renderClosedRow, 'closed');
    modal.querySelectorAll('#' + cId + ' th').forEach(function(th) {
      th.addEventListener('click', function() {
        ncDoSort(cId, catClosed, th.getAttribute('data-col'), th.getAttribute('data-type'), renderClosedRow, 'closed');
      });
    });
  }
  if (catActive.length > 0) {
    var aId = 'nc-active-' + catKey;
    ncDoSort(aId, catActive, 'symbol', 'str', renderActiveRow, 'active');
    modal.querySelectorAll('#' + aId + ' th').forEach(function(th) {
      th.addEventListener('click', function() {
        ncDoSort(aId, catActive, th.getAttribute('data-col'), th.getAttribute('data-type'), renderActiveRow, 'active');
      });
    });
  }
}

// Helper: get asset class mini-badge for non-crypto picks
function getAcMiniBadge(pick) {
  var ac = ((pick.asset_class || '') + '').toUpperCase();
  var sym = ((pick.symbol || '') + '').toUpperCase();
  if (ac === 'CRYPTO' || ac === '') return '';
  if (ac === 'FOREX' || sym.includes('=X')) return '<span class="ac-mini ac-mini-fx" title="Forex">FX</span>';
  if (ac === 'EQUITY') return '<span class="ac-mini ac-mini-eq" title="Equity">EQ</span>';
  if (ac === 'COMMODITY') return '<span class="ac-mini ac-mini-cmd" title="Commodity">CMD</span>';
  if (ac === 'FUTURES') return '<span class="ac-mini ac-mini-fut" title="Futures">FUT</span>';
  if (ac === 'BOND') return '<span class="ac-mini ac-mini-bnd" title="Bond">BND</span>';
  if (ac === 'ETF') return '<span class="ac-mini ac-mini-etf" title="ETF">ETF</span>';
  if (pick.source_system === 'inverse_mutations') return '<span class="ac-mini ac-mini-inv" title="Inverse LOSER Strategy Mutation - reversing a historically poor strategy to capture alpha">INV</span>';
  return '<span class="ac-mini" style="background:rgba(136,136,136,0.2);color:#aaa;border:1px solid rgba(136,136,136,0.4)" title="' + ac + '">' + ac.substring(0, 3) + '</span>';
}

// ?? Populate system + asset filters ??
function populateFilters() {
  const sys = (D.systems || []).map(s => s.name).sort();
  const sel = el('f-system');
  sys.forEach(s => {
    const o = document.createElement('option');
    o.value = s; o.textContent = s.replace(/_/g, ' ');
    sel.appendChild(o);
  });

  // Populate asset dropdown from actual data
  var allPicks = [].concat(D.picks && D.picks.active || [], D.picks && D.picks.recent_closed || []);
  var assetLabels = {CRYPTO:'Crypto',EQUITY:'Equity',FOREX:'Forex',COMMODITY:'Commodity',FUTURES:'Futures',ETF:'ETF'};
  var assetSet = {};
  allPicks.forEach(function(p) {
    var ac = (p.asset_class || '').toUpperCase();
    if (ac && ac !== 'STOCK') assetSet[ac === 'STOCK' ? 'EQUITY' : ac] = true;
  });
  // Preferred order
  var assetOrder = ['CRYPTO','EQUITY','FOREX','COMMODITY','FUTURES','ETF'];
  var assetSel = el('f-asset');
  // 2026-04-06: Clear existing options first to prevent duplicates (dropdown was
  // being populated twice, causing every option to appear 2x). Keep only the "All" default.
  while (assetSel.options.length > 1) assetSel.remove(1);
  // Blocklist: asset classes that shouldn't appear in trading dropdown
  var assetBlocklist = {'SPORTS': true, 'SPORT': true, 'BETTING': true};
  assetOrder.forEach(function(k) {
    if (assetSet[k] && !assetBlocklist[k]) {
      var o = document.createElement('option');
      o.value = k; o.textContent = assetLabels[k] || k;
      assetSel.appendChild(o);
    }
  });
  // Any remaining asset classes not in the predefined order (excluding blocked)
  Object.keys(assetSet).forEach(function(k) {
    if (assetOrder.indexOf(k) === -1 && !assetBlocklist[k]) {
      var o = document.createElement('option');
      o.value = k; o.textContent = k;
      assetSel.appendChild(o);
    }
  });
}

// ?? Filtering ??
// Build set of symbols with direction conflicts (LONG+SHORT simultaneously)
const _conflictSymbols = new Set();
(function() {
  const sd = {};
  (window.DASHBOARD_DATA?.picks?.active || []).forEach(p => {
    const s = p.symbol||''; const d = p.direction||'';
    if (!sd[s]) sd[s] = new Set();
    sd[s].add(d);
  });
  Object.entries(sd).forEach(([s, dirs]) => { if (dirs.has('LONG') && dirs.has('SHORT')) _conflictSymbols.add(s); });
})();

function getFilters() {
  return {
    asset: el('f-asset').value,
    system: el('f-system').value,
    status: el('f-status').value,
    dir: el('f-dir').value,
    search: el('f-search').value.toUpperCase(),
    pnl: el('f-pnl').value,
    conf: el('f-conf').value,
    age: el('f-age').value,
    tpRem: el('f-tp-rem').value,
    sort: el('f-sort').value,
    conflicts: el('f-conflicts').value,
    timeframe: el('f-timeframe') ? el('f-timeframe').value : '',
  };
}
/** True if symbol is clearly a crypto spot/perp pair (salvage mis-tagged EQUITY rows). */
function symbolLooksLikeCryptoPair(sym) {
  var s = (sym || '').toUpperCase().replace(/[-\/_]/g, '');
  if (!s) return false;
  // Forex pairs that end in USDT/USDC (e.g. EURUSDT) are NOT crypto
  var FX_BASES = ['EUR','GBP','JPY','AUD','CAD','CHF','NZD','SEK','NOK','SGD','HKD','MXN','ZAR','TRY','INR','BRL','KRW','TWD','PLN','CZK','HUF','THB','PHP','IDR','MYR','RUB','ILS','CLP','COP','ARS','PEN'];
  for (var i = 0; i < FX_BASES.length; i++) {
    if (s.startsWith(FX_BASES[i]) && (s.endsWith('USDT') || s.endsWith('USDC') || s.endsWith('USD') || s.endsWith('BUSD'))) return false;
    if (s.endsWith(FX_BASES[i]) || s.endsWith(FX_BASES[i] + 'T')) return false;
  }
  // Also check common forex patterns: 6-char with both sides being fiat
  var FX3 = { EUR: 1, GBP: 1, USD: 1, JPY: 1, AUD: 1, CAD: 1, CHF: 1, NZD: 1 };
  var stripped = s.replace(/USDT$|USDC$|BUSD$|USD$/, '');
  if (stripped.length === 3 && FX3[stripped]) return false; // e.g. EURUSDT -> EUR -> forex
  if (s.length === 6) {
    var b = s.slice(0, 3), q = s.slice(3, 6);
    if (FX3[b] && FX3[q]) return false;
  }
  if (s.endsWith('USDT') || s.endsWith('USDC') || s.endsWith('BUSD')) return true;
  if (!s.endsWith('USD') || s.length < 6) return false;
  return true;
}
function normalizedPickAssetClass(pick) {
  var _ac = (pick.asset_class || '').toString().trim().toUpperCase();
  if (_ac === 'STOCK') _ac = 'EQUITY';
  return _ac;
}
function pickMatchesAssetFilter(pick, wantAsset) {
  if (!wantAsset) return true;
  var want = wantAsset.toString().toUpperCase();
  var _ac = normalizedPickAssetClass(pick);
  // If asset_class is explicitly set and not empty, trust it over symbol heuristic
  if (_ac && _ac !== 'UNKNOWN' && _ac !== '') {
    if (want === 'CRYPTO') return _ac === 'CRYPTO' || _ac === 'MEMECOIN';
    return _ac === want;
  }
  // Fallback: no asset_class set, use symbol heuristic
  if (want === 'CRYPTO') return symbolLooksLikeCryptoPair(pick.symbol || '');
  return false;
}
function matchFilter(pick, f) {
  if (_smartPickState.active && _smartPickState.keySet && !_smartPickState.keySet.has(smartPickKey(pick)) && !_smartPickState.keySet.has(smartPickLooseKey(pick))) return false;
  if (f.timeframe && (pick.trade_timeframe||'').toUpperCase() !== f.timeframe) return false;
  if (f.asset && !pickMatchesAssetFilter(pick, f.asset)) return false;
  if (f.system && pick.source_system !== f.system) return false;
  if (f.status && pick.status !== f.status) return false;
  if (f.dir && pick.direction !== f.dir) return false;
  if (f.search && !(pick.symbol||'').toUpperCase().includes(f.search) && !(pick.strategy||'').toUpperCase().includes(f.search)) return false;
  // Advanced filters
  const pnl = pick.pnl_pct || 0;
  if (f.pnl === 'pos' && pnl <= 0) return false;
  if (f.pnl === 'neg' && pnl >= 0) return false;
  if (f.pnl === 'gt5' && pnl <= 5) return false;
  if (f.pnl === 'gt10' && pnl <= 10) return false;
  if (f.conf && (pick.confidence || 0) < parseFloat(f.conf)) return false;
  if (f.age) { if (pick.age_hours == null || pick.age_hours > parseFloat(f.age)) return false; }
  if (f.tpRem) { if (pick.tp_remaining_pct == null || pick.tp_remaining_pct > parseFloat(f.tpRem)) return false; }
  // Conflict filter
  if (f.conflicts === 'no-conflict' && _conflictSymbols.has(pick.symbol)) return false;
  if (f.conflicts === 'conflict-only' && !_conflictSymbols.has(pick.symbol)) return false;
  return true;
}

// ?? Strategy name normalization for resilient matching ??
function normalizeStrategyName(name) {
  if (!name) return '';
  return name.toLowerCase().replace(/[_\-\s]+/g, '').trim();
}

// Align with audit_trail/dashboard_generator._STRATEGY_BT_ALIAS_TO_CANONICAL
const LEADERBOARD_STRATEGY_ALIASES = {
  // Bollinger Mean Reversion — 3 variants merge into canonical name
  mean_reversion_bollinger: 'MeanReversionBB',
  bollinger_mean_reversion_survivor: 'MeanReversionBB',
  mean_reversion_bb: 'MeanReversionBB',
  meanreversionbb: 'MeanReversionBB',
  // Connors RSI2 — scanner and forex variants
  multi_asset_futures_connors_rsi2: 'connors_rsi2_scanner',
  connors_rsi2: 'connors_rsi2_scanner',
  // TODO: confirm whether forex_rsi2_mean_reversion shares the same signal logic as
  // connors_rsi2_scanner before merging track records. Check closed-pick WR/PF for both.
  // 'forex_rsi2_mean_reversion': 'connors_rsi2_scanner',  // DISABLED pending audit
  // Keltner compression/expansion variants
  crypto_keltner_compression_expansion_v1: 'keltner_compression_expansion',
  hoffman_keltner_expansion: 'keltner_compression_expansion',
};

// Resolve strategy name to canonical form for track record merging.
// Used by: leaderboard aggregation, strongSignals key construction.
// Main table track stats come from Python pipeline (STRATEGY_TRACK_ALIASES in config.py).
function _resolveStrategyAlias(name) {
  return LEADERBOARD_STRATEGY_ALIASES[name] || name;
}

function leaderboardKeysFromPick(pick) {
  const out = [];
  const seen = new Set();
  function add(x) {
    if (!x || seen.has(x)) return;
    seen.add(x);
    out.push(x);
  }
  if (pick && pick.strategy) add(String(pick.strategy));
  const idStr = pick && pick.id != null ? String(pick.id) : '';
  const idx = idStr.indexOf('::');
  if (idx > 0) {
    const prefix = idStr.slice(0, idx).trim();
    if (/^[A-Za-z][A-Za-z0-9_]*$/.test(prefix)) add(prefix);
  }
  out.slice().forEach(function (k) {
    const a = LEADERBOARD_STRATEGY_ALIASES[k];
    if (a) add(a);
  });
  return out;
}
function resolveLeaderboardRow(stratName, lookup, pick) {
  // Prefer the collision-safe (source_system, strategy) row so picks from
  // two different feeder systems sharing a strategy tag don't cross-
  // contaminate their tooltip metrics. Falls back to legacy name-keyed
  // lookup for rows that have no source_system (e.g. merged BT data).
  const bySysStrat = (lookup && lookup.__bySysStrat__) || {};
  if (pick && pick.source_system && pick.strategy) {
    const composite = String(pick.source_system) + '::' + String(pick.strategy);
    if (bySysStrat[composite]) return bySysStrat[composite];
  }
  if (pick) {
    for (const k of leaderboardKeysFromPick(pick)) {
      let row = lookup[k];
      if (!row && k) row = lookup[normalizeStrategyName(k)];
      if (row) return row;
    }
  }
  if (stratName) {
    let row = lookup[stratName];
    if (!row) row = lookup[normalizeStrategyName(stratName)];
    if (row) return row;
  }
  return null;
}

// ?? Build history summary map from closed trades (fallback for tooltips) ??
function getStrategyHistorySummaryMap() {
  const map = {};
  const closed = D.picks?.recent_closed || [];
  // Group by normalized strategy name
  const groups = {};
  closed.forEach(p => {
    const strat = p.strategy || p.signal_type || '';
    if (!strat) return;
    const key = normalizeStrategyName(strat);
    if (!groups[key]) groups[key] = [];
    groups[key].push(p);
  });
  // Compute stats for each group
  Object.entries(groups).forEach(([key, trades]) => {
    const wins = trades.filter(p => (p.pnl_pct || 0) > 0).length;
    const losses = trades.filter(p => (p.pnl_pct || 0) < 0).length;
    const flat = trades.filter(p => (p.pnl_pct || 0) === 0).length;
    const totalPnl = trades.reduce((sum, p) => sum + (p.pnl_pct || 0), 0);
    const avgPnl = trades.length > 0 ? totalPnl / trades.length : 0;
    const wr = trades.length > 0 ? (wins / trades.length) * 100 : 0;
    map[key] = {
      trades: trades.length,
      wins,
      losses,
      flat,
      winRate: wr,
      totalPnl,
      avgPnl,
      // Store raw names for display
      rawNames: [...new Set(trades.map(p => p.strategy || p.signal_type || ''))]
    };
  });
  return map;
}

// ?? Strategy History Modal ??
let _historyPageSize = 20;
function showStratHistory(strategy, system) {
  const modal = el('strat-history-modal');
  const title = el('strat-history-title');
  const stats = el('strat-history-stats');
  const body = el('strat-history-body');
  const more = el('strat-history-more');

  // Normalize search key for resilient matching
  const searchKey = strategy ? normalizeStrategyName(strategy) : null;

  // Find all closed trades for this strategy (or system if strategy is empty)
  // Uses normalized comparison and also checks signal_type fallback
  let trades = (D.picks?.recent_closed || []).filter(p => {
    if (strategy) {
      const pStrat = p.strategy || '';
      const pSig = p.signal_type || '';
      return normalizeStrategyName(pStrat) === searchKey ||
             normalizeStrategyName(pSig) === searchKey;
    }
    if (system) return p.source_system === system;
    return false;
  });

  // Sort by timestamp descending
  trades.sort((a, b) => (b.timestamp || '').localeCompare(a.timestamp || ''));

  title.textContent = strategy || system || 'Strategy History';

  // Compute stats
  const tradeStats = computeOutcomeStats(trades, { getPnl: p => Number(p?.pnl_pct || 0) });
  const wins = tradeStats.wins;
  const losses = tradeStats.losses;
  const flat = tradeStats.flat;
  const totalPnl = tradeStats.totalPnl;
  const wr = tradeStats.resolved > 0 && tradeStats.winRate != null ? tradeStats.winRate.toFixed(1) : '-';
  const winPnl = tradeStats.winPnl;
  const lossPnl = tradeStats.lossPnl;
  const pf = lossPnl > 0 ? (winPnl / lossPnl).toFixed(2) : '-';

  stats.innerHTML = `
    <span style="color:var(--text)"><b>${trades.length}</b> closed trades</span> &bull;
    <span>WR: <b style="color:${parseFloat(wr)>=50?'var(--green)':'var(--red)'}">${wr}%</b></span> &bull;
    <span>W/L/F: <b style="color:var(--green)">${wins}</b>/<b style="color:var(--red)">${losses}</b>/<b style="color:var(--text-dim)">${flat}</b></span> &bull;
    <span>PF: <b>${pf}</b></span> &bull;
    <span>Total PnL: <b class="${totalPnl>=0?'pnl-pos':'pnl-neg'}">${totalPnl>=0?'+':''}${totalPnl.toFixed(2)}%</b></span>
  `;

  // Render paginated trades
  let shown = 0;
  function renderPage() {
    const page = trades.slice(shown, shown + _historyPageSize);
    if (shown === 0) body.innerHTML = '';
    if (!page.length && shown === 0) {
      body.innerHTML = '<div style="color:var(--text-dim);padding:20px;text-align:center">No closed trades found for this strategy in the dashboard data.<br><span style="font-size:11px">Note: Only the most recent 2,000 closed trades are loaded.</span></div>';
      more.innerHTML = '';
      return;
    }
    const rows = page.map(t => {
      const pnl = t.pnl_pct || 0;
      const cls = pnl > 0 ? 'pnl-pos' : pnl < 0 ? 'pnl-neg' : '';
      const icon = pnl > 0 ? '&#x2705;' : '&#x274c;';
      return `<tr>
        <td>${icon}</td>
        <td>${t.symbol||'-'}</td>
        <td>${t.direction||'-'}</td>
        <td class="num ${cls}" style="font-weight:600">${fmtPct(pnl)}</td>
        <td>${t.exit_reason||'-'}</td>
        <td class="num">${t.entry_price ? Number(t.entry_price).toPrecision(6) : '-'}</td>
        <td style="font-size:11px;white-space:nowrap">${toEST(t.timestamp)}</td>
        <td style="font-size:11px;color:var(--text-dim)">${sysLinks[t.source_system] ? `<a href="${sysLinks[t.source_system]}" target="_blank" style="color:var(--cyan)">${(t.source_system||'').replace(/_/g,' ')}</a>` : (t.source_system||'').replace(/_/g,' ')}</td>
      </tr>`;
    }).join('');

    const table = `<table class="data-table"><thead><tr>
      <th></th><th>Symbol</th><th>Dir</th><th>PnL%</th><th>Exit</th><th>Entry</th><th>Time</th><th>System</th>
    </tr></thead><tbody>${rows}</tbody></table>`;

    if (shown === 0) {
      body.innerHTML = table;
    } else {
      // Append rows to existing table
      body.querySelector('tbody').insertAdjacentHTML('beforeend', rows);
    }
    shown += page.length;

    if (shown < trades.length) {
      more.innerHTML = `<button onclick="this.parentElement._loadMore()" style="background:var(--card);color:var(--cyan);border:1px solid var(--cyan);border-radius:6px;padding:6px 16px;cursor:pointer;font-size:12px">Show more (${trades.length - shown} remaining)</button>`;
      more._loadMore = renderPage;
    } else {
      more.innerHTML = shown > 0 ? `<span style="color:var(--text-dim);font-size:11px">Showing all ${shown} trades</span>` : '';
    }
  }

  renderPage();
  modal.style.display = 'block';
  // Close on Escape
  modal.onclick = (e) => { if (e.target === modal) modal.style.display = 'none'; };
}

// ?? Sorting ??
let sortCol = 'score', sortAsc = false;
function sortPicks(picks, col) {
  if (!col) return picks;
  return [...picks].sort((a, b) => {
    let va = a[col], vb = b[col];
    if (typeof va === 'number' && typeof vb === 'number') return sortAsc ? va - vb : vb - va;
    va = String(va||''); vb = String(vb||'');
    return sortAsc ? va.localeCompare(vb) : vb.localeCompare(va);
  });
}
function advancedSort(picks, sortKey) {
  if (!sortKey) return picks;
  const [field, dir] = sortKey.split('_desc').length > 1 ? [sortKey.replace('_desc',''), 'desc']
    : sortKey.split('_asc').length > 1 ? [sortKey.replace('_asc',''), 'asc'] : [sortKey, 'asc'];
  return [...picks].sort((a, b) => {
    const va = a[field] ?? (dir === 'asc' ? Infinity : -Infinity);
    const vb = b[field] ?? (dir === 'asc' ? Infinity : -Infinity);
    return dir === 'asc' ? va - vb : vb - va;
  });
}

// ?? Timestamp ? EST formatter ??
function toEST(ts) {
  if (!ts) return '-';
  try {
    // Strip timezone abbreviations that Date() can't parse and replace with UTC offsets
    const tzOffsets = {EST:'-05:00',EDT:'-04:00',UTC:'+00:00',GMT:'+00:00',PST:'-08:00',PDT:'-07:00',CST:'-06:00',CDT:'-05:00'};
    let clean = String(ts).trim();
    for (const [abbr, off] of Object.entries(tzOffsets)) {
      if (clean.endsWith(' ' + abbr)) { clean = clean.slice(0, -abbr.length - 1) + off; break; }
    }
    // Timestamps without timezone info are UTC - append Z so browser doesn't treat as local
    if (!/[Z+-]\d{2}:?\d{2}$/.test(clean) && !clean.endsWith('Z')) clean += 'Z';
    const d = new Date(clean);
    if (isNaN(d)) return ts;
    return d.toLocaleString('en-US', { timeZone: 'America/New_York', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', hour12: true });
  } catch { return ts; }
}

// ?? Strategy performance lookup (from leaderboard) ??
// Collision-safe dual map (Agent F, follow-up to PR #160):
//   * Legacy name-keyed entries (rows with no source_system) go into `map`.
//   * Per-(source_system, strategy) rows go into `map.__bySysStrat__` keyed
//     as "sys::strat". `resolveLeaderboardRow` prefers the composite lookup
//     when a pick has a source_system, so two feeder systems sharing a
//     strategy tag get their own independent tooltip metrics.
function buildStratLookup() {
  const map = {};
  const bySysStrat = {};
  (D.leaderboard || []).forEach(r => {
    if (!r.strategy) return;
    const src = (r.source_system || '').trim();
    if (src) {
      bySysStrat[src + '::' + r.strategy] = r;
      return; // don't clobber legacy name-key with per-system row
    }
    // Index by both raw and normalized keys for resilient lookup
    map[r.strategy] = r;
    map[normalizeStrategyName(r.strategy)] = r;
  });
  map.__bySysStrat__ = bySysStrat;
  return map;
}
function stratTooltipHtml(stratName, lookup, pick) {
  // Resolve row using display strategy, pick id prefix (::), and aliases (matches generator)
  let r = resolveLeaderboardRow(stratName, lookup, pick);

  // Get history fallback data from closed trades
  const histMap = getStrategyHistorySummaryMap();
  const hist = stratName ? histMap[normalizeStrategyName(stratName)] : null;

  const display = (stratName || '\u2014').replace(/_/g, ' ');

  // If no leaderboard row but we have history, show history fallback
  if (!r) {
    let h = '<span class="strat-tip-wrap">' + display + '<div class="strat-tip"><div class="tip-title">' + display + '</div>';
    if (hist && hist.trades > 0) {
      const wrColor = hist.winRate >= 50 ? 'var(--green)' : hist.winRate >= 40 ? 'var(--yellow)' : 'var(--red)';
      const pnlColor = hist.totalPnl >= 0 ? 'var(--green)' : 'var(--red)';
      h += '<div class="tip-row"><span class="tip-label">History Trades</span><span class="tip-val">' + hist.trades + '</span></div>';
      h += '<div class="tip-row"><span class="tip-label">History Win Rate</span><span class="tip-val" style="color:' + wrColor + '">' + Math.min(hist.winRate, 100).toFixed(1) + '%</span></div>';
      h += '<div class="tip-row"><span class="tip-label">History Total PnL</span><span class="tip-val" style="color:' + pnlColor + '">' + (hist.totalPnl >= 0 ? '+' : '') + hist.totalPnl.toFixed(2) + '%</span></div>';
      h += '<div class="tip-row"><span class="tip-label">Avg PnL/Trade</span><span class="tip-val">' + (hist.avgPnl >= 0 ? '+' : '') + hist.avgPnl.toFixed(2) + '%</span></div>';
      h += '<div class="tip-row"><span class="tip-label">W / L / F</span><span class="tip-val">' + hist.wins + ' / ' + hist.losses + ' / ' + hist.flat + '</span></div>';
      h += '<div class="tip-divider"></div>';
      h += '<div style="font-size:11px;color:var(--text-dim)">No leaderboard data yet. Showing closed trade history.</div>';
    } else {
      h += '<div class="tip-no-data">No backtest or forward data in leaderboard yet.<br><span style="font-size:11px;color:var(--text-dim)">Strategy may be new or from a system not yet integrated into the leaderboard.</span></div>';
    }
    h += '</div></span>';
    return h;
  }
  const vc = {SURVIVOR:'var(--green)',PROMISING:'var(--blue)',MARGINAL:'var(--yellow)',ELIMINATED:'var(--red)'}[r.bt_verdict] || 'var(--text-dim)';
  function row(l,v,c){ return '<div class="tip-row"><span class="tip-label">'+l+'</span><span class="tip-val"'+(c?' style="color:'+c+'"':'')+'>'+v+'</span></div>'; }
  let h = '<span class="strat-tip-wrap">' + display + '<div class="strat-tip"><div class="tip-title">' + display + '</div>';
  if (pick && r.strategy && stratName && normalizeStrategyName(r.strategy) !== normalizeStrategyName(stratName)) {
    const canon = String(r.strategy).replace(/_/g, ' ');
    h += '<div style="font-size:10px;color:var(--text-dim);margin-bottom:6px;line-height:1.35">BT/FWD stats from leaderboard key <b style="color:var(--cyan)">' + canon + '</b> (pick id / alias matched).</div>';
  }
  if (r.bt_verdict) h += row('Verdict','<span style="color:'+vc+';font-weight:700">'+r.bt_verdict+'</span>');
  if (r.portfolio_type) h += row('Type', r.portfolio_type);
  if (r.fwd_trades > 0) {
    h += '<div class="tip-divider"></div>';
    h += row('Forward Trades', r.fwd_trades);
    h += row('Forward Win Rate', r.fwd_wr!=null ? fmt(Math.min(r.fwd_wr, 100))+'%' : '\u2014', r.fwd_wr>=50?'var(--green)':r.fwd_wr>=40?'var(--yellow)':'var(--red)');
    h += row('Forward PnL', r.fwd_total_pnl ? (r.fwd_total_pnl>0?'+':'')+fmt(r.fwd_total_pnl,2)+'%' : '\u2014', r.fwd_total_pnl>0?'var(--green)':'var(--red)');
    h += row('Avg PnL/Trade', r.fwd_avg_pnl ? (r.fwd_avg_pnl>0?'+':'')+fmt(r.fwd_avg_pnl,2)+'%' : '\u2014');
    h += row('W / L', (r.fwd_wins||0)+' / '+(r.fwd_losses||0));
    if (r.omega_ratio!=null) h += row('Omega Ratio', fmt(r.omega_ratio,2), r.omega_ratio>=2?'var(--green)':r.omega_ratio>=1?'var(--yellow)':'var(--red)');
    if (r.tail_ratio!=null) h += row('Tail Ratio', fmt(r.tail_ratio,2), r.tail_ratio>=1?'var(--green)':'var(--red)');
  }
  if (r.bt_trades > 0) {
    h += '<div class="tip-divider"></div>';
    h += row('Backtest Trades', r.bt_trades);
    h += row('Backtest WR', r.bt_wr!=null ? fmt(Math.min(r.bt_wr, 100))+'%' : '\u2014', r.bt_wr>=55?'var(--green)':r.bt_wr>=45?'var(--yellow)':'var(--red)');
    h += row('Backtest Sharpe', r.bt_sharpe!=null ? fmt(r.bt_sharpe,2) : '\u2014', r.bt_sharpe>1.5?'var(--green)':r.bt_sharpe>0?'var(--yellow)':'var(--red)');
    if (r.bt_pf!=null) h += row('Profit Factor', fmt(r.bt_pf,2));
    if (r.bt_return!=null) h += row('Backtest Return', (r.bt_return>0?'+':'')+fmt(r.bt_return,1)+'%');
  }
  if (r.decay!=null) { h += '<div class="tip-divider"></div>'; h += row('BT\u2192FWD Decay', (r.decay>=0?'+':'')+fmt(r.decay,1)+'%', r.decay>=0?'var(--green)':'var(--red)'); }
  if (r.active_picks>0) h += row('Active Picks', r.active_picks);

  // Append history summary from closed trades (if available and different from forward data)
  if (hist && hist.trades > 0 && hist.trades !== r.fwd_trades) {
    h += '<div class="tip-divider"></div>';
    h += '<div style="font-size:10px;color:var(--text-dim);margin-bottom:4px">Recent Closed History</div>';
    const histWrColor = hist.winRate >= 50 ? 'var(--green)' : hist.winRate >= 40 ? 'var(--yellow)' : 'var(--red)';
    const histPnlColor = hist.totalPnl >= 0 ? 'var(--green)' : 'var(--red)';
    h += row('History Trades', hist.trades);
    h += row('History Win Rate', Math.min(hist.winRate, 100).toFixed(1) + '%', histWrColor);
    h += row('History Total PnL', (hist.totalPnl >= 0 ? '+' : '') + hist.totalPnl.toFixed(2) + '%', histPnlColor);
  }

  h += '</div></span>';
  return h;
}

// ?? Price position gauge ??
function priceGauge(pick) {
  const entry = parseFloat(pick.entry_price);
  const tp = parseFloat(pick.take_profit);
  const sl = parseFloat(pick.stop_loss);
  if (!entry || !tp || !sl || tp === sl) return '<td>-</td>';
  // Current price approximation: use entry adjusted by pnl_pct, or entry if no pnl
  const pnl = parseFloat(pick.pnl_pct) || 0;
  // If no performance change (pnl ~ 0), avoid showing a misleading gauge
  if (Math.abs(pnl) < 0.01) return '<td>-</td>';
  const isLong = (pick.direction || '').toUpperCase().includes('LONG');
  const current = isLong ? entry * (1 + pnl / 100) : entry * (1 - pnl / 100);
  // Normalize position: 0% = SL, 100% = TP
  const range = Math.abs(tp - sl);
  let pct;
  if (isLong) {
    pct = (current - sl) / (tp - sl) * 100;
  } else {
    pct = (sl - current) / (sl - tp) * 100;
  }
  pct = Math.max(0, Math.min(100, pct));
  // Entry position on the gauge
  let entryPct;
  if (isLong) {
    entryPct = (entry - sl) / (tp - sl) * 100;
  } else {
    entryPct = (sl - entry) / (sl - tp) * 100;
  }
  entryPct = Math.max(0, Math.min(100, entryPct));
  const markerColor = pct >= entryPct ? 'var(--green)' : 'var(--red)';
  const pctLabel = pct.toFixed(0) + '%';
  return `<td><div class="price-gauge"><div class="price-gauge-bar"><div class="price-gauge-entry" style="left:${entryPct}%"></div><div class="price-gauge-marker" style="left:${Math.max(0,Math.min(100,pct))}%;background:${markerColor}"></div></div><span class="price-gauge-label">${pctLabel}</span></div></td>`;
}

// ?? Column header tooltips ??
const colTips = {
  'symbol': 'Trading pair / ticker symbol (e.g. BTCUSDT, EURUSD). Across 1000+ closed trades: BTC and XRP are the most profitable symbols. ETH has mixed results (good for Keltner, bad for RSI recovery). AVAX works well for short trades.',
  'direction': 'LONG = expecting price rise. SHORT = expecting price drop. DATA INSIGHT (Mar 15 2026): LONGs are 93.5% WR with +1.90% median in the current regime. SHORTs are 27.8% WR - only GALA SHORT and specialized Alpha Engine shorts are working.',
  'asset_class': 'Asset type: CRYPTO, FOREX, or EQUITY. INSIGHT: Crypto has the most data (73+ picks tracked). Forex strategies are mostly failing (0% WR on London Breakout, seasonal rotation). Equity picks (SPY, QQQ) are marginal.',
  'source_system': 'Which trading engine generated this pick. PROVEN SYSTEMS: battleground (62.3% WR, 239 trades, +$586), deep_value_engine (100% WR, 11 trades, +$751). FAILING: crypto_winners (0% WR), luxalgo_filters (39.6% WR on 91 trades - below breakeven, SHORT-biased), kimi_live_signals (0% WR, 3 trades).',
  'strategy': 'Strategy algorithm name. Look for the insight badge next to it: gold star = statistically proven edge (walk-forward validated), red skull = 0% WR dead strategy, orange warning = overfit risk or KIMI solo. Hover the badge for details with trade counts and win rates.',
  'trade_timeframe': 'TF = Trade timeframe / expected hold period. S=Scalp (<4h), I=Intraday (4-24h), W=Swing (1-7d), P=Position (7d+). INSIGHT: A SCALP short and SWING long on the same symbol are NOT conflicts - they can coexist on different time horizons. The conflict checker now accounts for this.',
  'entry_price': 'Entry = Price at which the position was opened. INSIGHT: Entry timing matters more than direction. Our data shows identical strategies winning at lower entries and losing at higher entries (Rule 6 in conflict lessons).',
  'take_profit': 'TP = Target price for profit-taking. Trade closes automatically when hit. INSIGHT: Tight TPs (2-3%) capture more wins but smaller gains. Wide TPs (5-8%) hit less often but capture bigger moves. The Keltner strategies use tight TPs and win 64-66% of the time.',
  'stop_loss': 'SL = Maximum acceptable loss. Auto-closes to limit downside. INSIGHT: KIMI strategies have 3.4x more SL hits than TP hits (141 SL vs 42 TP across 265 trades). The Keltner strategies have much better TP/SL balance.',
  'entry_type': 'LIMIT = waiting at specific price for better fill (may not fill). MARKET = immediate execution at current price. LIMIT orders reduce slippage but risk missing fast-moving entries.',
  'tp_remaining_pct': 'TP Rem% = How far price still needs to travel to hit Take Profit. Lower = closer to winning. 0% = at TP. INSIGHT: Picks that reach <20% TP remaining have historically closed profitably 78% of the time.',
  'sl_remaining_pct': 'SL Buffer% = Safety margin before Stop Loss triggers. Higher = more room. INSIGHT: When this drops below 20%, the pick is in danger. Consider whether the thesis still holds.',
  '_livePrice': 'Price = Current live market price from Binance/CoinGecko. Updates every 30s. Cyan text indicates a live price is available.',
  '_pos_status': 'POS = Position status. WINNING/LOSING = current PnL direction. TP HIT = price reached take-profit target. SL HIT = price reached stop-loss. OPEN = no live price data yet.',
  'pnl_pct': 'PnL% = Unrealized profit/loss. INSIGHT: The overall system has +0.30% avg PnL across 200 consensus picks. Battleground strategies average +0.48%. If a pick is >-2%, the stop loss will likely handle it.',
  'confidence': 'Conf = Strategy signal confidence (0.0-1.0). WARNING: Analysis of 4,578 closed trades shows confidence is NOT predictive. Conf>=0.9 has 40% WR with -6.84% avg PnL. Use the Score column and insight badges instead - they incorporate forward-test data. INDUSTRY NOTE: Per evaluation framework, WR 40-70% is healthy range; >80% WR suggests curve-fitting. Confidence alone fails Criterion 2 (Statistical Robustness).',
  'age_hours': 'Age = Hours since signal generation. INSIGHT: Picks younger than 4h are freshest. After 48h, stale picks are auto-hidden unless they have significant PnL (>1%). Rule 1: Recency beats count - a fresh 2-system signal > a stale 42-system signal.',
  'price_position': 'Price Pos = Visual SL-to-TP gauge. Red (left) = near stop loss. Green (right) = near take profit. White dot = current price. Cyan line = entry. Asymmetric if R:R is not 1:1.',
  'timestamp': 'When the signal was generated (auto-converts to Eastern Time). Older signals may have moved significantly from entry.',
  'exit_reason': 'Why the trade closed: TP = profit target hit (avg +5.76% on KIMI, +0.5-2% on battleground). SL = stop loss hit (avg -4.83% on KIMI, -1% on battleground). TIME = max hold period expired (typically breakeven).',
  'score': 'Score (0-120) = How good is this pick? 100+ = SUPER PICK (rare, all signals aligned, highest conviction). 70-99 = A (excellent). 55-69 = B (good). 40-54 = C (decent). <40 = risky/avoid. Scores above 100 require: proven strategy + tight R:R + high confidence + track record. SAFETY TAG: SAFE = strategy has >65% WR on this symbol+direction. LIKELY = >55% WR with 20+ trades. RISKY = <40% WR history.',
  'rr_ratio': 'R:R = Reward / Risk. Distance to TP / Distance to SL. INSIGHT: The proven Keltner strategies average R:R of 1.3-1.8. Picks with R:R < 1.0 have negative expectancy even at 50% WR. Look for R:R >= 1.3 combined with a gold insight badge.',
  'bt_win_rate': 'BT WR% = Backtest win rate from historical data. WARNING: Backtest WR can be misleading - drawdown_recovery_rsi shows 100% backtest WR but collapsed to 16.7% in walk-forward testing. Always check the insight badge for forward-test validation.',
  'bt_profit_factor': 'BT PF = Backtest Profit Factor (gross wins / gross losses). Industry benchmarks: PF >1.2 minimum viable, >1.5 good, >2.0+ excellent. CAUTION: High backtest PF without forward validation may indicate overfitting (Criterion 4: Out-of-Sample). The proven Keltner strategies have PF 2.5-4.3 in BOTH backtest and forward testing.',
  'recent_pnl': 'Recent PnL% = Sum of last 10 closed trades for this strategy. Click to see trade history. INSIGHT: Strategies with positive recent PnL AND gold insight badges are the highest-conviction picks.',
  'recent_max_dd': 'Recent Max DD% = Worst drawdown in last 10 trades. Lower = smoother returns. INSIGHT: The best battleground strategies have <5% max DD. Anything >10% indicates the strategy may be breaking down.',
  'rsi_at_entry': 'RSI-14 at signal time. Crypto: bulk-filled from Binance 1h klines (RSI-14 1H). Non-crypto (forex/equity/commodity/ETF/futures): bulk-filled from yfinance 3mo daily bars (RSI-14 1D). Forex spot often lacks volume so VOL stays blank. Browser lazy-fill only for Binance USDT/USDC.',
  'volume_ratio': 'Current volume vs ~20-period average (>2 = strong). Crypto: filled from Binance 1h klines. Non-crypto: filled from yfinance daily bars (forex spot often has no volume data). Otherwise must come from the pick payload.',
  'regime_at_entry': 'Market regime when pick was generated. BULL = favor longs, BEAR = favor shorts (81% of longs lose in bear). CHOP = reduce size.',
  '_ic_regime': 'REGIME MATCH (IC=0.190) - #1 winner predictor. Green check = pick direction matches current market regime (LONG in bull, SHORT in bear). Red X = misaligned. Based on IC analysis of 1,927 picks.',
  '_ic_track': 'TRACK RECORD (IC=0.173) - #2 winner predictor. Bold = symbol-specific WR (3+ resolved closes on this strategy+symbol). Italic = strategy-wide WR from strat_fwd_wr or the same forward_wr fallback as the FWD WR column. When symbol history is thin (e.g. EURJPY=X), Track often matches FWD WR by design. Green >=55%, Yellow 45-55%, Red <45%.',
  '_ic_htf': 'HTF ALIGNMENT (IC=0.160) - #4 winner predictor. Shows higher-timeframe bias confirmation. Arrow up = HTF bullish, Arrow down = HTF bearish, Dash = neutral/unknown.',
  '_ic_strong': 'STRONG SIGNAL (star) - Loaded from same-origin /audit/data/strong_signals.json when deployed, else GitHub mirror. Strategy column "Strong" uses the same map or pick.strong / pick.strong_signal. Separate from green STRONG insight badge (consensus + forward WR).',
  'antigravity_score': 'ANTIGRAVITY SCORE (0-100) - Institutional-grade safety metric. 80+ = SAFE (Institutional Buy), 60-79 = PROBABLE (Confirmed), 40-59 = SPECULATIVE, <40 = AVOID. Incorporates ML confidence (80+) and Whale Intensity (60+).',
};

// ?? Meme / high-volatility coin warning ??
const _MEME_COINS = new Set([
  'DOGEUSDT','SHIBUSDT','PEPEUSDT','FLOKIUSDT','WIFUSDT','BONKUSDT','BOMEUSDT',
  'MEMEUSDT','MYROUSDT','TURTLEUSDT','COQIUSDT','WENUUSDT','BRETTUSDT','MOGUSD?',
  'BABYDOGEUSDT','ELONUSDT','SAMOUSDT','CATEUSDT','NEIROUSDT','ACTUSDT',
  'DOGE','SHIB','PEPE','FLOKI','WIF','BONK','BOME','MEME','BRETT','BABYDOGE',
]);
function isMeme(symbol) {
  const s = (symbol||'').replace(/-/g,'').replace(/\//g,'').toUpperCase();
  if (_MEME_COINS.has(s)) return true;
  // Also check without trailing USDT/USD
  const base = s.replace(/USDT$|USD$|BUSD$/,'');
  return _MEME_COINS.has(base) || _MEME_COINS.has(base + 'USDT');
}

// ?? Picks table ??
const numCols = new Set(['entry_price','take_profit','stop_loss','confidence','rsi_at_entry','volume_ratio','pnl_pct','tp_remaining_pct','sl_remaining_pct','age_hours','rr_ratio','max_safe_leverage','score','bt_win_rate','bt_profit_factor','recent_pnl','recent_max_dd','_livePrice','_ic_track','strat_fwd_wr','strat_fwd_trades','verified_edge']);
var _picksPageSize = 100; // Render 100 rows initially, "Load More" for rest (mobile perf)
var _picksFullData = null;
var _picksFullCols = null;
function picksTable(picks, cols) {
  if (!picks.length) return '<div class="empty-state">No picks match the current filters.</div>';
  _picksFullData = picks;
  _picksFullCols = cols;
  var displayPicks = picks.length > _picksPageSize ? picks.slice(0, _picksPageSize) : picks;
  var loadMoreBtn = picks.length > _picksPageSize
    ? '<div style="text-align:center;padding:12px"><button onclick="loadAllPicks()" style="background:#3b82f6;color:#fff;border:none;border-radius:6px;padding:10px 24px;font-weight:700;cursor:pointer;font-size:14px">Load All ' + picks.length + ' Picks (' + (picks.length - _picksPageSize) + ' more)</button></div>'
    : '';
  return _picksTableInner(displayPicks, cols) + loadMoreBtn;
  }
function loadAllPicks() {
  if (!_picksFullData || !_picksFullCols) return;
  _picksPageSize = 99999;
  var container = document.getElementById('tab-active');
  if (container) {
    var tables = container.querySelectorAll('table');
    if (tables.length) {
      var lastTable = tables[tables.length - 1];
      var parent = lastTable.parentNode;
      var tmp = document.createElement('div');
      tmp.innerHTML = _picksTableInner(_picksFullData, _picksFullCols);
      parent.replaceChild(tmp.firstElementChild, lastTable);
      var btn = parent.querySelector('button[onclick="loadAllPicks()"]');
      if (btn) btn.parentNode.remove();
    }
  }
}
function _picksTableInner(picks, cols) {
  const stratLookup = buildStratLookup();
  const hdrs = cols.map(c => {
    const tip = colTips[c.key];
    const cls = [numCols.has(c.key) ? 'num' : '', tip ? 'col-tip' : ''].filter(Boolean).join(' ');
    const attrs = [`data-col="${c.key}"`];
    if (cls) attrs.push(`class="${cls}"`);
    if (tip) attrs.push(`data-tip="${tip}"`);
    return `<th ${attrs.join(' ')}>${c.label}</th>`;
  }).join('');
  const rows = picks.map(p => {
    const tds = cols.map(c => {
      const v = p[c.key];
      if (c.key === 'symbol') {
        // Use absolute URL and lower?case symbol for navigation
        const url = `https://findtorontoevents.ca/symbol/${encodeURIComponent(v.toLowerCase())}`;
        const memeWarn = isMeme(v) ? ' <span title="Meme coin - high volatility, wider swings, less predictable. Use tighter position sizing." style="cursor:help;font-size:10px;background:#f59e0b22;color:#f59e0b;border:1px solid #f59e0b55;border-radius:3px;padding:0 3px;margin-left:2px;white-space:nowrap">MEME</span>' : '';
        
        const assetTip = `Asset Class: ${p.asset_class || 'UNKNOWN'}`;
        
        let liqWarn = '';
        const reason = (p.exit_reason || '').toUpperCase();
        const stat = (p.status || '').toUpperCase();
        const isLiquidated = reason.includes('LIQUID') || reason.includes('PURGE') || reason.includes('SCRAP') || reason.includes('MANUAL') || reason.includes('EMERGENCY') || stat === 'LIQUIDATED' || stat === 'SCRAPPED';
        
        if (isLiquidated) {
            let msg = `Liquidated: ${p.exit_reason || stat || 'System Purge'}.`;
            if ((p.asset_class || '').toUpperCase() === 'CRYPTO') {
                msg += ` Note: The vast majority of the Crypto asset class strategies have been scrapped due to failing to beat the benchmark. We are pivoting to more predictable assets.`;
            }
            liqWarn = ` <span title="${msg}" style="cursor:help;font-size:10px;background:#dc262644;color:#fca5a5;border:1px solid #dc2626;border-radius:3px;padding:0 3px;margin-left:2px;white-space:nowrap">LIQUIDATED</span>`;
        }

        var acMini = getAcMiniBadge(p);
        var dupIcon = '';
        if (p._dup && p._dup_icon && p._dup_tooltip) {
          var dupStyle = p._direction_conflict
            ? 'cursor:help;font-size:13px;margin-left:3px;vertical-align:middle'
            : 'cursor:help;font-size:12px;margin-left:3px;vertical-align:middle;opacity:0.85';
          dupIcon = ` <span title="${p._dup_tooltip.replace(/"/g, '&quot;')}" style="${dupStyle}">${p._dup_icon}</span>`;
        }
        if (p._cross_feed_dup) {
          dupIcon += ' <span title="Also appears in Smart Picks feed" style="cursor:help;font-size:10px;background:#a78bfa22;color:#a78bfa;border:1px solid #a78bfa55;border-radius:3px;padding:0 3px;margin-left:1px;white-space:nowrap;vertical-align:middle">SMART</span>';
        }
        // Symbol historical WR badge from correlation data
        var symWrBadge = '';
        if (window._symbolDirStats) {
          const _sdKey = v.toUpperCase() + '|' + (p.direction || 'LONG').toUpperCase();
          const _sd = window._symbolDirStats[_sdKey];
          if (_sd && _sd.trades >= 10) {
            const _wrColor = _sd.wr >= 60 ? '#22c55e' : _sd.wr >= 45 ? '#eab308' : '#ef4444';
            const _wrBg = _sd.wr >= 60 ? '#22c55e18' : _sd.wr >= 45 ? '#eab30818' : '#ef444418';
            symWrBadge = ` <span title="${v} ${(p.direction||'LONG').toUpperCase()}: ${_sd.wr}% WR on ${_sd.trades} closed trades (avg ${_sd.avg_pnl >= 0 ? '+' : ''}${_sd.avg_pnl}%)" style="cursor:help;font-size:9px;background:${_wrBg};color:${_wrColor};border:1px solid ${_wrColor}44;border-radius:3px;padding:0 3px;margin-left:2px;white-space:nowrap;font-weight:600">${_sd.wr}%</span>`;
          }
        }
        return `<td><a href="javascript:void(0)" onclick="openSymModal('${v}')" title="${assetTip}" style="text-decoration: underline dotted;cursor:pointer">${v}</a>${dupIcon}${acMini}${symWrBadge}${memeWarn}${liqWarn}</td>`;
      }
      if (c.key === 'score') {
        // elite_score/ml_score fallback: some picks store score in alternate fields
        const _rawScore = p.score != null ? p.score : (p.elite_score != null ? p.elite_score : p.ml_score);
        if (_rawScore == null) return '<td class="num" style="color:var(--text-dim)">\u2014</td>';
        const s = _rawScore ?? 0;
        const b = p._scoreBreakdown || {};
        const color = s > 100 ? '#f59e0b' : s >= 70 ? 'var(--green)' : s >= 45 ? 'var(--yellow)' : 'var(--red)';
        // v99: ADJUSTED GRADE THRESHOLDS - 98% F grades was meaningless
        // Old: 80=A, 70=B, 55=C, 40=D, <40=F - with punitive scoring, 98% got F
        // New: 70=A, 55=B, 40=C, 25=D, <25=F - better distribution for realistic scores
        const grade = s > 100 ? 'S+' : s >= 70 ? 'A' : s >= 55 ? 'B' : s >= 40 ? 'C' : s >= 25 ? 'D' : 'F';
        const bar = (label, val, opts) => {
          const w = Math.min(100, Math.max(0, val));
          const c2 = opts && opts.color ? opts.color : (w >= 70 ? '#22c55e' : w >= 45 ? '#eab308' : '#ef4444');
          const tip = opts && opts.tooltip ? ` title="${opts.tooltip.replace(/"/g, '&quot;')}" style="width:70px;text-align:right;color:#9ca3af;cursor:help;text-decoration:underline dotted"` : ` style="width:70px;text-align:right;color:#9ca3af"`;
          return `<div style="display:flex;align-items:center;gap:4px;font-size:11px;margin:2px 0"><span${tip}>${label}</span><div style="flex:1;height:6px;background:#1e293b;border-radius:3px"><div style="width:${w}%;height:100%;background:${c2};border-radius:3px"></div></div><span style="width:24px;color:${c2}">${Math.round(w)}</span></div>`;
        };
        // Build conflict section for tooltip
        let conflictHtml = '';
        const ci = p._conflictInfo;
        if (ci) {
          const hasProven = ci.provenOpposing > 0;
          conflictHtml = `<div style="border-top:1px solid #334155;margin-top:4px;padding-top:4px;font-size:10px;color:${hasProven ? '#fca5a5' : '#fbbf24'}">` +
            `${hasProven ? '\u26a0\ufe0f' : '\u2139\ufe0f'} Conflict: ${ci.opposing} system${ci.opposing!==1?'s':''} say ${ci.oppDir}` +
            (hasProven ? `<br><span style="color:#fca5a5;font-weight:600">${ci.provenNames.join(', ')} (100+ trades) opposes!</span>` : '') +
            ci.opposingSystems.map(os => `<br>&nbsp;&nbsp;- ${os.system.replace(/_/g,' ')} (${os.trades} trades, ${os.wr.toFixed(0)}% WR) ? ${ci.oppDir}`).join('') +
            `</div>`;
        }
        const trustColor = p.trust_tier === 'PROVEN' ? '#22c55e' : p.trust_tier === 'DEVELOPING' ? '#3b82f6' : p.trust_tier === 'WATCH' ? '#f59e0b' : p.trust_tier === 'UNPROVEN' ? '#ef4444' : p.trust_tier === 'SANDBOX' ? '#eab308' : '#ef4444';
        const trustHtml = `<div style="border-top:1px solid #334155;margin-top:4px;padding-top:4px;font-size:10px"><span style="color:${trustColor};font-weight:600">${p.trust_tier || 'SANDBOX'}</span> <span style="color:#9ca3af">(${Math.round((p.trust_weight||0.25)*100)}% weight)</span><br><span style="color:#6b7280">${p.trust_reason || ''}</span></div>`;
        const memeHtml = isMeme(p.symbol) ? '<div style="border-top:1px solid #334155;margin-top:4px;padding-top:4px;font-size:10px;color:#f59e0b"><b>MEME COIN</b> - High volatility asset. Wider price swings, thinner liquidity, vulnerable to social media sentiment. Consider: smaller position size, wider stops, faster take-profits.</div>' : '';
        const csrVal = b.csr != null ? b.csr.toFixed(2) : 'n/a';
        const csrColor = b.csr != null ? (b.csr > 2 ? '#22c55e' : b.csr >= 1 ? '#eab308' : '#ef4444') : '#6b7280';
        const csrBarHtml = b.csrMult && b.csrMult !== 100 ? bar('CSR Mult', b.csrMult) : '';
        const allocTierHtml = p._allocTier ? `<div style="border-top:1px solid #334155;margin-top:4px;padding-top:4px;font-size:10px"><span style="color:${p._allocTier.color};font-weight:700">${p._allocTier.icon} ${p._allocTier.label}</span> <span style="color:#9ca3af">| Max alloc: ${(p._allocTier.allocation_max*100).toFixed(0)}% | Score: ${(p._allocTier.score_multiplier*100).toFixed(0)}%</span><br><span style="color:#a78bfa">${p._allocTier.promotion_path.replace(/"/g,'&quot;').replace(/'/g,'&#39;')}</span></div>` : '';
        // ?? FIX 1-5: Corrected misleading metrics in score panel ??
        // FIX 2: Compute R:R for this pick with data-accurate coloring
        const _pickRR = (() => {
          let rr = parseFloat(p.risk_reward) || p.rr_ratio;
          if (rr == null) {
            const _e = parseFloat(p.entry_price) || 0, _t = parseFloat(p.take_profit) || 0, _s = parseFloat(p.stop_loss) || 0;
            if (_e && _t && _s && Math.abs(_e - _s) > 0) rr = Math.abs(_t - _e) / Math.abs(_e - _s);
          }
          return rr || 0;
        })();
        const _rrBarColor = _pickRR >= 1.0 && _pickRR <= 1.5 ? '#22c55e' : _pickRR > 1.5 && _pickRR <= 2.0 ? '#eab308' : '#ef4444';
        const _rrBarVal = Math.min(100, _pickRR * 33);
        // FIX 3: Consensus - invert colors (high = red / contrarian)
        const _consVal = b.consensus || 0;
        const _consColor = _consVal <= 35 ? '#22c55e' : _consVal <= 70 ? '#eab308' : '#ef4444';
        // FIX 1: ML Win Predictor - show real probability, handle default
        const _mlScore = parseFloat(p.ml_score);
        const _mlIsDefault = _mlScore === 0.5 || isNaN(_mlScore);
        const _mlRealWR = p._metaWinProb != null ? (p._metaWinProb * 100).toFixed(0) : (_mlIsDefault ? null : (_mlScore * 100).toFixed(0));
        const _mlColor = _mlRealWR == null ? '#6b7280' : (parseFloat(_mlRealWR) > 60 ? '#22c55e' : parseFloat(_mlRealWR) >= 40 ? '#eab308' : '#ef4444');
        const _mlLabel = _mlIsDefault && p._metaWinProb == null ? 'ML: default (no model)' : `ML: ${_mlRealWR}%`;
        const _mlHtml = `<div style="border-top:1px solid #334155;margin-top:4px;padding-top:4px;font-size:10px">` +
          `<span style="color:#a78bfa;font-weight:700">${_mlLabel}</span> ` +
          `<span style="color:${_mlColor};font-weight:600">${_mlIsDefault && p._metaWinProb == null ? '' : 'predicted WR'}</span>` +
          `${p._metaGrade ? ` <span style="color:#6b7280">(Grade ${p._metaGrade})</span>` : ''}` +
          `<br><span style="color:#6b7280">${_mlIsDefault && p._metaWinProb == null ? 'No trained model \u2014 using heuristic default 0.50' : 'Logistic regression on 1,526 closed trades (AUC 0.74). Real WR at ML>=0.8: 73%'}</span></div>`;
        // FIX 5: Data-verified predictor ranking + symbol stats
        const _symKey = (p.symbol || '').toUpperCase();
        const _symDir = _symKey + '|' + (p.direction || 'LONG').toUpperCase();
        const _symStats = window._symbolStats || {};
        const _symDirStats = window._symbolDirStats || {};
        const _thisSym = _symStats[_symKey];
        const _thisSymDir = _symDirStats[_symDir];
        const _symLine = _thisSym ? `<br><span style="color:#60a5fa;font-weight:600">${_symKey}:</span> <span style="color:${_thisSym.wr >= 55 ? '#22c55e' : _thisSym.wr < 40 ? '#ef4444' : '#eab308'}">${_thisSym.wr}% WR</span> on ${_thisSym.trades} trades (avg ${_thisSym.avg_pnl >= 0 ? '+' : ''}${_thisSym.avg_pnl}%)` : '';
        const _symDirLine = _thisSymDir ? `<br><span style="color:#60a5fa">${_symKey} ${(p.direction||'LONG').toUpperCase()}:</span> <span style="color:${_thisSymDir.wr >= 55 ? '#22c55e' : _thisSymDir.wr < 40 ? '#ef4444' : '#eab308'}">${_thisSymDir.wr}% WR</span> on ${_thisSymDir.trades} trades` : '';
        const _verifiedHtml = `<div style="border-top:1px solid #22c55e44;margin-top:6px;padding-top:6px;font-size:9px;color:#94a3b8;line-height:1.5;background:#22c55e08;border-radius:4px;padding:6px 8px">` +
          `<span style="color:#22c55e;font-weight:700">Verified by 1,879 closed trades (Spearman):</span><br>` +
          `<span style="color:#e2e8f0">#1 Trust Score <span style="color:#22c55e;font-weight:600">r=+0.352</span></span> | ` +
          `<span style="color:#e2e8f0">#2 Score <span style="color:#22c55e;font-weight:600">r=+0.154</span></span> | ` +
          `<span style="color:#e2e8f0">#3 Confidence <span style="color:#22c55e;font-weight:600">r=+0.143</span></span> | ` +
          `<span style="color:#e2e8f0">#4 Fwd WR <span style="color:#22c55e;font-weight:600">r=+0.114</span></span><br>` +
          `<span style="color:#fca5a5;font-weight:600">Warning:</span> <span style="color:#fca5a5">R:R and Consensus are ANTI-predictive</span>` +
          _symLine + _symDirLine + `</div>`;
        const tooltip = `<div style="min-width:240px;max-width:340px">` +
          `<div style="border-bottom:1px solid #334155;margin-bottom:6px;padding-bottom:6px">` +
          `<div style="font-size:11px;font-weight:700;color:#e2e8f0;margin-bottom:3px">Dashboard Score (computed in your browser)</div>` +
          `<div style="font-size:10px;color:#94a3b8;line-height:1.4">This score uses the bars below. The <b style="color:#f59e0b">Smart Picks</b> tab uses a separate, validated AI engine where scores and real profits correlate 62% of the time. For best results, check Smart Picks first.</div></div>` +
          bar('Strategy', b.strategy || 0, {tooltip: 'OUR #1 PREDICTOR. Picks from strategies with 50%+ WR on 5+ trades win 83.1%. Bad strategies: 23.3%. This 60pp spread dwarfs all other metrics.'}) +
          bar('Signal', b.signal || 0) +
          bar('Fresh', b.freshness || 0) +
          bar('Fwd Perf', b.forward || 0) +
          bar('Consensus', _consVal, {color: _consColor, tooltip: 'WARNING: High consensus is contrarian \u2014 3+ systems agreeing = 34% WR. Solo picks perform better.'}) +
          bar('No-conflict', b.noConflict || 0) +
          bar('Live PnL', b.livePnl || 0) +
          bar('Timeframe', b.timeframe || 50) +
          bar('Trust', b.trust || 25) +
          bar('R:R', _rrBarVal, {color: _rrBarColor, tooltip: 'WARNING: Higher R:R does NOT mean better. Data shows R:R 1.0-1.5 = 52.5% WR (best). R:R >2.0 = 28.4% WR.'}) +
          (b.dirPenalty && b.dirPenalty !== 100 ? bar('Regime', b.dirPenalty) : '') +
          (b.insightMult && b.insightMult !== 100 ? bar('Insight', b.insightMult) : '') +
          (b.regimeAdj && b.regimeAdj !== 100 ? bar('Sentinel', b.regimeAdj) : '') +
          csrBarHtml +
          (b.regimeLabel ? `<div style="font-size:10px;color:#a78bfa;margin:2px 0">Regime: ${b.regimeLabel}</div>` : '') +
          _verifiedHtml +
          `<div style="border-top:1px solid #334155;margin-top:6px;padding-top:4px;font-size:10px;color:#9ca3af">` +
          `<span title="Forward Win Rate: how often this strategy wins on real trades (not backtests). Higher is better." style="cursor:help;text-decoration:underline dotted">FWD WR</span> ${p.strat_fwd_wr != null ? p.strat_fwd_wr.toFixed(1)+'%' : 'n/a'} | ` +
          `<span title="Profit Factor: total money won divided by total money lost. Above 1.0 = net profitable." style="cursor:help;text-decoration:underline dotted">PF</span> ${p.strat_fwd_pf != null ? p.strat_fwd_pf.toFixed(2) : 'n/a'} | ${p.strat_health || 'unknown'}<br>` +
          `<span title="Common Sense Ratio: (Win Rate x Avg Win) / (Loss Rate x Avg Loss). Above 1.0 = profitable. Above 2.0 = strong edge." style="cursor:help;text-decoration:underline dotted">CSR</span>: <span style="color:${csrColor};font-weight:600">${csrVal}</span>${b.csr != null ? (b.csr > 2 ? ' \u2014 Strong edge' : b.csr < 0.5 ? ' \u2014 Losing money' : ' \u2014 Near breakeven') : ''}<br>` +
          `<span title="Consensus: how many systems agree. WARNING: our data on 1,900+ trades shows picks with HIGH consensus actually LOSE more often. The Smart Picks backend has corrected this." style="cursor:help;text-decoration:underline dotted;color:#fbbf24">Consensus</span>: ${(p.agreement_count||0)} system${(p.agreement_count||0)!==1?'s':''} agree${(p.agreement_count||0) >= 3 ? ' <span style="color:#fca5a5;font-size:9px">(high agreement = worse outcomes in our data)</span>' : ''}</div>` +
          `<div style="margin-top:4px;font-size:10px;color:#9ca3af">Recent PnL: ${p.recent_pnl != null ? fmtPct(p.recent_pnl) : '\u2014'} | Max DD: ${p.recent_max_dd != null ? fmt(p.recent_max_dd,1)+'%' : '\u2014'}</div>` +
          `<div style="border-top:1px solid #334155;margin-top:4px;padding-top:4px;font-size:9px;color:#64748b;line-height:1.4"><b>Key terms:</b> ` +
          `<span title="Information Coefficient: measures how well a scoring factor actually predicts winners. Positive = helpful. Negative = misleading. Four misleading factors were removed from the AI backend." style="cursor:help;text-decoration:underline dotted">IC</span> = prediction accuracy of each factor | ` +
          `<span title="Symbol Edge: certain coins (FET, RENDER, BNB) have historically much higher win rates. The AI gives these a bonus because the data proves they win more often." style="cursor:help;text-decoration:underline dotted">Symbol Edge</span> = bonus for proven winning coins | ` +
          `<span title="Anti-predictive: a scoring factor that actually HURTS accuracy. Picks scored highly by that factor LOSE more. Four were identified and removed: ML score, source tier, proven bonus, leverage safety." style="cursor:help;text-decoration:underline dotted">Anti-predictive</span> = bad factors removed from AI | ` +
          `<span title="Spearman Correlation: measures how well scores line up with real profits. 0 = random, 1.0 = perfect. Our AI backend improved from 0.003 (basically random) to 0.62 (scores actually predict winners 62% of the time)." style="cursor:help;text-decoration:underline dotted">Spearman</span> = score-vs-profit correlation</div>` +
          allocTierHtml + trustHtml + conflictHtml + memeHtml + _mlHtml + `</div>`;
        // Conflict warning: coin-flip icon for contested picks + proven opposition warning
        const coinFlipWarn = ci && p._conflictInfo && p._conflictInfo.myDirCount && p._conflictInfo.opposing ? (() => { const r = p._conflictInfo.myDirCount / (p._conflictInfo.myDirCount + p._conflictInfo.opposing); return r <= 0.55 ? '<span title="\u26d4 COIN FLIP: ' + p._conflictInfo.myDirCount + ' vs ' + p._conflictInfo.opposing + ' systems - do NOT trade this" style="cursor:help;margin-left:2px;font-size:10px">\ud83c\udfb2</span>' : ''; })() : '';
        const warnIcon = ci && ci.provenOpposing > 0 ? '<span title="Proven system(s) oppose this pick!" style="cursor:help;margin-left:2px">\u26a0\ufe0f</span>' : '';
        const tierBadge = p.trust_tier === 'PROVEN' ? '<span style="font-size:8px;background:#22c55e33;color:#22c55e;border-radius:3px;padding:0 3px;margin-left:2px">P</span>' : p.trust_tier === 'PROBATION' ? '<span style="font-size:8px;background:#ef444433;color:#ef4444;border-radius:3px;padding:0 3px;margin-left:2px">!</span>' : p.trust_tier === 'UNPROVEN' ? '<span style="font-size:8px;background:#ef444433;color:#ef4444;border-radius:3px;padding:0 3px;margin-left:2px;font-weight:700" title="ZERO TRACK RECORD - do not trade">0</span>' : p.trust_tier === 'DEMOTED' ? '<span style="font-size:8px;background:#ef444433;color:#ef4444;border-radius:3px;padding:0 3px;margin-left:2px">\u2716</span>' : '';
        const analyzeBtn = `<span class="ai-analyze-btn" data-pick-id="${p.id || p.symbol + '_' + p.source_system}" title="AI Analysis" style="cursor:pointer;margin-left:3px;font-size:11px;opacity:0.6;transition:opacity 0.2s" onmouseover="this.style.opacity=1" onmouseout="this.style.opacity=0.6">&#128269;</span>`;
        // IC Badge: green up if score driven by IC-positive components, red down if IC-negative
        const _icPos = (b.dirPenalty && b.dirPenalty > 60 ? 0.190 : 0) + (b.strategy > 50 ? 0.173 : 0) + (b.forward > 50 ? 0.165 : 0);
        const _icNeg = (p.confidence > 0.8 ? 0.140 : 0) + (b.trust < 30 ? 0.181 : 0);
        const _icArrow = _icPos > _icNeg
          ? `<span class="ic-arrow-up" title="GOOD: This score is driven by factors that actually predict winners (market regime match, strategy track record, forward win rate). These factors have been validated on 1,900+ real trades.">\u25B2</span>`
          : `<span class="ic-arrow-down" title="CAUTION: This score may be inflated by factors that DON'T predict winners (high confidence alone, source reputation). Our data shows these factors are misleading. Check the Smart Picks tab for a more reliable score.">\u25BC</span>`;
        // Method C (ML-first) score badge - shown inline when available
        const mcScore = p.ml_composite_score;
        const mcBadge = mcScore != null ? (() => {
          const mcColor = mcScore >= 70 ? '#a78bfa' : mcScore >= 45 ? '#8b5cf6' : '#6d28d9';
          const mcGrade = mcScore >= 90 ? 'S' : mcScore >= 75 ? 'A' : mcScore >= 55 ? 'B' : mcScore >= 40 ? 'C' : mcScore >= 25 ? 'D' : 'F';
          const mcBd = p.ml_composite_breakdown || {};
          const mcTip = `Method C (ML-first) Score: ${mcScore}/100 [${mcGrade}]\n` +
            `Forward WR: ${mcBd.forward_wr ?? '?'}/40 (raw: ${mcBd._forward_wr_raw ?? '?'})\n` +
            `ML Score: ${mcBd.ml_score ?? '?'}/25\n` +
            `Confidence: ${mcBd.confidence ?? '?'}/15\n` +
            `Regime Match: ${mcBd.regime_match ?? '?'}/10\n` +
            `Tech Alignment: ${mcBd.technical_alignment ?? '?'}/10\n\n` +
            `A/B test: 48% separation (vs 26% Method A)`;
          return `<span title="${mcTip}" style="display:inline-flex;align-items:center;gap:2px;background:${mcColor}22;border:1px solid ${mcColor};border-radius:8px;padding:1px 5px;font-weight:600;color:${mcColor};cursor:help;font-size:10px;margin-left:3px">C:${mcScore}</span>`;
        })() : '';
        const superBadge = p.super_pick ? '<span style="display:inline-block;margin-left:3px;background:linear-gradient(135deg,#f59e0b,#ef4444);color:#fff;font-size:8px;font-weight:800;border-radius:3px;padding:1px 4px;animation:pulse 2s infinite;letter-spacing:0.5px" title="SUPER PICK: All signals aligned. Rare, highest conviction trade.">SUPER</span>' : '';
        const safetyBadge = p.safety === 'SAFE' ? `<span style="display:inline-block;margin-left:3px;background:#22c55e33;color:#22c55e;font-size:8px;font-weight:700;border-radius:3px;padding:1px 4px;cursor:help" title="${p.safety_reason || 'Proven safe based on historical WR'}">SAFE</span>` : p.safety === 'LIKELY' ? `<span style="display:inline-block;margin-left:3px;background:#3b82f633;color:#3b82f6;font-size:8px;font-weight:700;border-radius:3px;padding:1px 4px;cursor:help" title="${p.safety_reason || 'Likely profitable based on history'}">LIKELY</span>` : p.safety === 'RISKY' ? `<span style="display:inline-block;margin-left:3px;background:#ef444433;color:#ef4444;font-size:8px;font-weight:700;border-radius:3px;padding:1px 4px;cursor:help" title="${p.safety_reason || 'Poor historical performance'}">RISKY</span>` : '';
        const superGlow = p.super_pick ? 'box-shadow:0 0 8px #f59e0b88;' : '';
        return `<td class="num" style="position:relative"><span class="score-badge" style="display:inline-flex;align-items:center;gap:3px;background:${color}22;border:1px solid ${color};border-radius:12px;padding:2px 8px;font-weight:700;color:${color};cursor:help;font-size:12px;${superGlow}">${s}<span style="font-size:10px;opacity:0.8">${grade}</span>${_icArrow}${tierBadge}${warnIcon}${coinFlipWarn}</span>${superBadge}${safetyBadge}${mcBadge}${analyzeBtn}<div class="score-tip" style="display:none;position:absolute;z-index:100;top:100%;left:0;background:#0f172a;border:1px solid #334155;border-radius:8px;padding:8px 12px;min-width:220px;box-shadow:0 4px 12px rgba(0,0,0,0.5)">${tooltip}</div></td>`;
      }
      if (c.key === 'antigravity_score') {
        const as = p.antigravity_score;
        if (as == null) return `<td class="num" style="color:var(--text-dim)">\u2014</td>`;
        const color = as >= 80 ? '#22c55e' : as >= 60 ? '#3b82f6' : as >= 40 ? '#f59e0b' : '#ef4444';
        const tip = (p.antigravity_tooltip || 'Safe Trading Protocol score (0-100). Higher is safer for institutional execution.').replace(/"/g, '&quot;');
        const safeBadge = p.antigravity_safe ? ' <span style="font-size:8px;background:#22c55e33;color:#22c55e;border-radius:3px;padding:0 3px;margin-left:2px;font-weight:700" title="Institutional Proof: ML Confidence \u2265 80, Whale Index \u2265 60">SAFE</span>' : '';
        return `<td class="num" style="text-align:center"><span style="display:inline-block;min-width:32px;padding:3px 8px;border-radius:10px;font-weight:700;color:#fff;background:${color};font-size:11px;cursor:help;box-shadow:0 0 5px ${color}44" title="${tip}">${as}${safeBadge}</span></td>`;
      }
      if (c.key === 'trust_score') {
        const ts = p.trust_score;
        if (ts == null) return `<td class="num" style="color:var(--text-dim)">\u2014</td>`;
        const tsColor = ts >= 8 ? '#22c55e' : ts >= 7 ? '#3b82f6' : ts >= 5 ? '#f59e0b' : '#ef4444';
        const tsLabel = ts >= 8 ? 'HIGH' : ts >= 7 ? 'TRUST' : ts >= 5 ? 'MOD' : 'LOW';
        const bd = p.trust_breakdown || {};
        const tsTip = `Trust Score: ${ts}/10 (${tsLabel})\nFreshness: ${bd.freshness ?? '?'}/2\nEdge: ${bd.edge ?? '?'}/3\nAgreement: ${bd.agreement ?? '?'}/3\nRegime: ${bd.regime ?? '?'}/2\n\nPrefer picks with Trust >= 5`;
        return `<td class="num" style="text-align:center"><span style="display:inline-block;min-width:28px;padding:2px 6px;border-radius:8px;font-weight:700;color:#fff;background:${tsColor};font-size:11px;cursor:help" title="${tsTip}">${ts}</span></td>`;
      }
      // ?? IC Winner Predictor Columns (based on IC analysis of 1,927 picks) ??
      if (c.key === '_ic_regime') {
        const dir = (p.direction || p.signal_type || '').toUpperCase();
        const regime = (window._marketRegime || '').toUpperCase();
        const isLong = dir === 'LONG' || dir === 'BUY';
        const isShort = dir === 'SHORT' || dir === 'SELL';
        const isBull = regime.includes('BULL');
        const isBear = regime.includes('BEAR');
        const aligned = (isLong && isBull) || (isShort && isBear);
        const misaligned = (isLong && isBear) || (isShort && isBull);
        const regimeLabel = aligned ? 'aligned' : misaligned ? 'misaligned' : 'neutral';
        // Build winner predictor tooltip (prefer symbol WR when 3+ closes on this strat+symbol)
        const _symN = (p.sym_track_total || 0) >= 3 && p.sym_track_wr != null;
        let _effStratWr = p.strat_fwd_wr != null ? Number(p.strat_fwd_wr) : (p.forward_wr != null ? Number(p.forward_wr) : null);
        if (_effStratWr != null && !Number.isNaN(_effStratWr) && _effStratWr > 0 && _effStratWr <= 1.5) _effStratWr *= 100;
        const _fwr = _symN ? (Number(p.sym_track_wr).toFixed(1) + '%') : (_effStratWr != null && !Number.isNaN(_effStratWr) ? _effStratWr.toFixed(1) + '%' : 'n/a');
        const _fwt = _symN ? (p.sym_track_total || 0) : (p.strat_fwd_trades != null ? p.strat_fwd_trades : (p.forward_trades || 0));
        const _trkTag = _symN ? (' on ' + (p.symbol||'?') + ' (sym WR)') : (_effStratWr != null ? ' (strategy-wide)' : '');
        const _trkFoot = (!_symN && (_fwt || 0) > 0 && _effStratWr != null && !Number.isNaN(_effStratWr)) ? (' \u00b7 strat ' + _effStratWr.toFixed(1) + '% (' + _fwt + ' tr)') : '';
        const _htfB = String(p.htf_bias || p.htf_alignment || p.regime_at_entry || 'unknown').toLowerCase();
        const _htfLabel = _htfB.includes('bull') ? 'bullish' : _htfB.includes('bear') ? 'bearish' : 'neutral';
        const _ssK = (p.symbol||'') + '|' + String(_resolveStrategyAlias(p.strategy) || p.strategy || '');
        const _ssD = window._strongSignals ? window._strongSignals[_ssK] : null;
        const _ssLabel = _ssD ? 'yes (' + (_ssD.score||0) + '/100)' : 'no';
        let _rrA = p.rr_ratio;
        if (_rrA == null) { const _e=parseFloat(p.entry_price)||0,_t=parseFloat(p.take_profit)||0,_s=parseFloat(p.stop_loss)||0; if (_e&&_t&&_s&&Math.abs(_e-_s)>0) _rrA=Math.abs(_t-_e)/Math.abs(_e-_s); }
        const _rrLabel = _rrA != null ? _rrA.toFixed(2) + 'x' : 'n/a';
        const _volR = p.volume_ratio || p.vol_ratio || null;
        const _volLabel = _volR != null ? parseFloat(_volR).toFixed(1) + 'x' : 'n/a';
        const _confSrc = ((p.strategy||'').toLowerCase().includes('copy_') || (p.strategy||'').toLowerCase().includes('clone_') || (p.strategy||'').toLowerCase().includes('hl_') || (p.source_system||'').toLowerCase().includes('copy')) ? 'copy_trader' : 'strategy';
        const _symPnl = (p.sym_track_pnl != null && (p.sym_track_total||0) >= 1) ? (' \u00b7 \u03a3PnL ' + (p.sym_track_pnl >= 0 ? '+' : '') + p.sym_track_pnl.toFixed(1) + '%') : '';
        const _trkHint = String(p.track_record_tooltip || '').replace(/"/g, '&quot;');
        const _tipHtml = `<div class="winner-tip"><div style="font-weight:700;color:#a78bfa;margin-bottom:4px;font-size:12px">Winner Predictors (IC Analysis)</div><div style="display:flex;justify-content:space-between;padding:2px 0"><span style="color:#9ca3af">regime_match:</span><span style="color:${aligned?'#22c55e':misaligned?'#ef4444':'#eab308'};font-weight:600">${regimeLabel}</span></div><div style="display:flex;justify-content:space-between;padding:2px 0"><span style="color:#9ca3af">track_wr:</span><span style="font-weight:600" title="${_trkHint}">${_fwr}${_trkTag} (${_fwt} tr)${_trkFoot}${_symPnl}</span></div><div style="display:flex;justify-content:space-between;padding:2px 0"><span style="color:#9ca3af">htf_bias:</span><span style="font-weight:600">${_htfLabel}</span></div><div style="display:flex;justify-content:space-between;padding:2px 0"><span style="color:#9ca3af">strong_signal:</span><span style="font-weight:600">${_ssLabel}</span></div><div style="display:flex;justify-content:space-between;padding:2px 0"><span style="color:#9ca3af">R:R actual:</span><span style="font-weight:600;color:${_rrA!=null&&_rrA>=1.5?'#22c55e':_rrA!=null&&_rrA>=1?'#eab308':'#ef4444'}">${_rrLabel}</span></div><div style="display:flex;justify-content:space-between;padding:2px 0"><span style="color:#9ca3af">volume_ratio:</span><span style="font-weight:600">${_volLabel}</span></div><div style="display:flex;justify-content:space-between;padding:2px 0"><span style="color:#9ca3af">conf_source:</span><span style="font-weight:600;color:${_confSrc==='copy_trader'?'#a78bfa':'#9ca3af'}">${_confSrc}</span></div><div style="border-top:1px solid #334155;margin-top:4px;padding-top:4px;font-size:10px;color:#6b7280">PREDICTIVE: regime (0.190), track_record (0.173), forward_wr (0.165), htf (0.160)<br>ANTI-PREDICTIVE: ml_score (-0.194), source (-0.181), confidence (-0.140), R:R (-0.127)</div></div>`;
        // Show actual regime label + alignment icon (not just ?/?/-)
        const _pickRegime = (p.regime_at_entry || p.market_regime || regime || 'CHOP').toUpperCase();
        const _regimeShort = _pickRegime.includes('BULL') ? 'BULL' : _pickRegime.includes('BEAR') ? 'BEAR' : _pickRegime.includes('CAPITAL') ? 'PANIC' : 'CHOP';
        const _regimeColor = _regimeShort === 'BULL' ? '#22c55e' : _regimeShort === 'BEAR' ? '#ef4444' : _regimeShort === 'PANIC' ? '#dc2626' : '#eab308';
        const _alignIcon = aligned ? '<span style="color:#22c55e;margin-left:2px">\u2713</span>' : misaligned ? '<span style="color:#ef4444;margin-left:2px">\u2717</span>' : '';
        return `<td style="text-align:center"><span class="winner-tip-wrap"><span style="color:${_regimeColor};font-weight:600;font-size:10px">${_regimeShort}</span>${_alignIcon}${_tipHtml}</span></td>`;
      }
      if (c.key === '_ic_track') {
        const symTot = p.sym_track_total || 0;
        const useSym = symTot >= 3 && p.sym_track_wr != null;
        let dispWr = useSym ? Number(p.sym_track_wr) : (p.strat_fwd_wr != null ? Number(p.strat_fwd_wr) : (p.forward_wr != null ? Number(p.forward_wr) : null));
        if (dispWr != null && !Number.isNaN(dispWr) && dispWr > 0 && dispWr <= 1.5) dispWr *= 100;
        const dispN = useSym ? symTot : (p.strat_fwd_trades != null ? p.strat_fwd_trades : (p.forward_trades || 0));
        if (dispWr == null || Number.isNaN(dispWr)) return `<td class="num" style="color:#6b7280" title="No track WR: need resolved history. Bold = 3+ closes on this strategy+symbol; italic = strategy-wide (same source as FWD WR when symbol history is thin).">\u2014</td>`;
        const cappedWr = Math.min(dispWr, 100);
        const wrColor = cappedWr >= 55 ? 'var(--green)' : cappedWr >= 45 ? 'var(--yellow)' : 'var(--red)';
        const symName = p.symbol || '?';
        const tipExtra = String(p.track_record_tooltip || '').replace(/"/g, '&quot;');
        const tipSuffix = tipExtra ? (' \u2014 ' + tipExtra) : '';
        if (useSym) {
          return `<td class="num" style="color:${wrColor};font-weight:600" title="${cappedWr.toFixed(1)}% WR on ${symName} (${dispN} closed)${tipSuffix}">${cappedWr.toFixed(0)}%</td>`;
        }
        return `<td class="num" style="color:${wrColor}" title="${cappedWr.toFixed(1)}% WR strategy-wide (${dispN} trades, no ${symName}-specific WR)${tipSuffix}"><i>${cappedWr.toFixed(0)}%</i></td>`;
      }
      if (c.key === '_ic_htf') {
        const htf = (p.htf_bias || p.htf_alignment || '').toLowerCase();
        const regEntry = (p.regime_at_entry || p.regime_trend_direction || '').toLowerCase();
        if (htf.includes('bull') || (regEntry.includes('bull') && !regEntry.includes('weak'))) {
          return `<td style="text-align:center"><span style="color:#22c55e;font-size:14px;font-weight:700" title="HTF bullish alignment (IC=0.160)">\u2191</span></td>`;
        }
        if (htf.includes('bear') || (regEntry.includes('bear') && !regEntry.includes('weak'))) {
          return `<td style="text-align:center"><span style="color:#ef4444;font-size:14px;font-weight:700" title="HTF bearish alignment (IC=0.160)">\u2193</span></td>`;
        }
        return `<td style="text-align:center"><span style="color:#6b7280;font-size:12px" title="HTF neutral/unknown">\u2014</span></td>`;
      }
      if (c.key === '_ic_strong') {
        const ssKey = (p.symbol||'') + '|' + String(_resolveStrategyAlias(p.strategy) || p.strategy || '');
        const ss = window._strongSignals ? window._strongSignals[ssKey] : null;
        if (ss) {
          return `<td style="text-align:center"><span style="color:#fbbf24;font-size:14px;cursor:help" title="STRONG SIGNAL: Passed 5-filter gate. Score: ${ss.score||0}, R:R: ${ss.rr ? ss.rr.toFixed(2) : '?'}x">\u2605</span></td>`;
        }
        // Fallback: pick.strong / pick.strong_signal flags from pipeline
        if (p.strong || p.strong_signal) {
          return `<td style="text-align:center"><span style="color:#fbbf24;font-size:14px;cursor:help" title="STRONG: pick flag set by pipeline (strong=${p.strong||''}, strong_signal=${p.strong_signal||''})">\u2605</span></td>`;
        }
        return `<td style="text-align:center;color:#333">\u2014</td>`;
      }
      if (c.key === 'strategy') {
        const ib = p._signalInsight ? (() => {
          const si = p._signalInsight;
          const tierCfg = {
            GOLDEN: {bg:'#fbbf2433',fg:'#fbbf24',bc:'#fbbf2466',anim:'animation:goldPulse 2s ease-in-out infinite;',
                     header:'PROVEN EDGE',headerBg:'linear-gradient(135deg,#fbbf24,#f59e0b)',barW:90},
            DANGER: {bg:'#ef444422',fg:'#fca5a5',bc:'#ef444444',anim:'animation:dangerShake 0.5s ease-in-out;',
                     header:'DANGER',headerBg:'linear-gradient(135deg,#ef4444,#dc2626)',barW:15},
            WARNING:{bg:'#f9731622',fg:'#fdba74',bc:'#f9731644',anim:'animation:warnPulse 1.5s ease-in-out infinite;',
                     header:'CAUTION',headerBg:'linear-gradient(135deg,#f97316,#ea580c)',barW:40},
            STRONG: {bg:'#22c55e22',fg:'#86efac',bc:'#22c55e44',anim:'animation:greenGlow 2s ease-in-out infinite;',
                     header:'STRONG SIGNAL',headerBg:'linear-gradient(135deg,#22c55e,#16a34a)',barW:75},
            GOOD:   {bg:'#60a5fa22',fg:'#93c5fd',bc:'#60a5fa44',anim:'',
                     header:'GOOD',headerBg:'linear-gradient(135deg,#60a5fa,#3b82f6)',barW:60}
          };
          const cfg = tierCfg[si.tier] || tierCfg.GOOD;
          const safeDetail = si.detail.replace(/"/g,'&quot;').replace(/'/g,'&#39;');
          const badge = `<span style="cursor:help;font-size:9px;font-weight:700;background:${cfg.bg};color:${cfg.fg};border:1px solid ${cfg.bc};border-radius:4px;padding:1px 5px;margin-left:3px;white-space:nowrap;${cfg.anim}">${si.icon} ${si.label}</span>`;
          const tooltip = `<div class="insight-tooltip" style="border-top:3px solid ${cfg.fg}"><div style="background:${cfg.headerBg};padding:6px 12px;border-radius:7px 7px 0 0"><span style="font-size:11px;font-weight:800;color:#fff;letter-spacing:1px">${cfg.header}</span></div><div style="padding:10px 12px"><div style="font-size:11px;color:#e2e8f0;line-height:1.5;margin-bottom:8px">${safeDetail}</div><div style="height:4px;background:#1e293b;border-radius:2px;overflow:hidden"><div style="width:${cfg.barW}%;height:100%;background:${cfg.fg};border-radius:2px;transition:width 0.5s"></div></div><div style="font-size:9px;color:#64748b;margin-top:4px;text-align:right">Confidence: ${cfg.barW}%</div></div></div>`;
          return ` <span class="insight-badge-wrap">${badge}${tooltip}</span>`;
        })() : '';
        // Allocation tier badge (Phase 2) - shows tier + allocation limit
        const ab = p._allocTier ? (() => {
          const at = p._allocTier;
          const safePromo = at.promotion_path.replace(/"/g,'&quot;').replace(/'/g,'&#39;');
          const safeDetail = at.detail.replace(/"/g,'&quot;').replace(/'/g,'&#39;');
          const safeDesc = (at.desc || '').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
          const allocBadge = `<span style="cursor:help;font-size:8px;font-weight:700;background:${at.color}22;color:${at.color};border:1px solid ${at.color}44;border-radius:3px;padding:0 4px;margin-left:2px;white-space:nowrap">${at.icon} ${at.label} ${(at.allocation_max*100).toFixed(0)}%</span>`;
          const allocTooltip = `<div class="insight-tooltip" style="border-top:3px solid ${at.color}"><div style="background:${at.color};padding:5px 12px;border-radius:7px 7px 0 0"><span style="font-size:11px;font-weight:800;color:#fff;letter-spacing:1px">${at.label} TIER</span></div><div style="padding:10px 12px">${safeDesc ? '<div style="font-size:11px;color:#c4b5fd;line-height:1.5;margin-bottom:8px;font-style:italic">' + safeDesc + '</div>' : ''}<div style="font-size:11px;color:#e2e8f0;line-height:1.5;margin-bottom:6px">${safeDetail}</div><div style="display:flex;gap:12px;margin:6px 0"><div style="font-size:10px"><span style="color:#9ca3af">Max Alloc:</span> <span style="color:${at.color};font-weight:700">${(at.allocation_max*100).toFixed(0)}%</span></div><div style="font-size:10px"><span style="color:#9ca3af">Score Mult:</span> <span style="color:${at.color};font-weight:700">${(at.score_multiplier*100).toFixed(0)}%</span></div></div><div style="font-size:10px;color:#94a3b8;margin-top:6px;padding-top:6px;border-top:1px solid #334155"><span style="color:#a78bfa;font-weight:600">Promotion Path:</span> ${safePromo}</div></div></div>`;
          return ` <span class="insight-badge-wrap">${allocBadge}${allocTooltip}</span>`;
        })() : '';
        // Copy trader type badge - distinguish live copy vs reverse-engineered vs consensus
        let copyBadge = '';
        const _strat = (v||'').toLowerCase();
        const _sys = (p.source_system||'').toLowerCase();
        const _reason = (p.reason||'').toLowerCase();
        if (_strat.includes('copy') || _sys.includes('copy') || _strat.includes('clone') || _strat.includes('bitget_copy') || _strat.includes('hs_')) {
          if (_strat.startsWith('clone_')) {
            copyBadge = ' <span style="cursor:help;font-size:8px;font-weight:700;background:#a855f722;color:#a855f7;border:1px solid #a855f744;border-radius:3px;padding:0 4px;white-space:nowrap" title="REVERSE-ENGINEERED CLONE: Strategy pattern extracted from this trader\'s historical trades and applied algorithmically to new entries. NOT a live copy of their current positions.">RE CLONE</span>';
          } else if (_reason.includes('consensus') || _reason.includes('traders,')) {
            copyBadge = ' <span style="cursor:help;font-size:8px;font-weight:700;background:#f59e0b22;color:#f59e0b;border:1px solid #f59e0b44;border-radius:3px;padding:0 4px;white-space:nowrap" title="COPY TRADER CONSENSUS: Multiple traders on the same exchange are taking the same position. Higher confidence signal - not just one trader\'s opinion.">CONSENSUS</span>';
          } else if (_sys === 'copy_trader_highscore') {
            copyBadge = ' <span style="cursor:help;font-size:8px;font-weight:700;background:#3b82f622;color:#3b82f6;border:1px solid #3b82f644;border-radius:3px;padding:0 4px;white-space:nowrap" title="HIGH-SCORE FILTER: This pick originated from a live copy trader position, then passed through an additional quality filter selecting only the highest-scoring picks from the copy trader pool.">HI-SCORE</span>';
          } else if (_strat.startsWith('copy_') || _strat.startsWith('bitget_copy') || _strat.startsWith('bingx_copy') || _sys.includes('copy_trader') || _sys.includes('copytrader')) {
            copyBadge = ' <span style="cursor:help;font-size:8px;font-weight:700;background:#22c55e22;color:#22c55e;border:1px solid #22c55e44;border-radius:3px;padding:0 4px;white-space:nowrap" title="REAL LIVE TRADER COPY: This is an actual current position from a real trader on the exchange (Hyperliquid/Bitget/BingX/Forex). Entry price and direction match their live account.">\u2705 REAL COPY</span>';
          }
        }
        // Strong Signals badge - pick passed 5-filter institutional quality gate
        let strongBadge = '';
        // Fallback: check p.strong or p.strong_signal field directly on the pick
        // (the strong_signals.json external feed is frequently stale / single-row).
        const pickHasStrong = (p.strong === true || p.strong_signal === true);
        if (window._strongSignals || pickHasStrong) {
          const ssKey = (p.symbol||'') + '|' + String(_resolveStrategyAlias(v) || v || '');
          const ss = (window._strongSignals && window._strongSignals[ssKey]) || null;
          if (ss || pickHasStrong) {
            const ssScore = (ss && ss.score) || p.strong_score || 0;
            const ssRR = (ss && ss.rr) ? ss.rr.toFixed(2) : (p.risk_reward ? parseFloat(p.risk_reward).toFixed(2) : (p.rr_ratio ? parseFloat(p.rr_ratio).toFixed(2) : '?'));
            const ssPos = (ss && ss.pos_pct) ? ss.pos_pct.toFixed(1) : (p.position_size_pct ? parseFloat(p.position_size_pct).toFixed(1) : '?');
            strongBadge = ` <span class="insight-badge-wrap"><span style="cursor:help;font-size:9px;font-weight:700;background:rgba(251,191,36,0.15);color:#fbbf24;border:1px solid rgba(251,191,36,0.4);border-radius:4px;padding:1px 5px;margin-left:3px;white-space:nowrap">\u2B50 Strong</span><div class="insight-tooltip" style="border-top:3px solid #fbbf24"><div style="background:linear-gradient(135deg,#fbbf24,#f59e0b);padding:6px 12px;border-radius:7px 7px 0 0"><span style="font-size:11px;font-weight:800;color:#fff;letter-spacing:1px">STRONG SIGNAL</span></div><div style="padding:10px 12px"><div style="font-size:11px;color:#e2e8f0;line-height:1.5;margin-bottom:8px">Passed 5-filter institutional quality gate: regime alignment, R:R \u2265 1.5, strategy validation, confidence 0.55-0.80, optimal stop distance.</div><div style="font-size:11px;color:#cbd5e1;margin-bottom:4px">Score: <span style="color:#fbbf24;font-weight:700">${ssScore}/100</span> | R:R: <span style="color:#22c55e;font-weight:700">${ssRR}x</span> | Position: <span style="color:#60a5fa;font-weight:700">${ssPos}%</span></div><div style="font-size:10px;color:#64748b">Half-Kelly sizing with volatility scaling</div></div></div></span>`;
          }
        }
        return `<td>${stratTooltipHtml(v, stratLookup, p)}${copyBadge}${strongBadge}${ib}${ab}</td>`;
      }
      if (c.key === 'trade_timeframe') {
        const tfMap = {
          SCALP:{c:'#f472b6',l:'SCALP',t:'Scalp - Hold < 4 hours',d:'Rapid-fire signals on 5m/15m/1H bars. Expect quick in-and-out trades. Can coexist with SWING longs on same symbol.'},
          INTRADAY:{c:'#60a5fa',l:'INTRA',t:'Intraday - Hold 4-24 hours',d:'Medium-term signals on 1H/4H bars. Keltner compression strategies typically use this timeframe (12-bar hold on 1H = ~12h).'},
          SWING:{c:'#fbbf24',l:'SWING',t:'Swing - Hold 1-7 days',d:'Multi-day positions on 4H/1D bars. Most AI Challenge picks and Alpha Engine strategies use this timeframe.'},
          POSITION:{c:'#a78bfa',l:'POS',t:'Position - Hold 7+ days',d:'Long-term positions on 1D/1W bars. On-chain strategies (MVRV, NVT), macro strategies (Hayes Liquidity), and trend-following.'}
        };
        const tf = tfMap[(v||'').toUpperCase()] || {c:'#9ca3af',l:'?',t:'Unknown',d:'Timeframe not classified'};
        return `<td><span class="insight-badge-wrap"><span style="display:inline-block;font-size:10px;font-weight:700;background:${tf.c}25;color:${tf.c};border:1px solid ${tf.c}66;border-radius:4px;padding:1px 6px;letter-spacing:0.5px;white-space:nowrap">${tf.l}</span><div class="insight-tooltip" style="border-top:3px solid ${tf.c}"><div style="padding:10px 12px"><div style="font-size:13px;font-weight:700;color:${tf.c};margin-bottom:4px">${tf.t}</div><div style="font-size:11px;color:#cbd5e1;line-height:1.5">${tf.d}</div></div></div></span></td>`;
      }
      if (c.key === 'asset_class') return `<td>${acBadge(v)}</td>`;
      if (c.key === 'direction') return `<td>${dirBadge(v)}</td>`;
      if (c.key === 'entry_type') {
        const et = (v || p.order_type || '').toUpperCase();
        if (!et) return '<td style="color:var(--text-dim)">-</td>';
        const etColor = et === 'LIMIT' ? '#60a5fa' : et === 'MARKET' ? '#f59e0b' : 'var(--text-dim)';
        const etTip = et === 'LIMIT' ? 'Limit order - waits at specified price for better fill' : et === 'MARKET' ? 'Market order - immediate execution at current price' : et;
        return `<td><span style="display:inline-block;font-size:10px;background:${etColor}15;color:${etColor};border:1px solid ${etColor}40;border-radius:3px;padding:0 4px;cursor:help;white-space:nowrap" title="${etTip}">${et}</span></td>`;
      }
      if (c.key === '_livePrice') {
        const lp = p._livePrice || parseFloat(p.current_price) || parseFloat(p.live_price);
        if (!lp) return '<td class="num" style="color:var(--text-dim)">-</td>';
        return `<td class="num" style="color:var(--cyan)">${Number(lp).toPrecision(6)}</td>`;
      }
      if (c.key === '_pos_status') {
        if (p._resolved_live === 'TP_HIT' || p.status === 'TP_HIT' || p.outcome === 'TP_HIT') {
          return '<td><span style="color:#22c55e;font-weight:bold;font-size:10px">TP HIT</span></td>';
        }
        if (p._resolved_live === 'SL_HIT' || p.status === 'SL_HIT' || p.outcome === 'SL_HIT') {
          return '<td><span style="color:#ef4444;font-weight:bold;font-size:10px">SL HIT</span></td>';
        }
        // v99.0: Zombie pick detection - warn if price already past TP (do NOT enter)
        const _lp = p._livePrice || p.current_price;
        const _tp = parseFloat(p.take_profit || p.tp_price || 0);
        const _ep = parseFloat(p.entry_price || 0);
        const _dir = (p.direction || p.signal_type || '').toUpperCase();
        if (_lp && _tp > 0 && _ep > 0) {
          if ((_dir === 'LONG' || _dir === 'BUY') && _lp >= _tp) {
            return '<td><span style="color:#f59e0b;font-weight:bold;font-size:9px;background:rgba(245,158,11,0.15);padding:2px 6px;border-radius:4px" title="Price already exceeded TP target - DO NOT ENTER new position">PAST TP</span></td>';
          }
          if ((_dir === 'SHORT' || _dir === 'SELL') && _lp <= _tp) {
            return '<td><span style="color:#f59e0b;font-weight:bold;font-size:9px;background:rgba(245,158,11,0.15);padding:2px 6px;border-radius:4px" title="Price already exceeded TP target - DO NOT ENTER new position">PAST TP</span></td>';
          }
        }
        const pnl = p.pnl_pct;
        if (pnl == null) return '<td style="color:var(--text-dim);font-size:10px">OPEN</td>';
        if (pnl > 0) return '<td style="color:var(--green);font-size:10px;font-weight:600">WINNING</td>';
        if (pnl < 0) return '<td style="color:var(--orange);font-size:10px;font-weight:600">LOSING</td>';
        return '<td style="color:var(--text-dim);font-size:10px">FLAT</td>';
      }
      if (c.key === 'pnl_pct') {
        // Client-side PnL computation if server didn't provide it and we have live price
        let pnl = v;
        if (pnl == null && p._livePrice && p.entry_price) {
          const entry = parseFloat(p.entry_price);
          const dir = (p.direction || '').toUpperCase();
          if (entry > 0) {
            pnl = dir === 'SHORT'
              ? ((entry - p._livePrice) / entry * 100)
              : ((p._livePrice - entry) / entry * 100);
            pnl = parseFloat(pnl.toFixed(2));
          }
        }
        // Cap outlier PnL from bad entry prices
        if (pnl != null && Math.abs(pnl) > 500) { pnl = null; }
        return `<td class="num ${pnlClass(pnl)}">${fmtPct(pnl)}</td>`;
      }
      if (c.key === 'confidence') {
        const pct = v != null ? (v * 100).toFixed(0) : null;
        const _stLow = (p.strategy||'').toLowerCase();
        const _sysLow = (p.source_system||'').toLowerCase();
        const isCopyTrader = _stLow.includes('copy_') || _stLow.includes('clone_') || _stLow.includes('hl_') || _sysLow.includes('copy');
        const confColor = isCopyTrader ? '#a78bfa' : (pct != null ? (pct >= 70 ? 'var(--green)' : pct >= 50 ? 'var(--yellow)' : 'var(--red)') : 'var(--text-dim)');
        const confSrc = isCopyTrader ? 'COPY TRADER' : 'strategy';
        const confWarn = isCopyTrader ? ' WARNING: Copy trader confidence is inflated (IC=-0.140). Higher confidence = WORSE performance.' : '';
        const confTip = `Confidence: ${pct != null ? pct+'%' : 'n/a'} (source: ${confSrc}).${confWarn}`;
        return `<td class="num" style="color:${confColor};cursor:help" title="${confTip}">${v != null ? fmt(v, 2) : '\u2014'}</td>`;
      }
      if (c.key === 'rsi_at_entry') {
        let rsi = p.rsi_at_entry || p.rsi || p.rsi_14 || null;
        if (rsi == null) try { rsi = JSON.parse(p.ml_features_at_entry || '{}').rsi_at_entry; } catch(e) {}
        if (rsi == null) try { rsi = p.sb_rsi_at_entry; } catch(e) {}
        var rsiNum = rsi != null ? Number(rsi) : NaN;
        if (Number.isFinite(rsiNum)) {
          const rc = rsiNum > 70 ? '#ef4444' : rsiNum < 30 ? '#22c55e' : 'var(--text)';
          var _rsiTag = (p.rsi_source === "yfinance_1d") ? " 1D" : ""; return '<td class="num" style="color:' + rc + '" title="RSI-14' + _rsiTag + ': ' + Math.round(rsiNum) + ' (' + (rsiNum > 70 ? 'Overbought - consider SHORT' : rsiNum < 30 ? 'Oversold - consider LONG' : 'Neutral') + ')">' + Math.round(rsiNum) + _rsiTag + '</td>';
        }
        // Lazy-fetch RSI for Binance USDT spot symbols only (same as generator enrichment).
        var sym = (p.symbol || '').toUpperCase().replace(/-/g, '');
        if (!window._rsiCache) window._rsiCache = {};
        if (!window._rsiFetchAttempts) window._rsiFetchAttempts = {};
        if (!window._rsiInFlight) window._rsiInFlight = {};
        if (sym && (sym.endsWith('USDT') || sym.endsWith('USDC'))) {
          if (window._rsiCache[sym]) {
            var rv = window._rsiCache[sym];
            var rc2 = rv > 70 ? '#ef4444' : rv < 30 ? '#22c55e' : 'var(--text)';
            return '<td class="num" style="color:' + rc2 + '" title="RSI-14 (live): ' + rv + '">' + rv + '</td>';
          }
          var rAtt = window._rsiFetchAttempts[sym] || 0;
          if (rAtt < 2 && !window._rsiInFlight[sym]) {
            window._rsiInFlight[sym] = true;
            window._rsiFetchAttempts[sym] = rAtt + 1;
            fetchBinanceKlinesWithFailover(sym, '1h', 15)
              .then(function (k) {
                delete window._rsiInFlight[sym];
                if (!k || !k.length) return;
                var closes = k.map(function (c) { return parseFloat(c[4]); });
                var gains = 0, losses = 0;
                for (var i = 1; i < closes.length; i++) {
                  var d = closes[i] - closes[i - 1];
                  if (d > 0) gains += d; else losses -= d;
                }
                gains /= 14; losses /= 14;
                var rs = losses === 0 ? 100 : gains / losses;
                window._rsiCache[sym] = Math.round(100 - 100 / (1 + rs));
                if (typeof renderPicks === 'function') setTimeout(renderPicks, 80);
              })
              .catch(function () { delete window._rsiInFlight[sym]; });
            return '<td class="num" style="color:var(--text-dim)" title="RSI loading (Binance)...">...</td>';
          }
        }
        return '<td class="num" style="color:#6b7280" title="RSI not in pick payload. Crypto: lazy-filled from Binance 1h klines. Non-crypto (forex/equity/commodity): enriched from yfinance daily bars by dashboard generator.">-</td>';
      }
      if (c.key === 'volume_ratio') {
        let vol = p.volume_ratio || p.vol_ratio || p.volume_acceleration || null;
        if (vol == null) try { vol = JSON.parse(p.ml_features_at_entry || '{}').volume_ratio; } catch(e) {}
        if (vol == null) try { vol = p.sb_volume_ratio; } catch(e) {}
        var volNum = vol != null ? Number(vol) : NaN;
        if (Number.isFinite(volNum) && volNum >= 0) {
          const vc = volNum > 2 ? '#22c55e' : volNum < 1 ? '#6b7280' : 'var(--text)';
          return '<td class="num" style="color:' + vc + ';' + (volNum > 2 ? 'font-weight:700' : '') + '" title="Volume ratio vs 20-period average: ' + volNum.toFixed(1) + 'x (' + (volNum > 2 ? 'High volume confirmation' : volNum < 1 ? 'Low volume - weak signal' : 'Normal volume') + ')">' + volNum.toFixed(1) + 'x</td>';
        }
        var sym2 = (p.symbol || '').toUpperCase().replace(/-/g, '');
        if (!window._volCache) window._volCache = {};
        if (!window._volFetchAttempts) window._volFetchAttempts = {};
        if (!window._volInFlight) window._volInFlight = {};
        if (sym2 && (sym2.endsWith('USDT') || sym2.endsWith('USDC'))) {
          if (window._volCache[sym2]) {
            var vv = window._volCache[sym2];
            var vc2 = vv > 2 ? '#22c55e' : vv < 1 ? '#6b7280' : 'var(--text)';
            return '<td class="num" style="color:' + vc2 + '" title="Vol ratio (live): ' + vv + 'x">' + vv + 'x</td>';
          }
          var vAtt = window._volFetchAttempts[sym2] || 0;
          if (vAtt < 2 && !window._volInFlight[sym2]) {
            window._volInFlight[sym2] = true;
            window._volFetchAttempts[sym2] = vAtt + 1;
            fetchBinanceKlinesWithFailover(sym2, '1h', 21)
              .then(function (k) {
                delete window._volInFlight[sym2];
                if (!k || k.length < 21) return;
                var vols = k.map(function (c) { return parseFloat(c[5]); });
                var avg20 = 0; for (var i = 0; i < 20; i++) avg20 += vols[i]; avg20 /= 20;
                window._volCache[sym2] = avg20 > 0 ? Math.round(vols[20] / avg20 * 10) / 10 : 1;
                if (typeof renderPicks === 'function') setTimeout(renderPicks, 80);
              })
              .catch(function () { delete window._volInFlight[sym2]; });
            return '<td class="num" style="color:var(--text-dim)" title="Volume loading (Binance)...">...</td>';
          }
        }
        return '<td class="num" style="color:#6b7280" title="Volume ratio not in pick payload. Crypto: lazy-filled from Binance. Non-crypto: enriched from yfinance by dashboard generator (forex may lack volume).">-</td>';
      }
      if (c.key === 'regime_at_entry') {
        const reg = p.regime_at_entry || p.regime_trend_direction || p.hmm_regime || p.regime_at_signal || window._marketRegime || '';
        const r = reg.toLowerCase();
        // Granular regime states from regime_flip_detector
        if (r === 'weakening_bull') return '<td class="num" title="WEAKENING BULL - momentum fading, tighten stops on LONGs"><span style="background:#eab30833;color:#eab308;padding:1px 5px;border-radius:3px;font-size:10px;font-weight:700">W.BULL</span></td>';
        if (r === 'weakening_bear') return '<td class="num" title="WEAKENING BEAR - bear losing steam, reduce SHORT conviction"><span style="background:#f9731633;color:#f97316;padding:1px 5px;border-radius:3px;font-size:10px;font-weight:700">W.BEAR</span></td>';
        if (r === 'leaning_bull') return '<td class="num" title="LEANING BULL - early bullish signals, favor LONG with smaller size"><span style="background:#86efac33;color:#86efac;padding:1px 5px;border-radius:3px;font-size:10px;font-weight:700">L.BULL</span></td>';
        if (r === 'leaning_bear') return '<td class="num" title="LEANING BEAR - early bearish signals, favor SHORT with smaller size"><span style="background:#fca5a533;color:#fca5a5;padding:1px 5px;border-radius:3px;font-size:10px;font-weight:700">L.BEAR</span></td>';
        // Legacy regime states
        if (r.includes('bull') || r.includes('trend')) return '<td class="num" title="BULLISH regime - favor LONG positions"><span style="background:#22c55e33;color:#22c55e;padding:1px 5px;border-radius:3px;font-size:10px;font-weight:700">BULL</span></td>';
        if (r.includes('bear') || r.includes('crash') || r.includes('crisis')) return '<td class="num" title="BEARISH regime - favor SHORT positions, 81% of LONGs losing"><span style="background:#ef444433;color:#ef4444;padding:1px 5px;border-radius:3px;font-size:10px;font-weight:700">BEAR</span></td>';
        if (r.includes('chop') || r.includes('rang') || r.includes('neutral')) return '<td class="num" title="NEUTRAL/CHOPPY regime - reduce position sizes, both directions risky"><span style="background:#eab30833;color:#eab308;padding:1px 5px;border-radius:3px;font-size:10px;font-weight:700">CHOP</span></td>';
        return '<td class="num" style="color:var(--text-dim)" title="Market regime not detected">\u2014</td>';
      }
      if (c.key === 'bt_win_rate') return `<td class="num">${v != null ? fmt(v,1)+'%' : '-'}</td>`;
      if (c.key === 'bt_profit_factor') return `<td class="num">${v != null ? fmt(v,2) : '-'}</td>`;
      if (c.key === 'verified_edge') {
        var vt = (typeof getVerifiedTier === 'function') ? getVerifiedTier(p) : {tier:null};
        if (vt.tier === 'GOLDEN') {
          var cs = vt.combo_stats || {}, ss = vt.strat_stats || {};
          var tip = 'GOLDEN: ' + (p.strategy || '?') + ' on ' + (p.symbol || '?') + ' has WR ' + cs.wr.toFixed(1) + '% / PF ' + cs.pf.toFixed(2) + ' on n=' + cs.n + ' historical closes. Strategy overall is not decayed. Combo sum PnL: ' + (cs.sum >= 0 ? '+' : '') + cs.sum.toFixed(1) + '%.';
          return '<td><span class="verified-edge-badge-golden" title="' + tip.replace(/"/g, '&quot;') + '">&#x1F451; GOLDEN</span></td>';
        }
        if (vt.tier === 'VERIFIED') {
          var ss2 = vt.strat_stats || {};
          var tip2 = 'VERIFIED: ' + (p.strategy || '?') + ' has WR ' + ss2.wr.toFixed(1) + '% / PF ' + ss2.pf.toFixed(2) + ' on n=' + ss2.n + ' closes across all symbols (strategy-wide, not symbol-specific). Combo WR for this exact symbol is not yet at 60%+ n=5.';
          return '<td><span class="verified-edge-badge-verified" title="' + tip2.replace(/"/g, '&quot;') + '">&#x2713; VERIFIED</span></td>';
        if (vt.tier === 'TRACK') {
          var tc = vt.combo_stats || vt.strat_stats || {};
          var level = vt.combo_stats ? 'combo' : 'strategy-wide';
          var tip3 = 'TRACK (' + level + '): ' + (p.strategy || '?') + ' on ' + (p.symbol || '?') + ' has WR ' + (tc.wr||0).toFixed(1) + '% / PF ' + (tc.pf != null ? tc.pf.toFixed(2) : 'N/A') + ' on n=' + (tc.n||0) + ' closes (thin sample — does not qualify for GOLDEN/VERIFIED).';
          return '<td><span class="verified-edge-badge-track" title="' + tip3.replace(/"/g, '&quot;') + '">&#x1F50D; TRACK</span></td>';
        }
        }
        return '<td class="num" style="color:#475569" title="No verified track record — neither the (strategy, symbol) combo nor the strategy overall meets the GOLDEN/VERIFIED bar. See EDGE column tooltip for criteria.">&mdash;</td>';
      }
      if (c.key === 'strat_fwd_wr') {
        // Normalize: stored as 0-1 fraction OR 0-100 percent depending on pipeline stage.
        let wr = v;
        if (wr == null) wr = p.forward_wr;
        if (wr == null) return '<td class="num" style="color:#6b7280" title="No forward WR populated (strat_fwd_wr / forward_wr absent). HC filter cannot gate this pick.">\u2014</td>';
        wr = Number(wr);
        if (wr > 0 && wr <= 1.5) wr = wr * 100;
        const capped = Math.min(wr, 100);
        const wrColor = capped >= 55 ? 'var(--green)' : capped >= 45 ? 'var(--yellow)' : 'var(--red)';
        const nTrades = p.strat_fwd_trades || p.forward_trades || 0;
        const tip = `Strategy-wide forward WR: ${capped.toFixed(1)}% on ${nTrades} closed trades. HC gates: >=45% base, >=50% FOREX edge.`;
        return `<td class="num" style="color:${wrColor};font-weight:600" title="${tip}">${capped.toFixed(0)}%</td>`;
      }
      if (c.key === 'strat_fwd_trades') {
        const n = p.strat_fwd_trades != null ? p.strat_fwd_trades : p.forward_trades;
        if (n == null) return '<td class="num" style="color:#6b7280" title="No forward trade count (strat_fwd_trades / forward_trades absent).">\u2014</td>';
        const nNum = parseInt(n, 10) || 0;
        const nColor = nNum >= 30 ? 'var(--green)' : nNum >= 5 ? 'var(--yellow)' : 'var(--red)';
        const tip = `Strategy has ${nNum} closed trades in forward tracking. HC gate requires N>=5. 30+ = statistically reliable, 5-29 = borderline, <5 = rejected by HC Gate 4.`;
        return `<td class="num" style="color:${nColor}" title="${tip}">${nNum}</td>`;
      }
      // Recent performance metrics for top 5?10 picks
      if (c.key === 'recent_pnl') {
        const cls = v != null ? (v > 0 ? 'pnl-pos' : v < 0 ? 'pnl-neg' : '') : '';
        const strat = (p.strategy||'').replace(/'/g,'\\\'');
        const sys = (p.source_system||'').replace(/'/g,'\\\'');
        return `<td class="num ${cls}" style="cursor:pointer;text-decoration:underline dotted" onclick="showStratHistory('${strat}','${sys}')" title="Click to see historical trades">${v != null ? fmtPct(v) : '-'}</td>`;
      }
      if (c.key === 'recent_max_dd') return `<td class="num" style="color:${v != null && v < 5 ? 'var(--green)' : 'var(--red)'}">${v != null ? fmt(v,1)+'%' : '-'}</td>`;
      if (c.key === 'recent_score') return `<td class="num" style="color:${v != null && v >= 70 ? 'var(--green)' : v >= 45 ? 'var(--yellow)' : 'var(--red)'}">${v != null ? v : '-'}</td>`;
      if (c.key === 'rr_ratio') {
        // Compute client-side if server didn't provide it
        let rr = v;
        if (rr == null) {
          const e2 = parseFloat(p.entry_price)||0, t2 = parseFloat(p.take_profit)||0, s2 = parseFloat(p.stop_loss)||0;
          if (e2 && t2 && s2 && Math.abs(e2-s2) > 0) rr = Math.abs(t2-e2)/Math.abs(e2-s2);
        }
        if (rr == null) return '<td class="num" style="color:var(--text-dim)">-</td>';
        const rrColor = rr >= 2 ? 'var(--green)' : rr >= 1 ? 'var(--yellow)' : 'var(--red)';
        const rrTip = `Reward:Risk = ${rr.toFixed(2)}:1. ${rr >= 2 ? 'Excellent' : rr >= 1.5 ? 'Good' : rr >= 1 ? 'Fair' : 'Poor'} risk profile.`;
        return `<td class="num" style="color:${rrColor};cursor:help" title="${rrTip}">${rr.toFixed(2)}</td>`;
      }
      if (c.key === 'max_safe_leverage') {
        const lev = parseInt(v) || 2;
        const levColor = lev >= 20 ? '#22c55e' : lev >= 10 ? '#eab308' : lev >= 5 ? '#f97316' : '#ef4444';
        const levBg = lev >= 20 ? '#22c55e22' : lev >= 10 ? '#eab30822' : lev >= 5 ? '#f9731622' : '#ef444422';
        const factors = p.leverage_factors || {};
        const levWarn = p.leverage_warning || '';
        const bar = (label, sc, mx) => {
          const w = mx > 0 ? Math.round(sc / mx * 100) : 0;
          const bc = w >= 80 ? '#22c55e' : w >= 50 ? '#eab308' : '#ef4444';
          return `<div style="display:flex;align-items:center;gap:4px;font-size:11px;margin:2px 0"><span style="width:70px;text-align:right;color:#9ca3af">${label}</span><div style="flex:1;height:6px;background:#1e293b;border-radius:3px"><div style="width:${w}%;height:100%;background:${bc};border-radius:3px"></div></div><span style="width:24px;color:${bc}">${sc}/${mx}</span></div>`;
        };
        let tipHtml = '<div style="min-width:200px">';
        const fNames = {volatility:'Volatility',correlation:'Correlation',entry_quality:'Entry Quality',regime:'Regime',rr_quality:'R:R Quality',beta_score:'Beta'};
        for (const [fk, fl] of Object.entries(fNames)) {
          const fd = factors[fk];
          if (fd) {
            tipHtml += bar(fl, fd.score, fd.max);
            tipHtml += `<div style="font-size:9px;color:#6b7280;margin:0 0 4px 74px">${(fd.detail||'').replace(/"/g,'&quot;')}</div>`;
          }
        }
        const total = Object.values(factors).reduce((s,f) => s + (f.score||0), 0);
        tipHtml += `<div style="border-top:1px solid #334155;margin-top:4px;padding-top:4px;font-size:11px;color:#e2e8f0">Total: <b style="color:${levColor}">${total}/30</b> ? Max <b style="color:${levColor}">${lev}x</b></div>`;
        if (levWarn) tipHtml += `<div style="margin-top:4px;font-size:10px;color:#fca5a5;font-weight:600">${levWarn.replace(/"/g,'&quot;')}</div>`;
        tipHtml += '</div>';
        return `<td class="num" style="position:relative"><span class="insight-badge-wrap"><span style="display:inline-block;font-size:11px;font-weight:700;background:${levBg};color:${levColor};border:1px solid ${levColor}66;border-radius:4px;padding:1px 6px;cursor:help">${lev}x</span><div class="insight-tooltip" style="border-top:3px solid ${levColor}">${tipHtml}</div></span></td>`;
      }
      if (c.key === 'entry_price') return `<td class="num">${v ? Number(v).toPrecision(6) : '-'}</td>`;
      if (c.key === 'current_price') {
        const lp = p._livePrice || p.current_price;
        if (!lp) return '<td class="num" style="color:var(--text-dim)">-</td>';
        const entry2 = parseFloat(p.entry_price) || 0;
        const priceColor = entry2 ? (lp >= entry2 ? (p.direction === 'SHORT' ? 'var(--red)' : 'var(--green)') : (p.direction === 'SHORT' ? 'var(--green)' : 'var(--red)')) : 'var(--text)';
        const liveIcon = p._livePrice ? '<span style="color:#22c55e;font-size:9px;margin-right:2px" title="Live price via ' + (_livePriceState.api||'API') + ' - auto-refreshes every 30s">\u25CF</span>' : '';
        let breachBadge = '';
        if (p._resolved_live === 'TP_HIT') breachBadge = ' <span style="font-size:9px;background:#22c55e33;color:#22c55e;border:1px solid #22c55e66;border-radius:3px;padding:0 3px;font-weight:700" title="Take Profit hit!">TP HIT \u2713</span>';
        else if (p._resolved_live === 'SL_HIT') breachBadge = ' <span style="font-size:9px;background:#ef444433;color:#fca5a5;border:1px solid #ef444466;border-radius:3px;padding:0 3px;font-weight:700" title="Stop Loss hit!">SL HIT \u2717</span>';
        else if (p.status === 'TP_HIT') breachBadge = ' <span style="font-size:9px;background:#22c55e33;color:#22c55e;border-radius:3px;padding:0 3px">TP HIT</span>';
        else if (p.status === 'SL_HIT') breachBadge = ' <span style="font-size:9px;background:#ef444433;color:#fca5a5;border-radius:3px;padding:0 3px">SL HIT</span>';
        return `<td class="num" style="color:${priceColor};font-weight:600">${liveIcon}${Number(lp).toPrecision(6)}${breachBadge}</td>`;
      }
      if (c.key === 'take_profit') return `<td class="num" style="color:var(--green)">${v ? Number(v).toPrecision(6) : '-'}</td>`;
      if (c.key === 'stop_loss') return `<td class="num" style="color:var(--red)">${v ? Number(v).toPrecision(6) : '-'}</td>`;
      if (c.key === 'source_system') {
        const sUrl = sysLinks[v]; const sDisp = (v||'').replace(/_/g, ' ');
        const sysData = (D.systems||[]).find(s => s.name === v);
        const sysWr = sysData ? fmt(Math.min(sysData.win_rate, 100)) + '% WR' : '';
        const sysClosed = sysData ? sysData.closed_picks + ' closed' : '';
        const sysPnl = sysData ? fmtPct(sysData.total_pnl_pct) + ' PnL' : '';
        const sysPf = sysData && sysData.profit_factor != null ? 'PF ' + fmt(sysData.profit_factor,2) : '';
        const tierInfo = getTrustTier(p);
        const tierLabel = tierInfo.tier;
        const tierReason = tierInfo.reason || '';
        // Build rich tier tooltip with historical stats
        const _ts = window._tierStats || {};
        const _tsd = _ts[tierLabel] || {};
        let sysTip = tierLabel + ' tier';
        if (_tsd.trades) {
          sysTip += ` | ${_tsd.wr}% WR (${_tsd.wins}W/${_tsd.losses}L from ${_tsd.trades} trades)`;
          sysTip += ` | Avg: ${_tsd.avg_pnl >= 0 ? '+' : ''}${_tsd.avg_pnl}%`;
          sysTip += ` | Best: +${_tsd.max_pnl}% | Worst: ${_tsd.min_pnl}%`;
          sysTip += ` | Total PnL: ${_tsd.total_pnl >= 0 ? '+' : ''}${_tsd.total_pnl}%`;
          sysTip += ` | ${_tsd.strat_count} strategies`;
          sysTip += ` | Updated: ${_tsd.updated || 'N/A'}`;
        }
        if (sysWr) sysTip += ' | System: ' + sysWr + ' (' + sysClosed + ') | ' + sysPnl + ' | ' + sysPf;
        if (tierReason) sysTip += ' | ' + tierReason;
        // Detect killed/dead systems from probation reason
        const isKilled = tierReason.includes('KILLED') || tierReason.includes('BROKEN');
        const _tierColors = {PROVEN:'#22c55e', DEVELOPING:'#60a5fa', WATCH:'#f59e0b', SANDBOX:'#eab308', PROBATION:'#f59e0b', DEMOTED:'#ef4444', UNPROVEN:'#ef4444'};
        const _tierColor = _tierColors[tierLabel] || '#6b7280';
        const tierBadge = tierLabel === 'PROVEN' ? `<span style="color:#22c55e;font-size:9px;margin-left:3px" title="${sysTip}">\u2605</span>`
          : tierLabel === 'DEVELOPING' ? `<span style="color:#60a5fa;font-size:9px;margin-left:3px;background:#60a5fa18;padding:0 3px;border-radius:2px" title="${sysTip}">DEV</span>`
          : tierLabel === 'PROBATION' && isKilled ? `<span style="color:#ef4444;font-size:9px;margin-left:3px;background:rgba(239,68,54,0.15);padding:0 4px;border-radius:2px" title="${sysTip}">DEAD</span>`
          : tierLabel === 'PROBATION' ? `<span style="color:#f59e0b;font-size:9px;margin-left:3px" title="${sysTip}">\u26a0</span>`
          : tierLabel === 'DEMOTED' ? `<span style="color:#ef4444;font-size:9px;margin-left:3px" title="${sysTip}">\u2716</span>`
          : tierLabel === 'UNPROVEN' ? `<span style="color:#ef4444;font-size:9px;margin-left:3px;background:rgba(239,68,54,0.15);padding:0 4px;border-radius:2px" title="${sysTip}">0 TRADES</span>`
          : '';
        // Style killed systems with dimmed/strikethrough text
        const nameStyle = isKilled ? 'opacity:0.5;text-decoration:line-through' : '';
        const link = sUrl ? `<a href="${sUrl}" target="_blank" style="color:var(--cyan);${nameStyle}" title="${sysTip}">${sDisp}</a>` : `<span style="${nameStyle}" title="${sysTip}">${sDisp}</span>`;
        let pmBadge = '';
        if ((v||'').toLowerCase().includes('prediction_market') || (v||'').toLowerCase().startsWith('pm_')) {
          let pmConfText = '';
          if (p.agreement_level) pmConfText += ' | Agree: ' + p.agreement_level;
          if (p.consensus_wr) pmConfText += ' | WR: ' + p.consensus_wr + '%';
          const pmCount = p.source_count ?? p.agreement_count;
          if (pmCount) pmConfText += ' | Count: ' + pmCount;
          pmBadge = ` <span style="font-size:9px;background:#9333ea33;color:#c084fc;border:1px solid #9333ea66;border-radius:3px;padding:0 3px;font-weight:700" title="Prediction Market Signal${pmConfText}">\ud83d\udd2e PM</span>`;
        }
        return `<td style="cursor:help">${link}${pmBadge}${tierBadge}</td>`;
      }
      if (c.key === 'timestamp') return `<td style="white-space:nowrap;font-size:11px">${toEST(v)}</td>`;
      if (c.key === 'closed_at') {
        const cv = p.closed_at || p.resolved_at || '';
        return `<td style="white-space:nowrap;font-size:11px">${cv ? toEST(cv) : '<span style="color:var(--text-dim)">\u2014</span>'}</td>`;
      }
      if (c.key === 'price_position') return priceGauge(p);
      if (c.key === 'tp_remaining_pct' || c.key === 'sl_remaining_pct') {
        if (v == null) return '<td class="num" style="color:var(--text-dim)">-</td>';
        const color = c.key === 'tp_remaining_pct'
          ? (v <= 30 ? 'var(--green)' : v <= 60 ? 'var(--yellow)' : 'var(--text-dim)')
          : (v >= 70 ? 'var(--green)' : v >= 40 ? 'var(--yellow)' : 'var(--red)');
        return `<td class="num" style="color:${color}">${fmt(v)}%</td>`;
      }
      if (c.key === 'dist_sl_pct') {
        const entry = parseFloat(p.entry_price), sl = parseFloat(p.stop_loss);
        if (!entry || !sl) return '<td class="num" style="color:var(--text-dim)">\u2014</td>';
        let distPct = ((sl - entry) / entry * 100);
        if (p.direction === 'SHORT') distPct = -distPct;
        const color = Math.abs(distPct) <= 2 ? 'var(--yellow)' : Math.abs(distPct) <= 5 ? 'var(--text)' : 'var(--red)';
        return `<td class="num" style="color:${color}">${distPct >= 0 ? '+' : ''}${distPct.toFixed(2)}%</td>`;
      }
      if (c.key === 'age_hours') {
        if (v == null) return '<td class="num" style="color:var(--text-dim)">\u2014</td>';
        const color = v <= 4 ? 'var(--green)' : v <= 24 ? 'var(--yellow)' : v <= 48 ? 'var(--orange)' : 'var(--red)';
        const label = v < 1 ? Math.round(v*60)+'m' : v < 24 ? fmt(v,1)+'h' : fmt(v/24,1)+'d';
        return `<td class="num" style="color:${color}" title="${p.timestamp || ''}">${label}</td>`;
      }
      if (c.key === 'timestamp') {
        if (!v) return '<td class="num" style="color:var(--text-dim)">\u2014</td>';
        try {
          let ts = String(v).trim();
          if (!/[Z+-]\d{2}:?\d{2}$/.test(ts) && !ts.endsWith('Z')) ts += 'Z';
          const d = new Date(ts);
          if (isNaN(d.getTime())) return '<td class="num" style="color:var(--text-dim)">\u2014</td>';
          const est = d.toLocaleString('en-US', {timeZone:'America/New_York',month:'short',day:'numeric',hour:'numeric',minute:'2-digit',hour12:true});
          return `<td class="num" style="color:var(--text-dim);font-size:10px;white-space:nowrap">${est}</td>`;
        } catch(e) { return `<td class="num" style="color:var(--text-dim);font-size:10px">${String(v).slice(0,16)}</td>`; }
      }
      // 2026-04-12: Strategy trust badge — forward-validated trust indicators
      if (c.key === 'strategy') {
        const sn = String(v || '').toLowerCase().trim();
        let badge = '';
        // PROVEN: BT PF >= 1.5 AND FwdWR >= 45% AND FwdN >= 50
        const proven = {
          'st_fear_greed_contrarian':  {wr:82.6,pf:11.75,fwr:79.9,fn:723},
          'strong consensus':         {wr:64.7,pf:3.00,fwr:65.0,fn:120},
          'forex_rsi2_mean_reversion': {wr:48.2,pf:3.69,fwr:50.0,fn:326},
          'st_obv_support_divergence': {wr:64.6,pf:2.76,fwr:59.3,fn:297},
          'bollinger mr':             {wr:50.0,pf:1.33,fwr:50.0,fn:78},
          'futures_momentum':         {wr:44.7,pf:1.39,fwr:46.9,fn:211},
        };
        // BT-FWD GAP: BT looks good but forward underperforms
        const gap = {
          'st_multi_day_momentum':      {wr:71.2,pf:7.72,fwr:44.0,fn:125},
          'st_rsi_momentum_confluence': {wr:52.3,pf:1.64,fwr:35.8,fn:371},
          'quan_engine_scalp':          {wr:47.2,pf:1.64,fwr:37.9,fn:2435},
        };
        for (const [k,d] of Object.entries(proven)) {
          if (sn.includes(k)) {
            badge = ` <span title="Forward-proven: ${d.wr}% WR / PF ${d.pf} on closed + FwdWR ${d.fwr}% on ${d.fn} forward trades. Both backtest and forward data confirm edge." style="cursor:help;font-size:9px;background:rgba(34,197,94,0.15);color:#86efac;border:1px solid rgba(34,197,94,0.4);border-radius:3px;padding:0 4px;margin-left:3px;white-space:nowrap">\u{1F3C6}</span>`;
            break;
          }
        }
        if (!badge) {
          for (const [k,d] of Object.entries(gap)) {
            if (sn.includes(k)) {
              badge = ` <span title="Backtest-forward gap: BT ${d.wr}% WR / PF ${d.pf} looks good, but forward WR is ${d.fwr}% on ${d.fn} trades. The backtest may be overfitted or regime-dependent." style="cursor:help;font-size:9px;background:rgba(249,115,22,0.15);color:#fdba74;border:1px solid rgba(249,115,22,0.4);border-radius:3px;padding:0 4px;margin-left:3px;white-space:nowrap">\u{26A0}\u{FE0F}</span>`;
              break;
            }
          }
        }
        // SCALP mode warning — 182 trades at 36.8% WR, confirmed drain
        if (!badge) {
          var tf = String(p.trade_timeframe || '').toUpperCase();
          if (tf === 'SCALP') {
            badge = ' <span title="SCALP mode: 182 historical trades at 36.8% WR — significantly underperforms SWING mode (46.3% WR). Consider avoiding SCALP-timeframe picks." style="cursor:help;font-size:9px;background:rgba(239,68,68,0.15);color:#fca5a5;border:1px solid rgba(239,68,68,0.4);border-radius:3px;padding:0 4px;margin-left:3px;white-space:nowrap">\u26A0 SCALP</span>';
          }
        }
        return `<td>${v || '-'}${badge}</td>`;
      }
      return `<td>${v || '-'}</td>`;
    }).join('');
    // Signal insight: golden glow for proven picks, red tint for danger
    const si = p._signalInsight;
    let trStyle = '';
    let insightBadge = '';
    const _pmHigh = (p.source_system === 'pm_consensus_5plus' || parseInt(p.agreement_level||0) >= 5);
    if (_pmHigh && (!si || si.tier !== 'GOLDEN')) {
        trStyle = ' style="background:linear-gradient(90deg,rgba(147,51,234,0.1) 0%,transparent 60%);box-shadow:inset 4px 0 0 #c084fc"';
    }
    if (si && !trStyle) {
      if (si.tier === 'GOLDEN') {
        trStyle = ' style="background:linear-gradient(90deg,rgba(251,191,36,0.08) 0%,transparent 60%);box-shadow:inset 3px 0 0 #fbbf24"';
        insightBadge = `<span title="${si.detail}" style="cursor:help;font-size:9px;font-weight:700;background:#fbbf2433;color:#fbbf24;border:1px solid #fbbf2466;border-radius:3px;padding:0 4px;margin-left:4px;white-space:nowrap;animation:goldPulse 2s ease-in-out infinite">${si.icon} ${si.label}</span>`;
      } else if (si.tier === 'DANGER') {
        trStyle = ' style="background:linear-gradient(90deg,rgba(239,68,68,0.06) 0%,transparent 60%);box-shadow:inset 3px 0 0 #ef4444"';
        insightBadge = `<span title="${si.detail}" style="cursor:help;font-size:9px;font-weight:700;background:#ef444422;color:#fca5a5;border:1px solid #ef444444;border-radius:3px;padding:0 4px;margin-left:4px;white-space:nowrap">${si.icon} ${si.label}</span>`;
      } else if (si.tier === 'WARNING') {
        trStyle = ' style="background:linear-gradient(90deg,rgba(249,115,22,0.05) 0%,transparent 60%);box-shadow:inset 3px 0 0 #f97316"';
        insightBadge = `<span title="${si.detail}" style="cursor:help;font-size:9px;background:#f9731622;color:#fdba74;border:1px solid #f9731644;border-radius:3px;padding:0 4px;margin-left:4px;white-space:nowrap">${si.icon} ${si.label}</span>`;
      } else if (si.tier === 'STRONG') {
        trStyle = ' style="background:linear-gradient(90deg,rgba(34,197,94,0.06) 0%,transparent 60%);box-shadow:inset 3px 0 0 #22c55e"';
        insightBadge = `<span title="${si.detail}" style="cursor:help;font-size:9px;background:#22c55e22;color:#86efac;border:1px solid #22c55e44;border-radius:3px;padding:0 4px;margin-left:4px;white-space:nowrap">${si.icon} ${si.label}</span>`;
      } else if (si.tier === 'GOOD') {
        insightBadge = `<span title="${si.detail}" style="cursor:help;font-size:9px;background:#60a5fa22;color:#93c5fd;border:1px solid #60a5fa44;border-radius:3px;padding:0 4px;margin-left:4px;white-space:nowrap">${si.icon} ${si.label}</span>`;
      }
    }
    // Inject insight badge after strategy column
    const finalTds = tds.replace(/(<td>[^<]*stratTooltipHtml|<td>[^<]*<\/td>)/, (match, offset) => match);
    // Tier-routing: apply visual prominence by display_tier (set by dashboard generator)
    // ELITE = top gold glow (overrides other styles), PREMIUM = green glow, WATCH = dimmed
    const _dt = p.display_tier || '';
    if (_dt === 'ELITE' && !trStyle) {
      trStyle = ' style="background:linear-gradient(90deg,rgba(251,191,36,0.13) 0%,transparent 70%);box-shadow:inset 5px 0 0 #fbbf24;border-bottom:1px solid rgba(251,191,36,0.08)"';
    } else if (_dt === 'PREMIUM' && !trStyle) {
      trStyle = ' style="background:linear-gradient(90deg,rgba(34,197,94,0.08) 0%,transparent 60%);box-shadow:inset 4px 0 0 #22c55e"';
    } else if (_dt === 'WATCH' && !trStyle) {
      trStyle = ' style="opacity:0.65"';
    }
    // Verified Edge — highest priority row class. Overrides _signalInsight/display_tier
    // when the pick's (strategy, symbol) combo is in the closed-ledger proven set.
    var _vt = (typeof getVerifiedTier === 'function') ? getVerifiedTier(p) : {tier:null};
    var _trClass = '';
    if (_vt.tier === 'GOLDEN') {
      _trClass = ' class="verified-edge-golden-row"';
      // If trStyle was set by _signalInsight/display_tier, keep it but layer the class
    } else if (_vt.tier === 'VERIFIED') {
      _trClass = ' class="verified-edge-verified-row"';
    }
    return `<tr${_trClass}${trStyle}>${tds}</tr>`;
  }).join('');
  return `<table class="data-table"><thead><tr>${hdrs}</tr></thead><tbody>${rows}</tbody></table>`;
}

// All available columns - user can toggle visibility via gear icon
const allActiveCols = [
  {key:'antigravity_score',label:'AGV', default:true, tip:'Antigravity Safe Trading Score (0-100). Institutional-grade safety metric. Incorporates Whale Intensity (WCI), ML Win Confidence, and Strategy Track Record.'},
  {key:'score',label:'Score', default:true},
  {key:'trust_score',label:'Trust', default:true, tip:'Trust Score (0-10). Combines: tier weight (0-7), freshness (+1), strategy edge (+1.5), regime alignment (+0.5). 8+ = HIGH (proven edge), 5-7 = MEDIUM (promising), 3-5 = LOW (early data). Prefer picks with Trust >= 5.'},
  {key:'_ic_regime',label:'Regime', default:true, tip:'Market regime at entry. BULL/BEAR/CHOPPY. Picks aligned with regime direction win more often.'},
  {key:'verified_edge',label:'EDGE', default:true, tip:'VERIFIED EDGE tier. GOLDEN / VERIFIED require at least one losing trade so profit factor is meaningful. GOLDEN = (strategy,symbol) n>=5, WR>=60%, PF>=1.5 and strategy not decayed. VERIFIED = strategy-wide n>=15, WR>=55%, PF>=1.3. TRACK = (strategy,symbol) combo or strategy has 3+ closes with at least 1 win, but does not meet GOLDEN/VERIFIED bar (thin sample — still learning). Blank = no track record. See updates/2026-04-14-strategy-consistency-audit.md.'},
  {key:'_ic_track',label:'Track', default:true, tip:'Track record. Bold = 3+ closes on this strategy+symbol. Italic = strategy-wide WR (strat_fwd_wr or forward_wr like FWD WR). Matching FWD WR means little symbol-specific history, not a bug.'},
  {key:'strat_fwd_wr',label:'FWD WR', default:true, tip:'FORWARD WIN RATE (strat_fwd_wr). Strategy-wide forward-test win rate from real closed trades. This is the SAME value the HIGH CONVICTION filter reads for the Forward WR >= 50% (FOREX) / Forward WR >= 45% (base gate) thresholds. Sortable and filterable. Green >=55%, Yellow 45-55%, Red <45%.'},
  {key:'strat_fwd_trades',label:'FWD N', default:true, tip:'FORWARD TRADE COUNT (strat_fwd_trades). Number of closed trades this strategy has produced. Larger N = more reliable FWD WR. HC filter requires N>=5 for base gate.'},
  {key:'_ic_htf',label:'HTF', default:true, tip:'Higher Timeframe alignment. Shows if the 4H/1D trend confirms the pick direction. Aligned = higher WR.'},
  {key:'_ic_strong',label:'Strong', default:true, tip:'Strong Signal flag. Primary: 5-filter gate (confidence >= 75%, HTF aligned, Trust >= MEDIUM). Fallback: pick.strong or pick.strong_signal pipeline flags when map lookup misses.'},
  {key:'symbol',label:'Symbol', default:true},
  {key:'direction',label:'Dir', default:true},
  {key:'source_system',label:'System', default:true},
  {key:'strategy',label:'Strategy', default:true},
  {key:'trade_timeframe',label:'TF', default:true},
  {key:'entry_price',label:'Entry', default:true},
  {key:'current_price',label:'Current', default:true},
  {key:'entry_type',label:'Order', default:false},
  {key:'take_profit',label:'TP', default:true},
  {key:'stop_loss',label:'SL', default:true},
  {key:'confidence',label:'Conf', default:true},
  {key:'rsi_at_entry', label:'RSI', default:true},
  {key:'volume_ratio', label:'VOL', default:true},
  {key:'regime_at_entry', label:'REGIME', default:true},
  {key:'_livePrice',label:'Price', default:true},
  {key:'pnl_pct',label:'PnL%', default:true},
  {key:'_pos_status',label:'POS', default:true},
  {key:'bt_win_rate',label:'BT WR%', default:false},
  {key:'bt_profit_factor',label:'BT PF', default:false},
  {key:'recent_pnl',label:'Recent PnL%', default:false},
  {key:'recent_max_dd',label:'Recent Max DD%', default:false},
  {key:'price_position',label:'Price Pos', default:true},
  {key:'rr_ratio',label:'R:R', default:true},
  {key:'max_safe_leverage',label:'LEV', default:true},
  {key:'tp_remaining_pct',label:'To TP', default:true},
  {key:'age_hours',label:'Age', default:true},
  {key:'timestamp',label:'Time', default:true},
];
// Load saved column prefs or use defaults
function loadColPrefs() {
  try {
    const saved = localStorage.getItem('audit_active_cols');
    if (saved) return JSON.parse(saved);
  } catch(e) {}
  return null;
}
function saveColPrefs(visible) {
  try { localStorage.setItem('audit_active_cols', JSON.stringify(visible)); } catch(e) {}
}
function getVisibleCols() {
  const prefs = loadColPrefs();
  if (prefs) return allActiveCols.filter(c => prefs.includes(c.key));
  return allActiveCols.filter(c => c.default);
}
let activeCols = getVisibleCols();
const closedCols = [
  {key:'symbol',label:'Symbol'},{key:'direction',label:'Dir'},{key:'asset_class',label:'Asset'},
  {key:'source_system',label:'System'},{key:'strategy',label:'Strategy'},
  {key:'entry_price',label:'Entry'},{key:'pnl_pct',label:'PnL%'},{key:'score',label:'Score'},
  {key:'exit_reason',label:'Exit Reason'},
  {key:'timestamp',label:'Entered (EST)'},{key:'closed_at',label:'Closed (EST)'},
];

// ?? Top-level helper: system name ? hyperlink (used by overview + agreement matrix) ??
function sysLink(name) {
  const url = sysLinks[name];
  const display = name.replace(/_/g, ' ');
  // Check if system is proven for special badge
  const nm = name.toLowerCase();
  let provenBadge = '';
  let tierInfo = '';
  for (const [k, v] of Object.entries(_TRUST_PROVEN_SYSTEMS)) {
    if (nm.includes(k)) { provenBadge = `<span style="color:#22c55e;font-size:9px;margin-left:3px" title="PROVEN: ${v.reason}">\u2605</span>`; tierInfo = 'PROVEN'; break; }
  }
  if (!provenBadge) {
    for (const [k, v] of Object.entries(_TRUST_PROBATION)) {
      if (nm.includes(k)) { provenBadge = `<span style="color:#f59e0b;font-size:9px;margin-left:3px" title="PROBATION: ${v.reason}">\u26a0</span>`; tierInfo = 'PROBATION'; break; }
    }
  }
  if (!provenBadge) {
    for (const [k, v] of Object.entries(_TRUST_DEMOTED)) {
      if (nm.includes(k)) { provenBadge = `<span style="color:#ef4444;font-size:9px;margin-left:3px" title="DEMOTED: ${v.reason}">\u2716</span>`; tierInfo = 'DEMOTED'; break; }
    }
  }
  // Add trade count bracket + hover breakdown
  const sys = (D.systems || []).find(s => s.name === name);
  let tradeInfo = '';
  if (sys) {
    const closed = sys.closed_picks || 0;
    const active = sys.active_picks || 0;
    const wr = sys.win_rate != null ? fmt(Math.min(100, sys.win_rate), 1) + '% WR' : '';
    const pf = sys.profit_factor != null ? 'PF ' + fmt(sys.profit_factor, 2) : '';
    const pnl = sys.total_pnl_pct != null ? fmtPct(sys.total_pnl_pct) + ' PnL' : '';
    const wins = sys.wins ?? 0;
    const losses = sys.losses ?? 0;
    const flat = sys.flat_picks ?? sys.zero_pnl ?? 0;
    const hoverText = [
      `${active} active / ${closed} closed`,
      `W:${wins} L:${losses} F:${flat}`,
      wr, pf, pnl,
      tierInfo ? `Tier: ${tierInfo}` : 'Tier: SANDBOX'
    ].filter(Boolean).join(' | ');
    const wrColor = (sys.win_rate || 0) >= 50 ? '#22c55e' : '#ef4444';
    tradeInfo = ` <span style="color:${wrColor};font-size:10px;opacity:0.8" title="${hoverText}">[${closed}t ${wr}]</span>`;
  }
  return (url ? `<a href="${url}" target="_blank" title="Open ${display} dashboard">${display}</a>` : display) + provenBadge + tradeInfo;
}

// ?? Composite Pick Quality Score (0-100) ??
// Breaks down into 5 components weighted by importance for trade entry quality

// ?? BLOCKED_SYSTEMS: Statistically proven losers (10+ trades, negative PnL, PF < 1.0) ??
// These systems are HARD-BLOCKED - their picks are completely hidden from all views.
// Added Mar 13 2026 based on full system audit.
const BLOCKED_SYSTEMS = new Set([
  'mercury2_fast',          // 14 trades, 25% WR, -639% PnL, PF 0.02
  // 'stocks_competition',     // UNBLOCKED 2026-04-04: 19.6% WR was crypto-skewed; stocks-only WR is 48.3%
  // 'fast_stocks_competition',// UNBLOCKED 2026-04-04: same — non-crypto picks now flow through
  'kimi_signal_tracking',   // 22 trades, 18.2% WR, -126% PnL, PF 0.20
  'ml_bg_system_a',         // 19 trades, 10.5% WR, -50% PnL, PF 0.14
  'ml_bg_system_b',         // 19 trades, 5.6% WR, -55% PnL, PF 0.02
  'ml_crypto_pred_v12',     // 117 trades, 36.8% WR, -32% PnL, PF 0.55
  // ?? Added 2026-03-15: 5 proven losing systems blocked from consensus ??
  // 'multi_asset',         // UNBLOCKED 2026-03-25: generates valid FOREX/FUTURES/COMMODITY picks
  //                        // 80 trades 25.8% WR was CRYPTO-only data; non-crypto picks are unvalidated
  'crypto_winners',         // 48 trades, 39.6% WR, PF 0.30
  // 'kimi_riseoftheclaw',  // UNBLOCKED: 270 trades, valid as confirmer. WR improved with recent fixes.
  'ml_bg_system_c',         // 5 trades, 0% WR
  'ml_bg_ensemble',         // 8 trades, 0% WR, -33% PnL
  'signal_validation',      // 10 trades, 0% WR, -18.4% PnL
  'ml_bg_system_f',         // 7 trades, 0% WR, -37.8% PnL
  // ml_crypto_predictor: UNBLOCKED v101.1 — user wants all picks shown with low scores, not hidden
  // alpha_engine_fast: UNBLOCKED v101.1 — same reason
  'quan_engine_scalp',      // 449 trades, 0% WR zombie — killed 2026-04-02
  'quan_engine_swing',      // 39 trades, 0% WR zombie — killed 2026-04-02
  'futures_ema_stack_momentum', // 0/4=0% WR, 7 active zombie picks — killed 2026-04-02
  // 2026-04-04: MUTATION CANDIDATES — NOT blocked, moved to inverse pipeline
  // 'claude_gainer',       // 14.3% WR → inverse = 85.7% WR (VALIDATED). Downweighted, not blocked.
  // 'aggregated_picks',    // 16.7% WR → needs confluence filter + symbol-lock mutation
]);
function isBlockedSystem(name) {
  const nm = (name || '').toLowerCase();
  // FIX: Use exact match only. includes() was blocking multi_asset_copytrader
  // because "multi_asset" is in the blocked set. Also blocked kimi picks.
  return BLOCKED_SYSTEMS.has(nm);
}

// ?? Trust Tier System (mirrors battleground_quality_filter.py) ??
// v98.1: PROBATION weights raised from 0.10x?0.25x baseline (Mar 16 2026).
// Old 0.10x made scoring impossible: even perfect 100 raw - 0.10 = 10 (F grade).
// Data shows PROBATION as a group still has 43.9% WR - not great but not zero.
// Truly dead systems (0% WR, broken entries) get 0.05x. Others get 0.25x so scoring
// components can still differentiate good vs bad picks within PROBATION.
// v99: RAISED ALL PROBATION WEIGHTS - 0.05 weights were mathematically crushing scores to F grades
// New minimum: 0.35 allows component differentiation while still penalizing broken systems
const _TRUST_PROBATION = {
  'baby_strats_forward': {w: 0.60, reason: '865 trades 49% WR, +0.11% avg - high volume, near breakeven. v99: raised from 0.25'},
  'ml_bg_system_c': {w: 0.35, reason: '0% WR across 5 trades - underperforming'},
  'ml_bg_system_b': {w: 0.35, reason: '5.6% WR across 19 trades, PF 0.02 - underperforming'},
  'ml_bg_system_a': {w: 0.35, reason: '10.5% WR across 19 trades, PF 0.14 - underperforming'},
  'ml_bg_system_d': {w: 0.35, reason: 'KILLED Mar 12 - legacy system'},
  'ml_bg_system_e': {w: 0.35, reason: 'KILLED Mar 12 - legacy system'},
  'mercury2_fast': {w: 0.35, reason: 'BROKEN: entry prices 32x actual market - needs fix'},
  'ml_crypto_predictor': {w: 0.45, reason: '175 trades, 52.6% WR but -1001% PnL (PF 0.15). Wins tiny, losses catastrophic. Needs SL enforcement.'},
  'ml_crypto_pred_v12': {w: 0.40, reason: '117 trades, 36.8% WR, PF 0.55 - underperforming'},
  'ml_filter_a': {w: 0.35, reason: '-100% PnL - underperforming'},
  'paper_trading': {w: 0.35, reason: '-99% PnL - underperforming'},
  'multi_asset_institutional': {w: 0.35, reason: '-98% PnL - underperforming'},
  'rapid_fire': {w: 0.40, reason: '37 trades, 40.5% WR, PF 0.73, -38.8% PnL - marginal'},
  'fast_stocks_competition': {w: 0.40, reason: '7.9% WR - underperforming'},
  'stocks_competition': {w: 0.35, reason: '9 trades, 33.3% WR, -14.1% PnL - underperforming'},
  'kimi_signal_tracking': {w: 0.30, reason: '3 trades, 0% WR - underperforming'},
  'opposite_day': {w: 0.35, reason: '2.2% WR - underperforming'},
  'alpha_engine': {w: 0.55, reason: 'v99 ADJUSTED: 58 trades, 27.6% WR, -2.64% avg - net loser but allow scoring differentiation'},
  'alpha_engine_fast': {w: 0.50, reason: '48 trades, 18.8% WR, -2.51% avg - underperforming'},
  'crypto_ml_edge': {w: 0.50, reason: 'Zero closed picks in data files - unvalidated'},
  'kimi': {w: 0.50, reason: '20% WR across 30 trades, -4.2% avg - underperforming'},
  'genome': {w: 0.50, reason: 'Zero closed picks despite active positions - new system'},
  'luxalgo_filters': {w: 0.55, reason: 'v99 ADJUSTED: 78 trades, 26.9% WR, -0.64% avg - underperforming'},
};
const _TRUST_PROVEN_SYSTEMS = {
  'battleground': {w: 1.0, reason: '$1K?$5,655 (238 trades, 61.7% WR, PF 2.79)', bestWR: '72.9%', bestStrat: 'Keltner BTC'},
  // alpha_engine: REMOVED from PROVEN (v95 Mar 14 2026). Live WR=42.2% on 64 trades - a LOSING system.
  // The "67.4% WR" claim was stale/fabricated. Actual data: 27W/37L, PF 1.35.
  'claude_gainer': {w: 0.75, reason: '56.2% WR across 35 trades, PF 2.23'},
  'claude_gainer_ml_perf': {w: 0.60, reason: '70% WR across 10 trades (PF 3.23). Small sample but promising.'},
  // luxalgo_filters: REMOVED (Mar 13). Only 14 correlated trades from single session.
  // crypto_ml_edge: REMOVED (Mar 14). Zero real closed picks in data files.
  // ml_bg_system_f / ml_claws_of_doom: REMOVED (v95 Mar 14). 51.6% WR, PF 1.24 = marginal. Handled by auto-trust.
  // ml_claws_of_doom: REMOVED (v95). System name doesn't exist in live dashboard_payload.json.
};
const _TRUST_PROVEN_STRATEGIES = {
  'crypto_vwap_deviation_reversion': {w: 1.0, reason: '+332% total P&L'},
  'drawdown_recovery_rsi_eth': {w: 0.80, reason: 'ETH: 61.5% WR on 26 BG trades, +19.6% PnL. Previous "25-30%" claim stale (Mar 16 v97 audit).'},
  'drawdown_recovery_rsi': {w: 0.60, reason: 'REHABILITATED: 55.9% WR on 34 BG trades, +32.4% PnL. Old -778% data was from different era. (Mar 16 v97 audit)'},
  'multi_period_rsi_confluence_eth': {w: 0.9, reason: 'ETH: 64.3% WR, +200%'},
  'multi_period_rsi_confluence_xrp': {w: 0.95, reason: 'XRP: 83.3% WR, +157%. LIVE 50-60% WR confirmed - BEST performer.'},
  'crypto_keltner_compression_expansion': {w: 0.85, reason: 'BG: 62.7% WR on 59 trades, +18.6% PnL. Previous "~40% WR" contradicted by data (Mar 16 v97 audit).'},
  'keltner_compression_expansion': {w: 0.80, reason: 'SOL variant: 64.1% WR on 39 trades, +15.1% PnL (Mar 16 v97 audit).'},
  'crypto_rsi_whaleconfirmed': {w: 0.85, reason: '56.0% WR, 109 trades, PF 1.63'},
  'funding_momentum': {w: 0.25, reason: '27.1% WR on 129 recent trades, -61% total PnL. Historical 53.8% no longer holds.'},
  'crypto_kalman_trend_residual_reversion': {w: 0.8, reason: 'Kalman filter mean-reversion, forward-validated'},
  'crypto_soc_orderflow_absorption': {w: 0.75, reason: 'Order flow absorption signal'},
  'extreme_fear': {w: 0.75, reason: 'F&G extreme fear DCA - contrarian proven'},
  'crypto_drawdown_convexity_recovery': {w: 0.75, reason: 'BTC: 13 trades, 61.5% WR, PF 1.67'},
  'crypto_choppiness_regime_switch': {w: 0.7, reason: '20 trades, 55.0% WR, PF 1.59'},
  'fractal_sr_bounce': {w: 0.80, reason: '19 trades, 63.2% WR - consistent edge (Mar 16 v97 audit)'},
  'crypto_soc_regime_filters_a05': {w: 0.85, reason: 'BG: 66.7% WR, 12 trades, +4.6% PnL (Mar 16 v97 audit)'},
  // v100: Non-crypto proven strategies
  'contrarian_liquidity_grab': {w: 0.85, reason: '9/11 active picks profitable, +41.89% unrealized. SHORT equity edge in declining market.'},
  'quality-minus-junk': {w: 0.80, reason: '75% WR on 16 NC trades, +24.23% PnL. Energy/value focused.'},
  'rs-breakout-scout': {w: 0.75, reason: '58% WR on 12 NC trades, +18.60% PnL.'},
  // v101: Backtest-validated strategies from 970-run edge finder (2026-04-04)
  'supertrend_vwma_confluence': {w: 0.95, reason: 'Sharpe 3.55, PF 2.00, 133 trades. NEAR 1H. Top edge finder result.'},
  'short_only_contrarian': {w: 0.90, reason: 'Sharpe 3.36, PF 5.74, 85.7% WR. LTC 1D SHORT-only.'},
  'triple_confirmation': {w: 0.90, reason: 'Sharpe 2.87, PF 2.01, 82 trades. AVAX 1D.'},
  'keltner_rsi2_squeeze': {w: 0.85, reason: 'Sharpe 2.62, PF 5.27, 72.7% WR. ETH 4H.'},
  'simplified_kimi_rsi2': {w: 0.80, reason: 'PF 2.17, +109% net PnL. ETH 1D. Simplified > complex.'},
  'supertrend_optimized': {w: 0.85, reason: 'PF 4.99, 78.6% WR. ADA 1H. ATR20/mult2.5 optimized params.'},
  'vwma_momentum': {w: 0.85, reason: 'Sharpe 2.22, PF 2.18, 62.2% WR. BTC 1D.'},
};
// v99: RAISED ALL DEMOTED WEIGHTS - 0.15-0.25 weights were mathematically crushing scores
const _TRUST_DEMOTED = {
  // drawdown_recovery_rsi: REMOVED from DEMOTED - rehabilitated to PROVEN (55.9% WR, 34 BG trades, +32.4% PnL)
  'multi_period_rsi_confluence_sol': {w: 0.50, reason: 'SOL: 17.6% WR, -753% - v99: raised for scoring viability'},
  'multi_period_rsi_confluence_doge': {w: 0.50, reason: 'DOGE: 0% WR - underperforming'},
  'keltner_compression_expansion_doge': {w: 0.45, reason: 'DOGE Keltner: all SL hits - asset-specific failure'},
  'keltner_compression_expansion_xrp': {w: 0.45, reason: 'XRP Keltner: all SL hits - asset-specific failure'},
  'keltner_compression_expansion_bnb': {w: 0.45, reason: 'BNB Keltner: all SL hits - asset-specific failure'},
  'keltner_compression_expansion_ada': {w: 0.45, reason: 'ADA Keltner: all SL hits - asset-specific failure'},
  'keltner_compression_expansion_ltc': {w: 0.45, reason: 'LTC Keltner: all SL hits - asset-specific failure'},
  'bollinger_keltner_squeeze': {w: 0.50, reason: 'Squeeze variant: no proven edge'},
  'seasonal_factor_rotation': {w: 0.40, reason: '0% WR on 11 trades - underperforming'},
  // v100: Non-crypto losing strategies
  'hh-hl-scout': {w: 0.30, reason: '25% WR on 8 NC trades, -24.88% PnL'},
  'macd-hidden-div-scout': {w: 0.30, reason: '17% WR on 6 NC trades, -20.10% PnL'},
  'call-surge-scout': {w: 0.30, reason: '25% WR on 8 NC trades, -15.19% PnL'},
  'betting-against-beta': {w: 0.35, reason: '23% WR on 13 NC trades, -13.99% PnL'},
  'intermarket-flow-scout': {w: 0.30, reason: '14% WR on 7 NC trades, -13.89% PnL'},
  'vix-mean-rev-scout': {w: 0.35, reason: '0% WR on 2 NC trades, -9.62% PnL'},
  'price-accel-scout': {w: 0.30, reason: '0% WR on 5 NC trades, -9.16% PnL'},
  'goldmine_1x_consensus': {w: 0.30, reason: 'Worst goldmine tier: -46.92% on 17 picks, avg -2.76%'},
  'goldmine_3x_consensus': {w: 0.40, reason: 'Weak goldmine tier: -17.33% on 8 picks, avg -2.17%'},
  'community_london_breakout_v2_forex': {w: 0.40, reason: '0% WR on 6 forex trades - underperforming'},
  'order_book_imbalance': {w: 0.45, reason: '0% WR on 4 trades - underperforming'},
  'hurst_regime_adaptive': {w: 0.50, reason: '16.7% WR on 6 trades - underperforming'},
  'adaptive_vr_confluence': {w: 0.50, reason: '16.7% WR on 6 trades - underperforming'},
  'proven_triple_ema_pullback': {w: 0.45, reason: '0% WR despite name - underperforming'},
  'proven_propfirm_conservative': {w: 0.45, reason: '0% WR despite name - underperforming'},
  'spike_momentum_ignition': {w: 0.45, reason: '0% WR - underperforming'},
  'multi_timeframe_ema_stack': {w: 0.15, reason: '-7.87% avg PnL, worst strategy (Mar 16 v97 audit)'},
};
function getTrustTier(p) {
  const sys = (p.source_system || '').toLowerCase();
  const strat = (p.strategy || '').toLowerCase();
  // 1. PROBATION - system-level blocks (broken/garbage systems)
  for (const [k, v] of Object.entries(_TRUST_PROBATION)) {
    if (sys.includes(k) || strat.includes(k)) return {tier: 'PROBATION', ...v};
  }
  // 2. PROVEN_STRATEGIES + DEMOTED - merged longest-match lookup
  //    We must check BOTH tables together sorted by key length (longest first).
  //    This ensures:
  //    - keltner_compression_expansion_doge (28ch) ? DEMOTED (beats keltner_compression_expansion 31ch PROVEN)
  //    - drawdown_recovery_rsi_eth (23ch) ? PROVEN (beats drawdown_recovery_rsi 20ch DEMOTED)
  const mergedEntries = [];
  for (const [k, v] of Object.entries(_TRUST_PROVEN_STRATEGIES)) {
    mergedEntries.push({key: k, tier: 'PROVEN', ...v});
  }
  for (const [k, v] of Object.entries(_TRUST_DEMOTED)) {
    mergedEntries.push({key: k, tier: 'DEMOTED', ...v});
  }
  mergedEntries.sort((a, b) => b.key.length - a.key.length); // longest first
  for (const entry of mergedEntries) {
    if (strat.includes(entry.key)) {
      const {key, ...rest} = entry;
      return rest;
    }
  }
  // 3. PROVEN_SYSTEMS - check system name (with v95 data-driven safety net)
  for (const [k, v] of Object.entries(_TRUST_PROVEN_SYSTEMS)) {
    if (sys.includes(k)) {
      // v95 Safety net: cross-check manual tier against live data - live data always wins
      if (D && D.systems) {
        const liveData = D.systems.find(s => s.name === p.source_system);
        if (liveData && (liveData.closed_picks || 0) >= 10) {
          const liveWR = liveData.win_rate || 0;
          const livePF = liveData.profit_factor || 0;
          if (liveWR < 45) return {tier: 'SANDBOX', w: 0.35, reason: `?-? DATA OVERRIDE: Live WR=${liveWR.toFixed(1)}% on ${liveData.closed_picks} trades - LOSING system despite manual PROVEN entry`};
          if (liveWR < 50 && (liveData.closed_picks || 0) >= 20) return {tier: 'WATCH', w: 0.55, reason: `?-? DATA OVERRIDE: Live WR=${liveWR.toFixed(1)}% on ${liveData.closed_picks} trades - marginal edge`};
          if (livePF < 1.0) return {tier: 'WATCH', w: 0.50, reason: `?-? DATA OVERRIDE: Live PF=${livePF.toFixed(2)} - losing money overall despite manual PROVEN entry`};
        }
      }
      return {tier: 'PROVEN', ...v};
    }
  }
  // 4. Per-strategy trust (v96?v98.1.1): score each pick on its OWN strategy's forward record
  //    v98.1.1 ADDITIONS (Perplexity review):
  //    a) Bayesian shrink: small samples shrink toward 50% WR prior. 5 trades at 100% WR ? reliable.
  //       Formula: shrunkWR = (rawWR - N + priorWR - priorWeight) / (N + priorWeight)
  //       priorWeight=20 means you need ~20 trades before raw WR dominates the prior.
  //    b) Auto-disable: PF < 1.1 with ?20 trades = auto-SANDBOX (Perplexity rec #2)
  //    c) Quality gate: per-timeframe PF minimums (Perplexity rec #1)
  const stratTrades = p.strat_fwd_trades ?? 0;
  if (stratTrades >= 3) {
    const rawWR = p.strat_fwd_wr ?? 0;
    const stratPF = p.strat_fwd_pf ?? 0;
    // Bayesian shrink: pull small-sample WRs toward 50% (uninformative prior)
    const PRIOR_WR = 50;
    const PRIOR_WEIGHT = 20; // effective sample size of prior
    const shrunkWR = (rawWR * stratTrades + PRIOR_WR * PRIOR_WEIGHT) / (stratTrades + PRIOR_WEIGHT);
    // Auto-disable gate (Perplexity #2): PF < 1.1 with enough data = losing system
    if (stratTrades >= 20 && stratPF < 1.1) {
      return {tier: 'SANDBOX', w: 0.25, reason: `?-? AUTO-DISABLE: PF ${stratPF.toFixed(2)} < 1.1 on ${stratTrades} trades - no edge (Bayesian WR: ${shrunkWR.toFixed(0)}%)`};
    }
    if (stratTrades >= 5) {
      // v99: RAISED WEIGHTS - 0.25 weights were crushing scores to F grades
      if (shrunkWR >= 58 && stratPF >= 2.0) return {tier: 'PROVEN', w: 0.95, reason: `Strategy: ${rawWR.toFixed(0)}% WR?${shrunkWR.toFixed(0)}% Bayesian, PF ${stratPF.toFixed(1)} (${stratTrades} trades) - elite edge`};
      if (shrunkWR >= 53 && stratPF >= 1.5) return {tier: 'DEVELOPING', w: 0.85, reason: `Strategy: ${rawWR.toFixed(0)}% WR?${shrunkWR.toFixed(0)}% Bayesian, PF ${stratPF.toFixed(1)} (${stratTrades} trades) - strong edge`};
      if (shrunkWR >= 50 && stratPF >= 1.0) return {tier: 'DEVELOPING', w: 0.75, reason: `Strategy: ${rawWR.toFixed(0)}% WR?${shrunkWR.toFixed(0)}% Bayesian, PF ${stratPF.toFixed(1)} (${stratTrades} trades) - positive edge`};
      if (shrunkWR >= 48) return {tier: 'WATCH', w: 0.70, reason: `Strategy: ${shrunkWR.toFixed(0)}% Bayesian WR (${stratTrades} trades) - marginal edge`};
      if (shrunkWR >= 42) return {tier: 'WATCH', w: 0.60, reason: `Strategy: ${shrunkWR.toFixed(0)}% Bayesian WR (${stratTrades} trades) - weak edge`};
      return {tier: 'SANDBOX', w: 0.50, reason: `Strategy: ${shrunkWR.toFixed(0)}% Bayesian WR (${stratTrades} trades) - needs improvement`};
    }
    // 3-4 trades: even heavier Bayesian shrink (barely any data)
    if (shrunkWR >= 54) return {tier: 'WATCH', w: 0.55, reason: `Strategy: ${rawWR.toFixed(0)}% raw?${shrunkWR.toFixed(0)}% Bayesian (${stratTrades} trades) - promising but tiny sample`};
    if (shrunkWR >= 48) return {tier: 'SANDBOX', w: 0.40, reason: `Strategy: ${shrunkWR.toFixed(0)}% Bayesian (${stratTrades} trades) - early data`};
    return {tier: 'SANDBOX', w: 0.25, reason: `Strategy: ${shrunkWR.toFixed(0)}% Bayesian (${stratTrades} trades) - losing early`};
  }

  // 5. System-level auto-trust with auto-disable (v98.1.1, Perplexity rec #2)
  //    Strategies with no track record inherit their system's trust level.
  //    Auto-disable: PF < 1.1 on ?20 trades = SANDBOX (Perplexity: "disable any system with PF < 1.1")
  if (D && D.systems) {
    const sysData = D.systems.find(s => s.name === p.source_system);
    if (sysData && (sysData.closed_picks || 0) >= 5) {
      const wr = sysData.win_rate || 0;
      const pf = sysData.profit_factor || 0;
      const n = sysData.closed_picks || 0;
      // AUTO-DISABLE GATE: PF < 1.1 with enough data = net loser
      if (n >= 20 && pf < 1.1) return {tier: 'WATCH', w: 0.55, reason: `System: PF ${pf.toFixed(2)} < 1.1 on ${n} trades - underperforming`};
      // Bayesian shrink for system-level WR too - v99: RAISED FLOOR
      const shrunkSysWR = (wr * n + 50 * 20) / (n + 20);
      if (shrunkSysWR >= 57 && pf >= 2.0) return {tier: 'DEVELOPING', w: 0.90, reason: `System: ${wr.toFixed(0)}%?${shrunkSysWR.toFixed(0)}% Bayesian WR, PF ${pf.toFixed(1)} (${n} trades)`};
      if (shrunkSysWR >= 53 && pf >= 1.5) return {tier: 'DEVELOPING', w: 0.80, reason: `System: ${wr.toFixed(0)}%?${shrunkSysWR.toFixed(0)}% Bayesian WR, PF ${pf.toFixed(1)} (${n} trades)`};
      if (shrunkSysWR >= 50) return {tier: 'WATCH', w: 0.75, reason: `System: ${shrunkSysWR.toFixed(0)}% Bayesian WR (${n} trades) - edge detected`};
      if (shrunkSysWR >= 47) return {tier: 'WATCH', w: 0.60, reason: `System: ${shrunkSysWR.toFixed(0)}% Bayesian WR (${n} trades) - marginal edge`};
      if (shrunkSysWR < 40 && n >= 20) return {tier: 'SANDBOX', w: 0.30, reason: `System: ${shrunkSysWR.toFixed(0)}% Bayesian WR (${n} trades) - proven loser`};
      return {tier: 'SANDBOX', w: 0.45, reason: `System: ${shrunkSysWR.toFixed(0)}% Bayesian WR (${n} trades) - developing`};
    }
    // System exists but has <5 closed trades = NEW SYSTEM
    // v100: lowered from 0.60 � unproven systems should NOT score high
    if (sysData && (sysData.closed_picks || 0) < 5) {
      const ct = sysData.closed_picks || 0;
      return {tier: 'SANDBOX', w: 0.45, reason: `New system: ${ct} closed trade${ct!==1?'s':''}. Learning in progress.`};
    }
  }
  // System not even in D.systems = unknown
  // v100: lowered from 0.60 � zero data should not produce high-scoring picks
  return {tier: 'SANDBOX', w: 0.40, reason: 'New system: establishing track record.'};
}

function computeScore(p) {
  // -?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?
  // SCORING FRAMEWORK MAPPING (see docs/evaluation_framework.md)
  // Industry benchmarks per Kimi Evaluation Framework v1.0:
  //   Sharpe: 0.5 min, 1.0 good, 1.5+ excellent
  //   PF:     1.2 min, 1.5 good, 2.0+ excellent
  //   WR:     40% min, 50% good, 60%+ excellent (>80% = suspect curve-fit)
  //   MDD:    <40% min, <25% good, <15% excellent
  //   Min trades: 100+ for statistical significance, 5+ for basic signal
  //
  // v98 component weights (updated from v97 - data-driven from 1,908 trades):
  //   strategy   (15%) ? Criteria 2 (Statistical Robustness) + 4 (Out-of-Sample)
  //   signal     (15%) ? Criteria 7 (Trade Details: entry/SL/TP/R:R)
  //   freshness  (10%) ? Criteria 10 (Signal Delivery: timeliness)
  //   forward    (10%) ? Criteria 1 (Verified Track Record) + 3 (Risk Metrics)
  //   consensus  (20%) ? Criteria 5 (Market Regime: multi-system agreement)
  //   noConflict  (5%) ? Criteria 5 (Market Regime: directional consensus)
  //   livePnl    (20%) ? Market validation (PnL-aware - intentionally reactive)
  //   timeframe   (5%) ? INTRADAY 86% WR vs POSITION 8.3% WR
  // Trust tier     ? Criteria 1 (Verified Track Record: sample size gating)
  // Insight mult   ? Criteria 4 (Out-of-Sample: walk-forward validation)
  // Direction bias ? Criteria 5 (Market Regime Performance)
  // NOT TRACKED: Criteria 6 (Methodology transparency), 8 (Cost), 9 (Risk Disclosure),
  //              11 (Support), 12 (Credentials), 13-15 (Red flags / due diligence)
  // -?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?-?
  const breakdown = {};
  // 1. Strategy Performance (25%) - maps to Criteria 2+4
  const fwdWr = p.strat_fwd_wr ?? 0;
  const fwdPf = p.strat_fwd_pf ?? 0;
  const health = p.strat_health;
  const perfBase = Math.min(100, (fwdWr * 0.6) + (Math.min(fwdPf, 3) / 3 * 100 * 0.4));
  const healthMult = health === 'healthy' ? 1.0 : health === 'watch' ? 0.75 : health === 'degraded' ? 0.4 : 0.5;
  // Common Sense Ratio (CSR) quality multiplier - KIMI weights at 10%
  // CSR = (WR - AvgWin) / (LR - AvgLoss). >1 profitable, >2 strong, >3 excellent
  const csr = p.strat_csr ?? null;
  let csrMult = 1.0;
  if (csr !== null) {
    if (csr > 2.0) csrMult = 1.10;       // +10% boost for strong CSR
    else if (csr < 0.5) csrMult = 0.80;   // -20% penalty for poor CSR
  }
  breakdown.csr = csr;
  breakdown.csrMult = Math.round(csrMult * 100);
  breakdown.strategy = Math.round(perfBase * healthMult * csrMult);

  // 2. Signal Quality (20%) - maps to Criteria 7 (Trade Details: entry/SL/TP provided)
  // Guard: clamp confidence to [0,1] � some sources emit 77 instead of 0.77
  const _rawConf = p.confidence ?? 0;
  const conf = (_rawConf > 1 ? _rawConf / 100 : _rawConf) * 100;
  const entry = parseFloat(p.entry_price) || 0;
  const tp = parseFloat(p.take_profit) || 0;
  const sl = parseFloat(p.stop_loss) || 0;
  let rrScore = 50;
  if (entry && tp && sl) {
    const slDist = Math.abs(entry - sl);
    const rr = slDist > 0.001 ? Math.abs(tp - entry) / slDist : 0; // v98.1: guard against sl===entry garbage R:R
    // v101: R:R scoring recalibrated from 2000-trade analysis.
    // DATA: R:R 1.0-1.5 = 70.6% WR (n=34), R:R 2.0-2.5 = 36.8% (n=893), R:R >3.0 = 18.8%.
    // Tighter TPs that actually get hit > wide TPs that never trigger.
    if (rr < 0.5) rrScore = 15;
    else if (rr <= 1.0) rrScore = Math.round(40 + (rr - 0.5) * 80);     // 0.5->40, 1.0->80
    else if (rr <= 1.5) rrScore = Math.round(80 + (rr - 1.0) * 40);     // 1.0->80, 1.5->100 (SWEET SPOT)
    else if (rr <= 2.0) rrScore = Math.round(100 - (rr - 1.5) * 40);    // 1.5->100, 2.0->80
    else if (rr <= 2.5) rrScore = Math.round(80 - (rr - 2.0) * 60);     // 2.0->80, 2.5->50
    else if (rr <= 3.0) rrScore = Math.round(50 - (rr - 2.5) * 40);     // 2.5->50, 3.0->30
    else rrScore = Math.max(10, Math.round(30 - (rr - 3.0) * 10));      // >3.0 declines to 10
  }
  breakdown.signal = Math.round(conf * 0.6 + rrScore * 0.4);

  // 3. Freshness (15%) - maps to Criteria 10 (Signal Delivery: real-time/near-real-time)
  // v97: INVERTED for profitable picks. Age-PnL correlation = +0.62 (strong positive).
  // Winners accumulate PnL over time; penalizing them destroys score quality.
  // Old logic: exp(-age/12) punished ALL aging picks. >72h picks had 100% WR but scored 0 freshness.
  // New logic: losing picks still decay; profitable picks get MOMENTUM bonus.
  const age = p.age_hours ?? 999;
  const pickPnl = p.pnl_pct ?? p.unrealized_pnl_pct ?? 0;
  let freshnessScore;
  if (pickPnl > 0) {
    // Profitable pick: slow decay (winners need time to run)
    // 1h=95, 12h=78, 24h=61, 48h=37, 72h=22 - much gentler than exp(-age/12)
    freshnessScore = Math.max(15, Math.min(100, 100 * Math.exp(-age / 48)));
    // Momentum bonus: profitable + aging = confirmed thesis
    if (pickPnl >= 5 && age >= 6) freshnessScore = Math.max(freshnessScore, 60);
    if (pickPnl >= 10 && age >= 12) freshnessScore = Math.max(freshnessScore, 70);
  } else {
    // Losing pick: aggressive decay (stale losers should be buried)
    freshnessScore = Math.max(0, Math.min(100, 100 * Math.exp(-age / 8)));
  }
  breakdown.freshness = Math.round(freshnessScore);

  // DESIGN NOTE (v98.1 code review): PnL intentionally influences 4 paths:
  // freshness (momentum bonus), livePnl (direct), entryDrift (mult), timeDecay (gentle/aggressive).
  // This creates a strongly bimodal distribution: winners score 60-85, losers 0-10.
  // This is BY DESIGN - meta-model training confirms Score>24 = WIN (AUC 0.89).
  // The quadruple-counting IS the signal. Do not "fix" by removing PnL influence.

  // 4. Forward Performance (15%) - maps to Criteria 1 (Verified Track Record) + 3 (Risk Metrics)
  //    Framework requires: min 100+ trades for significance, PF>1.5 good, WR 40-70% healthy range
  //    v90: Unproven systems (0 or <5 closed trades) get 0 instead of 50.
  //    Users were trading on signals from systems with ZERO track record.
  let fwdScore = 0; // default: no data = no credit
  if (D.systems) {
    const sys = D.systems.find(s => s.name === p.source_system);
    if (sys && sys.closed_picks >= 5) {
      const wrScore = Math.min(100, (sys.win_rate || 0) * 1.2); // WR scaled (60% WR = 72 score)
      const pfScore = Math.max(0, Math.min(100, ((sys.profit_factor || 0) - 0.5) * 66.7)); // PF 0.5=0, 1.2=47(min), 1.5=67(good), 2.0=100(excellent) per framework
      const expScore = Math.min(100, Math.max(0, ((sys.expectancy || 0) + 5) * 10)); // exp 5% = 100
      fwdScore = Math.round(wrScore * 0.5 + pfScore * 0.3 + expScore * 0.2);
      // Bonus for large sample sizes (50+ trades = more reliable)
      if (sys.closed_picks >= 50) fwdScore = Math.min(100, Math.round(fwdScore * 1.1));
    } else if (sys && sys.closed_picks >= 1) {
      // 1-4 trades: tiny credit (not enough to trust but some data exists)
      fwdScore = Math.round(Math.min(30, (sys.win_rate || 0) * 0.5));
    }
    // else: 0 closed trades = fwdScore stays 0
  }
  breakdown.forward = Math.max(0, Math.min(100, fwdScore));

  // 5. Consensus (15%) - maps to Criteria 5 (multi-system/strategy agreement)
  let agree = (p.agreement_count ?? 0);
  // Fallback: use confluence from alpha_engine (multiple strategies agreeing on same symbol)
  if (agree === 0) {
    const confStrats = p.confluence_strategies || [];
    const convergence = p.convergence ?? 0;
    if (confStrats.length >= 1) agree = confStrats.length;
    else if (convergence >= 1) agree = convergence;
  }
  breakdown.consensus = Math.min(100, agree * 35);

  // 6. No-conflict bonus (10%) - maps to Criteria 5 (directional consensus)
  //    v90: Now uses conflict RATIO, not just binary flag.
  //    50/50 split (e.g., 29 SHORT vs 28 LONG) = near-zero score (coin flip)
  //    80/20 split = minor penalty (clear consensus with some dissent)
  //    Also: if a PROVEN system opposes this pick's direction, heavier penalty
  // v91 FIX: Continuous conflict scoring using actual ratio math instead of discrete buckets.
  // This is critical for BTC (29 SHORT vs 28 LONG = 50.9% agreement = coin flip).
  // User lost money on BTC because it appeared tradeable despite near-50/50 split.
  let conflictScore = 100;
  if (p.has_conflict && p._conflictInfo) {
    const myCount = p._conflictInfo.myDirCount || 1;
    const oppCount = p._conflictInfo.opposing || 0;
    const total = myCount + oppCount;
    const agreementRatio = total > 0 ? myCount / total : 0.5;
    // Continuous scoring: maps ratio linearly from coin-flip (0.5) ? unanimous (1.0)
    // agreementRatio=0.5 ? score 5 (near-zero, coin flip)
    // agreementRatio=0.6 ? score 25
    // agreementRatio=0.7 ? score 45
    // agreementRatio=0.8 ? score 65
    // agreementRatio=0.9 ? score 85
    // agreementRatio=1.0 ? score 100 (unanimous)
    if (agreementRatio <= 0.55) {
      conflictScore = 5; // COIN FLIP - hard floor. 45-55% split = no signal.
    } else {
      conflictScore = Math.round(Math.max(5, (agreementRatio - 0.5) * 200));
    }
    // Extra penalty if PROVEN system (100+ trades) opposes this direction
    if (p._conflictInfo.provenOpposing > 0) {
      conflictScore = Math.round(conflictScore * 0.5); // 50% haircut (was 60%)
    }
  } else if (p.has_conflict) {
    conflictScore = 20; // Fallback for conflict without ratio data
  }
  breakdown.noConflict = conflictScore;

  // 7. Direction bias penalty - penalize LONG-only systems in bearish/choppy regimes
  // Uses _marketRegime computed in renderPicks from aggregate PnL of active picks
  // v97: Direction bias now penalizes BOTH directions in wrong regime.
  // Data: LONGs +10.58% avg, 81.1% WR; SHORTs -2.70%, 22.5% WR in current bullish market.
  // SHORTs had 3x higher avg score than LONGs - scoring was PROMOTING the losing direction.
  let dirPenalty = 1.0;
  const dir = (p.direction || '').toUpperCase();
  const isLongDir = dir === 'LONG' || dir === 'BUY';
  const isShortDir = dir === 'SHORT' || dir === 'SELL';
  if (typeof _marketRegime !== 'undefined') {
    if (_marketRegime === 'BULLISH' && isShortDir) {
      dirPenalty = 0.30; // 70% penalty for shorts in bullish regime (data: 20.9% WR, -0.95% avg on 397 trades)
    } else if (_marketRegime === 'BULLISH' && isLongDir) {
      dirPenalty = 1.10; // 10% bonus for longs in bullish regime (LONGs 81.1% WR)
    } else if (_marketRegime === 'LEANING_BULL' && isLongDir) {
      dirPenalty = 1.05; // 5% bonus for longs - early bullish signal
    } else if (_marketRegime === 'LEANING_BULL' && isShortDir) {
      dirPenalty = 0.60; // 40% penalty for shorts - leaning bullish
    } else if (_marketRegime === 'WEAKENING_BULL' && isLongDir) {
      dirPenalty = 0.90; // 10% penalty for longs - bull losing momentum, tighten stops
    } else if (_marketRegime === 'WEAKENING_BULL' && isShortDir) {
      dirPenalty = 0.80; // 20% penalty for shorts - still bullish trend, not confirmed reversal
    } else if (_marketRegime === 'BEARISH' && isLongDir) {
      dirPenalty = 0.65; // 35% penalty for longs in bearish regime
    } else if (_marketRegime === 'BEARISH' && isShortDir) {
      dirPenalty = 1.10; // 10% bonus for shorts in bearish regime
    } else if (_marketRegime === 'LEANING_BEAR' && isShortDir) {
      dirPenalty = 1.05; // 5% bonus for shorts - early bearish signal
    } else if (_marketRegime === 'LEANING_BEAR' && isLongDir) {
      dirPenalty = 0.80; // 20% penalty for longs - leaning bearish
    } else if (_marketRegime === 'WEAKENING_BEAR' && isShortDir) {
      dirPenalty = 0.90; // 10% penalty for shorts - bear losing momentum
    } else if (_marketRegime === 'WEAKENING_BEAR' && isLongDir) {
      dirPenalty = 0.80; // 20% penalty for longs - still bearish, not confirmed reversal
    } else if (_marketRegime === 'CHOPPY' && isLongDir) {
      dirPenalty = 0.90; // 10% penalty for longs in choppy regime
    } else if (_marketRegime === 'CHOPPY' && isShortDir) {
      dirPenalty = 0.85; // 15% penalty for shorts in choppy regime (shorts underperform overall)
    }
  }
  // v101: Copy trader directional bias � data shows SHORT copy = 91.7% WR, LONG copy = 0% WR
  const _isCopyTrader = (p.source_system || '').includes('copy_trader') || (p.strategy || '').startsWith('hs_') || (p.strategy || '').startsWith('clone_hl');
  if (_isCopyTrader) {
    if (isShortDir) dirPenalty = Math.max(dirPenalty, 1.20); // SHORT copy trades get 20% boost
    else if (isLongDir) dirPenalty = Math.min(dirPenalty, 0.60); // LONG copy trades get 40% penalty
  }
  breakdown.dirPenalty = Math.round(dirPenalty * 100);
  const recentPnl = p.recent_pnl ?? 0;
  const recentDd = p.recent_max_dd ?? 0;
  const recentScoreRaw = recentPnl - recentDd;
  breakdown.recentScore = Math.round(Math.max(0, Math.min(100, recentScoreRaw)));

  // 8. Entry zone drift - v97 overhaul based on correlation data.
  // OLD: penalized >5% PnL as "chase risk". But data shows >72h picks (high PnL) = 100% WR.
  // NEW: Only penalize losers. Winners get neutral-to-positive treatment.
  // The "chase risk" concern is handled by the TP/SL hit detection, not by crushing winners.
  const pnl = p.pnl_pct ?? 0;
  let entryDrift = 1.0;
  if (pnl < -5) entryDrift = 0.25;       // Deeply underwater - failed thesis
  else if (pnl < -3) entryDrift = 0.40;   // Significantly losing
  else if (pnl < -1) entryDrift = 0.70;   // Mildly losing
  else if (pnl >= 0 && pnl <= 3) entryDrift = 1.0;  // Ideal zone - entry confirmed
  else if (pnl > 3) entryDrift = 1.0;    // v97: Winners keep full score (was 0.85/0.6/0.4)
  // TP/SL hit detection handles the "when to close" question separately
  breakdown.entryDrift = Math.round(entryDrift * 100);

  // 6b. Regime Sentinel weight adjustment - boost relevant components based on market cycle
  // Uses on-chain regime from regime_sentinel.py (ACCUMULATION/MARKUP/DISTRIBUTION/MARKDOWN)
  // Applied BEFORE rawTotal so component boosts flow into the weighted sum.
  // Direction-based multiplier (regimeAdj) applied AFTER as a post-hoc penalty/bonus.
  let regimeAdj = 1.0;
  let regimeLabel = '';
  const sentinelRegime = (p.regime || p.sentinel_regime || '').toUpperCase();
  const pickDir = (p.direction || '').toUpperCase();
  const isLong = pickDir === 'LONG' || pickDir === 'BUY';
  const isShort = pickDir === 'SHORT' || pickDir === 'SELL';
  if (sentinelRegime === 'ACCUMULATION') {
    breakdown.forward = Math.round(Math.min(100, breakdown.forward * 1.3));
    breakdown.consensus = Math.round(Math.min(100, breakdown.consensus * 1.2));
    regimeLabel = 'ACCUMULATION (+30% fwd, +20% consensus)';
  } else if (sentinelRegime === 'MARKUP') {
    breakdown.signal = Math.round(Math.min(100, breakdown.signal * 1.3));
    breakdown.freshness = Math.round(Math.min(100, breakdown.freshness * 1.2));
    regimeLabel = 'MARKUP (+30% signal, +20% fresh)';
  } else if (sentinelRegime === 'DISTRIBUTION') {
    breakdown.noConflict = Math.round(Math.min(100, breakdown.noConflict * 1.5));
    regimeAdj = isLong ? 0.8 : 1.0;
    regimeLabel = 'DISTRIBUTION (+50% no-conflict' + (isLong ? ', -20% LONG penalty)' : ')');
  } else if (sentinelRegime === 'MARKDOWN') {
    breakdown.noConflict = Math.round(Math.min(100, breakdown.noConflict * 2.0));
    if (isLong) regimeAdj = 0.5;
    else if (isShort) regimeAdj = 1.0;
    else regimeAdj = 0.7;
    regimeLabel = 'MARKDOWN (+100% no-conflict' + (isLong ? ', -50% LONG penalty)' : isShort ? ', SHORT favored)' : ')');
  }
  breakdown.regimeAdj = Math.round(regimeAdj * 100);
  breakdown.regimeLabel = regimeLabel;

  // Weighted composite (raw, before trust tier)
  // v98.1 weights: strategy 15%, signal 15%, freshness 10%, forward 10%, consensus 20%, noConflict 5%, livePnl 20%, timeframe 5% (NEW)
  // Changes from v97 based on 1,908-trade backtest (Mar 16 2026):
  //   forward 20%?10%: Forward WR is ANTI-predictive (FW?65% = 25% actual WR)
  //   strategy 20%?15%: Relies on same unreliable forward data
  //   consensus 15%?20%: Confluence?3 = 90.7% WR - strongest signal
  //   livePnl 15%?20%: r=0.62 correlation, best single predictor
  //   NEW timeframe 5%: INTRADAY 86% WR vs POSITION 8.3% WR
  const livePnlScore = Math.max(0, Math.min(100, (pickPnl + 5) * 10)); // -5%?0, 0%?50, 5%?100
  breakdown.livePnl = Math.round(livePnlScore);
  // v98.1: Timeframe quality score - data-driven from 1,908 closed trades
  const tf = (p.timeframe || '').toUpperCase();
  let tfScore = 50; // default
  if (tf === 'INTRADAY') tfScore = 90;        // 86% WR, +6.74% avg
  else if (tf === 'SWING') tfScore = 45;       // 44.3% WR, +0.61% avg
  else if (tf === 'SCALP') tfScore = 40;       // 41.5% WR, -0.53% avg
  else if (tf === 'POSITION') tfScore = 10;    // 8.3% WR, -4.93% avg - near-death
  breakdown.timeframe = tfScore;
  const rawTotal = Math.round(
    breakdown.strategy * 0.15 +
    breakdown.signal * 0.15 +
    breakdown.freshness * 0.10 +
    breakdown.forward * 0.10 +
    breakdown.consensus * 0.20 +
    breakdown.noConflict * 0.05 +
    breakdown.livePnl * 0.20 +
    breakdown.timeframe * 0.05
  );

  // Apply trust tier multiplier
  const trust = getTrustTier(p);
  p.trust_tier = trust.tier;
  p.trust_weight = trust.w;
  p.trust_reason = trust.reason;
  // Compute trust_score (0-10) from tier weight + pick quality signals
  const _ts_base = trust.w * 7; // tier tier contributes up to 7 pts
  const _ts_freshness = (p.age_hours != null && p.age_hours < 4) ? 1.0 : (p.age_hours < 12) ? 0.5 : 0;
  const _ts_edge = (p.strat_fwd_wr > 55 && (p.strat_fwd_trades||0) >= 5) ? 1.5 : (p.strat_fwd_wr > 45) ? 0.5 : 0;
  const _ts_regime = (breakdown.regime > 6) ? 0.5 : 0;
  p.trust_score = Math.min(10, Math.round((_ts_base + _ts_freshness + _ts_edge + _ts_regime) * 10) / 10);
  p.trust_breakdown = {freshness: Math.round(_ts_freshness*2), edge: Math.round(_ts_edge*2), agreement: Math.round(trust.w*3), regime: Math.round(_ts_regime*4)};

  // v100: Calibrated trust floor � 0.50x was too generous, letting zero-track-record
  // systems hit score=100. Lowered to 0.35x so unproven picks cap around 60-65.
  // Systems with proven bad WR (<30% on 10+ trades) get harder penalty.
  let trustWeightFloored = Math.max(0.35, trust.w);
  if (D.systems) {
    const _tsys = D.systems.find(s => s.name === p.source_system);
    if (_tsys && (_tsys.closed_picks || 0) >= 10 && (_tsys.win_rate || 0) < 30) {
      trustWeightFloored = Math.min(trustWeightFloored, 0.25); // proven losers capped at 0.25x
    }
  }
  const afterTrust = Math.round(rawTotal * trustWeightFloored);
  breakdown.trust = Math.round(trust.w * 100);

  // 9b. Signal Insight multiplier - penalize DANGER picks, boost GOLDEN
  // Based on 1000+ closed forward-tested trades analysis (Mar 15 2026)
  // Phase 2 (Mar 16 2026): Graduated allocation tiers take priority when available.
  // Allocation tier score_multiplier: S=1.0x, A=0.60x, B=0.30x, C=0.20x, ELIMINATED=0.02x
  let insightMult = 1.0;
  if (p._allocTier) {
    // Graduated allocation tier - data-driven from rolling 20-trade window
    insightMult = p._allocTier.score_multiplier ?? 1.0;
  } else if (p._signalInsight) {
    // Fallback to legacy insight tiers for strategies without allocation data
    const si = p._signalInsight;
    if (si.tier === 'DANGER')  insightMult = 0.35;  // -65% score for dead/failing strategies
    else if (si.tier === 'WARNING') insightMult = 0.65; // -35% for overfit/KIMI solo
    else if (si.tier === 'GOLDEN')  insightMult = 1.15; // +15% boost for walk-forward proven
    else if (si.tier === 'STRONG')  insightMult = 1.10; // +10% for consensus + validated
    // GOOD tier gets no modifier (informational only)
  }
  breakdown.insightMult = Math.round(insightMult * 100);

  // 9c. Consensus quality multiplier (Grok review 2026-03-16):
  // 3+ system agreement historically 78.6% WR. Boost consensus picks, penalize solo picks.
  // Also anti-herding: if ALL agreeing systems are the same system, no boost (Grok: "battleground herding risk")
  let consensusMult = 1.0;
  const agreeCt = p.agreement_count || 0;
  const uniqueSystems = new Set((p.source_systems || []).map(s => s.replace(/_(standalone|live_signals|signal_tracking)$/, '')));
  if (agreeCt >= 3 && uniqueSystems.size >= 2) {
    consensusMult = 1.20; // +20% for 3+ diverse system agreement (historically 78.6% WR)
  } else if (agreeCt >= 2 && uniqueSystems.size >= 2) {
    consensusMult = 1.05; // +5% for 2 diverse systems
  } else if (agreeCt <= 0 && (p.strat_fwd_trades || 0) < 20) {
    consensusMult = 0.85; // -15% for solo unproven picks (herding/noise risk)
  }
  breakdown.consensusMult = Math.round(consensusMult * 100);

  // 9d. Proven Confluence Boost - reward picks backed by historically proven strategies
  // When agreeing strategies have >50 trades, >50% WR, positive avg PnL ? the pick is
  // "based on something that works". Boost score proportional to proven confluence strength.
  let provenBoost = 1.0;
  let provenCount = 0;
  let provenDetails = [];
  if (typeof _strategyStats !== 'undefined') {
    // Check own strategy first
    const ownStrat = p.strategy || '';
    const ownStats = _strategyStats[ownStrat];
    if (ownStats && ownStats.proven) {
      provenCount++;
      provenDetails.push(ownStrat + ' (' + ownStats.trades + 't, ' + ownStats.wr.toFixed(0) + '% WR)');
    }
    // Check confluence strategies
    const confStrats = p.confluence_strategies || [];
    confStrats.forEach(strat => {
      const stats = _strategyStats[strat];
      if (stats && stats.proven) {
        provenCount++;
        provenDetails.push(strat + ' (' + stats.trades + 't, ' + stats.wr.toFixed(0) + '% WR)');
      }
    });
    // Also check agreeing systems' overall performance
    const agreeingSystems = p.source_systems || [];
    agreeingSystems.forEach(sysName => {
      if (D.systems) {
        const sys = D.systems.find(s => s.name === sysName);
        if (sys && (sys.closed_picks || 0) >= 50 && (sys.win_rate || 0) >= 50 && (sys.total_pnl_pct || 0) > 0) {
          provenCount++;
          provenDetails.push(sysName + ' (sys: ' + sys.closed_picks + 't, ' + (sys.win_rate||0).toFixed(0) + '% WR)');
        }
      }
    });
  }
  // Graduated boost: more proven agreement = bigger boost
  if (provenCount >= 3) provenBoost = 1.25;       // +25% - 3+ proven strategies/systems agree
  else if (provenCount >= 2) provenBoost = 1.15;   // +15% - 2 proven agree
  else if (provenCount >= 1) provenBoost = 1.08;   // +8% - 1 proven strategy backs this
  breakdown.provenBoost = Math.round(provenBoost * 100);
  breakdown.provenCount = provenCount;
  breakdown.provenDetails = provenDetails;

  // v99: PnL-aware time decay - STOP CRUSHING WINNERS
  // v98 problem: 0.50x floor meant +20% winners still scored ~30 (F grade)
  // v99 fix: Profitable picks get TIME BOOST, not decay. Only losers decay.
  const decayAge = p.age_hours ?? 999;
  let timeDecay;
  if (pickPnl > 0) {
    // PROFITABLE: MOMENTUM BOOST - aging winners are CONFIRMED winners
    // Data: >72h picks with profit = 100% WR. These picks should score HIGHER not lower.
    // 0-6h: 1.0x | 6-24h: 1.05x | 24-48h: 1.10x | 48-72h: 1.15x | 72h+: 1.20x
    timeDecay = decayAge <= 6 ? 1.0 : decayAge <= 24 ? 1.05 : decayAge <= 48 ? 1.10
      : decayAge <= 72 ? 1.15 : 1.20;
  } else if (pickPnl > -2) {
    // BREAKEVEN: gentle decay - may still work out
    // 0-6h: 1.0x | 6-24h: 0.95x | 24-48h: 0.85x | 48h+: 0.75x
    timeDecay = decayAge <= 6 ? 1.0 : decayAge <= 24 ? 0.95 : decayAge <= 48 ? 0.85 : 0.75;
  } else {
    // LOSING: aggressive decay - stale losers should be buried
    // 0-2h: 1.0x | 2-6h: 0.90x | 6-12h: 0.75x | 12-24h: 0.55x | 24-36h: 0.35x | 36h+: 0.20x
    timeDecay = decayAge <= 2 ? 1.0 : decayAge <= 6 ? 0.90 : decayAge <= 12 ? 0.75
      : decayAge <= 24 ? 0.55 : decayAge <= 36 ? 0.35 : 0.20;
  }
  const afterDecay = Math.round(afterTrust * timeDecay);

  // 9. Conflict penalty - REMOVED separate 0.7x multiplier
  //    Was double-dipping: noConflict component (10% weight) already handles this.
  //    Previous 0.7x multiplier + noConflict=0 was a ~44% total reduction,
  //    crushing even PROVEN picks from 67 ? 47. Now handled solely via noConflict component.
  breakdown.conflictPenalty = 100; // No separate multiplier

  // v100: Non-crypto quality gate � systems with zero non-crypto track record get penalized.
  // Closed non-crypto trades from aggregated_picks (0W/8L), kimi_riseoftheclaw (3W/10L),
  // stocks_competition (3W/6L) show these systems have no edge on equities/forex.
  // Systems with 0 closed non-crypto trades (goldmine_stocks, contrarian_consensus) are unproven.
  let ncQualityMult = 1.0;
  const _pickAc = ((p.asset_class || '') + '').toUpperCase();
  const _isNonCrypto = _pickAc === 'EQUITY' || _pickAc === 'FOREX' || _pickAc === 'COMMODITY' || _pickAc === 'FUTURES' || _pickAc === 'ETF';
  if (_isNonCrypto && D.systems) {
    const _ncSys = D.systems.find(s => s.name === p.source_system);
    const _ncClosedAll = _ncSys ? (_ncSys.closed_picks || 0) : 0;
    // Check if this system has any closed NON-CRYPTO picks with positive WR
    // Systems that only proved themselves on crypto shouldn't auto-qualify for stocks
    if (_ncClosedAll === 0) {
      ncQualityMult = 0.30; // Zero track record on anything = heavy penalty
    } else if (_ncSys && (_ncSys.win_rate || 0) < 35) {
      ncQualityMult = 0.40; // System is losing overall = penalty on non-crypto too
    } else {
      ncQualityMult = 0.70; // System has some track record but not proven on non-crypto specifically
    }
  }
  breakdown.ncQualityMult = Math.round(ncQualityMult * 100);

  // v98.1: Combined multiplier with floor to prevent extinction stacking.
  // Old: trust 0.10 - insight 0.30 - timeDecay 0.25 - dirPenalty 0.60 = 0.0045x (99.55% penalty!)
  // New: compute combined mult, floor at 0.10x so scoring components can still differentiate.
  const combinedMult = (dirPenalty || 1.0) * (entryDrift || 1.0) * (insightMult || 1.0) * (consensusMult || 1.0) * (regimeAdj || 1.0) * (provenBoost || 1.0) * (ncQualityMult || 1.0);
  const flooredMult = Math.max(0.10, combinedMult); // Never let post-trust multipliers crush below 10%
  let adjustedTotal = Math.round(afterDecay * flooredMult);
  breakdown.timeDecay = Math.round(timeDecay * 100);

  // v99: Live PnL floor and SCORING BOOST - market validation OVERRIDES system distrust
  // If a pick is actively profitable, the market is proving the thesis RIGHT.
  // v98 problem: Even with floor, +10% winners still scored 50 (D grade)
  // v99 fix: Profitable picks get significant score boosts proportional to PnL
  let pnlBoost = 0;
  if (pickPnl >= 20) pnlBoost = 45;           // +20% ? +45 pts (A-grade territory)
  else if (pickPnl >= 15) pnlBoost = 35;      // +15% ? +35 pts
  else if (pickPnl >= 10) pnlBoost = 25;      // +10% ? +25 pts
  else if (pickPnl >= 5) pnlBoost = 15;       // +5% ? +15 pts
  else if (pickPnl >= 3) pnlBoost = 8;        // +3% ? +8 pts
  else if (pickPnl >= 1) pnlBoost = 3;        // +1% ? +3 pts
  adjustedTotal += pnlBoost;

  // v100: Untradeable pick penalty — no entry price = can't trade it
  if (!entry) adjustedTotal = Math.round(adjustedTotal * 0.15);

  // v102: Confidence + direction additive penalties (mirrors quality_gates.py 2026-04-03 analysis)
  // These are ADDITIVE adjustments on top of the multiplier-based score.
  const _confNorm = _rawConf > 1 ? _rawConf / 100 : _rawConf; // normalize to 0-1
  const _trustScore = p.trust_score ?? 5;
  // Overconfidence penalty: conf >= 0.90 = 22.2% WR (worst bucket)
  if (_confNorm >= 0.90) { adjustedTotal -= 20; breakdown.conf_overconfident = -20; }
  // Sweet spot bonus: conf 0.75-0.79 = 87.4% WR (best bucket)
  else if (_confNorm >= 0.75 && _confNorm < 0.80) { adjustedTotal += 18; breakdown.conf_sweet_spot = 18; }
  // LONG + overconfident combo: 19.5% WR — toxic
  if (isLongDir && _confNorm >= 0.90) { adjustedTotal -= 25; breakdown.long_highconf_combo = -25; }
  // LONG + dead zone combo: conf 0.60-0.69 = 31.3% WR on LONGs
  if (isLongDir && _confNorm >= 0.60 && _confNorm < 0.70) { adjustedTotal -= 12; breakdown.long_deadzone_combo = -12; }
  // LONG + low trust combo: trust 0-3 = 36.2% WR on 506 picks
  if (isLongDir && _trustScore > 0 && _trustScore <= 3) { adjustedTotal -= 10; breakdown.long_low_trust_combo = -10; }
  // SHORT base bonus: SHORTs outperform LONGs by 8pp overall
  if (isShortDir) { adjustedTotal += 5; breakdown.short_base_bonus = 5; }

  // HARD FLOORS: Never let a profitable pick score below passing threshold
  // Floor: +1% PnL ? min score 35, +3% ? 45, +5% ? 55, +10% ? 70, +15% ? 80
  if (pickPnl >= 15 && adjustedTotal < 80) adjustedTotal = 80;  // B-grade minimum
  if (pickPnl >= 10 && adjustedTotal < 70) adjustedTotal = 70;  // C-grade minimum
  if (pickPnl >= 5 && adjustedTotal < 55)  adjustedTotal = 55;  // D-grade minimum
  if (pickPnl >= 3 && adjustedTotal < 45)  adjustedTotal = 45;
  if (pickPnl >= 1 && adjustedTotal < 35)  adjustedTotal = 35;
  breakdown.pnlBoost = pnlBoost;
  breakdown.pnlFloor = pickPnl >= 1 ? 'active' : 'none';

  return { score: Math.max(0, Math.min(100, adjustedTotal)), breakdown };
}

function renderPicks() {
  // Compute tier stats from closed picks for tooltips
  if (!window._tierStats) {
    window._tierStats = {};
    const _closed = (D.picks?.recent_closed || []).filter(p => (p.asset_class||'').toUpperCase() === 'CRYPTO' && p.pnl_pct != null);
    const _byTier = {};
    _closed.forEach(p => {
      const tier = p.trust_tier || 'UNKNOWN';
      if (!_byTier[tier]) _byTier[tier] = {wins: 0, losses: 0, pnls: [], strats: new Set()};
      const pnl = parseFloat(p.pnl_pct) || 0;
      _byTier[tier].pnls.push(pnl);
      _byTier[tier].strats.add(p.strategy || '?');
      if (pnl > 0) _byTier[tier].wins++; else _byTier[tier].losses++;
    });
    for (const [tier, v] of Object.entries(_byTier)) {
      const n = v.pnls.length;
      window._tierStats[tier] = {
        trades: n, wins: v.wins, losses: v.losses,
        wr: n > 0 ? Math.round(v.wins / n * 1000) / 10 : 0,
        avg_pnl: n > 0 ? Math.round(v.pnls.reduce((a,b)=>a+b,0) / n * 100) / 100 : 0,
        max_pnl: n > 0 ? Math.round(Math.max(...v.pnls) * 100) / 100 : 0,
        min_pnl: n > 0 ? Math.round(Math.min(...v.pnls) * 100) / 100 : 0,
        total_pnl: Math.round(v.pnls.reduce((a,b)=>a+b,0) * 10) / 10,
        strat_count: v.strats.size,
        updated: new Date().toISOString().slice(0, 16).replace('T', ' ') + ' UTC',
      };
    }
    // Map old RELIABLE name to DEVELOPING for any legacy data
    if (window._tierStats['RELIABLE'] && !window._tierStats['DEVELOPING']) {
      window._tierStats['DEVELOPING'] = window._tierStats['RELIABLE'];
    }
  }
  const f = getFilters();
  // When _showAllPicks is ON, use active_raw (full pool ~150) instead of active (filtered ~40)
  const _showAll = window._showAllPicks === true;
  const _sourcePicks = _showAll
    ? ((D.picks?.active_raw && D.picks.active_raw.length) ? D.picks.active_raw : D.picks?.active)
    : D.picks?.active;
  let activePicks = (_sourcePicks || []).filter(p => matchFilter(p, f));
  // Compute live age_hours from timestamp (server-side age_hours goes stale between regenerations)
  const _now = Date.now();
  activePicks.forEach(p => {
    if (p.timestamp) {
      try {
        let ts = String(p.timestamp).trim();
        if (!/[Z+-]\d{2}:?\d{2}$/.test(ts) && !ts.endsWith('Z')) ts += 'Z';
        const ms = Date.parse(ts);
        if (!isNaN(ms)) p.age_hours = Math.max(0, (_now - ms) / 3600000);
      } catch(e) {}
    }
  });
  // Auto-remove stale low-impact picks: asset-class-aware staleness (72h crypto, 336h non-crypto; sync quality_gates.CRYPTO_HARD_MAX_AGE_HOURS).
  // Bypass when _showAllPicks is ON (user wants full candidate pool)
  if (!_showAll) {
    activePicks = activePicks.filter(p => {
      const age = p.age_hours ?? 999;
      const pnl = p.pnl_pct ?? 0;
      const ac = ((p.asset_class || '') + '').toUpperCase();
      const isNonCrypto = ac === 'FOREX' || ac === 'EQUITY' || ac === 'COMMODITY' || ac === 'FUTURES' || ac === 'BOND' || ac === 'ETF';
      const maxAge = isNonCrypto ? 336 : 72;
      if (age > maxAge && Math.abs(pnl) < 1) return false;
      return true;
    });
  }
  // Filter out picks with garbage entry prices BEFORE regime detection (prevents outlier skew)
  activePicks = activePicks.filter(p => {
    const entry = parseFloat(p.entry_price) || 0;
    if (entry <= 0) return false;  // No entry price = useless for tracking
    if (entry > 1000000) return false;  // $1M+ entry = broken system (mercury2_fast etc)
    return true;
  });
  if (_smartPickState.active && _smartPickState.rowMap) {
    activePicks = activePicks.map(p => Object.assign({}, p, _smartPickState.rowMap.get(smartPickKey(p)) || _smartPickState.rowMap.get(smartPickLooseKey(p)) || {}));
  }
  // ?? Market Regime Detection (fixed: uses FULL unfiltered picks, not direction-filtered activePicks) ??
  // Detect regime from aggregate PnL of active crypto LONG picks.
  // If most LONGs are losing, market is bearish. Score penalizes LONG-only systems accordingly.
  // CRITICAL FIX: Use unfiltered picks so regime never shows UNKNOWN when user filters to SHORT direction.
  const _allForRegime = (D.picks?.active || window.DASHBOARD_DATA?.picks?.active || []).filter(p => {
    const entry = parseFloat(p.entry_price) || 0;
    return entry > 0 && entry < 1000000;
  });
  const _cryptoLongs = _allForRegime.filter(p => {
    const d = (p.direction||p.signal_type||'').toUpperCase();
    const ac = (p.asset_class||'').toUpperCase();
    return (d === 'LONG' || d === 'BUY') && (ac === 'CRYPTO' || (p.symbol||'').includes('USD'));
  });
  // Cap individual PnL at -50% to prevent outlier skew (stale picks with 1000%+ PnL)
  const _longPnls = _cryptoLongs.map(p => Math.max(-50, Math.min(50, p.pnl_pct ?? 0))).filter(v => v !== 0);
  // Use MEDIAN instead of mean - resistant to outliers
  const _sortedPnls = [..._longPnls].sort((a,b) => a - b);
  const _medianLongPnl = _sortedPnls.length >= 5 ? _sortedPnls[Math.floor(_sortedPnls.length / 2)] : null;
  const _avgLongPnl = _longPnls.length >= 5 ? _longPnls.reduce((a,b) => a+b, 0) / _longPnls.length : null;
  const _pctLongsLosing = _longPnls.length >= 5 ? _longPnls.filter(v => v < 0).length / _longPnls.length : 0;
  // Regime uses median (outlier-resistant): BEARISH if >65% losing OR median < -2%, CHOPPY if >50% losing, else BULLISH
  const _regimePnl = _medianLongPnl ?? _avgLongPnl;
  let _detectedRegime = _regimePnl === null ? ''
    : _pctLongsLosing > 0.65 || _regimePnl < -2 ? 'BEARISH'
    : _pctLongsLosing > 0.50 || _regimePnl < -0.5 ? 'CHOPPY' : 'BULLISH';
  // Fallback to HMM regime data
  if (!_detectedRegime && window._hmmRegimeData) {
    const _hr = (window._hmmRegimeData.aggregate || {}).market_regime || '';
    if (_hr) _detectedRegime = _hr.toUpperCase() === 'BEAR' ? 'BEARISH' : _hr.toUpperCase() === 'BULL' ? 'BULLISH' : 'CHOPPY';
  }
  // Fallback to Fear & Greed
  if (!_detectedRegime && window._fearGreedValue) {
    _detectedRegime = window._fearGreedValue < 20 ? 'BEARISH' : window._fearGreedValue > 70 ? 'BULLISH' : 'CHOPPY';
  }
  // Override with regime_flip_detector.py output (authoritative: uses momentum, ADX, hysteresis)
  if (window._regimeFlipData && window._regimeFlipData.regime) {
    const _flipRegime = window._regimeFlipData.regime.toUpperCase();
    // regime_flip_detector outputs: BULLISH, BEARISH, CHOPPY, WEAKENING_BULL, WEAKENING_BEAR, LEANING_BULL, LEANING_BEAR
    _detectedRegime = _flipRegime;
    window._regimeFlipRaw = window._regimeFlipData; // store full report for tooltips
  }
  window._marketRegime = _detectedRegime || 'UNKNOWN';
  // Filter out BLOCKED systems - proven losers that should never appear as recommendations
  // Bypass when _showAllPicks is ON (show all systems including blocked)
  if (!_showAll) {
    activePicks = activePicks.filter(p => !isBlockedSystem(p.source_system));
  }
  // HF book (default) or Proven preset: PROVEN + DEVELOPING trust tiers only
  // Bypass when _showAllPicks is ON (shows full trust tier spectrum)
  if (!_showAll && trustBookNarrowed()) {
    activePicks = activePicks.filter(p => {
      const t = getTrustTier(p);
      return t.tier === 'PROVEN' || t.tier === 'DEVELOPING';
    });
  }
  // Score Tier dropdown filter (v99.1): data-backed categories from 2,529 closed trades audit
  const scoreTier = (el('f-score-tier') || {}).value || '';
  if (scoreTier === 'noise') {
    activePicks = activePicks.filter(p => (p.score || 0) < 30);
  } else if (scoreTier === 'paper') {
    activePicks = activePicks.filter(p => { const s = p.score || 0; return s >= 30 && s < 50; });
  } else if (scoreTier === 'trade') {
    activePicks = activePicks.filter(p => (p.score || 0) >= 50);
  } else if (scoreTier === 'conviction') {
    activePicks = activePicks.filter(p => (p.score || 0) >= 70);
  }
  // Legacy compat: score gate filter still used by some preset buttons
  if (window._scoreGateFilter) {
    activePicks = activePicks.filter(p => (p.score || 0) >= 24);
  }
  if (window._verifiedAlphaFilter) {
    activePicks = activePicks.filter(isVerifiedAlphaPick);
  }
  if (window._convictionOnlyFilter) {
    activePicks = (window._hcEdgeStrict ? filterHcStrict : filterHighConvictionOrdered)(activePicks);
  }
  if (window._xiaomiMimoEntryFilter) {
    activePicks = activePicks.filter(passesXiaomiMimoEntryPick);
  }
  // Auto-hide rapid_fire picks with score < 10 (v98.2: 212 picks avg score 8, pure noise)
  // Bypass when _showAllPicks is ON (show all rapid_fire picks including low-score)
  if (!_showAll) {
    activePicks = activePicks.filter(p => {
      if ((p.source_system || '').toLowerCase() === 'rapid_fire' && (p.score || 0) < 10) return false;
      return true;
    });
  }
  // Hide resolved picks (TP HIT + SL HIT) by default - not active entries anymore
  // User can toggle TP winners back on with the button; SL hits always hidden
  const _isResolved = p => {
    const rl = (p._resolved_live || '').toUpperCase();
    const st = (p.status || '').toUpperCase();
    const oc = (p.outcome || '').toUpperCase();
    return rl === 'TP_HIT' || rl === 'SL_HIT' || st === 'TP_HIT' || st === 'SL_HIT' || oc === 'TP_HIT' || oc === 'SL_HIT';
  };
  const _isTpHit = p => {
    return ((p._resolved_live || '').toUpperCase() === 'TP_HIT' || (p.status || '').toUpperCase() === 'TP_HIT' || (p.outcome || '').toUpperCase() === 'TP_HIT');
  };
  // When _showAllPicks is ON, show resolved picks too so user sees full 154 pool.
  if (!window._showAllPicks) {
    activePicks = activePicks.filter(p => {
      if (!_isResolved(p)) return true;  // Not resolved - keep
      if (_isTpHit(p) && window._showTpHitPicks) return true;  // TP HIT + toggle on - keep
      return false;  // All other resolved picks (SL HIT, or TP HIT with toggle off) - hide
    });
  }
  // ?? Build proven strategy stats from closed picks (for Proven Confluence Boost) ??
  // Groups closed picks by strategy name ? {trades, wins, avgPnl, wr, pf}
  // Used by computeScore to boost picks when agreeing strategies are historically proven.
  const _strategyStats = {};
  (D.picks?.closed || []).forEach(p => {
    const strat = p.strategy || '';
    if (!strat) return;
    // WR standard: wins(pnl>0) / resolved(pnl!=0), excludes zero-PnL and open trades
    if (!_strategyStats[strat]) _strategyStats[strat] = { trades: 0, wins: 0, losses: 0, totalPnl: 0, totalWinPnl: 0, totalLossPnl: 0 };
    const s = _strategyStats[strat];
    s.trades++;
    const pnl = p.pnl_pct ?? 0;
    s.totalPnl += pnl;
    if (pnl > 0) { s.wins++; s.totalWinPnl += pnl; }
    else if (pnl < 0) { s.losses++; s.totalLossPnl += Math.abs(pnl); }
    // pnl === 0 (breakeven) excluded from wins and losses
  });
  Object.values(_strategyStats).forEach(s => {
    const resolved = s.wins + s.losses;
    s.wr = resolved > 0 ? (s.wins / resolved * 100) : 0;
    s.avgPnl = s.trades > 0 ? s.totalPnl / s.trades : 0;
    s.pf = s.totalLossPnl > 0 ? s.totalWinPnl / s.totalLossPnl : (s.totalWinPnl > 0 ? 99 : 0);
    s.proven = s.trades >= 50 && s.wr >= 50 && s.avgPnl > 0;
    s.strong = s.trades >= 30 && s.wr >= 55 && s.avgPnl > 0.5;
  });

  // Compute system-wide performance score (0-100) based on system win rate.
  function computeSystemScore(p) {
    if (!D.systems) return 0;
    const sys = D.systems.find(s => s.name === p.source_system);
    if (!sys) return 0;
    // Use win_rate (percentage) directly.
    return Math.round(sys.win_rate ?? 0);
  }
  // Build conflict details: for each symbol, track opposing picks with system trade counts
  const _conflictDetails = {};
  (function buildConflictDetails() {
    const bySymDir = {};
    for (const p of activePicks) {
      const sym = p.symbol || '';
      const dir = (p.direction || '').toUpperCase();
      if (!bySymDir[sym]) bySymDir[sym] = {};
      if (!bySymDir[sym][dir]) bySymDir[sym][dir] = [];
      // Find system trade count from leaderboard
      const sysTrades = (D.systems || []).find(s => s.name === p.source_system);
      bySymDir[sym][dir].push({
        system: p.source_system || '',
        strategy: p.strategy || '',
        trades: sysTrades?.total_trades || 0,
        wr: sysTrades?.win_rate || 0,
      });
    }
    for (const [sym, dirs] of Object.entries(bySymDir)) {
      if (dirs['LONG'] && dirs['SHORT']) {
        _conflictDetails[sym] = { LONG: dirs['LONG'], SHORT: dirs['SHORT'] };
      }
    }
  })();

  activePicks = activePicks.map(p => {
    p.has_conflict = _conflictSymbols.has(p.symbol);
    // Attach conflict details for tooltip
    if (p.has_conflict && _conflictDetails[p.symbol]) {
      const myDir = (p.direction || '').toUpperCase();
      const oppDir = myDir === 'LONG' ? 'SHORT' : 'LONG';
      const mySystems = (_conflictDetails[p.symbol][myDir] || []);
      const opposingSystems = (_conflictDetails[p.symbol][oppDir] || []);
      // Check if any opposing system has 100+ trades (proven)
      const provenOpposing = opposingSystems.filter(s => s.trades >= 100);
      p._conflictInfo = {
        myDir,
        oppDir,
        myDirCount: mySystems.length,
        opposing: opposingSystems.length,
        opposingSystems: opposingSystems.slice(0, 5), // top 5 for tooltip
        provenOpposing: provenOpposing.length,
        provenNames: provenOpposing.map(s => s.system),
      };
    }
    // Preserve server-side elite scores when present. The browser fallback scorer
    // exists for legacy pages that lack build-time scoring, but it should not
    // overwrite already-validated copy trader scores from the payload.
    const hasServerScore = Number.isFinite(Number(p.score));
    // Always compute browser-side score for breakdown, even when using server score
    const computed = computeScore(p);
    const result = hasServerScore ? { score: Number(p.score), breakdown: computed.breakdown } : computed;
    if (!hasServerScore) {
      p.score = result.score;
    }
    // Always set breakdown from computed (browser-side) so tooltip shows components
    p._scoreBreakdown = computed.breakdown;
    // System performance score (0-100)
    p.system_score = computeSystemScore(p);
    // Strategy performance score from breakdown (0-100)
    p.strategy_score = result.breakdown.strategy ?? 0;

    // ?? Meta-Model Win Probability (v98.2) ??????????????????????????????
    // Leak-free logistic regression trained on 1,526 closed trades (AUC 0.7358)
    // Uses only ex-ante features: grade, confluence, trust, direction, timeframe
    // Per 5-AI consensus: these are the only features that matter
    {
      const trustMap = {'DEMOTED':-2,'SANDBOX':-1,'PROBATION':0,'WATCH':1,'DEVELOPING':2,'PROVEN':3};
      const gradeMap = {'F':0,'D':1,'C':2,'B':3,'A':4};
      // v99: ADJUSTED GRADE THRESHOLDS - 98% F grades was meaningless
      const grade = p.score >= 70 ? 'A' : p.score >= 55 ? 'B' : p.score >= 40 ? 'C' : p.score >= 25 ? 'D' : 'F';
      const tf = (p.trade_timeframe || '').toUpperCase();
      const metaFeatures = {
        'grade_code': gradeMap[grade] || 0,
        'Confluence Count': p.agreement_count || 0,
        'trust_code': trustMap[(p._trustTier || p.trust_tier || p.trust_label || '').toUpperCase()] || 0,
        'is_long': (p.direction || '').toUpperCase() === 'LONG' ? 1 : 0,
        'tf_INTRADAY': tf === 'INTRADAY' ? 1 : 0,
        'tf_POSITION': tf === 'POSITION' ? 1 : 0,
        'tf_SCALP': tf === 'SCALP' ? 1 : 0,
        'tf_SWING': tf === 'SWING' ? 1 : 0,
        'Forward Trades': p.strat_fwd_trades || 0,
      };
      // Logistic regression: z = intercept + sum(coef * (x - mean) / std)
      const M = [
        // [coef, mean, std] - only non-zero features from training
        ['grade_code',      2.09919748, 0.30209699, 0.47183677],
        ['Confluence Count', 0.30626347, 1.20314548, 0.67584465],
        ['trust_code',      0.28493187, 0.91153342, 1.37403773],
        ['is_long',         0.26453005, 0.87483617, 0.33090458],
        ['tf_SCALP',       -0.28081655, 0.00262123, 0.05113082],
        ['tf_POSITION',    -0.20420651, 0.00131062, 0.03617870],
        ['tf_SWING',        0.05529973, 0.68741809, 0.46354553],
        ['Forward Trades',  0.01565400, 0.45674967, 5.20136119],
        ['tf_INTRADAY',    -0.00841595, 0.30865007, 0.46193636],
      ];
      let z = 0.0; // intercept - changed from 1.529 (biased everything to 95-100%) to 0.0 (neutral prior)
      for (const [name, coef, mean, std] of M) {
        z += coef * ((metaFeatures[name] || 0) - mean) / (std || 1);
      }
      p._metaWinProb = 1.0 / (1.0 + Math.exp(-z));
      // Cap displayed probability at 85% max - logistic model lacks calibration data above this
      if (p._metaWinProb > 0.85) p._metaWinProb = 0.85;
      p._metaGrade = p._metaWinProb >= 0.80 ? 'A' : p._metaWinProb >= 0.65 ? 'B' : p._metaWinProb >= 0.50 ? 'C' : p._metaWinProb >= 0.35 ? 'D' : 'F';
    }

    // ?? Signal Insight Engine - data-driven badges from 1000+ closed trades ??
    const strat = (p.strategy || '').toLowerCase();
    const sys = (p.source_system || '').toLowerCase();
    const fwdWrRaw = p.strat_fwd_wr ?? p.forward_wr ?? null;
    // Normalize to 0-100 % (pipeline sometimes stores 0-1 fraction; STRONG thresholds expect percent)
    let fwdWrPct = null;
    if (fwdWrRaw != null && Number.isFinite(Number(fwdWrRaw))) {
      let x = Number(fwdWrRaw);
      fwdWrPct = x > 1.5 ? x : x * 100;
    }
    const fwdWr = fwdWrPct;
    const fwdTrades = p.strat_fwd_trades ?? p.forward_trades ?? 0;
    const tf = (p.trade_timeframe || '').toUpperCase();
    const dir = (p.direction || '').toUpperCase();
    const agreeCt = p.agreement_count || 0;
    p._signalInsight = null;

    // GOLDEN: Statistically proven (p<0.05 walk-forward + 50+ trades)
    const PROVEN_STRATS = {
      'crypto_keltner_compression_expansion_v1': {wr:66.1, trades:59, pval:0.0007, note:'Walk-forward validated (p=0.0007). WR improved OOS.'},
      'keltner_compression_expansion_sol_v1': {wr:64.1, trades:39, pval:0.049, note:'Walk-forward passed. 64% WR across 39 closed trades.'},
      'multi_period_rsi_confluence_eth': {wr:60.5, trades:38, pval:null, note:'Walk-forward passed. WR improved out-of-sample.'},
      'multi_period_rsi_confluence_xrp': {wr:64.0, trades:25, pval:null, note:'64% WR, best avg PnL (+0.73%) of all strategies.'},
    };
    // DANGER: Known losers (0% WR on forward-tested trades)
    const KILL_STRATS = ['seasonal_factor_rotation','community_london_breakout_v2_forex'];
    const WARN_STRATS = {'hurst_regime_adaptive': {trades:5, note:'Only 5 trades - insufficient sample. Monitor closely.'}};
    const OVERFIT_STRATS = ['drawdown_recovery_rsi']; // 100% train -> 16.7% OOS
    const KILL_SYSTEMS = ['crypto_winners'];
    const WEAK_SYSTEMS = {'luxalgo_filters': {wr:39.6, trades:91, note:'39.6% WR on 91 trades (36W/55L). Below breakeven - monitor. Previously shown as 15.8% from a stale 19-trade snapshot.'}};
    // ETH-specific: RSI recovery works on BTC (80% WR) but FAILS on ETH (6.2% WR)
    const ETH_TRAP = strat.includes('drawdown_recovery_rsi') && (p.symbol||'').toUpperCase().includes('ETH');

    if (PROVEN_STRATS[strat]) {
      const ps = PROVEN_STRATS[strat];
      p._signalInsight = {tier:'GOLDEN', icon:'\u2B50', label:'Proven Edge', color:'#fbbf24',
        detail:`${ps.wr}% WR over ${ps.trades} forward-tested trades. ${ps.note}`};
    } else if (sys === 'deep_value_engine') {
      p._signalInsight = {tier:'GOLDEN', icon:'\u2B50', label:'Hidden Gem', color:'#fbbf24',
        detail:'deep_value_engine: 11/11 wins (100% WR) in paper trading. +$751 total.'};
    } else if (ETH_TRAP) {
      // ETH RSI recovery: 61.5% WR in battleground (16W/10L) but wins were at $1815-1866,
      // losses at $1918+. Current entries above $2100 are uncharted territory.
      const ethEntry = parseFloat(p.entry_price) || 0;
      const ethRisk = ethEntry > 2100 ? 'EXTREME' : ethEntry > 1950 ? 'HIGH' : 'NORMAL';
      if (ethRisk === 'EXTREME') {
        p._signalInsight = {tier:'WARNING', icon:'\u26A0\uFE0F', label:'High Entry', color:'#f97316',
          detail:`drawdown_recovery_rsi_eth: 61.5% WR (16W/10L) in battleground, BUT all wins were at entries $1815-$1866. Losses at $1918+. Current entry $${ethEntry.toFixed(0)} is the highest ever attempted - uncharted territory. Strategy WR may not hold at this price level.`};
      } else if (ethRisk === 'HIGH') {
        p._signalInsight = {tier:'WARNING', icon:'\u26A0\uFE0F', label:'Entry Risk', color:'#f97316',
          detail:`drawdown_recovery_rsi_eth: 61.5% WR but most wins at lower entries ($1815-$1866). Entry at $${ethEntry.toFixed(0)} is in the loss zone ($1918+). Proceed with caution.`};
      }
    } else if (KILL_STRATS.includes(strat)) {
      const tradeMap = {'seasonal_factor_rotation':10, 'community_london_breakout_v2_forex':6};
      const n = tradeMap[strat] || '?';
      p._signalInsight = {tier:'WARNING', icon:'\u26A0\uFE0F', label:'Struggling (0% WR)', color:'#f97316',
        detail:`0% WR on ${n} forward-tested trades. Small sample but concerning. Monitor closely.`};
    } else if (WARN_STRATS[strat]) {
      const ws = WARN_STRATS[strat];
      p._signalInsight = {tier:'WARNING', icon:'\u26A0\uFE0F', label:'Low Sample', color:'#f97316',
        detail: ws.note};
    } else if (OVERFIT_STRATS.includes(strat) && !(p.symbol||'').includes('XRP')) {
      p._signalInsight = {tier:'WARNING', icon:'\u26A0\uFE0F', label:'Overfit Risk', color:'#f97316',
        detail:'Walk-forward collapsed: 100% train WR -> 16.7% OOS. Likely curve-fit. Use with caution.'};
    } else if (KILL_SYSTEMS.includes(sys)) {
      p._signalInsight = {tier:'DANGER', icon:'\u274C', label:'Failing System', color:'#ef4444',
        detail:`${sys}: 0% WR across 10 trades. Losing money consistently.`};
    } else if (WEAK_SYSTEMS[sys]) {
      const wk = WEAK_SYSTEMS[sys];
      p._signalInsight = {tier:'WARNING', icon:'\u26A0\uFE0F', label:'Low WR System', color:'#f97316',
        detail:`${sys}: ${wk.wr}% WR on ${wk.trades} trades. ${wk.note}`};
    } else if (sys === 'kimi_live_signals' || (sys === 'kimi_riseoftheclaw' && agreeCt < 2)) {
      p._signalInsight = {tier:'WARNING', icon:'\uD83E\uDD1E', label:'KIMI Solo', color:'#f97316',
        detail:'KIMI standalone: 8% WR across 340 closed trades. Only trust when 3+ systems agree.'};
    } else if (agreeCt >= 3 && fwdTrades >= 10 && (fwdWrPct != null && fwdWrPct >= 55)) {
      p._signalInsight = {tier:'STRONG', icon:'\uD83D\uDCA1', label:'3+ Consensus', color:'#22c55e',
        detail:`${agreeCt} systems agree + ${fwdWrPct.toFixed(0)}% fwd WR (${fwdTrades} trades). Sweet spot: 3-sys consensus = 78.6% WR historically.`};
    } else if (agreeCt >= 3) {
      p._signalInsight = {tier:'GOOD', icon:'\uD83E\uDD1D', label:'Multi-Agree', color:'#60a5fa',
        detail:`${agreeCt} systems agree on this pick. 3+ consensus historically 78.6% WR.`};
    } else if (fwdTrades >= 20 && (fwdWrPct != null && fwdWrPct >= 60)) {
      p._signalInsight = {tier:'STRONG', icon:'\u2705', label:'Fwd Validated', color:'#22c55e',
        detail:`${fwdWrPct.toFixed(0)}% WR over ${fwdTrades} forward-tested trades. Statistically meaningful sample.`};
    } else if (strat.includes('ml_predictor') && dir === 'SHORT') {
      p._signalInsight = {tier:'GOOD', icon:'\uD83D\uDD0D', label:'ML Short Edge', color:'#60a5fa',
        detail:'ML Predictor SELL signals: 85.7% WR (6/7). BUY signals are 4.2% - short-only edge.'};
    }

    // ?? Graduated Allocation Tier Engine (Phase 2 - Mar 16 2026) ??
    // Formal promotion/demotion tiers with allocation limits.
    // S-Core (50% alloc, 1.0x score), A-Viable (30%, 0.6x), B-Probation (15%, 0.3x),
    // C-Recovery (5%, 0.05x), Eliminated (0%, 0x).
    p._allocTier = null;
    const _allocTierDefs = {
      TIER_S_CORE:      {label:'S-Core',      allocation_max:0.50, score_multiplier:1.00, color:'#fbbf24', icon:'\u2B50', desc:'Elite tier: walk-forward proven with statistically significant alpha. Requires WR\u226565%, 50+ trades, PF\u22652.0. Full allocation (50%).'},
      TIER_A_VIABLE:    {label:'A-Viable',     allocation_max:0.30, score_multiplier:0.60, color:'#22c55e', icon:'\u2705', desc:'Strategy shows statistical viability: meets minimum trade count (20+), positive expectancy (WR\u226555%, PF\u22651.5), and passes basic quality gates. Not yet elite but worth allocating to at moderate size (30%).'},
      TIER_B_PROBATION: {label:'B-Probation',  allocation_max:0.15, score_multiplier:0.30, color:'#f97316', icon:'\u26A0\uFE0F', desc:'On notice: strategy has 10+ trades but marginal edge (WR 45-55%). Must improve or face demotion. Reduced allocation (15%).'},
      TIER_C_RECOVERY:  {label:'C-Recovery',   allocation_max:0.05, score_multiplier:0.20, color:'#ef4444', icon:'\u274C', desc:'Last chance: strategy is underperforming (WR 35-45%). Gets 10 more trades to prove itself or faces elimination. Minimal allocation (5%).'},
      ELIMINATED:       {label:'Eliminated',   allocation_max:0.00, score_multiplier:0.02, color:'#64748b', icon:'\uD83D\uDEAB', desc:'Strategy failed to meet minimum viability thresholds. Zero allocation. Requires walk-forward validation to re-enter as C-Recovery.'}
    };
    const _atWr = (fwdWrPct != null ? fwdWrPct :0) / 100;
    const _atTrades = fwdTrades || 0;
    const _atPf = p.strat_fwd_pf ?? p.forward_pf ?? 0;
    if (_atTrades >= 5) {
      let _tierKey = 'ELIMINATED';
      if (_atWr >= 0.65 && _atTrades >= 50 && _atPf >= 2.0) _tierKey = 'TIER_S_CORE';
      else if (_atWr >= 0.55 && _atTrades >= 20 && _atPf >= 1.5) _tierKey = 'TIER_A_VIABLE';
      else if (_atWr >= 0.45 && _atTrades >= 10) _tierKey = 'TIER_B_PROBATION';
      else if (_atWr >= 0.35) _tierKey = 'TIER_C_RECOVERY';
      const _td = _allocTierDefs[_tierKey];
      const _promoPath = {
        TIER_S_CORE: 'Maintain WR\u226560%. Drops below \u2192 A-Viable.',
        TIER_A_VIABLE: 'WR\u226565% + PF\u22652.0 over 20t \u2192 S-Core. WR<50% \u2192 B-Probation.',
        TIER_B_PROBATION: 'WR\u226555% + PF\u22651.5 \u2192 A-Viable. WR<40% \u2192 C-Recovery.',
        TIER_C_RECOVERY: 'Last chance: 10 trades. WR\u226545% \u2192 B-Probation. WR<35% \u2192 Eliminated.',
        ELIMINATED: 'Walk-forward validation required to re-enter as C-Recovery.'
      }[_tierKey] || '';
      p._allocTier = {
        tier: _tierKey, label: _td.label, allocation_max: _td.allocation_max,
        score_multiplier: _td.score_multiplier, color: _td.color, icon: _td.icon,
        wr: (_atWr * 100).toFixed(1), trades: _atTrades, pf: _atPf.toFixed(2),
        promotion_path: _promoPath, desc: _td.desc || '',
        detail: _td.label + ' \u2014 WR:' + (_atWr*100).toFixed(1) + '%, ' + _atTrades + 't, PF:' + _atPf.toFixed(2) + ' | Max alloc: ' + (_td.allocation_max*100).toFixed(0) + '% | Score mult: ' + (_td.score_multiplier*100).toFixed(0) + '%'
      };
    }

    return p;
  });
  let closedPicks = (D.picks?.recent_closed || []).filter(p => matchFilter(p, f));
  closedPicks = closedPicks.filter(p => !isBlockedSystem(p.source_system));
  // Default sort: most recently closed first
  closedPicks.sort((a, b) => {
    const ta = a.closed_at || a.exit_timestamp || a.resolved_at || '';
    const tb = b.closed_at || b.exit_timestamp || b.resolved_at || '';
    return tb.localeCompare(ta);
  });
  // Apply score tier filter to closed picks (same as active picks)
  if (scoreTier === 'noise') { closedPicks = closedPicks.filter(p => (p.score || 0) < 30); }
  else if (scoreTier === 'paper') { closedPicks = closedPicks.filter(p => { const s = p.score || 0; return s >= 30 && s < 50; }); }
  else if (scoreTier === 'trade') { closedPicks = closedPicks.filter(p => (p.score || 0) >= 50); }
  else if (scoreTier === 'conviction') { closedPicks = closedPicks.filter(p => (p.score || 0) >= 70); }
  if (window._convictionOnlyFilter) {
    closedPicks = (window._hcEdgeStrict ? filterHcStrict : filterHighConvictionOrdered)(closedPicks);
  }
  if (window._xiaomiMimoEntryFilter) {
    closedPicks = closedPicks.filter(passesXiaomiMimoEntryPick);
  }

  // Store for AI analysis modal lookup
  window._renderedPicks = activePicks;

  // Apply advanced dropdown sort or column header sort
  if (f.sort) {
    activePicks = advancedSort(activePicks, f.sort);
    closedPicks = advancedSort(closedPicks, f.sort);
  } else {
    activePicks = sortPicks(activePicks, sortCol);
    closedPicks = sortPicks(closedPicks, sortCol);
  }

  // Show active filters summary with NAMES of active filters
  const activeFilters = [];
  if (f.pnl) activeFilters.push({name: 'PnL', val: f.pnl === 'pos' ? '>0%' : f.pnl === 'neg' ? '<0%' : f.pnl === 'gt5' ? '>5%' : '>10%'});
  if (f.conf) activeFilters.push({name: 'Conf', val: '?' + f.conf});
  if (f.age) activeFilters.push({name: 'Age', val: '?' + f.age + 'h'});
  if (f.tpRem) activeFilters.push({name: 'TP Rem', val: '?' + f.tpRem + '%'});
  if (f.sort) activeFilters.push({name: 'Sort', val: f.sort.replace(/_/g,' ')});
  if (f.dir) activeFilters.push({name: 'Dir', val: f.dir});
  if (f.asset) activeFilters.push({name: 'Asset', val: f.asset});
  if (f.system) activeFilters.push({name: 'System', val: f.system.replace(/_/g,' ')});
  if (f.conflicts && f.conflicts !== '') activeFilters.push({name: 'Conflicts', val: f.conflicts});
  if (trustBookNarrowed()) activeFilters.push({name: 'Trust', val: window._provenOnlyFilter ? 'Proven preset' : 'HF book', tip: window._provenOnlyFilter ? 'Proven preset: only picks from systems explicitly tagged PROVEN in the trust registry.' : 'HF book (Hedge-Fund book): only picks with trust_tier = PROVEN or DEVELOPING. Filters out WATCH/UNPROVEN/PROBATION/SANDBOX/DEMOTED tiers. This is the default high-quality view. Click Show All Picks to turn off.'});
  if (_smartPickState.active) activeFilters.push({name: 'Mode', val: 'Smart Picks'});
  if (window._scoreGateFilter) activeFilters.push({name: 'Gate', val: 'Score \u2265 24'});
  if (window._xiaomiMimoEntryFilter) activeFilters.push({name: 'Mimo', val: 'entry-time QC', tip: 'Entry-time Xiaomi Mimo filter: regime aligned, fwd WR\u22655% with \u22653 trades, tech 3/3, confluence 2\u20134, trust WATCH/PROVEN/DEVELOPING, TF INTRADAY/SWING, symbol blocklist.'});
  const _scoreTierV = (el('f-score-tier') || {}).value || '';
  if (_scoreTierV === 'trade') activeFilters.push({name: 'Score', val: '\u2265 50'});
  else if (_scoreTierV === 'conviction') activeFilters.push({name: 'Score', val: '\u2265 70'});
  else if (_scoreTierV === 'paper') activeFilters.push({name: 'Score', val: '30-49'});
  else if (_scoreTierV === 'noise') activeFilters.push({name: 'Score', val: '< 30'});
  const filterNote = activeFilters.length > 0
    ? ` <span style="color:var(--purple);font-size:12px">(${activeFilters.length} filter${activeFilters.length>1?'s':''}: ${activeFilters.map(f => `<span style="background:rgba(167,139,250,0.15);padding:1px 6px;border-radius:3px;margin:0 2px;cursor:help" title="${(f.tip || (f.name + ': ' + f.val)).replace(/"/g,'&quot;')}">${f.name}=${f.val}</span>`).join(' ')})</span>`
    : '';

  // Correlation warning: detect ?3 picks with same strategy+direction on different symbols
  let corrWarnings = '';
  const corrGroups = {};
  (D.picks?.active || []).forEach(p => {
    const key = (p.strategy||'') + '|' + (p.direction||'');
    if (!corrGroups[key]) corrGroups[key] = [];
    corrGroups[key].push(p.symbol);
  });
  const corrAlerts = Object.entries(corrGroups)
    .filter(([, syms]) => new Set(syms).size >= 3)
    .map(([key, syms]) => {
      const [strat, dir] = key.split('|');
      const uniq = [...new Set(syms)];
      return `<div style="background:rgba(245,158,11,0.1);border:1px solid var(--yellow);border-radius:6px;padding:8px 12px;margin-bottom:8px;font-size:12px"><strong style="color:var(--yellow)">\u26a0 Correlated exposure:</strong> <span style="color:var(--text)">${strat.replace(/_/g,' ')} ${dir} on ${uniq.join(', ')} (${uniq.length} assets)</span></div>`;
    });
  if (corrAlerts.length) corrWarnings = corrAlerts.join('');

  // Conflict warning: same symbol with LONG+SHORT simultaneously
  const symbolDirs = {};
  (D.picks?.active || []).forEach(p => {
    const sym = p.symbol || '';
    if (!symbolDirs[sym]) symbolDirs[sym] = {LONG:[], SHORT:[]};
    if (p.direction === 'LONG') symbolDirs[sym].LONG.push(p.strategy);
    else if (p.direction === 'SHORT') symbolDirs[sym].SHORT.push(p.strategy);
  });
  const conflictEntries = Object.entries(symbolDirs)
    .filter(([, dirs]) => dirs.LONG.length > 0 && dirs.SHORT.length > 0);
  if (conflictEntries.length) {
    let cHtml = '<div style="background:#2d1b1b;border:1px solid #ef4444;border-radius:8px;padding:12px 16px;margin-bottom:16px;">';
    cHtml += '<div style="color:#ef4444;font-weight:600;margin-bottom:8px">\u26a0\ufe0f Direction Conflicts Detected</div>';
    conflictEntries.forEach(([sym, dirs]) => {
      const lc = dirs.LONG.length, sc = dirs.SHORT.length;
      const net = lc > sc ? 'LONG' : sc > lc ? 'SHORT' : 'NEUTRAL';
      const netColor = net === 'LONG' ? '#22c55e' : net === 'SHORT' ? '#ef4444' : '#eab308';
      cHtml += `<div style="color:#fca5a5;font-size:13px;margin:4px 0;">${sym}: LONG \u00d7${lc} (${dirs.LONG.slice(0,3).map(s=>s.replace(/_/g,' ')).join(', ')}${lc>3?'...':''}) vs SHORT \u00d7${sc} (${dirs.SHORT.slice(0,3).map(s=>s.replace(/_/g,' ')).join(', ')}${sc>3?'...':''}) \u2014 NET <span style="color:${netColor};font-weight:600">${net}</span> \u2014 ${lc+sc} systems conflicting</div>`;
    });
    cHtml += '</div>';
    corrWarnings += cHtml;
  }

  // Populate Warnings tab (conflicts & correlated exposure)
  const warnCount = (corrAlerts.length || 0) + conflictEntries.length;
  const warnBtnEl = document.getElementById('tab-btn-warnings');
  if (warnCount > 0) {
    if (warnBtnEl) { warnBtnEl.style.display = ''; warnBtnEl.innerHTML = '\u26a0\ufe0f Warnings <span style="background:#ef4444;color:#fff;border-radius:10px;padding:1px 6px;font-size:10px;margin-left:4px">'+warnCount+'</span>'; }
    const _twEl = el('tab-warnings');
    if (_twEl) _twEl.innerHTML = `<h2 style="margin-bottom:12px">\u26a0\ufe0f ${warnCount} Warning${warnCount!==1?'s':''}</h2>
      <p style="color:var(--text-dim);font-size:12px;margin-bottom:12px">Direction conflicts (LONG vs SHORT on same symbol) and correlated exposure (same strategy on 3+ assets).</p>
      ${corrWarnings}`;
  } else {
    if (warnBtnEl) warnBtnEl.style.display = 'none';
    const _twEl = el('tab-warnings');
    if (_twEl) _twEl.innerHTML = '<div class="empty-state">No warnings detected.</div>';
  }
  // Small inline link to warnings tab from active picks (non-intrusive)
  let warningSection = '';
  if (warnCount > 0) {
    warningSection = `<div style="margin-bottom:8px;font-size:12px;color:#ef4444;cursor:pointer" onclick="document.querySelectorAll('.tab-btn').forEach(b=>b.classList.remove('active'));document.querySelectorAll('.tab-content').forEach(c=>c.classList.remove('active'));document.getElementById('tab-btn-warnings').classList.add('active');document.getElementById('tab-warnings').classList.add('active');">\u26a0\ufe0f ${warnCount} warning${warnCount!==1?'s':''} (conflicts & correlated exposure) \u2014 <u>view Warnings tab</u></div>`;
  }
  // Integrity check: warn if visible count is very low with no user filters active
  const _hasUserFilters = !!(getFilters().asset || getFilters().system || getFilters().status || getFilters().dir || getFilters().search || getFilters().pnl || getFilters().conf || getFilters().age || _smartPickState.active || trustBookNarrowed());
  const _backendActiveCount = ((D.picks && D.picks.active) || []).length;
  if (!_hasUserFilters && activePicks.length < 20 && _backendActiveCount > 50) {
    warningSection = `<div style="margin-bottom:12px;padding:10px 14px;background:rgba(239,68,68,0.12);border:2px solid #ef4444;border-radius:8px;font-size:13px;color:#fca5a5">\u26a0\ufe0f <strong>DATA INTEGRITY WARNING:</strong> Only ${activePicks.length} picks are visible with no filters applied, but the backend has ${_backendActiveCount} active picks. This is likely a stale-embedded-data issue (page loaded with old HTML before fresh JSON arrived). <strong>Hard-refresh the page (Ctrl+Shift+R)</strong> to reload the latest data.</div>` + warningSection;
  }
  // Regime banner
  // Regime banner colors: support WEAKENING_BULL, WEAKENING_BEAR, LEANING_BULL, LEANING_BEAR + legacy BULLISH/BEARISH/CHOPPY
  const _regimeColorMap = {
    'BEARISH': '#ef4444', 'WEAKENING_BEAR': '#f97316', 'LEANING_BEAR': '#fca5a5',
    'BULLISH': '#22c55e', 'WEAKENING_BULL': '#eab308', 'LEANING_BULL': '#86efac',
    'CHOPPY': '#f59e0b', 'UNKNOWN': '#6b7280'
  };
  const _regimeIconMap = {
    'BEARISH': '\u{1F534}', 'WEAKENING_BEAR': '\u{1F7E0}', 'LEANING_BEAR': '\u{1F7E1}',
    'BULLISH': '\u{1F7E2}', 'WEAKENING_BULL': '\u{1F7E1}', 'LEANING_BULL': '\u{1F7E2}',
    'CHOPPY': '\u{1F7E1}', 'UNKNOWN': '\u26AA'
  };
  const regimeColor = _regimeColorMap[_marketRegime] || '#6b7280';
  const regimeIcon = _regimeIconMap[_marketRegime] || '\u26AA';
  const _displayPnl = (_regimePnl??0).toFixed(2);
  const _flipExtra = window._regimeFlipRaw ? ` | ADX: ${window._regimeFlipRaw.adx ?? '?'} | RSI 4H: ${window._regimeFlipRaw.rsi_4h ?? '?'} | BTC 24h: ${(window._regimeFlipRaw.btc_24h_change_pct ?? 0).toFixed(1)}%` : '';
  const regimeTip = _marketRegime === 'BEARISH'
    ? `${_pctLongsLosing > 0 ? Math.round(_pctLongsLosing*100) : 0}% of LONGs are losing (median ${_displayPnl}%). LONG picks penalized -30%. Consider SHORT or cash.${_flipExtra}`
    : _marketRegime === 'WEAKENING_BEAR'
    ? `Bear trend losing steam - momentum fading but still bearish. Reduce SHORT conviction.${_flipExtra}`
    : _marketRegime === 'LEANING_BEAR'
    ? `Slightly bearish bias - early signs of weakness. Favor SHORT with smaller size.${_flipExtra}`
    : _marketRegime === 'CHOPPY'
    ? `${_pctLongsLosing > 0 ? Math.round(_pctLongsLosing*100) : 0}% of LONGs are losing (median ${_displayPnl}%). LONG picks penalized -15%. Mixed signals.${_flipExtra}`
    : _marketRegime === 'WEAKENING_BULL'
    ? `Bull trend losing momentum - ADX/RSI divergence detected. Tighten stops on LONGs.${_flipExtra}`
    : _marketRegime === 'LEANING_BULL'
    ? `Slightly bullish bias - early signs of strength. Favor LONG with smaller size.${_flipExtra}`
    : _marketRegime === 'UNKNOWN'
    ? `Insufficient data - need \u22655 active LONG picks with non-zero PnL to detect regime. No scoring penalty applied.`
    : `LONGs performing well (median ${_displayPnl}%). Trending bullish.${_flipExtra}`;
  const regimeBanner = `<div style="background:${regimeColor}15;border:1px solid ${regimeColor}55;border-radius:8px;padding:8px 14px;margin-bottom:12px;display:flex;align-items:center;gap:8px;font-size:13px"><span style="font-size:16px">${regimeIcon}</span><span style="color:${regimeColor};font-weight:600">Market Regime: ${_marketRegime}</span><span style="color:#9ca3af">\u2014 ${regimeTip}</span><button onclick="(async()=>{try{const[r,h,f]=await Promise.all([fetch('https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/alpha_engine/data/regime_report.json?'+Date.now()).then(r=>r.json()).catch(()=>null),fetch('https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/alpha_engine/data/hmm_regime.json').then(r=>r.json()).catch(()=>null),fetch('https://api.alternative.me/fng/?limit=1').then(r=>r.json()).catch(()=>null)]);if(r)window._regimeFlipData=r;if(h)window._hmmRegimeData=h;if(f)window._fearGreedValue=parseInt(f?.data?.[0]?.value||50);renderPicks();renderSummary();}catch(e){}})()" style="margin-left:auto;background:${regimeColor}33;color:${regimeColor};border:1px solid ${regimeColor}55;border-radius:4px;padding:2px 8px;font-size:11px;cursor:pointer;font-weight:600" title="Re-fetch regime data (flip detector + HMM + Fear&amp;Greed) and recalculate">Refresh Regime</button></div>`;

  // Count resolved picks from ALL data (before filtering) for toggle button + info
  // When _showAllPicks is ON, use active_raw pool; otherwise use regular active pool
  const _allRaw = (window._showAllPicks && D.picks?.active_raw && D.picks.active_raw.length) ? D.picks.active_raw : (D.picks?.active || []);
  const _tpHitCount = _allRaw.filter(p => (p._resolved_live || '').toUpperCase() === 'TP_HIT' || (p.status || '').toUpperCase() === 'TP_HIT' || (p.outcome || '').toUpperCase() === 'TP_HIT').length;
  const _slHitCount = _allRaw.filter(p => (p._resolved_live || '').toUpperCase() === 'SL_HIT' || (p.status || '').toUpperCase() === 'SL_HIT' || (p.outcome || '').toUpperCase() === 'SL_HIT').length;
  const _tpLabel = _tpHitCount > 0 ? `${window._showTpHitPicks ? 'Hide' : 'Show'} TP Winners (${_tpHitCount})` : (window._showTpHitPicks ? 'Hide TP Winners' : 'Show TP Winners');
  const _tpHitBtn = ` <button id="btn-tp-hit-toggle" style="background:${window._showTpHitPicks ? 'linear-gradient(135deg,#22c55e,#059669)' : 'linear-gradient(135deg,#374151,#1f2937)'};color:#fff;border:none;border-radius:6px;padding:4px 12px;font-weight:600;font-size:11px;cursor:pointer;vertical-align:middle;margin-left:8px" title="Show/hide picks that already hit Take Profit. These are winners but no longer active entries. Note: SL hits are hidden by default; when 'Show All Picks' is ON, both TP and SL resolved picks are visible.">${_tpLabel}</button>`;
  // Show-All toggle: bypass BOTH backend gates (passes_active_gate) AND client quality filters
  // (BANNED/UNTRUSTED, blocked systems, staleness, low-score rapid_fire) to expose full candidate pool.
  // Reads from picks.active_raw (~170 picks) when available, else falls back to picks.active (~35).
  // Entry-price sanity always applied.
  const _rawPoolRaw = (D.picks?.active_raw && D.picks.active_raw.length) ? D.picks.active_raw : _allRaw;
  const _allRawCount = _rawPoolRaw.length;
  const _activeCount = _allRaw.length;
  const _showAllLabel = window._showAllPicks ? `Hide Filtered (${_activeCount})` : `Show All Picks (${_allRawCount})`;
  const _showAllBtn = ` <button id="btn-show-all-picks" style="background:${window._showAllPicks ? 'linear-gradient(135deg,#f59e0b,#b45309)' : 'linear-gradient(135deg,#374151,#1f2937)'};color:#fff;border:none;border-radius:6px;padding:4px 12px;font-weight:600;font-size:11px;cursor:pointer;vertical-align:middle;margin-left:6px" title="Toggle between quality-gated view (hides BANNED/UNTRUSTED trust tiers, blocked systems, stale picks, low-score rapid_fire) and FULL candidate pool. Entry-price sanity check is always applied.">${_showAllLabel}</button>`;
  const _resolvedNote = (_tpHitCount + _slHitCount) > 0 ? ` <span style="font-size:11px;color:#6b7280;margin-left:4px">(${_tpHitCount} TP + ${_slHitCount} SL resolved, hidden)</span>` : '';
  // ?? IC Winner Predictor Summary Stats ??
  const _icRegimeAligned = activePicks.filter(p => {
    const dir = (p.direction || p.signal_type || '').toUpperCase();
    const regime = (_marketRegime || '').toUpperCase();
    const isLong = dir === 'LONG' || dir === 'BUY';
    const isShort = dir === 'SHORT' || dir === 'SELL';
    return (isLong && regime.includes('BULL')) || (isShort && regime.includes('BEAR'));
  }).length;
  const _icStrongCount = activePicks.filter(p => {
    const k = (p.symbol||'') + '|' + (p.strategy||'');
    return window._strongSignals && window._strongSignals[k];
  }).length;
  const _icWrPicks = activePicks.filter(p => p.strat_fwd_wr != null && (p.strat_fwd_trades||0) >= 10);
  const _icAvgWr = _icWrPicks.length > 0 ? (_icWrPicks.reduce((s,p) => s + p.strat_fwd_wr, 0) / _icWrPicks.length).toFixed(1) : 'n/a';
  const _icCopyCount = activePicks.filter(p => {
    const s = (p.strategy||'').toLowerCase();
    const sys = (p.source_system||'').toLowerCase();
    return s.includes('copy_') || s.includes('clone_') || s.includes('hl_') || sys.includes('copy');
  }).length;
  const icSummaryBar = `<div class="ic-summary-bar"><div class="ic-stat"><span style="color:#22c55e">\u2713</span> <span class="ic-stat-val" style="color:${_icRegimeAligned > activePicks.length * 0.5 ? '#22c55e' : '#eab308'}">${_icRegimeAligned}</span> of ${activePicks.length} regime-aligned</div><div class="ic-stat"><span style="color:#fbbf24">\u2605</span> <span class="ic-stat-val">${_icStrongCount}</span> of ${activePicks.length} pass strong signal</div><div class="ic-stat">Avg strategy WR: <span class="ic-stat-val" style="color:${parseFloat(_icAvgWr) >= 55 ? '#22c55e' : parseFloat(_icAvgWr) >= 45 ? '#eab308' : '#ef4444'}">${_icAvgWr}%</span> <span style="color:#6b7280">(${_icWrPicks.length} with data)</span></div><div class="ic-stat" style="color:#a78bfa">${_icCopyCount} copy trader picks <span style="color:#6b7280">(conf inflated, IC=-0.140)</span></div></div>`;
  // ?? High Conviction Consensus Tier Section ??
  // System-level agreement: 5+ independent systems = 82-100% WR (audit-proven golden signal)
  const _consensusPicks = activePicks.filter(p => p.consensus_tier && p.consensus_count >= 3);
  let consensusTierHtml = '';
  if (_consensusPicks.length > 0) {
    // Group by symbol+direction
    const _cGroups = {};
    _consensusPicks.forEach(p => {
      const key = (p.symbol||'') + '|' + ((p.direction||p.signal_type||'').toUpperCase().includes('LONG') ? 'LONG' : 'SHORT');
      if (!_cGroups[key]) {
        _cGroups[key] = {
          symbol: p.symbol || '',
          direction: key.split('|')[1],
          tier: p.consensus_tier,
          count: p.consensus_count || 0,
          systems: p.consensus_systems || [],
          picks: [],
          totalConf: 0,
          totalPnl: 0,
        };
      }
      _cGroups[key].picks.push(p);
      _cGroups[key].totalConf += parseFloat(p.confidence || 0);
      _cGroups[key].totalPnl += parseFloat(p.pnl_pct || 0);
      // Keep highest tier/count
      if ((p.consensus_count || 0) > _cGroups[key].count) {
        _cGroups[key].count = p.consensus_count;
        _cGroups[key].tier = p.consensus_tier;
        _cGroups[key].systems = p.consensus_systems || [];
      }
    });
    const _cList = Object.values(_cGroups).sort((a,b) => {
      const tO = {ULTRA:0, STRONG:1, MODERATE:2};
      return (tO[a.tier]||9) - (tO[b.tier]||9) || b.count - a.count;
    });

    consensusTierHtml = `<div style="margin-bottom:16px;padding:16px;border-radius:10px;border:2px solid ${_cList.some(c=>c.tier==='ULTRA') ? '#f59e0b' : '#22c55e'};background:linear-gradient(135deg,rgba(245,158,11,0.08),rgba(34,197,94,0.05))">`;
    consensusTierHtml += `<div style="display:flex;align-items:center;gap:10px;margin-bottom:12px">`;
    consensusTierHtml += `<span style="font-size:20px">\uD83C\uDFAF</span>`;
    consensusTierHtml += `<div><h3 style="margin:0;font-size:16px;color:#f59e0b;font-weight:700">High Conviction Consensus</h3>`;
    consensusTierHtml += `<div style="font-size:11px;color:#9ca3af">System-level agreement: 5+ systems = 82-100% WR (audit-proven) | 4 systems = STRONG | 3 = MODERATE</div></div>`;
    consensusTierHtml += `</div>`;
    consensusTierHtml += `<table style="width:100%;border-collapse:collapse;font-size:12px">`;
    consensusTierHtml += `<thead><tr style="border-bottom:1px solid var(--border)">`;
    consensusTierHtml += `<th style="text-align:left;padding:6px 8px;color:var(--text-dim);font-size:10px;text-transform:uppercase">Tier</th>`;
    consensusTierHtml += `<th style="text-align:left;padding:6px 8px;color:var(--text-dim);font-size:10px;text-transform:uppercase">Symbol</th>`;
    consensusTierHtml += `<th style="text-align:left;padding:6px 8px;color:var(--text-dim);font-size:10px;text-transform:uppercase">Direction</th>`;
    consensusTierHtml += `<th style="text-align:center;padding:6px 8px;color:var(--text-dim);font-size:10px;text-transform:uppercase">Systems</th>`;
    consensusTierHtml += `<th style="text-align:left;padding:6px 8px;color:var(--text-dim);font-size:10px;text-transform:uppercase">Agreeing Systems</th>`;
    consensusTierHtml += `<th style="text-align:center;padding:6px 8px;color:var(--text-dim);font-size:10px;text-transform:uppercase">Avg Conf</th>`;
    consensusTierHtml += `<th style="text-align:center;padding:6px 8px;color:var(--text-dim);font-size:10px;text-transform:uppercase">Avg PnL</th>`;
    consensusTierHtml += `</tr></thead><tbody>`;

    _cList.forEach(c => {
      const tierColors = {ULTRA:'#f59e0b', STRONG:'#22c55e', MODERATE:'#60a5fa'};
      const tierBg = {ULTRA:'rgba(245,158,11,0.12)', STRONG:'rgba(34,197,94,0.08)', MODERATE:'rgba(96,165,250,0.06)'};
      const tierLabel = {ULTRA:'\u2B50 ULTRA', STRONG:'\u26A1 STRONG', MODERATE:'\u25C6 MODERATE'};
      const tc = tierColors[c.tier] || '#888';
      const bg = tierBg[c.tier] || 'transparent';
      const avgConf = c.picks.length > 0 ? (c.totalConf / c.picks.length * 100).toFixed(1) : '0';
      const avgPnl = c.picks.length > 0 ? (c.totalPnl / c.picks.length).toFixed(2) : '0';
      const pnlColor = parseFloat(avgPnl) >= 0 ? '#22c55e' : '#ef4444';
      const dirColor = c.direction === 'LONG' ? '#22c55e' : '#ef4444';
      const systemsStr = (c.systems || []).map(s => `<span style="display:inline-block;background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.1);border-radius:3px;padding:1px 5px;margin:1px;font-size:10px">${s.replace(/_/g,' ')}</span>`).join('');

      consensusTierHtml += `<tr style="background:${bg};border-bottom:1px solid rgba(255,255,255,0.05)">`;
      consensusTierHtml += `<td style="padding:8px;font-weight:700;color:${tc};white-space:nowrap">${tierLabel[c.tier]||c.tier}</td>`;
      consensusTierHtml += `<td style="padding:8px;font-weight:600;color:#fff">${c.symbol}</td>`;
      consensusTierHtml += `<td style="padding:8px;font-weight:600;color:${dirColor}">${c.direction}</td>`;
      consensusTierHtml += `<td style="padding:8px;text-align:center"><span style="display:inline-block;background:${tc}22;color:${tc};border:1px solid ${tc}44;border-radius:12px;padding:2px 10px;font-weight:700;font-size:13px">${c.count}</span></td>`;
      consensusTierHtml += `<td style="padding:8px">${systemsStr}</td>`;
      consensusTierHtml += `<td style="padding:8px;text-align:center;color:var(--text)">${avgConf}%</td>`;
      consensusTierHtml += `<td style="padding:8px;text-align:center;color:${pnlColor};font-weight:600">${parseFloat(avgPnl) >= 0 ? '+' : ''}${avgPnl}%</td>`;
      consensusTierHtml += `</tr>`;
    });

    consensusTierHtml += `</tbody></table>`;
    consensusTierHtml += `<div style="margin-top:8px;font-size:10px;color:#6b7280;font-style:italic">Based on ${_consensusPicks.length} picks across ${_cList.length} consensus groups. Bonuses applied: ULTRA +15 elite/+3 trust, STRONG +10/+2, MODERATE +5/+1.</div>`;
    consensusTierHtml += `</div>`;
  }
  el('tab-active').innerHTML = regimeBanner + warningSection + consensusTierHtml + `<h2 style="margin-bottom:12px">Active Picks (${activePicks.length})${filterNote}${_tpHitBtn}${_showAllBtn}${_resolvedNote}</h2>` + icSummaryBar + picksTable(activePicks, activeCols);
  // Wire TP HIT toggle button
  const _tpBtn = document.getElementById('btn-tp-hit-toggle');
  if (_tpBtn) _tpBtn.addEventListener('click', () => { window._showTpHitPicks = !window._showTpHitPicks; renderSummary(); renderPicks(); });
  const _showAllBtnEl = document.getElementById('btn-show-all-picks');
  if (_showAllBtnEl) _showAllBtnEl.addEventListener('click', () => {
    window._showAllPicks = !window._showAllPicks;
    // When toggling to "Show All", also drop HF-book trust narrowing and proven-only.
    // Without this, renderPicks() still filters by trustBookNarrowed() and user sees no change.
    if (window._showAllPicks) {
      window._hfTrustBook = false;
      window._provenOnlyFilter = false;
    } else {
      window._hfTrustBook = true;
    }
    if (typeof syncTrustBookUi === 'function') syncTrustBookUi();
    renderSummary();
    renderPicks();
    if (typeof renderVerifiedAlpha === 'function') renderVerifiedAlpha();
  });
  el('tab-closed').innerHTML = `<h2 style="margin-bottom:12px">Recent Closed Picks (${closedPicks.length})${filterNote}</h2>` + picksTable(closedPicks, closedCols);

  // Wire sorting
  document.querySelectorAll('.data-table th[data-col]').forEach(th => {
    th.addEventListener('click', () => {
      const col = th.dataset.col;
      if (sortCol === col) sortAsc = !sortAsc;
      else { sortCol = col; sortAsc = true; }
      el('f-sort').value = '';  // Clear dropdown sort when using column header
      renderPicks();
    });
  });
  // Score tooltip hover
  document.querySelectorAll('.score-badge').forEach(badge => {
    const tip = badge.parentElement.querySelector('.score-tip');
    if (tip) {
      badge.addEventListener('mouseenter', () => { tip.style.display = 'block'; });
      badge.addEventListener('mouseleave', () => { tip.style.display = 'none'; });
    }
  });
}

/** TOXIC badge when payload has toxic_concentration (single-symbol PnL mass >=70%). */
function toxicConcBadgeHtml(s) {
  if (!s || !s.toxic_concentration) return '';
  const esc = t => String(t || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const sym = esc(s.toxic_symbol || '?');
  const pctRaw = s.toxic_share_pct != null ? String(s.toxic_share_pct) + '%' : '';
  const tip = esc(
    'Single-symbol dominance: ' + (s.toxic_symbol || '') + ' drives ' + pctRaw +
    ' of abs(per-symbol PnL) mass. Headline system PnL can be misleading.'
  );
  return '<span style="display:inline-block;margin-left:4px;padding:1px 6px;border-radius:4px;font-size:9px;font-weight:700;background:rgba(239,68,68,0.22);color:#fecaca;border:1px solid rgba(239,68,68,0.5);cursor:help;vertical-align:middle" title="' + tip + '">TOXIC ' + sym + '</span>';
}

// ?? Overview tab ??
function renderOverview() {
  const ac = D.performance?.by_asset_class || {};
  const drillActivePicks = getBaseVisibleActivePicks({ showTpHits: false });
  const drillClosedPicks = getBaseVisibleClosedPicks();
  const drillCountsByAsset = {};
  const drillCountsBySystem = {};
  const ovEsc = text => String(text || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  function classifySysTier(s) {
    const nm = (s.name || '').toLowerCase();
    for (const k of Object.keys(_TRUST_PROBATION)) { if (nm.includes(k)) return 'PROBATION'; }
    for (const k of Object.keys(_TRUST_PROVEN_SYSTEMS)) { if (nm.includes(k)) return 'PROVEN'; }
    for (const k of Object.keys(_TRUST_DEMOTED)) { if (nm.includes(k)) return 'DEMOTED'; }
    return 'SANDBOX';
  }

  function addDrillCount(bucket, key, field) {
    if (!key) return;
    if (!bucket[key]) bucket[key] = { active: 0, closed: 0 };
    bucket[key][field] += 1;
  }

  drillActivePicks.forEach(p => {
    addDrillCount(drillCountsByAsset, p.asset_class || '?', 'active');
    addDrillCount(drillCountsBySystem, p.source_system || '?', 'active');
  });
  drillClosedPicks.forEach(p => {
    addDrillCount(drillCountsByAsset, p.asset_class || '?', 'closed');
    addDrillCount(drillCountsBySystem, p.source_system || '?', 'closed');
  });

  function drillLink(count, filterKey, filterVal, tab) {
    return `<a href="#" class="drill-link" data-filter-key="${filterKey}" data-filter-val="${filterVal}" data-tab="${tab||'active'}" style="color:inherit;text-decoration:underline dotted;cursor:pointer">${count}</a>`;
  }

  let acRows = '';
  for (const [cls, data] of Object.entries(ac)) {
    if (cls.toUpperCase() === 'SPORTS') continue;
    const total = data.wins + data.losses;
    const drill = drillCountsByAsset[cls] || { active: 0, closed: 0 };
    acRows += `<tr>
      <td>${acBadge(cls)}</td>
      <td class="num">${drillLink(drill.active, 'f-asset', cls, 'active')}</td>
      <td class="num">${drillLink(drill.closed, 'f-asset', cls, 'closed')}</td>
      <td class="num">${data.wins}</td>
      <td class="num">${data.losses}</td>
      <td class="num">${total > 0 ? fmt(data.win_rate) + '%' : '\u2014'}</td>
      <td class="num ${pnlClass(data.pnl)}">${fmtPct(data.pnl)}</td>
      <td class="num" style="color:${(data.profit_factor||0)>=1?'var(--green)':'var(--red)'}">${data.profit_factor!=null ? fmt(data.profit_factor,2) : '\u2014'}</td>
      <td class="num">${data.avg_win ? '+'+fmt(data.avg_win,2)+'%' : '\u2014'}</td>
      <td class="num">${data.avg_loss ? '-'+fmt(data.avg_loss,2)+'%' : '\u2014'}</td>
      <td class="num" style="color:${(data.expectancy||0)>=0?'var(--green)':'var(--red)'}">${data.expectancy!=null ? (data.expectancy>=0?'+':'')+fmt(data.expectancy,2)+'%' : '\u2014'}</td>
    </tr>`;
  }

  // ?? Quant-Style System Ranking (industry standard composite score) ??
  // Methodology: Composite score from multiple risk-adjusted metrics, each converted to a percentile
  // rank within the universe. Modeled after CTA Challenge, BarclayHedge, and fund-of-funds due diligence.
  const rankedSys = [...(D.systems || [])].filter(s => s.closed_picks >= 5 && !isBlockedSystem(s.name));

  // Compute composite score for each system
  rankedSys.forEach(s => {
    const wr = s.win_rate || 0;
    const pf = s.profit_factor || 0;
    const exp = s.expectancy || 0;
    const pnl = s.total_pnl_pct || 0;
    const closed = s.closed_picks || 0;

    // Sharpe-like ratio: (avg_pnl / volatility proxy) - use PnL per trade / WR variance as proxy
    const avgPnl = closed > 0 ? pnl / closed : 0;
    const wrVariance = wr * (100 - wr) / 100; // binomial variance proxy
    s._sharpeProxy = wrVariance > 0 ? (avgPnl / Math.sqrt(wrVariance)) * 10 : 0;

    // Calmar-like: return / max drawdown proxy (use worst-case loss estimate)
    s._calmarProxy = (s.max_drawdown && s.max_drawdown < 0) ? Math.abs(pnl / s.max_drawdown) : (pnl > 0 ? 2.0 : 0);

    // Track record length score (0-100)
    s._trackRecord = Math.min(100, closed * 2); // 50 trades = 100

    s._tier = classifySysTier(s);
  });

  // Compute percentile ranks for each metric
  function percentileRank(arr, value) {
    const below = arr.filter(v => v < value).length;
    return arr.length > 1 ? (below / (arr.length - 1)) * 100 : 50;
  }
  const wrArr = rankedSys.map(s => s.win_rate || 0);
  const pfArr = rankedSys.map(s => s.profit_factor || 0);
  const expArr = rankedSys.map(s => s.expectancy || 0);
  const sharpeArr = rankedSys.map(s => s._sharpeProxy || 0);
  const trackArr = rankedSys.map(s => s._trackRecord || 0);

  rankedSys.forEach(s => {
    // Composite = 30% WR + 25% PF + 20% Expectancy + 15% Sharpe proxy + 10% Track Record
    s._composite = Math.round(
      0.30 * percentileRank(wrArr, s.win_rate || 0) +
      0.25 * percentileRank(pfArr, s.profit_factor || 0) +
      0.20 * percentileRank(expArr, s.expectancy || 0) +
      0.15 * percentileRank(sharpeArr, s._sharpeProxy || 0) +
      0.10 * percentileRank(trackArr, s._trackRecord || 0)
    );
    // Quartile badge
    s._quartile = s._composite >= 75 ? 'Q1' : s._composite >= 50 ? 'Q2' : s._composite >= 25 ? 'Q3' : 'Q4';
  });

  function _overviewTierSortRank(t) {
    if (t === 'PROVEN') return 3;
    if (t === 'SANDBOX') return 2;
    if (t === 'DEMOTED') return 1;
    if (t === 'PROBATION') return 0;
    return 2;
  }
  rankedSys.sort((a, b) => {
    const td = _overviewTierSortRank(b._tier) - _overviewTierSortRank(a._tier);
    if (td !== 0) return td;
    return (b._composite || 0) - (a._composite || 0);
  });
  const topSys = rankedSys.slice(0, 15);

  const qColors = {Q1: '#22c55e', Q2: '#60a5fa', Q3: '#f59e0b', Q4: '#ef4444'};
  const tierBadges = {PROVEN: '\u2605', PROBATION: '\u26a0', SANDBOX: '\u2610', DEMOTED: '\u2716'};

  // Strategy drill-down table builder (used in system ranking rows)
  function buildStratDrillDown(sys) {
    const strats = sys.strategies || [];
    if (!strats.length) return '';
    let h = '<table style="width:100%;font-size:11px;border-collapse:collapse">';
    h += '<tr style="color:var(--text-dim)"><th style="text-align:left;padding:2px 6px">Strategy</th><th>Active</th><th>Closed</th><th>WR</th><th>PnL</th><th>Status</th></tr>';
    strats.forEach(st => {
      const wr = st.win_rate != null ? fmt(Math.min(100,st.win_rate),1)+'%' : '\u2014';
      const wrColor = (st.win_rate||0) >= 50 ? 'var(--green)' : 'var(--red)';
      const pnl = st.total_pnl_pct != null ? fmtPct(st.total_pnl_pct) : '\u2014';
      h += '<tr style="border-top:1px solid rgba(255,255,255,0.05)">';
      h += '<td style="padding:2px 6px;color:var(--text-bright)">' + (st.name||'').replace(/_/g,' ') + '</td>';
      h += '<td class="num">' + (st.active_picks||0) + '</td>';
      h += '<td class="num">' + (st.closed_picks||0) + '</td>';
      h += '<td class="num" style="color:' + wrColor + '">' + wr + '</td>';
      h += '<td class="num ' + pnlClass(st.total_pnl_pct) + '">' + pnl + '</td>';
      h += '<td>' + statusBadge(st.status) + '</td>';
      h += '</tr>';
    });
    h += '</table>';
    return h;
  }

  const _scm = D.system_clean_metrics || {};
  let sysRows = topSys.map((s, i) => {
    const drill = drillCountsBySystem[s.name] || { active: 0, closed: 0 };
    const qColor = qColors[s._quartile];
    const rank = i + 1;
    const tierIcon = tierBadges[s._tier] || '';
    const tierColor = s._tier === 'PROVEN' ? '#22c55e' : s._tier === 'PROBATION' ? '#f59e0b' : s._tier === 'DEMOTED' ? '#f97316' : 'var(--text-dim)';
    const compositeTitle = `Composite Score: ${s._composite}/100\nWR Percentile: ${Math.round(percentileRank(wrArr, s.win_rate||0))}%\nPF Percentile: ${Math.round(percentileRank(pfArr, s.profit_factor||0))}%\nExpectancy Percentile: ${Math.round(percentileRank(expArr, s.expectancy||0))}%\nSharpe Proxy Percentile: ${Math.round(percentileRank(sharpeArr, s._sharpeProxy||0))}%\nTrack Record: ${s.closed_picks} trades`;
    const sc = _scm[s.name] || {};
    const medPnl = sc.median_trade_pnl;
    const capPnl = sc.total_pnl_capped;
    const topSPct = sc.top_symbol_pnl_pct || 0;
    const topSName = sc.top_symbol || '';
    const pnlTip = `Raw: ${fmtPct(s.total_pnl_pct)} | Capped +/-10%: ${capPnl != null ? fmtPct(capPnl) : 'N/A'} | Median: ${medPnl != null ? fmtPct(medPnl) : 'N/A'}`;
    const wrDisplay = getSystemWinRateDisplay(s);
    return `<tr>
    <td style="text-align:center;font-weight:700;color:${qColor}">#${rank}</td>
    <td><span style="background:${qColor}22;color:${qColor};padding:1px 6px;border-radius:3px;font-size:10px;font-weight:600;margin-right:4px">${s._quartile}</span>${sysLink(s.name)} <span style="color:${tierColor};font-size:9px">${tierIcon}</span>${toxicConcBadgeHtml(s)}${(s.strategies||[]).length > 0 ? ' <span onclick="event.stopPropagation();_toggleStratDD(\''+s.name+'\')" style="cursor:pointer;font-size:10px;color:var(--cyan);opacity:0.7;margin-left:4px" title="Show strategy breakdown">\u25B6 '+s.strategies.length+' strats</span>' : ''}</td>
    <td class="num">${drillLink(drill.active, 'f-system', s.name, 'active')}</td>
    <td class="num">${drillLink(drill.closed, 'f-system', s.name, 'closed')}</td>
    <td class="num" style="color:${wrDisplay.color}; font-weight:600" title="${wrDisplay.title}">${wrDisplay.text}</td>
    <td class="num ${pnlClass(s.total_pnl_pct)}" title="${pnlTip}">${fmtPct(s.total_pnl_pct)}</td>
    <td class="num ${pnlClass(medPnl)}" style="font-weight:600">${medPnl != null ? fmtPct(medPnl) : '\u2014'}</td>
    <td class="num" style="color:${topSPct > 50 ? 'var(--red)' : topSPct > 25 ? 'var(--yellow)' : 'var(--green)'};font-size:11px" title="${topSName} = ${fmt(topSPct,0)}% of PnL">${topSPct > 0 ? fmt(topSPct,0) + '%' : '\u2014'}</td>
    <td class="num" style="color:${(s.profit_factor||0)>=1?'var(--green)':'var(--red)'}">${s.profit_factor!=null ? fmt(s.profit_factor,2) : '\u2014'}</td>
    <td class="num" style="color:${(s.expectancy||0)>=0?'var(--green)':'var(--red)'}">${s.expectancy!=null ? (s.expectancy>=0?'+':'')+fmt(s.expectancy,2)+'%' : '\u2014'}</td>
    <td style="white-space:nowrap;font-size:11px;color:var(--text-dim)">${s.last_signal_at ? toEST(s.last_signal_at) : '\u2014'}</td>
    <td>${statusBadge(s.status)}</td>
  </tr>
  ${(s.strategies||[]).length > 0 ? '<tr id="strat-dd-'+s.name.replace(/[^a-zA-Z0-9]/g,'_')+'" style="display:none"><td colspan="11" style="padding:4px 8px 12px 24px;background:rgba(255,255,255,0.015)"><div style="font-size:11px;color:var(--text-dim);margin-bottom:4px;font-weight:600">Strategy breakdown for '+s.name.replace(/_/g,' ')+':</div>'+buildStratDrillDown(s)+'</td></tr>' : ''}`}).join('');

  // Wire system name clicks to toggle strategy drill-down
  window._toggleStratDD = function(sysName) {
    const rowId = 'strat-dd-' + sysName.replace(/[^a-zA-Z0-9]/g, '_');
    const row = document.getElementById(rowId);
    if (row) row.style.display = row.style.display === 'none' ? 'table-row' : 'none';
  };

  // ?? Performance Breakdown by Category ??
  // Group systems by tier and WR threshold to show "the good within the horrible"
  const allSys = (D.systems || []).filter(s => (s.closed_picks || 0) >= 1 && !isBlockedSystem(s.name));
  const tierGroups = {PROVEN: [], SANDBOX: [], PROBATION: [], DEMOTED: []};
  allSys.forEach(s => { const t = classifySysTier(s); tierGroups[t].push(s); });

  function tierAgg(systems) {
    // Derive wins/losses from win_rate + closed_picks since backend doesn't send them directly
    const wins = systems.reduce((a,s) => {
      if (s.wins != null) return a + s.wins;
      const c = s.closed_picks || 0;
      const wr = (s.win_rate || 0) / 100;
      return a + Math.round(c * wr);
    }, 0);
    const losses = systems.reduce((a,s) => {
      if (s.losses != null) return a + s.losses;
      const c = s.closed_picks || 0;
      const wr = (s.win_rate || 0) / 100;
      return a + Math.round(c * (1 - wr));
    }, 0);
    const totalPnl = systems.reduce((a,s) => a + (s.total_pnl_pct||0), 0);
    const wr = (wins+losses) > 0 ? (wins/(wins+losses)*100) : 0;
    const closed = systems.reduce((a,s) => a + (s.closed_picks||0), 0);
    const active = systems.reduce((a,s) => a + (s.active_picks||0), 0);
    const sysWins = (s) => s.wins != null ? s.wins : Math.round((s.closed_picks||0) * (s.win_rate||0) / 100);
    const sysLosses = (s) => s.losses != null ? s.losses : Math.round((s.closed_picks||0) * (1 - (s.win_rate||0) / 100));
    const grossWin = systems.reduce((a,s) => a + (s.gross_win||s.avg_win||0)*sysWins(s), 0);
    const grossLoss = systems.reduce((a,s) => a + Math.abs(s.gross_loss||s.avg_loss||0)*sysLosses(s), 0);
    const pf = grossLoss > 0 ? grossWin / grossLoss : (grossWin > 0 ? 99 : 0);
    return {count: systems.length, active, closed, wins, losses, wr, totalPnl, pf};
  }

  const wrGood = allSys.filter(s => s.win_rate >= 50 && (s.closed_picks||0) >= 5);
  const wrBad = allSys.filter(s => s.win_rate < 50 && (s.closed_picks||0) >= 5);

  const tierColors = {PROVEN:'#22c55e', SANDBOX:'#a78bfa', PROBATION:'#f59e0b', DEMOTED:'#ef4444'};
  const tierIcons = {PROVEN:'\u2605', SANDBOX:'\u2610', PROBATION:'\u26a0', DEMOTED:'\u2716'};

  const tierExplain = {
    'Proven Systems': 'Systems containing statistically proven strategies (e.g. Connors RSI-2: 75.7% WR, VIX Spike: 72% WR). NOTE: The dashboard WR shown is the aggregate across ALL strategies in the system - including experimental ones still being tested. Individual proven strategies perform much better than the system-wide average. A system is classified as Proven if it contains at least one forward-verified strategy with significant results. Picks get full (100%) trust weight in scoring.',
    'Sandbox (Unproven)': 'New or unverified systems still accumulating trade history. Need 50+ closed trades to graduate. Picks get reduced trust weight (25%) until proven. Most systems start here.',
    'Probation': 'Systems with documented poor performance - broken risk management, garbage entries, or consistently losing. Picks get minimal weight (10-15%). Must show sustained improvement to exit probation.',
    'Demoted': 'Previously promising strategies that failed on specific assets (e.g., RSI confluence works on ETH but fails on SOL/DOGE). Picks get 25% weight. The strategy itself may be valid on other pairs.'
  };

  function tierRow(label, color, icon, agg, sysNames, systems) {
    if (agg.closed === 0 && agg.active === 0) return '';
    const rowId = 'tier-expand-' + label.replace(/[^a-zA-Z]/g, '');
    const explain = tierExplain[label] || '';
    const infoTip = explain ? ` <span class="sys-desc-tip" style="font-size:11px">\u24D8<span class="sys-desc-popup" style="min-width:280px"><b>${label}</b><br>${explain}</span></span>` : '';
    // Build expandable system list
    let expandHtml = '';
    if (systems && systems.length > 0) {
      const sysRows = systems.map(s => {
        const wr = s.win_rate != null ? fmt(s.win_rate,1) + '%' : 'n/a';
        const pnl = s.total_pnl_pct != null ? fmtPct(s.total_pnl_pct) : 'n/a';
        const pnlC = (s.total_pnl_pct||0) >= 0 ? 'pnl-pos' : 'pnl-neg';
        const closed = s.closed_picks || 0;
        const active = s.active_picks || 0;
        const sysLink = sysLinks[(s.name||'').toLowerCase()] || sysLinks[s.name||''] || '';
        const nameHtml = sysLink ? '<a href="'+sysLink+'" target="_blank" style="color:inherit;text-decoration:underline dotted">'+s.name.replace(/_/g,' ')+'</a>' : s.name.replace(/_/g,' ');
        const provenKey = label === 'Proven Systems' ? Object.keys(_TRUST_PROVEN_SYSTEMS).find(k=>(s.name||'').toLowerCase().includes(k)) : null;
        const provenData = provenKey ? _TRUST_PROVEN_SYSTEMS[provenKey] : null;
        const reason = label === 'Probation' ? (_TRUST_PROBATION[Object.keys(_TRUST_PROBATION).find(k=>(s.name||'').toLowerCase().includes(k))]?.reason || '') :
                       label === 'Demoted' ? (_TRUST_DEMOTED[Object.keys(_TRUST_DEMOTED).find(k=>(s.name||'').toLowerCase().includes(k))]?.reason || '') :
                       provenData ? provenData.reason : '';
        const bestWrHtml = (provenData && provenData.bestWR && s.win_rate < 50) ? ' <span style="color:#22c55e;font-size:10px;margin-left:4px" title="System-wide WR is low because it aggregates 100+ strategies. Best proven strategy: '+provenData.bestStrat+' at '+provenData.bestWR+' WR">[best: '+provenData.bestWR+' '+provenData.bestStrat+']</span>' : '';
        const reasonHtml = reason ? '<span style="color:var(--text-dim);font-size:10px;margin-left:6px">'+reason+'</span>' : '';
        const sWins = s.wins != null ? s.wins : Math.round((s.closed_picks||0) * (s.win_rate||0) / 100);
        const sLosses = s.losses != null ? s.losses : Math.round((s.closed_picks||0) * (1 - (s.win_rate||0) / 100));
        const sGrossWin = (s.gross_win||s.avg_win||0)*sWins;
        const sGrossLoss = Math.abs(s.gross_loss||s.avg_loss||0)*sLosses;
        const sPf = sGrossLoss > 0 ? (sGrossWin / sGrossLoss) : (sGrossWin > 0 ? 99 : 0);
        return '<tr class="tier-sub-'+rowId+'" style="display:none;background:rgba(255,255,255,0.02)"><td style="padding-left:28px;font-size:12px">'+nameHtml+toxicConcBadgeHtml(s)+reasonHtml+'</td><td class="num" style="font-size:12px"></td><td class="num" style="font-size:12px">'+active+'</td><td class="num" style="font-size:12px">'+closed+'</td><td class="num" style="font-size:12px">'+sWins+'</td><td class="num" style="font-size:12px">'+sLosses+'</td><td class="num" style="font-size:12px;color:'+(s.win_rate>=50?'var(--green)':'var(--red)')+'">'+wr+bestWrHtml+'</td><td class="num '+pnlC+'" style="font-size:12px">'+pnl+'</td><td class="num" style="font-size:12px;color:'+(sPf>=1?'var(--green)':'var(--red)')+'">'+( sPf < 90 ? fmt(sPf,2) : '\u221e')+'</td></tr>';
      }).join('');
      expandHtml = sysRows;
      // Add footnote for Proven Systems explaining WR discrepancy
      if (label === 'Proven Systems') {
        expandHtml += '<tr class="tier-sub-'+rowId+'" style="display:none;background:rgba(34,197,94,0.04)"><td colspan="9" style="padding:6px 28px;font-size:11px;color:var(--text-dim);border-top:1px dashed rgba(255,255,255,0.06)"><span style="color:#f59e0b">\u26A0</span> <b>Why do some Proven systems show low WR?</b> Each system runs many strategies (alpha_engine has 100+). The WR shown is the <em>aggregate</em> across all strategies, including experimental ones. The system is Proven because it contains individually verified strategies (e.g. Connors RSI-2: 75.7% WR, VIX Spike: 72%) that consistently outperform. A low system-wide WR with positive Total PnL means the winning strategies\' gains outweigh the losers.</td></tr>';
      }
    }
    return `<tr style="cursor:pointer" onclick="document.querySelectorAll('.tier-sub-${rowId}').forEach(r=>{r.style.display=r.style.display==='none'?'table-row':'none';});this.querySelector('.tier-arrow').textContent=document.querySelector('.tier-sub-${rowId}')?.style.display==='none'?'\u25B6':'\u25BC';">
      <td style="color:${color};font-weight:600"><span class="tier-arrow" style="font-size:10px;margin-right:4px">\u25B6</span>${icon} ${label}${infoTip}</td>
      <td class="num">${agg.count}</td>
      <td class="num">${agg.active}</td>
      <td class="num">${agg.closed}</td>
      <td class="num">${agg.wins}</td>
      <td class="num">${agg.losses}</td>
      <td class="num" style="color:${agg.wr>=50?'var(--green)':'var(--red)'}; font-weight:600">${fmt(agg.wr)}%</td>
      <td class="num ${pnlClass(agg.totalPnl)}" style="font-weight:600">${fmtPct(agg.totalPnl)}</td>
      <td class="num" style="color:${agg.pf>=1?'var(--green)':'var(--red)'}">${agg.pf < 90 ? fmt(agg.pf,2) : '\u221e'}</td>
    </tr>${expandHtml}`;
  }

  const provenAgg = tierAgg(tierGroups.PROVEN);
  const sandboxAgg = tierAgg(tierGroups.SANDBOX);
  const probationAgg = tierAgg(tierGroups.PROBATION);
  const demotedAgg = tierAgg(tierGroups.DEMOTED);
  const wrGoodAgg = tierAgg(wrGood);
  const wrBadAgg = tierAgg(wrBad);

  let breakdownRows = '';
  breakdownRows += tierRow('Proven Systems', tierColors.PROVEN, tierIcons.PROVEN, provenAgg, tierGroups.PROVEN.map(s=>s.name), tierGroups.PROVEN);
  breakdownRows += tierRow('Sandbox (Unproven)', tierColors.SANDBOX, tierIcons.SANDBOX, sandboxAgg, tierGroups.SANDBOX.map(s=>s.name), tierGroups.SANDBOX);
  breakdownRows += tierRow('Probation', tierColors.PROBATION, tierIcons.PROBATION, probationAgg, tierGroups.PROBATION.map(s=>s.name), tierGroups.PROBATION);
  breakdownRows += tierRow('Demoted', tierColors.DEMOTED, tierIcons.DEMOTED, demotedAgg, tierGroups.DEMOTED.map(s=>s.name), tierGroups.DEMOTED);
  breakdownRows += `<tr style="border-top:2px solid var(--border)"><td colspan="9" style="height:4px"></td></tr>`;
  breakdownRows += tierRow('Systems WR \u2265 50% (min 5)', '#22c55e', '\u2713', wrGoodAgg, wrGood.map(s=>s.name), wrGood);
  breakdownRows += tierRow('Systems WR < 50% (min 5)', '#ef4444', '\u2717', wrBadAgg, wrBad.map(s=>s.name), wrBad);

  // ?? Timeframe Stats ??
  const tfStats = (D.summary || {}).timeframe_stats || {};
  const tfLabels = {'24h': 'Last 24h', '7d': 'Last 7d', '30d': 'Last 30d', 'all': 'All Time'};
  let tfRows = '';
  for (const [k, label] of Object.entries(tfLabels)) {
    const tf = tfStats[k] || {};
    if (tf.total_resolved != null) {
      tfRows += `<tr>
        <td style="font-weight:600">${label}</td>
        <td class="num">${tf.total_resolved || 0}</td>
        <td class="num ${pnlClass(tf.total_pnl_raw)}" style="font-weight:600">${fmtPct(tf.total_pnl_raw)}</td>
        <td class="num ${pnlClass(tf.total_pnl_capped)}">${fmtPct(tf.total_pnl_capped)}</td>
        <td class="num ${pnlClass(tf.median_trade_pnl)}" style="font-weight:600">${fmtPct(tf.median_trade_pnl)}</td>
        <td class="num">${tf.avg_trade_pnl != null ? fmtPct(tf.avg_trade_pnl) : '\u2014'}</td>
        <td class="num">${tf.profit_factor != null ? fmt(tf.profit_factor, 2) : '\u2014'}</td>
        <td class="num">${tf.sharpe_per_trade != null ? fmt(tf.sharpe_per_trade, 4) : '\u2014'}</td>
        <td class="num">${tf.outlier_count || 0}</td>
      </tr>`;
    }
  }

  const breakdownHTML = `
    <h2 style="margin-bottom:4px">Performance Breakdown</h2>
    <p style="color:var(--text-dim);font-size:12px;margin:0 0 10px">Why overall stats look bad: unproven sandbox systems drag down the average. Click any tier row to expand and see individual systems.</p>

    <div style="margin:0 0 16px;padding:12px 16px;background:linear-gradient(135deg,rgba(139,92,246,0.06),rgba(59,130,246,0.04));border:1px solid rgba(139,92,246,0.2);border-radius:8px;">
      <h3 style="font-size:14px;color:#a78bfa;margin:0 0 8px">Timeframe Performance <span style="font-size:11px;color:var(--text-dim);font-weight:400">-- institutional-grade capped stats</span></h3>
      <table class="data-table" style="margin:0"><thead><tr>
        <th>Period</th>
        <th class="num col-tip" data-tip="Number of resolved (non-zero PnL) trades in this period.">Trades</th>
        <th class="num col-tip" data-tip="Raw total PnL without any capping. Can be distorted by outliers.">Raw PnL</th>
        <th class="num col-tip" data-tip="Total PnL with each trade capped at +/-10%. Hedge fund standard to prevent single outlier trades from inflating stats.">Capped PnL</th>
        <th class="num col-tip" data-tip="Median trade PnL. The middle trade. Not affected by outliers at all. Most honest single metric.">Median</th>
        <th class="num col-tip" data-tip="Average PnL per trade.">Avg Trade</th>
        <th class="num col-tip" data-tip="Profit Factor = gross wins / gross losses.">PF</th>
        <th class="num col-tip" data-tip="Per-trade Sharpe ratio on capped returns.">Sharpe</th>
        <th class="num col-tip" data-tip="Number of trades with |PnL| > 10% that were capped.">Outliers</th>
      </tr></thead><tbody>${tfRows}</tbody></table>
    </div>

    <table class="data-table"><thead><tr>
      <th>Category</th><th class="num">Systems</th><th class="num col-tip" data-tip="Active = currently open positions (trades not yet closed). These are live, in-progress trades.">Active</th><th class="num col-tip" data-tip="Closed = completed trades with a final P&L result. Only closed trades count for win rate and performance.">Closed</th><th class="num">Wins</th><th class="num">Losses</th>
      <th class="num">Win Rate</th><th class="num">Total PnL</th><th class="num col-tip" data-tip="Profit Factor = gross wins / gross losses. Above 1.0 = profitable. Above 1.5 = strong.">PF</th>
    </tr></thead><tbody>${breakdownRows}</tbody></table>
    <div style="margin:10px 0 20px;padding:8px 14px;background:rgba(34,197,94,0.08);border:1px solid rgba(34,197,94,0.3);border-radius:8px;font-size:12px;color:var(--text-dim)">
      <strong style="color:var(--green)">Key insight:</strong> Trading only systems with WR \u2265 50% yields <strong style="color:var(--green)">${fmt(wrGoodAgg.wr)}% WR</strong> and <strong style="color:${wrGoodAgg.totalPnl>=0?'var(--green)':'var(--red)'}">${fmtPct(wrGoodAgg.totalPnl)} total PnL</strong> vs ${fmtPct(wrBadAgg.totalPnl)} for WR < 50% systems. The Score column already weights this.
    </div>
    </div>`;

  // ?? Systems with Active Picks AND Positive History ??
  const activePositiveSys = allSys.filter(s => (s.active_picks||0) > 0 && (s.total_pnl_pct||0) > 0 && (s.closed_picks||0) >= 3);
  activePositiveSys.sort((a,b) => (b.total_pnl_pct||0) - (a.total_pnl_pct||0));
  let activePositiveHTML = '';
  if (activePositiveSys.length > 0) {
    const apRows = activePositiveSys.map(s => {
      const sUrl = sysLinks[(s.name||'').toLowerCase()] || sysLinks[s.name||''] || '';
      const nameHtml = sUrl ? '<a href="'+sUrl+'" target="_blank" style="color:var(--cyan);text-decoration:underline dotted">'+s.name.replace(/_/g,' ')+'</a>' : s.name.replace(/_/g,' ');
      const tier = classifySysTier(s);
      const tierBadge = tier === 'PROVEN' ? '<span style="color:#22c55e;font-size:10px;margin-left:3px">\u2605</span>' : tier === 'PROBATION' ? '<span style="color:#f59e0b;font-size:10px;margin-left:3px">\u26a0</span>' : '';
      const wr = s.win_rate != null ? fmt(s.win_rate,1) : 'n/a';
      return `<tr>
        <td>${nameHtml}${tierBadge}</td>
        <td class="num" style="color:var(--cyan);font-weight:600">${s.active_picks}</td>
        <td class="num">${s.closed_picks||0}</td>
        <td class="num" style="color:${s.win_rate>=50?'var(--green)':'var(--red)'}; font-weight:600">${wr}%</td>
        <td class="num pnl-pos" style="font-weight:600">${fmtPct(s.total_pnl_pct)}</td>
      </tr>`;
    }).join('');
    activePositiveHTML = `
    <div style="margin:0 0 20px;padding:12px 16px;background:rgba(34,197,94,0.06);border:1px solid rgba(34,197,94,0.25);border-radius:8px;">
      <div style="cursor:pointer;display:flex;align-items:center;gap:6px;margin-bottom:6px" onclick="var t=this.parentElement.querySelector('.ov-collapsible');t.style.display=t.style.display==='none'?'block':'none';this.querySelector('.ov-arrow').textContent=t.style.display==='none'?'\u25B6':'\u25BC'">
        <span class="ov-arrow" style="font-size:10px;color:var(--text-dim)">\u25BC</span>
        <h3 style="font-size:14px;color:var(--green);margin:0">\u2705 Systems with Active Picks AND Positive History <span style="font-size:11px;color:var(--text-dim);font-weight:400">(${activePositiveSys.length} systems)</span></h3>
      </div>
      <div class="ov-collapsible">
      <p style="font-size:11px;color:var(--text-dim);margin:0 0 8px;">These systems have open positions right now AND a positive historical track record (min 3 closed trades).</p>
      <table class="data-table" style="margin:0"><thead><tr>
        <th>System</th><th class="num">Active Picks</th><th class="num">Closed</th><th class="num">Win Rate</th><th class="num">Total PnL</th>
      </tr></thead><tbody>${apRows}</tbody></table>
      </div>
    </div>`;
  }

  let researchOverviewHTML = '';
  const researchReports = getResearchReports();
  if (researchReports.length > 0) {
    const report = researchReports[0];
    const metrics = report.metrics || {};
    const claim = report.claim || {};
    const contradictionCount = metrics.contradiction_count || 0;
    const realMatchText = metrics.matched_real_trades != null && metrics.trade_count != null
      ? metrics.matched_real_trades + '/' + metrics.trade_count
      : 'n/a';
    researchOverviewHTML = `
    <div style="margin:0 0 20px;padding:14px 16px;background:linear-gradient(135deg,rgba(88,28,135,0.14),rgba(30,41,59,0.18));border:1px solid rgba(192,132,252,0.25);border-radius:10px;">
      <div style="display:flex;justify-content:space-between;gap:14px;align-items:flex-start;flex-wrap:wrap;">
        <div style="min-width:260px;flex:1 1 420px;">
          <div style="font-size:11px;color:#c4b5fd;text-transform:uppercase;letter-spacing:1px;margin-bottom:4px">Latest Research Dossier</div>
          <h3 style="margin:0 0 6px;color:#f5f3ff;font-size:18px">${ovEsc(report.title || 'Research Dossier')}</h3>
          <div style="font-size:12px;color:#cbd5e1;margin-bottom:8px">${ovEsc((report.verdict || {}).summary || '')}</div>
          <div style="font-size:11px;color:#94a3b8">Source folder: ${ovEsc(report.folder_name || '')}</div>
        </div>
        <div style="display:flex;flex-direction:column;align-items:flex-end;gap:8px;min-width:220px;">
          <div style="display:inline-flex;align-items:center;gap:8px;background:rgba(239,68,68,0.14);border:1px solid rgba(239,68,68,0.35);border-radius:999px;padding:6px 12px;font-size:11px;color:#fca5a5;text-transform:uppercase;letter-spacing:0.8px;font-weight:700">${ovEsc((report.verdict || {}).label || 'Reviewed')}</div>
          <button onclick="document.querySelectorAll('.tab-btn').forEach(b=>b.classList.remove('active'));document.querySelectorAll('.tab-content').forEach(c=>c.classList.remove('active'));document.querySelector('.tab-btn[data-tab=&quot;research&quot;]').classList.add('active');document.getElementById('tab-research').classList.add('active');" style="background:linear-gradient(135deg,#8b5cf6,#3b82f6);color:#fff;border:none;border-radius:6px;padding:8px 14px;font-weight:700;font-size:12px;cursor:pointer">Open BTC Audit</button>
        </div>
      </div>
      <div class="summary-row" style="margin:14px 0 0">
        <div class="stat-card"><div class="label">Claimed WR</div><div class="value">${claim.win_rate_pct != null ? fmt(claim.win_rate_pct, 2) + '%' : 'n/a'}</div><div class="sub-detail">${claim.trade_count || metrics.trade_count || 0} reported trades</div></div>
        <div class="stat-card"><div class="label">Real Match</div><div class="value">${realMatchText}</div><div class="sub-detail">trades matched real BTC data</div></div>
        <div class="stat-card"><div class="label">Best Backtest</div><div class="value">${metrics.best_backtest_win_rate_pct != null ? fmt(metrics.best_backtest_win_rate_pct, 2) + '%' : 'n/a'}</div><div class="sub-detail">strongest observed rerun</div></div>
        <div class="stat-card"><div class="label">Practical WR</div><div class="value">${ovEsc(metrics.realistic_win_rate_range || 'n/a')}</div><div class="sub-detail">replacement strategy target</div></div>
        <div class="stat-card"><div class="label">Automation</div><div class="value">${metrics.automation_confidence_pct != null ? fmt(metrics.automation_confidence_pct, 0) + '%' : 'n/a'}</div><div class="sub-detail">bot-trading confidence</div></div>
        <div class="stat-card"><div class="label">Conflicts</div><div class="value">${contradictionCount}</div><div class="sub-detail">intermediate files contradict final report</div></div>
      </div>
    </div>`;
  }

  el('tab-overview').innerHTML = researchOverviewHTML + breakdownHTML + activePositiveHTML + `
    <div style="cursor:pointer;display:flex;align-items:center;gap:8px;margin-bottom:8px" onclick="var t=document.getElementById('ov-ac-body');t.style.display=t.style.display==='none'?'block':'none';this.querySelector('.ov-arrow').textContent=t.style.display==='none'?'\u25B6':'\u25BC'">
      <span class="ov-arrow" style="font-size:12px;color:var(--text-dim)">\u25BC</span>
      <h2 style="margin:0">Asset Class Breakdown</h2>
    </div>
    <div id="ov-ac-body">
    <table class="data-table"><thead><tr>
      <th>Asset Class</th><th class="num">Active</th><th class="num">Closed</th><th class="num">Wins</th><th class="num">Losses</th>
      <th class="num col-tip" data-tip="Win Rate = Percentage of trades that were profitable.">Win Rate</th>
      <th class="num col-tip" data-tip="Total cumulative PnL across all closed trades.">PnL</th>
      <th class="num col-tip" data-tip="Profit Factor = gross wins / gross losses. >1.0 = profitable system. The KEY metric explaining why 44% WR = negative PnL.">PF</th>
      <th class="num col-tip" data-tip="Average PnL of winning trades.">Avg Win</th>
      <th class="num col-tip" data-tip="Average PnL of losing trades.">Avg Loss</th>
      <th class="num col-tip" data-tip="Expectancy = expected PnL per trade = (WR\u00d7AvgWin) \u2212 (LR\u00d7AvgLoss). Positive = profitable over time.">Expect.</th>
    </tr></thead><tbody>${acRows}</tbody></table>
    </div>

    <div style="cursor:pointer;display:flex;align-items:center;gap:8px;margin:20px 0 8px" onclick="var t=document.getElementById('ov-leaderboard-body');t.style.display=t.style.display==='none'?'block':'none';this.querySelector('.ov-arrow').textContent=t.style.display==='none'?'\u25B6':'\u25BC'">
      <span class="ov-arrow" style="font-size:12px;color:var(--text-dim)">\u25BC</span>
      <h2 style="margin:0">System Leaderboard <span style="font-size:12px;color:var(--text-dim);font-weight:400">-- Composite Ranking (min 5 closed trades)</span></h2>
    </div>
    <div id="ov-leaderboard-body">
    <p style="color:var(--text-dim);font-size:12px;margin:0 0 10px">Ranked by composite score. Click any system name to see its strategy breakdown with LONG/SHORT direction stats and top symbols. <strong>Q1</strong> = top quartile.</p>
    <table class="data-table" id="overview-sys-table"><thead><tr>
      <th class="num" style="cursor:pointer;width:40px" data-osort="_rank">Rank</th>
      <th style="cursor:pointer" data-osort="name">System</th><th class="num" style="cursor:pointer" data-osort="active_picks">Active</th><th class="num" style="cursor:pointer" data-osort="closed_picks">Closed</th>
      <th class="num" style="cursor:pointer" data-osort="win_rate">Win Rate</th><th class="num col-tip" style="cursor:pointer" data-osort="total_pnl_pct" data-tip="Total PnL (hover each cell for raw/capped/median breakdown).">Total PnL</th>
      <th class="num col-tip" style="cursor:pointer" data-tip="Median trade PnL. Not affected by outliers. Most honest metric per system.">Median</th>
      <th class="num col-tip" style="cursor:pointer" data-tip="Concentration: % of system PnL from top symbol. Red (>50%) = high risk. Yellow (>25%) = moderate. Green = diversified.">Conc.</th>
      <th class="num col-tip" style="cursor:pointer" data-osort="profit_factor" data-tip="Profit Factor = gross wins / gross losses. >1 = profitable.">PF</th>
      <th class="num col-tip" style="cursor:pointer" data-osort="expectancy" data-tip="Expectancy = expected PnL per trade. Positive = profitable system over time.">Expect.</th>
      <th class="col-tip" style="cursor:pointer" data-osort="last_signal_at" data-tip="When this system last generated a pick.">Last Pick</th>
      <th style="cursor:pointer" data-osort="status">Status</th>
    </tr></thead><tbody>${sysRows}</tbody></table>
    </div>
  `;

  // ?? Open Forward-Trade Stats: Live P/L by System ??
  const activeSystems = (D.systems || []).filter(s => (s.active_picks || 0) > 0 && !isBlockedSystem(s.name));
  if (activeSystems.length > 0) {
    const allActive = D.picks?.active || [];
    const openStatsRows = activeSystems.map(s => {
      const sysPicks = allActive.filter(p => p.source_system === s.name);
      const withPnl = sysPicks.filter(p => p.pnl_pct != null && p.pnl_pct !== 0 && Math.abs(p.pnl_pct) <= 500);
      const avgPnl = withPnl.length > 0 ? withPnl.reduce((a, p) => a + p.pnl_pct, 0) / withPnl.length : 0;
      const winners = withPnl.filter(p => p.pnl_pct > 0).length;
      const losers = withPnl.filter(p => p.pnl_pct <= 0).length;
      const totalUnrealizedPnl = withPnl.reduce((a, p) => a + p.pnl_pct, 0);
      const bestPick = withPnl.length > 0 ? withPnl.reduce((best, p) => p.pnl_pct > best.pnl_pct ? p : best) : null;
      const worstPick = withPnl.length > 0 ? withPnl.reduce((worst, p) => p.pnl_pct < worst.pnl_pct ? p : worst) : null;
      const lastPick = sysPicks.filter(p => p.timestamp).sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp))[0] || null;
      return {
        name: s.name, total: sysPicks.length, withPnl: withPnl.length,
        avgPnl, winners, losers, totalUnrealizedPnl,
        bestPick, worstPick, lastPick, wr: s.win_rate
      };
    }).filter(s => s.withPnl > 0).sort((a, b) => b.avgPnl - a.avgPnl);

    if (openStatsRows.length > 0) {
      const osRows = openStatsRows.map(s => {
        const wlRatio = s.losers > 0 ? (s.winners / s.losers).toFixed(1) : s.winners > 0 ? '\u221e' : '0';
        return `<tr>
          <td>${sysLink(s.name)}</td>
          <td class="num">${s.total}</td>
          <td class="num" style="color:var(--green)">${s.winners}</td>
          <td class="num" style="color:var(--red)">${s.losers}</td>
          <td class="num" style="color:${s.avgPnl >= 0 ? 'var(--green)' : 'var(--red)'}; font-weight:600">${s.avgPnl >= 0 ? '+' : ''}${fmt(s.avgPnl, 2)}%</td>
          <td class="num" style="color:${s.totalUnrealizedPnl >= 0 ? 'var(--green)' : 'var(--red)'}">${s.totalUnrealizedPnl >= 0 ? '+' : ''}${fmt(s.totalUnrealizedPnl, 1)}%</td>
          <td class="num">${wlRatio}</td>
          <td style="font-size:11px">${s.bestPick ? '<span style="color:var(--green)">'+s.bestPick.symbol+' +'+fmt(s.bestPick.pnl_pct,2)+'%</span><br><span style="color:var(--text-dim);font-size:10px">'+(s.bestPick.timestamp ? toEST(s.bestPick.timestamp) : '')+'</span>' : '\u2014'}</td>
          <td style="font-size:11px">${s.worstPick ? '<span style="color:var(--red)">'+s.worstPick.symbol+' '+fmt(s.worstPick.pnl_pct,2)+'%</span><br><span style="color:var(--text-dim);font-size:10px">'+(s.worstPick.timestamp ? toEST(s.worstPick.timestamp) : '')+'</span>' : '\u2014'}</td>
          <td style="font-size:11px">${s.lastPick ? '<span style="color:var(--cyan)">'+s.lastPick.symbol+'</span>'+(s.lastPick.pnl_pct != null ? ' <span style="color:'+(s.lastPick.pnl_pct >= 0 ? 'var(--green)' : 'var(--red)') +'">'+(s.lastPick.pnl_pct >= 0 ? '+' : '')+fmt(s.lastPick.pnl_pct,2)+'%</span>' : '')+'<br><span style="color:var(--text-dim);font-size:10px">'+(s.lastPick.timestamp ? toEST(s.lastPick.timestamp) : '')+'</span>' : '\u2014'}</td>
        </tr>`;
      }).join('');

      const totalWinners = openStatsRows.reduce((a, s) => a + s.winners, 0);
      const totalLosers = openStatsRows.reduce((a, s) => a + s.losers, 0);
      const totalAll = openStatsRows.reduce((a, s) => a + s.withPnl, 0);
      const overallAvgPnl = totalAll > 0 ? openStatsRows.reduce((a, s) => a + s.totalUnrealizedPnl, 0) / totalAll : 0;

      el('tab-overview').innerHTML += `
        <h2 style="margin:20px 0 4px">Open Forward-Trades: Live P/L by System</h2>
        <p style="color:var(--text-dim);font-size:12px;margin:0 0 4px">Real-time unrealized P/L for all currently open positions, grouped by source system. Shows which systems are winning RIGHT NOW.</p>
        <div style="display:flex;gap:12px;margin-bottom:10px;flex-wrap:wrap">
          <span style="font-size:12px;padding:4px 10px;background:rgba(34,197,94,0.1);border-radius:4px;color:var(--green)">\u2191 ${totalWinners} winners</span>
          <span style="font-size:12px;padding:4px 10px;background:rgba(244,67,54,0.1);border-radius:4px;color:var(--red)">\u2193 ${totalLosers} losers</span>
          <span style="font-size:12px;padding:4px 10px;background:var(--card);border-radius:4px;color:${overallAvgPnl>=0?'var(--green)':'var(--red)'}">Avg: ${overallAvgPnl>=0?'+':''}${fmt(overallAvgPnl,2)}% per trade</span>
        </div>
        <table class="data-table"><thead><tr>
          <th>System</th><th class="num">Open</th><th class="num" style="color:var(--green)">Winners</th><th class="num" style="color:var(--red)">Losers</th>
          <th class="num col-tip" data-tip="Average unrealized P/L across all open picks for this system.">Avg P/L</th>
          <th class="num col-tip" data-tip="Total unrealized P/L (sum of all open picks).">Total P/L</th>
          <th class="num col-tip" data-tip="Winners/Losers ratio. Higher = more winning picks right now.">W/L</th>
          <th>Best Pick</th><th>Worst Pick</th><th>Last Pick</th>
        </tr></thead><tbody>${osRows}</tbody></table>`;
    }
  }

  // ── 2-Hour Timeframe Stats: Opened vs Closed by Asset Class ──
  (function render2hTimeframeStats() {
    const allActive = D.picks?.active || [];
    const allClosed = D.picks?.recent_closed || [];
    if (!allActive.length && !allClosed.length) return;

    function parseTS(ts) {
      if (!ts) return null;
      try {
        var s = String(ts).trim();
        if (s.endsWith('Z')) s = s.slice(0, -1) + '+00:00';
        return new Date(s);
      } catch(e) { return null; }
    }

    var refNow = new Date();
    var allTimestamps = allActive.map(function(p){ return parseTS(p.timestamp); })
      .concat(allClosed.map(function(p){ return parseTS(p.closed_at); }))
      .filter(function(t){ return t && !isNaN(t.getTime()); });
    if (allTimestamps.length) {
      var maxT = allTimestamps.reduce(function(a,b){ return a > b ? a : b; });
      if (maxT > refNow) refNow = maxT;
    }

    var NUM_BUCKETS = 12;
    var BUCKET_MS = 2 * 60 * 60 * 1000;
    var buckets = [];
    for (var bi = 0; bi < NUM_BUCKETS; bi++) {
      var bEnd = new Date(refNow.getTime() - bi * BUCKET_MS);
      var bStart = new Date(bEnd.getTime() - BUCKET_MS);
      buckets.push({ start: bStart, end: bEnd, opened: {}, closed: {}, openTotal: 0, closeTotal: 0, openWins: 0, closedPnlSum: 0 });
    }

    var _TF_EXCLUDED_AC = new Set(['SPORTS']);
    allActive.forEach(function(p) {
      var t = parseTS(p.timestamp);
      if (!t || isNaN(t.getTime())) return;
      var ac = p.asset_class || 'OTHER';
      if (_TF_EXCLUDED_AC.has(String(ac).toUpperCase())) return;
      for (var i = 0; i < buckets.length; i++) {
        if (t >= buckets[i].start && t < buckets[i].end) {
          buckets[i].opened[ac] = (buckets[i].opened[ac] || 0) + 1;
          buckets[i].openTotal++;
          break;
        }
      }
    });

    allClosed.forEach(function(p) {
      var t = parseTS(p.closed_at);
      if (!t || isNaN(t.getTime())) return;
      var ac = p.asset_class || 'OTHER';
      if (_TF_EXCLUDED_AC.has(String(ac).toUpperCase())) return;
      for (var i = 0; i < buckets.length; i++) {
        if (t >= buckets[i].start && t < buckets[i].end) {
          buckets[i].closed[ac] = (buckets[i].closed[ac] || 0) + 1;
          buckets[i].closeTotal++;
          if (p.pnl_pct != null) {
            if (p.pnl_pct > 0) buckets[i].openWins++;
            buckets[i].closedPnlSum += p.pnl_pct;
          }
          break;
        }
      }
    });

    var allAC = {};
    buckets.forEach(function(b) {
      Object.keys(b.opened).forEach(function(k){ allAC[k] = true; });
      Object.keys(b.closed).forEach(function(k){ allAC[k] = true; });
    });
    var acList = Object.keys(allAC).sort();
    var acColors = {CRYPTO:'#f7931a',EQUITY:'#60a5fa',FOREX:'#a78bfa',COMMODITY:'#22c55e',BOND:'#6b7280',ETF:'#06b6d4',FUTURES:'#ec4899',OTHER:'#9ca3af'};

    function fmtBucketTime(d) {
      try {
        var s = d.toLocaleString('en-US', {
          timeZone: 'America/New_York',
          month: '2-digit', day: '2-digit',
          hour: '2-digit', minute: '2-digit', hour12: false,
        });
        return s.replace(/,\s*/, ' ').replace(/\//g, '-');
      } catch (e) {
        var h = d.getUTCHours(); var m = d.getUTCMinutes();
        var mo = d.getUTCMonth()+1; var dd = d.getUTCDate();
        return (mo<10?'0':'')+mo+'-'+(dd<10?'0':'')+dd+' '+(h<10?'0':'')+h+':'+(m<10?'0':'')+m;
      }
    }

    var maxBarVal = 1;
    buckets.forEach(function(b) {
      if (b.openTotal > maxBarVal) maxBarVal = b.openTotal;
      if (b.closeTotal > maxBarVal) maxBarVal = b.closeTotal;
    });

    var tRows = '';
    buckets.forEach(function(b, idx) {
      var label = fmtBucketTime(b.start) + ' \u2192 ' + fmtBucketTime(b.end) + ' EST';
      var openParts = acList.map(function(ac) {
        var n = b.opened[ac] || 0;
        return n > 0 ? '<span style="background:'+((acColors[ac]||'#666'))+'33;color:'+(acColors[ac]||'#ccc')+';padding:1px 5px;border-radius:3px;font-size:11px;margin:1px">'+ac+':'+n+'</span>' : '';
      }).filter(Boolean).join(' ');
      var closeParts = acList.map(function(ac) {
        var n = b.closed[ac] || 0;
        return n > 0 ? '<span style="background:'+((acColors[ac]||'#666'))+'33;color:'+(acColors[ac]||'#ccc')+';padding:1px 5px;border-radius:3px;font-size:11px;margin:1px">'+ac+':'+n+'</span>' : '';
      }).filter(Boolean).join(' ');
      var closedWR = b.closeTotal > 0 && b.openWins != null ? (b.openWins / b.closeTotal * 100).toFixed(0) + '%' : '\u2014';
      var closedAvgPnl = b.closeTotal > 0 ? (b.closedPnlSum / b.closeTotal) : null;
      var pnlStr = closedAvgPnl != null ? (closedAvgPnl >= 0 ? '+' : '') + closedAvgPnl.toFixed(2) + '%' : '\u2014';
      var pnlColor = closedAvgPnl != null ? (closedAvgPnl >= 0 ? 'var(--green)' : 'var(--red)') : 'var(--text-dim)';
      var openBarW = maxBarVal > 0 ? Math.round(b.openTotal / maxBarVal * 100) : 0;
      var closeBarW = maxBarVal > 0 ? Math.round(b.closeTotal / maxBarVal * 100) : 0;
      var recency = idx === 0 ? ' \u2728' : '';
      tRows += '<tr style="border-bottom:1px solid rgba(255,255,255,0.04)' + (idx===0 ? ';background:rgba(34,197,94,0.04)' : '') + '">'
        + '<td style="font-size:11px;white-space:nowrap;color:var(--text-dim)">' + label + recency + '</td>'
        + '<td class="num" style="font-weight:600;color:var(--cyan)">' + b.openTotal + '<div style="background:var(--cyan);height:3px;border-radius:2px;margin-top:2px;width:'+openBarW+'%;opacity:0.5"></div></td>'
        + '<td style="font-size:11px">' + (openParts || '<span style="color:var(--text-dim)">\u2014</span>') + '</td>'
        + '<td class="num" style="font-weight:600;color:var(--yellow)">' + b.closeTotal + '<div style="background:var(--yellow);height:3px;border-radius:2px;margin-top:2px;width:'+closeBarW+'%;opacity:0.5"></div></td>'
        + '<td style="font-size:11px">' + (closeParts || '<span style="color:var(--text-dim)">\u2014</span>') + '</td>'
        + '<td class="num" style="color:' + pnlColor + ';font-weight:600">' + pnlStr + '</td>'
        + '<td class="num" style="color:var(--text-dim)">' + closedWR + '</td>'
        + '</tr>';
    });

    var totalOpened = buckets.reduce(function(a,b){ return a + b.openTotal; }, 0);
    var totalClosed = buckets.reduce(function(a,b){ return a + b.closeTotal; }, 0);
    var totalClosedWins = buckets.reduce(function(a,b){ return a + b.openWins; }, 0);
    var totalClosedPnl = buckets.reduce(function(a,b){ return a + b.closedPnlSum; }, 0);
    var overallWR = totalClosed > 0 ? (totalClosedWins / totalClosed * 100).toFixed(1) + '%' : '\u2014';
    var overallAvgPnl = totalClosed > 0 ? totalClosedPnl / totalClosed : 0;

    var summaryAC = {};
    buckets.forEach(function(b) {
      acList.forEach(function(ac) {
        if (!summaryAC[ac]) summaryAC[ac] = { opened: 0, closed: 0 };
        summaryAC[ac].opened += (b.opened[ac] || 0);
        summaryAC[ac].closed += (b.closed[ac] || 0);
      });
    });
    var acSummaryRows = acList.map(function(ac) {
      var s = summaryAC[ac];
      if (s.opened === 0 && s.closed === 0) return '';
      return '<tr>'
        + '<td>' + acBadge(ac) + '</td>'
        + '<td class="num" style="color:var(--cyan);font-weight:600">' + s.opened + '</td>'
        + '<td class="num" style="color:var(--yellow);font-weight:600">' + s.closed + '</td>'
        + '<td class="num" style="color:var(--text-dim)">' + (s.opened + s.closed) + '</td>'
        + '</tr>';
    }).filter(Boolean).join('');

    el('tab-overview').innerHTML += '\n'
      + '<div style="cursor:pointer;display:flex;align-items:center;gap:8px;margin:24px 0 8px" onclick="var t=document.getElementById(\'ov-2h-body\');t.style.display=t.style.display===\'none\'?\'block\':\'none\';this.querySelector(\'.ov-arrow\').textContent=t.style.display===\'none\'?\'\u25B6\':\'\u25BC\'">'
      + '<span class="ov-arrow" style="font-size:12px;color:var(--text-dim)">\u25BC</span>'
      + '<h2 style="margin:0">\u23F1 2-Hour Timeframe Stats <span style="font-size:12px;color:var(--text-dim);font-weight:400">-- Opened vs Closed by Asset Class (last 24h)</span></h2>'
      + '</div>'
      + '<div id="ov-2h-body">'
      + '<p style="color:var(--text-dim);font-size:12px;margin:0 0 8px">Pick activity in 2-hour windows. Shows how many picks were <span style="color:var(--cyan)">opened</span> vs <span style="color:var(--yellow)">closed</span> in each interval, broken down by asset class. Closed-pick WR and avg PnL per window help identify hot/cold trading periods.</p>'
      + '<div style="display:flex;gap:12px;margin-bottom:12px;flex-wrap:wrap">'
      + '<span style="font-size:12px;padding:4px 10px;background:rgba(6,182,212,0.1);border-radius:4px;color:var(--cyan)">\u2197 ' + totalOpened + ' opened</span>'
      + '<span style="font-size:12px;padding:4px 10px;background:rgba(245,158,11,0.1);border-radius:4px;color:var(--yellow)">\u2198 ' + totalClosed + ' closed</span>'
      + '<span style="font-size:12px;padding:4px 10px;background:var(--card);border-radius:4px;color:var(--text-dim)">WR: ' + overallWR + '</span>'
      + '<span style="font-size:12px;padding:4px 10px;background:var(--card);border-radius:4px;color:' + (overallAvgPnl >= 0 ? 'var(--green)' : 'var(--red)') + '">Avg PnL: ' + (overallAvgPnl >= 0 ? '+' : '') + overallAvgPnl.toFixed(2) + '%</span>'
      + '</div>'
      + '<div style="display:flex;gap:20px;flex-wrap:wrap;margin-bottom:16px">'
      + '<div style="flex:1;min-width:300px">'
      + '<h3 style="margin:0 0 6px;font-size:13px;color:var(--text-bright)">Timeline</h3>'
      + '<table class="data-table" style="font-size:12px"><thead><tr>'
      + '<th style="min-width:160px">Window (UTC)</th>'
      + '<th class="num" style="color:var(--cyan)">Opened</th><th>By Asset</th>'
      + '<th class="num" style="color:var(--yellow)">Closed</th><th>By Asset</th>'
      + '<th class="num">Avg PnL</th><th class="num">WR</th>'
      + '</tr></thead><tbody>' + tRows + '</tbody></table>'
      + '</div>'
      + '<div style="min-width:200px">'
      + '<h3 style="margin:0 0 6px;font-size:13px;color:var(--text-bright)">24h Asset Summary</h3>'
      + '<table class="data-table" style="font-size:12px"><thead><tr>'
      + '<th>Asset</th><th class="num" style="color:var(--cyan)">Opened</th><th class="num" style="color:var(--yellow)">Closed</th><th class="num">Total</th>'
      + '</tr></thead><tbody>' + acSummaryRows + '</tbody></table>'
      + '</div>'
      + '</div>'
      + '</div>';
  })();

  // Wire drill-down links
  document.querySelectorAll('.drill-link').forEach(a => {
    a.addEventListener('click', (e) => {
      e.preventDefault();
      const key = a.dataset.filterKey;
      const val = a.dataset.filterVal;
      const tab = a.dataset.tab;
      applyDrillFilter(key, val, tab);
    });
  });

  // Sortable Top Systems table
  let oSortKey = 'win_rate';
  let oSortDir = -1;
  function rebuildSysTable() {
    const sorted = [...topSys].sort((a, b) => {
      let av = a[oSortKey] ?? '', bv = b[oSortKey] ?? '';
      if (oSortKey === 'name') return String(av).localeCompare(String(bv)) * oSortDir;
      if (oSortKey === 'status') return String(av).localeCompare(String(bv)) * oSortDir;
      if (oSortKey === 'last_signal_at') return String(av||'').localeCompare(String(bv||'')) * oSortDir;
      return ((parseFloat(av)||0) - (parseFloat(bv)||0)) * oSortDir;
    });
    const scm = D.system_clean_metrics || {};
    const rows = sorted.map(s => {
      const drill = drillCountsBySystem[s.name] || { active: 0, closed: 0 };
      const sc = scm[s.name] || {};
      const medPnl = sc.median_trade_pnl;
      const capPnl = sc.total_pnl_capped;
      const topSPct = sc.top_symbol_pnl_pct || 0;
      const topSName = sc.top_symbol || '';
      const pnlTip = `Raw: ${fmtPct(s.total_pnl_pct)} | Capped +/-10%: ${capPnl != null ? fmtPct(capPnl) : 'N/A'} | Median: ${medPnl != null ? fmtPct(medPnl) : 'N/A'}`;
      const wrDisplay = getSystemWinRateDisplay(s);
      return `<tr>
    <td>${sysLink(s.name)}</td>
    <td class="num">${drillLink(drill.active, 'f-system', s.name, 'active')}</td>
    <td class="num">${drillLink(drill.closed, 'f-system', s.name, 'closed')}</td>
    <td class="num" style="color:${wrDisplay.color};font-weight:600" title="${wrDisplay.title}">${wrDisplay.text}</td>
    <td class="num ${pnlClass(s.total_pnl_pct)}" title="${pnlTip}">${fmtPct(s.total_pnl_pct)}</td>
    <td class="num ${pnlClass(medPnl)}" style="font-weight:600">${medPnl != null ? fmtPct(medPnl) : '\u2014'}</td>
    <td class="num" style="color:${topSPct > 50 ? 'var(--red)' : topSPct > 25 ? 'var(--yellow)' : 'var(--green)'};font-size:11px" title="${topSName} = ${fmt(topSPct,0)}% of PnL">${topSPct > 0 ? fmt(topSPct,0) + '%' : '\u2014'}</td>
    <td class="num" style="color:${(s.profit_factor||0)>=1?'var(--green)':'var(--red)'}">${s.profit_factor!=null ? fmt(s.profit_factor,2) : '\u2014'}</td>
    <td class="num" style="color:${(s.expectancy||0)>=0?'var(--green)':'var(--red)'}">${s.expectancy!=null ? (s.expectancy>=0?'+':'')+fmt(s.expectancy,2)+'%' : '\u2014'}</td>
    <td style="white-space:nowrap;font-size:11px;color:var(--text-dim)">${s.last_signal_at ? toEST(s.last_signal_at) : '\u2014'}</td>
    <td>${statusBadge(s.status)}</td>
  </tr>`;}).join('');
    const table = el('overview-sys-table');
    if (table) {
      table.querySelector('tbody').innerHTML = rows;
      // Update header arrows
      table.querySelectorAll('th[data-osort]').forEach(th => {
        const key = th.dataset.osort;
        const baseText = th.textContent.replace(/[\u25B2\u25BC]/g, '').trim();
        if (key === oSortKey) {
          th.textContent = baseText + ' ' + (oSortDir > 0 ? '\u25B2' : '\u25BC');
        } else {
          th.textContent = baseText;
        }
      });
      // Rewire drill links
      table.querySelectorAll('.drill-link').forEach(a => {
        a.addEventListener('click', (e) => {
          e.preventDefault();
          const key2 = a.dataset.filterKey;
          const val2 = a.dataset.filterVal;
          const tab2 = a.dataset.tab;
          applyDrillFilter(key2, val2, tab2);
        });
      });
    }
  }
  const sysTable = el('overview-sys-table');
  if (sysTable) {
    sysTable.addEventListener('click', function(e) {
      const th = e.target.closest('th[data-osort]');
      if (!th) return;
      const key = th.dataset.osort;
      if (oSortKey === key) { oSortDir *= -1; } else { oSortKey = key; oSortDir = key === 'name' || key === 'status' ? 1 : -1; }
      rebuildSysTable();
    });
  }
}

// Portfolios tab ??
function renderPortfolios() {
  const ports = D.portfolios || [];
  if (!ports.length) { el('tab-portfolios').innerHTML = '<div class="empty-state">No portfolios found.</div>'; return; }
  el('tab-portfolios').innerHTML = '<div class="card-grid">' + ports.map(p => `
    <div class="info-card">
      <h3>${p.name} <span class="badge badge-${p.source === 'paper_trading' ? 'active' : 'bt'}" style="font-size:10px">${p.source.replace(/_/g,' ')}</span></h3>
      <div class="row"><span class="lbl">Equity</span><span class="val">$${Number(p.equity||0).toLocaleString()}</span></div>
      <div class="row"><span class="lbl">PnL</span><span class="val ${pnlClass(p.pnl_pct)}">${fmtPct(p.pnl_pct)}</span></div>
      <div class="row"><span class="lbl">Win Rate</span><span class="val">${fmt(p.win_rate)}%</span></div>
      <div class="row"><span class="lbl">Trades</span><span class="val">${p.total_trades || 0}</span></div>
      <div class="row"><span class="lbl">Positions</span><span class="val">${p.positions || 0}</span></div>
      <div class="row"><span class="lbl">Max DD</span><span class="val pnl-neg">${p.max_drawdown ? fmt(p.max_drawdown) + '%' : '-'}</span></div>
    </div>
  `).join('') + '</div>';
}

// ?? Claude's AI Portfolios (4-AI Consensus Firewall) ??
function renderClaudePortfolios() {
  const container = document.getElementById('tab-portfolios');
  if (!container) return;
  // Fetch Claude's portfolio data
  fetch('data/claudes_test_dashboard.json?t=' + Date.now())
    .then(r => r.ok ? r.json() : null)
    .catch(() => null)
    .then(data => {
      if (!data || !data.portfolios) {
        container.insertAdjacentHTML('beforeend', '<div class="empty-state" style="margin-top:30px">Claude\'s AI Portfolios: data not available</div>');
        return;
      }
      const regime = data.regime || 'UNKNOWN';
      const genAt = data.generated_at ? new Date(data.generated_at).toLocaleString() : '';
      const ranking = data.ranking || [];
      const ports = data.portfolios || [];
      // Summary stats
      const totalEquity = ports.reduce((s,p) => s + (p.equity||0), 0);
      const totalInitial = ports.reduce((s,p) => s + (p.initial_capital||0), 0);
      const totalPnl = totalEquity - totalInitial;
      const totalPnlPct = totalInitial > 0 ? (totalPnl / totalInitial * 100) : 0;
      const totalTrades = ports.reduce((s,p) => s + (p.stats?.total_trades||0), 0);
      const avgWR = ports.filter(p=>p.stats?.total_trades>0).reduce((s,p,_,a) => s + (p.stats.win_rate||0)/a.length, 0);
      let html = `
        <div style="margin-top:40px;padding-top:20px;border-top:2px solid rgba(139,92,246,0.3)">
          <h2 style="color:var(--cyan);margin-bottom:5px">Claude's AI Portfolios <span style="font-size:12px;color:#888">(4-AI Consensus Firewall)</span></h2>
          <p style="color:#888;font-size:12px;margin-bottom:15px">15 simulated portfolios with 2-stage scoring, trailing stops, concentration limits. Regime: <b style="color:${{BULLISH:'var(--green)',LEANING_BULL:'#86efac',WEAKENING_BULL:'#eab308',BEARISH:'var(--red)',LEANING_BEAR:'#fca5a5',WEAKENING_BEAR:'#f97316',CHOPPY:'#f59e0b'}[regime]||'#f59e0b'}">${regime}</b> | Updated: ${genAt}</p>
          <div class="stat-row" style="display:flex;gap:15px;flex-wrap:wrap;margin-bottom:20px">
            <div class="stat-card" style="background:rgba(255,255,255,0.03);padding:12px 18px;border-radius:8px;border:1px solid rgba(255,255,255,0.08)">
              <div style="color:#888;font-size:11px">Total Equity</div>
              <div style="font-size:18px;font-weight:700">$${totalEquity.toLocaleString(undefined,{maximumFractionDigits:0})}</div>
            </div>
            <div class="stat-card" style="background:rgba(255,255,255,0.03);padding:12px 18px;border-radius:8px;border:1px solid rgba(255,255,255,0.08)">
              <div style="color:#888;font-size:11px">Total PnL</div>
              <div style="font-size:18px;font-weight:700;color:${totalPnl>=0?'var(--green)':'var(--red)'}">${totalPnl>=0?'+':''}$${totalPnl.toLocaleString(undefined,{maximumFractionDigits:0})} (${totalPnlPct>=0?'+':''}${totalPnlPct.toFixed(2)}%)</div>
            </div>
            <div class="stat-card" style="background:rgba(255,255,255,0.03);padding:12px 18px;border-radius:8px;border:1px solid rgba(255,255,255,0.08)">
              <div style="color:#888;font-size:11px">Total Trades</div>
              <div style="font-size:18px;font-weight:700">${totalTrades}</div>
            </div>
            <div class="stat-card" style="background:rgba(255,255,255,0.03);padding:12px 18px;border-radius:8px;border:1px solid rgba(255,255,255,0.08)">
              <div style="color:#888;font-size:11px">Avg WR (closed)</div>
              <div style="font-size:18px;font-weight:700;color:${avgWR>=50?'var(--green)':'var(--red)'}">${avgWR.toFixed(1)}%</div>
            </div>
          </div>`;
      // Ranking table
      if (ranking.length) {
        html += `<table style="width:100%;border-collapse:collapse;margin-bottom:15px"><thead><tr style="border-bottom:1px solid rgba(255,255,255,0.1)">
          <th style="text-align:left;padding:6px 8px;font-size:11px;color:#888">#</th>
          <th style="text-align:left;padding:6px 8px;font-size:11px;color:#888">Portfolio</th>
          <th style="text-align:right;padding:6px 8px;font-size:11px;color:#888">PnL %</th>
          <th style="text-align:right;padding:6px 8px;font-size:11px;color:#888">WR</th>
          <th style="text-align:right;padding:6px 8px;font-size:11px;color:#888">Trades</th>
          <th style="text-align:right;padding:6px 8px;font-size:11px;color:#888">Max DD</th>
          <th style="text-align:right;padding:6px 8px;font-size:11px;color:#888">Sharpe</th>
          <th style="text-align:center;padding:6px 8px;font-size:11px;color:#888">Status</th>
        </tr></thead><tbody>`;
        ranking.forEach((r,i) => {
          const pnlColor = r.pnl_pct > 0 ? 'var(--green)' : r.pnl_pct < 0 ? 'var(--red)' : '#888';
          const statusBg = r.status === 'PASSED' ? 'rgba(34,197,94,0.2)' : r.status === 'BLOWN' ? 'rgba(239,68,68,0.2)' : 'rgba(255,255,255,0.05)';
          html += `<tr style="border-bottom:1px solid rgba(255,255,255,0.04)">
            <td style="padding:6px 8px;font-size:12px;color:#888">${i+1}</td>
            <td style="padding:6px 8px;font-size:12px"><b>${r.name}</b></td>
            <td style="padding:6px 8px;font-size:12px;text-align:right;color:${pnlColor};font-weight:600">${r.pnl_pct>=0?'+':''}${r.pnl_pct.toFixed(2)}%</td>
            <td style="padding:6px 8px;font-size:12px;text-align:right">${r.win_rate.toFixed(1)}%</td>
            <td style="padding:6px 8px;font-size:12px;text-align:right">${r.trades}</td>
            <td style="padding:6px 8px;font-size:12px;text-align:right;color:var(--red)">${r.max_dd>0?'-'+r.max_dd.toFixed(2)+'%':'-'}</td>
            <td style="padding:6px 8px;font-size:12px;text-align:right">${r.sharpe||'-'}</td>
            <td style="padding:6px 8px;font-size:12px;text-align:center"><span style="padding:2px 8px;border-radius:4px;background:${statusBg};font-size:10px">${r.status}</span></td>
          </tr>`;
        });
        html += '</tbody></table>';
      }
      // Expandable portfolio cards
      html += '<div class="card-grid" style="margin-top:15px">';
      ports.forEach(p => {
        const s = p.stats || {};
        const pnlColor = s.pnl_pct > 0 ? 'var(--green)' : s.pnl_pct < 0 ? 'var(--red)' : '#888';
        const statusBadge = p.status === 'PASSED' ? '<span style="color:var(--green);font-weight:700">? PASSED</span>' : p.status === 'BLOWN' ? '<span style="color:var(--red);font-weight:700">? BLOWN</span>' : '<span style="color:#888">ACTIVE</span>';
        const propLabel = p.prop_firm ? ' <span style="color:#f59e0b;font-size:10px">PROP FIRM</span>' : '';
        html += `<div class="info-card" style="border:1px solid rgba(139,92,246,0.15)">
          <h3>${p.name}${propLabel}</h3>
          <div style="font-size:11px;color:#888;margin-bottom:8px">${p.description||''}</div>
          <div class="row"><span class="lbl">Status</span><span class="val">${statusBadge}</span></div>
          <div class="row"><span class="lbl">Equity</span><span class="val">$${Number(p.equity||0).toLocaleString(undefined,{maximumFractionDigits:0})}</span></div>
          <div class="row"><span class="lbl">PnL</span><span class="val" style="color:${pnlColor};font-weight:600">${s.pnl_pct>=0?'+':''}${(s.pnl_pct||0).toFixed(2)}% ($${(s.pnl_usd||0).toFixed(0)})</span></div>
          <div class="row"><span class="lbl">Win Rate</span><span class="val">${s.win_rate||0}%</span></div>
          <div class="row"><span class="lbl">Trades</span><span class="val">${s.total_trades||0} (${s.open_positions||0} open)</span></div>
          <div class="row"><span class="lbl">Profit Factor</span><span class="val" style="color:${(s.profit_factor||0)>=1?'var(--green)':'var(--red)'}">${(s.profit_factor||0).toFixed(2)}</span></div>
          <div class="row"><span class="lbl">Max DD</span><span class="val" style="color:var(--red)">${s.max_drawdown_pct>0?'-'+s.max_drawdown_pct.toFixed(2)+'%':'-'}</span></div>
          <div class="row"><span class="lbl">Commission</span><span class="val">$${(s.total_commission||0).toFixed(2)}</span></div>
          ${p.prop_firm ? `<div class="row"><span class="lbl">Daily Loss Limit</span><span class="val">${p.daily_loss_limit_pct}%</span></div><div class="row"><span class="lbl">Resets</span><span class="val">${p.resets||0}</span></div>` : ''}
        </div>`;
      });
      html += '</div>';
      // Trading parameters box
      html += `<div style="margin-top:20px;padding:15px;background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.08);border-radius:8px;font-size:12px;color:#888">
        <b style="color:#ccc">Trading Parameters (Auditor Reference)</b><br>
        Commission: 0.15%/side (IBKR) | Slippage: 0.05%/side | Round-trip: 0.40% | No leverage | No margin<br>
        Exits: TP/SL + trailing stop (+5% activation, 50% lock) + time exit (7d loss, 14d max hold)<br>
        Firewall: 4-AI consensus (Mercury+Grok+Codex+Gemini) - blocks Revival_Mutated, requires min 5 trades, WR?35%, R:R?1.2<br>
        <a href="claudes_test.html" target="_blank" style="color:var(--cyan)">Open Full Dashboard ?</a> |
        <a href="trading_blueprint.html" target="_blank" style="color:var(--cyan)">Trading Blueprint v2.0 ?</a>
      </div>`;
      html += '</div>';
      container.insertAdjacentHTML('beforeend', html);
    });
}

// ?? Systems tab ??
function renderSystems() {
  const sys = (D.systems || []).filter(s => !isBlockedSystem(s.name));
  if (!sys.length) { el('tab-systems').innerHTML = '<div class="empty-state">No systems found.</div>'; return; }
  const sysLinksMap = Object.assign({}, sysLinks);
  el('tab-systems').innerHTML = '<div class="card-grid">' + sys.map(s => {
    const link = sysLinksMap[s.name];
    const nm = (s.name || '').toLowerCase();
    // Detect probation/killed systems
    let sysTier = 'SANDBOX';
    let sysTierReason = '';
    for (const [k, v] of Object.entries(_TRUST_PROBATION)) { if (nm.includes(k)) { sysTier = 'PROBATION'; sysTierReason = v.reason; break; } }
    if (sysTier === 'SANDBOX') { for (const [k, v] of Object.entries(_TRUST_PROVEN_SYSTEMS)) { if (nm.includes(k)) { sysTier = 'PROVEN'; sysTierReason = v.reason; break; } } }
    const isKilled = sysTierReason.includes('KILLED') || sysTierReason.includes('BROKEN');
    const cardBorder = isKilled ? 'border-color:#ef4444;opacity:0.6' : sysTier === 'PROVEN' ? 'border-color:#22c55e' : sysTier === 'PROBATION' ? 'border-color:#f59e0b' : '';
    const tierBadge = sysTier === 'PROVEN' ? '<span style="color:#22c55e;font-size:10px" title="'+sysTierReason+'">\u2605 PROVEN</span>'
      : isKilled ? '<span style="color:#ef4444;font-size:10px;background:rgba(239,68,54,0.15);padding:1px 6px;border-radius:3px" title="'+sysTierReason+'">DEAD</span>'
      : sysTier === 'PROBATION' ? '<span style="color:#f59e0b;font-size:10px" title="'+sysTierReason+'">\u26a0 PROBATION</span>'
      : '<span style="color:var(--text-dim);font-size:10px">\u2610 SANDBOX</span>';
    const nameStyle = isKilled ? 'text-decoration:line-through;opacity:0.6' : '';
    const nameHtml = link ? `<a href="${link}" target="_blank" style="color:var(--cyan);text-decoration:none;${nameStyle}">${s.name.replace(/_/g,' ')}</a>` : `<span style="${nameStyle}">${s.name.replace(/_/g,' ')}</span>`;
    const pfColor = (s.profit_factor||0) >= 1 ? 'var(--green)' : 'var(--red)';
    const expColor = (s.expectancy||0) >= 0 ? 'var(--green)' : 'var(--red)';
    const wrDisplay = getSystemWinRateDisplay(s);
    // Edge WR cross-reference from Investment Hub edge_finder
    let edgeWrHtml = '';
    const _es = window._edgeStats;
    if (_es) {
      const edgeAlgos = _es.algorithms || _es.stats || [];
      if (Array.isArray(edgeAlgos)) {
        const sysNmLower = (s.name || '').toLowerCase().replace(/_/g, ' ');
        const matched = edgeAlgos.find(a => {
          const aName = ((a.name || a.algorithm || a.strategy || '')).toLowerCase().replace(/_/g, ' ');
          return aName && (sysNmLower.includes(aName) || aName.includes(sysNmLower));
        });
        if (matched) {
          const ewr = matched.win_rate != null ? matched.win_rate : matched.wr != null ? matched.wr : null;
          if (ewr != null) {
            const ewrPct = ewr <= 1 ? (ewr * 100).toFixed(1) : ewr.toFixed(1);
            const ewrColor = ewr >= (ewr <= 1 ? 0.55 : 55) ? '#22c55e' : ewr >= (ewr <= 1 ? 0.40 : 40) ? '#f59e0b' : '#ef4444';
            edgeWrHtml = `<div class="row"><span class="lbl">Edge WR</span><span class="val" style="color:${ewrColor};font-size:11px" title="Win rate from Investment Hub Edge Finder for matched algorithm">${ewrPct}% <span style="font-size:9px;color:var(--text-dim)">\u26a1edge</span></span></div>`;
          }
        }
      }
    }
    const wrBasis = String(s.win_rate_basis || '').toLowerCase();
    const wrBasisLabel = wrBasis === 'audited' ? 'Audited upstream'
      : wrBasis === 'realized' ? 'Realized forward'
      : 'N/A';
    const wrCoverage = Number(s.audited_wr_coverage || 0);
    const auditedBasisRow = wrBasis === 'audited'
      ? `<div class="row"><span class="lbl">WR Basis</span><span class="val" style="color:var(--yellow)" title="Audited source WR used because this verified PM / pro-trader feed has no realized forward closes yet.">${wrBasisLabel}</span></div>
         <div class="row"><span class="lbl">Audit Coverage</span><span class="val">${wrCoverage} active rows</span></div>`
      : '';
    const toxicH3 = s.toxic_concentration
      ? `${toxicConcBadgeHtml(s)}`
      : '';
    return `<div class="info-card" style="${cardBorder}">
      <h3>${nameHtml} ${statusBadge(s.status)} ${tierBadge}${toxicH3}</h3>
      <div class="row"><span class="lbl">Active</span><span class="val">${s.active_picks}</span></div>
      <div class="row"><span class="lbl">Closed</span><span class="val">${s.closed_picks}</span></div>
      <div class="row"><span class="lbl">Win Rate</span><span class="val" style="color:${wrDisplay.color}" title="${wrDisplay.title}">${wrDisplay.text}</span></div>
      ${auditedBasisRow}
      ${edgeWrHtml}
      <div class="row"><span class="lbl">Profit Factor</span><span class="val" style="color:${pfColor}">${s.profit_factor!=null ? fmt(s.profit_factor,2) : '\u2014'}</span></div>
      <div class="row"><span class="lbl">Avg Win</span><span class="val pnl-pos">+${fmt(s.avg_win,2)}%</span></div>
      <div class="row"><span class="lbl">Avg Loss</span><span class="val pnl-neg">-${fmt(s.avg_loss,2)}%</span></div>
      <div class="row"><span class="lbl">Expectancy</span><span class="val" style="color:${expColor}">${s.expectancy!=null ? (s.expectancy>=0?'+':'')+fmt(s.expectancy,2)+'%/trade' : '\u2014'}</span></div>
      <div class="row"><span class="lbl">Max Drawdown</span><span class="val pnl-neg">${s.max_drawdown ? '-'+fmt(s.max_drawdown,2)+'%' : '\u2014'}</span></div>
      <div class="row"><span class="lbl">Total PnL</span><span class="val ${pnlClass(s.total_pnl_pct)}">${fmtPct(s.total_pnl_pct)}</span></div>
      <div class="row"><span class="lbl">Assets</span><span class="val">${(s.asset_classes||[]).map(a => acBadge(a)).join(' ')}</span></div>
      <div class="row"><span class="lbl">Last Pick</span><span class="val" style="font-size:11px">${s.last_signal_at ? toEST(s.last_signal_at) : '\u2014'}</span></div>
    </div>`;
  }).join('') + '</div>';
}

// ?? BT vs Forward tab ??
let bfSortCol = 'decay', bfSortAsc = true;
function renderBtVsFwd() {
  const data = D.backtest_vs_forward || [];
  if (!data.length) { el('tab-btvsfwd').innerHTML = '<div class="empty-state">No backtest vs forward data available. Run backfill first.</div>'; return; }
  const bfLookup = buildStratLookup();

  // Apply system filter
  const sysFilt = document.getElementById('bf-system');
  const sysVal = sysFilt ? sysFilt.value : '';
  let filtered = sysVal ? data.filter(r => r.system === sysVal) : [...data];

  // Sort
  filtered.sort((a, b) => {
    let va = a[bfSortCol], vb = b[bfSortCol];
    if (typeof va === 'string') va = (va||'').toLowerCase();
    if (typeof vb === 'string') vb = (vb||'').toLowerCase();
    if (va == null) va = -Infinity;
    if (vb == null) vb = -Infinity;
    return bfSortAsc ? (va > vb ? 1 : va < vb ? -1 : 0) : (va < vb ? 1 : va > vb ? -1 : 0);
  });

  const rows = filtered.map(r => {
    const decayCls = r.decay != null ? (r.decay >= 0 ? 'pnl-pos' : 'pnl-neg') : '';
    return `<tr data-sys="${r.system||''}">
      <td>${stratTooltipHtml(r.strategy, bfLookup)}</td>
      <td style="color:var(--text-dim);font-size:12px">${(r.system||'').replace(/_/g,' ')}</td>
      <td class="num">${r.bt_wr != null ? fmt(r.bt_wr) + '%' : '0%'}</td>
      <td class="num">${r.fwd_wr != null ? fmt(r.fwd_wr) + '%' : '-'}</td>
      <td class="num ${decayCls}">${r.decay != null ? (r.decay >= 0 ? '+' : '') + fmt(r.decay) + '%' : '-'}</td>
      <td class="num">${r.bt_trades || 0}</td>
      <td class="num">${r.fwd_trades || 0}</td>
    </tr>`;
  }).join('');
  // Build system filter options
  const bfSystems = [...new Set(data.map(r => r.system).filter(Boolean))].sort();
  const bfSysOpts = bfSystems.map(s => `<option value="${s}"${s === sysVal ? ' selected' : ''}>${s.replace(/_/g,' ')}</option>`).join('');

  const arrow = c => c === bfSortCol ? (bfSortAsc ? ' ?' : ' ?') : '';

  const w = D.hf_decay_watchlist || {};
  const wRows = Array.isArray(w.rows) ? w.rows : [];
  const watchBox = wRows.length ? `<div style="margin-bottom:16px;padding:12px;border:1px solid var(--border);border-radius:8px;background:rgba(239,68,68,0.08)">
    <div style="font-weight:700;color:#fecaca;margin-bottom:6px">NOT FINANCIAL ADVICE</div>
    <div style="font-size:12px;color:var(--text-dim);margin-bottom:8px">HF decay watchlist: worst BT\u2192FWD decay among strategies with forward sample n\u226520. <code>Gate A</code> = user-approved threshold (fwd &lt; BT\u221215pp).</div>
    <table class="data-table" style="font-size:12px"><thead><tr><th>Strategy</th><th>System</th><th class="num">BT %</th><th class="num">FWD %</th><th class="num">Decay</th><th>Gate A</th></tr></thead><tbody>
${wRows.map(r => `<tr><td>${(r.strategy||'').replace(/</g,'')}</td><td style="color:var(--text-dim)">${String(r.system||'').replace(/_/g,' ').replace(/</g,'')}</td><td class="num">${r.bt_wr!=null?fmt(r.bt_wr):'\u2014'}</td><td class="num">${r.fwd_wr!=null?fmt(r.fwd_wr):'\u2014'}</td><td class="num pnl-neg">${fmt(r.decay)}</td><td>${r.hf_threshold_a ? 'Y' : ''}</td></tr>`).join('')}
    </tbody></table></div>` : '';

  el('tab-btvsfwd').innerHTML = `
    <h2 style="margin-bottom:12px">Backtest vs Forward Performance (${data.length} strategies${sysVal ? ', showing ' + filtered.length : ''})</h2>
    <p style="color:var(--text-dim);font-size:12px;margin-bottom:12px">Compare how strategies perform in backtesting vs live forward testing. Decay = FWD WR ? BT WR. Negative decay = overfitting (worse live than backtested). Default sort: worst decay first. Click column headers to re-sort.</p>
    ${watchBox}
    <div class="filter-bar" style="margin-bottom:12px">
      <label>System:</label>
      <select id="bf-system" onchange="renderBtVsFwd()"><option value="">All Systems</option>${bfSysOpts}</select>
    </div>
    <table class="data-table"><thead><tr>
      <th class="col-tip" data-tip="Strategy algorithm name." data-sort="strategy" onclick="bfSort(this)">Strategy${arrow('strategy')}</th>
      <th class="col-tip" data-tip="Which trading engine runs this strategy." data-sort="system" onclick="bfSort(this)">System${arrow('system')}</th>
      <th class="num col-tip" data-tip="BT Win Rate = Percentage of winning trades in historical backtesting." data-sort="bt_wr" onclick="bfSort(this)">BT Win Rate${arrow('bt_wr')}</th>
      <th class="num col-tip" data-tip="FWD Win Rate = Percentage of winning trades in live forward/paper testing." data-sort="fwd_wr" onclick="bfSort(this)">FWD Win Rate${arrow('fwd_wr')}</th>
      <th class="num col-tip" data-tip="Decay = FWD WR ? BT WR. Green = holds up. Red = overfitting." data-sort="decay" onclick="bfSort(this)">Decay${arrow('decay')}</th>
      <th class="num col-tip" data-tip="Number of completed trades in backtesting." data-sort="bt_trades" onclick="bfSort(this)">BT Trades${arrow('bt_trades')}</th>
      <th class="num col-tip" data-tip="Number of completed trades in forward testing." data-sort="fwd_trades" onclick="bfSort(this)">FWD Trades${arrow('fwd_trades')}</th>
    </tr></thead><tbody>${rows}</tbody></table>
  `;
}
function bfSort(th) {
  const col = th.dataset.sort;
  if (bfSortCol === col) bfSortAsc = !bfSortAsc;
  else { bfSortCol = col; bfSortAsc = col === 'strategy' || col === 'system'; }
  renderBtVsFwd();
}

// ?? Bundles tab ??
function renderBundles() {
  const bundles = D.bundles || [];
  if (!bundles.length) { el('tab-bundles').innerHTML = '<div class="empty-state">No bundles found.</div>'; return; }
  el('tab-bundles').innerHTML = '<div class="card-grid">' + bundles.map(b => {
    const conf = b.confidence || 'backtest-projected';
    const confCls = conf === 'forward-confirmed' ? 'fwd' : conf === 'mixed' ? 'mixed' : 'bt';
    const confLabel = conf === 'forward-confirmed' ? 'Forward Confirmed' : conf === 'mixed' ? 'Mixed' : 'Backtest Projected';
    const tb = b.trade_breakdown || {};
    const bt = b.backtest || {};
    return `<div class="info-card">
      <h3>#${b.rank || '?'} ${b.name || 'Unknown'}</h3>
      <div style="margin-bottom:8px"><span class="badge badge-${confCls}">${confLabel}</span></div>
      <div class="row"><span class="lbl">Win Rate</span><span class="val">${fmt(bt.win_rate || tb.blended_wr)}%</span></div>
      <div class="row"><span class="lbl">Total PnL</span><span class="val ${pnlClass(bt.total_return)}">${fmtPct(bt.total_return)}</span></div>
      <div class="row"><span class="lbl">FWD Trades</span><span class="val">${tb.forward_trades || 0}</span></div>
      <div class="row"><span class="lbl">BT Trades</span><span class="val">${tb.backtest_trades || 0}</span></div>
      <div class="row"><span class="lbl" title="Quality Score = weighted blend of: Win Rate (40%), Sharpe Ratio (25%), Forward Confirmation (20%), Trade Count Depth (15%). Higher = more reliable.">Quality Score ?-?</span><span class="val" style="color:${(b.quality_score||0) >= 7 ? 'var(--green)' : (b.quality_score||0) >= 5 ? 'var(--yellow)' : 'var(--red)'}">${fmt(b.quality_score)}</span></div>
      <div class="row"><span class="lbl">Strategies</span><span class="val">${(b.strategies||[]).length}</span></div>
    </div>`;
  }).join('') + '</div>';
}

// ?? Audit log tab ??
function renderAuditLog() {
  const events = D.audit_events || [];
  const filters = D.filter_events || [];
  if (!events.length && !filters.length) {
    el('tab-audit').innerHTML = '<div class="empty-state">No audit events found.</div>';
    return;
  }
  let html = '<h2 style="margin-bottom:12px">Recent Audit Events</h2>';
  if (events.length) {
    html += events.map(e => `
      <div class="audit-entry">
        <span class="type">${e.event_type}</span>
        ${e.symbol ? ` <span class="badge badge-crypto">${e.symbol}</span>` : ''}
        ${e.origin ? ` <span style="color:var(--text-dim);font-size:11px">[${e.origin}]</span>` : ''}
        <div class="ts">${toEST(e.timestamp)}</div>
      </div>
    `).join('');
  }
  if (filters.length) {
    html += '<h2 style="margin:20px 0 12px">Recent Filter Decisions</h2>';
    html += filters.map(f => `
      <div class="audit-entry" style="border-left-color:var(--yellow)">
        <span class="type" style="color:var(--yellow)">${f.filter_reason}</span>
        ${f.symbol ? ` <span class="badge badge-crypto">${f.symbol}</span>` : ''}
        ${f.source_system ? ` <span style="color:var(--text-dim);font-size:11px">[${f.source_system}]</span>` : ''}
        ${f.details ? `<div style="color:var(--text-dim);font-size:12px;margin-top:2px">${f.details}</div>` : ''}
        <div class="ts">${toEST(f.timestamp)}</div>
      </div>
    `).join('');
  }
  el('tab-audit').innerHTML = html;
}

// ?? Dashboards tab ??
function renderDashboards() {
  const dashboards = [
    { name: 'Unified Audit Dashboard', url: '', desc: 'This page - birds-eye view of all systems', status: 'active' },
    { name: 'Baby Bundles Battleground', url: 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/', desc: 'Strategy bundles with forward/backtest performance', status: 'active' },
    { name: 'Alpha Engine (GitHub Pages)', url: 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/alpha/', desc: '100 strategies - crypto, forex, equity', status: 'active' },
    { name: 'Alpha Engine (FTP)', url: 'https://findtorontoevents.ca/alpha/', desc: 'Alpha Engine mirror on findtorontoevents.ca', status: 'active' },
    { name: 'KIMI Rise of the Claw', url: 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/riseoftheclaw.html', desc: '81 algorithms - crypto/forex/stocks scanner', status: 'active' },
    { name: 'Cross-System Monitor', url: 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/monitor/', desc: 'Consensus picks across all systems', status: 'active' },
    { name: 'Updates Page', url: 'https://findtorontoevents.ca/updates/', desc: 'Project changelog and feature announcements', status: 'active' },
    { name: 'Paper Trading Dashboard', url: 'https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/paper_trading/', desc: '12 conviction-tier portfolios', status: 'active' },
  ];

  const discordChannels = [
    { name: '#consensus-picks', webhook: 'DISCORD_WEBHOOK_URL', desc: 'Main consensus picks - DIAMOND/PLATINUM/GOLD tier alerts' },
    { name: '#sandbox', webhook: 'DISCORD_WEBHOOK_SANDBOX', desc: 'Experimental/low-confidence picks for testing' },
    { name: '#dna-master-picks', webhook: 'DISCORD_WEBHOOK_DNA_MASTER', desc: 'Elite DNA-evolved strategy picks' },
    { name: '#portfolio-updates', webhook: 'DISCORD_WEBHOOK_PORTFOLIO', desc: 'Portfolio snapshots, TP/SL hit notifications' },
    { name: '#freshpicks', webhook: 'DISCORD_WEBHOOK_URL', desc: 'New picks as they arrive (rate-limited)' },
  ];

  el('tab-dashboards').innerHTML = `
    <h2 style="margin-bottom:12px">Live Dashboards</h2>
    <div class="card-grid">
      ${dashboards.map(d => `
        <div class="info-card">
          <h3>${d.url ? `<a href="${d.url}" target="_blank">${d.name}</a>` : d.name} ${statusBadge(d.status)}</h3>
          <div style="color:var(--text-dim);font-size:13px">${d.desc}</div>
          ${d.url ? `<div style="margin-top:8px"><a href="${d.url}" target="_blank" style="font-size:12px">${d.url}</a></div>` : ''}
        </div>
      `).join('')}
    </div>

    <h2 style="margin:24px 0 12px">Discord Alert Channels</h2>
    <div class="card-grid">
      ${discordChannels.map(c => `
        <div class="info-card">
          <h3 style="color:var(--purple)">${c.name}</h3>
          <div style="color:var(--text-dim);font-size:13px">${c.desc}</div>
          <div style="margin-top:6px;font-size:11px;color:var(--text-dim)">Webhook: <code style="color:var(--blue)">${c.webhook}</code></div>
        </div>
      `).join('')}
    </div>

    <h2 style="margin:24px 0 12px">Discord Alerts by Channel</h2>
    <div id="discord-channel-filter" style="margin-bottom:12px">
      <label style="font-size:12px;color:var(--text-dim)">Filter channel:</label>
      <select id="f-discord-channel" style="background:var(--bg);color:var(--text);border:1px solid var(--border);border-radius:4px;padding:5px 8px;font-size:13px">
        <option value="">All Channels</option>
        <option value="consensus">consensus</option>
        <option value="sandbox">sandbox</option>
        <option value="dna_master">dna_master</option>
        <option value="portfolio">portfolio</option>
        <option value="freshpicks">freshpicks</option>
      </select>
    </div>
    <div id="discord-alerts-list"></div>
  `;

  // Render discord alerts from audit events that are pick-related
  const events = (D.audit_events || []).filter(e =>
    e.event_type && (e.event_type.includes('POSTED') || e.event_type.includes('TP_HIT') || e.event_type.includes('SL_HIT') || e.event_type.includes('REVERSAL'))
  );
  const filterEvents = (D.filter_events || []);

  function renderDiscordAlerts() {
    const ch = document.getElementById('f-discord-channel')?.value || '';
    let filtered = events;
    if (ch) {
      filtered = events.filter(e => {
        const payload = typeof e.payload === 'string' ? e.payload : JSON.stringify(e.payload || '');
        return payload.includes(ch) || (e.origin || '').includes(ch);
      });
    }
    const list = document.getElementById('discord-alerts-list');
    if (!list) return;
    if (!filtered.length) {
      list.innerHTML = '<div class="empty-state">No Discord alerts match this filter. Alerts are logged when the cross-aggregator runs.</div>';
      return;
    }
    list.innerHTML = filtered.map(e => `
      <div class="audit-entry" style="border-left-color:var(--purple)">
        <span class="type">${e.event_type}</span>
        ${e.symbol ? ` <span class="badge badge-crypto">${e.symbol}</span>` : ''}
        ${e.origin ? ` <span style="color:var(--text-dim);font-size:11px">[${e.origin}]</span>` : ''}
        <div class="ts">${toEST(e.timestamp)}</div>
      </div>
    `).join('');
  }

  renderDiscordAlerts();
  document.getElementById('f-discord-channel')?.addEventListener('change', renderDiscordAlerts);
}

// ?? Research dossier tab ??
function renderResearchReports() {
  const container = el('tab-research');
  if (!container) return;
  const escapeText = text => String(text || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  const reports = getResearchReports();
  if (!reports.length) {
    container.innerHTML = '<div class="empty-state">No research dossiers available.</div>';
    return;
  }

  const html = reports.map(report => {
    const verdict = report.verdict || {};
    const metrics = report.metrics || {};
    const claim = report.claim || {};
    const keyFindings = Array.isArray(report.key_findings) ? report.key_findings : [];
    const reviewFindings = Array.isArray(report.review_findings) ? report.review_findings : [];
    const finalArtifacts = Array.isArray(report.final_artifacts) ? report.final_artifacts : [];
    const supersededArtifacts = Array.isArray(report.superseded_artifacts) ? report.superseded_artifacts : [];
    const chartArtifacts = Array.isArray(report.chart_artifacts) ? report.chart_artifacts.slice(0, 6) : [];
    const artifacts = Array.isArray(report.artifacts) ? report.artifacts : [];

    const artifactRows = artifacts.map(a => `
      <tr>
        <td style="font-weight:600"><a href="${a.href}" target="_blank" rel="noopener noreferrer">${escapeText(a.name || '')}</a></td>
        <td>${escapeText((a.category || 'note').replace(/_/g, ' '))}</td>
        <td class="num">${a.size_kb != null ? fmt(a.size_kb, 1) + ' KB' : '-'}</td>
      </tr>
    `).join('');

    const renderArtifactList = list => {
      if (!list.length) return '<div class="empty-state" style="padding:20px 0">None</div>';
      return list.map(a => `<div style="padding:6px 0;border-bottom:1px solid rgba(255,255,255,0.06)"><a href="${a.href}" target="_blank" rel="noopener noreferrer">${escapeText(a.name || '')}</a><span style="float:right;color:var(--text-dim);font-size:11px">${escapeText((a.category || '').replace(/_/g, ' '))}</span></div>`).join('');
    };

    return `
      <div style="margin-bottom:24px">
        <div style="padding:18px 20px;background:linear-gradient(135deg,rgba(88,28,135,0.18),rgba(15,23,42,0.18));border:1px solid rgba(192,132,252,0.28);border-radius:12px;margin-bottom:14px">
          <div style="display:flex;justify-content:space-between;gap:16px;align-items:flex-start;flex-wrap:wrap">
            <div style="min-width:280px;flex:1 1 480px">
              <div style="font-size:11px;color:#c4b5fd;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px">Research Dossier</div>
              <h2 style="margin:0 0 6px;color:#f5f3ff">${escapeText(report.title || 'Research Dossier')}</h2>
              <div style="font-size:13px;color:#cbd5e1;margin-bottom:8px">${escapeText(report.subtitle || '')}</div>
              <div style="font-size:12px;color:#e2e8f0;max-width:860px">${escapeText(verdict.summary || '')}</div>
            </div>
            <div style="display:flex;flex-direction:column;gap:8px;align-items:flex-end;min-width:220px">
              <div style="display:inline-flex;align-items:center;gap:8px;background:rgba(239,68,68,0.15);border:1px solid rgba(239,68,68,0.35);border-radius:999px;padding:6px 12px;font-size:11px;color:#fca5a5;text-transform:uppercase;letter-spacing:0.8px;font-weight:700">${escapeText(verdict.label || 'Reviewed')}</div>
              <div style="font-size:11px;color:#94a3b8">Updated ${report.updated_at ? toEST(report.updated_at) : '-'}</div>
            </div>
          </div>
          <div class="summary-row" style="margin:16px 0 0">
            <div class="stat-card"><div class="label">Claimed WR</div><div class="value">${claim.win_rate_pct != null ? fmt(claim.win_rate_pct, 2) + '%' : 'n/a'}</div><div class="sub-detail">${claim.trade_count || metrics.trade_count || 0} reported trades</div></div>
            <div class="stat-card"><div class="label">Real Match</div><div class="value">${metrics.matched_real_trades != null && metrics.trade_count != null ? metrics.matched_real_trades + '/' + metrics.trade_count : 'n/a'}</div><div class="sub-detail">trades matched real BTC data</div></div>
            <div class="stat-card"><div class="label">Best Backtest</div><div class="value">${metrics.best_backtest_win_rate_pct != null ? fmt(metrics.best_backtest_win_rate_pct, 2) + '%' : 'n/a'}</div><div class="sub-detail">strongest observed rerun</div></div>
            <div class="stat-card"><div class="label">Practical WR</div><div class="value">${escapeText(metrics.realistic_win_rate_range || 'n/a')}</div><div class="sub-detail">replacement strategy target</div></div>
            <div class="stat-card"><div class="label">Automation</div><div class="value">${metrics.automation_confidence_pct != null ? fmt(metrics.automation_confidence_pct, 0) + '%' : 'n/a'}</div><div class="sub-detail">bot-trading confidence</div></div>
            <div class="stat-card"><div class="label">Hidden Costs</div><div class="value">${escapeText(metrics.unreported_cost_range || 'n/a')}</div><div class="sub-detail">fees excluded from screenshot</div></div>
          </div>
        </div>

        <div class="card-grid" style="margin-bottom:14px">
          <div class="info-card">
            <h3>Key Findings</h3>
            <ul style="margin:10px 0 0 18px;color:var(--text-dim);font-size:13px;line-height:1.6">
              ${keyFindings.map(item => `<li>${escapeText(item)}</li>`).join('')}
            </ul>
          </div>
          <div class="info-card">
            <h3>Review Notes</h3>
            ${reviewFindings.length ? reviewFindings.map(item => `
              <div style="padding:10px 0;border-bottom:1px solid rgba(255,255,255,0.06)">
                <div style="display:flex;justify-content:space-between;gap:10px;align-items:center;margin-bottom:4px">
                  <strong style="color:${item.severity === 'high' ? '#fca5a5' : '#fde047'}">${escapeText(item.title || '')}</strong>
                  <span style="font-size:10px;text-transform:uppercase;color:${item.severity === 'high' ? '#ef4444' : '#f59e0b'}">${escapeText(item.severity || '')}</span>
                </div>
                <div style="font-size:12px;color:var(--text-dim);line-height:1.5">${escapeText(item.detail || '')}</div>
                ${Array.isArray(item.files) && item.files.length ? `<div style="font-size:11px;color:#94a3b8;margin-top:6px">Files: ${item.files.map(f => escapeText(f)).join(', ')}</div>` : ''}
              </div>
            `).join('') : '<div class="empty-state" style="padding:20px 0">No review flags.</div>'}
          </div>
        </div>

        <div class="card-grid" style="margin-bottom:14px">
          <div class="info-card">
            <h3>Source Of Truth</h3>
            <div style="font-size:12px;color:var(--text-dim);margin-bottom:8px">${escapeText(report.recommended_next_step || '')}</div>
            ${renderArtifactList(finalArtifacts)}
          </div>
          <div class="info-card">
            <h3>Superseded Files</h3>
            <div style="font-size:12px;color:var(--text-dim);margin-bottom:8px">These files still carry the optimistic 91.67% thesis and should not drive decisions.</div>
            ${renderArtifactList(supersededArtifacts)}
          </div>
          <div class="info-card">
            <h3>Charts</h3>
            <div style="font-size:12px;color:var(--text-dim);margin-bottom:8px">Underlying visuals from the research folder.</div>
            ${renderArtifactList(chartArtifacts)}
          </div>
        </div>

        <div class="info-card">
          <h3>All Artifacts</h3>
          <div style="font-size:12px;color:var(--text-dim);margin-bottom:10px">Every file from ${escapeText(report.folder_name || 'the dossier folder')} is linked below.</div>
          <table class="data-table">
            <thead>
              <tr>
                <th>File</th>
                <th>Category</th>
                <th class="num">Size</th>
              </tr>
            </thead>
            <tbody>${artifactRows}</tbody>
          </table>
        </div>
      </div>
    `;
  }).join('');

  container.innerHTML = html;
}

// ?? Strategy Leaderboard tab ??
function renderLeaderboard() {
  const data = D.leaderboard || [];
  if (!data.length) { el('tab-leaderboard').innerHTML = '<div class="empty-state">No strategy data available. Run the generator first.</div>'; return; }

  // Filter controls
  let filterVerdict = '';
  let filterType = '';
  let sortKey = 'fwd_trades';
  let sortDir = 'desc';

  function verdictBadge(v) {
    if (!v) return '';
    const colors = { SURVIVOR: 'var(--green)', PROMISING: 'var(--blue)', MARGINAL: 'var(--yellow)', ELIMINATED: 'var(--red)', INSUFFICIENT: 'var(--text-dim)' };
    return `<span class="badge" style="background:${colors[v] || 'var(--text-dim)'}22;color:${colors[v] || 'var(--text-dim)'}">${v}</span>`;
  }
  function typeBadge(t) {
    if (!t) return '';
    const colors = { proven: 'var(--green)', core: 'var(--blue)', incubator: 'var(--yellow)', catered: 'var(--cyan)' };
    return `<span class="badge" style="background:${colors[t] || 'var(--text-dim)'}22;color:${colors[t] || 'var(--text-dim)'}">${t}</span>`;
  }

  let filterMinWr = '';
  let filterActiveOnly = false;

  // Sort arrow helper
  function sa(key) {
    const active = sortKey === key;
    const arrow = active ? (sortDir === 'desc' ? '\u25BC' : '\u25B2') : '\u25BC';
    return `<span class="sort-arrow">${arrow}</span>`;
  }

  function render() {
    let filtered = data;
    if (filterVerdict) filtered = filtered.filter(r => r.bt_verdict === filterVerdict);
    if (filterType) filtered = filtered.filter(r => r.portfolio_type === filterType);
    if (filterMinWr) { const min = parseFloat(filterMinWr); filtered = filtered.filter(r => (r.fwd_wr || r.bt_wr || 0) >= min); }
    if (filterActiveOnly) filtered = filtered.filter(r => (r.active_picks || 0) > 0);

    // Sort - supports both numeric and string columns
    const strKeys = new Set(['strategy','bt_verdict','portfolio_type','health']);
    filtered = [...filtered].sort((a, b) => {
      let va = a[sortKey], vb = b[sortKey];
      if (strKeys.has(sortKey)) {
        va = (va || '').toString().toLowerCase();
        vb = (vb || '').toString().toLowerCase();
        const cmp = va.localeCompare(vb);
        return sortDir === 'desc' ? -cmp : cmp;
      }
      if (va == null) va = sortDir === 'desc' ? -Infinity : Infinity;
      if (vb == null) vb = sortDir === 'desc' ? -Infinity : Infinity;
      return sortDir === 'desc' ? vb - va : va - vb;
    });

    const stratLookup = buildStratLookup();
    const rows = filtered.map((r, i) => {
      const decayCls = r.decay != null ? (r.decay >= 0 ? 'pnl-pos' : 'pnl-neg') : '';
      const fwdPnlCls = r.fwd_total_pnl > 0 ? 'pnl-pos' : r.fwd_total_pnl < 0 ? 'pnl-neg' : '';
      const sqColors = {strong:'var(--green)',moderate:'var(--blue)',weak:'var(--yellow)',insufficient:'var(--red)'};
      const sqBadge = r.sample_quality ? `<span class="badge" style="background:${sqColors[r.sample_quality]||'var(--text-dim)'}22;color:${sqColors[r.sample_quality]||'var(--text-dim)'};font-size:9px;margin-left:4px">${r.sample_quality}</span>` : '';
      const decayWarn = r.decay != null && r.decay < -40 ? ' style="border-left:3px solid var(--red)"' : '';
      const dimStyle = r.fwd_trades < 5 ? ' style="opacity:0.5"' : '';
      return `<tr${decayWarn}${dimStyle}>
        <td class="num">${i + 1}</td>
        <td style="font-weight:600">${stratTooltipHtml(r.strategy, stratLookup)}</td>
        <td>${verdictBadge(r.bt_verdict)}</td>
        <td>${typeBadge(r.portfolio_type)}</td>
        <td class="num">${r.bt_wr != null ? fmt(r.bt_wr) + '%' : '\u2014'}</td>
        <td class="num">${r.bt_trades || '\u2014'}</td>
        <td class="num">${r.bt_sharpe != null ? fmt(r.bt_sharpe, 2) : '\u2014'}</td>
        <td class="num">${r.bt_sortino != null ? fmt(r.bt_sortino, 2) : '\u2014'}</td>
        <td class="num">${r.bt_var_99 != null ? '-' + fmt(r.bt_var_99, 1) + '%' : '\u2014'}</td>
        <td class="num" style="font-weight:600">${r.fwd_wr != null ? fmt(r.fwd_wr) + '%' : '\u2014'}</td>
        <td class="num">${r.fwd_trades || '\u2014'}${sqBadge}</td>
        <td class="num ${fwdPnlCls}">${r.fwd_total_pnl ? fmtPct(r.fwd_total_pnl) : '\u2014'}</td>
        <td class="num" style="color:${(r.fwd_pf||0)>=1?'var(--green)':'var(--red)'}">${r.fwd_pf != null ? fmt(r.fwd_pf, 2) : '\u2014'}</td>
        <td class="num" style="color:${r.omega_ratio!=null?((r.omega_ratio>=2?'var(--green)':r.omega_ratio>=1?'var(--yellow)':'var(--red)')):'var(--text-dim)'}">${r.omega_ratio != null ? fmt(r.omega_ratio, 2) : '\u2014'}</td>
        <td class="num" style="color:${r.tail_ratio!=null?(r.tail_ratio>=1?'var(--green)':'var(--red)'):'var(--text-dim)'}">${r.tail_ratio != null ? fmt(r.tail_ratio, 2) : '\u2014'}</td>
        <td class="num" style="color:${(r.fwd_expectancy||0)>=0?'var(--green)':'var(--red)'}">${r.fwd_expectancy != null ? (r.fwd_expectancy>=0?'+':'')+fmt(r.fwd_expectancy, 2)+'%' : '\u2014'}</td>
        <td class="num pnl-neg">${r.fwd_max_dd ? '-'+fmt(r.fwd_max_dd,1)+'%' : '\u2014'}</td>
        <td class="num ${decayCls}">${r.decay != null ? (r.decay >= 0 ? '+' : '') + fmt(r.decay) + '%' : '\u2014'}</td>
        <td class="num">${r.active_picks || 0}</td>
        <td>${r.health === 'healthy' ? '<span style="color:#22c55e;">\ud83d\udfe2 HEALTHY</span>' : r.health === 'watch' ? '<span style="color:#eab308;">\ud83d\udfe1 WATCH</span>' : r.health === 'degraded' ? '<span style="color:#ef4444;">\ud83d\udd34 DEGRADED</span>' : '<span style="color:var(--text-dim)">\u2014</span>'}</td>
        <td class="num" style="color:${r.fwd_last10_wr != null ? (r.fwd_last10_wr >= (r.fwd_wr || 0) ? 'var(--green)' : r.fwd_last10_wr >= (r.fwd_wr || 0) * 0.9 ? 'var(--yellow)' : 'var(--red)') : 'var(--text-dim)'}">${r.fwd_last10_wr != null ? fmt(r.fwd_last10_wr) + '%' : '\u2014'}</td>
        <td style="font-size:11px;color:var(--text-dim)">${(r.systems||[]).join(', ').replace(/_/g,' ') || '\u2014'}</td>
      </tr>`;
    }).join('');

    // Summary stats
    const withFwd = data.filter(r => r.fwd_trades > 0);
    const survivors = data.filter(r => r.bt_verdict === 'SURVIVOR');
    const avgDecay = withFwd.filter(r => r.decay != null);
    const avgDecayVal = avgDecay.length ? (avgDecay.reduce((s,r) => s + r.decay, 0) / avgDecay.length) : null;

    el('tab-leaderboard').innerHTML = `
      <h2 style="margin-bottom:8px">Strategy Leaderboard (${filtered.length} of ${data.length})</h2>
      <p style="color:var(--text-dim);font-size:12px;margin-bottom:12px">All strategies ranked by performance. Combines backtest survivor results with live forward-testing data.</p>

      <div class="summary-row" style="margin-bottom:12px">
        <div class="stat-card"><div class="label">Total Strategies</div><div class="value">${data.length}</div></div>
        <div class="stat-card"><div class="label">BT Survivors</div><div class="value positive">${survivors.length}</div></div>
        <div class="stat-card"><div class="label">Forward-Tested</div><div class="value" style="color:var(--blue)">${withFwd.length}</div></div>
        <div class="stat-card"><div class="label">Avg Decay</div><div class="value ${avgDecayVal != null && avgDecayVal >= 0 ? 'positive' : 'negative'}">${avgDecayVal != null ? (avgDecayVal >= 0 ? '+' : '') + fmt(avgDecayVal) + '%' : '-'}</div></div>
      </div>

      <div class="filter-bar" style="margin-bottom:12px">
        <label>Verdict:</label>
        <select id="lb-verdict"><option value="">All</option><option value="SURVIVOR">Survivor</option><option value="PROMISING">Promising</option><option value="MARGINAL">Marginal</option><option value="ELIMINATED">Eliminated</option></select>
        <label>Type:</label>
        <select id="lb-type"><option value="">All</option><option value="proven">Proven</option><option value="core">Core</option><option value="incubator">Incubator</option><option value="catered">Catered</option></select>
        <label>Min FWD WR:</label>
        <select id="lb-min-wr"><option value="">All</option><option value="50">? 50%</option><option value="55">? 55%</option><option value="60">? 60%</option><option value="65">? 65%</option><option value="70">? 70%</option></select>
        <label style="margin-left:8px"><input type="checkbox" id="lb-active-only" style="margin-right:4px;vertical-align:middle">Active Picks Only</label>
        <label>Sort:</label>
        <select id="lb-sort">
          <option value="fwd_trades:desc">FWD Trades ? (most proven)</option>
          <option value="fwd_last10_wr:desc">Last 10 WR ? (hot streak)</option>
          <option value="fwd_wr:desc">FWD WR ?</option>
          <option value="fwd_total_pnl:desc">FWD PnL ?</option>
          <option value="fwd_pf:desc">Profit Factor ?</option>
          <option value="omega_ratio:desc">Omega Ratio ?</option>
          <option value="tail_ratio:desc">Tail Ratio ?</option>
          <option value="fwd_expectancy:desc">Expectancy ?</option>
          <option value="bt_wr:desc">BT WR ?</option>
          <option value="bt_sharpe:desc">BT Sharpe ?</option>
          <option value="bt_sortino:desc">BT Sortino ?</option>
          <option value="bt_var_99:asc">BT VaR(99%) ? (lowest risk)</option>
          <option value="decay:desc">Decay ? (best)</option>
          <option value="decay:asc">Decay ? (worst)</option>
          <option value="active_picks:desc">Active Picks ?</option>
        </select>
      </div>

      <table class="data-table" id="lb-table"><thead><tr>
        <th class="num">#</th>
        <th data-sort="strategy" data-sort-type="str">Strategy${sa('strategy')}</th>
        <th data-sort="bt_verdict" data-sort-type="str" class="col-tip" data-tip="Verdict = Backtest survival classification. SURVIVOR: passed rigorous multi-symbol testing. PROMISING: shows potential. MARGINAL: weak edge. ELIMINATED: failed testing.">Verdict${sa('bt_verdict')}</th>
        <th data-sort="portfolio_type" data-sort-type="str" class="col-tip" data-tip="Type = Portfolio category. proven: statistically validated. core: standard strategies. incubator: experimental/new.">Type${sa('portfolio_type')}</th>
        <th data-sort="bt_wr" class="num col-tip" data-tip="BT WR = Backtest Win Rate.">BT WR${sa('bt_wr')}</th>
        <th data-sort="bt_trades" class="num col-tip" data-tip="BT Trades = Total trades in backtesting.">BT Trades${sa('bt_trades')}</th>
        <th data-sort="bt_sharpe" class="num col-tip" data-tip="Sharpe = Risk-adjusted return. >1.0 good, >2.0 excellent.">Sharpe${sa('bt_sharpe')}</th>
        <th data-sort="bt_sortino" class="num col-tip" data-tip="Sortino = Downside risk-adjusted return. >1.0 good, >2.0 excellent.">Sortino${sa('bt_sortino')}</th>
        <th data-sort="bt_var_99" class="num col-tip" data-tip="VaR(99%) = Max expected loss with 99% confidence.">VaR(99%)${sa('bt_var_99')}</th>
        <th data-sort="fwd_wr" class="num col-tip" data-tip="FWD WR = Forward (live paper) Win Rate. TRUE measure of strategy quality.">FWD WR${sa('fwd_wr')}</th>
        <th data-sort="fwd_trades" class="num col-tip" data-tip="FWD Trades = Number of forward/paper trades on real market data.">FWD Trades${sa('fwd_trades')}</th>
        <th data-sort="fwd_total_pnl" class="num col-tip" data-tip="FWD PnL = Cumulative profit/loss from forward testing.">FWD PnL${sa('fwd_total_pnl')}</th>
        <th data-sort="fwd_pf" class="num col-tip" data-tip="Profit Factor = gross win PnL / gross loss PnL. >1.0 = profitable.">PF${sa('fwd_pf')}</th>
        <th data-sort="omega_ratio" class="num col-tip" data-tip="Omega = Total money won / total money lost. ELI5: If you won $200 across all trades and lost $100, your Omega is 2.0. Simple as that. Omega 1.0 = breakeven, 2.0 = you make $2 for every $1 you lose. Higher = better. Used by institutional traders. KIMI Claw weights this at 10%.">Omega${sa('omega_ratio')}</th>
        <th data-sort="tail_ratio" class="num col-tip" data-tip="Tail = How big are your best wins vs your worst losses? ELI5: If your best trade was +5% but your worst was -8%, your Tail is 0.63 (bad - losses are bigger than wins). If best was +8% and worst was -3%, Tail is 2.67 (great - wins are much bigger). Tail >1.0 = your wins outsize your losses. Tail <1.0 = DANGER, losses dominate. KIMI Claw weights this at 10%.">Tail${sa('tail_ratio')}</th>
        <th data-sort="fwd_expectancy" class="num col-tip" data-tip="Expectancy = expected PnL per trade. THE most important single metric.">Expect.${sa('fwd_expectancy')}</th>
        <th data-sort="fwd_max_dd" class="num col-tip" data-tip="FWD Max DD = Max peak-to-trough drawdown.">Max DD${sa('fwd_max_dd')}</th>
        <th data-sort="decay" class="num col-tip" data-tip="Decay = FWD WR minus BT WR. Positive = better live than backtest.">Decay${sa('decay')}</th>
        <th data-sort="active_picks" class="num col-tip" data-tip="Active = Currently open positions from this strategy.">Active${sa('active_picks')}</th>
        <th data-sort="health" data-sort-type="str" class="col-tip" data-tip="Health = Overall strategy health status.">Health${sa('health')}</th>
        <th data-sort="fwd_last10_wr" class="num col-tip" data-tip="Last 10 = Win rate of last 10 forward trades. Green = at/above lifetime, red = below.">Last 10${sa('fwd_last10_wr')}</th>
        <th>Systems</th>
      </tr></thead><tbody>${rows}</tbody></table>
    `;

    // Wire filter controls
    const lbVerdict = document.getElementById('lb-verdict');
    const lbType = document.getElementById('lb-type');
    const lbSort = document.getElementById('lb-sort');
    if (lbVerdict) lbVerdict.value = filterVerdict;
    if (lbType) lbType.value = filterType;
    if (lbSort) lbSort.value = sortKey + ':' + sortDir;

    lbVerdict?.addEventListener('change', () => { filterVerdict = lbVerdict.value; render(); });
    lbType?.addEventListener('change', () => { filterType = lbType.value; render(); });
    lbSort?.addEventListener('change', () => {
      const [k, d] = lbSort.value.split(':');
      sortKey = k; sortDir = d;
      render();
    });
    const lbMinWr = document.getElementById('lb-min-wr');
    const lbActiveOnly = document.getElementById('lb-active-only');
    lbMinWr?.addEventListener('change', () => { filterMinWr = lbMinWr.value; render(); });
    lbActiveOnly?.addEventListener('change', () => { filterActiveOnly = lbActiveOnly.checked; render(); });

    // Clickable column headers for sorting
    document.querySelectorAll('#lb-table th[data-sort]').forEach(th => {
      th.classList.toggle('sort-active', th.dataset.sort === sortKey);
      th.addEventListener('click', () => {
        const key = th.dataset.sort;
        const isStr = th.dataset.sortType === 'str';
        if (sortKey === key) {
          sortDir = sortDir === 'desc' ? 'asc' : 'desc';
        } else {
          sortKey = key;
          sortDir = isStr ? 'asc' : 'desc'; // strings default A-Z, numbers default high-to-low
        }
        if (lbSort) lbSort.value = sortKey + ':' + sortDir;
        render();
      });
    });
  }

  render();
}

// ?? Tab switching ??
document.querySelectorAll('.tab-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    btn.classList.add('active');
    el('tab-' + btn.dataset.tab).classList.add('active');
  });
});

// ?? Filter events ??
function onFilterChange() { renderSummary(); renderPicks(); renderVerifiedAlpha(); syncSpAssetBarWithGlobal(); loadSmartPicks(); }
function syncSpAssetBarWithGlobal() {
  var globalVal = (document.getElementById('f-asset') || {}).value || '';
  _spAssetFilter = globalVal.toUpperCase();
  document.querySelectorAll('.sp-asset-btn').forEach(function(btn) {
    var btnAsset = (btn.getAttribute('data-sp-asset') || '').toUpperCase();
    if (btnAsset === _spAssetFilter) btn.classList.add('sp-asset-active');
    else btn.classList.remove('sp-asset-active');
  });
}
['f-asset', 'f-system', 'f-status', 'f-dir', 'f-pnl', 'f-conf', 'f-age', 'f-tp-rem', 'f-sort', 'f-conflicts', 'f-timeframe'].forEach(id => {
  el(id).addEventListener('change', onFilterChange);
});
el('f-search').addEventListener('input', onFilterChange);

const _smartPickState = { active: false, keySet: null, liveRows: [], rowMap: null, raw: null };

function smartPickKey(pick) {
  var dir = (pick.direction || pick.signal_type || '').toUpperCase();
  // Normalize BUY/SELL to LONG/SHORT for matching
  if (dir === 'BUY') dir = 'LONG';
  if (dir === 'SELL') dir = 'SHORT';
  return [
    (pick.symbol || '').toUpperCase(),
    dir,
    pick.strategy || ''
  ].join('|');
}

function smartPickLooseKey(pick) {
  var dir = (pick.direction || pick.signal_type || '').toUpperCase();
  if (dir === 'BUY') dir = 'LONG';
  if (dir === 'SELL') dir = 'SHORT';
  return (pick.symbol || '').toUpperCase() + '|' + dir;
}

function smartPickNum(v, fallback) {
  var n = parseFloat(v);
  return Number.isFinite(n) ? n : (fallback == null ? 0 : fallback);
}

function resolveLiveSmartPicks(data) {
  const rawPicks = (data && data.picks) || [];
  const active = (((window.DASHBOARD_DATA || {}).picks || {}).active) || [];
  const activeMap = new Map();
  const activeLooseMap = new Map();
  active.forEach(function(p) {
    activeMap.set(smartPickKey(p), p);
    // Loose map: symbol+direction only (ignores strategy name differences)
    var lk = smartPickLooseKey(p);
    if (!activeLooseMap.has(lk)) activeLooseMap.set(lk, p);
  });

  const liveRows = [];
  const staleRows = [];
  rawPicks.forEach(function(sp) {
    var ap = activeMap.get(smartPickKey(sp));
    // Fallback: try loose match (symbol+direction) if exact key fails
    if (!ap) ap = activeLooseMap.get(smartPickLooseKey(sp));
    if (!ap) {
      staleRows.push(sp);
      return;
    }
    const merged = Object.assign({}, sp, ap);
    merged.smart_score = smartPickNum(sp.smart_score, smartPickNum(merged.smart_score, 0));
    merged.validated_score = sp.validated_score != null ? smartPickNum(sp.validated_score, null) : (ap.score != null ? smartPickNum(ap.score, null) : null);
    merged.score = ap.score != null ? smartPickNum(ap.score, 0) : (merged.validated_score != null ? smartPickNum(merged.validated_score, 0) : smartPickNum(merged.score, 0));
    merged.entry = smartPickNum(ap.entry_price || ap.entry || sp.entry, 0);
    merged.tp = smartPickNum(ap.take_profit || ap.tp || sp.tp, 0);
    merged.sl = smartPickNum(ap.stop_loss || ap.sl || sp.sl, 0);
    merged.live = smartPickNum(ap.current_price || ap.last_price || sp.live, 0);
    merged.pnl_pct = ap.pnl_pct != null ? smartPickNum(ap.pnl_pct, 0) : smartPickNum(sp.pnl_pct, 0);
    merged.age_hours = ap.age_hours != null ? smartPickNum(ap.age_hours, 999) : smartPickNum(sp.age_hours, 999);
    merged.tp_remaining_pct = ap.tp_remaining_pct != null ? smartPickNum(ap.tp_remaining_pct, 0) : smartPickNum(sp.tp_remaining_pct, 0);
    merged.explanation = sp.explanation || merged.explanation || '';
    merged.risk_note = sp.risk_note || merged.risk_note || '';
    merged.tier = sp.tier || merged.tier || '';
    merged.regime = sp.regime || merged.regime || '';
    merged.rr = sp.rr != null ? smartPickNum(sp.rr, 0) : smartPickNum(merged.rr, 0);
    liveRows.push(merged);
  });

  liveRows.sort(function(a, b) {
    const sa = parseFloat(a.smart_score || 0);
    const sb = parseFloat(b.smart_score || 0);
    if (sb !== sa) return sb - sa;
    return (parseFloat(a.age_hours || 999) - parseFloat(b.age_hours || 999));
  });

  return { liveRows: liveRows, staleRows: staleRows, rowMap: new Map(liveRows.map(function(p) { return [smartPickKey(p), p]; })) };
}

// ?? Smart Picks button ??
function applySmartPicks() {
  resetPickFilters();
  var data = getEmbeddedSmartPicksFeed();
  if (!data) {
    _smartPickState.active = false;
    _smartPickState.keySet = null;
    _smartPickState.rowMap = null;
    return;
  }

  var resolved = resolveLiveSmartPicks(data);
  _smartPickState.active = true;
  _smartPickState.raw = data;
  _smartPickState.liveRows = resolved.liveRows;
  _smartPickState.rowMap = resolved.rowMap;
  // Include both exact and loose keys so matchFilter finds picks regardless of strategy name
  var spKeyArr = resolved.liveRows.map(smartPickKey).concat(resolved.liveRows.map(smartPickLooseKey));
  _smartPickState.keySet = new Set(spKeyArr);

  var assetEl = document.getElementById('f-asset');
  if (assetEl) assetEl.value = '';  // Show all asset classes (not just crypto)
  var dirEl = document.getElementById('f-dir');
  if (dirEl) dirEl.value = '';
  var ageEl = document.getElementById('f-age');
  if (ageEl) ageEl.value = '';
  var sortEl = document.getElementById('f-sort');
  if (sortEl) sortEl.value = 'smart_score_desc';
  var scoreTierEl = document.getElementById('f-score-tier');
  if (scoreTierEl) scoreTierEl.value = '';
  var hnp = document.getElementById('f-hide-no-price');
  if (hnp) hnp.checked = true;

  if (typeof onFilterChange === 'function') onFilterChange();

  var toast = document.createElement('div');
  toast.style.cssText = 'position:fixed;top:20px;right:20px;background:linear-gradient(135deg,#f59e0b,#ef4444);color:#fff;padding:12px 20px;border-radius:8px;font-weight:700;z-index:9999;font-size:14px;box-shadow:0 4px 12px rgba(0,0,0,0.3)';
  toast.textContent = '\u{1F9E0} Smart Picks: showing ' + resolved.liveRows.length + ' live curated picks in Active Picks' + (resolved.staleRows.length ? ' (' + resolved.staleRows.length + ' stale hidden)' : '');
  document.body.appendChild(toast);
  setTimeout(function() { toast.remove(); }, 4000);
}

function renderVerifiedAlpha() {
  var container = document.getElementById('tab-verifiedalpha');
  if (!container) return;

  var f = typeof getFilters === 'function' ? getFilters() : {};
  var scoreTier = (el('f-score-tier') || {}).value || '';
  var activeRows = getBaseVisibleActivePicks({ showTpHits: window._showTpHitPicks === true }).filter(function(p) { return matchFilter(p, f); });
  var closedRows = getBaseVisibleClosedPicks().filter(function(p) { return matchFilter(p, f); });
  var smartRows = (D.picks?.smart_picks || []).filter(function(p) { return matchFilter(p, f); });

  if (!window._showAllPicks && trustBookNarrowed()) {
    var provenOnly = function(p) {
      var t = getTrustTier(p);
      return t.tier === 'PROVEN' || t.tier === 'DEVELOPING';
    };
    activeRows = activeRows.filter(provenOnly);
    closedRows = closedRows.filter(provenOnly);
    smartRows = smartRows.filter(provenOnly);
  }
  if (window._scoreGateFilter) {
    activeRows = activeRows.filter(function(p) { return (p.score || 0) >= 24; });
    closedRows = closedRows.filter(function(p) { return (p.score || 0) >= 24; });
    smartRows = smartRows.filter(function(p) { return (p.score || 0) >= 24; });
  }
  if (scoreTier === 'noise') {
    activeRows = activeRows.filter(function(p) { return (p.score || 0) < 30; });
    closedRows = closedRows.filter(function(p) { return (p.score || 0) < 30; });
    smartRows = smartRows.filter(function(p) { return (p.score || 0) < 30; });
  } else if (scoreTier === 'paper') {
    activeRows = activeRows.filter(function(p) { var s = p.score || 0; return s >= 30 && s < 50; });
    closedRows = closedRows.filter(function(p) { var s = p.score || 0; return s >= 30 && s < 50; });
    smartRows = smartRows.filter(function(p) { var s = p.score || 0; return s >= 30 && s < 50; });
  } else if (scoreTier === 'trade') {
    activeRows = activeRows.filter(function(p) { return (p.score || 0) >= 50; });
    closedRows = closedRows.filter(function(p) { return (p.score || 0) >= 50; });
    smartRows = smartRows.filter(function(p) { return (p.score || 0) >= 50; });
  } else if (scoreTier === 'conviction') {
    activeRows = activeRows.filter(function(p) { return (p.score || 0) >= 70; });
    closedRows = closedRows.filter(function(p) { return (p.score || 0) >= 70; });
    smartRows = smartRows.filter(function(p) { return (p.score || 0) >= 70; });
  }

  activeRows = activeRows.filter(isVerifiedAlphaPick);
  closedRows = closedRows.filter(isVerifiedAlphaPick);
  smartRows = smartRows.filter(isVerifiedAlphaPick);

  var summary = computeVerifiedAlphaSubset(activeRows, smartRows, closedRows);
  var sourceMixHtml = Object.entries(summary.source_mix || {}).map(function(entry) {
    return '<span style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;background:rgba(34,211,238,0.10);border:1px solid rgba(34,211,238,0.22);font-size:11px;color:#67e8f9">' + entry[0].replace(/_/g, ' ') + ': ' + entry[1] + '</span>';
  }).join('');

  var rows = activeRows.slice().sort(function(a, b) {
    if ((b.score || 0) !== (a.score || 0)) return (b.score || 0) - (a.score || 0);
    return (a.symbol || '').localeCompare(b.symbol || '');
  });

  function esc(text) {
    return String(text || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function fmtPrice(value) {
    var n = Number(value);
    if (!Number.isFinite(n) || n <= 0) return '-';
    if (n >= 1000) return '$' + n.toFixed(1);
    if (n >= 1) return '$' + n.toFixed(4);
    return '$' + n.toFixed(6);
  }

  var html = '';
  html += '<div style="padding:8px 0">';
  html += '<h2 style="margin-bottom:8px;color:#22d3ee">Verified Alpha <span style="font-size:12px;color:var(--text-dim);font-weight:400">Prediction markets + auditable pro-trader rows only</span></h2>';
  html += '<div style="background:rgba(34,211,238,0.08);border:1px solid rgba(34,211,238,0.28);border-radius:10px;padding:12px 14px;margin-bottom:14px;font-size:12px;color:#c9f9ff">';
  html += '<strong>Root-cause fix:</strong> this cohort is separated from the legacy all-systems headline so verified PM and audited copy sources can be judged on their own edge.<br>';
  html += esc(summary.status_note);
  html += '</div>';
  html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:14px">';
  html += '<div class="stat-card"><div class="label">Active Verified Rows</div><div class="value positive">' + (summary.active_count || 0) + '</div><div style="font-size:10px;color:var(--text-dim)">' + fmt(summary.active_share_pct || 0, 1) + '% of visible active book</div></div>';
  html += '<div class="stat-card"><div class="label">Smart Verified Rows</div><div class="value ' + ((summary.smart_count || 0) > 0 ? 'positive' : '') + '">' + (summary.smart_count || 0) + '</div><div style="font-size:10px;color:var(--text-dim)">' + fmt(summary.smart_share_pct || 0, 1) + '% of smart book</div></div>';
  html += '<div class="stat-card"><div class="label">Audited Source WR</div><div class="value ' + ((summary.audited.weighted_wr_pct || 0) >= 55 ? 'positive' : (summary.audited.weighted_wr_pct || 0) >= 50 ? '' : 'negative') + '">' + (summary.audited.weighted_wr_pct != null ? fmt(summary.audited.weighted_wr_pct) + '%' : 'N/A') + '</div><div style="font-size:10px;color:var(--text-dim)">' + (summary.audited.covered_active_picks || 0) + ' covered active rows</div></div>';
  html += '<div class="stat-card"><div class="label">Verified Realized WR</div><div class="value ' + ((summary.realized.win_rate || 0) >= 50 ? 'positive' : (summary.realized.win_rate != null ? 'negative' : '')) + '">' + (summary.realized.win_rate != null ? fmt(summary.realized.win_rate) + '%' : 'N/A') + '</div><div style="font-size:10px;color:var(--text-dim)">' + (summary.realized.trades || 0) + ' realized trades - ' + fmtPct(summary.realized.total_pnl_pct || 0) + '</div></div>';
  html += '</div>';

  if (sourceMixHtml) {
    html += '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px">' + sourceMixHtml + '</div>';
  }

  if (!rows.length) {
    html += '<div class="empty-state" style="margin-top:24px"><h3>No verified-alpha rows match the current filters</h3><p>Clear filters or wait for the next PM / auditable pro-trader refresh.</p></div>';
    html += '</div>';
    container.innerHTML = html;
    return;
  }

  html += '<div style="background:var(--card);border:1px solid var(--border);border-radius:10px;overflow:hidden">';
  html += '<table style="width:100%;border-collapse:collapse;font-size:12px">';
  html += '<thead><tr style="border-bottom:2px solid var(--border);text-align:left;color:var(--text-dim)">';
  html += '<th style="padding:8px 10px">Symbol</th><th style="padding:8px 10px">Dir</th><th style="padding:8px 10px">Score</th><th style="padding:8px 10px">Trust</th><th style="padding:8px 10px">Source</th><th style="padding:8px 10px">Strategy</th><th style="padding:8px 10px">Audited WR</th><th style="padding:8px 10px">Live PnL</th><th style="padding:8px 10px">Entry</th><th style="padding:8px 10px">TP</th><th style="padding:8px 10px">SL</th><th style="padding:8px 10px">Picked (EST)</th></tr></thead><tbody>';

  rows.forEach(function(p, idx) {
    var trust = getTrustTier(p);
    var audit = extractVerifiedAlphaAuditMeta(p);
    var auditedLabel = audit ? (fmt(audit.shrunk_wr_pct != null ? audit.shrunk_wr_pct : audit.wr_pct) + '% / n=' + (audit.sample_size || 0)) : '-';
    var dir = String(p.direction || p.signal_type || '').toUpperCase();
    var pnl = Number(p.pnl_pct || 0);
    var rowBg = idx % 2 === 0 ? 'background:rgba(255,255,255,0.02);' : '';
    html += '<tr style="border-bottom:1px solid var(--border);' + rowBg + '">';
    html += '<td style="padding:8px 10px;font-weight:700">' + esc(p.symbol || '?') + (smartRows.some(function(sp) { return (sp.id || '') === (p.id || ''); }) ? ' <span style="color:#f59e0b;font-size:10px">SMART</span>' : '') + '</td>';
    html += '<td style="padding:8px 10px;color:' + (dir === 'SHORT' ? '#ef4444' : '#22c55e') + ';font-weight:700">' + esc(dir || '?') + '</td>';
    html += '<td style="padding:8px 10px"><span style="background:rgba(34,211,238,0.12);color:#67e8f9;padding:2px 8px;border-radius:999px;font-weight:700">' + (p.score || 0) + '</span></td>';
    html += '<td style="padding:8px 10px;color:' + (trust.tier === 'PROVEN' ? '#22c55e' : trust.tier === 'DEVELOPING' ? '#60a5fa' : '#f59e0b') + '">' + esc(trust.tier || 'UNKNOWN') + '</td>';
    html += '<td style="padding:8px 10px;color:var(--text-bright)">' + esc(String(p.source_system || '').replace(/_/g, ' ')) + '</td>';
    html += '<td style="padding:8px 10px;max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="' + esc(p.strategy || '') + '">' + esc(p.strategy || '?') + '</td>';
    html += '<td style="padding:8px 10px;color:' + (audit && (audit.shrunk_wr_pct || audit.wr_pct) >= 55 ? '#22c55e' : '#f59e0b') + ';font-weight:600">' + auditedLabel + '</td>';
    html += '<td style="padding:8px 10px;color:' + (pnl >= 0 ? '#22c55e' : '#ef4444') + ';font-weight:600">' + (pnl >= 0 ? '+' : '') + fmt(pnl, 2) + '%</td>';
    html += '<td style="padding:8px 10px">' + fmtPrice(p.entry_price) + '</td>';
    html += '<td style="padding:8px 10px;color:#22c55e">' + fmtPrice(p.take_profit) + '</td>';
    html += '<td style="padding:8px 10px;color:#ef4444">' + fmtPrice(p.stop_loss) + '</td>';
    var _pickedRaw = p.timestamp || p.created_at || p.picked_at || p.entry_time || p.entry_date || p.pick_date || '';
    var _pickedEst = '-';
    if (_pickedRaw) {
      try {
        var _s = String(_pickedRaw).replace(' ', 'T');
        // Only append Z (UTC) when the ISO string lacks a timezone designator (Z, +HH:MM, -HH:MM)
        if (!/(Z|[+-]\d{2}:?\d{2})$/.test(_s)) { _s = _s + 'Z'; }
        var _dt = new Date(_s);
        if (!isNaN(_dt.getTime())) {
          _pickedEst = _dt.toLocaleString('en-US', { timeZone: 'America/New_York', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', hour12: true });
        }
      } catch(e) {}
    }
    html += '<td style="padding:8px 10px;color:var(--text-dim);font-size:11px;white-space:nowrap">' + esc(_pickedEst) + '</td>';
    html += '</tr>';
  });

  html += '</tbody></table></div></div>';
  container.innerHTML = html;
}

// ?? Smart Picks sort state ??
var _spSort = { key: 'smart_score', dir: 'desc' };
var _spPicksCache = null; // cached picks array for re-sorting
var _spStaleCache = null;
var _spDataCache = null;

function sortSmartPicks(key) {
  if (_spSort.key === key) {
    _spSort.dir = _spSort.dir === 'desc' ? 'asc' : 'desc';
  } else {
    _spSort.key = key;
    // Default direction per column type
    var descByDefault = ['smart_score','rr','pnl_pct','tp_remaining_pct','signal_time'];
    _spSort.dir = descByDefault.indexOf(key) !== -1 ? 'desc' : 'asc';
  }
  if (_spPicksCache) renderSmartPicksTable(_spPicksCache, _spStaleCache, _spDataCache);
}

function renderSmartPicksTable(picks, staleRows, data) {
  var container = document.getElementById('smart-picks-current');
  if (!container || !picks) return;
  _spPicksCache = picks;
  _spStaleCache = staleRows || [];
  _spDataCache = data || {};

  // Filter out picks with breached SL (price past stop-loss = should be closed)
  picks = picks.filter(function(p) {
    var entry = Number(p.entry) || Number(p.entry_price) || 0;
    var sl = Number(p.sl) || Number(p.stop_loss) || 0;
    var live = Number(p.live) || Number(p.current_price) || Number(p.last_price) || 0;
    var dir = String(p.direction || '').toUpperCase();
    if (entry <= 0 || sl <= 0 || live <= 0) return true; // keep if no data
    // Detect inverted SL (SL above entry for SHORT, below entry for LONG)
    if (dir === 'SHORT' && sl > entry) { p._sl_inverted = true; }
    if (dir === 'LONG' && sl < entry * 0.5) { p._sl_inverted = true; } // extremely wide
    // Check if SL breached
    if (dir === 'LONG' && live <= sl) return false;
    if (dir === 'SHORT' && live >= sl && sl > entry) return false; // inverted SL breached
    return true;
  });

  // Sort the picks
  var sorted = picks.slice();
  var sk = _spSort.key;
  var sd = _spSort.dir === 'asc' ? 1 : -1;
  var tierOrder = { 'SCALP': 3, 'SWING': 2, 'POSITION': 1 };
  sorted.sort(function(a, b) {
    var av, bv;
    if (sk === 'smart_score') { av = a.smart_score || 0; bv = b.smart_score || 0; }
    else if (sk === 'symbol') { av = (a.symbol || '').toUpperCase(); bv = (b.symbol || '').toUpperCase(); return av < bv ? -sd : av > bv ? sd : 0; }
    else if (sk === 'direction') { av = (a.direction || ''); bv = (b.direction || ''); return av < bv ? -sd : av > bv ? sd : 0; }
    else if (sk === 'tier') { av = tierOrder[a.tier] || 0; bv = tierOrder[b.tier] || 0; }
    else if (sk === 'rr') { av = a.rr || 0; bv = b.rr || 0; }
    else if (sk === 'pnl_pct') { av = a.pnl_pct || 0; bv = b.pnl_pct || 0; }
    else if (sk === 'tp_remaining_pct') { av = a.tp_remaining_pct || 0; bv = b.tp_remaining_pct || 0; }
    else if (sk === 'strategy') { av = (a.strategy || '').toUpperCase(); bv = (b.strategy || '').toUpperCase(); return av < bv ? -sd : av > bv ? sd : 0; }
    else if (sk === 'signal_time') {
      var at = a.signal_time || a.timestamp || a.generated_at || '';
      var bt = b.signal_time || b.timestamp || b.generated_at || '';
      av = at ? new Date(at).getTime() : 0; bv = bt ? new Date(bt).getTime() : 0;
    }
    else if (sk === 'entry') { av = a.entry || 0; bv = b.entry || 0; }
    else if (sk === 'tp') { av = a.tp || 0; bv = b.tp || 0; }
    else if (sk === 'sl') { av = a.sl || 0; bv = b.sl || 0; }
    else if (sk === 'live') { av = a.live || 0; bv = b.live || 0; }
    else { av = 0; bv = 0; }
    if (typeof av === 'number') return (av - bv) * sd;
    return 0;
  });

  function spSortTh(label, key, align) {
    var arrow = '';
    if (_spSort.key === key) arrow = ' <span style="font-size:9px">' + (_spSort.dir === 'asc' ? '\u25B2' : '\u25BC') + '</span>';
    return '<th style="padding:6px 4px;text-align:' + align + ';cursor:pointer;user-select:none;white-space:nowrap" onclick="sortSmartPicks(\'' + key + '\')">' + label + arrow + '</th>';
  }

  var html = '<table style="width:100%;border-collapse:collapse;font-size:11px">';
  html += '<thead><tr style="border-bottom:2px solid var(--border);color:var(--text-dim);text-align:right">';
  html += spSortTh('SCORE', 'smart_score', 'center');
  html += spSortTh('SYMBOL', 'symbol', 'left');
  html += spSortTh('DIR', 'direction', 'center');
  html += spSortTh('TIER', 'tier', 'center');
  html += spSortTh('ENTRY', 'entry', 'right');
  html += spSortTh('TP', 'tp', 'right');
  html += spSortTh('SL', 'sl', 'right');
  html += spSortTh('R:R', 'rr', 'center');
  html += spSortTh('LIVE', 'live', 'right');
  html += spSortTh('PnL%', 'pnl_pct', 'center');
  html += spSortTh('TO TP', 'tp_remaining_pct', 'center');
  html += spSortTh('STRATEGY', 'strategy', 'left');
  html += spSortTh('SIGNAL TIME (EST)', 'signal_time', 'left');
  html += '<th style="padding:6px 4px;text-align:left">WHY</th>';
  html += '</tr></thead><tbody>';

  sorted.forEach(function(p, i) {
    var pnlColor = (p.pnl_pct || 0) > 0 ? '#22c55e' : (p.pnl_pct || 0) < 0 ? '#ef4444' : 'var(--text-dim)';
    var smartColor = p.smart_score >= 70 ? '#22c55e' : p.smart_score >= 50 ? '#eab308' : '#ef4444';
    var tierColor = p.tier === 'SCALP' ? '#f59e0b' : p.tier === 'POSITION' ? '#8b5cf6' : '#3b82f6';
    var rr = p.rr || 0;
    var rrColor = rr >= 2 ? '#22c55e' : rr >= 1.5 ? '#eab308' : '#ef4444';
    var signalTime = '\u2014';
    if (p.signal_time || p.timestamp || p.generated_at) {
      try {
        var dt = new Date(p.signal_time || p.timestamp || p.generated_at);
        signalTime = dt.toLocaleString('en-US', {timeZone:'America/New_York', month:'short', day:'numeric', hour:'2-digit', minute:'2-digit', hour12:true});
      } catch(e) { signalTime = (p.age_hours || 0).toFixed(1) + 'h ago'; }
    } else {
      signalTime = (p.age_hours || 0).toFixed(1) + 'h ago';
    }
    function fmtPrice(v) {
      if (!v || v === 0) return '\u2014';
      if (v >= 1000) return '$' + v.toFixed(1);
      if (v >= 1) return '$' + v.toFixed(4);
      return '$' + v.toFixed(6);
    }
    html += '<tr style="border-bottom:1px solid var(--border);' + (i % 2 === 0 ? 'background:rgba(255,255,255,0.02)' : '') + '">';
    html += '<td style="padding:6px 4px;text-align:center"><span style="background:' + smartColor + '22;color:' + smartColor + ';padding:2px 8px;border-radius:12px;font-weight:700;font-size:11px">' + (p.smart_score || 0) + '</span></td>';
    html += '<td style="font-weight:600;text-align:left">' + (p.symbol || '?') + '</td>';
    html += '<td style="text-align:center"><span style="color:' + (p.direction === 'SHORT' ? '#ef4444' : '#22c55e') + ';font-weight:700">' + (p.direction || '?') + '</span></td>';
    html += '<td style="text-align:center"><span style="color:' + tierColor + ';font-size:9px;font-weight:600">' + (p.tier || '?') + '</span></td>';
    html += '<td style="text-align:right">' + fmtPrice(p.entry) + '</td>';
    html += '<td style="text-align:right;color:#22c55e">' + fmtPrice(p.tp) + '</td>';
    html += '<td style="text-align:right;color:#ef4444">' + fmtPrice(p.sl) + '</td>';
    html += '<td style="text-align:center;color:' + rrColor + ';font-weight:600">' + (rr > 0 ? rr.toFixed(1) + 'x' : '\u2014') + '</td>';
    html += '<td style="text-align:right;font-weight:600">' + fmtPrice(p.live) + '</td>';
    html += '<td style="text-align:center;color:' + pnlColor + ';font-weight:600">' + ((p.pnl_pct || 0) > 0 ? '+' : '') + (p.pnl_pct || 0).toFixed(2) + '%</td>';
    html += '<td style="text-align:center">' + (p.tp_remaining_pct || 0).toFixed(0) + '%</td>';
    html += '<td style="text-align:left;font-size:10px;max-width:120px;overflow:hidden;text-overflow:ellipsis" title="' + (p.strategy || '') + '">' + (p.strategy || '?').substring(0, 22) + '</td>';
    html += '<td style="text-align:left;font-size:10px;color:var(--text-dim)">' + signalTime + '</td>';
    html += '<td style="text-align:left;font-size:11px;max-width:280px;overflow:hidden;text-overflow:ellipsis;cursor:help;line-height:1.3" title="' + (p.explanation || '').replace(/"/g, '&quot;') + '">' + (p.explanation || '\u2014').substring(0, 60) + '</td>';
    html += '</tr>';
  });

  html += '</tbody></table>';
  if (staleRows && staleRows.length) {
    html += '<div style="margin-top:8px;font-size:10px;color:var(--text-dim)">Hidden from current tab: ' + staleRows.length + ' smart-pick rows no longer present in the live active-picks set.</div>';
  }
  html += '<div style="margin-top:8px;font-size:10px;color:var(--text-dim)">Excluded: ' + (data && data.excluded_reasons ? Object.entries(data.excluded_reasons).map(function(e) { return e[0] + ': ' + e[1]; }).join(' | ') : 'N/A') + '</div>';
  container.innerHTML = html;
}

// ?? Smart Picks asset class filter ??
var _spAssetFilter = '';

function filterSmartPicksByAsset(assetClass) {
  _spAssetFilter = (assetClass || '').toUpperCase();
  // Update button active states
  document.querySelectorAll('.sp-asset-btn').forEach(function(btn) {
    var btnAsset = (btn.getAttribute('data-sp-asset') || '').toUpperCase();
    if (btnAsset === _spAssetFilter) {
      btn.classList.add('sp-asset-active');
    } else {
      btn.classList.remove('sp-asset-active');
    }
  });
  // Sync with global f-asset filter if user explicitly picks from SP bar
  var globalAssetEl = document.getElementById('f-asset');
  if (globalAssetEl && globalAssetEl.value !== _spAssetFilter) {
    globalAssetEl.value = _spAssetFilter;
    if (typeof onFilterChange === 'function') onFilterChange();
  }
  // Re-render smart picks table with the filter applied
  loadSmartPicks();
}

function smartPickMatchesAssetFilter(pick, wantAsset) {
  if (!wantAsset) return true;
  if (typeof pickMatchesAssetFilter === 'function') return pickMatchesAssetFilter(pick, wantAsset);
  var ac = String(pick.asset_class || '').toUpperCase();
  return ac === wantAsset.toUpperCase();
}

// ?? Load Smart Picks data from JSON ??
function loadSmartPicks() {
  var container = document.getElementById('smart-picks-current');
  var histContainer = document.getElementById('smart-picks-history');
  var tsEl = document.getElementById('smart-picks-timestamp');
  var regimeInfo = document.getElementById('smart-picks-regime-info');
  var conflictCheck = document.getElementById('smart-picks-conflict-check');
  if (!container) return;
  var data = getEmbeddedSmartPicksFeed();
  if (!data) {
    container.innerHTML = '<div style="text-align:center;padding:40px;color:var(--text-dim)">Smart picks data is not embedded in this dashboard payload yet.</div>';
    return;
  }
  if (tsEl) {
    var rawTs = data.generated_at || data.updated_at || '';
    var dt = rawTs ? new Date(rawTs) : null;
    if (dt && !isNaN(dt.getTime())) {
      var ageMin = Math.round((Date.now() - dt.getTime()) / 60000);
      var label = dt.toLocaleString('en-US', {
        timeZone: 'America/Toronto',
        month: 'short',
        day: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        hour12: true,
        timeZoneName: 'short'
      });
      tsEl.textContent = 'Last updated: ' + label + (ageMin > 90 ? ' (' + ageMin + ' min old)' : '');
    } else {
      tsEl.textContent = 'Last updated: unavailable';
    }
  }
  if (regimeInfo) {
    regimeInfo.innerHTML = '<br>Current regime: <strong style="color:' + (data.regime === 'BEAR' ? '#ef4444' : '#22c55e') + '">' + (data.regime || 'UNKNOWN') + '</strong> | F&amp;G: ' + (data.fear_greed || '?') + ' | BTC: $' + (data.btc_price ? data.btc_price.toLocaleString() : '?');
  }

  var resolved = resolveLiveSmartPicks(data);
  _smartPickState.raw = data;
  _smartPickState.liveRows = resolved.liveRows;
  _smartPickState.rowMap = resolved.rowMap;
  var picks = resolved.liveRows.length ? resolved.liveRows : (data?.picks || []);

  // Low-count explanation banner: shows WHY count is low when it is.
  // Smart Picks gate = SMART_PICKS_MIN_SCORE (backend threshold, currently 60).
  // Most picks fall below this because penalty stacking pushes scores into 0-40 range.
  var lowBanner = document.getElementById('smart-picks-low-count-banner');
  if (lowBanner) {
    var smartCount = picks.length;
    var totalActive = (((window.DASHBOARD_DATA || {}).picks || {}).active || []).length;
    var _summary = (window.DASHBOARD_DATA || {}).smart_picks_snapshot_summary || {};
    var minScore = _summary.min_score || 60;
    if (smartCount <= 5 && totalActive >= 20) {
      lowBanner.style.display = 'block';
      lowBanner.innerHTML =
        '<strong style="color:#ef4444">\u26a0\ufe0f Why only ' + smartCount + ' Smart Pick' + (smartCount === 1 ? '' : 's') + '?</strong> ' +
        'Of ' + totalActive + ' active picks, only ' + smartCount + ' clear the backend <code style="background:rgba(0,0,0,0.3);padding:1px 5px;border-radius:3px;color:#fde68a">SMART_PICKS_MIN_SCORE=' + minScore + '</code> quality gate.' +
        '<br><span style="color:#fbbf24">Root cause:</span> penalty stacking (concentration -15, staleness -15 to -25, long_deadzone -12, inverse_long_trap -10, null-ml -20, etc.) pushes most picks into the 0-40 score range post-penalty. ' +
        'Approx distribution: 13 picks 0-10, 11 in 10-20, 20 in 20-30, 14 in 30-40, 9 in 40-50, 13 in 50-60, ' + smartCount + ' above ' + minScore + '.' +
        '<br><span style="color:#93c5fd">Fix in progress:</span> post-aggregation enrichment pass (commit 6d65abfa55) populates ml_composite_score on all picks, which will lift the null-ml -20 penalty for ~80 picks after next payload regen. ' +
        'Smart Picks count should recover to 15-25 once enrichment lands.' +
        '<br><span style="color:#cbd5e1;font-size:11px">Tip: Click <strong>\u{1F9E0} SMART PICKS</strong> on the Active Picks tab to see this same curated basket in context. Or use <strong>Show All Picks</strong> on Active Picks to see the full ' + totalActive + '-pick pool.</span>';
    } else {
      lowBanner.style.display = 'none';
    }
  }
  if (conflictCheck) {
    var active = (((window.DASHBOARD_DATA || {}).picks || {}).active) || [];
    var bestRows = active.filter(function(p) {
      var entry = smartPickNum(p.entry_price, 0);
      var age = smartPickNum(p.age_hours, 999);
      var status = String(p._resolved_live || p.status || p.outcome || '').toUpperCase();
      if (typeof isBlockedSystem === 'function' && isBlockedSystem(p.source_system)) return false;
      if (entry <= 0 || entry > 1000000) return false;
      if (status === 'TP_HIT' || status === 'SL_HIT') return false;
      return age <= 72;
    }).sort(function(a, b) {
      var as = smartPickNum(a.score, 0);
      var bs = smartPickNum(b.score, 0);
      if (bs !== as) return bs - as;
      return smartPickNum(a.age_hours, 999) - smartPickNum(b.age_hours, 999);
    }).slice(0, 15);
    var smartAvgPnl = picks.length ? picks.reduce(function(acc, p) { return acc + smartPickNum(p.pnl_pct, 0); }, 0) / picks.length : 0;
    var bestAvgPnl = bestRows.length ? bestRows.reduce(function(acc, p) { return acc + smartPickNum(p.pnl_pct, 0); }, 0) / bestRows.length : 0;
    var smartAvgScore = picks.length ? picks.reduce(function(acc, p) { return acc + smartPickNum(p.validated_score, smartPickNum(p.smart_score, 0)); }, 0) / picks.length : 0;
    var bestAvgScore = bestRows.length ? bestRows.reduce(function(acc, p) { return acc + smartPickNum(p.score, 0); }, 0) / bestRows.length : 0;
    var smartPos = picks.filter(function(p) { return smartPickNum(p.pnl_pct, 0) > 0; }).length;
    var bestPos = bestRows.filter(function(p) { return smartPickNum(p.pnl_pct, 0) > 0; }).length;
    var leader = smartAvgPnl > bestAvgPnl
      ? 'Smart Picks are leading on this live snapshot.'
      : smartAvgPnl < bestAvgPnl
        ? 'The Best Score preset is leading on this live snapshot.'
        : 'Both baskets are flat on this live snapshot.';
    conflictCheck.style.display = 'block';
    conflictCheck.innerHTML =
      '<strong style="color:#93c5fd">Conflict Check:</strong> these are different baskets. ' +
      'Smart Picks = curated backend. Best Score = dashboard-score preset.<br>' +
      '<div style="display:flex;gap:12px;flex-wrap:wrap;margin-top:8px">' +
        '<div style="flex:1;min-width:220px;background:rgba(245,158,11,0.08);border:1px solid rgba(245,158,11,0.22);border-radius:8px;padding:8px 10px">' +
          '<div style="font-size:10px;color:#fcd34d;text-transform:uppercase;cursor:help" title="Smart Picks Live Basket: Top picks selected by the backend AI engine (ml_composite ranking). These are the validated, highest-conviction picks. Embedded from the same dashboard payload as the rest of /audit.">Smart Picks Live Basket' +
            (function() {
              var spTs = data.generated_at || data.updated_at || '';
              if (spTs) {
                var spDt = new Date(spTs);
                if (!isNaN(spDt.getTime())) {
                  var estLabel = spDt.toLocaleString('en-US', { timeZone: 'America/New_York', month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: true, timeZoneName: 'short' });
                  return ' <span style="font-size:9px;color:var(--text-dim);font-weight:400;text-transform:none;margin-left:6px" title="Basket symbols: ' + picks.map(function(p) { return p.symbol || ''; }).filter(Boolean).join(', ') + '">(' + estLabel + ')</span>';
                }
              }
              return '';
            })() +
          '</div>' +
          '<div style="font-size:13px;font-weight:700;color:' + (smartAvgPnl >= 0 ? '#22c55e' : '#ef4444') + '">Avg live PnL ' + (smartAvgPnl >= 0 ? '+' : '') + smartAvgPnl.toFixed(2) + '%</div>' +
          '<div style="font-size:11px;color:var(--text-dim)">' + smartPos + '/' + picks.length + ' green | avg validated score ' + smartAvgScore.toFixed(1) + '</div>' +
        '</div>' +
        '<div style="flex:1;min-width:220px;background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.20);border-radius:8px;padding:8px 10px">' +
          '<div style="font-size:10px;color:#fca5a5;text-transform:uppercase;cursor:help" title="Best Score Preset: Top 15 picks ranked by the dashboard&#39;s computed score (combines strategy track record, signal freshness, regime alignment, and consensus). Updated in real-time in your browser.">Best Score Preset</div>' +
          '<div style="font-size:13px;font-weight:700;color:' + (bestAvgPnl >= 0 ? '#22c55e' : '#ef4444') + '">Avg live PnL ' + (bestAvgPnl >= 0 ? '+' : '') + bestAvgPnl.toFixed(2) + '%</div>' +
          '<div style="font-size:11px;color:var(--text-dim)">' + bestPos + '/' + bestRows.length + ' green | avg dashboard score ' + bestAvgScore.toFixed(1) + '</div>' +
        '</div>' +
      '</div>' +
      '<div style="margin-top:8px;font-size:11px;color:var(--text-dim)">' + leader + ' Live PnL is noisy; use Smart Picks for the curated quality decision and Best Score as an exploratory shortlist.</div>';
  }
  // Apply asset class filter (from SP bar or synced global f-asset)
  var spAssetVal = _spAssetFilter || (document.getElementById('f-asset') || {}).value || '';
  var filteredStale = resolved.staleRows || [];
  if (spAssetVal) {
    picks = picks.filter(function(p) { return smartPickMatchesAssetFilter(p, spAssetVal); });
    filteredStale = filteredStale.filter(function(p) { return smartPickMatchesAssetFilter(p, spAssetVal); });
  }

  // Sync SP asset bar highlight with current filter
  document.querySelectorAll('.sp-asset-btn').forEach(function(btn) {
    var btnAsset = (btn.getAttribute('data-sp-asset') || '').toUpperCase();
    if (btnAsset === spAssetVal.toUpperCase()) {
      btn.classList.add('sp-asset-active');
    } else {
      btn.classList.remove('sp-asset-active');
    }
  });

  if (picks.length === 0) {
    container.innerHTML = '<div style="text-align:center;padding:40px;color:var(--text-dim)">' + (spAssetVal ? 'No smart picks match the <strong>' + spAssetVal + '</strong> asset class filter.' : 'No smart picks generated yet. Engine runs every scan cycle (~15 min).') + '</div>';
    return;
  }

  renderSmartPicksTable(picks, filteredStale, data);
}

// Auto-load smart picks when tab is clicked
document.addEventListener('click', function(e) {
  if (e.target && e.target.dataset && e.target.dataset.tab === 'smartpicks') {
    loadSmartPicks();
  } else if (e.target && e.target.dataset && e.target.dataset.tab === 'verifiedalpha') {
    renderVerifiedAlpha();
  }
});

// ?? Refresh button ??
el('btn-refresh').addEventListener('click', () => {
  el('btn-refresh').textContent = 'Refreshing...';
  el('btn-refresh').disabled = true;
  // Bust cache and reload
  setTimeout(() => location.reload(true), 200);
});

// ?? Best Picks preset - show highest trust-tier-weighted scores ??
el('btn-best-fresh').addEventListener('click', () => {
  resetPickFilters();
  // Clear all filters - let trust tier scoring do the heavy lifting
  el('f-sort').value = 'score_desc';
  // Only apply light filters: age <= 48h (stale picks are useless)
  el('f-age').value = '48';
  // Switch to Active Picks tab
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
  document.querySelector('[data-tab="active"]').classList.add('active');
  el('tab-active').classList.add('active');
  renderSummary();
  renderPicks();
  renderVerifiedAlpha();
});

// ?? In Profit preset - currently profitable picks ??
el('btn-strong-picks').addEventListener('click', () => {
  const allPicks = D.picks?.active || [];
  // Clear all filters first
  resetPickFilters();
  el('f-pnl').value = 'pos';
  el('f-sort').value = 'pnl_pct_desc';
  // If no profitable picks, show all sorted by PnL descending
  const profitCount = allPicks.filter(p => (p.pnl_pct || 0) > 0).length;
  if (profitCount === 0) {
    el('f-pnl').value = '';
  }
  // Switch to Active Picks tab
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
  document.querySelector('[data-tab="active"]').classList.add('active');
  el('tab-active').classList.add('active');
  renderSummary();
  renderPicks();
  renderVerifiedAlpha();
});

// ?? Proven Picks preset - only picks from PROVEN systems ??
el('btn-proven-picks').addEventListener('click', () => {
  // Clear all filters first
  resetPickFilters();
  el('f-sort').value = 'score_desc';
  el('f-age').value = '48';
  // Set a custom proven-only flag
  window._provenOnlyFilter = true;
  syncTrustBookUi();
  // Switch to Active Picks tab
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
  document.querySelector('[data-tab="active"]').classList.add('active');
  el('tab-active').classList.add('active');
  renderSummary();
  renderPicks();
  renderVerifiedAlpha();
});

(function(){var _btnTB = el('btn-trust-book-toggle'); if (_btnTB) _btnTB.addEventListener('click', function() {
  if (trustBookNarrowed()) {
    window._hfTrustBook = false;
    window._provenOnlyFilter = false;
  } else {
    window._hfTrustBook = true;
  }
  syncTrustBookUi();
  renderSummary();
  renderPicks();
  renderVerifiedAlpha();
});})();

// Verified Alpha preset - only verified PM / audited pro-trader rows ??
el('btn-verified-alpha').addEventListener('click', () => {
  resetPickFilters();
  el('f-sort').value = 'score_desc';
  window._verifiedAlphaFilter = true;
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
  document.querySelector('[data-tab="active"]').classList.add('active');
  el('tab-active').classList.add('active');
  renderSummary();
  renderPicks();
  renderVerifiedAlpha();
});

// Xiaomi Mimo entry-time QC — no live PnL in filter rules (see button title tooltip)
var _btnMimo = el('btn-xiaomi-mimo-entry');
if (_btnMimo) _btnMimo.addEventListener('click', () => {
  resetPickFilters();
  el('f-asset').value = 'CRYPTO';
  el('f-sort').value = 'score_desc';
  window._xiaomiMimoEntryFilter = true;
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
  document.querySelector('[data-tab="active"]').classList.add('active');
  el('tab-active').classList.add('active');
  renderSummary();
  renderPicks();
  renderVerifiedAlpha();
});

// HIGH CONVICTION — manifest of validated per-asset-class edges (MERCURYPROMPT.md 2026-04-14).
// This is the source of truth for both the filter and the explainer panel.
function hcEdgeManifest() {
  // Read thresholds from the same config source as passesValidatedEdgePerClass + hc_filter.js
  var _p = typeof getHcGateParams === 'function' ? getHcGateParams() : (typeof HC_GATE_PARAMS_EMBEDDED !== 'undefined' ? HC_GATE_PARAMS_EMBEDDED : {});
  var cryptoWR  = Number(_p.forwardWRMinPctCrypto) || 45;
  var cryptoSc  = Number(_p.scoreFloorCrypto) || 55;
  var eqWR      = Number(_p.forwardWRMinPctEquity) || 55;
  var eqSc      = Number(_p.scoreFloorEquity) || 50;
  var fxWR      = Number(_p.forwardWRMinPctForex) || 55;
  var fxRelaxed = Number(_p.forexRelaxedWRMinPct) || 50;
  var fxSc      = Number(_p.scoreFloorForex) || 40;
  return [
    { cls: 'CRYPTO',    status: 'edge',    label: 'FWD WR &#x2265; ' + cryptoWR + '% + Score &#x2265; ' + cryptoSc + ' + Trust &#x2265; 3',  stat: 'WR 60.3% on N=562 (+9.7pp lift)',  note: '2026-04-15: FWD+Score combo gate lifts WR from ~41% to 60%. Thresholds read from config.' },
    { cls: 'EQUITY',    status: 'edge',    label: 'FWD WR &#x2265; ' + eqWR + '% + Score &#x2265; ' + eqSc + ' + Trust &#x2265; 3',  stat: 'WR 68.1% on N=72 (+29.0pp lift)',  note: '2026-04-15: FWD WR gate isolates 69% WR cohort. Thresholds read from config.' },
    { cls: 'FOREX',     status: 'edge',    label: 'FWD WR &#x2265; ' + fxWR + '% (' + fxRelaxed + '% if N&lt;20) + Score &#x2265; ' + fxSc,  stat: 'WR 65.8% on N=73 (+17.8pp lift, small sample)',  note: '2026-04-15: Raising FWD 50->55% + Score>=40 jumps WR from 51% to 71%. Thresholds read from config.' },
    { cls: 'COMMODITY', status: 'weak',    label: 'Trust &#x2265; 3',                              stat: 'PF 1.28 on n=273',  note: 'Inconclusive — tradeable but not gated to conviction. CI straddles 1.0.' },
    { cls: 'BOND',      status: 'nodata',  label: 'No validated filter',                           stat: 'n=8',                note: 'Insufficient sample size. Scanner now emitting after 2026-04-14 BOND_SYMBOLS fix — needs weeks to accumulate n&#x2265;30.' },
    { cls: 'ETF',       status: 'dead',    label: 'No validated filter',                           stat: 'PF 0.28 on n=19',   note: 'Dead per production data. MIMO rescue strategies failed real-data backtest (v2 harness 2026-04-14).' },
    { cls: 'FUTURES',   status: 'dead',    label: 'No validated filter',                           stat: 'WR 5.9% on n=17',   note: 'Dead per production data. MIMO rescue strategies failed real-data backtest (v2 harness 2026-04-14).' },
  ];
}

// Per-asset-class validated-edge gate. Returns true only for picks in a class
// where MERCURYPROMPT.md has a statistically verified edge AND this specific
// pick satisfies that edge's filter. Classes marked 'weak', 'nodata', or 'dead'
// are rejected because they cannot be traded with conviction yet.
function passesValidatedEdgePerClass(p) {
  if (!p) return false;
  var ac = String(p.asset_class || p.asset_class_type || '').toUpperCase();
  if (ac === 'STOCKS' || ac === 'PENNY_STOCK' || ac === 'EQUITIES') ac = 'EQUITY';
  if (ac === 'COMMODITIES') ac = 'COMMODITY';
  if (ac === 'BONDS') ac = 'BOND';
  if (!ac) ac = 'CRYPTO';
  var score = Number(p.score || 0);
  var trust = Number(p.trust_score || p.trust_score_1 || 0);
  var fwdWr = Number(p.strat_fwd_wr || p.forward_wr || 0);
  if (fwdWr > 1.5) fwdWr = fwdWr / 100;
  // All thresholds read from HC_GATE_PARAMS_EMBEDDED / hc_gate_params.json for consistency with hc_filter.js
  var _hcP = typeof getHcGateParams === 'function' ? getHcGateParams() : (typeof HC_GATE_PARAMS_EMBEDDED !== 'undefined' ? HC_GATE_PARAMS_EMBEDDED : {});
  var cryptoFwdWr = (Number(_hcP.forwardWRMinPctCrypto) || 45) / 100;
  var cryptoScore = Number(_hcP.scoreFloorCrypto) || 55;
  var eqFwdWr = (Number(_hcP.forwardWRMinPctEquity) || 55) / 100;
  var eqScore = Number(_hcP.scoreFloorEquity) || 50;
  var fxScore = Number(_hcP.scoreFloorForex) || 40;
  if (ac === 'CRYPTO')    return fwdWr >= cryptoFwdWr && score >= cryptoScore && trust >= 3;  // 2026-04-15: FWD+Score combo lifts WR from ~41% to 60%
  if (ac === 'EQUITY')    return fwdWr >= eqFwdWr && score >= eqScore && trust >= 3;  // 2026-04-15: FWD WR gate isolates 69% WR cohort
  // FOREX auto-relax: if fwdN < 20 (small sample), relax FWD WR from 55% to 50%
  if (ac === 'FOREX') {
    var fwdN = parseInt(String(p.strat_fwd_trades != null ? p.strat_fwd_trades : p.forward_trades || 0), 10) || 0;
    var forexNormalWR = (Number(_hcP.forwardWRMinPctForex) || 55) / 100;
    var forexRelaxedWR = (Number(_hcP.forexRelaxedWRMinPct) || 50) / 100;
    var forexWRFloor = fwdN < 20 ? forexRelaxedWR : forexNormalWR;
    return fwdWr >= forexWRFloor && score >= fxScore;
  }
  // COMMODITY, BOND, ETF, FUTURES: reject from High Conviction view — either
  // weak (inconclusive), nodata, or dead. Shown in explainer so user knows why.
  return false;
}

function filterValidatedEdgePerClass(picks) {
  var out = [];
  for (var i = 0; i < picks.length; i++) {
    if (passesValidatedEdgePerClass(picks[i])) out.push(picks[i]);
  }
  return out;
}

// Composite: hc_filter.js shared gates AND per-class validated-edge gate.
// Invoked from the 4 render-path application points when _hcEdgeStrict is set.
function filterHcStrict(picks) {
  var base = filterHighConvictionOrdered(picks);
  return filterValidatedEdgePerClass(base);
}

function renderHcExplainer() {
  var host = document.getElementById('hc-explainer-classes');
  if (!host) return;
  var manifest = hcEdgeManifest();
  var html = '';
  for (var i = 0; i < manifest.length; i++) {
    var m = manifest[i];
    var color = m.status === 'edge' ? '#22c55e'
              : m.status === 'weak' ? '#fbbf24'
              : m.status === 'nodata' ? '#60a5fa'
              : '#f87171';
    var tag = m.status === 'edge' ? 'EDGE'
            : m.status === 'weak' ? 'WEAK'
            : m.status === 'nodata' ? 'NO DATA'
            : 'DEAD';
    html += '<div style="display:flex;flex-direction:column;gap:2px;padding:6px 8px;background:rgba(255,255,255,0.03);border-left:3px solid ' + color + ';border-radius:4px;">'
         + '<div style="display:flex;justify-content:space-between;align-items:center;">'
         + '<b style="color:' + color + ';font-size:12px;">' + m.cls + '</b>'
         + '<span style="color:' + color + ';font-size:10px;font-weight:700;letter-spacing:0.5px;">' + tag + '</span>'
         + '</div>'
         + '<div style="color:#e0e0e0;font-size:11px;">' + m.label + ' &mdash; <span style="color:#94a3b8;">' + m.stat + '</span></div>'
         + '<div style="color:#94a3b8;font-size:10px;font-style:italic;">' + m.note + '</div>'
         + '</div>';
  }
  host.innerHTML = html;
}

function showHcExplainer() {
  var panel = document.getElementById('hc-explainer-panel');
  if (!panel) return;
  renderHcExplainer();
  panel.style.display = 'block';
}

function hideHcExplainer() {
  var panel = document.getElementById('hc-explainer-panel');
  if (panel) panel.style.display = 'none';
}

// HIGH CONVICTION — two toolbar buttons share one handler (avoid duplicate id=getElementById dead button)
function applyHighConvictionPreset() {
  resetPickFilters();
  // All asset classes — passesHighConvictionPick() in hc_filter.js already applies
  // per-class trust / fwd_wr / tier rules (see docs/HIGH_CONVICTION_FILTER.md).
  // Additional _hcEdgeStrict flag applies the MERCURYPROMPT.md validated per-class
  // edge gate on top: hides COMMODITY/BOND/ETF/FUTURES since they have no
  // statistically verified edge yet.
  el('f-asset').value = '';
  el('f-sort').value = 'score_desc';
  window._convictionOnlyFilter = true;
  window._hcEdgeStrict = true;
  showHcExplainer();
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
  document.querySelector('[data-tab="active"]').classList.add('active');
  el('tab-active').classList.add('active');
  renderSummary();
  renderPicks();
  renderVerifiedAlpha();
  var eliteSymbols = ['DOTUSDT','SUIUSDT','LTCUSDT','XRPUSDT','NEARUSDT','LINKUSDT','ATOMUSDT','SOLUSDT','BNBUSDT','ADAUSDT','DOGEUSDT'];
  var eliteStrategies = ['fear_greed_contrarian','keltner','obv_support_divergence','drawdown_recovery_rsi'];
  setTimeout(function() {
    document.querySelectorAll('#tab-active .data-table tbody tr').forEach(function(row) {
      var symCell = row.querySelector('td:nth-child(2)');
      var stratCell = row.querySelector('td[data-field="strategy"]');
      var sym = (symCell ? symCell.textContent : '').trim().toUpperCase();
      var strat = (stratCell ? stratCell.textContent : '').toLowerCase();
      if (eliteSymbols.indexOf(sym) !== -1 && eliteStrategies.some(function(s) { return strat.indexOf(s) !== -1; })) {
        row.style.background = 'rgba(168,85,247,0.15)';
        row.style.outline = '2px solid rgba(168,85,247,0.6)';
      }
    });
  }, 150);
}
// Single HIGH CONVICTION button (duplicate removed)
var _btnConv = el('btn-conviction-picks');
if (_btnConv) _btnConv.addEventListener('click', applyHighConvictionPreset);
var _btnConvHero = el('btn-conviction-picks-hero');
if (_btnConvHero) _btnConvHero.addEventListener('click', applyHighConvictionPreset);
// Explainer close button + hide-on-clear wiring
var _btnHcExplainerClose = el('hc-explainer-close');
if (_btnHcExplainerClose) {
  _btnHcExplainerClose.addEventListener('click', function () {
    hideHcExplainer();
    window._hcEdgeStrict = false;
    window._convictionOnlyFilter = false;
    if (typeof renderPicks === 'function') renderPicks();
    if (typeof renderSummary === 'function') renderSummary();
  });
}
var _btnClearForHc = el('btn-clear-filters');
if (_btnClearForHc) {
  _btnClearForHc.addEventListener('click', function () {
    window._hcEdgeStrict = false;
    hideHcExplainer();
  });
}

// ?? TP HIT toggle - show/hide picks that already hit take profit ??
window._showTpHitPicks = false;
// Default _showAllPicks=true per user directive 2026-04-05: show the FULL candidate pool by
// default instead of only the ~33 gate-passed picks. Users can click "Hide Filtered" to narrow.
window._showAllPicks = (window._showAllPicks !== false);

// ?? Score Tier dropdown (v99.1): replaces 3 separate score buttons with data-backed tiers ??
window._scoreGateFilter = false;
window._tradeWorthyFilter = false;
window._leverageWorthyFilter = false;

// Score tier dropdown change handler
el('f-score-tier').addEventListener('change', () => {
  const tier = el('f-score-tier').value;
  const leverageLabel = el('score-tier-leverage-label');
  // Update leverage guidance label
  if (tier === 'conviction') {
    leverageLabel.innerHTML = '2x max - Kelly 0.69';
    leverageLabel.style.background = 'rgba(239,68,68,0.15)';
    leverageLabel.style.color = '#f87171';
    leverageLabel.style.borderColor = 'rgba(239,68,68,0.3)';
  } else if (tier === 'trade') {
    leverageLabel.innerHTML = '1x - No leverage';
    leverageLabel.style.background = 'rgba(34,197,94,0.15)';
    leverageLabel.style.color = '#22c55e';
    leverageLabel.style.borderColor = 'rgba(34,197,94,0.3)';
  } else if (tier === 'paper') {
    leverageLabel.innerHTML = 'Paper only - 35% WR';
    leverageLabel.style.background = 'rgba(245,158,11,0.15)';
    leverageLabel.style.color = '#f59e0b';
    leverageLabel.style.borderColor = 'rgba(245,158,11,0.3)';
  } else if (tier === 'noise') {
    leverageLabel.innerHTML = 'Do not trade - 19% WR';
    leverageLabel.style.background = 'rgba(239,68,68,0.15)';
    leverageLabel.style.color = '#ef4444';
    leverageLabel.style.borderColor = 'rgba(239,68,68,0.3)';
  } else {
    leverageLabel.innerHTML = 'All scores - no filter';
    leverageLabel.style.background = 'rgba(167,139,250,0.15)';
    leverageLabel.style.color = '#a78bfa';
    leverageLabel.style.borderColor = 'rgba(167,139,250,0.3)';
  }
  // Switch to Active Picks tab when filtering
  if (tier) {
    el('f-sort').value = 'score_desc';
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    document.querySelector('[data-tab="active"]').classList.add('active');
    el('tab-active').classList.add('active');
  }
  renderSummary();
  renderPicks();
});

// ?? WR Drill-Down Modal (v2 - age filter, strategy breakdown, includes flat trades) ??
window.showWrDrillDown = function() {
  const allClosed = (D.picks||{}).recent_closed || [];
  const active = (D.picks||{}).active || [];
  if (!allClosed.length) return;

  const ageFilters = [{label:'All',hours:0},{label:'\u2264 1h',hours:1},{label:'\u2264 2h',hours:2},{label:'\u2264 4h',hours:4},{label:'\u2264 12h',hours:12},{label:'\u2264 24h',hours:24},{label:'\u2264 48h',hours:48}];

  function getTradeAgeH(p) {
    const entry = p.timestamp || p.entry_date || '';
    const close = p.closed_at || p.resolved_at || '';
    if (!entry) return null;
    const eMs = new Date(entry).getTime(), cMs = close ? new Date(close).getTime() : Date.now();
    return (isNaN(eMs)||isNaN(cMs)) ? null : (cMs - eMs) / 3600000;
  }

  function buildStats(maxH) {
    const closed = maxH > 0 ? allClosed.filter(p => { const h = getTradeAgeH(p); return h !== null && h <= maxH; }) : allClosed;
    const overall = computeOutcomeStats(closed, { flatThreshold: FLAT_PNL_THRESHOLD });
    const wins = overall.wins;
    const losses = overall.losses;
    const flat = overall.flat;
    const resolved = overall.resolved;
    const wr = resolved > 0 ? overall.winRate.toFixed(1) : '0.0';
    const totalPnl = overall.totalPnl;
    const avgPnl = overall.expectancy.toFixed(2);

    const sysCounts = {};
    closed.forEach(p => {
      const sys = p.source_system || 'unknown';
      const strat = p.strategy || p.signal_type || 'default';
      if (!sysCounts[sys]) sysCounts[sys] = {wins:0,losses:0,flat:0,total:0,pnl:0,lastClosed:null,strategies:{}};
      sysCounts[sys].total++;
      const pnl = getResolvedTradePnl(p);
      sysCounts[sys].pnl += pnl;
      if (pnl > FLAT_PNL_THRESHOLD) sysCounts[sys].wins++;
      else if (pnl < -FLAT_PNL_THRESHOLD) sysCounts[sys].losses++;
      else sysCounts[sys].flat++;
      const ts = p.timestamp || p.closed_at || '';
      if (ts && (!sysCounts[sys].lastClosed || ts > sysCounts[sys].lastClosed)) sysCounts[sys].lastClosed = ts;
      if (!sysCounts[sys].strategies[strat]) sysCounts[sys].strategies[strat] = {wins:0,losses:0,flat:0,total:0,pnl:0};
      sysCounts[sys].strategies[strat].total++;
      sysCounts[sys].strategies[strat].pnl += pnl;
      if (pnl > FLAT_PNL_THRESHOLD) sysCounts[sys].strategies[strat].wins++;
      else if (pnl < -FLAT_PNL_THRESHOLD) sysCounts[sys].strategies[strat].losses++;
      else sysCounts[sys].strategies[strat].flat++;
    });
    active.forEach(p => {
      const sys = p.source_system || 'unknown';
      if (!sysCounts[sys]) sysCounts[sys] = {wins:0,losses:0,flat:0,total:0,pnl:0,lastClosed:null,strategies:{}};
      const ts = p.timestamp || '';
      if (!sysCounts[sys].lastActive || (ts && ts > sysCounts[sys].lastActive)) sysCounts[sys].lastActive = ts;
    });

    const monthCounts = {};
    closed.forEach(p => {
      const ts = p.timestamp || ''; if (!ts) return;
      const month = ts.substring(0,7);
      if (!monthCounts[month]) monthCounts[month] = {wins:0,losses:0,flat:0,total:0,pnl:0};
      monthCounts[month].total++;
      const pnl = getResolvedTradePnl(p);
      monthCounts[month].pnl += pnl;
      if (pnl > FLAT_PNL_THRESHOLD) monthCounts[month].wins++;
      else if (pnl < -FLAT_PNL_THRESHOLD) monthCounts[month].losses++;
      else monthCounts[month].flat++;
    });

    const tierDefs = [{label:'< 25 (noise)',lo:0,hi:25},{label:'25-29',lo:25,hi:30},{label:'30-49 (paper)',lo:30,hi:50},{label:'50-69 (trade)',lo:50,hi:70},{label:'70+ (conviction)',lo:70,hi:999}];
    const tierCounts = tierDefs.map(t=>({...t,wins:0,losses:0,flat:0,total:0,pnl:0}));
    closed.forEach(p => {
      const sc = parseFloat(p.score||0), pnl = getResolvedTradePnl(p);
      tierCounts.forEach(t => {
        if (sc >= t.lo && sc < t.hi) {
          t.total++;
          t.pnl += pnl;
          if (pnl > FLAT_PNL_THRESHOLD) t.wins++;
          else if (pnl < -FLAT_PNL_THRESHOLD) t.losses++;
          else t.flat++;
        }
      });
    });

    return {closed, wins, losses, flat, resolved, wr, totalPnl, avgPnl, sysCounts, monthCounts, tierCounts};
  }

  const fmtTs = (ts) => {
    if (!ts) return '<span style="color:#666">\u2014</span>';
    try { const d = new Date(ts); return isNaN(d) ? '<span style="color:#666">\u2014</span>' : d.toLocaleString('en-US',{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit',timeZone:'America/New_York'}).replace(',',''); } catch(e) { return '<span style="color:#666">\u2014</span>'; }
  };
  const thS = 'text-align:right;padding:6px;border-bottom:2px solid var(--border);cursor:pointer;user-select:none;white-space:nowrap';
  const thSL = 'text-align:left;padding:6px;border-bottom:2px solid var(--border);cursor:pointer;user-select:none;white-space:nowrap';
  const wrClr = v => v >= 60 ? '#22c55e' : v >= 50 ? '#fbbf24' : '#ef4444';
  const pnlClr = v => v >= 0 ? '#22c55e' : '#ef4444';

  // WR standard: wins(pnl>0) / resolved(pnl!=0), excludes zero-PnL and open trades
  function buildSysTable(sysCounts) {
    const arr = Object.entries(sysCounts).map(([sys,d]) => {
      const res = d.wins + d.losses;
      return {sys,...d, wr: res > 0 ? d.wins/res*100 : 0, avgPnl: (d.wins+d.losses+d.flat) > 0 ? d.pnl/(d.wins+d.losses+d.flat) : 0,
        stratArr: Object.entries(d.strategies||{}).map(([st,sd]) => { const sr = sd.wins + sd.losses; return {strat:st,...sd, wr:sr>0?sd.wins/sr*100:0, avgPnl:(sd.wins+sd.losses+sd.flat)>0?sd.pnl/(sd.wins+sd.losses+sd.flat):0}; }).sort((a,b)=>b.wr-a.wr)};
    }).sort((a,b) => b.wr - a.wr);
    let h = '<table style="width:100%;border-collapse:collapse;font-size:12px"><thead><tr>';
    h += '<th style="'+thSL+'" data-wrsort="sys">System / Strategy \u2195</th>';
    h += '<th style="'+thS+'" data-wrsort="resolved">Trades \u2195</th>';
    h += '<th style="'+thS+'" data-wrsort="wins">W</th><th style="'+thS+'" data-wrsort="losses">L</th><th style="'+thS+'" data-wrsort="flat">F</th>';
    h += '<th style="'+thS+'" data-wrsort="wr">WR % \u2195</th>';
    h += '<th style="'+thS+'" data-wrsort="avgPnl">Avg PnL \u2195</th>';
    h += '<th style="'+thS+'" data-wrsort="lastClosed">Last Closed \u2195</th>';
    h += '</tr></thead><tbody>';
    arr.forEach(d => {
      const res = d.wins + d.losses + d.flat;
      const hasS = d.stratArr.length > 1;
      const rid = 'wr-s-' + d.sys.replace(/[^a-zA-Z0-9]/g,'_');
      h += '<tr style="border-bottom:1px solid var(--border);cursor:'+(hasS?'pointer':'default')+'" '+(hasS?'onclick="var e=document.getElementById(\''+rid+'\');e.style.display=e.style.display===\'none\'?\'table-row-group\':\'none\';this.querySelector(\'.wr-arrow\').textContent=e.style.display===\'none\'?\'\u25B6\':\'\u25BC\'"':'')+'>';
      h += '<td style="padding:5px;color:var(--text);font-weight:600">'+(hasS?'<span class="wr-arrow" style="font-size:10px;color:var(--text-dim);margin-right:4px">\u25B6</span>':'')+d.sys.replace(/_/g,' ')+'</td>';
      h += '<td style="text-align:right;padding:5px">'+res+'</td>';
      h += '<td style="text-align:right;padding:5px;color:#22c55e">'+d.wins+'</td>';
      h += '<td style="text-align:right;padding:5px;color:#ef4444">'+d.losses+'</td>';
      h += '<td style="text-align:right;padding:5px;color:var(--text-dim)">'+d.flat+'</td>';
      h += '<td style="text-align:right;padding:5px;color:'+wrClr(d.wr)+';font-weight:700">'+Math.min(d.wr, 100).toFixed(1)+'%</td>';
      h += '<td style="text-align:right;padding:5px;color:'+pnlClr(d.avgPnl)+'">'+(d.avgPnl>=0?'+':'')+d.avgPnl.toFixed(2)+'%</td>';
      h += '<td style="text-align:right;padding:5px;font-size:11px;color:#9ca3af">'+fmtTs(d.lastClosed)+'</td></tr>';
      if (hasS) {
        h += '<tbody id="'+rid+'" style="display:none">';
        d.stratArr.forEach(st => {
          const sr = st.wins + st.losses + st.flat;
          h += '<tr style="border-bottom:1px solid rgba(255,255,255,0.04);background:rgba(255,255,255,0.02)">';
          h += '<td style="padding:4px 5px 4px 24px;color:var(--text-dim);font-size:11px">\u2514 '+st.strat.replace(/_/g,' ')+'</td>';
          h += '<td style="text-align:right;padding:4px 5px;font-size:11px">'+sr+'</td>';
          h += '<td style="text-align:right;padding:4px 5px;font-size:11px;color:#22c55e">'+st.wins+'</td>';
          h += '<td style="text-align:right;padding:4px 5px;font-size:11px;color:#ef4444">'+st.losses+'</td>';
          h += '<td style="text-align:right;padding:4px 5px;font-size:11px;color:var(--text-dim)">'+st.flat+'</td>';
          h += '<td style="text-align:right;padding:4px 5px;font-size:11px;color:'+wrClr(st.wr)+';font-weight:600">'+Math.min(st.wr, 100).toFixed(1)+'%</td>';
          h += '<td style="text-align:right;padding:4px 5px;font-size:11px;color:'+pnlClr(st.avgPnl)+'">'+(st.avgPnl>=0?'+':'')+st.avgPnl.toFixed(2)+'%</td>';
          h += '<td></td></tr>';
        });
        h += '</tbody>';
      }
    });
    h += '</tbody></table>';
    return h;
  }

  // WR standard: wins(pnl>0) / resolved(pnl!=0), excludes zero-PnL and open trades
  function buildMonthTable(mc) {
    const arr = Object.entries(mc).map(([m,d]) => { const r = d.wins + d.losses; const total = d.wins + d.losses + d.flat; return {month:m,...d, wr:r>0?d.wins/r*100:0, avgPnl:total>0?d.pnl/total:0}; }).sort((a,b)=>a.month.localeCompare(b.month));
    let h = '<table style="width:100%;border-collapse:collapse;font-size:12px"><thead><tr>';
    h += '<th style="'+thSL+'">Month</th><th style="'+thS+'">Trades</th><th style="'+thS+'">W</th><th style="'+thS+'">L</th><th style="'+thS+'">F</th><th style="'+thS+'">WR %</th><th style="'+thS+'">Avg PnL</th></tr></thead><tbody>';
    arr.forEach(d => { const r = d.wins + d.losses + d.flat; const cappedWr = Math.min(d.wr, 100); h += '<tr style="border-bottom:1px solid var(--border)"><td style="padding:5px;color:var(--text)">'+d.month+'</td><td style="text-align:right;padding:5px">'+r+'</td><td style="text-align:right;padding:5px;color:#22c55e">'+d.wins+'</td><td style="text-align:right;padding:5px;color:#ef4444">'+d.losses+'</td><td style="text-align:right;padding:5px;color:var(--text-dim)">'+d.flat+'</td><td style="text-align:right;padding:5px;color:'+wrClr(cappedWr)+';font-weight:700">'+cappedWr.toFixed(1)+'%</td><td style="text-align:right;padding:5px;color:'+pnlClr(d.avgPnl)+'">'+(d.avgPnl>=0?'+':'')+d.avgPnl.toFixed(2)+'%</td></tr>'; });
    h += '</tbody></table>';
    return h;
  }

  function buildTierTable(tc) {
    let h = '<table style="width:100%;border-collapse:collapse;font-size:12px"><thead><tr>';
    h += '<th style="'+thSL+'">Score Tier</th><th style="'+thS+'">Trades</th><th style="'+thS+'">W</th><th style="'+thS+'">L</th><th style="'+thS+'">F</th><th style="'+thS+'">WR %</th><th style="'+thS+'">Avg PnL</th><th style="'+thS+'">Leverage</th></tr></thead><tbody>';
    // WR standard: wins(pnl>0) / resolved(pnl!=0), excludes zero-PnL and open trades
    tc.forEach(t => { const total = t.wins + t.losses + t.flat; if(!total) return; const resolved = t.wins + t.losses; const wr=Math.min(resolved>0?t.wins/resolved*100:0, 100), ap=t.pnl/total; const lev=t.lo>=70?'2x max':t.lo>=50?'1x only':t.lo>=30?'Paper only':'Do not trade';
      h += '<tr style="border-bottom:1px solid var(--border)"><td style="padding:5px;color:var(--text)">'+t.label+'</td><td style="text-align:right;padding:5px">'+total+'</td><td style="text-align:right;padding:5px;color:#22c55e">'+t.wins+'</td><td style="text-align:right;padding:5px;color:#ef4444">'+t.losses+'</td><td style="text-align:right;padding:5px;color:var(--text-dim)">'+t.flat+'</td><td style="text-align:right;padding:5px;color:'+wrClr(wr)+';font-weight:700">'+wr.toFixed(1)+'%</td><td style="text-align:right;padding:5px;color:'+pnlClr(ap)+'">'+(ap>=0?'+':'')+ap.toFixed(2)+'%</td><td style="text-align:right;padding:5px;font-weight:600">'+lev+'</td></tr>'; });
    h += '</tbody></table>';
    return h;
  }

  function renderDD(maxH, modal) {
    const st = buildStats(maxH);
    const summaryNote = (D.summary||{}).total_closed_picks ? 'Showing recent '+st.closed.length.toLocaleString()+' of '+((D.summary||{}).total_closed_picks||0).toLocaleString()+' total closed trades. Full dataset WR: '+((D.summary||{}).overall_win_rate||'?')+'%' : '';
    const hdr = modal.querySelector('#wr-drill-header');
    hdr.innerHTML = '<div style="display:flex;gap:20px;align-items:center;flex-wrap:wrap;padding:12px;background:var(--card);border-radius:8px;border:1px solid var(--border)">'
      + '<div style="text-align:center"><div style="font-size:11px;color:var(--text-dim);text-transform:uppercase;letter-spacing:1px">Overall Win Rate</div><div style="font-size:32px;font-weight:800;color:'+wrClr(st.wr)+'">'+st.wr+'%</div></div>'
      + '<div style="text-align:center"><div style="font-size:11px;color:var(--text-dim);text-transform:uppercase;letter-spacing:1px">Avg PnL / Trade</div><div style="font-size:24px;font-weight:700;color:'+pnlClr(st.avgPnl)+'">'+(parseFloat(st.avgPnl)>=0?'+':'')+st.avgPnl+'%</div></div>'
      + '<div style="text-align:center"><div style="font-size:11px;color:var(--text-dim);text-transform:uppercase;letter-spacing:1px">Resolved Trades</div><div style="font-size:24px;font-weight:700;color:var(--text)">'+st.resolved.toLocaleString()+'</div></div>'
      + '<div style="text-align:center"><div style="font-size:11px;color:var(--text-dim);text-transform:uppercase;letter-spacing:1px">W / L / F</div><div style="font-size:20px;font-weight:700"><span style="color:#22c55e">'+st.wins+'</span> / <span style="color:#ef4444">'+st.losses+'</span> / <span style="color:var(--text-dim)">'+st.flat+'</span></div></div>'
      + '<div style="text-align:center"><div style="font-size:11px;color:var(--text-dim);text-transform:uppercase;letter-spacing:1px">Systems</div><div style="font-size:24px;font-weight:700;color:var(--text)">'+Object.keys(st.sysCounts).length+'</div></div>'
      + '</div>'
      + '<div style="font-size:10px;color:var(--text-dim);margin-top:4px">\ud83d\udcca <strong>Closed trades only</strong> \u2014 active/open positions are NOT included. WR and PnL reflect only trades that have hit TP, SL, or been manually closed.</div>'
      + '<div style="font-size:10px;color:var(--text-dim);margin-top:2px">Flat trades are counted in the denominator as wins / (wins + losses + flat).</div>'
      + (summaryNote ? '<div style="font-size:10px;color:var(--yellow);margin-top:2px">'+summaryNote+'</div>' : '')
      + (maxH > 0 ? '<div style="font-size:10px;color:var(--cyan);margin-top:2px">Filtered to trades held \u2264 '+maxH+'h</div>' : '');
    modal.querySelector('#wr-tab-system').innerHTML = buildSysTable(st.sysCounts);
    modal.querySelector('#wr-tab-month').innerHTML = buildMonthTable(st.monthCounts);
    modal.querySelector('#wr-tab-tier').innerHTML = buildTierTable(st.tierCounts);
  }

  const modal = document.createElement('div');
  modal.className = 'trade-modal-overlay active';
  let ageBtns = '<div style="display:flex;align-items:center;gap:6px;margin-bottom:12px;flex-wrap:wrap"><span style="font-size:11px;color:var(--text-dim);font-weight:600;margin-right:4px">Trade Age:</span>';
  ageFilters.forEach((af,i) => { ageBtns += '<button class="wr-age-btn" data-age="'+af.hours+'" style="padding:4px 10px;background:'+(i===0?'var(--cyan)':'var(--card)')+';color:'+(i===0?'#000':'var(--text-dim)')+';border:1px solid '+(i===0?'var(--cyan)':'var(--border)')+';border-radius:4px;cursor:pointer;font-size:11px;font-weight:600">'+af.label+'</button>'; });
  ageBtns += '</div>';
  const tbS = 'padding:6px 14px;background:var(--card);border-radius:6px;cursor:pointer;font-weight:700;font-size:12px';
  modal.innerHTML = '<div class="trade-modal" style="max-width:1100px">'
    + '<button class="trade-modal-close" onclick="this.closest(\'.trade-modal-overlay\').remove()">&times;</button>'
    + '<h3 style="color:var(--cyan);margin-bottom:4px">\ud83d\udcca Win Rate Drill-Down</h3>'
    + '<div id="wr-drill-header" style="margin-bottom:12px"></div>'
    + ageBtns
    + '<div style="display:flex;gap:8px;margin-bottom:16px;flex-wrap:wrap" id="wr-tab-btns">'
    + '<button class="wr-tab-btn" data-wrtab="system" style="'+tbS+';border:1px solid var(--cyan);color:var(--cyan);opacity:1">By System</button>'
    + '<button class="wr-tab-btn" data-wrtab="month" style="'+tbS+';border:1px solid var(--purple);color:var(--purple);opacity:0.5">By Month</button>'
    + '<button class="wr-tab-btn" data-wrtab="tier" style="'+tbS+';border:1px solid var(--yellow);color:var(--yellow);opacity:0.5">By Score Tier</button>'
    + '</div>'
    + '<div id="wr-tab-system" class="wr-tab-content" style="max-height:50vh;overflow-y:auto"></div>'
    + '<div id="wr-tab-month" class="wr-tab-content" style="display:none;max-height:50vh;overflow-y:auto"></div>'
    + '<div id="wr-tab-tier" class="wr-tab-content" style="display:none;max-height:50vh;overflow-y:auto"></div>'
    + '</div>';
  modal.querySelectorAll('.wr-age-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      modal.querySelectorAll('.wr-age-btn').forEach(b => { b.style.background='var(--card)'; b.style.color='var(--text-dim)'; b.style.borderColor='var(--border)'; });
      btn.style.background='var(--cyan)'; btn.style.color='#000'; btn.style.borderColor='var(--cyan)';
      renderDD(parseInt(btn.dataset.age), modal);
    });
  });
  modal.querySelectorAll('.wr-tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      modal.querySelectorAll('.wr-tab-content').forEach(e => e.style.display='none');
      modal.querySelector('#wr-tab-'+btn.dataset.wrtab).style.display='block';
      modal.querySelectorAll('.wr-tab-btn').forEach(b => b.style.opacity='0.5');
      btn.style.opacity='1';
    });
  });
  modal.addEventListener('click', e => { if (e.target === modal) modal.remove(); });
  document.body.appendChild(modal);
  renderDD(0, modal);
};

// ?? PnL Drill-Down Modal ??
window.showPnlDrillDown = function() {
  const allClosed = (D.picks||{}).recent_closed || [];
  const s = D.summary || {};
  const cm = s.clean_metrics || {};
  if (!allClosed.length) return;

  const capPnl = v => Math.max(-500, Math.min(500, parseFloat(v || 0)));
  const pnlClr = v => v >= 0 ? '#22c55e' : '#ef4444';
  const fmtP = v => (v >= 0 ? '+' : '') + v.toFixed(2) + '%';

  // Build sorted list of trades by PnL
  const resolved = allClosed.filter(p => !p.expired_no_pnl && parseFloat(p.pnl_pct || 0) !== 0);
  const sorted = resolved.map(p => ({
    symbol: p.symbol || '?',
    system: (p.source_system || 'unknown').replace(/_/g, ' '),
    strategy: p.strategy || p.signal_type || 'default',
    pnl: parseFloat(p.pnl_pct || 0),
    pnlCapped: capPnl(p.pnl_pct),
    timestamp: p.timestamp || '',
    direction: p.direction || p.side || '?',
    entry: p.entry_price || '?'
  })).sort((a, b) => b.pnl - a.pnl);

  const top5Win = sorted.filter(t => t.pnl > 0).slice(0, 5);
  const top5Loss = sorted.filter(t => t.pnl < 0).slice(-5).reverse();
  const top10 = [...top5Win, ...top5Loss];

  // Total PnL (500% capped, matching backend)
  const totalPnlCapped = resolved.reduce((s, p) => s + capPnl(p.pnl_pct), 0);
  const chronologicalResolved = resolved.slice().sort((a, b) => String(a.timestamp || '').localeCompare(String(b.timestamp || '')));
  let _prodEw = 1;
  chronologicalResolved.forEach(p => { const r = capPnl(p.pnl_pct) / 100; _prodEw *= 1 + r; });
  const compoundEwDrill = (_prodEw - 1) * 100;
  const top10Pnl = top10.reduce((s, t) => s + t.pnlCapped, 0);
  const top10PctOfTotal = totalPnlCapped !== 0 ? Math.abs(top10Pnl / totalPnlCapped * 100) : 0;

  // By-symbol aggregation
  const symMap = {};
  resolved.forEach(p => {
    const sym = p.symbol || '?';
    if (!symMap[sym]) symMap[sym] = { symbol: sym, pnl: 0, trades: 0 };
    symMap[sym].pnl += capPnl(p.pnl_pct);
    symMap[sym].trades++;
  });
  const symArr = Object.values(symMap).sort((a, b) => b.pnl - a.pnl);
  const top5Sym = symArr.slice(0, 5);
  const bot5Sym = symArr.slice(-5).reverse();

  // Toxic Asset Tags (v102: "Do It")
  const BLOCKED_SYMBOLS = new Set(['TRXUSDT','KATUSDT','KITEUSDT','RESOLVUSDT']);
  const isToxic = s => BLOCKED_SYMBOLS.has((s || '').toUpperCase());

  // Concentration: any single trade > 10% of total
  const concAlerts = sorted.filter(t => totalPnlCapped !== 0 && Math.abs(t.pnlCapped / totalPnlCapped * 100) > 10);

  const thS = 'text-align:right;padding:6px 8px;border-bottom:2px solid var(--border);white-space:nowrap;font-size:11px';
  const thSL = 'text-align:left;padding:6px 8px;border-bottom:2px solid var(--border);white-space:nowrap;font-size:11px';
  const tdS = 'text-align:right;padding:5px 8px;font-size:11px';
  const tdSL = 'text-align:left;padding:5px 8px;font-size:11px';

  function tradeRow(t) {
    const pctOfTotal = totalPnlCapped !== 0 ? (t.pnlCapped / totalPnlCapped * 100).toFixed(1) : '0.0';
    const flagged = Math.abs(parseFloat(pctOfTotal)) > 10;
    const toxic = isToxic(t.symbol);
    return '<tr style="border-bottom:1px solid var(--border);' + (toxic ? 'background:rgba(239,68,68,0.05)' : '') + '">'
      + '<td style="' + tdSL + ';' + (toxic ? 'color:#ef4444;font-weight:800' : '') + '">' + t.symbol + (toxic ? ' <span style="font-size:8px;background:#ef4444;color:#fff;padding:0 3px;border-radius:2px">TOXIC</span>' : '') + '</td>'
      + '<td style="' + tdSL + ';color:var(--text-dim);max-width:150px;overflow:hidden;text-overflow:ellipsis">' + t.system + '</td>'
      + '<td style="' + tdS + ';color:' + pnlClr(t.pnl) + ';font-weight:700">' + fmtP(t.pnl) + '</td>'
      + '<td style="' + tdS + ';color:' + pnlClr(t.pnlCapped) + '">' + fmtP(t.pnlCapped) + '</td>'
      + '<td style="' + tdS + (flagged || toxic ? ';color:#f59e0b;font-weight:700' : ';color:var(--text-dim)') + '">' + pctOfTotal + '%' + (flagged || toxic ? ' \u26a0' : '') + '</td>'
      + '<td style="' + tdS + ';color:var(--text-dim)">' + (t.timestamp ? t.timestamp.substring(0, 10) : '\u2014') + '</td>'
      + '</tr>';
  }

  function symRow(s) {
    const pctOfTotal = totalPnlCapped !== 0 ? (s.pnl / totalPnlCapped * 100).toFixed(1) : '0.0';
    const toxic = isToxic(s.symbol);
    const flagged = Math.abs(parseFloat(pctOfTotal)) > 25 || toxic;
    return '<tr style="border-bottom:1px solid var(--border);' + (toxic ? 'background:rgba(239,68,68,0.05)' : '') + '">'
      + '<td style="' + tdSL + ';font-weight:600;' + (toxic ? 'color:#ef4444' : '') + '">' + s.symbol + (toxic ? ' <span style="font-size:8px;background:#ef4444;color:#fff;padding:0 3px;border-radius:2px">TOXIC</span>' : '') + '</td>'
      + '<td style="' + tdS + '">' + s.trades + '</td>'
      + '<td style="' + tdS + ';color:' + pnlClr(s.pnl) + ';font-weight:700">' + fmtP(s.pnl) + '</td>'
      + '<td style="' + tdS + (flagged ? ';color:#f59e0b;font-weight:700' : ';color:var(--text-dim)') + '">' + pctOfTotal + '%' + (flagged ? ' \u26a0' : '') + '</td>'
      + '</tr>';
  }

  // Institutional metrics from clean_metrics
  const instRaw = cm.total_pnl_raw || totalPnlCapped;
  const instCapped = cm.total_pnl_capped;
  const instMedian = cm.median_trade_pnl;
  const instSharpe = cm.sharpe_per_trade;

  let h = '<div class="trade-modal" style="max-width:1000px">';
  h += '<button class="trade-modal-close" onclick="this.closest(\'.trade-modal-overlay\').remove()">&times;</button>';
  h += '<h3 style="color:var(--cyan);margin-bottom:12px">\ud83d\udcb0 Total PnL Drill-Down</h3>';

  // Summary header
  h += '<div style="display:flex;gap:16px;align-items:center;flex-wrap:wrap;padding:12px;background:var(--card);border-radius:8px;border:1px solid var(--border);margin-bottom:12px">';
  h += '<div style="text-align:center"><div style="font-size:10px;color:var(--text-dim);text-transform:uppercase;letter-spacing:1px">Raw Total (500% cap)</div><div style="font-size:28px;font-weight:800;color:' + pnlClr(totalPnlCapped) + '">' + fmtP(totalPnlCapped) + '</div></div>';
  if (typeof compoundEwDrill === 'number' && resolved.length) {
    h += '<div style="text-align:center"><div style="font-size:10px;color:var(--text-dim);text-transform:uppercase;letter-spacing:1px">EW Compound (chrono)</div><div style="font-size:24px;font-weight:800;color:' + pnlClr(compoundEwDrill) + '">' + fmtP(compoundEwDrill) + '</div><div style="font-size:9px;color:var(--text-dim)">Equal notional, \u00b1500 cap</div></div>';
  }
  if (cm.purged_pnl_raw != null) {
    h += '<div style="text-align:center"><div style="font-size:10px;color:var(--cyan);text-transform:uppercase;letter-spacing:1px;font-weight:700">Institutional Alpha</div><div style="font-size:28px;font-weight:800;color:' + pnlClr(cm.purged_pnl_raw) + '">' + fmtP(cm.purged_pnl_raw) + '</div><div style="font-size:9px;color:var(--text-dim)">Excl. TRX/KATUSDT/Mercury</div></div>';
  }
  if (typeof cm.purged_pnl_compounded_ew === 'number') {
    h += '<div style="text-align:center"><div style="font-size:10px;color:var(--cyan);text-transform:uppercase;letter-spacing:1px;opacity:0.9">Purged EW</div><div style="font-size:22px;font-weight:800;color:' + pnlClr(cm.purged_pnl_compounded_ew) + '">' + fmtP(cm.purged_pnl_compounded_ew) + '</div><div style="font-size:9px;color:var(--text-dim)">Raw pnl, chronological</div></div>';
  }
  if (instCapped != null) {
    h += '<div style="text-align:center"><div style="font-size:10px;color:var(--text-dim);text-transform:uppercase;letter-spacing:1px">Capped (10%)</div><div style="font-size:24px;font-weight:700;color:' + pnlClr(instCapped) + '">' + fmtP(instCapped) + '</div></div>';
  }
  if (instMedian != null) {
    h += '<div style="text-align:center"><div style="font-size:10px;color:var(--text-dim);text-transform:uppercase;letter-spacing:1px">Median Trade</div><div style="font-size:22px;font-weight:700;color:' + pnlClr(instMedian) + '">' + fmtP(instMedian) + '</div></div>';
  }
  h += '<div style="text-align:center"><div style="font-size:10px;color:var(--text-dim);text-transform:uppercase;letter-spacing:1px">Resolved</div><div style="font-size:22px;font-weight:700;color:var(--text)">' + resolved.length.toLocaleString() + '</div></div>';
  h += '</div>';

  // Warning banner
  const concWarn = cm.concentration_warning;
  if (concWarn) {
    h += '<div style="padding:10px 14px;background:rgba(245,158,11,0.15);border:1px solid rgba(245,158,11,0.4);border-radius:6px;margin-bottom:12px;font-size:12px;color:#f59e0b;font-weight:600">\u26a0 ' + concWarn + '</div>';
  }
  if (instCapped != null && instCapped < 0 && totalPnlCapped > 0) {
    h += '<div style="padding:10px 14px;background:rgba(239,68,68,0.15);border:1px solid rgba(239,68,68,0.4);border-radius:6px;margin-bottom:12px;font-size:12px;color:#ef4444;font-weight:600">\u26a0 MISLEADING PnL: With institutional 10% per-trade cap, total PnL flips from ' + fmtP(totalPnlCapped) + ' to ' + fmtP(instCapped) + '. The positive total is entirely driven by a few extreme outlier trades.</div>';
  }

  h += '<div style="font-size:10px;color:var(--text-dim);margin-bottom:14px">\u2139 "Raw" = each trade capped at \u00b1500%. "Institutional" = capped at \u00b110% per trade (hedge fund standard). "% of Total" shows how much each trade/symbol contributes to the 500%-capped total.</div>';

  // Top 5 Winners table
  h += '<h4 style="color:#22c55e;margin:16px 0 6px;font-size:13px">\ud83c\udfc6 Top 5 Biggest Winners</h4>';
  h += '<table style="width:100%;border-collapse:collapse"><thead><tr>';
  h += '<th style="' + thSL + '">Symbol</th><th style="' + thSL + '">System</th><th style="' + thS + '">Raw PnL</th><th style="' + thS + '">Capped</th><th style="' + thS + '">% of Total</th><th style="' + thS + '">Date</th>';
  h += '</tr></thead><tbody>';
  top5Win.forEach(t => { h += tradeRow(t); });
  if (!top5Win.length) h += '<tr><td colspan="6" style="text-align:center;color:var(--text-dim);padding:10px">No winning trades</td></tr>';
  h += '</tbody></table>';

  // Top 5 Losers table
  h += '<h4 style="color:#ef4444;margin:16px 0 6px;font-size:13px">\ud83d\udcc9 Top 5 Biggest Losers</h4>';
  h += '<table style="width:100%;border-collapse:collapse"><thead><tr>';
  h += '<th style="' + thSL + '">Symbol</th><th style="' + thSL + '">System</th><th style="' + thS + '">Raw PnL</th><th style="' + thS + '">Capped</th><th style="' + thS + '">% of Total</th><th style="' + thS + '">Date</th>';
  h += '</tr></thead><tbody>';
  top5Loss.forEach(t => { h += tradeRow(t); });
  if (!top5Loss.length) h += '<tr><td colspan="6" style="text-align:center;color:var(--text-dim);padding:10px">No losing trades</td></tr>';
  h += '</tbody></table>';

  // Concentration by Symbol
  h += '<h4 style="color:var(--cyan);margin:16px 0 6px;font-size:13px">\ud83c\udfaf Concentration by Symbol (Top 5 winners + losers)</h4>';
  h += '<div style="display:flex;gap:16px;flex-wrap:wrap">';

  // Top winning symbols
  h += '<div style="flex:1;min-width:280px">';
  h += '<div style="font-size:11px;color:#22c55e;font-weight:600;margin-bottom:4px">Top Winning Symbols</div>';
  h += '<table style="width:100%;border-collapse:collapse"><thead><tr>';
  h += '<th style="' + thSL + '">Symbol</th><th style="' + thS + '">Trades</th><th style="' + thS + '">Total PnL</th><th style="' + thS + '">% of Total</th>';
  h += '</tr></thead><tbody>';
  top5Sym.forEach(s => { h += symRow(s); });
  h += '</tbody></table></div>';

  // Top losing symbols
  h += '<div style="flex:1;min-width:280px">';
  h += '<div style="font-size:11px;color:#ef4444;font-weight:600;margin-bottom:4px">Top Losing Symbols</div>';
  h += '<table style="width:100%;border-collapse:collapse"><thead><tr>';
  h += '<th style="' + thSL + '">Symbol</th><th style="' + thS + '">Trades</th><th style="' + thS + '">Total PnL</th><th style="' + thS + '">% of Total</th>';
  h += '</tr></thead><tbody>';
  bot5Sym.forEach(s => { h += symRow(s); });
  h += '</tbody></table></div>';
  h += '</div>';

  // Single-trade concentration alerts
  if (concAlerts.length > 0) {
    h += '<h4 style="color:#f59e0b;margin:16px 0 6px;font-size:13px">\u26a0 Single-Trade Concentration Alerts (>10% of total)</h4>';
    h += '<table style="width:100%;border-collapse:collapse"><thead><tr>';
    h += '<th style="' + thSL + '">Symbol</th><th style="' + thSL + '">System</th><th style="' + thS + '">PnL</th><th style="' + thS + '">% of Total</th><th style="' + thS + '">Date</th>';
    h += '</tr></thead><tbody>';
    concAlerts.slice(0, 10).forEach(t => {
      const pctOfTotal = (t.pnlCapped / totalPnlCapped * 100).toFixed(1);
      h += '<tr style="border-bottom:1px solid var(--border)">';
      h += '<td style="' + tdSL + '">' + t.symbol + '</td>';
      h += '<td style="' + tdSL + ';color:var(--text-dim)">' + t.system + '</td>';
      h += '<td style="' + tdS + ';color:' + pnlClr(t.pnl) + ';font-weight:700">' + fmtP(t.pnl) + '</td>';
      h += '<td style="' + tdS + ';color:#f59e0b;font-weight:700">' + pctOfTotal + '%</td>';
      h += '<td style="' + tdS + ';color:var(--text-dim)">' + (t.timestamp ? t.timestamp.substring(0, 10) : '\u2014') + '</td>';
      h += '</tr>';
    });
    if (concAlerts.length > 10) h += '<tr><td colspan="5" style="text-align:center;color:var(--text-dim);padding:6px;font-size:11px">... and ' + (concAlerts.length - 10) + ' more</td></tr>';
    h += '</tbody></table>';
  }

  h += '</div>';

  const modal = document.createElement('div');
  modal.className = 'trade-modal-overlay active';
  modal.innerHTML = h;
  modal.addEventListener('click', e => { if (e.target === modal) modal.remove(); });
  document.body.appendChild(modal);
};

// ?? Clear All filters ??
el('btn-clear-filters').addEventListener('click', () => {
  resetPickFilters();
  renderSummary();
  renderPicks();
  renderVerifiedAlpha();
});

// ?? Export to Excel (CSV with BOM for Excel compatibility) ??
function csvEscape(v) { return '"' + String(v ?? '').replace(/"/g, '""') + '"'; }
function downloadCSV(filename, headerRow, dataRows) {
  const csv = '\uFEFF' + headerRow.join(',') + '\n' + dataRows.join('\n');
  const blob = new Blob([csv], {type: 'text/csv;charset=utf-8;'});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

// ?? System & strategy description maps for Excel export ??
const _SYSTEM_DESCRIPTIONS = {
  'alpha_engine': 'Alpha Engine: 100-strategy ensemble (crypto/forex/equity). Uses walk-forward validation, confluence scoring, and forward-test gates. Proven strategies include Keltner compression (62.7% WR), RSI confluence (83.3% WR on XRP), and VWAP deviation reversion.',
  'alpha_engine_fast': 'Alpha Engine Fast: Rapid-fire variant of Alpha Engine scanning every 15min for scalp/intraday setups.',
  'battleground': 'Battleground: Forward-tested baby strategies (paper trading). 763 strategies compete in tournament; only those with WR>=55% and 20+ trades graduate. Top performers: regime_filters (66.7% WR), Keltner compression (62.7% WR).',
  'kimi': 'KIMI Rise of the Claw: 81-algorithm crypto scanner with elimination tournament. Includes order-book imbalance, funding rate, social sentiment, and technical signals. Forward-WR-based confidence scoring.',
  'kimi_live_signals': 'KIMI Live Signals: Real-time signal output from KIMI scanner. Algorithms compete via elimination engine; F-grade strategies (0-25% WR) are permanently banned.',
  'incubator_gainer': 'Incubator Gainer: ML-enhanced momentum scanner targeting coins with strong recent gains. Uses CoinGecko gainers list + technical confirmation.',
  'incubator_fwd': 'Incubator Forward: Forward-validated strategies from the incubator pipeline. Only strategies passing walk-forward testing get promoted here.',
  'rapid_fire': 'Rapid Fire: High-frequency signal generator scanning multiple timeframes (5m/15m/1h). Produces scalp signals with tight TP/SL.',
  'genome': 'Genome: DNA-mutation strategy evolution. Strategies mutate parameters (TP width, EMA periods, ATR multipliers) and compete on forward P&L. Top mutants get promoted.',
  'deep_value_engine': 'Deep Value Engine: Fundamental + technical confluence for high-conviction swing trades. 100% WR on 11 trades, +$751 total P&L.',
  'quan_engine': 'Quan Engine: Quantitative multi-factor model combining momentum, value, and volatility signals.',
  'coinglass_strategies': 'CoinGlass: Derivatives data strategies using open interest, funding rates, long/short ratios, and liquidation data from CoinGlass API.',
  'cross_agg': 'Cross-System Aggregator: Meta-consensus layer. Only outputs picks where 2+ independent systems agree on symbol+direction. 59.4% WR on consensus picks.',
  'super_signals': 'Super Signals: Enhanced consensus picks where 4+ systems agree. Highest conviction tier.',
  'smart_money': 'Smart Money Intelligence - tracks Wall Street analyst ratings, insider buying/selling, and institutional sentiment for 12 major stocks (AAPL, MSFT, GOOGL, AMZN, NVDA, TSLA, META, JPM, V, JNJ, UNH, XOM). Generates equity BUY/SELL signals based on consensus scoring.',
};

const _STRATEGY_DESCRIPTIONS = {
  'bollinger_keltner_squeeze_breakout': 'TTM Squeeze: Bollinger Bands inside Keltner Channel = compression. On breakout, momentum bar direction determines entry. 60-75% WR historically.',
  'multi_period_rsi_confluence': 'Multi-period RSI: RSI(14)+RSI(7)+RSI(21) all confirming same direction. Triple confirmation reduces false signals. XRP variant: 83.3% WR.',
  'drawdown_recovery_rsi': 'Drawdown Recovery RSI: Buys after price drops >X% from recent high while RSI shows oversold reversal. Catches V-bounces. 55.9% WR on 34 trades.',
  'crypto_keltner_compression_expansion': 'Keltner Compression: ATR-based channel narrows (low volatility), then expands. Entry on expansion direction. 62.7% WR on 59 trades.',
  'crypto_vwap_deviation_reversion': 'VWAP Reversion: Price deviates >2 std from VWAP, then reverts. High-probability mean-reversion on liquid pairs. +332% total P&L.',
  'crypto_rsi_whaleconfirmed': 'RSI + Whale Confirmation: RSI oversold/overbought confirmed by whale-sized orders on order book. 56.0% WR on 109 trades.',
  'funding_rate_carry': 'Funding Rate Carry: Short overleveraged longs when funding rate is extremely positive (>0.1%). Collect funding while price reverts. 60% WR.',
  'mvrv_contrarian_dip': 'MVRV Contrarian Dip: Price far below 200-day SMA (proxy for realized value). Contrarian buy at deep undervaluation. Mahmudov & Puell (2018): 71% WR.',
  'ctrend_multi_horizon': 'C-Trend Multi-Horizon: Composite momentum across 7d/14d/30d/90d timeframes, volume-weighted. Ranks top 3 of 12 assets for momentum capture.',
  'multi_timeframe_ema_stack': 'Multi-TF EMA Stack: EMA 9/21/50/200 all aligned in same direction. Strong trend confirmation. Pentoshi/DonAlt pattern: 65-72% WR.',
  'day_of_week_effect': 'Day-of-Week Effect: Calendar anomaly - certain days have statistically higher returns. Caporale & Plastun (2019): Friday +1.24% avg.',
  'rsi_hidden_divergence': 'RSI Hidden Divergence: Price makes higher low but RSI makes lower low (bullish) or vice versa. Trend continuation signal.',
  'fractal_sr_bounce': 'Fractal S/R Bounce: Williams fractals identify support/resistance levels. Entry on bounce from fractal level with volume confirmation. 63.2% WR.',
  'spike_momentum_ignition': 'Spike Momentum Ignition: Detects sudden volume+price spike (ignition bar). Enters in direction of spike if follow-through volume confirms.',
  'adaptive_vr_confluence': 'Adaptive VR Confluence: Volume Ratio across multiple periods (VR5, VR10) confirms mean-reversion setups with RSI and Fibonacci levels.',
  'widened_tp_momentum_carry': 'Widened TP Carry: Wraps another strategy but widens Take Profit to 2.5x ATR to let winners run longer. Reduces premature TP exits.',
  'order_book_imbalance': 'Order Book Imbalance: Detects >30% bid/ask imbalance on Level-2 data. Enters in direction of pressure. Micro-structure edge.',
  'fear_greed_extreme_dca': 'Fear & Greed DCA: Dollar-cost-average into extreme fear (F&G index <= 10). Contrarian accumulation. 14.6% annual per Nasdaq backtest.',
  'hash_ribbon_buy': 'Hash Ribbon: Miner capitulation recovery signal. When hash rate 30d SMA crosses above 60d SMA after capitulation. Edwards (2019): 78% WR.',
  'funding_rate_arbitrage': 'Funding Arbitrage: Market-neutral carry - long spot + short perps when funding is positive. Collects 19-115% annual funding yield.',
  'cross_sectional_momentum': 'Cross-Sectional Momentum: Long top-3 performers by 7-day return, short bottom-3. Liu et al. (2022 JFE), Sharpe ~2.1.',
  'smart_money_consensus': 'Smart Money Consensus - combines analyst ratings (Strong Buy/Buy/Hold/Sell), insider MSPR sentiment, price momentum, and social sentiment into a 0-100 conviction score. Signals generated when score exceeds 60 with MODERATE+ confidence.',
};

function _normalizeExportText(v) {
  return v == null ? '' : String(v).trim();
}

function _normalizeExportKey(v) {
  return _normalizeExportText(v).toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
}

function _humanizeExportKey(v) {
  const normalized = _normalizeExportKey(v);
  if (!normalized) return '';
  return normalized.split('_').filter(Boolean).map(part => {
    if (part.length <= 3) return part.toUpperCase();
    return part.charAt(0).toUpperCase() + part.slice(1);
  }).join(' ');
}

function _lookupMappedDescription(value, maps, fallback = '') {
  const raw = _normalizeExportText(value);
  const normalized = _normalizeExportKey(raw);
  if (!normalized) return fallback;

  for (const map of maps) {
    if (!map) continue;
    if (Object.prototype.hasOwnProperty.call(map, raw) && map[raw]) return map[raw];
    if (Object.prototype.hasOwnProperty.call(map, normalized) && map[normalized]) return map[normalized];
    for (const [key, desc] of Object.entries(map)) {
      if (_normalizeExportKey(key) === normalized && desc) return desc;
    }
  }

  for (const map of maps) {
    if (!map) continue;
    for (const [key, desc] of Object.entries(map)) {
      const keyNorm = _normalizeExportKey(key);
      if (!keyNorm || !desc) continue;
      if (normalized.includes(keyNorm) || keyNorm.includes(normalized)) return desc;
    }
  }

  return fallback;
}

function _lookupSystemDescription(name) {
  return _lookupMappedDescription(
    name,
    [_SYSTEM_DESCRIPTIONS, typeof sysDescriptions !== 'undefined' ? sysDescriptions : null],
    _humanizeExportKey(name)
  );
}

function _lookupStrategyDescription(name) {
  return _lookupMappedDescription(name, [_STRATEGY_DESCRIPTIONS], _humanizeExportKey(name));
}

function _parseExportNumber(value) {
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

function _formatExportNumber(value) {
  const n = _parseExportNumber(value);
  if (n == null) return '';
  return String(parseFloat(n.toFixed(8)));
}

function _deriveConfluenceCount(p) {
  const counts = [
    _parseExportNumber(p.agreement_count),
    _parseExportNumber(p.system_agreement_count),
    Array.isArray(p.source_systems) ? p.source_systems.length : null,
    p.source_strategies && typeof p.source_strategies === 'object' ? Object.keys(p.source_strategies).length : null,
    Array.isArray(p.confluence_strategies) ? p.confluence_strategies.length : null,
  ].filter(v => Number.isFinite(v));
  return counts.length ? Math.max(...counts) : 0;
}

function _deriveActiveLivePrice(p) {
  for (const value of [p.live_price, p.current_price, p.price, p.mark_price, p.last_price, p.close_price]) {
    const n = _parseExportNumber(value);
    if (n != null && n > 0) return _formatExportNumber(n);
  }
  return '';
}

function _deriveClosedExitPrice(p) {
  const directExit = _parseExportNumber(p.exit_price);
  if (directExit != null && directExit > 0) return _formatExportNumber(directExit);

  const entry = _parseExportNumber(p.entry_price);
  const pnlPct = _parseExportNumber(p.pnl_pct);
  if (entry != null && entry > 0 && pnlPct != null) {
    const dir = _normalizeExportText(p.direction).toUpperCase();
    const multiplier = (dir === 'SHORT' || dir === 'SELL') ? (1 - pnlPct / 100) : (1 + pnlPct / 100);
    if (multiplier > 0) return _formatExportNumber(entry * multiplier);
  }

  const fallbackExit = _parseExportNumber(p.current_price);
  return fallbackExit != null && fallbackExit > 0 ? _formatExportNumber(fallbackExit) : '';
}

function _deriveClosedExitReason(p) {
  const explicit = _normalizeExportText(p.exit_reason || p.close_reason || p.resolution_reason);
  if (explicit) return explicit;
  const status = _normalizeExportText(p.status).toUpperCase();
  if (status === 'WON' || status === 'LOST' || status === 'FLAT' || status === 'BREAKEVEN' || status === 'PUSH') {
    return `STATUS_${status}`;
  }
  return '';
}

function _deriveClosedExitTime(p) {
  return _normalizeExportText(p.exit_time || p.closed_at || p.resolved_at);
}

function _deriveRegimeSentinel(p, scoreResult) {
  const sentinel = _normalizeExportText(
    scoreResult?.breakdown?.regimeLabel ||
    p.sentinel_regime ||
    p.regime_sentinel ||
    p.regime_label ||
    p.regime ||
    p.regime_at_entry ||
    (typeof _marketRegime !== 'undefined' ? _marketRegime : '')
  );
  return sentinel || 'UNKNOWN';
}

function _deriveRegimeAdjustment(scoreResult) {
  const adj = _parseExportNumber(scoreResult?.breakdown?.regimeAdj);
  return adj == null ? '' : `${adj}%`;
}

function _hasCsvValue(v) {
  return !(v == null || (typeof v === 'string' && v.trim() === ''));
}

function _downloadCsvObjects(filename, headerRow, rowObjects) {
  const keptHeaders = headerRow.filter(h => rowObjects.some(row => _hasCsvValue(row[h])));
  const rows = rowObjects.map(row => keptHeaders.map(h => csvEscape(row[h])).join(','));
  downloadCSV(filename, keptHeaders, rows);
}

function _buildPickReason(p) {
  const parts = [];
  const reason = p.reason || p.signal_reason || p.entry_reason || '';
  if (reason) parts.push('ENTRY: ' + reason);
  const stratDesc = _lookupMappedDescription(p.strategy, [_STRATEGY_DESCRIPTIONS]);
  if (stratDesc) parts.push('STRATEGY: ' + stratDesc);
  const trust = getTrustTier(p);
  if (trust && trust.tier) parts.push('TRUST: ' + trust.tier + ' (' + (trust.reason || '') + ')');
  if (p.forward_wr != null) {
    const fwdWR = (p.forward_wr > 1 ? p.forward_wr : p.forward_wr * 100).toFixed(1);
    parts.push('FORWARD: ' + fwdWR + '% WR on ' + (p.forward_trades || '?') + ' trades' + (p.forward_validated ? ' (VALIDATED)' : ' (unvalidated)'));
  }
  const cs = p.confluence_strategies || [];
  if (cs.length > 0) {
    const csDescs = cs.map(s => {
      const sl = s.toLowerCase();
      for (const [key, desc] of Object.entries(_STRATEGY_DESCRIPTIONS)) {
        if (sl.includes(key.toLowerCase())) return s + ': ' + desc.split('.')[0];
      }
      return s;
    });
    parts.push('CONFLUENCE (' + cs.length + ' strategies agree): ' + csDescs.join(' | '));
  }
  const sysDesc = _lookupMappedDescription(
    p.source_system,
    [_SYSTEM_DESCRIPTIONS, typeof sysDescriptions !== 'undefined' ? sysDescriptions : null]
  );
  if (sysDesc) parts.push('SYSTEM: ' + sysDesc);
  return parts.join(' /// ') || 'No entry reason available';
}

function _deriveForwardWR(p) {
  const candidates = [
    p.forward_wr,
    p.forward_win_rate,
    p.strat_fwd_wr,
    p.history_wr,
    p.win_rate,
    p.system_win_rate
  ];
  for (const c of candidates) {
    const v = _parseExportNumber(c);
    if (v == null) continue;
    const pct = v > 1 ? v : v * 100;
    return `${pct.toFixed(1)}%`;
  }
  if (D && Array.isArray(D.systems)) {
    const sys = D.systems.find(s => s.name === p.source_system);
    const wr = _parseExportNumber(sys?.win_rate);
    if (wr != null) return `${wr.toFixed(1)}%`;
  }
  return '';
}

function _deriveForwardTrades(p) {
  const candidates = [
    p.forward_trades,
    p.forward_trade_count,
    p.strat_fwd_trades,
    p.history_trades,
    p.closed_trades,
    p.closed_picks
  ];
  for (const c of candidates) {
    const v = _parseExportNumber(c);
    if (v == null) continue;
    return `${Math.round(v)}`;
  }
  if (D && Array.isArray(D.systems)) {
    const sys = D.systems.find(s => s.name === p.source_system);
    const closed = _parseExportNumber(sys?.closed_picks);
    if (closed != null) return `${Math.round(closed)}`;
  }
  return '';
}

function _deriveExportScoreMeta(p) {
  const computed = computeScore(p);
  const payloadScore = _parseExportNumber(p.score ?? p.elite_score);
  const score = payloadScore != null ? payloadScore : (computed.score ?? 0);
  // v99: ADJUSTED GRADE THRESHOLDS - 98% F grades was meaningless
  const grade = _normalizeExportText(p.grade) || (score >= 70 ? 'A' : score >= 55 ? 'B' : score >= 40 ? 'C' : score >= 25 ? 'D' : 'F');
  const computedTrust = getTrustTier(p);
  const trustTier = _normalizeExportText(p.trust_tier) || computedTrust.tier || '';
  const trustReason = _normalizeExportText(p.trust_reason) || computedTrust.reason || '';
  return { computed, score, grade, trustTier, trustReason };
}

function _parseExportDateMs(value) {
  const raw = _normalizeExportText(value);
  if (!raw) return null;
  let normalized = raw;
  if (!(/[zZ]$/.test(normalized) || /[+-]\d{2}:?\d{2}$/.test(normalized))) normalized += 'Z';
  const ms = Date.parse(normalized);
  return Number.isFinite(ms) ? ms : null;
}

function _deriveClosedEntryTime(p) {
  const dedicated = [
    p.entry_time,
    p.entry_date,
    p.entryDate,
    p.opened_at,
    p.created_at,
    p.generated_at,
    p.signal_time,
    p.signal_time_est,
    p.timestamp_est,
    p.scraped_at,
    p.scan_time
  ];
  for (const value of dedicated) {
    const normalized = _normalizeExportText(value);
    if (normalized) return normalized;
  }
  const ts = _normalizeExportText(p.timestamp);
  if (!ts) return '';
  const exitTs = _deriveClosedExitTime(p);
  const tsMs = _parseExportDateMs(ts);
  const exitMs = _parseExportDateMs(exitTs);
  if (tsMs != null && exitMs != null && tsMs > exitMs) return '';
  return ts;
}

function _deriveRawReason(p, directionReason) {
  const explicit = _normalizeExportText(p.reason || p.signal_reason || p.entry_reason || p.raw_reason);
  if (explicit) return explicit;
  if (p.copy_signal?.lead_market) return `Lead market: ${p.copy_signal.lead_market}`;
  return _normalizeExportText(directionReason) || 'Signal-derived direction';
}

// ?? Comprehensive audit-trail builders for Excel export ??

function _buildScoreBreakdown(p, scoreResult) {
  // Returns plain English breakdown of every scoring component
  const b = scoreResult.breakdown;
  const parts = [];
  // 1. Strategy component
  const fwdWr = p.strat_fwd_wr ?? 0;
  const health = p.strat_health || 'unknown';
  parts.push(`Strategy: ${b.strategy}/100 (fwd WR=${fwdWr.toFixed(1)}%, health=${health}${b.csr != null ? ', CSR=' + b.csr.toFixed(2) : ''}${b.csrMult !== 100 ? ', CSR mult=' + b.csrMult + '%' : ''}) - 20%`);
  // 2. Signal component
  const conf = ((p.confidence ?? 0) * 100).toFixed(0);
  const entry = parseFloat(p.entry_price) || 0;
  const tp = parseFloat(p.take_profit) || 0;
  const sl = parseFloat(p.stop_loss) || 0;
  let rrVal = 'N/A';
  if (entry && tp && sl) rrVal = (Math.abs(tp - entry) / (Math.abs(entry - sl) || 1)).toFixed(2);
  parts.push(`Signal: ${b.signal}/100 (confidence=${conf}%, R:R=${rrVal}) - 15%`);
  // 3. Freshness
  const age = (p.age_hours ?? 999).toFixed(1);
  const pickPnl = (p.pnl_pct ?? 0).toFixed(2);
  const freshBranch = parseFloat(pickPnl) > 0 ? 'profitable-slow-decay' : 'losing-fast-decay';
  parts.push(`Freshness: ${b.freshness}/100 (age=${age}h, PnL=${pickPnl}%, mode=${freshBranch}) - 10%`);
  // 4. Forward
  let fwdDetail = 'no system data';
  if (D.systems) {
    const sys = D.systems.find(s => s.name === p.source_system);
    if (sys && sys.closed_picks >= 5) fwdDetail = `sys WR=${(sys.win_rate||0).toFixed(1)}%, PF=${(sys.profit_factor||0).toFixed(2)}, ${sys.closed_picks} trades`;
    else if (sys) fwdDetail = `only ${sys.closed_picks} trades (need 5+)`;
  }
  parts.push(`Forward: ${b.forward}/100 (${fwdDetail}) - 20%`);
  // 5. Consensus
  const agree = p.agreement_count || 0;
  parts.push(`Consensus: ${b.consensus}/100 (${agree} systems agree) - 15%`);
  // 6. No-conflict
  let conflictDetail = 'no conflict';
  if (p.has_conflict && p._conflictInfo) {
    const myC = p._conflictInfo.myDirCount || 1;
    const oppC = p._conflictInfo.opposing || 0;
    conflictDetail = `${myC} same dir vs ${oppC} opposing (${(myC/(myC+oppC)*100).toFixed(0)}% agreement)`;
  }
  parts.push(`NoConflict: ${b.noConflict}/100 (${conflictDetail}) - 5%`);
  // 7. Live PnL
  parts.push(`LivePnL: ${b.livePnl}/100 (current PnL=${pickPnl}%) - 15%`);
  if (Number(p.tv_edge_bonus) > 0 && p.tv_edge_meta) {
    const m = p.tv_edge_meta;
    parts.push(`TV rule edge: +${Number(p.tv_edge_bonus).toFixed(1)} score pts (edge=${(Number(p.tv_edge_score || 0) * 100).toFixed(0)}%, ${m.mcp_strategy || '?'} vs B&H ${m.period || '?'}/${m.interval || '?'}, WF=${m.wf_verdict_class || '?'})`);
  }
  // 8. Raw total
  const rawTotal = Math.round(b.strategy*0.20 + b.signal*0.15 + b.freshness*0.10 + b.forward*0.20 + b.consensus*0.15 + b.noConflict*0.05 + b.livePnl*0.15);
  parts.push(`--- Raw weighted total: ${rawTotal}/100`);
  // 9. Multipliers
  const trust = getTrustTier(p);
  parts.push(`Trust: ${trust.tier} ${(trust.w).toFixed(2)}x (${trust.reason || 'default'})`);
  parts.push(`Time decay: ${b.timeDecay}% (age=${age}h)`);
  const dir = (p.direction || '').toUpperCase();
  const regime = typeof _marketRegime !== 'undefined' ? _marketRegime : 'UNKNOWN';
  parts.push(`Direction bias: ${b.dirPenalty}% (${dir} in ${regime} market)`);
  parts.push(`Entry drift: ${b.entryDrift}% (PnL=${pickPnl}%)`);
  parts.push(`Insight mult: ${b.insightMult}%${p._allocTier ? ' (alloc tier ' + p._allocTier.tier + ')' : p._signalInsight ? ' (insight ' + p._signalInsight.tier + ')' : ''}`);
  parts.push(`Consensus mult: ${b.consensusMult}%`);
  // Proven Confluence Boost
  if (b.provenBoost && b.provenBoost !== 100) {
    parts.push(`Proven Confluence: ${b.provenBoost}% (${b.provenCount} proven${b.provenDetails && b.provenDetails.length ? ': ' + b.provenDetails.join(', ') : ''})`);
  }
  // Regime sentinel
  if (b.regimeLabel) parts.push(`Regime sentinel: ${b.regimeLabel}, adj=${b.regimeAdj}%`);
  // PnL floor
  if (b.pnlFloor === 'active') parts.push(`PnL floor: ACTIVE (profitable pick gets minimum score protection)`);
  // Final
  parts.push(`=== FINAL SCORE: ${scoreResult.score}/100`);
  return parts.join(' | ');
}

function _buildDirectionReason(p) {
  // Explain WHY this direction was chosen
  const dir = (p.direction || '').toUpperCase();
  const parts = [];
  const reason = p.reason || p.signal_reason || p.entry_reason || '';
  // Extract direction clues from reason
  if (reason) {
    const r = reason.toLowerCase();
    if (r.includes('rsi') && r.match(/rsi[^0-9]*([<>]=?\s*\d+)/i)) parts.push('RSI condition: ' + r.match(/rsi[^0-9]*([<>]=?\s*\d+)/i)[0]);
    if (r.includes('ema') || r.includes('sma') || r.includes('ma ')) parts.push('MA signal detected in entry criteria');
    if (r.includes('bullish') || r.includes('bearish')) parts.push(r.includes('bullish') ? 'Bullish signal' : 'Bearish signal');
    if (r.includes('oversold')) parts.push('Oversold condition detected');
    if (r.includes('overbought')) parts.push('Overbought condition detected');
    if (r.includes('breakout')) parts.push('Breakout detected');
    if (r.includes('fear')) parts.push('Fear/Greed extreme');
    if (r.includes('funding')) parts.push('Funding rate signal');
    if (r.includes('divergence')) parts.push('Divergence signal');
  }
  // From strategy name
  const strat = (p.strategy || '').toLowerCase();
  if (strat.includes('fear_greed') || strat.includes('extreme_fear')) parts.push('Extreme Fear Contrarian - buy when others panic');
  if (strat.includes('funding_rate')) parts.push('Funding rate imbalance - overleveraged traders create opportunity');
  if (strat.includes('momentum') || strat.includes('breakout')) parts.push('Momentum/breakout strategy - following trend continuation');
  if (strat.includes('reversion') || strat.includes('mean_rev')) parts.push('Mean reversion - price expected to revert to average');
  if (strat.includes('squeeze')) parts.push('Volatility squeeze - compressed range about to expand');
  if (strat.includes('divergence')) parts.push('Price-indicator divergence - hidden signal of reversal');
  // Consensus direction
  const agree = p.agreement_count || 0;
  if (agree >= 3) parts.push(`${agree} independent systems all agree on ${dir}`);
  else if (agree >= 2) parts.push(`${agree} systems confirm ${dir} direction`);
  // Regime context
  const regime = typeof _marketRegime !== 'undefined' ? _marketRegime : '';
  if (regime) {
    if (regime === 'BULLISH' && (dir === 'LONG' || dir === 'BUY')) parts.push('Direction aligns with BULLISH market regime (+10% boost)');
    else if (regime === 'BULLISH' && (dir === 'SHORT' || dir === 'SELL')) parts.push('WARNING: Shorting in BULLISH regime (-70% penalty)');
    else if (regime === 'LEANING_BULL' && (dir === 'LONG' || dir === 'BUY')) parts.push('LEANING BULL regime - early bullish signals, LONG favored (+5%)');
    else if (regime === 'LEANING_BULL' && (dir === 'SHORT' || dir === 'SELL')) parts.push('WARNING: Shorting in LEANING BULL regime (-40% penalty)');
    else if (regime === 'WEAKENING_BULL' && (dir === 'LONG' || dir === 'BUY')) parts.push('WEAKENING BULL - bull losing momentum, LONGs penalized -10%. Tighten stops.');
    else if (regime === 'WEAKENING_BULL' && (dir === 'SHORT' || dir === 'SELL')) parts.push('WEAKENING BULL - not yet confirmed reversal, SHORTs penalized -20%');
    else if (regime === 'BEARISH' && (dir === 'LONG' || dir === 'BUY')) parts.push('WARNING: Longing in BEARISH regime (-35% penalty)');
    else if (regime === 'BEARISH' && (dir === 'SHORT' || dir === 'SELL')) parts.push('Direction aligns with BEARISH market regime (+10% boost)');
    else if (regime === 'LEANING_BEAR' && (dir === 'SHORT' || dir === 'SELL')) parts.push('LEANING BEAR regime - early bearish signals, SHORT favored (+5%)');
    else if (regime === 'LEANING_BEAR' && (dir === 'LONG' || dir === 'BUY')) parts.push('WARNING: Longing in LEANING BEAR regime (-20% penalty)');
    else if (regime === 'WEAKENING_BEAR' && (dir === 'SHORT' || dir === 'SELL')) parts.push('WEAKENING BEAR - bear losing momentum, SHORTs penalized -10%');
    else if (regime === 'WEAKENING_BEAR' && (dir === 'LONG' || dir === 'BUY')) parts.push('WEAKENING BEAR - not yet confirmed reversal, LONGs penalized -20%');
    else if (regime === 'CHOPPY') parts.push('CHOPPY regime - reduced conviction either direction');
  }
  return parts.join('; ') || `${dir} - direction set by strategy signal (no detailed criteria available)`;
}

function _buildConsensusSystemReasons(p) {
  // For multi-system picks, explain WHY each system rated it
  const srcStrats = p.source_strategies || {};
  const srcSystems = p.source_systems || [];
  if (Object.keys(srcStrats).length === 0 && srcSystems.length <= 1) {
    // Solo pick - explain the single system
    const sysDesc = _lookupMappedDescription(
      p.source_system,
      [_SYSTEM_DESCRIPTIONS, typeof sysDescriptions !== 'undefined' ? sysDescriptions : null]
    );
    const stratDesc = _lookupMappedDescription(p.strategy, [_STRATEGY_DESCRIPTIONS]);
    return `[Solo pick] ${p.source_system || 'unknown'} ? ${p.strategy || 'unknown'}${stratDesc ? ': ' + stratDesc : ''}${sysDesc ? ' | System: ' + sysDesc : ''}`;
  }
  // Multi-system consensus pick
  const explanations = [];
  for (const [sysName, stratName] of Object.entries(srcStrats)) {
    const sysDesc = (_lookupMappedDescription(
      sysName,
      [_SYSTEM_DESCRIPTIONS, typeof sysDescriptions !== 'undefined' ? sysDescriptions : null]
    ) || '').split('.')[0];
    const stratDesc = (_lookupMappedDescription(stratName, [_STRATEGY_DESCRIPTIONS]) || '').split('.')[0];
    // Build explanation per system
    let explanation = `[${sysName}] strategy=${stratName}`;
    if (stratDesc) explanation += ` - ${stratDesc}`;
    if (sysDesc && !stratDesc) explanation += ` - ${sysDesc}`;
    // Add system-specific forward data
    if (D.systems) {
      const sysData = D.systems.find(s => s.name === sysName);
      if (sysData && sysData.closed_picks >= 5) {
        explanation += ` (sys WR=${(sysData.win_rate||0).toFixed(1)}%, PF=${(sysData.profit_factor||0).toFixed(2)}, ${sysData.closed_picks} trades)`;
      }
    }
    explanations.push(explanation);
  }
  // Also include systems from source_systems not in source_strategies
  for (const sysName of srcSystems) {
    if (!srcStrats[sysName]) {
      const sysDesc = (_lookupMappedDescription(
        sysName,
        [_SYSTEM_DESCRIPTIONS, typeof sysDescriptions !== 'undefined' ? sysDescriptions : null]
      ) || '').split('.')[0];
      explanations.push(`[${sysName}] agreed (${sysDesc || 'no description'})`);
    }
  }
  return `${explanations.length} systems agree: ` + explanations.join(' ||| ');
}

el('btn-export-excel').addEventListener('click', () => {
  const f = getFilters();
  let picks = (D.picks?.active || []).filter(p => matchFilter(p, f));
  const _now = Date.now();
  picks.forEach(p => {
    if (p.timestamp) {
      try { let ts = String(p.timestamp).trim(); if (!/[Z+-]\d{2}:?\d{2}$/.test(ts) && !ts.endsWith('Z')) ts += 'Z'; const ms = Date.parse(ts); if (!isNaN(ms)) p.age_hours = Math.max(0, (_now - ms) / 3600000); } catch(e) {}
    }
  });
  picks = picks.filter(p => { const age = p.age_hours ?? 999; const pnl = p.pnl_pct ?? 0; const ac = ((p.asset_class||'')+'').toUpperCase(); const maxAge = (ac==='FOREX'||ac==='EQUITY'||ac==='COMMODITY'||ac==='FUTURES'||ac==='BOND'||ac==='ETF') ? 336 : 72; if (age > maxAge && Math.abs(pnl) < 1) return false; const entry = parseFloat(p.entry_price) || 0; if (entry <= 0 || entry > 1000000) return false; return true; });
  picks = picks.filter(p => !isBlockedSystem(p.source_system));
  if (!picks.length) { alert('No active picks match current filters.'); return; }
  const headers = [
    'Symbol','Direction','Direction Reason','System','Strategy',
    'Entry Price','Live Price','PnL%','TP','SL','R:R',
    'Score','Grade','Trust Score (0-10)','Meta Win Prob','Meta Grade','Score Breakdown (English)',
    'Confidence','Trust Tier','Trust Reason',
    'Forward WR','Forward Trades','Forward Validated',
    'Confluence Count','Consensus System Reasons',
    'Entry Reason (Raw)','Entry Reason (Full Audit)',
    'Market Regime','Regime Sentinel','Regime Adjustment',
    'Strategy Description','System Description',
    'Status','Asset Class','Timeframe','Age (hours)','Picked At','Dup Status','Collapsed Strategies'
  ];
  const rowObjects = picks.map(p => {
    const exportMeta = _deriveExportScoreMeta(p);
    const s = { ...exportMeta.computed, score: exportMeta.score };
    const entry = parseFloat(p.entry_price) || 0;
    const tp = parseFloat(p.take_profit) || 0;
    const sl = parseFloat(p.stop_loss) || 0;
    const slDist = Math.abs(entry - sl);
    const rr = (entry && tp && sl && slDist > 0.001) ? (Math.abs(tp - entry) / slDist).toFixed(2) : '';
    const fwdWR = _deriveForwardWR(p);
    const fwdTrades = _deriveForwardTrades(p);
    const confluenceCount = _deriveConfluenceCount(p);
    const scoreBreakdown = _buildScoreBreakdown(p, s);
    const directionReason = _buildDirectionReason(p);
    const consensusReasons = _buildConsensusSystemReasons(p);
    const rawReason = _deriveRawReason(p, directionReason);
    const fullAudit = _buildPickReason(p);
    const mktRegime = _normalizeExportText(typeof _marketRegime !== 'undefined' ? _marketRegime : '') || 'UNKNOWN';
    return {
      'Symbol': p.symbol,
      'Direction': p.direction,
      'Direction Reason': directionReason,
      'System': p.source_system,
      'Strategy': p.strategy,
      'Entry Price': p.entry_price,
      'Live Price': _deriveActiveLivePrice(p),
      'PnL%': p.pnl_pct != null ? p.pnl_pct.toFixed(2) : '',
      'TP': p.take_profit,
      'SL': p.stop_loss,
      'R:R': rr,
      'Score': exportMeta.score,
      'Grade': exportMeta.grade,
      'Trust Score (0-10)': p.trust_score != null ? p.trust_score : '',
      'Meta Win Prob': p._metaWinProb != null ? (p._metaWinProb * 100).toFixed(1) + '%' : '',
      'Meta Grade': p._metaGrade || '',
      'Score Breakdown (English)': scoreBreakdown,
      'Confidence': p.confidence != null ? (p.confidence * 100).toFixed(0) + '%' : '',
      'Trust Tier': exportMeta.trustTier,
      'Trust Reason': exportMeta.trustReason,
      'Forward WR': fwdWR,
      'Forward Trades': fwdTrades,
      'Forward Validated': p.forward_validated ? 'YES' : 'NO',
      'Confluence Count': confluenceCount,
      'Consensus System Reasons': consensusReasons,
      'Entry Reason (Raw)': rawReason,
      'Entry Reason (Full Audit)': fullAudit,
      'Market Regime': mktRegime,
      'Regime Sentinel': _deriveRegimeSentinel(p, s),
      'Regime Adjustment': _deriveRegimeAdjustment(s),
      'Strategy Description': _lookupStrategyDescription(p.strategy),
      'System Description': _lookupSystemDescription(p.source_system),
      'Status': p.status || 'OPEN',
      'Asset Class': p.asset_class || '',
      'Timeframe': p.trade_timeframe || p.timeframe || '',
      'Age (hours)': p.age_hours != null ? p.age_hours.toFixed(1) : '',
      'Picked At': p.timestamp ? new Date(p.timestamp).toLocaleString('en-US', {timeZone:'America/New_York'}) : '',
      'Dup Status': p._dup_cross ? 'CROSS_DUP' : (p._collapsed_count > 0 ? `BEST_OF_${p._collapsed_count + 1}` : ''),
      'Collapsed Strategies': (p._collapsed_strategies || []).join('; ')
    };
  });
  const dateStr = new Date().toISOString().slice(0,10);
  _downloadCsvObjects(`antigravity_active_picks_${dateStr}.csv`, headers, rowObjects);
});

el('btn-export-closed').addEventListener('click', () => {
  const f = getFilters();
  let picks = (D.picks?.recent_closed || []).filter(p => matchFilter(p, f));
  picks = picks.filter(p => !isBlockedSystem(p.source_system));
  if (!picks.length) { alert('No closed picks match current filters.'); return; }
  const headers = [
    'Symbol','Direction','Direction Reason','System','Strategy',
    'Entry Price','Exit Price','PnL%','Exit Reason',
    'Score','Grade','Trust Score (0-10)','Meta Win Prob','Meta Grade','Score Breakdown (English)',
    'Trust Tier','Trust Reason',
    'Forward WR','Forward Trades',
    'Confluence Count','Consensus System Reasons',
    'Entry Reason (Raw)','Entry Reason (Full Audit)',
    'Strategy Description','System Description',
    'Asset Class','Timeframe','Entry Time','Exit Time'
  ];
  const rowObjects = picks.map(p => {
    const exportMeta = _deriveExportScoreMeta(p);
    const s = { ...exportMeta.computed, score: exportMeta.score };
    const fwdWR = _deriveForwardWR(p);
    const fwdTrades = _deriveForwardTrades(p);
    const confluenceCount = _deriveConfluenceCount(p);
    const scoreBreakdown = _buildScoreBreakdown(p, s);
    const directionReason = _buildDirectionReason(p);
    const consensusReasons = _buildConsensusSystemReasons(p);
    const rawReason = _deriveRawReason(p, directionReason);
    const fullAudit = _buildPickReason(p);
    return {
      'Symbol': p.symbol,
      'Direction': p.direction,
      'Direction Reason': directionReason,
      'System': p.source_system,
      'Strategy': p.strategy,
      'Entry Price': p.entry_price,
      'Exit Price': _deriveClosedExitPrice(p),
      'PnL%': p.pnl_pct != null ? p.pnl_pct.toFixed(2) : '',
      'Exit Reason': _deriveClosedExitReason(p),
      'Score': exportMeta.score,
      'Grade': exportMeta.grade,
      'Trust Score (0-10)': p.trust_score != null ? p.trust_score : '',
      'Meta Win Prob': p._metaWinProb != null ? (p._metaWinProb * 100).toFixed(1) + '%' : '',
      'Meta Grade': p._metaGrade || '',
      'Score Breakdown (English)': scoreBreakdown,
      'Trust Tier': exportMeta.trustTier,
      'Trust Reason': exportMeta.trustReason,
      'Forward WR': fwdWR,
      'Forward Trades': fwdTrades,
      'Confluence Count': confluenceCount,
      'Consensus System Reasons': consensusReasons,
      'Entry Reason (Raw)': rawReason,
      'Entry Reason (Full Audit)': fullAudit,
      'Strategy Description': _lookupStrategyDescription(p.strategy),
      'System Description': _lookupSystemDescription(p.source_system),
      'Asset Class': p.asset_class || '',
      'Timeframe': p.trade_timeframe || p.timeframe || '',
      'Entry Time': _deriveClosedEntryTime(p),
      'Exit Time': _deriveClosedExitTime(p)
    };
  });
  const dateStr = new Date().toISOString().slice(0,10);
  _downloadCsvObjects(`antigravity_closed_picks_${dateStr}.csv`, headers, rowObjects);
});

el('btn-export-all').addEventListener('click', () => {
  const f = getFilters();
  const _now = Date.now();
  // Active picks - when _showAllPicks is ON, use active_raw (full pool) instead of active (filtered)
  const _showAll = window._showAllPicks === true;
  const _sourcePicks = _showAll
    ? ((D.picks?.active_raw && D.picks.active_raw.length) ? D.picks.active_raw : D.picks?.active)
    : D.picks?.active;
  let activePicks = (_sourcePicks || []).filter(p => matchFilter(p, f));
  activePicks.forEach(p => {
    if (p.timestamp) {
      try { let ts = String(p.timestamp).trim(); if (!/[Z+-]\d{2}:?\d{2}$/.test(ts) && !ts.endsWith('Z')) ts += 'Z'; const ms = Date.parse(ts); if (!isNaN(ms)) p.age_hours = Math.max(0, (_now - ms) / 3600000); } catch(e) {}
    }
  });
  activePicks = activePicks.filter(p => { const age = p.age_hours ?? 999; const pnl = p.pnl_pct ?? 0; const ac = ((p.asset_class||'')+'').toUpperCase(); const maxAge = (ac==='FOREX'||ac==='EQUITY'||ac==='COMMODITY'||ac==='FUTURES'||ac==='BOND'||ac==='ETF') ? 336 : 72; if (age > maxAge && Math.abs(pnl) < 1) return false; const entry = parseFloat(p.entry_price) || 0; if (entry <= 0 || entry > 1000000) return false; return true; });
  activePicks = activePicks.filter(p => !isBlockedSystem(p.source_system));
  // Closed picks
  let closedPicks = (D.picks?.recent_closed || []).filter(p => matchFilter(p, f));
  closedPicks = closedPicks.filter(p => !isBlockedSystem(p.source_system));
  const allPicks = [...activePicks.map(p => ({...p, _pickType: 'ACTIVE'})), ...closedPicks.map(p => ({...p, _pickType: 'CLOSED'}))];
  if (!allPicks.length) { alert('No picks match current filters.'); return; }
  const headers = [
    'Type','Symbol','Direction','Direction Reason','System','Strategy',
    'Entry Price','Live Price','Exit Price','PnL%','Exit Reason',
    'TP','SL','R:R',
    'Score','Grade','Trust Score (0-10)','Meta Win Prob','Meta Grade','Score Breakdown (English)',
    'Confidence','Trust Tier','Trust Reason',
    'Forward WR','Forward Trades','Forward Validated',
    'Confluence Count','Consensus System Reasons',
    'Entry Reason (Raw)','Entry Reason (Full Audit)',
    'Market Regime','Regime Sentinel','Regime Adjustment',
    'Strategy Description','System Description',
    'Status','Asset Class','Timeframe','Age (hours)','Picked At','Entry Time','Exit Time','Dup Status','Collapsed Strategies'
  ];
  const rowObjects = allPicks.map(p => {
    const exportMeta = _deriveExportScoreMeta(p);
    const s = { ...exportMeta.computed, score: exportMeta.score };
    const entry = parseFloat(p.entry_price) || 0;
    const tp = parseFloat(p.take_profit) || 0;
    const sl = parseFloat(p.stop_loss) || 0;
    const slDist = Math.abs(entry - sl);
    const rr = (entry && tp && sl && slDist > 0.001) ? (Math.abs(tp - entry) / slDist).toFixed(2) : '';
    const fwdWR = _deriveForwardWR(p);
    const fwdTrades = _deriveForwardTrades(p);
    const confluenceCount = _deriveConfluenceCount(p);
    const scoreBreakdown = _buildScoreBreakdown(p, s);
    const directionReason = _buildDirectionReason(p);
    const consensusReasons = _buildConsensusSystemReasons(p);
    const rawReason = _deriveRawReason(p, directionReason);
    const fullAudit = _buildPickReason(p);
    const isActive = p._pickType === 'ACTIVE';
    const mktRegime = isActive ? (_normalizeExportText(typeof _marketRegime !== 'undefined' ? _marketRegime : '') || 'UNKNOWN') : '';
    return {
      'Type': p._pickType,
      'Symbol': p.symbol,
      'Direction': p.direction,
      'Direction Reason': directionReason,
      'System': p.source_system,
      'Strategy': p.strategy,
      'Entry Price': p.entry_price,
      'Live Price': isActive ? _deriveActiveLivePrice(p) : '',
      'Exit Price': !isActive ? _deriveClosedExitPrice(p) : '',
      'PnL%': p.pnl_pct != null ? p.pnl_pct.toFixed(2) : '',
      'Exit Reason': !isActive ? _deriveClosedExitReason(p) : '',
      'TP': p.take_profit || '',
      'SL': p.stop_loss || '',
      'R:R': rr,
      'Score': exportMeta.score,
      'Grade': exportMeta.grade,
      'Trust Score (0-10)': p.trust_score != null ? p.trust_score : '',
      'Meta Win Prob': p._metaWinProb != null ? (p._metaWinProb * 100).toFixed(1) + '%' : '',
      'Meta Grade': p._metaGrade || '',
      'Score Breakdown (English)': scoreBreakdown,
      'Confidence': p.confidence != null ? (p.confidence * 100).toFixed(0) + '%' : '',
      'Trust Tier': exportMeta.trustTier,
      'Trust Reason': exportMeta.trustReason,
      'Forward WR': fwdWR,
      'Forward Trades': fwdTrades,
      'Forward Validated': p.forward_validated ? 'YES' : 'NO',
      'Confluence Count': confluenceCount,
      'Consensus System Reasons': consensusReasons,
      'Entry Reason (Raw)': rawReason,
      'Entry Reason (Full Audit)': fullAudit,
      'Market Regime': mktRegime,
      'Regime Sentinel': isActive ? _deriveRegimeSentinel(p, s) : '',
      'Regime Adjustment': isActive ? _deriveRegimeAdjustment(s) : '',
      'Strategy Description': _lookupStrategyDescription(p.strategy),
      'System Description': _lookupSystemDescription(p.source_system),
      'Status': p.status || (isActive ? 'OPEN' : 'CLOSED'),
      'Asset Class': p.asset_class || '',
      'Timeframe': p.trade_timeframe || p.timeframe || '',
      'Age (hours)': isActive && p.age_hours != null ? p.age_hours.toFixed(1) : '',
      'Picked At': p.timestamp ? new Date(p.timestamp).toLocaleString('en-US', {timeZone:'America/New_York'}) : '',
      'Entry Time': !isActive ? _deriveClosedEntryTime(p) : (p.timestamp ? new Date(p.timestamp).toLocaleString('en-US', {timeZone:'America/New_York'}) : ''),
      'Exit Time': !isActive ? _deriveClosedExitTime(p) : '',
      'Dup Status': p._dup_cross ? 'CROSS_DUP' : (p._collapsed_count > 0 ? `BEST_OF_${p._collapsed_count + 1}` : ''),
      'Collapsed Strategies': (p._collapsed_strategies || []).join('; ')
    };
  });
  const dateStr = new Date().toISOString().slice(0,10);
  _downloadCsvObjects(`antigravity_all_picks_${dateStr}.csv`, headers, rowObjects);
});

// ?? Column Settings gear icon ??
el('btn-col-settings').addEventListener('click', (e) => {
  e.stopPropagation();
  const panel = el('col-settings-panel');
  const isOpen = panel.style.display !== 'none';
  panel.style.display = isOpen ? 'none' : 'block';
  if (!isOpen) {
    const container = el('col-checkboxes');
    const currentKeys = new Set(activeCols.map(c => c.key));
    container.innerHTML = allActiveCols.map(c =>
      `<label style="display:block;padding:3px 0;font-size:12px;color:var(--text);cursor:pointer;">
        <input type="checkbox" data-col="${c.key}" ${currentKeys.has(c.key) ? 'checked' : ''} style="margin-right:6px;">
        ${c.label}
      </label>`
    ).join('');
  }
});
document.addEventListener('click', (e) => {
  const panel = el('col-settings-panel');
  if (panel.style.display !== 'none' && !panel.contains(e.target) && e.target.id !== 'btn-col-settings') {
    panel.style.display = 'none';
  }
});
el('col-apply').addEventListener('click', () => {
  const checked = [...el('col-checkboxes').querySelectorAll('input:checked')].map(i => i.dataset.col);
  if (checked.length === 0) return;
  saveColPrefs(checked);
  activeCols = allActiveCols.filter(c => checked.includes(c.key));
  el('col-settings-panel').style.display = 'none';
  renderPicks();
});
el('col-reset').addEventListener('click', () => {
  try { localStorage.removeItem('audit_active_cols'); } catch(e) {}
  activeCols = allActiveCols.filter(c => c.default);
  el('col-settings-panel').style.display = 'none';
  renderPicks();
});

// Full Refresh (trigger pipeline re-scan) ??
el('btn-full-refresh').addEventListener('click', () => {
  const btn = el('btn-full-refresh');
  if (btn.disabled) return;
  btn.disabled = true;
  btn.innerHTML = '?? Refreshing...';
  // Show ETA countdown
  let eta = 180; // ~3 min pipeline estimate
  const etaEl = document.createElement('span');
  etaEl.id = 'refresh-eta';
  etaEl.style.cssText = 'color:#f59e0b;font-size:12px;margin-left:8px;';
  etaEl.textContent = `ETA: ~${Math.ceil(eta/60)} min`;
  btn.parentElement.appendChild(etaEl);
  const countdown = setInterval(() => {
    eta -= 10;
    if (eta <= 0) {
      clearInterval(countdown);
      etaEl.textContent = 'Reloading...';
      setTimeout(() => location.reload(true), 2000);
    } else {
      etaEl.textContent = `ETA: ~${eta}s`;
    }
  }, 10000);
  // Trigger the GitHub Actions workflow dispatch for audit dashboard refresh
  fetch('https://api.github.com/repos/eltonaguiar/findtorontoevents_antigravity.ca/actions/workflows/audit-dashboard.yml/dispatches', {
    method: 'POST',
    headers: {'Accept': 'application/vnd.github+json'},
    body: JSON.stringify({ref: 'main'})
  }).catch(() => {
    // If direct dispatch fails (no auth), just reload after countdown
    etaEl.textContent = 'Pipeline runs every 15 min - reloading in 3 min...';
  });
});

// ?? Refresh Picks (trigger momentum scanner) ??
if (el('btn-refresh-picks')) el('btn-refresh-picks').addEventListener('click', () => {
  const btn = el('btn-refresh-picks');
  if (btn.disabled) return;
  btn.disabled = true;
  btn.innerHTML = '&#9889; Scanning...';
  let eta = 150;
  const etaEl = document.createElement('span');
  etaEl.id = 'refresh-picks-eta';
  etaEl.style.cssText = 'color:#22d3ee;font-size:12px;margin-left:8px;';
  etaEl.textContent = 'ETA: ~' + Math.ceil(eta/60) + ' min';
  btn.parentElement.appendChild(etaEl);
  const countdown = setInterval(() => {
    eta -= 10;
    if (eta <= 0) {
      clearInterval(countdown);
      etaEl.textContent = 'Reloading...';
      setTimeout(() => location.reload(true), 2000);
    } else {
      etaEl.textContent = 'ETA: ~' + eta + 's';
    }
  }, 10000);
  fetch('https://api.github.com/repos/eltonaguiar/findtorontoevents_antigravity.ca/actions/workflows/momentum-scanner.yml/dispatches', {
    method: 'POST',
    headers: {'Accept': 'application/vnd.github+json'},
    body: JSON.stringify({ref: 'main'})
  }).catch(() => {
    etaEl.textContent = 'Scanner runs every 4h \u2014 reloading in 2.5 min...';
  });
});

// ?? Permutations tab ??

// ?? Trade Drill-Down Modal & Tooltip Helpers ??
function formatDateEST(ts) {
  if (!ts) return '-';
  try {
    const d = new Date(ts);
    if (isNaN(d.getTime())) return '-';
    return d.toLocaleString('en-US', {timeZone: 'America/New_York', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', hour12: true}) + ' EST';
  } catch(e) { return '-'; }
}

function showTradeModal(title, trades) {
  const overlay = document.getElementById('trade-modal-overlay');
  const content = document.getElementById('trade-modal-content');
  if (!trades || !trades.length) {
    content.innerHTML = '<h3>' + title + '</h3><p style="color:var(--text-dim);">No trade data available.</p>';
    overlay.classList.add('active');
    return;
  }

  // Sort by PnL% descending
  const sorted = [...trades].sort((a, b) => (b.pnl_pct || 0) - (a.pnl_pct || 0));

  // Summary stats
  const total = sorted.length;
  const wins = sorted.filter(t => (t.pnl_pct || 0) > 0).length;
  const losses = sorted.filter(t => (t.pnl_pct || 0) < 0).length;
  const wr = total > 0 ? (wins / total * 100).toFixed(1) : '0.0';
  const avgPnl = total > 0 ? (sorted.reduce((s, t) => s + (t.pnl_pct || 0), 0) / total).toFixed(2) : '0.00';
  const totalPnl = sorted.reduce((s, t) => s + (t.pnl_pct || 0), 0).toFixed(2);

  // Collect unique systems
  const systems = [...new Set(sorted.map(t => t.source_system || 'unknown'))];

  let h = '<h3>' + title + '</h3>';

  // Stats bar
  h += '<div class="trade-modal-stats">';
  h += '<div class="trade-modal-stat"><div class="tm-label">Total Trades</div><div class="tm-value">' + total + '</div></div>';
  h += '<div class="trade-modal-stat"><div class="tm-label">Win Rate</div><div class="tm-value" style="color:' + (parseFloat(wr) >= 50 ? 'var(--green)' : 'var(--red)') + ';">' + wr + '%</div></div>';
  h += '<div class="trade-modal-stat"><div class="tm-label">Avg PnL</div><div class="tm-value" style="color:' + (parseFloat(avgPnl) >= 0 ? 'var(--green)' : 'var(--red)') + ';">' + (parseFloat(avgPnl) >= 0 ? '+' : '') + avgPnl + '%</div></div>';
  h += '<div class="trade-modal-stat"><div class="tm-label">Total PnL</div><div class="tm-value" style="color:' + (parseFloat(totalPnl) >= 0 ? 'var(--green)' : 'var(--red)') + ';">' + (parseFloat(totalPnl) >= 0 ? '+' : '') + totalPnl + '%</div></div>';
  h += '<div class="trade-modal-stat"><div class="tm-label">Won / Lost</div><div class="tm-value"><span style="color:var(--green);">' + wins + '</span> / <span style="color:var(--red);">' + losses + '</span></div></div>';
  h += '<div class="trade-modal-stat"><div class="tm-label">Systems</div><div class="tm-value" style="font-size:12px;color:var(--cyan);">' + systems.join(', ').replace(/_/g,' ') + '</div></div>';
  h += '</div>';

  // Trade table
  h += '<div style="overflow-x:auto;max-height:55vh;overflow-y:auto;">';
  h += '<table><thead><tr>';
  h += '<th>Symbol</th><th>Direction</th><th>Entry Price</th><th>Exit Price</th>';
  h += '<th>PnL%</th><th>System</th><th>Entry Date (EST)</th><th>Close Date (EST)</th><th>Status</th>';
  h += '</tr></thead><tbody>';

  for (const t of sorted) {
    const pnl = t.pnl_pct || 0;
    const pnlColor = pnl > 0 ? 'var(--green)' : pnl < 0 ? 'var(--red)' : 'var(--text-dim)';
    const statusLabel = pnl > 0 ? 'WON' : pnl < 0 ? 'LOST' : 'FLAT';
    const statusColor = pnl > 0 ? 'var(--green)' : pnl < 0 ? 'var(--red)' : 'var(--text-dim)';
    const sym = (t.symbol || '').replace(/-USD$/,'').replace(/USDT$/,'').toUpperCase();
    const dir = (t.direction || 'LONG').toUpperCase();
    const entryP = t.entry_price != null ? parseFloat(t.entry_price).toFixed(t.entry_price > 100 ? 2 : 6) : '-';
    const exitP = t.close_price != null ? parseFloat(t.close_price).toFixed(t.close_price > 100 ? 2 : 6) : (t.exit_price != null ? parseFloat(t.exit_price).toFixed(t.exit_price > 100 ? 2 : 6) : '-');
    const entryDate = formatDateEST(t.timestamp || t.entry_time || t.created_at);
    const closeDate = formatDateEST(t.closed_at || t.close_time || t.exit_time);
    const sys = (t.source_system || 'unknown').replace(/_/g, ' ');

    h += '<tr>';
    h += '<td style="font-weight:600;">' + sym + '</td>';
    h += '<td style="color:' + (dir === 'LONG' ? 'var(--green)' : 'var(--red)') + ';font-weight:600;">' + dir + '</td>';
    h += '<td style="font-variant-numeric:tabular-nums;">' + entryP + '</td>';
    h += '<td style="font-variant-numeric:tabular-nums;">' + exitP + '</td>';
    h += '<td style="color:' + pnlColor + ';font-weight:700;">' + (pnl >= 0 ? '+' : '') + pnl.toFixed(2) + '%</td>';
    h += '<td style="font-size:11px;color:var(--cyan);">' + sys + '</td>';
    h += '<td style="font-size:11px;">' + entryDate + '</td>';
    h += '<td style="font-size:11px;">' + closeDate + '</td>';
    h += '<td style="font-weight:600;color:' + statusColor + ';">' + statusLabel + '</td>';
    h += '</tr>';
  }
  h += '</tbody></table></div>';

  content.innerHTML = h;
  overlay.classList.add('active');
  document.body.style.overflow = 'hidden';
}

function closeTradeModal() {
  document.getElementById('trade-modal-overlay').classList.remove('active');
  document.body.style.overflow = '';
}

// Close modal on Escape key
document.addEventListener('keydown', function(e) {
  if (e.key === 'Escape') closeTradeModal();
});

// ?? Tooltip text builders for permutation tables ??
function buildHeatmapTooltip(sym, level, picks) {
  const filtered = picks.filter(p => {
    const ps = (p.symbol || '').replace(/-USD$/,'').replace(/USDT$/,'').replace(/-/g,'').toUpperCase();
    return ps === sym && (p.agreement_count || 1) === level;
  });
  if (!filtered.length) return '';
  const systems = [...new Set(filtered.map(p => (p.source_system || 'unknown').replace(/_/g, ' ')))];
  const wins = filtered.filter(p => (p.pnl_pct || 0) > 0).length;
  const losses = filtered.filter(p => (p.pnl_pct || 0) <= 0).length;
  // Avg time from entry to close
  let totalMs = 0, timeCount = 0;
  filtered.forEach(p => {
    const entry = new Date(p.timestamp || p.entry_time || p.created_at);
    const close = new Date(p.closed_at || p.close_time || p.exit_time);
    if (!isNaN(entry.getTime()) && !isNaN(close.getTime())) {
      totalMs += close.getTime() - entry.getTime();
      timeCount++;
    }
  });
  const avgHrs = timeCount > 0 ? (totalMs / timeCount / 3600000).toFixed(1) : '-';
  let tip = 'Systems: ' + systems.join(', ') + '\n';
  tip += 'Trades: ' + filtered.length + ' | Won: ' + wins + ' | Lost: ' + losses + '\n';
  tip += 'Avg Hold Time: ' + avgHrs + (avgHrs !== '-' ? 'h' : '') + '\n';
  tip += '---\n';
  filtered.slice(0, 8).forEach(p => {
    const s = (p.symbol || '').replace(/-USD$/,'').replace(/USDT$/,'').toUpperCase();
    const pnl = (p.pnl_pct || 0);
    const sys = (p.source_system || '?').replace(/_/g,' ');
    tip += s + ' ' + (p.direction||'LONG') + ' ' + (pnl >= 0 ? '+' : '') + pnl.toFixed(2) + '% [' + sys + '] ' + formatDateEST(p.timestamp) + '\n';
  });
  if (filtered.length > 8) tip += '... +' + (filtered.length - 8) + ' more (click to see all)';
  return tip;
}

function buildAgreeLevelTooltip(levelLabel, picks, min, max) {
  const filtered = picks.filter(p => (p.agreement_count || 1) >= min && (p.agreement_count || 1) <= max);
  if (!filtered.length) return '';
  const systems = [...new Set(filtered.map(p => (p.source_system || 'unknown').replace(/_/g, ' ')))];
  const sysCounts = {};
  filtered.forEach(p => {
    const s = (p.source_system || 'unknown').replace(/_/g, ' ');
    sysCounts[s] = (sysCounts[s] || 0) + 1;
  });
  const topSystems = Object.entries(sysCounts).sort((a, b) => b[1] - a[1]).slice(0, 5);
  let tip = levelLabel + ' - ' + filtered.length + ' trades\n';
  tip += 'Top systems: ' + topSystems.map(([s, c]) => s + ' (' + c + ')').join(', ') + '\n';
  tip += '---\nSample trades:\n';
  const samples = [...filtered].sort((a, b) => Math.abs(b.pnl_pct || 0) - Math.abs(a.pnl_pct || 0)).slice(0, 6);
  samples.forEach(p => {
    const s = (p.symbol || '').replace(/-USD$/,'').replace(/USDT$/,'').toUpperCase();
    const pnl = (p.pnl_pct || 0);
    tip += s + ' ' + (pnl >= 0 ? '+' : '') + pnl.toFixed(2) + '% [' + (p.source_system||'?').replace(/_/g,' ') + '] ' + formatDateEST(p.timestamp) + '\n';
  });
  if (filtered.length > 6) tip += '... click for all ' + filtered.length + ' trades';
  return tip;
}

function buildPairTooltip(pairName, pairPicks) {
  if (!pairPicks || !pairPicks.length) return '';
  const symbols = [...new Set(pairPicks.map(p => (p.symbol || '').replace(/-USD$/,'').replace(/USDT$/,'').replace(/-/g,'').toUpperCase()))];
  const sorted = [...pairPicks].sort((a, b) => (b.pnl_pct || 0) - (a.pnl_pct || 0));
  const best = sorted[0];
  const worst = sorted[sorted.length - 1];
  const dates = pairPicks.map(p => new Date(p.timestamp || p.created_at)).filter(d => !isNaN(d.getTime()));
  const minDate = dates.length ? formatDateEST(new Date(Math.min(...dates.map(d => d.getTime()))).toISOString()) : '-';
  const maxDate = dates.length ? formatDateEST(new Date(Math.max(...dates.map(d => d.getTime()))).toISOString()) : '-';

  let tip = pairName.replace(/_/g, ' ') + '\n';
  tip += 'Shared symbols: ' + symbols.join(', ') + '\n';
  tip += 'Date range: ' + minDate + ' - ' + maxDate + '\n';
  tip += '---\n';
  if (best) tip += 'Best trade: ' + (best.symbol||'').replace(/-USD$/,'').replace(/USDT$/,'').toUpperCase() + ' ' + (best.pnl_pct >= 0 ? '+' : '') + (best.pnl_pct||0).toFixed(2) + '%\n';
  if (worst) tip += 'Worst trade: ' + (worst.symbol||'').replace(/-USD$/,'').replace(/USDT$/,'').toUpperCase() + ' ' + (worst.pnl_pct >= 0 ? '+' : '') + (worst.pnl_pct||0).toFixed(2) + '%\n';
  tip += 'Click for full trade list';
  return tip;
}

function renderPermutations() {
  const sysPerm = D.cross_system_permutations || {};
  const stratPerm = D.cross_strategy_permutations || {};
  const sysPerms = sysPerm.permutations || [];
  const stratPerms = stratPerm.permutations || [];
  const sysSummary = sysPerm.summary || {};
  const stratSummary = stratPerm.summary || {};

  if (!sysPerms.length && !stratPerms.length) {
    el('tab-permutations').innerHTML = '<div class="empty-state">No permutation data available yet.</div>';
    return;
  }

  // Trust tier colors
  const tierColor = t => ({'Highly Trusted':'#22c55e','Trusted':'#3b82f6','Promising':'#f59e0b','Unproven':'#6b7280'}[t] || '#6b7280');
  const trustScoreColor = s => s >= 70 ? '#22c55e' : s >= 50 ? '#f59e0b' : s >= 30 ? '#fb923c' : '#ef4444';
  const tierBadge = t => '<span style="display:inline-block;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:600;color:#fff;background:'+tierColor(t)+'">'+t+'</span>';

  // ?? Build Agreement Level Performance Analysis from closed picks ??
  function buildAgreementPerformance() {
    const closed = (D.picks?.recent_closed || []).slice();
    if (!closed.length) return '<div style="color:var(--text-dim);padding:12px;">No closed picks available for agreement analysis.</div>';

    // Compute agreement_count: how many systems flagged same symbol+direction within 24h window
    // First try to use existing agreement_count, otherwise compute it
    const hasAgreement = closed.some(p => (p.agreement_count || 0) > 0);
    if (!hasAgreement) {
      // Group by symbol+direction, then count overlaps within 24h
      const groups = {};
      closed.forEach(p => {
        const sym = (p.symbol || '').replace(/-USD$/,'').replace(/USDT$/,'').replace(/-/g,'').toUpperCase();
        const dir = (p.direction || 'LONG').toUpperCase();
        const key = sym + '|' + dir;
        if (!groups[key]) groups[key] = [];
        groups[key].push(p);
      });
      Object.values(groups).forEach(picks => {
        picks.forEach(p => {
          const ts = p.timestamp ? new Date(p.timestamp).getTime() : 0;
          const sys = p.source_system || '';
          let count = 0;
          const seenSystems = new Set([sys]);
          picks.forEach(q => {
            if (q === p) return;
            const qSys = q.source_system || '';
            if (seenSystems.has(qSys)) return;
            const qTs = q.timestamp ? new Date(q.timestamp).getTime() : 0;
            if (ts && qTs && Math.abs(ts - qTs) <= 86400000) {
              count++;
              seenSystems.add(qSys);
            } else if (!ts || !qTs) {
              count++;
              seenSystems.add(qSys);
            }
          });
          p.agreement_count = count + 1; // include self
        });
      });
    } else {
      closed.forEach(p => { p.agreement_count = p.agreement_count || 1; });
    }

    // Helper: calc stats for a set of picks
    function agreeStats(picks) {
      if (!picks.length) return { count: 0, wins: 0, winRate: 0, avgPnl: 0, totalPnl: 0, profitFactor: 0, bestSym: '-', worstSym: '-', bestPnl: 0, worstPnl: 0 };
      const wins = picks.filter(p => (p.pnl_pct || 0) > 0);
      const losses = picks.filter(p => (p.pnl_pct || 0) < 0);
      const totalPnl = picks.reduce((s, p) => s + (p.pnl_pct || 0), 0);
      const avgPnl = totalPnl / picks.length;
      const grossWin = wins.reduce((s, p) => s + (p.pnl_pct || 0), 0);
      const grossLoss = Math.abs(losses.reduce((s, p) => s + (p.pnl_pct || 0), 0));
      const pf = grossLoss > 0 ? grossWin / grossLoss : grossWin > 0 ? 999 : 0;
      // Best/worst symbol by avg pnl
      const symMap = {};
      picks.forEach(p => {
        const s = (p.symbol || '').replace(/-USD$/,'').replace(/USDT$/,'').toUpperCase();
        if (!symMap[s]) symMap[s] = { total: 0, pnl: 0 };
        symMap[s].total++;
        symMap[s].pnl += (p.pnl_pct || 0);
      });
      let bestSym = '-', worstSym = '-', bestAvg = -Infinity, worstAvg = Infinity;
      Object.entries(symMap).forEach(([sym, d]) => {
        const avg = d.pnl / d.total;
        if (d.total >= 2 && avg > bestAvg) { bestAvg = avg; bestSym = sym; }
        if (d.total >= 2 && avg < worstAvg) { worstAvg = avg; worstSym = sym; }
      });
      return { count: picks.length, wins: wins.length, winRate: wins.length / picks.length * 100, avgPnl, totalPnl, profitFactor: pf, bestSym, worstSym, bestPnl: bestAvg === -Infinity ? 0 : bestAvg, worstPnl: worstAvg === Infinity ? 0 : worstAvg };
    }

    const fmtP = (v, d) => (d === undefined ? 2 : d, v.toFixed(d === undefined ? 2 : d));
    const pnlCls = v => v > 0 ? 'pnl-pos' : v < 0 ? 'pnl-neg' : 'pnl-zero';

    // ?? 1. Agreement Level Performance Table ??
    const levels = [
      { label: 'Solo (1 system)', min: 1, max: 1 },
      { label: '2 systems', min: 2, max: 2 },
      { label: '3 systems', min: 3, max: 3 },
      { label: '4 systems', min: 4, max: 4 },
      { label: '5+ systems', min: 5, max: 999 }
    ];
    const levelData = levels.map(l => {
      const picks = closed.filter(p => p.agreement_count >= l.min && p.agreement_count <= l.max);
      return { ...l, ...agreeStats(picks) };
    }).filter(l => l.count > 0);

    // Find best level by risk-adjusted: highest (WR * avgPnl) with min 3 trades
    let bestLevel = null, bestScore = -Infinity;
    levelData.forEach(l => {
      if (l.count >= 3) {
        const score = l.winRate * (l.avgPnl > 0 ? l.avgPnl : 0) + l.profitFactor * 10;
        if (score > bestScore) { bestScore = score; bestLevel = l.label; }
      }
    });

    let h = '<div style="margin-bottom:32px;border:1px solid var(--border);border-radius:12px;padding:20px;background:var(--card);">';
    h += '<h3 style="font-size:18px;color:#a78bfa;margin-bottom:4px;display:flex;align-items:center;gap:8px;">Agreement Level Performance <span style="font-size:12px;color:var(--text-dim);font-weight:400;">(Backtested on ' + closed.length + ' Closed Picks)</span></h3>';
    h += '<p style="font-size:12px;color:var(--text-dim);margin-bottom:16px;">If you traded based on cross-system agreement, which combination performs best?</p>';

    // Sort state for agreement tables
    let agreeSortKey = 'totalPnl';
    let agreeSortDir = -1;

    // Table
    h += '<div style="overflow-x:auto;margin-bottom:20px;"><table class="data-table" id="agree-level-table"><thead><tr style="border-bottom:2px solid var(--border);">';
    h += '<th style="padding:8px 10px;cursor:pointer;white-space:nowrap;" data-agree-sort="label">Agreement Level</th>';
    h += '<th class="num" style="cursor:pointer;" data-agree-sort="count"># Trades</th>';
    h += '<th class="num" style="cursor:pointer;" data-agree-sort="winRate">Win Rate</th>';
    h += '<th class="num" style="cursor:pointer;" data-agree-sort="avgPnl">Avg PnL%</th>';
    h += '<th class="num" style="cursor:pointer;" data-agree-sort="totalPnl">Total PnL%</th>';
    h += '<th class="num" style="cursor:pointer;" data-agree-sort="profitFactor">Profit Factor</th>';
    h += '<th style="cursor:pointer;" data-agree-sort="bestSym">Best Symbol</th>';
    h += '<th style="cursor:pointer;" data-agree-sort="worstSym">Worst Symbol</th>';
    h += '</tr></thead><tbody>';
    levelData.forEach(l => {
      const isBest = l.label === bestLevel;
      const rowBg = isBest ? 'rgba(167,139,250,0.15)' : l.totalPnl > 0 ? 'rgba(76,175,80,0.06)' : l.totalPnl < 0 ? 'rgba(244,67,54,0.06)' : '';
      const border = isBest ? 'border-left:3px solid #a78bfa;' : '';
      const lvlPicks = closed.filter(p => p.agreement_count >= l.min && p.agreement_count <= l.max);
      const tipText = buildAgreeLevelTooltip(l.label, closed, l.min, l.max).replace(/"/g, '&quot;');
      h += '<tr style="background:'+rowBg+';'+border+'cursor:pointer;" title="'+tipText+'" onclick="showTradeModal(\'Agreement: '+l.label.replace(/'/g,"\\'")+'\', window.__agreeLevelPicks_'+l.min+'_'+l.max+')">';
      h += '<td style="padding:8px 10px;font-weight:600;">'+l.label+(isBest ? ' <span style="color:#a78bfa;font-size:10px;">BEST</span>' : '')+'</td>';
      h += '<td class="num">'+l.count+'</td>';
      h += '<td class="num" style="color:'+(l.winRate >= 55 ? 'var(--green)' : l.winRate >= 45 ? 'var(--yellow)' : 'var(--red)')+';">'+Math.min(l.winRate, 100).toFixed(1)+'%</td>';
      h += '<td class="num '+pnlCls(l.avgPnl)+'">'+(l.avgPnl >= 0 ? '+' : '')+l.avgPnl.toFixed(2)+'%</td>';
      h += '<td class="num '+pnlCls(l.totalPnl)+'"><strong>'+(l.totalPnl >= 0 ? '+' : '')+l.totalPnl.toFixed(1)+'%</strong></td>';
      h += '<td class="num" style="color:'+(l.profitFactor >= 1.5 ? 'var(--green)' : l.profitFactor >= 1 ? 'var(--yellow)' : 'var(--red)')+';">'+(l.profitFactor >= 999 ? '&#8734;' : l.profitFactor.toFixed(2))+'</td>';
      h += '<td style="font-size:12px;color:var(--green);">'+l.bestSym+'</td>';
      h += '<td style="font-size:12px;color:var(--red);">'+l.worstSym+'</td>';
      h += '</tr>';
      // Store picks on window for onclick access
      window['__agreeLevelPicks_'+l.min+'_'+l.max] = lvlPicks;
    });
    h += '</tbody></table></div>';

    // ?? 2. System Combination Analysis ??
    h += '<h4 style="font-size:15px;color:var(--cyan);margin-bottom:8px;">System Pair Performance</h4>';
    h += '<p style="font-size:12px;color:var(--text-dim);margin-bottom:12px;">For each pair of systems that traded the same symbol+direction: combined win rate and PnL.</p>';

    // Group closed picks by symbol+direction
    const symDirGroups = {};
    closed.forEach(p => {
      const sym = (p.symbol || '').replace(/-USD$/,'').replace(/USDT$/,'').replace(/-/g,'').toUpperCase();
      const dir = (p.direction || 'LONG').toUpperCase();
      const key = sym + '|' + dir;
      if (!symDirGroups[key]) symDirGroups[key] = [];
      symDirGroups[key].push(p);
    });

    // Find pairs
    const pairMap = {};
    Object.values(symDirGroups).forEach(picks => {
      // Get unique systems in this group
      const systemPicks = {};
      picks.forEach(p => {
        const sys = p.source_system || 'unknown';
        if (!systemPicks[sys]) systemPicks[sys] = [];
        systemPicks[sys].push(p);
      });
      const systems = Object.keys(systemPicks);
      // Generate pairs
      for (let i = 0; i < systems.length; i++) {
        for (let j = i + 1; j < systems.length; j++) {
          const pairKey = [systems[i], systems[j]].sort().join(' + ');
          if (!pairMap[pairKey]) pairMap[pairKey] = [];
          // Add all picks from both systems in this group
          pairMap[pairKey].push(...systemPicks[systems[i]], ...systemPicks[systems[j]]);
        }
      }
    });

    // Deduplicate picks in each pair (same pick could appear from multiple groups)
    Object.keys(pairMap).forEach(key => {
      const seen = new Set();
      pairMap[key] = pairMap[key].filter(p => {
        const id = (p.symbol||'') + '|' + (p.timestamp||'') + '|' + (p.source_system||'');
        if (seen.has(id)) return false;
        seen.add(id);
        return true;
      });
    });

    const pairEntries = Object.entries(pairMap).map(([name, picks]) => {
      const stats = agreeStats(picks);
      return { name, ...stats };
    }).filter(p => p.count >= 2);

    // Top 10 best
    const bestPairs = [...pairEntries].sort((a, b) => b.totalPnl - a.totalPnl).slice(0, 10);
    // Top 5 worst
    const worstPairs = [...pairEntries].sort((a, b) => a.totalPnl - b.totalPnl).slice(0, 5);

    if (bestPairs.length) {
      h += '<div style="display:flex;flex-wrap:wrap;gap:20px;margin-bottom:16px;">';
      // Best pairs table
      h += '<div style="flex:1;min-width:400px;"><h5 style="font-size:13px;color:var(--green);margin-bottom:6px;">Top 10 Best Performing System Pairs</h5>';
      h += '<div style="overflow-x:auto;"><table class="data-table" id="agree-best-pairs"><thead><tr>';
      h += '<th style="cursor:pointer;" data-pair-sort="name">System Pair</th>';
      h += '<th class="num" style="cursor:pointer;" data-pair-sort="count">Shared Picks</th>';
      h += '<th class="num" style="cursor:pointer;" data-pair-sort="winRate">Win Rate</th>';
      h += '<th class="num" style="cursor:pointer;" data-pair-sort="avgPnl">Avg PnL%</th>';
      h += '<th class="num" style="cursor:pointer;" data-pair-sort="totalPnl">Total PnL%</th>';
      h += '<th class="num" style="cursor:pointer;" data-pair-sort="profitFactor">PF</th>';
      h += '</tr></thead><tbody>';
      bestPairs.forEach((p, i) => {
        const rowBg = i === 0 ? 'rgba(167,139,250,0.12)' : p.totalPnl > 0 ? 'rgba(76,175,80,0.06)' : 'rgba(244,67,54,0.06)';
        const pairKey = '__bestPairPicks_' + i;
        window[pairKey] = pairMap[p.name] || [];
        const tipText = buildPairTooltip(p.name, pairMap[p.name] || []).replace(/"/g, '&quot;');
        h += '<tr style="background:'+rowBg+';cursor:pointer;" title="'+tipText+'" onclick="showTradeModal(\'System Pair: '+p.name.replace(/_/g,' ').replace(/'/g,"\\'")+'\', window.'+pairKey+')">';
        h += '<td style="padding:6px 10px;font-weight:600;font-size:12px;">'+p.name.replace(/_/g,' ')+(i === 0 ? ' <span style="color:#a78bfa;font-size:10px;">OPTIMAL</span>' : '')+'</td>';
        h += '<td class="num">'+p.count+'</td>';
        h += '<td class="num" style="color:'+(p.winRate >= 55 ? 'var(--green)' : p.winRate >= 45 ? 'var(--yellow)' : 'var(--red)')+';">'+p.winRate.toFixed(1)+'%</td>';
        h += '<td class="num '+pnlCls(p.avgPnl)+'">'+(p.avgPnl >= 0 ? '+' : '')+p.avgPnl.toFixed(2)+'%</td>';
        h += '<td class="num '+pnlCls(p.totalPnl)+'"><strong>'+(p.totalPnl >= 0 ? '+' : '')+p.totalPnl.toFixed(1)+'%</strong></td>';
        h += '<td class="num" style="color:'+(p.profitFactor >= 1.5 ? 'var(--green)' : p.profitFactor >= 1 ? 'var(--yellow)' : 'var(--red)')+';">'+(p.profitFactor >= 999 ? '&#8734;' : p.profitFactor.toFixed(2))+'</td>';
        h += '</tr>';
      });
      h += '</tbody></table></div></div>';

      // Worst pairs table
      if (worstPairs.length) {
        h += '<div style="flex:0 0 auto;min-width:350px;"><h5 style="font-size:13px;color:var(--red);margin-bottom:6px;">Top 5 Worst Performing System Pairs</h5>';
        h += '<div style="overflow-x:auto;"><table class="data-table"><thead><tr>';
        h += '<th>System Pair</th><th class="num">Shared</th><th class="num">Win Rate</th><th class="num">Total PnL%</th><th class="num">PF</th>';
        h += '</tr></thead><tbody>';
        worstPairs.forEach((p, i) => {
          const wpKey = '__worstPairPicks_' + i;
          window[wpKey] = pairMap[p.name] || [];
          const tipText = buildPairTooltip(p.name, pairMap[p.name] || []).replace(/"/g, '&quot;');
          h += '<tr style="background:rgba(244,67,54,0.06);cursor:pointer;" title="'+tipText+'" onclick="showTradeModal(\'System Pair: '+p.name.replace(/_/g,' ').replace(/'/g,"\\'")+'\', window.'+wpKey+')">';
          h += '<td style="padding:6px 10px;font-size:12px;">'+p.name.replace(/_/g,' ')+'</td>';
          h += '<td class="num">'+p.count+'</td>';
          h += '<td class="num" style="color:'+(p.winRate >= 50 ? 'var(--green)' : 'var(--red)')+';">'+p.winRate.toFixed(1)+'%</td>';
          h += '<td class="num '+pnlCls(p.totalPnl)+'">'+(p.totalPnl >= 0 ? '+' : '')+p.totalPnl.toFixed(1)+'%</td>';
          h += '<td class="num" style="color:'+(p.profitFactor >= 1 ? 'var(--green)' : 'var(--red)')+';">'+(p.profitFactor >= 999 ? '&#8734;' : p.profitFactor.toFixed(2))+'</td>';
          h += '</tr>';
        });
        h += '</tbody></table></div></div>';
      }
      h += '</div>';
    } else {
      h += '<div style="color:var(--text-dim);padding:8px;font-size:13px;">Not enough shared picks to analyze system pairs.</div>';
    }

    // ?? 3. Per-Symbol Agreement Heatmap (from closed picks) ??
    h += '<h4 style="font-size:15px;color:var(--yellow);margin:20px 0 8px;">Per-Symbol Agreement Heatmap <span style="font-size:11px;color:#888;font-weight:normal;">(HISTORICAL - backtested on closed picks)</span></h4>';
    h += '<p style="font-size:12px;color:var(--text-dim);margin-bottom:12px;">Shows how past trades performed at each agreement level per symbol. Use this to decide whether to trade a NEW signal: e.g. if 3-system agreement on BTC historically wins 65% of the time, a new 3-system BTC signal is likely worth taking. <b>This is NOT live picks</b> - it\'s historical performance to guide your decisions. Only symbols with 3+ closed trades shown.</p>';

    const symAgreeMap = {};
    const agreeLvls = new Set();
    closed.forEach(p => {
      const sym = (p.symbol || '').replace(/-USD$/,'').replace(/USDT$/,'').replace(/-/g,'').toUpperCase();
      if (!sym) return;
      const agree = Math.min(p.agreement_count || 1, 5);
      agreeLvls.add(agree);
      if (!symAgreeMap[sym]) symAgreeMap[sym] = {};
      if (!symAgreeMap[sym][agree]) symAgreeMap[sym][agree] = { wins: 0, total: 0, pnl: 0 };
      symAgreeMap[sym][agree].total++;
      symAgreeMap[sym][agree].pnl += (p.pnl_pct || 0);
      if ((p.pnl_pct || 0) > 0) symAgreeMap[sym][agree].wins++;
    });

    const heatLevels = [...agreeLvls].sort((a, b) => a - b);
    const heatSymbols = Object.keys(symAgreeMap).filter(s => {
      const total = heatLevels.reduce((n, l) => n + (symAgreeMap[s][l]?.total || 0), 0);
      return total >= 3;
    }).sort((a, b) => {
      const aPnl = heatLevels.reduce((s, l) => s + (symAgreeMap[a][l]?.pnl || 0), 0);
      const bPnl = heatLevels.reduce((s, l) => s + (symAgreeMap[b][l]?.pnl || 0), 0);
      return bPnl - aPnl;
    });

    if (heatSymbols.length) {
      h += '<div style="overflow-x:auto;"><table class="data-table"><thead><tr>';
      h += '<th style="padding:6px 10px;">Symbol</th>';
      heatLevels.forEach(l => {
        h += '<th style="padding:6px 10px;text-align:center;">'+(l === 1 ? '1 (Solo)' : l >= 5 ? '5+' : l+'-Sys')+'</th>';
      });
      h += '<th style="padding:6px 10px;text-align:center;">Total PnL</th>';
      h += '</tr></thead><tbody>';

      // Store closed picks on window for heatmap onclick
      window.__heatmapClosed = closed;
      let heatCellIdx = 0;
      heatSymbols.forEach(sym => {
        let totalSymPnl = 0;
        h += '<tr style="border-bottom:1px solid var(--border);">';
        h += '<td style="padding:6px 10px;font-weight:600;">'+sym+'</td>';
        heatLevels.forEach(l => {
          const d = symAgreeMap[sym][l];
          if (!d || d.total === 0) {
            h += '<td style="padding:6px 10px;text-align:center;color:var(--text-dim);">&mdash;</td>';
          } else {
            totalSymPnl += d.pnl;
            const avgP = d.pnl / d.total;
            const bgR = avgP >= 0 ? '34,197,94' : '239,68,68';
            const alpha = Math.min(0.35, 0.1 + Math.abs(avgP) / 20 * 0.25);
            // Collect picks for this cell
            const cellPicks = closed.filter(p => {
              const ps = (p.symbol || '').replace(/-USD$/,'').replace(/USDT$/,'').replace(/-/g,'').toUpperCase();
              return ps === sym && Math.min(p.agreement_count || 1, 5) === l;
            });
            const cellKey = '__heatCell_' + heatCellIdx++;
            window[cellKey] = cellPicks;
            const tipText = buildHeatmapTooltip(sym, l, closed).replace(/"/g, '&quot;');
            h += '<td style="padding:6px 10px;text-align:center;background:rgba('+bgR+','+alpha.toFixed(2)+');cursor:pointer;" title="'+tipText+'" onclick="showTradeModal(\''+sym+' - '+(l >= 5 ? '5+' : l)+'-System Agreement\', window.'+cellKey+')"><span style="font-weight:600;color:'+(avgP >= 0 ? 'var(--green)' : 'var(--red)')+';">'+(avgP >= 0 ? '+' : '')+avgP.toFixed(2)+'%</span><br><span style="font-size:10px;color:var(--text-dim);">n='+d.total+' | '+(d.wins/d.total*100).toFixed(0)+'% WR</span></td>';
          }
        });
        totalSymPnl = heatLevels.reduce((s, l) => s + (symAgreeMap[sym][l]?.pnl || 0), 0);
        // Sym total row - onclick shows all trades for this symbol
        const symAllPicks = closed.filter(p => {
          const ps = (p.symbol || '').replace(/-USD$/,'').replace(/USDT$/,'').replace(/-/g,'').toUpperCase();
          return ps === sym;
        });
        const symKey = '__heatSym_' + sym;
        window[symKey] = symAllPicks;
        h += '<td class="num '+pnlCls(totalSymPnl)+'" style="padding:6px 10px;text-align:center;font-weight:600;cursor:pointer;" onclick="showTradeModal(\'All Trades: '+sym+'\', window.'+symKey+')">'+(totalSymPnl >= 0 ? '+' : '')+totalSymPnl.toFixed(1)+'%</td>';
        h += '</tr>';
      });
      h += '</tbody></table></div>';
    } else {
      h += '<div style="color:var(--text-dim);padding:8px;font-size:13px;">Insufficient data for per-symbol heatmap (need 3+ trades per symbol).</div>';
    }

    // ?? 4. Verdict Box ??
    const bestLevelData = levelData.find(l => l.label === bestLevel);
    const optimalPair = bestPairs.length ? bestPairs[0] : null;
    h += '<div style="margin-top:20px;padding:16px 20px;background:linear-gradient(135deg,rgba(167,139,250,0.08),rgba(59,130,246,0.08));border:1px solid rgba(167,139,250,0.3);border-radius:10px;">';
    h += '<h4 style="font-size:14px;color:#a78bfa;margin-bottom:8px;">Verdict: Optimal Agreement Strategy</h4>';
    if (bestLevelData) {
      h += '<p style="font-size:13px;color:var(--text);line-height:1.6;">Based on <strong>'+closed.length+'</strong> closed picks, trading with <strong style="color:#a78bfa;">'+bestLevel+'</strong> agreement produces the best risk-adjusted returns: ';
      h += '<strong style="color:'+(bestLevelData.winRate >= 50 ? 'var(--green)' : 'var(--red)')+';">'+bestLevelData.winRate.toFixed(1)+'% WR</strong>, ';
      h += '<strong style="color:'+pnlCls(bestLevelData.avgPnl)+'">'+(bestLevelData.avgPnl >= 0 ? '+' : '')+bestLevelData.avgPnl.toFixed(2)+'% avg PnL</strong>, ';
      h += '<strong style="color:'+(bestLevelData.profitFactor >= 1 ? 'var(--green)' : 'var(--red)')+';">'+(bestLevelData.profitFactor >= 999 ? '&#8734;' : bestLevelData.profitFactor.toFixed(2))+' profit factor</strong>.';
      if (optimalPair) {
        h += ' The optimal system pair is <strong style="color:var(--cyan);">'+optimalPair.name.replace(/_/g,' ')+'</strong> ('+optimalPair.winRate.toFixed(1)+'% WR, '+(optimalPair.totalPnl >= 0 ? '+' : '')+optimalPair.totalPnl.toFixed(1)+'% total PnL).';
      }
      h += '</p>';
    } else {
      h += '<p style="font-size:13px;color:var(--text-dim);">Not enough data to determine optimal agreement level (need at least 3 trades per level).</p>';
    }
    h += '</div>';

    h += '</div>'; // close main container
    return h;
  }

  // Compute summary across all perms
  const allPerms = sysPerms.concat(stratPerms);
  const withTrades = allPerms.filter(p => p.total_trades > 0);
  const totalPortfolios = allPerms.length;
  const bestPerformer = withTrades.length ? withTrades.reduce((a,b) => a.trust_score > b.trust_score ? a : b) : null;
  const worstPerformer = withTrades.length ? withTrades.reduce((a,b) => a.trust_score < b.trust_score ? a : b) : null;
  const avgWR = withTrades.length ? (withTrades.reduce((s,p) => s + p.win_rate, 0) / withTrades.length).toFixed(1) : '0.0';

  // Sort state
  let sortKey = 'trust_score';
  let sortDir = -1; // descending

  function buildTable(perms, type) {
    const sorted = [...perms].sort((a, b) => {
      let av = a[sortKey] ?? 0, bv = b[sortKey] ?? 0;
      if (sortKey === 'active_picks_count') { av = Array.isArray(a.active_picks) ? a.active_picks.length : (a.active_picks||0); bv = Array.isArray(b.active_picks) ? b.active_picks.length : (b.active_picks||0); }
      if (typeof av === 'string') return av.localeCompare(bv) * sortDir;
      return ((av||0) - (bv||0)) * sortDir;
    });
    let html = '<div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-size:13px;">';
    html += '<thead><tr style="border-bottom:2px solid var(--border);text-align:left;">';
    const cols = [
      {key:'name',label:'Name'},
      {key:'category',label:'Category'},
      {key:'min_agreement',label:'Agreement'},
      {key:'total_trades',label:'Trades'},
      {key:'win_rate',label:'Win Rate'},
      {key:'total_pnl',label:'Total PnL'},
      {key:'profit_factor',label:'PF'},
      {key:'avg_pnl',label:'Expectancy'},
      {key:'trust_score',label:'Trust Score'},
      {key:'trust_tier',label:'Tier'},
      {key:'active_picks_count',label:'Active'}
    ];
    for (const c of cols) {
      const arrow = sortKey === c.key ? (sortDir > 0 ? ' \\u25B2' : ' \\u25BC') : '';
      html += '<th style="padding:8px 10px;color:var(--text-dim);font-size:11px;text-transform:uppercase;cursor:pointer;white-space:nowrap;" data-sort-key="'+c.key+'" data-sort-type="'+type+'">'+c.label+arrow+'</th>';
    }
    html += '</tr></thead><tbody>';

    for (const p of sorted) {
      const tierBg = tierColor(p.trust_tier);
      const rowBg = p.total_trades > 0 ? 'rgba(' + (p.trust_tier === 'Highly Trusted' ? '34,197,94' : p.trust_tier === 'Trusted' ? '59,130,246' : p.trust_tier === 'Promising' ? '245,158,11' : '107,114,128') + ',0.06)' : 'transparent';
      const cat = type === 'strategy' ? (p.category || '-') : (p.systems?.length === 1 ? 'solo' : p.systems?.length === 2 ? 'pair' : p.systems?.length >= 3 ? (p.name.toLowerCase().includes('flex') ? 'flexible' : 'triplet') : '-');
      const catBadge = '<span style="display:inline-block;padding:1px 6px;border-radius:3px;font-size:10px;font-weight:600;background:var(--card-hover);color:var(--text-dim);text-transform:uppercase;">'+cat+'</span>';
      const wrColor = p.win_rate >= 60 ? 'var(--green)' : p.win_rate >= 45 ? 'var(--yellow)' : p.win_rate > 0 ? 'var(--red)' : 'var(--text-dim)';
      const pnlColor = p.total_pnl > 0 ? 'var(--green)' : p.total_pnl < 0 ? 'var(--red)' : 'var(--text-dim)';
      const expColor = (p.avg_pnl||0) >= 0 ? 'var(--green)' : 'var(--red)';
      const pfColor = (p.profit_factor||0) >= 1 ? 'var(--green)' : (p.profit_factor||0) > 0 ? 'var(--red)' : 'var(--text-dim)';
      const activeCount = Array.isArray(p.active_picks) ? p.active_picks.length : (p.active_picks || 0);
      html += '<tr style="border-bottom:1px solid var(--border);background:'+rowBg+';">';
      html += '<td style="padding:8px 10px;font-weight:600;white-space:nowrap;">'+p.name+'</td>';
      html += '<td style="padding:8px 10px;">'+catBadge+'</td>';
      html += '<td style="padding:8px 10px;text-align:center;"><span style="background:var(--card-hover);padding:2px 8px;border-radius:4px;font-weight:600;">'+p.min_agreement+'</span></td>';
      html += '<td style="padding:8px 10px;text-align:center;font-variant-numeric:tabular-nums;">'+p.total_trades+'</td>';
      html += '<td style="padding:8px 10px;text-align:center;color:'+wrColor+';font-weight:600;">'+fmt(p.win_rate)+'%</td>';
      html += '<td style="padding:8px 10px;text-align:right;color:'+pnlColor+';font-weight:600;font-variant-numeric:tabular-nums;">'+(p.total_pnl >= 0 ? '+' : '')+fmt(p.total_pnl,1)+'%</td>';
      html += '<td style="padding:8px 10px;text-align:center;color:'+pfColor+';">'+(p.profit_factor != null ? fmt(p.profit_factor,2) : '\u2014')+'</td>';
      html += '<td style="padding:8px 10px;text-align:center;color:'+expColor+';">'+(p.avg_pnl != null ? (p.avg_pnl >= 0 ? '+' : '') + fmt(p.avg_pnl,2) + '%' : '\u2014')+'</td>';
      html += '<td style="padding:8px 10px;text-align:center;"><span style="display:inline-block;min-width:36px;padding:3px 8px;border-radius:6px;font-weight:700;color:#fff;background:'+trustScoreColor(p.trust_score)+';">'+fmt(p.trust_score,0)+'</span></td>';
      html += '<td style="padding:8px 10px;">'+tierBadge(p.trust_tier)+'</td>';
      html += '<td style="padding:8px 10px;text-align:center;">'+activeCount+'</td>';
      html += '</tr>';
    }
    html += '</tbody></table></div>';
    return html;
  }

  // Build per-symbol heatmap from closed picks
  function buildSymbolHeatmap() {
    const symAgree = {};
    const agreeLevels = new Set();
    for (const p of sysPerms) {
      const agree = p.min_agreement;
      agreeLevels.add(agree);
      for (const pick of (p.closed_picks || [])) {
        const sym = (pick.symbol || '').replace(/-USD$/,'').replace(/USDT$/,'').replace(/-/g,'').toUpperCase();
        if (!sym) continue;
        if (!symAgree[sym]) symAgree[sym] = {};
        if (!symAgree[sym][agree]) symAgree[sym][agree] = {wins:0,total:0};
        symAgree[sym][agree].total++;
        if ((pick.pnl_pct || 0) > 0) symAgree[sym][agree].wins++;
      }
    }
    // Also include strategy perms
    for (const p of stratPerms) {
      const agree = p.min_agreement;
      agreeLevels.add(agree);
      for (const pick of (p.closed_picks || [])) {
        const sym = (pick.symbol || '').replace(/-USD$/,'').replace(/USDT$/,'').replace(/-/g,'').toUpperCase();
        if (!sym) continue;
        if (!symAgree[sym]) symAgree[sym] = {};
        if (!symAgree[sym][agree]) symAgree[sym][agree] = {wins:0,total:0};
        symAgree[sym][agree].total++;
        if ((pick.pnl_pct || 0) > 0) symAgree[sym][agree].wins++;
      }
    }

    const levels = [...agreeLevels].sort((a,b) => a - b);
    // Filter to symbols with at least 5 trades
    const symbols = Object.keys(symAgree).filter(s => {
      const total = levels.reduce((n, l) => n + (symAgree[s][l]?.total || 0), 0);
      return total >= 5;
    }).sort((a, b) => {
      // Sort by best WR at any level
      const bestA = Math.max(...levels.map(l => symAgree[a][l] ? symAgree[a][l].wins / symAgree[a][l].total * 100 : 0));
      const bestB = Math.max(...levels.map(l => symAgree[b][l] ? symAgree[b][l].wins / symAgree[b][l].total * 100 : 0));
      return bestB - bestA;
    });

    if (!symbols.length) return '<div style="color:var(--text-dim);padding:12px;">Insufficient data for per-symbol heatmap (need 5+ trades per symbol).</div>';

    let html = '<div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:13px;">';
    html += '<thead><tr style="border-bottom:2px solid var(--border);"><th style="padding:8px 10px;text-align:left;color:var(--text-dim);font-size:11px;text-transform:uppercase;">Symbol</th>';
    for (const l of levels) {
      html += '<th style="padding:8px 10px;text-align:center;color:var(--text-dim);font-size:11px;">' + (l === 1 ? '1 (Solo)' : l + '-Sys') + '</th>';
    }
    html += '<th style="padding:8px 10px;text-align:center;color:var(--text-dim);font-size:11px;">Best Level</th>';
    html += '</tr></thead><tbody>';

    for (const sym of symbols) {
      let bestLevel = null, bestWR = -1;
      html += '<tr style="border-bottom:1px solid var(--border);">';
      html += '<td style="padding:6px 10px;font-weight:600;">' + sym + '</td>';
      for (const l of levels) {
        const d = symAgree[sym][l];
        if (!d || d.total === 0) {
          html += '<td style="padding:6px 10px;text-align:center;color:var(--text-dim);">&mdash;</td>';
        } else {
          const wr = d.wins / d.total * 100;
          if (wr > bestWR) { bestWR = wr; bestLevel = l; }
          // Heatmap color: green for high WR, red for low
          const r = wr >= 60 ? 34 : wr >= 45 ? 245 : 239;
          const g = wr >= 60 ? 197 : wr >= 45 ? 158 : 68;
          const b2 = wr >= 60 ? 94 : wr >= 45 ? 11 : 68;
          const alpha = Math.min(0.4, 0.15 + (d.total / 100) * 0.25);
          html += '<td style="padding:6px 10px;text-align:center;background:rgba('+r+','+g+','+b2+','+alpha.toFixed(2)+');"><span style="font-weight:600;color:'+(wr >= 60 ? 'var(--green)' : wr >= 45 ? 'var(--yellow)' : 'var(--red)')+';">'+wr.toFixed(1)+'%</span><br><span style="font-size:10px;color:var(--text-dim);">n='+d.total+'</span></td>';
        }
      }
      // Best level column
      if (bestLevel !== null) {
        html += '<td style="padding:6px 10px;text-align:center;"><span style="background:var(--card-hover);padding:2px 8px;border-radius:4px;font-weight:700;color:var(--cyan);">' + (bestLevel === 1 ? 'Solo' : bestLevel + '-Sys') + '</span></td>';
      } else {
        html += '<td style="padding:6px 10px;text-align:center;color:var(--text-dim);">&mdash;</td>';
      }
      html += '</tr>';
    }
    html += '</tbody></table></div>';
    return html;
  }

  // Main layout
  let html = '';

  // ?? Agreement Level Performance Analysis (Backtested on Closed Picks) ??
  html += buildAgreementPerformance();

  // Summary cards
  html += '<div class="summary-row" style="margin-bottom:20px;">';
  html += '<div class="stat-card"><div class="label">Total Portfolios</div><div class="value">'+totalPortfolios+'</div></div>';
  html += '<div class="stat-card"><div class="label">With Trades</div><div class="value">'+withTrades.length+'</div></div>';
  html += '<div class="stat-card"><div class="label">Best Performer</div><div class="value" style="font-size:16px;color:'+tierColor(bestPerformer?.trust_tier)+'">'+(bestPerformer ? bestPerformer.name : '\u2014')+'</div><div style="font-size:12px;color:var(--text-dim);margin-top:2px;">'+(bestPerformer ? 'Trust: ' + fmt(bestPerformer.trust_score,0) + ' | WR: ' + fmt(bestPerformer.win_rate) + '%' : '')+'</div></div>';
  html += '<div class="stat-card"><div class="label">Worst Performer</div><div class="value" style="font-size:16px;color:'+tierColor(worstPerformer?.trust_tier)+'">'+(worstPerformer ? worstPerformer.name : '\u2014')+'</div><div style="font-size:12px;color:var(--text-dim);margin-top:2px;">'+(worstPerformer ? 'Trust: ' + fmt(worstPerformer.trust_score,0) + ' | WR: ' + fmt(worstPerformer.win_rate) + '%' : '')+'</div></div>';
  html += '<div class="stat-card"><div class="label">Avg Win Rate</div><div class="value '+(parseFloat(avgWR) >= 50 ? 'positive' : 'negative')+'">'+avgWR+'%</div></div>';
  html += '</div>';

  // System Permutations section
  html += '<div style="margin-bottom:24px;">';
  html += '<h3 style="font-size:16px;color:var(--cyan);margin-bottom:4px;display:flex;align-items:center;gap:8px;">System Permutations <span style="font-size:12px;color:var(--text-dim);font-weight:400;">' + sysPerms.length + ' portfolios | ' + (sysSummary.highly_trusted||0) + ' highly trusted, ' + (sysSummary.trusted||0) + ' trusted</span></h3>';
  html += '<div id="perm-sys-table">' + buildTable(sysPerms, 'system') + '</div>';
  html += '</div>';

  // Strategy Permutations section
  html += '<div style="margin-bottom:24px;">';
  html += '<h3 style="font-size:16px;color:var(--purple);margin-bottom:4px;display:flex;align-items:center;gap:8px;">Strategy Permutations <span style="font-size:12px;color:var(--text-dim);font-weight:400;">' + stratPerms.length + ' portfolios | ' + (stratSummary.highly_trusted||0) + ' highly trusted, ' + (stratSummary.trusted||0) + ' trusted</span></h3>';
  html += '<div id="perm-strat-table">' + buildTable(stratPerms, 'strategy') + '</div>';
  html += '</div>';

  // Per-Symbol Heatmap
  html += '<div style="margin-bottom:24px;">';
  html += '<h3 style="font-size:16px;color:var(--yellow);margin-bottom:8px;">Per-Symbol Performance by Agreement Level</h3>';
  html += '<p style="font-size:12px;color:var(--text-dim);margin-bottom:12px;">Which agreement level works best for each symbol? Cells show Win Rate with sample size. Only symbols with 5+ total trades shown.</p>';
  html += buildSymbolHeatmap();
  html += '</div>';

  el('tab-permutations').innerHTML = html;

  // Wire sort headers via event delegation
  el('tab-permutations').addEventListener('click', function(e) {
    const th = e.target.closest('th[data-sort-key]');
    if (!th) return;
    const key = th.dataset.sortKey;
    if (sortKey === key) { sortDir *= -1; } else { sortKey = key; sortDir = key === 'name' || key === 'trust_tier' || key === 'category' ? 1 : -1; }
    el('perm-sys-table').innerHTML = buildTable(sysPerms, 'system');
    el('perm-strat-table').innerHTML = buildTable(stratPerms, 'strategy');
  });
}

// ?? Cross-System Agreement Matrix (v2 - deduped, ranked, with performance) ??
function renderAgreementMatrix() {
  // Expanded 2026-03-16: added ZRO, HYPE, XLM, ZEC, CAKE, PEPE, UNI, AAVE (top gainers + market cap gaps)
  const TRACKED_SYMBOLS = ['BTCUSDT','ETHUSDT','SOLUSDT','XRPUSDT','DOGEUSDT','BNBUSDT','ADAUSDT','AVAXUSDT','LINKUSDT','DOTUSDT','NEARUSDT','FILUSDT','RENDERUSDT','SUIUSDT','HBARUSDT','ZROUSDT','HYPEUSDT','XLMUSDT','ZECUSDT','CAKEUSDT','PEPEUSDT','UNIUSDT','AAVEUSDT'];
  const picks = D.picks?.active || [];
  const closedPicks = D.picks?.recent_closed || [];
  if (!picks.length) { el('agreement-matrix').style.display = 'none'; return; }

  function normSym(s) {
    s = (s||'').toUpperCase().replace(/-/g,'').replace(/\/.*$/,'');
    if (s.endsWith('USD') && !s.endsWith('USDT')) s += 'T';
    if (!s.endsWith('USDT') && !s.endsWith('USD')) s += 'USDT';
    return s;
  }
  function shortSym(s) { return s.replace(/USDT$/,''); }

  // ?? Build closed-pick performance cache: system -> {wins, losses, totalPnl, last5} ??
  const perfCache = {};    // system-level
  const stratPerf = {};    // strategy-level
  for (const cp of closedPicks) {
    const sys = cp.source_system || '';
    const strat = cp.strategy || '';
    const status = (cp.status || cp.outcome || '').toUpperCase();
    const pnl = parseFloat(cp.pnl_pct || cp.realized_pnl_pct || 0) || 0;
    const isWin = pnl > 0 || ['WON','WIN','TP_HIT','CLOSED_TP'].includes(status);
    const isLoss = pnl < 0 || ['LOST','LOSS','SL_HIT','CLOSED_SL'].includes(status);

    // System-level perf
    if (sys) {
      if (!perfCache[sys]) perfCache[sys] = {wins:0,losses:0,totalPnl:0,trades:0,last5:[]};
      perfCache[sys].trades++;
      if (isWin) perfCache[sys].wins++;
      if (isLoss) perfCache[sys].losses++;
      perfCache[sys].totalPnl += pnl;
      perfCache[sys].last5.push({pnl, isWin, isLoss, sym: normSym(cp.symbol||''), strat});
    }
    // Strategy-level perf
    if (strat) {
      const sKey = sys + '::' + strat;
      if (!stratPerf[sKey]) stratPerf[sKey] = {wins:0,losses:0,totalPnl:0,trades:0,last5:[]};
      stratPerf[sKey].trades++;
      if (isWin) stratPerf[sKey].wins++;
      if (isLoss) stratPerf[sKey].losses++;
      stratPerf[sKey].totalPnl += pnl;
      stratPerf[sKey].last5.push({pnl, isWin, isLoss});
    }
  }
  // Keep only last 5 for each
  for (const k of Object.keys(perfCache)) perfCache[k].last5 = perfCache[k].last5.slice(-5);
  for (const k of Object.keys(stratPerf)) stratPerf[k].last5 = stratPerf[k].last5.slice(-5);

  // ?? Helper: render mini performance bar ??
  function perfMiniBar(perf, sysName) {
    if (!perf || !perf.trades) {
      // No closed trades - check for active (unrealized) positions
      if (sysName) {
        const activePicks = (D.picks?.active || []).filter(p => p.source_system === sysName);
        if (activePicks.length) {
          let html = '<div style="margin-top:4px;border-top:1px solid var(--border);padding-top:4px;">';
          html += '<div style="font-size:10px;color:var(--text-dim);">No closed trades yet</div>';
          const withPnl = activePicks.filter(p => p.pnl_pct != null && p.pnl_pct !== 0 && Math.abs(p.pnl_pct) <= 500);
          if (withPnl.length) {
            const unrealizedPnl = withPnl.reduce((a, p) => a + (p.pnl_pct || 0), 0);
            const avgUnrealized = unrealizedPnl / withPnl.length;
            html += '<div style="font-size:10px;color:var(--text-dim);">Unrealized: <span style="color:' + (unrealizedPnl >= 0 ? 'var(--green)' : 'var(--red)') + '">' + (unrealizedPnl >= 0 ? '+' : '') + unrealizedPnl.toFixed(1) + '% total</span> (' + withPnl.length + ' open picks, avg ' + (avgUnrealized >= 0 ? '+' : '') + avgUnrealized.toFixed(1) + '% each)</div>';
          }
          html += '<div style="font-size:10px;color:var(--text-dim);">' + activePicks.length + ' active picks awaiting TP/SL resolution</div>';
          html += '</div>';
          return html;
        }
      }
      return '';
    }
    // Classify trades: wins, losses, and unresolved (closed but status not WIN/LOSS)
    const unresolved = perf.trades - perf.wins - perf.losses;
    const wr = (perf.wins + perf.losses) > 0 ? (perf.wins / (perf.wins + perf.losses) * 100).toFixed(0) : 'n/a';
    let html = '<div style="margin-top:4px;border-top:1px solid var(--border);padding-top:4px;">';
    // Closed trade stats
    html += '<div style="font-size:10px;color:var(--text-dim);margin-bottom:2px;">Closed: ' + perf.wins + 'W/' + perf.losses + 'L';
    if (unresolved > 0) html += '/' + unresolved + ' pending';
    html += ' (' + wr + '% WR) | Realized PnL: <span style="color:' + (perf.totalPnl >= 0 ? 'var(--green)' : 'var(--red)') + '">' + (perf.totalPnl >= 0 ? '+' : '') + perf.totalPnl.toFixed(1) + '%</span></div>';
    // Unrealized PnL from active picks
    if (sysName) {
      const activePicks = (D.picks?.active || []).filter(p => p.source_system === sysName);
      const withPnl = activePicks.filter(p => p.pnl_pct != null && p.pnl_pct !== 0 && Math.abs(p.pnl_pct) <= 500);
      if (withPnl.length) {
        const unrealizedPnl = withPnl.reduce((a, p) => a + (p.pnl_pct || 0), 0);
        html += '<div style="font-size:10px;color:var(--text-dim);">Unrealized: <span style="color:' + (unrealizedPnl >= 0 ? 'var(--green)' : 'var(--red)') + '">' + (unrealizedPnl >= 0 ? '+' : '') + unrealizedPnl.toFixed(1) + '%</span> (' + withPnl.length + ' open)</div>';
      }
    }
    // Last 5 closed trades
    if (perf.last5.length) {
      html += '<div style="font-size:10px;color:var(--text-dim);">Last ' + perf.last5.length + ' closed ($100 each): ';
      let cumPnl = 0;
      for (const t of perf.last5) cumPnl += t.pnl;
      const resultColor = cumPnl >= 0 ? 'var(--green)' : 'var(--red)';
      html += '<b style="color:' + resultColor + '">' + (cumPnl >= 0 ? '+' : '') + '$' + (cumPnl).toFixed(1) + ' total</b> ';
      for (const t of perf.last5) {
        const c = t.isWin ? 'perf-bar-win' : (t.isLoss ? 'perf-bar-loss' : 'perf-bar-pending');
        html += '<span class="perf-bar ' + c + '" style="width:' + Math.max(4, Math.min(16, Math.abs(t.pnl) * 2)) + 'px;" title="' + (t.pnl >= 0 ? '+' : '') + t.pnl.toFixed(1) + '% (closed)"></span>';
      }
      html += '</div>';
    }
    html += '</div>';
    return html;
  }

  // ?? Weighted Composite Pick Score (per audit assessment) ??
  // composite = 0.6*ml_score + 0.3*confidence + 0.1*confluence_score
  // with risk-reward boost: *= (1 + min(rr/5, 0.2))
  // with forward-validation penalty: *= 0.9 if forward_trades < 5
  function computePickScore(p) {
    const conf = parseFloat(p.confidence) || 0;
    const ml = parseFloat(p.ml_score) || conf; // fallback to confidence if no ml_score
    const confl = parseFloat(p.confluence_score) || 0;
    let composite = 0.6 * ml + 0.3 * conf + 0.1 * confl;
    // Risk-reward boost (capped at 20%)
    const rr = parseFloat(p.risk_reward) || 0;
    if (rr > 0) composite *= (1 + Math.min(rr / 5, 0.2));
    // Forward-validation penalty
    const fwdTrades = parseInt(p.forward_trades) || 0;
    if (fwdTrades > 0 && fwdTrades < 5) composite *= 0.9;
    // Yahoo 2y/1d rule backtest edge (tv_crypto_edge_registry.json) — aligned with server pick score boost
    const te = parseFloat(p.tv_edge_score);
    if (Number.isFinite(te) && te > 0) {
      composite += 0.1 * Math.min(te, 1);
    }
    return Math.min(composite, 1.0);
  }

  // ?? Build map: system -> symbol -> [{direction, strategy, entry, tp, sl, confidence, pickScore, ...}] ??
  const sysMap = {};
  let totalRawPicks = 0;
  for (const p of picks) {
    const sym = normSym(p.symbol);
    if (!TRACKED_SYMBOLS.includes(sym)) continue;
    const sys = p.source_system || 'unknown';
    const dir = (p.direction || '').toUpperCase();
    if (dir !== 'LONG' && dir !== 'SHORT') continue;
    if (!sysMap[sys]) sysMap[sys] = {};
    if (!sysMap[sys][sym]) sysMap[sys][sym] = [];
    sysMap[sys][sym].push({
      direction: dir,
      strategy: p.strategy || '?',
      entry: p.entry_price,
      tp: p.take_profit,
      sl: p.stop_loss,
      confidence: p.confidence,
      ml_score: p.ml_score,
      confluence_score: p.confluence_score,
      risk_reward: p.risk_reward,
      forward_wr: p.forward_wr,
      forward_trades: p.forward_trades,
      forward_validated: p.forward_validated,
      forward_pnl: p.forward_pnl,
      forward_status: p.forward_status,
      ensemble_only: p.ensemble_only,
      tv_edge_score: p.tv_edge_score,
      tv_edge_bonus: p.tv_edge_bonus,
      pickScore: computePickScore(p)
    });
    totalRawPicks++;
  }

  // ?? Deduplication: for agreement counting, group systems and count unique groups ??
  function getGroupFor(sys) {
    for (const [group, members] of Object.entries(SYS_DEDUP_GROUPS)) {
      if (members.includes(sys)) return group;
    }
    return sys; // ungrouped = its own group
  }

  // Filter symbols to those with 2+ UNIQUE groups signaling
  const symGroupCount = {};
  for (const sym of TRACKED_SYMBOLS) {
    const groups = new Set();
    for (const sys of Object.keys(sysMap)) {
      if (sysMap[sys][sym] && sysMap[sys][sym].length > 0) groups.add(getGroupFor(sys));
    }
    symGroupCount[sym] = groups.size;
  }
  const activeSyms = TRACKED_SYMBOLS.filter(s => symGroupCount[s] >= 2);

  if (!activeSyms.length) { el('agreement-matrix').style.display = 'none'; return; }

  // ?? Rank systems by CREDIBILITY SCORE: WR - log2(trades+1) - profitBoost ??
  // This rewards systems that have BOTH high WR and sufficient sample size.
  // A 62.7% WR on 227 trades >> a 100% WR on 2 trades.
  const systemScores = {};
  const systemMeta = {}; // extra metadata for display
  for (const sys of Object.keys(sysMap)) {
    const perf = perfCache[sys];
    const sysData = (D.systems||[]).find(s => s.name === sys);
    // Use the larger of perfCache (matrix closed) or D.systems (dashboard tracked)
    const trades = Math.max(perf?.trades || 0, sysData?.closed_picks || 0);
    const wins = Math.max(perf?.wins || 0, sysData?.wins || 0);
    const wr = trades > 0 ? wins / trades : 0;
    const totalPnl = perf?.totalPnl || sysData?.total_pnl_pct || 0;
    const pf = sysData?.profit_factor || (totalPnl > 0 ? 1.2 : 0.8);

    systemMeta[sys] = { trades, wins, wr, totalPnl, pf };

    if (trades >= 5) {
      // Credibility = WR - log2(trades+1) - profit factor boost
      const tradeWeight = Math.log2(trades + 1); // 5t=2.6, 30t=5, 100t=6.7, 227t=7.8
      const pfBoost = pf > 1.5 ? 1.2 : pf > 1.0 ? 1.0 : 0.7; // reward profitable, penalize losing
      systemScores[sys] = wr * tradeWeight * pfBoost;
    } else if (trades >= 1) {
      systemScores[sys] = -0.5; // has some data but insufficient - show below proven
    } else {
      systemScores[sys] = -1; // no closed trades at all
    }
  }

  // Sort: proven first (by credibility desc), insufficient next, zero-trade last
  const systems = Object.keys(sysMap).sort((a, b) => {
    const sa = systemScores[a], sb = systemScores[b];
    if (sa >= 0 && sb >= 0) return sb - sa;
    if (sa >= 0) return -1;
    if (sb >= 0) return 1;
    // Both unranked: sort by signal count
    const cntA = activeSyms.reduce((n, s) => n + (sysMap[a][s] ? 1 : 0), 0);
    const cntB = activeSyms.reduce((n, s) => n + (sysMap[b][s] ? 1 : 0), 0);
    return cntB - cntA;
  });

  // Assign rank numbers (only for systems with 5+ trades)
  let sysRank = 0;
  const sysRankMap = {};
  for (const sys of systems) {
    if (systemScores[sys] >= 0) {
      sysRank++;
      sysRankMap[sys] = sysRank;
    } else {
      sysRankMap[sys] = null;
    }
  }

  // Split into proven vs untracked for toggle
  const provenSystems = systems.filter(s => systemScores[s] >= 0);
  const lowDataSystems = systems.filter(s => systemScores[s] >= -0.5 && systemScores[s] < 0);
  const untrackedSystems = systems.filter(s => systemScores[s] < -0.5);

  // ?? Compute DEDUPLICATED agreement row ??
  const agreeData = {};
  let dedupedSignals = 0;
  for (const sym of activeSyms) {
    const groupDirections = {}; // group -> Set of directions
    for (const sys of systems) {
      const entries = sysMap[sys][sym] || [];
      if (!entries.length) continue;
      const grp = getGroupFor(sys);
      if (!groupDirections[grp]) groupDirections[grp] = new Set();
      for (const e of entries) groupDirections[grp].add(e.direction);
    }
    let longs = 0, shorts = 0;
    for (const [grp, dirs] of Object.entries(groupDirections)) {
      if (dirs.has('LONG')) { longs++; dedupedSignals++; }
      if (dirs.has('SHORT')) { shorts++; dedupedSignals++; }
    }
    agreeData[sym] = { longs, shorts, groups: Object.keys(groupDirections).length };
  }

  // Show dedup info
  const dedupEl = document.getElementById('matrix-dedup-info');
  if (dedupEl && totalRawPicks !== dedupedSignals) {
    dedupEl.textContent = totalRawPicks + ' raw signals \u2192 ' + dedupedSignals + ' unique (deduped)';
  }

  // ?? Build table ??
  let html = '<div style="margin-bottom:8px;display:flex;gap:12px;align-items:center;font-size:11px">';
  html += '<span style="color:#64748b">Showing <b style="color:#e2e8f0">' + provenSystems.length + '</b> proven systems (5+ trades)</span>';
  if (untrackedSystems.length > 0) {
    html += '<label style="color:#64748b;cursor:pointer;user-select:none"><input type="checkbox" id="show-untracked-sys" style="margin-right:4px" onchange="document.querySelectorAll(\'.matrix-untracked\').forEach(r=>r.style.display=this.checked?\'table-row\':\'none\')">Show ' + untrackedSystems.length + ' untracked (0 trades)</label>';
  }
  if (lowDataSystems.length > 0) {
    html += '<span style="color:#64748b">+ <b>' + lowDataSystems.length + '</b> low-data (<5 trades)</span>';
  }
  html += '</div>';
  html += '<table class="matrix-table"><thead><tr><th style="min-width:200px;">#&nbsp;&nbsp;System</th>';
  for (const sym of activeSyms) {
    html += '<th>' + shortSym(sym) + '</th>';
  }
  html += '</tr></thead><tbody>';

  // System rows - proven first, then low-data, then untracked (hidden by default)
  const orderedSystems = [...provenSystems, ...lowDataSystems, ...untrackedSystems];
  for (const sys of orderedSystems) {
    const displayName = sys.replace(/_/g, ' ');
    const rank = sysRankMap[sys];
    const rankHtml = rank != null
      ? '<span class="sys-rank' + (rank <= 3 ? ' sys-rank-top3' : '') + '">' + rank + '</span>'
      : '<span class="sys-rank">-</span>';

    // System description tooltip - auto-generate for unknown systems
    let desc = sysDescriptions[sys] || '';
    if (!desc) {
      // Auto-generate a basic description from system name + available data
      const sysData = (D.systems||[]).find(s => s.name === sys);
      const parts = [displayName + '.'];
      if (sysData) {
        if (sysData.win_rate != null) parts.push(fmt(sysData.win_rate) + '% WR');
        if (sysData.closed_picks != null) parts.push(sysData.closed_picks + ' closed trades');
        if (sysData.total_pnl_pct != null) parts.push(fmtPct(sysData.total_pnl_pct) + ' total PnL');
        if (sysData.profit_factor != null) parts.push('PF ' + fmt(sysData.profit_factor, 2));
      }
      const tierInfo = getTrustTier({source_system: sys, strategy: ''});
      parts.push('Tier: ' + tierInfo.tier + (tierInfo.reason ? ' - ' + tierInfo.reason : ''));
      desc = parts.join(' | ');
    }
    const descHtml = desc
      ? '<span class="sys-desc-tip">\u24D8<span class="sys-desc-popup"><b>' + displayName + '</b><br>' + desc + perfMiniBar(perfCache[sys], sys) + '</span></span>'
      : '';

    // Row styling based on credibility
    const meta = systemMeta[sys] || {};
    const isUntracked = systemScores[sys] < -0.5;
    const isLowData = systemScores[sys] >= -0.5 && systemScores[sys] < 0;
    const rowClass = isUntracked ? ' class="matrix-untracked" style="display:none;opacity:0.4"' : isLowData ? ' style="opacity:0.6"' : '';
    // WR badge removed - sysLink() already includes [trades WR] info
    html += '<tr' + rowClass + '><td title="' + sys + '">' + rankHtml + sysLink(sys) + descHtml + '</td>';

    for (const sym of activeSyms) {
      const entries = sysMap[sys][sym] || [];
      if (!entries.length) {
        html += '<td><span class="matrix-cell matrix-cell-dash">&mdash;</span></td>';
      } else {
        const hasLong = entries.some(e => e.direction === 'LONG');
        const hasShort = entries.some(e => e.direction === 'SHORT');
        let arrow = '', cellClass = '';
        if (hasLong && hasShort) {
          arrow = '<span class="matrix-cell-long">&blacktriangle;</span><span class="matrix-cell-short">&blacktriangledown;</span>';
        } else if (hasLong) {
          arrow = '&blacktriangle;';
          cellClass = 'matrix-cell-long';
        } else {
          arrow = '&blacktriangledown;';
          cellClass = 'matrix-cell-short';
        }

        // Build tooltip with strategy details + performance
        let tipHtml = '<div style="font-weight:700;color:var(--cyan);margin-bottom:4px;">' + shortSym(sym) + ' \u2014 ' + displayName + '</div>';
        for (const e of entries) {
          const dirColor = e.direction === 'LONG' ? 'var(--green)' : 'var(--red)';
          const sKey = sys + '::' + e.strategy;
          const sp = stratPerf[sKey];
          tipHtml += '<div style="border-top:1px solid var(--border);padding-top:4px;margin-top:4px;">';
          tipHtml += '<div><span style="color:' + dirColor + ';font-weight:600;">' + e.direction + '</span> \u2014 ' + (e.strategy || '?') + '</div>';

          // Strategy description from sysDescriptions if the strategy name matches a known system
          const stratDesc = sysDescriptions[e.strategy] || sysDescriptions[(e.strategy||'').toLowerCase().replace(/\s+/g,'_')] || '';
          if (stratDesc) {
            tipHtml += '<div style="font-size:10px;color:var(--text-dim);font-style:italic;margin:2px 0;">' + stratDesc + '</div>';
          }

          tipHtml += '<div style="display:flex;gap:12px;margin-top:2px;">';
          tipHtml += '<span>Entry: <b>' + (e.entry != null ? Number(e.entry).toLocaleString(undefined,{maximumFractionDigits:6}) : '?') + '</b></span>';
          tipHtml += '</div><div style="display:flex;gap:12px;">';
          tipHtml += '<span style="color:var(--green)">TP: ' + (e.tp != null ? Number(e.tp).toLocaleString(undefined,{maximumFractionDigits:6}) : '?') + '</span>';
          tipHtml += '<span style="color:var(--red)">SL: ' + (e.sl != null ? Number(e.sl).toLocaleString(undefined,{maximumFractionDigits:6}) : '?') + '</span>';
          tipHtml += '</div>';
          // Composite pick score + breakdown
          const scoreColor = e.pickScore >= 0.75 ? 'var(--green)' : (e.pickScore >= 0.5 ? 'var(--yellow)' : 'var(--red)');
          tipHtml += '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:3px;">';
          tipHtml += '<span>Score: <b style="color:' + scoreColor + '">' + (e.pickScore * 100).toFixed(0) + '%</b></span>';
          if (e.confidence != null) tipHtml += '<span>Conf: <b style="color:var(--yellow)">' + (e.confidence * 100).toFixed(0) + '%</b></span>';
          if (e.ml_score != null) tipHtml += '<span>ML: <b style="color:var(--purple)">' + (e.ml_score * 100).toFixed(0) + '%</b></span>';
          if (e.confluence_score != null && e.confluence_score > 0) tipHtml += '<span style="color:var(--cyan)">Confluence</span>';
          tipHtml += '</div>';
          // Risk-reward
          if (e.risk_reward != null && e.risk_reward > 0) {
            tipHtml += '<div style="font-size:10px;color:var(--text-dim);">R:R ' + Number(e.risk_reward).toFixed(1) + 'x</div>';
          }
          // Forward validation (universal - all picks now have this)
          if (e.forward_trades != null && e.forward_trades > 0) {
            const fwrColor = (e.forward_wr || 0) >= 50 ? 'var(--green)' : 'var(--red)';
            const fwdIcon = e.forward_validated ? '\u2705' : '\u26A0\uFE0F';
            tipHtml += '<div style="font-size:10px;color:var(--text-dim);">' + fwdIcon + ' Forward: ' + e.forward_trades + ' trades, <span style="color:' + fwrColor + '">' + (e.forward_wr || 0).toFixed(0) + '% WR</span>';
            if (e.forward_pnl != null) tipHtml += ' | PnL: <span style="color:' + (e.forward_pnl >= 0 ? 'var(--green)' : 'var(--red)') + '">' + (e.forward_pnl >= 0 ? '+' : '') + Number(e.forward_pnl).toFixed(1) + '%</span>';
            tipHtml += '</div>';
          } else {
            tipHtml += '<div style="font-size:10px;color:#666;">No forward data yet</div>';
          }
          if (e.ensemble_only) tipHtml += '<div style="font-size:10px;color:var(--purple);">Ensemble-only pick</div>';
          // Strategy-level track record
          if (sp && sp.trades >= 1) {
            const swr = (sp.wins / sp.trades * 100).toFixed(0);
            let last5sum = 0;
            for (const t of sp.last5) last5sum += t.pnl;
            tipHtml += '<div style="font-size:10px;margin-top:2px;color:var(--text-dim);">Strategy record: ' + sp.wins + 'W/' + sp.losses + 'L (' + swr + '%) | Last ' + sp.last5.length + ': <b style="color:' + (last5sum >= 0 ? 'var(--green)' : 'var(--red)') + '">' + (last5sum >= 0 ? '+' : '') + '$' + last5sum.toFixed(1) + '</b></div>';
          }
          tipHtml += '</div>';
        }
        // System-level track record at bottom of tooltip
        tipHtml += perfMiniBar(perfCache[sys], sys);

        html += '<td><div class="matrix-cell-wrap"><span class="matrix-cell ' + cellClass + '">' + arrow + '</span>';
        html += '<div class="matrix-tooltip">' + tipHtml + '</div></div></td>';
      }
    }
    html += '</tr>';
  }

  // AGREE row (uses deduplicated group counts)
  html += '<tr class="agree-row"><td style="font-weight:700;color:var(--cyan);text-transform:uppercase;font-size:11px;letter-spacing:0.5px;">Agree (deduped)</td>';
  for (const sym of activeSyms) {
    const a = agreeData[sym];
    const dominant = a.longs >= a.shorts ? a.longs : a.shorts;
    const dominantDir = a.longs >= a.shorts ? 'LONG' : 'SHORT';
    let cls = 'agree-weak';
    if (dominant >= 3) cls = dominantDir === 'LONG' ? 'agree-strong-long' : 'agree-strong-short';
    else if (dominant >= 2) cls = 'agree-moderate';
    const label = dominant + (dominantDir === 'LONG' ? ' L' : ' S');
    const detail = a.longs + ' unique groups Long / ' + a.shorts + ' unique groups Short (from ' + a.groups + ' groups)';
    html += '<td title="' + detail + '"><span class="' + cls + '">' + label + '</span></td>';
  }
  html += '</tr>';

  html += '</tbody></table>';

  el('matrix-body').innerHTML = html;
  el('matrix-timestamp').textContent = D.generated_at ? 'Data: ' + new Date(D.generated_at).toLocaleString('en-US', { timeZone: 'America/New_York' }) + ' EST' : '';
  el('agreement-matrix').style.display = 'block';
}

// ?? Performance Analytics tab ??
function renderPerformance() {
  const closed = (D.picks?.recent_closed || []).slice();
  if (!closed.length) {
    el('tab-performance').innerHTML = '<div class="empty-state"><h2>No closed picks available</h2><p>Performance analytics require closed trade data.</p></div>';
    return;
  }

  // Score each closed pick using computeScore (handle missing fields gracefully)
  closed.forEach(p => {
    if (p._perfScored) return;
    // Defaults for fields that closed picks may lack
    p.strat_fwd_wr = p.strat_fwd_wr ?? 0;
    p.strat_fwd_pf = p.strat_fwd_pf ?? 0;
    p.strat_csr = p.strat_csr ?? null;
    p.strat_health = p.strat_health ?? 'unknown';
    p.confidence = p.confidence ?? 0;
    p.take_profit = p.take_profit ?? 0;
    p.stop_loss = p.stop_loss ?? 0;
    p.age_hours = p.age_hours ?? 24;
    p.agreement_count = p.agreement_count ?? 0;
    p.has_conflict = p.has_conflict ?? false;
    p.recent_pnl = p.recent_pnl ?? 0;
    p.recent_max_dd = p.recent_max_dd ?? 0;
    const result = Number.isFinite(Number(p.score)) ? { score: Number(p.score), breakdown: p._scoreBreakdown || {} } : computeScore(p);
    p._perfScore = result.score;
    p._perfScored = true;
  });

  // Helper: compute stats for a subset of picks
  function calcStats(picks) {
    if (!picks.length) return { count: 0, winRate: 0, avgPnl: 0, totalPnl: 0, profitFactor: 0, best: 0, worst: 0, avgHold: '-' };
    const wins = picks.filter(p => (p.pnl_pct || 0) > 0);
    const losses = picks.filter(p => (p.pnl_pct || 0) < 0);
    const totalPnl = picks.reduce((s, p) => s + (p.pnl_pct || 0), 0);
    const avgPnl = totalPnl / picks.length;
    const grossWin = wins.reduce((s, p) => s + (p.pnl_pct || 0), 0);
    const grossLoss = Math.abs(losses.reduce((s, p) => s + (p.pnl_pct || 0), 0));
    const profitFactor = grossLoss > 0 ? grossWin / grossLoss : grossWin > 0 ? 999 : 0;
    const best = Math.max(...picks.map(p => p.pnl_pct || 0));
    const worst = Math.min(...picks.map(p => p.pnl_pct || 0));
    // Avg hold time
    let avgHold = '-';
    const holdTimes = picks.filter(p => p.timestamp && p.close_time).map(p => {
      const open = new Date(p.timestamp).getTime();
      const close = new Date(p.close_time).getTime();
      return (close - open) / 3600000; // hours
    }).filter(h => h > 0 && isFinite(h));
    if (holdTimes.length) {
      const avgH = holdTimes.reduce((a, b) => a + b, 0) / holdTimes.length;
      avgHold = avgH < 1 ? Math.round(avgH * 60) + 'm' : avgH < 24 ? avgH.toFixed(1) + 'h' : (avgH / 24).toFixed(1) + 'd';
    }
    return { count: picks.length, winRate: picks.length ? (wins.length / picks.length * 100) : 0, avgPnl, totalPnl, profitFactor, best, worst, avgHold };
  }

  const pnlClass = v => v > 0 ? 'pnl-pos' : v < 0 ? 'pnl-neg' : 'pnl-zero';
  const fmt = (v, d=2) => v.toFixed(d);

  // ?? SECTION 1: Score Threshold Analysis ??
  const thresholds = [80, 70, 60, 50, 40, 30, 20, 10, 0];
  const thresholdLabels = ['> 80', '> 70', '> 60', '> 50', '> 40', '> 30', '> 20', '> 10', 'All'];
  const tierData = thresholds.map((t, i) => {
    const picks = t > 0 ? closed.filter(p => (p._perfScore || 0) > t) : closed;
    return { label: thresholdLabels[i], threshold: t, ...calcStats(picks) };
  });

  let s1Html = '<div class="perf-section"><h3>Score Threshold Analysis</h3>';
  s1Html += '<p style="font-size:12px;color:var(--text-dim);margin-bottom:12px">If you only traded picks above score X, what would your results look like?</p>';
  s1Html += '<div style="overflow-x:auto"><table class="data-table" id="perf-threshold-table"><thead><tr>';
  s1Html += '<th data-col="label">Score</th><th data-col="count"># Trades</th><th data-col="winRate">Win Rate</th>';
  s1Html += '<th data-col="avgPnl">Avg PnL%</th><th data-col="totalPnl">Total PnL%</th><th data-col="profitFactor">Profit Factor</th>';
  s1Html += '<th data-col="best">Best Trade</th><th data-col="worst">Worst Trade</th><th>Avg Hold</th>';
  s1Html += '</tr></thead><tbody>';
  tierData.forEach(t => {
    const rowColor = t.totalPnl > 0 ? 'rgba(76,175,80,0.08)' : t.totalPnl < 0 ? 'rgba(244,67,54,0.08)' : '';
    s1Html += `<tr style="background:${rowColor}">`;
    s1Html += `<td><strong>${t.label}</strong></td>`;
    s1Html += `<td class="num">${t.count}</td>`;
    s1Html += `<td class="num ${t.winRate >= 50 ? 'pnl-pos' : 'pnl-neg'}">${fmt(t.winRate, 1)}%</td>`;
    s1Html += `<td class="num ${pnlClass(t.avgPnl)}">${fmt(t.avgPnl)}%</td>`;
    s1Html += `<td class="num ${pnlClass(t.totalPnl)}"><strong>${fmt(t.totalPnl)}%</strong></td>`;
    s1Html += `<td class="num" style="color:${t.profitFactor >= 1.5 ? 'var(--green)' : t.profitFactor >= 1 ? 'var(--yellow)' : 'var(--red)'}">${t.profitFactor >= 999 ? '?' : fmt(t.profitFactor)}</td>`;
    s1Html += `<td class="num pnl-pos">${fmt(t.best)}%</td>`;
    s1Html += `<td class="num pnl-neg">${fmt(t.worst)}%</td>`;
    s1Html += `<td class="num">${t.avgHold}</td>`;
    s1Html += '</tr>';
  });
  s1Html += '</tbody></table></div>';

  // Bar chart for PnL by score tier
  const tierBands = [
    { label: '0-10', min: 0, max: 10 }, { label: '10-20', min: 10, max: 20 },
    { label: '20-30', min: 20, max: 30 }, { label: '30-40', min: 30, max: 40 },
    { label: '40-50', min: 40, max: 50 }, { label: '50-60', min: 50, max: 60 },
    { label: '60-70', min: 60, max: 70 }, { label: '70-80', min: 70, max: 80 },
    { label: '80-90', min: 80, max: 90 }, { label: '90-100', min: 90, max: 101 },
  ];
  const bandStats = tierBands.map(b => {
    const picks = closed.filter(p => (p._perfScore || 0) >= b.min && (p._perfScore || 0) < b.max);
    return { label: b.label, ...calcStats(picks) };
  });
  const maxAbsPnl = Math.max(1, ...bandStats.map(b => Math.abs(b.totalPnl)));
  s1Html += '<div style="margin-top:16px"><h4 style="font-size:13px;color:var(--text-dim);margin-bottom:8px">Total PnL% by Score Band</h4>';
  s1Html += '<div class="perf-bar-chart">';
  bandStats.forEach(b => {
    const h = Math.max(2, Math.abs(b.totalPnl) / maxAbsPnl * 160);
    const color = b.totalPnl >= 0 ? 'var(--green)' : 'var(--red)';
    s1Html += `<div class="perf-bar-wrap"><div class="perf-bar-val">${fmt(b.totalPnl, 1)}%</div><div class="perf-bar" style="height:${h}px;background:${color}" title="${b.label}: ${b.count} trades, ${fmt(b.totalPnl)}% PnL"></div><div class="perf-bar-label">${b.label}</div></div>`;
  });
  s1Html += '</div></div></div>';

  // ?? SECTION 2: System Performance Breakdown ??
  const systemMap = {};
  closed.forEach(p => {
    const sys = p.source_system || 'unknown';
    if (!systemMap[sys]) systemMap[sys] = [];
    systemMap[sys].push(p);
  });
  let s2Html = '<div class="perf-section"><h3>System Performance Breakdown</h3>';
  s2Html += '<div style="overflow-x:auto"><table class="data-table" id="perf-system-table"><thead><tr>';
  s2Html += '<th data-col="name">System</th><th data-col="count"># Closed</th><th data-col="winRate">Win Rate</th>';
  s2Html += '<th data-col="totalPnl">Total PnL%</th><th data-col="profitFactor">Profit Factor</th>';
  s2Html += '<th data-col="expectancy">Expectancy</th><th>Best Strategy</th><th>Worst Strategy</th><th class="col-tip" data-tip="Trust Tier: ACTIVE = system is running and generating picks. MONITORING = system exists but not actively trading (sandbox/watching). PROVEN = forward-verified with 50+ trades. SANDBOX = unproven, needs more data. PROBATION = documented poor performance. DEMOTED = failed on specific assets.">Trust Tier</th>';
  s2Html += '</tr></thead><tbody>';
  const sysEntries = Object.entries(systemMap).map(([name, picks]) => {
    const stats = calcStats(picks);
    const expectancy = stats.count > 0 ? stats.totalPnl / stats.count : 0;
    // Best/worst strategy
    const stratMap = {};
    picks.forEach(p => {
      const s = p.strategy || 'unknown';
      if (!stratMap[s]) stratMap[s] = [];
      stratMap[s].push(p);
    });
    let bestStrat = '-', worstStrat = '-', bestPnl = -Infinity, worstPnl = Infinity;
    Object.entries(stratMap).forEach(([s, sp]) => {
      const tp = sp.reduce((a, p) => a + (p.pnl_pct || 0), 0);
      if (tp > bestPnl) { bestPnl = tp; bestStrat = s; }
      if (tp < worstPnl) { worstPnl = tp; worstStrat = s; }
    });
    // Trust tier from D.systems
    const sysInfo = (D.systems || []).find(s => s.name === name);
    const trustTier = sysInfo?.status === 'active' ? 'ACTIVE' : sysInfo?.status === 'retired' ? 'RETIRED' : sysInfo?.status || 'SANDBOX';
    return { name, ...stats, expectancy, bestStrat, worstStrat, trustTier };
  }).sort((a, b) => b.totalPnl - a.totalPnl);
  sysEntries.forEach(s => {
    const rowColor = s.totalPnl > 0 ? 'rgba(76,175,80,0.06)' : s.totalPnl < 0 ? 'rgba(244,67,54,0.06)' : '';
    s2Html += `<tr style="background:${rowColor}">`;
    s2Html += `<td><strong>${s.name.replace(/_/g, ' ')}</strong></td>`;
    s2Html += `<td class="num">${s.count}</td>`;
    s2Html += `<td class="num ${s.winRate >= 50 ? 'pnl-pos' : 'pnl-neg'}">${fmt(s.winRate, 1)}%</td>`;
    s2Html += `<td class="num ${pnlClass(s.totalPnl)}"><strong>${fmt(s.totalPnl)}%</strong></td>`;
    s2Html += `<td class="num" style="color:${s.profitFactor >= 1.5 ? 'var(--green)' : s.profitFactor >= 1 ? 'var(--yellow)' : 'var(--red)'}">${s.profitFactor >= 999 ? '?' : fmt(s.profitFactor)}</td>`;
    s2Html += `<td class="num ${pnlClass(s.expectancy)}">${fmt(s.expectancy)}%</td>`;
    s2Html += `<td style="font-size:12px">${s.bestStrat.replace(/_/g, ' ')}</td>`;
    s2Html += `<td style="font-size:12px">${s.worstStrat.replace(/_/g, ' ')}</td>`;
    const tierBadge = s.trustTier === 'ACTIVE' ? 'badge-active' : s.trustTier === 'RETIRED' ? 'badge-retired' : 'badge-monitoring';
    const tierTip = s.trustTier === 'ACTIVE' ? 'System is live and generating picks with full weight' : s.trustTier === 'RETIRED' ? 'System has been shut down, no longer generating picks' : 'System exists but is not actively generating picks (needs more data or under evaluation)';
    s2Html += `<td><span class="badge ${tierBadge}" title="${tierTip}" style="cursor:help">${s.trustTier}</span></td>`;
    s2Html += '</tr>';
  });
  s2Html += '</tbody></table></div></div>';

  // ?? SECTION 3: Strategy Performance Breakdown ??
  // Object.create(null) avoids prototype keys (e.g. resolved name "constructor") breaking .picks
  const strategyMap = Object.create(null);
  closed.forEach(p => {
    const strat = p.strategy || 'unknown';
    const resolvedStrat = String(_resolveStrategyAlias(strat) || strat || 'unknown');
    if (!strategyMap[resolvedStrat]) strategyMap[resolvedStrat] = { picks: [], system: p.source_system || 'unknown' };
    strategyMap[resolvedStrat].picks.push(p);
  });
  let s3Html = '<div class="perf-section"><h3>Strategy Performance Breakdown</h3>';
  s3Html += '<div style="overflow-x:auto"><table class="data-table" id="perf-strategy-table"><thead><tr>';
  s3Html += '<th data-col="name">Strategy</th><th data-col="system">System</th><th data-col="count"># Trades</th>';
  s3Html += '<th data-col="winRate">Win Rate</th><th data-col="avgPnl">Avg PnL%</th><th data-col="totalPnl">Total PnL%</th>';
  s3Html += '<th data-col="sharpe">Sharpe (est)</th><th data-col="lastDate">Last Trade</th>';
  s3Html += '</tr></thead><tbody>';
  const stratEntries = Object.entries(strategyMap).map(([name, data]) => {
    const stats = calcStats(data?.picks || []);
    // Estimated Sharpe: mean / stdev of individual pnl_pct
    const pnls = (data?.picks || []).map(p => p.pnl_pct || 0);
    const mean = pnls.reduce((a, b) => a + b, 0) / pnls.length;
    const variance = pnls.reduce((a, v) => a + (v - mean) ** 2, 0) / pnls.length;
    const stdev = Math.sqrt(variance) || 1;
    const sharpe = mean / stdev;
    // Last trade date
    const dates = (data?.picks || []).map(p => p.close_time || p.timestamp || '').filter(Boolean).sort();
    const lastDate = dates.length ? dates[dates.length - 1].split('T')[0] : '-';
    return { name, system: data.system, ...stats, sharpe, lastDate };
  }).sort((a, b) => b.totalPnl - a.totalPnl);
  stratEntries.forEach(s => {
    const rowColor = s.totalPnl > 0 ? 'rgba(76,175,80,0.06)' : s.totalPnl < 0 ? 'rgba(244,67,54,0.06)' : '';
    s3Html += `<tr style="background:${rowColor}">`;
    s3Html += `<td><strong>${s.name.replace(/_/g, ' ')}</strong></td>`;
    s3Html += `<td style="font-size:12px">${s.system.replace(/_/g, ' ')}</td>`;
    s3Html += `<td class="num">${s.count}</td>`;
    s3Html += `<td class="num ${s.winRate >= 50 ? 'pnl-pos' : 'pnl-neg'}">${fmt(s.winRate, 1)}%</td>`;
    s3Html += `<td class="num ${pnlClass(s.avgPnl)}">${fmt(s.avgPnl)}%</td>`;
    s3Html += `<td class="num ${pnlClass(s.totalPnl)}"><strong>${fmt(s.totalPnl)}%</strong></td>`;
    s3Html += `<td class="num" style="color:${s.sharpe >= 1 ? 'var(--green)' : s.sharpe >= 0 ? 'var(--yellow)' : 'var(--red)'}">${fmt(s.sharpe)}</td>`;
    s3Html += `<td class="num" style="font-size:11px">${s.lastDate}</td>`;
    s3Html += '</tr>';
  });
  s3Html += '</tbody></table></div></div>';

  // ?? SECTION 4: Performance Over Time ??
  const dailyMap = {};
  closed.forEach(p => {
    const date = (p.close_time || p.timestamp || '').split('T')[0];
    if (!date) return;
    if (!dailyMap[date]) dailyMap[date] = { pnl: 0, count: 0 };
    dailyMap[date].pnl += (p.pnl_pct || 0);
    dailyMap[date].count++;
  });
  const dailyEntries = Object.entries(dailyMap).sort((a, b) => a[0].localeCompare(b[0]));
  let s4Html = '<div class="perf-section"><h3>Performance Over Time</h3>';

  if (dailyEntries.length > 1) {
    // Summary stat cards
    let cumPnl = 0;
    let maxCum = -Infinity, minCum = Infinity;
    const cumData = dailyEntries.map(([date, d]) => {
      cumPnl += d.pnl;
      maxCum = Math.max(maxCum, cumPnl);
      minCum = Math.min(minCum, cumPnl);
      return { date, pnl: d.pnl, count: d.count, cum: cumPnl };
    });
    const totalDays = cumData.length;
    const profitDays = cumData.filter(d => d.pnl > 0).length;
    const lossDays = cumData.filter(d => d.pnl < 0).length;
    const maxDD = maxCum - minCum;

    s4Html += '<div class="perf-stat-cards">';
    s4Html += `<div class="perf-stat-card"><div class="psc-label">Trading Days</div><div class="psc-value">${totalDays}</div></div>`;
    s4Html += `<div class="perf-stat-card"><div class="psc-label">Profitable Days</div><div class="psc-value" style="color:var(--green)">${profitDays}</div></div>`;
    s4Html += `<div class="perf-stat-card"><div class="psc-label">Losing Days</div><div class="psc-value" style="color:var(--red)">${lossDays}</div></div>`;
    s4Html += `<div class="perf-stat-card"><div class="psc-label">Cumulative PnL</div><div class="psc-value ${pnlClass(cumPnl)}">${fmt(cumPnl)}%</div></div>`;
    s4Html += `<div class="perf-stat-card"><div class="psc-label">Max Drawdown</div><div class="psc-value" style="color:var(--red)">${fmt(maxDD)}%</div></div>`;
    s4Html += '</div>';

    // Cumulative PnL line chart (SVG)
    s4Html += '<h4 style="font-size:13px;color:var(--text-dim);margin-bottom:4px">Cumulative PnL% Over Time</h4>';
    const svgW = 900, svgH = 180, pad = 30;
    const minY = Math.min(0, ...cumData.map(d => d.cum));
    const maxY = Math.max(0, ...cumData.map(d => d.cum));
    const rangeY = (maxY - minY) || 1;
    const scaleX = (svgW - pad * 2) / (cumData.length - 1 || 1);
    const scaleY = (svgH - pad * 2) / rangeY;
    const toX = i => pad + i * scaleX;
    const toY = v => svgH - pad - (v - minY) * scaleY;
    let pathD = cumData.map((d, i) => `${i === 0 ? 'M' : 'L'}${toX(i).toFixed(1)},${toY(d.cum).toFixed(1)}`).join(' ');
    // Fill area
    const fillD = pathD + ` L${toX(cumData.length - 1).toFixed(1)},${toY(0).toFixed(1)} L${toX(0).toFixed(1)},${toY(0).toFixed(1)} Z`;
    const zeroY = toY(0);
    s4Html += `<div class="perf-cumulative"><svg class="perf-cum-svg" viewBox="0 0 ${svgW} ${svgH}" preserveAspectRatio="none">`;
    s4Html += `<line x1="${pad}" y1="${zeroY}" x2="${svgW - pad}" y2="${zeroY}" stroke="var(--border)" stroke-width="1" stroke-dasharray="4"/>`;
    s4Html += `<path d="${fillD}" fill="${cumPnl >= 0 ? 'rgba(76,175,80,0.1)' : 'rgba(244,67,54,0.1)'}" />`;
    s4Html += `<path d="${pathD}" fill="none" stroke="${cumPnl >= 0 ? 'var(--green)' : 'var(--red)'}" stroke-width="2"/>`;
    // Labels
    const labelStep = Math.max(1, Math.floor(cumData.length / 8));
    cumData.forEach((d, i) => {
      if (i % labelStep === 0 || i === cumData.length - 1) {
        s4Html += `<text x="${toX(i)}" y="${svgH - 4}" fill="var(--text-dim)" font-size="9" text-anchor="middle">${d.date.slice(5)}</text>`;
      }
    });
    // Y axis labels
    const ySteps = 5;
    for (let i = 0; i <= ySteps; i++) {
      const val = minY + (rangeY / ySteps) * i;
      const y = toY(val);
      s4Html += `<text x="${pad - 4}" y="${y + 3}" fill="var(--text-dim)" font-size="9" text-anchor="end">${fmt(val, 0)}</text>`;
    }
    s4Html += '</svg></div>';

    // Daily P&L bars
    s4Html += '<h4 style="font-size:13px;color:var(--text-dim);margin:12px 0 4px">Daily P&L%</h4>';
    const maxAbsDaily = Math.max(1, ...cumData.map(d => Math.abs(d.pnl)));
    s4Html += '<div class="perf-daily-chart">';
    cumData.forEach(d => {
      const h = Math.max(2, Math.abs(d.pnl) / maxAbsDaily * 90);
      const color = d.pnl >= 0 ? 'var(--green)' : 'var(--red)';
      s4Html += `<div class="perf-daily-wrap" title="${d.date}: ${fmt(d.pnl)}% (${d.count} trades)"><div class="perf-daily-bar" style="height:${h}px;background:${color}"></div></div>`;
    });
    s4Html += '</div>';
    s4Html += '<div class="perf-legend"><span><span class="perf-legend-dot" style="background:var(--green)"></span>Profitable day</span><span><span class="perf-legend-dot" style="background:var(--red)"></span>Losing day</span></div>';
  } else {
    s4Html += '<p style="color:var(--text-dim);font-size:13px">Not enough daily data to chart performance over time.</p>';
  }
  s4Html += '</div>';

  // ?? SECTION 5: Score Accuracy Analysis ??
  let s5Html = '<div class="perf-section"><h3>Score Accuracy Analysis</h3>';
  s5Html += '<p style="font-size:12px;color:var(--text-dim);margin-bottom:12px">Does a higher score actually predict better trade outcomes? This validates whether our scoring formula is useful.</p>';

  const scoreBands = tierBands; // reuse 0-10, 10-20, ..., 90-100
  const accuracyData = scoreBands.map(b => {
    const picks = closed.filter(p => (p._perfScore || 0) >= b.min && (p._perfScore || 0) < b.max);
    const stats = calcStats(picks);
    return { label: b.label, ...stats };
  });

  // Accuracy table
  s5Html += '<div style="overflow-x:auto"><table class="data-table" id="perf-accuracy-table"><thead><tr>';
  s5Html += '<th>Score Band</th><th># Trades</th><th>Win Rate</th><th>Avg PnL%</th><th>Total PnL%</th><th>Profit Factor</th>';
  s5Html += '</tr></thead><tbody>';
  accuracyData.forEach(a => {
    const rowColor = a.totalPnl > 0 ? 'rgba(76,175,80,0.08)' : a.totalPnl < 0 ? 'rgba(244,67,54,0.08)' : '';
    s5Html += `<tr style="background:${rowColor}">`;
    s5Html += `<td><strong>${a.label}</strong></td>`;
    s5Html += `<td class="num">${a.count}</td>`;
    s5Html += `<td class="num ${a.winRate >= 50 ? 'pnl-pos' : 'pnl-neg'}">${a.count ? fmt(a.winRate, 1) + '%' : '-'}</td>`;
    s5Html += `<td class="num ${pnlClass(a.avgPnl)}">${a.count ? fmt(a.avgPnl) + '%' : '-'}</td>`;
    s5Html += `<td class="num ${pnlClass(a.totalPnl)}"><strong>${a.count ? fmt(a.totalPnl) + '%' : '-'}</strong></td>`;
    s5Html += `<td class="num">${a.count ? (a.profitFactor >= 999 ? '?' : fmt(a.profitFactor)) : '-'}</td>`;
    s5Html += '</tr>';
  });
  s5Html += '</tbody></table></div>';

  // Avg PnL% by score band bar chart
  const maxAbsAccPnl = Math.max(1, ...accuracyData.map(a => Math.abs(a.avgPnl)));
  s5Html += '<div style="margin-top:16px"><h4 style="font-size:13px;color:var(--text-dim);margin-bottom:8px">Avg PnL% by Score Band</h4>';
  s5Html += '<div class="perf-bar-chart">';
  accuracyData.forEach(a => {
    const h = a.count ? Math.max(2, Math.abs(a.avgPnl) / maxAbsAccPnl * 160) : 2;
    const color = a.avgPnl >= 0 ? 'var(--green)' : 'var(--red)';
    s5Html += `<div class="perf-bar-wrap"><div class="perf-bar-val">${a.count ? fmt(a.avgPnl, 1) + '%' : '-'}</div><div class="perf-bar" style="height:${h}px;background:${color}" title="${a.label}: ${a.count} trades, avg ${fmt(a.avgPnl)}%"></div><div class="perf-bar-label">${a.label}</div></div>`;
  });
  s5Html += '</div>';

  // Verdict
  const highScorePicks = closed.filter(p => (p._perfScore || 0) >= 60);
  const lowScorePicks = closed.filter(p => (p._perfScore || 0) < 40);
  const highAvg = highScorePicks.length ? highScorePicks.reduce((s, p) => s + (p.pnl_pct || 0), 0) / highScorePicks.length : 0;
  const lowAvg = lowScorePicks.length ? lowScorePicks.reduce((s, p) => s + (p.pnl_pct || 0), 0) / lowScorePicks.length : 0;
  const scorePredictive = highAvg > lowAvg;
  const verdictColor = scorePredictive ? 'var(--green)' : 'var(--red)';
  const verdictIcon = scorePredictive ? '&#10003;' : '&#10007;';
  const verdictText = scorePredictive
    ? `Score IS predictive: High-score picks (>=60) avg ${fmt(highAvg)}% vs low-score (<40) avg ${fmt(lowAvg)}%`
    : `Score NOT predictive: High-score picks (>=60) avg ${fmt(highAvg)}% vs low-score (<40) avg ${fmt(lowAvg)}%`;
  s5Html += `<div style="margin-top:16px;padding:12px 16px;background:var(--card);border:1px solid ${verdictColor};border-radius:8px;font-size:13px"><span style="color:${verdictColor};font-weight:700;font-size:16px">${verdictIcon}</span> <span style="color:${verdictColor};font-weight:600">${verdictText}</span></div>`;
  s5Html += '</div></div>';

  // ?? SECTION 6: Super Parameter Enhancement ??
  let s6Html = '<div class="perf-section"><h3>Super Parameter Analysis</h3>';
  s6Html += '<p style="font-size:12px;color:var(--text-dim);margin-bottom:16px">Deep breakdown of trade parameters to find the optimal filter combination for winning trades.</p>';

  // Interactive Filters
  s6Html += '<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:12px 14px;background:var(--card);border:1px solid var(--border);border-radius:8px;margin-bottom:16px" id="param-filter-bar">';
  s6Html += '<label style="font-size:12px;color:var(--text-dim)">Score:</label><select id="pf-score" style="background:var(--bg);color:var(--text);border:1px solid var(--border);border-radius:4px;padding:4px 8px;font-size:12px"><option value="">All</option><option value="20">&gt; 20</option><option value="40">&gt; 40</option><option value="60">&gt; 60</option><option value="80">&gt; 80</option></select>';
  s6Html += '<label style="font-size:12px;color:var(--text-dim)">Confidence:</label><select id="pf-conf" style="background:var(--bg);color:var(--text);border:1px solid var(--border);border-radius:4px;padding:4px 8px;font-size:12px"><option value="">All</option><option value="0.4">&gt; 0.4</option><option value="0.6">&gt; 0.6</option><option value="0.8">&gt; 0.8</option></select>';
  s6Html += '<label style="font-size:12px;color:var(--text-dim)">Direction:</label><select id="pf-dir" style="background:var(--bg);color:var(--text);border:1px solid var(--border);border-radius:4px;padding:4px 8px;font-size:12px"><option value="">All</option><option value="LONG">LONG</option><option value="SHORT">SHORT</option></select>';
    var pfAssetOpts = '<option value="">All</option>';
  var pfAssetOrder = ['CRYPTO','EQUITY','FOREX','COMMODITY','FUTURES','ETF'];
  var pfAssetSeen = {};
  closed.concat(D.picks && D.picks.active || []).forEach(function(p) { var ac = (p.asset_class||'').toUpperCase(); if (ac && ac !== 'STOCK' && ac !== 'SPORTS') pfAssetSeen[ac] = true; });
  pfAssetOrder.forEach(function(k) { if (pfAssetSeen[k]) pfAssetOpts += '<option value="'+k+'">'+k+'</option>'; });
  Object.keys(pfAssetSeen).forEach(function(k) { if (pfAssetOrder.indexOf(k) === -1 && k !== 'SPORTS') pfAssetOpts += '<option value="'+k+'">'+k+'</option>'; });
  s6Html += '<label style="font-size:12px;color:var(--text-dim)">Asset:</label><select id="pf-asset" style="background:var(--bg);color:var(--text);border:1px solid var(--border);border-radius:4px;padding:4px 8px;font-size:12px">'+pfAssetOpts+'</select>';
  s6Html += '<label style="font-size:12px;color:var(--text-dim)">System:</label><select id="pf-sys" style="background:var(--bg);color:var(--text);border:1px solid var(--border);border-radius:4px;padding:4px 8px;font-size:12px"><option value="">All</option>';
  const allSystems6 = [...new Set(closed.map(p => p.source_system || 'unknown'))].sort();
  allSystems6.forEach(s => { s6Html += `<option value="${s}">${s.replace(/_/g,' ')}</option>`; });
  s6Html += '</select>';
  s6Html += '<button id="pf-apply" style="background:var(--purple);color:#000;border:none;border-radius:6px;padding:5px 14px;font-size:12px;font-weight:600;cursor:pointer;margin-left:8px">Apply Filters</button>';
  s6Html += '<button id="pf-reset" style="background:var(--card);color:var(--text-dim);border:1px solid var(--border);border-radius:6px;padding:5px 12px;font-size:12px;cursor:pointer">Reset</button>';
  s6Html += '</div>';

  // Container for parameter analysis tables (will be populated by JS)
  s6Html += '<div id="param-analysis-content"></div>';
  s6Html += '</div>';

  // ?? S7: Regime Validation (Mercury's Checklist) ??
  const rv = D.regime_validation || {};
  const mc = rv.mercury_checks || {};
  const rwb = rv.regime_wr_breakdown || {};
  const au = rv.alignment_uplift || {};
  const dc = rv.data_coverage || {};
  const arc = rv.active_regime_composition || {};

  let s7Html = '<div class="perf-section"><h3>Regime Validation (Mercury\'s Checklist)</h3>';
  s7Html += '<p style="font-size:12px;color:var(--text-dim);margin-bottom:12px">Validates whether the regime meta-router is improving trade selection. Three automated checks from Mercury\'s validation framework.</p>';

  const stt = mc.signal_to_trade_ratio || {};
  const rwr = mc.regime_specific_wr || {};
  const mdd = mc.max_dd_reduction || {};

  function checkBadge(pass_val) {
    if (pass_val === true) return '<span style="color:#22c55e;font-weight:700">PASS</span>';
    if (pass_val === false) return '<span style="color:#ef4444;font-weight:700">FAIL</span>';
    return '<span style="color:#f59e0b;font-weight:700">PENDING</span>';
  }

  s7Html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;margin-bottom:16px">';

  // Check 1: Signal-to-Trade Ratio
  s7Html += '<div style="background:var(--card);border:1px solid var(--border);border-radius:8px;padding:14px">';
  s7Html += '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px"><strong style="font-size:13px">1. Signal-to-Trade Ratio</strong>' + checkBadge(stt.pass) + '</div>';
  s7Html += '<div style="font-size:12px;color:var(--text-dim);margin-bottom:6px">' + (stt.description || 'Signal reduction ~30%, WR uplift >=5pp') + '</div>';
  s7Html += '<div style="font-size:12px">Misaligned (filtered): <strong>' + fmt(stt.misaligned_pct||0) + '%</strong> (target ~' + fmt(stt.target_pct||30) + '%)</div>';
  s7Html += '<div style="font-size:12px">Aligned WR: <strong style="color:var(--green)">' + fmt(stt.aligned_wr||0) + '%</strong> vs Misaligned WR: <strong style="color:var(--red)">' + fmt(stt.misaligned_wr||0) + '%</strong></div>';
  s7Html += '<div style="font-size:12px">WR Uplift: <strong style="color:' + ((stt.wr_improvement_pp||0)>=5?'var(--green)':'var(--red)') + '">' + (stt.wr_improvement_pp != null ? (stt.wr_improvement_pp>=0?'+':'') + fmt(stt.wr_improvement_pp) + 'pp' : 'N/A') + '</strong> (target >=5pp)</div>';
  s7Html += '</div>';

  // Check 2: Regime-Specific WR
  s7Html += '<div style="background:var(--card);border:1px solid var(--border);border-radius:8px;padding:14px">';
  s7Html += '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px"><strong style="font-size:13px">2. Regime-Specific WR</strong>';
  const rsPasses = [rwr.ranging_pass, rwr.high_vol_pass].filter(function(v) { return v !== null && v !== undefined; });
  const rsAllPass = rsPasses.length > 0 && rsPasses.every(function(v) { return v === true; });
  s7Html += (rsPasses.length > 0 ? checkBadge(rsAllPass) : checkBadge(null)) + '</div>';
  s7Html += '<div style="font-size:12px;color:var(--text-dim);margin-bottom:6px">' + (rwr.description || 'RANGING >55%, HIGH_VOL >50%') + '</div>';
  s7Html += '<div style="font-size:12px">RANGING WR: <strong style="color:' + ((rwr.ranging_wr||0)>55?'var(--green)':'var(--red)') + '">' + fmt(rwr.ranging_wr||0) + '%</strong> (' + (rwr.ranging_trades||0) + ' trades, target >55%)</div>';
  s7Html += '<div style="font-size:12px">HIGH_VOL WR: <strong style="color:' + ((rwr.high_vol_wr||0)>50?'var(--green)':'var(--red)') + '">' + fmt(rwr.high_vol_wr||0) + '%</strong> (' + (rwr.high_vol_trades||0) + ' trades, target >50%)</div>';
  s7Html += '</div>';

  // Check 3: Max-DD Reduction
  s7Html += '<div style="background:var(--card);border:1px solid var(--border);border-radius:8px;padding:14px">';
  s7Html += '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px"><strong style="font-size:13px">3. Max-DD Reduction</strong>' + checkBadge(null) + '</div>';
  s7Html += '<div style="font-size:12px;color:var(--text-dim);margin-bottom:6px">' + (mdd.description || 'Rolling 30d DD should shrink >=15%') + '</div>';
  s7Html += '<div style="font-size:12px;color:var(--text-dim)">' + (mdd.note || 'Requires rolling 30-day time series data') + '</div>';
  s7Html += '</div>';

  s7Html += '</div>';

  // Regime WR Breakdown Table
  s7Html += '<h4 style="font-size:13px;margin:16px 0 8px">Regime WR Breakdown</h4>';
  s7Html += '<div style="overflow-x:auto"><table class="data-table"><thead><tr>';
  s7Html += '<th>Regime</th><th class="num">Trades</th><th class="num">Wins</th><th class="num">Losses</th><th class="num">Win Rate</th>';
  s7Html += '</tr></thead><tbody>';
  var regimeOrder = ['TRENDING_UP','TRENDING_DOWN','RANGING','HIGH_VOLATILITY','CRASH'];
  var regimeLabels = {'TRENDING_UP':'Trending Up','TRENDING_DOWN':'Trending Down','RANGING':'Ranging','HIGH_VOLATILITY':'High Volatility','CRASH':'Crash'};
  var regimeColors = {'TRENDING_UP':'#22c55e','TRENDING_DOWN':'#ef4444','RANGING':'#f59e0b','HIGH_VOLATILITY':'#a78bfa','CRASH':'#dc2626'};
  regimeOrder.forEach(function(r) {
    var d = rwb[r] || {total:0,wins:0,losses:0,win_rate:0};
    s7Html += '<tr><td><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:' + regimeColors[r] + ';margin-right:6px"></span>' + regimeLabels[r] + '</td>';
    s7Html += '<td class="num">' + d.total + '</td><td class="num">' + d.wins + '</td><td class="num">' + d.losses + '</td>';
    s7Html += '<td class="num" style="color:' + (d.win_rate>50?'var(--green)':'var(--red)') + ';font-weight:600">' + (d.total > 0 ? fmt(d.win_rate) + '%' : '\u2014') + '</td></tr>';
  });
  s7Html += '</tbody></table></div>';

  // Alignment Uplift
  s7Html += '<h4 style="font-size:13px;margin:16px 0 8px">Alignment Uplift</h4>';
  s7Html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px;margin-bottom:12px">';
  s7Html += '<div style="background:var(--card);border:1px solid var(--border);border-radius:6px;padding:10px;text-align:center"><div style="font-size:11px;color:var(--text-dim)">Aligned WR</div><div style="font-size:20px;font-weight:700;color:var(--green)">' + (au.aligned_trades > 0 ? fmt(au.aligned_wr) + '%' : '\u2014') + '</div><div style="font-size:11px;color:var(--text-dim)">' + (au.aligned_trades||0) + ' trades</div></div>';
  s7Html += '<div style="background:var(--card);border:1px solid var(--border);border-radius:6px;padding:10px;text-align:center"><div style="font-size:11px;color:var(--text-dim)">Misaligned WR</div><div style="font-size:20px;font-weight:700;color:var(--red)">' + (au.misaligned_trades > 0 ? fmt(au.misaligned_wr) + '%' : '\u2014') + '</div><div style="font-size:11px;color:var(--text-dim)">' + (au.misaligned_trades||0) + ' trades</div></div>';
  s7Html += '<div style="background:var(--card);border:1px solid var(--border);border-radius:6px;padding:10px;text-align:center"><div style="font-size:11px;color:var(--text-dim)">Neutral WR</div><div style="font-size:20px;font-weight:700;color:var(--yellow)">' + (au.neutral_trades > 0 ? fmt(au.neutral_wr) + '%' : '\u2014') + '</div><div style="font-size:11px;color:var(--text-dim)">' + (au.neutral_trades||0) + ' trades</div></div>';
  s7Html += '<div style="background:var(--card);border:1px solid var(--border);border-radius:6px;padding:10px;text-align:center"><div style="font-size:11px;color:var(--text-dim)">Uplift (aligned - misaligned)</div><div style="font-size:20px;font-weight:700;color:' + ((au.uplift_pp||0)>=0?'var(--green)':'var(--red)') + '">' + (au.uplift_pp != null ? (au.uplift_pp>=0?'+':'') + fmt(au.uplift_pp) + 'pp' : '\u2014') + '</div><div style="font-size:11px;color:var(--text-dim)">target >=5pp</div></div>';
  s7Html += '</div>';

  // Signal Reduction & Data Coverage
  s7Html += '<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:12px">';
  s7Html += '<div style="background:var(--card);border:1px solid var(--border);border-radius:6px;padding:12px"><h4 style="font-size:12px;margin-bottom:6px">Active Pick Regime Composition</h4>';
  s7Html += '<div style="font-size:12px">Total active: <strong>' + (arc.total||0) + '</strong></div>';
  s7Html += '<div style="font-size:12px">With regime data: <strong>' + (arc.with_regime_data||0) + '</strong></div>';
  s7Html += '<div style="font-size:12px">Aligned: <strong style="color:var(--green)">' + (arc.aligned||0) + '</strong> | Misaligned: <strong style="color:var(--red)">' + (arc.misaligned||0) + '</strong> | Neutral: <strong>' + (arc.neutral||0) + '</strong></div>';
  s7Html += '<div style="font-size:12px;margin-top:4px">Signal reduction: <strong>' + fmt(rv.signal_reduction_pct||0) + '%</strong> misaligned (penalized -30% conf)</div></div>';
  s7Html += '<div style="background:var(--card);border:1px solid var(--border);border-radius:6px;padding:12px"><h4 style="font-size:12px;margin-bottom:6px">Data Coverage</h4>';
  s7Html += '<div style="font-size:12px">Closed with regime: <strong>' + (dc.closed_with_regime||0) + '</strong>/' + (dc.closed_total||0) + ' (<strong>' + fmt(dc.coverage_pct||0) + '%</strong>)</div>';
  s7Html += '<div style="font-size:12px">Closed with alignment: <strong>' + (dc.closed_with_alignment||0) + '</strong>/' + (dc.closed_total||0) + ' (<strong>' + fmt(dc.alignment_coverage_pct||0) + '%</strong>)</div>';
  if (dc.enrichment_note) {
    s7Html += '<div style="font-size:11px;color:var(--yellow);margin-top:6px">' + dc.enrichment_note + '</div>';
  }
  s7Html += '</div></div>';
  s7Html += '</div>';

  const blueprintBtn = '<div style="margin:0 0 16px;display:flex;gap:12px;align-items:center;">' +
    '<a href="trading_blueprint.html" target="_blank" style="display:inline-flex;align-items:center;gap:8px;padding:10px 20px;background:linear-gradient(135deg,#06b6d4,#a78bfa);color:#fff;border-radius:8px;text-decoration:none;font-weight:600;font-size:14px;">' +
    '\ud83d\udcca Open Crypto Trading Blueprint</a>' +
    '<span style="color:var(--text-dim);font-size:12px;">Full system analysis for AI/human review - strategy breakdowns, BT vs FWD, simulated optimal portfolios, reviewer questions</span></div>';
  el('tab-performance').innerHTML = blueprintBtn + s1Html + s2Html + s3Html + s4Html + s5Html + s6Html + s7Html;

  // ?? Wire up Super Parameter Analysis ??
  function renderParamAnalysis(filteredClosed) {
    const fc = filteredClosed || closed;
    let html = '';

    // Helper for building breakdown tables
    function buildBreakdownTable(title, bands, keyFn) {
      let t = `<div style="margin-bottom:24px"><h4 style="font-size:14px;color:var(--cyan);margin-bottom:8px">${title}</h4>`;
      t += '<div style="overflow-x:auto"><table class="data-table"><thead><tr>';
      t += '<th>Band</th><th># Trades</th><th>Win Rate</th><th>Avg PnL%</th><th>Total PnL%</th><th>Profit Factor</th>';
      t += '</tr></thead><tbody>';
      let bestBand = null, bestWR = -1;
      bands.forEach(b => {
        const picks = fc.filter(p => keyFn(p, b));
        const stats = calcStats(picks);
        if (stats.count >= 3 && stats.winRate > bestWR) { bestWR = stats.winRate; bestBand = b.label; }
        const rowBg = stats.totalPnl > 0 ? 'rgba(76,175,80,0.08)' : stats.totalPnl < 0 ? 'rgba(244,67,54,0.08)' : '';
        t += `<tr style="background:${rowBg}">`;
        t += `<td><strong>${b.label}</strong></td>`;
        t += `<td class="num">${stats.count}</td>`;
        t += `<td class="num ${stats.winRate >= 50 ? 'pnl-pos' : stats.count ? 'pnl-neg' : ''}">${stats.count ? fmt(stats.winRate, 1) + '%' : '-'}</td>`;
        t += `<td class="num ${pnlClass(stats.avgPnl)}">${stats.count ? fmt(stats.avgPnl) + '%' : '-'}</td>`;
        t += `<td class="num ${pnlClass(stats.totalPnl)}"><strong>${stats.count ? fmt(stats.totalPnl) + '%' : '-'}</strong></td>`;
        t += `<td class="num">${stats.count ? (stats.profitFactor >= 999 ? '&infin;' : fmt(stats.profitFactor)) : '-'}</td>`;
        t += '</tr>';
      });
      t += '</tbody></table></div>';
      if (bestBand) t += `<div style="font-size:11px;color:var(--green);margin-top:4px">Sweet spot: <strong>${bestBand}</strong> (${fmt(bestWR,1)}% WR, min 3 trades)</div>`;
      t += '</div>';
      return t;
    }

    // (a) Buy Score Distribution
    const scoreBands6 = [
      {label:'0-10',min:0,max:10},{label:'10-20',min:10,max:20},{label:'20-30',min:20,max:30},
      {label:'30-40',min:30,max:40},{label:'40-50',min:40,max:50},{label:'50-60',min:50,max:60},
      {label:'60-70',min:60,max:70},{label:'70-80',min:70,max:80},{label:'80-90',min:80,max:90},{label:'90-100',min:90,max:101}
    ];
    html += buildBreakdownTable('Buy Score Distribution', scoreBands6, (p, b) => {
      const s = p._perfScore || 0;
      return s >= b.min && s < b.max;
    });

    // (b) Confidence Distribution
    const confBands = [
      {label:'0 - 0.2',min:0,max:0.2},{label:'0.2 - 0.4',min:0.2,max:0.4},
      {label:'0.4 - 0.6',min:0.4,max:0.6},{label:'0.6 - 0.8',min:0.6,max:0.8},{label:'0.8 - 1.0',min:0.8,max:1.01}
    ];
    html += buildBreakdownTable('Confidence Distribution', confBands, (p, b) => {
      const c = p.confidence || 0;
      return c >= b.min && c < b.max;
    });

    // (c) R:R Ratio Analysis
    const rrBands = [
      {label:'< 1.0',min:-999,max:1.0},{label:'1.0 - 1.5',min:1.0,max:1.5},
      {label:'1.5 - 2.0',min:1.5,max:2.0},{label:'2.0 - 3.0',min:2.0,max:3.0},{label:'3.0+',min:3.0,max:9999}
    ];
    html += buildBreakdownTable('R:R Ratio Analysis', rrBands, (p, b) => {
      let rr = 0;
      if (p.entry_price && p.take_profit && p.stop_loss) {
        const risk = Math.abs(p.entry_price - p.stop_loss);
        const reward = Math.abs(p.take_profit - p.entry_price);
        rr = risk > 0 ? reward / risk : 0;
      }
      return rr >= b.min && rr < b.max;
    });

    // (d) Direction Analysis
    const dirBands = [{label:'LONG'},{label:'SHORT'}];
    html += '<div style="margin-bottom:24px"><h4 style="font-size:14px;color:var(--cyan);margin-bottom:8px">Direction Analysis</h4>';
    html += '<div style="overflow-x:auto"><table class="data-table"><thead><tr>';
    html += '<th>Direction</th><th># Trades</th><th>Win Rate</th><th>Avg PnL%</th><th>Total PnL%</th><th>Profit Factor</th>';
    html += '</tr></thead><tbody>';
    dirBands.forEach(b => {
      const picks = fc.filter(p => (p.direction || '').toUpperCase() === b.label);
      const stats = calcStats(picks);
      const rowBg = stats.totalPnl > 0 ? 'rgba(76,175,80,0.08)' : stats.totalPnl < 0 ? 'rgba(244,67,54,0.08)' : '';
      html += `<tr style="background:${rowBg}">`;
      html += `<td><span class="badge ${b.label === 'LONG' ? 'badge-long' : 'badge-short'}">${b.label}</span></td>`;
      html += `<td class="num">${stats.count}</td>`;
      html += `<td class="num ${stats.winRate >= 50 ? 'pnl-pos' : stats.count ? 'pnl-neg' : ''}">${stats.count ? fmt(stats.winRate, 1) + '%' : '-'}</td>`;
      html += `<td class="num ${pnlClass(stats.avgPnl)}">${stats.count ? fmt(stats.avgPnl) + '%' : '-'}</td>`;
      html += `<td class="num ${pnlClass(stats.totalPnl)}"><strong>${stats.count ? fmt(stats.totalPnl) + '%' : '-'}</strong></td>`;
      html += `<td class="num">${stats.count ? (stats.profitFactor >= 999 ? '&infin;' : fmt(stats.profitFactor)) : '-'}</td>`;
      html += '</tr>';
    });
    html += '</tbody></table></div></div>';

    // (e) Asset Class Analysis
    const assetBands = [{label:'CRYPTO'},{label:'EQUITY'},{label:'FOREX'}];
    html += '<div style="margin-bottom:24px"><h4 style="font-size:14px;color:var(--cyan);margin-bottom:8px">Asset Class Analysis</h4>';
    html += '<div style="overflow-x:auto"><table class="data-table"><thead><tr>';
    html += '<th>Asset Class</th><th># Trades</th><th>Win Rate</th><th>Avg PnL%</th><th>Total PnL%</th><th>Profit Factor</th>';
    html += '</tr></thead><tbody>';
    assetBands.forEach(b => {
      const picks = fc.filter(p => (p.asset_class || '').toUpperCase() === b.label);
      const stats = calcStats(picks);
      const rowBg = stats.totalPnl > 0 ? 'rgba(76,175,80,0.08)' : stats.totalPnl < 0 ? 'rgba(244,67,54,0.08)' : '';
      const badgeCls = b.label === 'CRYPTO' ? 'badge-crypto' : b.label === 'FOREX' ? 'badge-forex' : 'badge-equity';
      html += `<tr style="background:${rowBg}">`;
      html += `<td><span class="badge ${badgeCls}">${b.label}</span></td>`;
      html += `<td class="num">${stats.count}</td>`;
      html += `<td class="num ${stats.winRate >= 50 ? 'pnl-pos' : stats.count ? 'pnl-neg' : ''}">${stats.count ? fmt(stats.winRate, 1) + '%' : '-'}</td>`;
      html += `<td class="num ${pnlClass(stats.avgPnl)}">${stats.count ? fmt(stats.avgPnl) + '%' : '-'}</td>`;
      html += `<td class="num ${pnlClass(stats.totalPnl)}"><strong>${stats.count ? fmt(stats.totalPnl) + '%' : '-'}</strong></td>`;
      html += `<td class="num">${stats.count ? (stats.profitFactor >= 999 ? '&infin;' : fmt(stats.profitFactor)) : '-'}</td>`;
      html += '</tr>';
    });
    html += '</tbody></table></div></div>';

    // (f) Optimal Filter Finder
    const overallStats = calcStats(fc);
    // Find best score threshold (min 5 trades)
    let bestScoreThresh = 0, bestScoreWR = 0, bestScoreAvg = 0;
    [20,40,60,80].forEach(t => {
      const p = fc.filter(x => (x._perfScore||0) > t);
      if (p.length >= 5) {
        const s = calcStats(p);
        if (s.winRate > bestScoreWR) { bestScoreWR = s.winRate; bestScoreThresh = t; bestScoreAvg = s.avgPnl; }
      }
    });
    // Best confidence threshold
    let bestConfThresh = 0, bestConfWR = 0, bestConfAvg = 0;
    [0.4,0.6,0.8].forEach(t => {
      const p = fc.filter(x => (x.confidence||0) > t);
      if (p.length >= 5) {
        const s = calcStats(p);
        if (s.winRate > bestConfWR) { bestConfWR = s.winRate; bestConfThresh = t; bestConfAvg = s.avgPnl; }
      }
    });
    // Best R:R threshold
    let bestRRThresh = 0, bestRRWR = 0;
    [1.0,1.5,2.0,3.0].forEach(t => {
      const p = fc.filter(x => {
        if (!x.entry_price || !x.take_profit || !x.stop_loss) return false;
        const risk = Math.abs(x.entry_price - x.stop_loss);
        const reward = Math.abs(x.take_profit - x.entry_price);
        return risk > 0 && (reward/risk) >= t;
      });
      if (p.length >= 5) {
        const s = calcStats(p);
        if (s.winRate > bestRRWR) { bestRRWR = s.winRate; bestRRThresh = t; }
      }
    });
    // Best direction
    const longPicks = fc.filter(p => (p.direction||'').toUpperCase() === 'LONG');
    const shortPicks = fc.filter(p => (p.direction||'').toUpperCase() === 'SHORT');
    const longStats = calcStats(longPicks);
    const shortStats = calcStats(shortPicks);
    const bestDir = longStats.winRate >= shortStats.winRate ? 'LONG' : 'SHORT';
    const bestDirWR = Math.max(longStats.winRate, shortStats.winRate);
    // Best system
    let bestSysName = '-', bestSysWR = 0, bestSysPnl = -Infinity;
    Object.entries(systemMap).forEach(([name, picks]) => {
      if (picks.length >= 3) {
        const s = calcStats(picks);
        if (s.totalPnl > bestSysPnl) { bestSysPnl = s.totalPnl; bestSysName = name; bestSysWR = s.winRate; }
      }
    });
    // Best strategy
    let bestStratName = '-', bestStratWR = 0, bestStratPnl = -Infinity;
    Object.entries(strategyMap).forEach(([name, data]) => {
      if ((data?.picks || []).length >= 3) {
        const s = calcStats(data?.picks || []);
        if (s.totalPnl > bestStratPnl) { bestStratPnl = s.totalPnl; bestStratName = name; bestStratWR = s.winRate; }
      }
    });

    html += '<div style="margin-bottom:24px;padding:18px 20px;background:linear-gradient(135deg,rgba(167,139,250,0.08),rgba(34,211,238,0.08));border:1px solid var(--purple);border-radius:10px">';
    html += '<h4 style="font-size:15px;color:var(--purple);margin-bottom:12px">Optimal Filter Finder</h4>';
    html += `<p style="font-size:13px;color:var(--text);line-height:1.8;margin-bottom:8px">Based on <strong>${fc.length}</strong> closed trades, the optimal filters for winning trades are:</p>`;
    html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:8px;font-size:13px">';
    html += `<div style="padding:8px 12px;background:var(--card);border-radius:6px;border:1px solid var(--border)"><span style="color:var(--text-dim)">Score:</span> <strong style="color:var(--green)">&gt; ${bestScoreThresh}</strong> <span style="color:var(--text-dim)">(${fmt(bestScoreWR,1)}% WR, ${fmt(bestScoreAvg)}% avg)</span></div>`;
    html += `<div style="padding:8px 12px;background:var(--card);border-radius:6px;border:1px solid var(--border)"><span style="color:var(--text-dim)">Confidence:</span> <strong style="color:var(--green)">&gt; ${bestConfThresh}</strong> <span style="color:var(--text-dim)">(${fmt(bestConfWR,1)}% WR)</span></div>`;
    html += `<div style="padding:8px 12px;background:var(--card);border-radius:6px;border:1px solid var(--border)"><span style="color:var(--text-dim)">R:R:</span> <strong style="color:var(--green)">&gt; ${bestRRThresh}</strong> <span style="color:var(--text-dim)">(${fmt(bestRRWR,1)}% WR)</span></div>`;
    html += `<div style="padding:8px 12px;background:var(--card);border-radius:6px;border:1px solid var(--border)"><span style="color:var(--text-dim)">Direction:</span> <strong style="color:${bestDir==='LONG'?'var(--green)':'var(--red)'}">${bestDir}</strong> <span style="color:var(--text-dim)">(${fmt(bestDirWR,1)}% WR)</span></div>`;
    html += `<div style="padding:8px 12px;background:var(--card);border-radius:6px;border:1px solid var(--border)"><span style="color:var(--text-dim)">Best System:</span> <strong style="color:var(--cyan)">${bestSysName.replace(/_/g,' ')}</strong> <span style="color:var(--text-dim)">(${fmt(bestSysWR,1)}% WR)</span></div>`;
    html += `<div style="padding:8px 12px;background:var(--card);border-radius:6px;border:1px solid var(--border)"><span style="color:var(--text-dim)">Best Strategy:</span> <strong style="color:var(--cyan)">${bestStratName.replace(/_/g,' ')}</strong> <span style="color:var(--text-dim)">(${fmt(bestStratWR,1)}% WR)</span></div>`;
    html += '</div></div>';

    // Filtered summary
    html += `<div style="padding:10px 14px;background:var(--card);border:1px solid var(--border);border-radius:8px;font-size:12px;color:var(--text-dim)">Showing <strong style="color:var(--text)">${fc.length}</strong> trades | WR: <strong class="${overallStats.winRate >= 50 ? 'pnl-pos' : 'pnl-neg'}">${fmt(overallStats.winRate,1)}%</strong> | Total PnL: <strong class="${pnlClass(overallStats.totalPnl)}">${fmt(overallStats.totalPnl)}%</strong> | PF: <strong>${overallStats.profitFactor >= 999 ? '&infin;' : fmt(overallStats.profitFactor)}</strong></div>`;

    el('param-analysis-content').innerHTML = html;
  }

  // Initial render of param analysis
  renderParamAnalysis(closed);

  // Wire up filter buttons
  setTimeout(() => {
    const pfApply = document.getElementById('pf-apply');
    const pfReset = document.getElementById('pf-reset');
    if (pfApply) pfApply.addEventListener('click', () => {
      let filtered = closed.slice();
      const scoreMin = parseFloat(document.getElementById('pf-score')?.value || '');
      const confMin = parseFloat(document.getElementById('pf-conf')?.value || '');
      const dirVal = document.getElementById('pf-dir')?.value || '';
      const assetVal = document.getElementById('pf-asset')?.value || '';
      const sysVal = document.getElementById('pf-sys')?.value || '';
      if (!isNaN(scoreMin) && scoreMin > 0) filtered = filtered.filter(p => (p._perfScore || 0) > scoreMin);
      if (!isNaN(confMin) && confMin > 0) filtered = filtered.filter(p => (p.confidence || 0) > confMin);
      if (dirVal) filtered = filtered.filter(p => (p.direction || '').toUpperCase() === dirVal);
      if (assetVal) filtered = filtered.filter(p => (p.asset_class || '').toUpperCase() === assetVal);
      if (sysVal) filtered = filtered.filter(p => (p.source_system || '') === sysVal);
      renderParamAnalysis(filtered);
    });
    if (pfReset) pfReset.addEventListener('click', () => {
      ['pf-score','pf-conf','pf-dir','pf-asset','pf-sys'].forEach(id => {
        const sel = document.getElementById(id);
        if (sel) sel.value = '';
      });
      renderParamAnalysis(closed);
    });
  }, 100);

  // Wire up table sorting for performance tables
  ['perf-threshold-table', 'perf-system-table', 'perf-strategy-table', 'perf-accuracy-table'].forEach(tableId => {
    const table = document.getElementById(tableId);
    if (!table) return;
    table.querySelectorAll('th[data-col]').forEach(th => {
      th.addEventListener('click', () => {
        const col = th.dataset.col;
        const tbody = table.querySelector('tbody');
        const rows = Array.from(tbody.querySelectorAll('tr'));
        const idx = Array.from(th.parentElement.children).indexOf(th);
        const isAsc = th.dataset.sortDir !== 'asc';
        th.parentElement.querySelectorAll('th').forEach(h => h.dataset.sortDir = '');
        th.dataset.sortDir = isAsc ? 'asc' : 'desc';
        rows.sort((a, b) => {
          let aVal = a.children[idx]?.textContent?.trim() || '';
          let bVal = b.children[idx]?.textContent?.trim() || '';
          const aNum = parseFloat(aVal.replace(/[%?,]/g, ''));
          const bNum = parseFloat(bVal.replace(/[%?,]/g, ''));
          if (!isNaN(aNum) && !isNaN(bNum)) return isAsc ? aNum - bNum : bNum - aNum;
          return isAsc ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal);
        });
        rows.forEach(r => tbody.appendChild(r));
      });
    });
  });
}

function renderMarketIntelCard() {
  const mkt = window._multiDimMarket;
  if (!mkt) return;
  // Find or create the market intel container
  let container = document.getElementById('market-intel-card');
  if (!container) {
    // Insert before the overview tab content
    const overviewTab = document.getElementById('tab-overview');
    if (!overviewTab) return;
    container = document.createElement('div');
    container.id = 'market-intel-card';
    container.style.cssText = 'margin:12px 0;padding:16px;border-radius:12px;background:rgba(30,30,50,0.8);border:1px solid rgba(100,100,255,0.2);';
    overviewTab.insertBefore(container, overviewTab.firstChild);
  }
  const fg = mkt.fear_greed || mkt.fearGreed || {};
  const fgVal = fg.value || fg.score || window._fearGreedValue || '?';
  const fgLabel = fg.label || fg.classification || (fgVal > 70 ? 'Greed' : fgVal > 55 ? 'Neutral' : fgVal > 30 ? 'Fear' : 'Extreme Fear');
  const fgColor = fgVal > 70 ? '#22c55e' : fgVal > 55 ? '#eab308' : fgVal > 30 ? '#f97316' : '#ef4444';
  const regime = mkt.regime || mkt.market_regime || mkt.regime_label || '?';
  const regimeColor = /bull/i.test(regime) ? '#22c55e' : /bear/i.test(regime) ? '#ef4444' : /high.?vol/i.test(regime) ? '#f97316' : '#94a3b8';
  const vix = mkt.vix || mkt.VIX || '?';
  const topConviction = mkt.top_picks || mkt.top_conviction || [];
  const dimensions = mkt.dimensions || mkt.scores || {};

  let html = '<div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">';
  html += '<span style="font-size:16px;font-weight:700;color:var(--cyan)">Market Intelligence</span>';
  html += '<span style="font-size:10px;color:var(--text-dim);margin-left:auto">via Investment Hub Multi-Dim</span>';
  html += '</div>';
  html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:12px">';
  // Fear & Greed
  html += '<div style="text-align:center;padding:10px;border-radius:8px;background:rgba(0,0,0,0.3)">';
  html += '<div style="font-size:11px;color:var(--text-dim)">Fear & Greed</div>';
  html += '<div style="font-size:24px;font-weight:700;color:' + fgColor + '">' + fgVal + '</div>';
  html += '<div style="font-size:10px;color:' + fgColor + '">' + fgLabel + '</div>';
  html += '</div>';
  // Regime
  html += '<div style="text-align:center;padding:10px;border-radius:8px;background:rgba(0,0,0,0.3)">';
  html += '<div style="font-size:11px;color:var(--text-dim)">Market Regime</div>';
  html += '<div style="font-size:18px;font-weight:700;color:' + regimeColor + '">' + regime + '</div>';
  html += '</div>';
  // VIX
  html += '<div style="text-align:center;padding:10px;border-radius:8px;background:rgba(0,0,0,0.3)">';
  html += '<div style="font-size:11px;color:var(--text-dim)">VIX</div>';
  html += '<div style="font-size:24px;font-weight:700;color:' + (vix > 25 ? '#ef4444' : vix > 18 ? '#f97316' : '#22c55e') + '">' + (typeof vix === 'number' ? vix.toFixed(1) : vix) + '</div>';
  html += '</div>';
  // Edge Stats count
  const edgeStats = window._edgeStats;
  if (edgeStats) {
    const edgeAlgos = edgeStats.algorithms || edgeStats.stats || [];
    const edgeCount = Array.isArray(edgeAlgos) ? edgeAlgos.filter(a => a.edge || a.has_edge).length : 0;
    html += '<div style="text-align:center;padding:10px;border-radius:8px;background:rgba(0,0,0,0.3)">';
    html += '<div style="font-size:11px;color:var(--text-dim)">Edge Algos</div>';
    html += '<div style="font-size:24px;font-weight:700;color:var(--cyan)">' + edgeCount + '</div>';
    html += '<div style="font-size:10px;color:var(--text-dim)">with proven edge</div>';
    html += '</div>';
  }
  // Goldmine health
  const gm = window._goldmineHealth;
  if (gm) {
    const gmSystems = gm.systems || gm.system_count || '?';
    const gmAlerts = gm.alerts || gm.alert_count || 0;
    html += '<div style="text-align:center;padding:10px;border-radius:8px;background:rgba(0,0,0,0.3)">';
    html += '<div style="font-size:11px;color:var(--text-dim)">Goldmine</div>';
    html += '<div style="font-size:18px;font-weight:700;color:' + (gmAlerts > 5 ? '#ef4444' : '#22c55e') + '">' + gmAlerts + ' alerts</div>';
    html += '</div>';
  }
  html += '</div>';
  // Dimension scores if available
  const dimKeys = Object.keys(dimensions);
  if (dimKeys.length > 0) {
    html += '<div style="margin-top:10px;display:flex;flex-wrap:wrap;gap:6px">';
    dimKeys.slice(0, 8).forEach(k => {
      const v = dimensions[k];
      const pct = typeof v === 'number' ? v : parseFloat(v) || 0;
      html += '<span style="padding:3px 8px;border-radius:4px;font-size:10px;background:rgba(100,100,255,0.15);color:var(--text)">' + k + ': ' + (pct > 1 ? pct.toFixed(0) + '%' : (pct*100).toFixed(0) + '%') + '</span>';
    });
    html += '</div>';
  }
  // Top conviction tickers
  if (topConviction.length > 0) {
    html += '<div style="margin-top:8px;font-size:10px;color:var(--text-dim)">Top conviction: ';
    html += topConviction.slice(0, 5).map(t => '<span style="color:var(--cyan)">' + (t.symbol || t.ticker || t) + '</span>').join(', ');
    html += '</div>';
  }
  container.innerHTML = html;
}

// ?? KIMI Comparison Card ??
function renderKimiComparison() {
  const kimi = window._kimiPicks;
  if (!kimi) return; // non-blocking fetch may not have completed yet
  // Find or create the kimi container, placed after the market intel card in overview tab
  let container = document.getElementById('kimi-comparison-card');
  if (!container) {
    const overviewTab = document.getElementById('tab-overview');
    if (!overviewTab) return;
    container = document.createElement('div');
    container.id = 'kimi-comparison-card';
    container.style.cssText = 'margin:12px 0;padding:16px;border-radius:12px;background:rgba(40,20,60,0.8);border:1px solid rgba(167,139,250,0.3);';
    // Insert after market-intel-card if it exists, else prepend
    const mktCard = document.getElementById('market-intel-card');
    if (mktCard && mktCard.nextSibling) {
      overviewTab.insertBefore(container, mktCard.nextSibling);
    } else if (mktCard) {
      overviewTab.appendChild(container);
    } else {
      overviewTab.insertBefore(container, overviewTab.firstChild);
    }
  }

  if (!kimi) {
    container.innerHTML = '<div style="display:flex;align-items:center;gap:8px;margin-bottom:6px"><span style="font-size:15px;font-weight:700;color:var(--purple)">KIMI Rise of the Claw</span><span style="font-size:10px;color:var(--text-dim);margin-left:auto">Loading\u2026</span></div>';
    return;
  }

  // Normalize data — unified_picks.json may have picks[] or active_picks[]+closed_picks[]
  const activePicks = kimi.active_picks || kimi.activePicks || (Array.isArray(kimi.picks) ? kimi.picks.filter(p => p.status === 'active' || !p.status) : []);
  const closedPicks = kimi.closed_picks || kimi.closedPicks || (Array.isArray(kimi.picks) ? kimi.picks.filter(p => p.status && p.status !== 'active') : []);
  const summary = kimi.summary || {};

  const activeCount = activePicks.length;
  const closedCount = closedPicks.length;

  // Win rate from closed picks
  let wr = summary.win_rate != null ? summary.win_rate : null;
  if (wr == null && closedCount > 0) {
    const wins = closedPicks.filter(p => (p.status || '').toUpperCase() === 'WON' || (p.realized_pnl_pct || p.pnl_pct || 0) > 0).length;
    wr = Math.round((wins / closedCount) * 100);
  }
  const wrText = wr != null ? wr + '%' : '\u2014';
  const wrColor = wr == null ? 'var(--text-dim)' : wr >= 55 ? '#22c55e' : wr >= 40 ? '#f59e0b' : '#ef4444';

  // Total PnL from closed picks
  let totalPnl = summary.total_pnl != null ? summary.total_pnl : null;
  if (totalPnl == null && closedCount > 0) {
    totalPnl = closedPicks.reduce((acc, p) => acc + (p.realized_pnl_pct || p.pnl_pct || 0), 0);
    totalPnl = Math.round(totalPnl * 100) / 100;
  }
  const pnlText = totalPnl != null ? (totalPnl >= 0 ? '+' : '') + totalPnl.toFixed(2) + '%' : '\u2014';
  const pnlColor = totalPnl == null ? 'var(--text-dim)' : totalPnl >= 0 ? '#22c55e' : '#ef4444';

  // Overlap with audit active picks (D.picks is { active, recent_closed }, not an array)
  const auditPickList = (D.picks && Array.isArray(D.picks.active)) ? D.picks.active : (Array.isArray(D.picks) ? D.picks : []);
  const auditActive = auditPickList.filter(p => (p.status || '').toLowerCase() === 'active');
  const auditSymbols = new Set(auditActive.map(p => (p.symbol || '').toUpperCase().replace(/-USD$/, '')));
  const kimiSymbols = activePicks.map(p => (p.symbol || '').toUpperCase().replace(/-USD$/, ''));
  const overlapSymbols = kimiSymbols.filter(s => auditSymbols.has(s));
  const overlapCount = overlapSymbols.length;

  let html = '<div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">';
  html += '<span style="font-size:15px;font-weight:700;color:var(--purple)">KIMI Rise of the Claw</span>';
  html += '<span style="font-size:10px;color:var(--text-dim);margin-left:auto">vs Audit Active Picks</span>';
  html += '</div>';

  // Stats row
  html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:10px;margin-bottom:12px">';
  // Active count
  html += '<div style="text-align:center;padding:8px;border-radius:8px;background:rgba(0,0,0,0.3)">';
  html += '<div style="font-size:10px;color:var(--text-dim)">Active</div>';
  html += '<div style="font-size:22px;font-weight:700;color:var(--purple)">' + activeCount + '</div>';
  html += '</div>';
  // Closed count
  html += '<div style="text-align:center;padding:8px;border-radius:8px;background:rgba(0,0,0,0.3)">';
  html += '<div style="font-size:10px;color:var(--text-dim)">Closed</div>';
  html += '<div style="font-size:22px;font-weight:700;color:var(--text)">' + closedCount + '</div>';
  html += '</div>';
  // Win rate
  html += '<div style="text-align:center;padding:8px;border-radius:8px;background:rgba(0,0,0,0.3)">';
  html += '<div style="font-size:10px;color:var(--text-dim)">Win Rate</div>';
  html += '<div style="font-size:22px;font-weight:700;color:' + wrColor + '">' + wrText + '</div>';
  html += '</div>';
  // PnL
  html += '<div style="text-align:center;padding:8px;border-radius:8px;background:rgba(0,0,0,0.3)">';
  html += '<div style="font-size:10px;color:var(--text-dim)">Total PnL</div>';
  html += '<div style="font-size:18px;font-weight:700;color:' + pnlColor + '">' + pnlText + '</div>';
  html += '</div>';
  // Overlap
  html += '<div style="text-align:center;padding:8px;border-radius:8px;background:rgba(0,0,0,0.3)">';
  html += '<div style="font-size:10px;color:var(--text-dim)">Overlap</div>';
  html += '<div style="font-size:22px;font-weight:700;color:' + (overlapCount > 0 ? '#f59e0b' : 'var(--text-dim)') + '">' + overlapCount + '</div>';
  html += '<div style="font-size:9px;color:var(--text-dim)">shared picks</div>';
  html += '</div>';
  html += '</div>';

  // Overlap callout
  if (overlapCount > 0) {
    html += '<div style="margin-bottom:10px;padding:6px 10px;border-radius:6px;background:rgba(245,158,11,0.1);border:1px solid rgba(245,158,11,0.3);font-size:11px;color:#f59e0b">';
    html += '\u26a1 ' + overlapCount + ' shared with audit: ' + overlapSymbols.slice(0, 8).join(', ');
    html += '</div>';
  }

  // Top 5 active KIMI picks mini table
  if (activePicks.length > 0) {
    html += '<div style="font-size:11px;color:var(--text-dim);margin-bottom:5px;text-transform:uppercase;letter-spacing:0.5px">Top 5 Active KIMI Picks</div>';
    html += '<table style="width:100%;border-collapse:collapse;font-size:12px">';
    html += '<thead><tr style="color:var(--text-dim);font-size:10px;text-transform:uppercase">';
    html += '<th style="text-align:left;padding:4px 6px;border-bottom:1px solid rgba(255,255,255,0.1)">Symbol</th>';
    html += '<th style="text-align:right;padding:4px 6px;border-bottom:1px solid rgba(255,255,255,0.1)">Entry</th>';
    html += '<th style="text-align:right;padding:4px 6px;border-bottom:1px solid rgba(255,255,255,0.1)">Current</th>';
    html += '<th style="text-align:right;padding:4px 6px;border-bottom:1px solid rgba(255,255,255,0.1)">P&amp;L</th>';
    html += '<th style="text-align:left;padding:4px 6px;border-bottom:1px solid rgba(255,255,255,0.1)">Signal</th>';
    html += '</tr></thead><tbody>';
    activePicks.slice(0, 5).forEach(p => {
      const sym = p.symbol || p.ticker || '?';
      const entry = parseFloat(p.entryPrice || p.entry_price || 0) || 0;
      const current = parseFloat(p.currentPrice || p.current_price || 0) || 0;
      const pnlPct = entry > 0 && current > 0 ? ((current - entry) / entry * 100) : (p.pnl_pct || p.realized_pnl_pct || null);
      const pnlStr = pnlPct != null ? (pnlPct >= 0 ? '+' : '') + pnlPct.toFixed(2) + '%' : '\u2014';
      const pnlC = pnlPct == null ? 'var(--text-dim)' : pnlPct >= 0 ? '#22c55e' : '#ef4444';
      const isOverlap = auditSymbols.has(sym.toUpperCase().replace(/-USD$/, ''));
      const rowBg = isOverlap ? 'background:rgba(245,158,11,0.07)' : '';
      const signal = p.signal || p.direction || p.reason || '';
      html += '<tr style="' + rowBg + '">';
      html += '<td style="padding:4px 6px;color:' + (isOverlap ? '#f59e0b' : 'var(--cyan)') + ';font-weight:600">' + sym + (isOverlap ? ' \u2605' : '') + '</td>';
      html += '<td style="text-align:right;padding:4px 6px;font-variant-numeric:tabular-nums">' + (entry > 0 ? '$' + entry.toFixed(4) : '\u2014') + '</td>';
      html += '<td style="text-align:right;padding:4px 6px;font-variant-numeric:tabular-nums">' + (current > 0 ? '$' + current.toFixed(4) : '\u2014') + '</td>';
      html += '<td style="text-align:right;padding:4px 6px;color:' + pnlC + ';font-weight:600">' + pnlStr + '</td>';
      html += '<td style="padding:4px 6px;color:var(--text-dim);font-size:10px;max-width:140px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="' + signal.replace(/"/g, '&quot;') + '">' + signal.slice(0, 40) + (signal.length > 40 ? '\u2026' : '') + '</td>';
      html += '</tr>';
    });
    html += '</tbody></table>';
  } else {
    html += '<div style="color:var(--text-dim);font-size:12px;font-style:italic;text-align:center;padding:8px">No active KIMI picks</div>';
  }

  container.innerHTML = html;
}

// ?? ML Health Tab ??
function renderMLHealth() {
  const container = el('tab-mlhealth');
  const systems = D.ml_health || [];
  if (!systems.length) {
    container.innerHTML = '<div class="empty-state"><h3>No ML health data</h3><p>ML health data will appear after the next generator run.</p></div>';
    return;
  }
  const now = Date.now();
  let hasStaleAlert = false;
  let cards = '';

  systems.forEach(s => {
    // Determine staleness
    let ageHours = null;
    let ageText = 'N/A';
    if (s.updated_at) {
      const updMs = new Date(s.updated_at).getTime();
      ageHours = (now - updMs) / 3600000;
      if (ageHours < 1) ageText = Math.round(ageHours * 60) + 'm ago';
      else if (ageHours < 48) ageText = Math.round(ageHours) + 'h ago';
      else ageText = Math.round(ageHours / 24) + 'd ago';
    }

    // Color logic: green=active+recent, yellow=heuristic or >12h, red=disabled or >48h or AUC<0.50
    let color = 'var(--green)';
    let statusLabel = 'Active';
    if (s.status === 'disabled') {
      color = 'var(--red)';
      statusLabel = 'Disabled';
    } else if (s.status === 'anti_predictive') {
      color = 'var(--red)';
      statusLabel = 'Anti-Predictive';
    } else if (s.status === 'heuristic_fallback') {
      color = 'var(--yellow)';
      statusLabel = 'Heuristic Fallback';
    } else if (ageHours !== null && ageHours > 48) {
      color = 'var(--red)';
      statusLabel = 'Stale (>48h)';
    } else if (ageHours !== null && ageHours > 12) {
      color = 'var(--yellow)';
      statusLabel = 'Aging (>12h)';
    }
    if (s.cv_auc !== undefined && s.cv_auc !== null && s.cv_auc < 0.50) {
      color = 'var(--red)';
      statusLabel = 'AUC < 0.50';
    }
    if (ageHours !== null && ageHours > 24) hasStaleAlert = true;

    const aucDisplay = (s.cv_auc !== undefined && s.cv_auc !== null)
      ? '<div style="margin-top:8px"><span style="color:var(--text-dim);font-size:11px">CV AUC</span><div style="font-size:22px;font-weight:700;color:' + (s.cv_auc >= 0.65 ? 'var(--green)' : s.cv_auc >= 0.50 ? 'var(--yellow)' : 'var(--red)') + '">' + s.cv_auc.toFixed(4) + '</div></div>'
      : '';
    const versionDisplay = s.version ? '<div style="margin-top:4px;font-size:11px;color:var(--text-dim)">Version: ' + s.version + '</div>' : '';
    const reasonDisplay = s.reason ? '<div style="margin-top:4px;font-size:11px;color:var(--red)">' + s.reason + '</div>' : '';
    const linkDisplay = s.link ? '<a href="' + s.link + '" target="_blank" style="display:inline-block;margin-top:8px;font-size:11px;color:var(--purple)">Open Dashboard</a>' : '';

    cards += `<div style="background:var(--card);border:1px solid var(--border);border-radius:10px;padding:18px;position:relative;overflow:hidden">
      <div style="position:absolute;top:0;left:0;right:0;height:3px;background:${color}"></div>
      <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:8px">
        <h3 style="font-size:15px;color:var(--text);margin:0">${s.system}</h3>
        <span style="font-size:11px;font-weight:600;padding:3px 8px;border-radius:4px;background:${color}20;color:${color};border:1px solid ${color}40">${statusLabel}</span>
      </div>
      <div style="font-size:12px;color:var(--text-dim);margin-bottom:4px">${s.model_type}</div>
      <div style="font-size:12px;margin-bottom:4px">
        <span style="color:var(--text-dim)">Mode:</span>
        <span style="color:${s.mode === 'disabled' ? 'var(--red)' : s.mode === 'heuristic' ? 'var(--yellow)' : 'var(--cyan)'};font-weight:600">${s.mode}</span>
      </div>
      <div style="font-size:12px">
        <span style="color:var(--text-dim)">Updated:</span>
        <span style="color:${ageHours !== null && ageHours > 24 ? 'var(--red)' : ageHours !== null && ageHours > 12 ? 'var(--yellow)' : 'var(--text)'}">${ageText}${ageHours !== null && ageHours > 24 ? ' &#9888;' : ''}</span>
      </div>
      ${aucDisplay}${versionDisplay}${reasonDisplay}${linkDisplay}
    </div>`;
  });

  let staleWarning = '';
  if (hasStaleAlert) {
    staleWarning = '<div style="background:rgba(244,67,54,0.15);border:1px solid var(--red);border-radius:8px;padding:12px 16px;margin-bottom:16px;font-size:13px;color:var(--red)">' +
      '<strong>&#9888; Staleness Alert:</strong> One or more ML systems have not been updated in over 24 hours. Check GitHub Actions workflows.' +
      '</div>';
  }

  container.innerHTML = '<div style="padding:8px 0">' +
    '<h2 style="font-size:18px;margin-bottom:16px;color:var(--text)">ML System Health Monitor</h2>' +
    staleWarning +
    '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px">' +
    cards +
    '</div>' +
    '<div style="margin-top:16px;font-size:11px;color:var(--text-dim)">Color coding: <span style="color:var(--green)">&#9679;</span> Active + recent &nbsp; <span style="color:var(--yellow)">&#9679;</span> Heuristic / >12h stale &nbsp; <span style="color:var(--red)">&#9679;</span> Disabled / >48h stale / AUC &lt; 0.50</div>' +
    '</div>';
}

// ?? 4-AI Battle Tab ??
function renderAIBattle() {
  const container = document.getElementById('ai-battle-body');
  if (!container) return;
  const agents = [
    // Phase 2 picks (fresh round - all SHORT bias after Phase 1 lessons)
    {name: 'Claude P2', color: '#22d3ee', icon: 'C2', url: 'data/claude_top_picks_phase2.json', parser: 'claude'},
    {name: 'Grok P2', color: '#fb923c', icon: 'G2', url: 'data/grok_top_picks_phase2.json', parser: 'grok'},
    {name: 'Mercury P2', color: '#34d399', icon: 'M2', url: 'data/mercury_top_picks_phase2.json', parser: 'mercury'},
    {name: 'KIMI P2', color: '#ff6b9d', icon: 'K2', url: 'data/kimi_top_picks_phase2.json', parser: 'kimi'},
    {name: 'AG P2', color: '#a78bfa', icon: 'A2', url: 'data/ag_top_picks_phase2.json', parser: 'ag'},
    // Phase 1 picks (initial round - tracking to completion)
    {name: 'Grok P1', color: '#fb923c44', icon: 'G1', url: 'data/grok_top_picks.json', parser: 'grok'},
    {name: 'Mercury P1', color: '#34d39944', icon: 'M1', url: 'data/mercury_top_picks.json', parser: 'mercury'},
    {name: 'KIMI P1', color: '#ff6b9d44', icon: 'K1', url: 'data/kimi_top_3_live_picks.json', parser: 'kimi'},
    {name: 'AG P1', color: '#a78bfa44', icon: 'A1', url: 'data/ag_top_picks.json', parser: 'ag'},
    {name: 'Claude P1', color: '#22d3ee44', icon: 'C1', url: 'data/claude_top_picks.json', parser: 'claude'}
  ];
  function normalizePicks(data, parser) {
    if (!data) return [];
    if (parser === 'claude') return (data?.picks || []).map(p => ({symbol: p.symbol, dir: p.direction, entry: p.entry_price, tp: p.take_profit, sl: p.stop_loss, rr: p.risk_reward, conf: p.confidence, strategy: p.strategy, reason: p.reasoning || p.reason || '', status: p.status, outcome: p.outcome, pnl_pct: p.pnl_pct || 0, realized_usd: p.realized_pnl_usd || null}));
    if (parser === 'ag') return (data.top_picks || []).map(p => ({symbol: p.symbol, dir: p.signal_type || p.direction || 'BUY', entry: p.entry_price, tp: p.take_profit, sl: p.stop_loss, rr: p.risk_reward || (p.take_profit && p.stop_loss && p.entry_price ? Math.abs((p.entry_price - p.take_profit) / (p.stop_loss - p.entry_price)).toFixed(1) : '?'), conf: p.confidence, strategy: p.strategy || p.signal_type, reason: p.rationale || '', status: p.outcome === 'SL_HIT' || p.outcome === 'TP_HIT' ? 'CLOSED' : (p.status || 'ACTIVE'), outcome: p.outcome || 'PENDING', pnl_pct: p.pnl_pct || 0}));
    if (parser === 'grok') return (data.grok_top_picks || []).map(p => ({symbol: p.symbol, dir: p.signal_type, entry: p.entry_price, tp: p.take_profit, sl: p.stop_loss, rr: p.take_profit && p.stop_loss && p.entry_price ? Math.abs((p.entry_price - p.take_profit) / (p.stop_loss - p.entry_price)).toFixed(1) : '?', conf: p.confidence, strategy: p.strategy, reason: p.rationale || '', status: p.status === 'OPEN' ? 'ACTIVE' : (p.status || 'ACTIVE'), outcome: p.outcome || 'PENDING', pnl_pct: p.pnl_pct || 0}));
    if (parser === 'kimi') return (data?.picks || []).map(p => ({symbol: p.symbol, dir: p.direction || 'BUY', entry: p.entry_price, tp: p.take_profit, sl: p.stop_loss, rr: p.risk_reward, conf: p.confidence, strategy: p.strategy || p.strategy_id, reason: p.rationale || '', status: p.status === 'ACTIVE_ENTRY' ? 'ACTIVE' : (p.outcome === 'SL_HIT' || p.outcome === 'TP_HIT' ? 'CLOSED' : p.status), outcome: p.outcome || 'PENDING', pnl_pct: p.pnl_pct || 0}));
    if (parser === 'mercury') return (data.mercury_top_picks || []).map(p => ({symbol: p.symbol, dir: p.signal_type, entry: p.entry_price, tp: p.take_profit, sl: p.stop_loss, rr: p.take_profit && p.stop_loss && p.entry_price ? Math.abs((p.entry_price - p.take_profit) / (p.stop_loss - p.entry_price)).toFixed(1) : '?', conf: p.confidence, strategy: p.strategy, reason: p.rationale || '', status: p.status === 'OPEN' ? 'ACTIVE' : (p.outcome === 'SL_HIT' || p.outcome === 'TP_HIT' ? 'CLOSED' : p.status), outcome: p.outcome || 'PENDING', pnl_pct: p.pnl_pct || 0}));
    return [];
  }
  Promise.all([
    ...agents.map(a => fetch(a.url + '?t=' + Date.now()).then(r => r.ok ? r.json() : null).catch(() => null)),
    // Failover: try multiple Binance hosts for geo-block resilience
    (async () => {
      for (const h of ['api.binance.com','api1.binance.com','api.binance.us','data-api.binance.vision']) {
        try { const r = await fetch(`https://${h}/api/v3/ticker/price`, {signal: AbortSignal.timeout(8000)}); if (r.ok) return r.json(); } catch(e) {}
      }
      // Bybit fallback
      try { const r = await fetch('https://api.bybit.com/v5/market/tickers?category=spot'); if (r.ok) { const d = await r.json(); return (d.result?.list||[]).map(t => ({symbol:t.symbol,price:t.lastPrice})); } } catch(e) {}
      return [];
    })()
  ]).then(async results => {
    const priceData = results[agents.length] || [];
    const livePrices = {};
    priceData.forEach(t => { livePrices[t.symbol] = parseFloat(t.price); });
    // Fetch stock/equity prices via 7-tier failover for non-crypto symbols
    try {
      const allPicks = agents.map((a, i) => normalizePicks(results[i], a.parser)).flat();
      const stockSymbols = [...new Set(allPicks.map(p => p.symbol).filter(s => s && !s.endsWith('USDT') && !s.endsWith('BUSD') && !s.endsWith('PERP') && !s.includes('BTC') && !s.includes('ETH') && !livePrices[s]))];
      if (stockSymbols.length > 0) {
        // Build fake pick objects so fetchStockPrices can identify them via _KNOWN_STOCKS or direct call
        const fakePicks = stockSymbols.map(s => ({symbol: s, asset_class: 'EQUITY', entry_price: 1}));
        await fetchStockPrices(fakePicks);
        // fetchStockPrices updates p._livePrice; copy resolved prices into livePrices
        fakePicks.forEach(p => { if (p._livePrice) livePrices[p.symbol] = p._livePrice; });
        console.log('[AI-BATTLE] Stock prices loaded for', stockSymbols.length, 'symbols');
      }
    } catch(e) { console.warn('Stock price fetch failed:', e); }
    let html = '';
    const agentStats = agents.map((a, i) => {
      const picks = normalizePicks(results[i], a.parser);
      let totalPnlPct = 0, wins = 0, losses = 0, active = 0, pickCount = 0;
      picks.forEach(p => {
        const live = livePrices[p.symbol];
        const isShort = (p.dir || '').toUpperCase().includes('SHORT');
        if (p.outcome === 'TP_HIT') {
          // Use realized P/L% from data, not live price
          const closedPnl = p.pnl_pct || (p.tp && p.entry ? (isShort ? ((p.entry - p.tp) / p.entry * 100) : ((p.tp - p.entry) / p.entry * 100)) : 0);
          p._livePnl = closedPnl;
          wins++; pickCount++; totalPnlPct += closedPnl;
        } else if (p.outcome === 'SL_HIT') {
          const closedPnl = p.pnl_pct || (p.sl && p.entry ? (isShort ? ((p.entry - p.sl) / p.entry * 100) : ((p.sl - p.entry) / p.entry * 100)) : 0);
          p._livePnl = closedPnl;
          losses++; pickCount++; totalPnlPct += closedPnl;
        } else if (live && p.entry) {
          const pnl = isShort ? ((p.entry - live) / p.entry * 100) : ((live - p.entry) / p.entry * 100);
          p._livePnl = pnl;
          active++; pickCount++; totalPnlPct += pnl;
        }
      });
      const avgPnlPct = pickCount > 0 ? totalPnlPct / pickCount : 0;
      return {agent: a, picks, avgPnlPct, totalPnlPct, wins, losses, active, pickCount};
    });
    // Sort by avg P/L% per pick (not $ amount)
    agentStats.sort((a, b) => b.avgPnlPct - a.avgPnlPct);
    html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-bottom:20px">';
    agentStats.forEach((s, i) => {
      const medal = i === 0 ? '1st' : i === 1 ? '2nd' : i === 2 ? '3rd' : i === 3 ? '4th' : '5th';
      html += '<div style="background:rgba(255,255,255,0.03);border:2px solid ' + s.agent.color + (i === 0 ? '' : '44') + ';border-radius:10px;padding:14px;text-align:center' + (i === 0 ? ';box-shadow:0 0 15px ' + s.agent.color + '33' : '') + '">';
      html += '<div style="font-size:11px;color:' + s.agent.color + ';font-weight:700;text-transform:uppercase;letter-spacing:1px">' + medal + '</div>';
      html += '<div style="font-size:18px;font-weight:700;color:' + s.agent.color + ';margin:4px 0">' + s.agent.name + '</div>';
      html += '<div style="font-size:15px;font-weight:700;color:' + (s.avgPnlPct >= 0 ? 'var(--green)' : 'var(--red)') + ';margin:4px 0">Avg P/L: ' + (s.avgPnlPct >= 0 ? '+' : '') + s.avgPnlPct.toFixed(2) + '%</div>';
      html += '<div style="font-size:11px;color:var(--text-dim);margin-top:4px">' + s.pickCount + ' picks \u2022 W:' + s.wins + ' L:' + s.losses + ' A:' + s.active + '</div>';
      html += '</div>';
    });
    html += '</div>';
    agentStats.forEach(s => {
      const a = s.agent;
      html += '<div style="margin-bottom:16px;border:1px solid ' + a.color + '33;border-radius:8px;overflow:hidden">';
      html += '<div style="background:' + a.color + '15;padding:10px 16px;display:flex;align-items:center;gap:8px;border-bottom:1px solid ' + a.color + '33">';
      html += '<span style="background:' + a.color + ';color:#000;font-weight:700;padding:2px 8px;border-radius:4px;font-size:11px">' + a.icon + '</span>';
      html += '<span style="font-weight:600;color:' + a.color + '">' + a.name + ' Top Picks</span>';
      html += '<span style="font-size:11px;color:var(--text-dim);margin-left:auto">W:' + s.wins + ' L:' + s.losses + ' Active:' + s.active + '</span>';
      html += '</div>';
      html += '<table class="data-table" style="margin:0;table-layout:fixed;width:100%"><colgroup><col style="width:30px"><col style="width:80px"><col style="width:55px"><col style="width:75px"><col style="width:75px"><col style="width:75px"><col style="width:75px"><col style="width:70px"><col style="width:45px"><col style="width:50px"><col style="width:auto"><col style="width:90px"></colgroup><thead><tr><th>#</th><th>Symbol</th><th>Dir</th><th>Entry</th><th>Live</th><th>TP</th><th>SL</th><th>P/L</th><th>R:R</th><th>Conf</th><th>Strategy</th><th>Status</th></tr></thead><tbody>';
      s.picks.forEach((p, i) => {
        const live = livePrices[p.symbol];
        const isShort = (p.dir || '').toUpperCase().includes('SHORT');
        // For closed picks, use the pre-calculated P/L (not live price)
        const pnl = (p.outcome === 'TP_HIT' || p.outcome === 'SL_HIT') ? p._livePnl : (live && p.entry ? (isShort ? ((p.entry - live) / p.entry * 100) : ((live - p.entry) / p.entry * 100)) : null);
        const fmt = v => !v ? '\u2014' : v < 0.01 ? v.toFixed(6) : v < 1 ? v.toFixed(4) : v < 100 ? v.toFixed(2) : v < 10000 ? v.toFixed(1) : v.toLocaleString(undefined, {maximumFractionDigits: 0});
        let statusText = p.outcome === 'TP_HIT' ? 'TP HIT' : p.outcome === 'SL_HIT' ? 'SL HIT' : p.status || 'ACTIVE';
        let statusColor = p.outcome === 'TP_HIT' ? 'var(--green)' : p.outcome === 'SL_HIT' ? 'var(--red)' : pnl > 0 ? 'var(--green)' : pnl < 0 ? 'var(--orange)' : 'var(--text-dim)';
        if (statusText === 'ACTIVE' && pnl !== null) statusText = pnl > 0 ? 'IN PROFIT' : 'DRAWDOWN';
        if (statusText === 'WATCHLIST_NEAR_TRIGGER' || statusText === 'WATCHLIST') { statusText = 'WATCH'; statusColor = 'var(--yellow)'; }
        if (statusText === 'WATCHLIST_WAITING_PULLBACK' || statusText === 'WAITING_PULLBACK') { statusText = 'WAIT'; statusColor = 'var(--yellow)'; }
        const dirColor = isShort ? 'var(--red)' : 'var(--green)';
        const pnlStr = pnl !== null ? (pnl >= 0 ? '+' : '') + pnl.toFixed(2) + '%' : '\u2014';
        const pnlColor = pnl > 0 ? 'var(--green)' : pnl < 0 ? 'var(--red)' : 'var(--text-dim)';
        html += '<tr><td style="color:' + a.color + ';font-weight:700">' + (i + 1) + '</td>';
        html += '<td style="font-weight:600">' + (p.symbol || '').replace('USDT', '') + '</td>';
        html += '<td style="color:' + dirColor + ';font-weight:600">' + (p.dir || '?') + '</td>';
        html += '<td class="num">' + fmt(p.entry) + '</td>';
        const displayPrice = (p.outcome === 'TP_HIT') ? p.tp : (p.outcome === 'SL_HIT') ? p.sl : live;
        html += '<td class="num" style="color:' + pnlColor + ';font-weight:600">' + (displayPrice ? fmt(displayPrice) : '\u2014') + '</td>';
        html += '<td class="num" style="color:var(--green)">' + fmt(p.tp) + '</td>';
        html += '<td class="num" style="color:var(--red)">' + fmt(p.sl) + '</td>';
        html += '<td class="num" style="color:' + pnlColor + ';font-weight:700">' + pnlStr + '</td>';
        html += '<td class="num">' + (p.rr || '?') + '</td>';
        html += '<td class="num" style="color:' + a.color + '">' + (typeof p.conf === 'number' ? (p.conf > 1 ? p.conf : Math.round(p.conf * 100)) + '%' : p.conf || '?') + '</td>';
        html += '<td style="font-size:11px;color:var(--text-dim)">' + (p.strategy || '?') + '</td>';
        html += '<td style="color:' + statusColor + ';font-weight:600;font-size:12px">' + statusText + '</td></tr>';
      });
      html += '</tbody></table></div>';
    });
    html += '<div style="margin-top:12px;font-size:11px;color:var(--text-dim);text-align:center">Prices refresh on page load from Binance API. Outcomes auto-checked every 4h by CI pipeline. <a href="#" onclick="renderAIBattle();return false" style="color:var(--yellow)">Refresh now</a></div>';
    container.innerHTML = html;
  });
}

// ?? Claude Top Picks Tab ??
function renderClaudeTopPicks() {
  const container = document.getElementById('claude-top-picks-content');
  if (!container) return;
  fetch('data/claude_top_picks.json?t=' + Date.now()).then(r => r.ok ? r.json() : null).catch(() => null).then(async data => {
    if (!data || !data.picks || !data.picks.length) { container.innerHTML = '<div class="empty-state">No Claude Top Picks data. Run scanner first.</div>'; return; }
    const picks = data.picks;
    const stats = data.lifetime_stats || {};
    const history = data.historical_rounds || [];
    let livePrices = {};
    try {
      const symbols = picks.map(p => p.symbol);
      // Failover: try multiple Binance hosts
      let priceResp = null;
      for (const h of ['api.binance.com','api1.binance.com','api.binance.us','data-api.binance.vision']) {
        try { priceResp = await fetch(`https://${h}/api/v3/ticker/price`, {signal: AbortSignal.timeout(8000)}); if (priceResp.ok) break; } catch(e) { priceResp = null; }
      }
      if (priceResp && priceResp.ok) { const allPrices = await priceResp.json(); allPrices.forEach(t => { if (symbols.includes(t.symbol)) livePrices[t.symbol] = parseFloat(t.price); }); }
      // Fetch stock prices via 7-tier failover for non-crypto symbols missing from Binance
      const stockSyms = symbols.filter(s => !livePrices[s] && !s.endsWith('USDT') && !s.endsWith('BUSD'));
      if (stockSyms.length > 0) {
        try {
          const fakePicks = stockSyms.map(s => ({symbol: s, asset_class: 'EQUITY', entry_price: 1}));
          await fetchStockPrices(fakePicks);
          fakePicks.forEach(p => { if (p._livePrice) livePrices[p.symbol] = p._livePrice; });
        } catch(e2) { console.warn('Stock prices fetch failed:', e2); }
      }
    } catch(e) {}
    let html = '';
    const wr = stats.win_rate !== null && stats.win_rate !== undefined ? stats.win_rate.toFixed(1) + '%' : 'N/A';
    const cumPnl = stats.cumulative_pnl_pct || 0;
    html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin-bottom:20px">';
    html += '<div class="stat-card" style="padding:10px 14px"><div class="label">Total Picks</div><div class="value" style="font-size:22px">' + (stats.total_picks || picks.length) + '</div></div>';
    html += '<div class="stat-card" style="padding:10px 14px"><div class="label">Win Rate</div><div class="value" style="font-size:22px;color:' + (stats.win_rate >= 50 ? 'var(--green)' : stats.win_rate === null ? 'var(--text-dim)' : 'var(--red)') + '">' + wr + '</div></div>';
    html += '<div class="stat-card" style="padding:10px 14px"><div class="label">Cumulative PnL</div><div class="value" style="font-size:22px;color:' + (cumPnl >= 0 ? 'var(--green)' : 'var(--red)') + '">' + (cumPnl >= 0 ? '+' : '') + cumPnl.toFixed(2) + '%</div></div>';
    html += '<div class="stat-card" style="padding:10px 14px"><div class="label">Rounds</div><div class="value" style="font-size:22px">' + (stats.total_rounds || 1) + '</div></div>';
    html += '</div>';
    html += '<h4 style="color:var(--cyan);margin-bottom:10px;font-size:14px">Current Round \u2014 Active Picks</h4>';
    html += '<div style="overflow-x:auto"><table class="data-table"><thead><tr><th>#</th><th>Symbol</th><th>Dir</th><th>Entry</th><th>Current</th><th>TP</th><th>SL</th><th>Unrealized P/L</th><th>R:R</th><th>Conf</th><th>Status</th></tr></thead><tbody>';
    picks.forEach(p => {
      const livePrice = livePrices[p.symbol] || null;
      const entry = p.entry_price, tp = p.take_profit, sl = p.stop_loss;
      let unrealPnl = 0, unrealPnlStr = '\u2014', statusColor = 'var(--yellow)', statusText = p.outcome || 'PENDING';
      let priceStr = livePrice ? (livePrice < 1 ? livePrice.toFixed(6) : livePrice < 100 ? livePrice.toFixed(4) : livePrice.toFixed(2)) : '\u2014';
      if (livePrice && entry) {
        unrealPnl = ((livePrice - entry) / entry) * 100 * (p.direction === 'LONG' ? 1 : -1);
        // Cap outlier PnL from bad entry prices
        if (Math.abs(unrealPnl) > 500) { unrealPnl = 0; unrealPnlStr = 'ERR'; }
        else unrealPnlStr = (unrealPnl >= 0 ? '+' : '') + unrealPnl.toFixed(2) + '%';
        if (p.outcome === 'TP_HIT') { statusText = 'TP HIT'; statusColor = 'var(--green)'; }
        else if (livePrice >= tp) { statusText = 'TP HIT'; statusColor = 'var(--green)'; }
        else if (livePrice <= sl) { statusText = 'SL HIT'; statusColor = 'var(--red)'; }
        else if (unrealPnl > 0) { statusText = 'IN PROFIT'; statusColor = 'var(--green)'; }
        else if (unrealPnl < 0) { statusText = 'DRAWDOWN'; statusColor = 'var(--orange)'; }
      }
      if (p.outcome === 'TP_HIT') { statusText = 'TP HIT'; statusColor = 'var(--green)'; unrealPnlStr = '+' + (p.pnl_pct || 0).toFixed(2) + '% ($' + (p.realized_pnl_usd || 0).toFixed(2) + ')'; }
      const fmt = v => v < 1 ? v.toFixed(6) : v < 100 ? v.toFixed(4) : v.toFixed(2);
      html += '<tr><td style="color:var(--cyan);font-weight:700">' + p.rank + '</td>';
      html += '<td style="font-weight:700">' + p.symbol.replace('USDT', '') + '</td>';
      html += '<td style="color:var(--green)">' + p.direction + '</td>';
      html += '<td class="num">' + fmt(entry) + '</td>';
      html += '<td class="num" style="color:' + (livePrice && livePrice >= entry ? 'var(--green)' : 'var(--red)') + ';font-weight:600">' + priceStr + '</td>';
      html += '<td class="num" style="color:var(--green)">' + fmt(tp) + '</td>';
      html += '<td class="num" style="color:var(--red)">' + fmt(sl) + '</td>';
      html += '<td class="num" style="color:' + (unrealPnl >= 0 ? 'var(--green)' : 'var(--red)') + ';font-weight:700">' + unrealPnlStr + '</td>';
      html += '<td class="num">' + (p.risk_reward || 1.33).toFixed(2) + '</td>';
      html += '<td class="num" style="color:var(--cyan)">' + Math.round((p.confidence || 0) * 100) + '%</td>';
      html += '<td style="color:' + statusColor + ';font-weight:600">' + statusText + '</td></tr>';
      html += '<tr style="background:rgba(34,211,238,0.03)"><td></td><td colspan="10" style="padding:4px 8px;font-size:11px;color:var(--text-dim);border-bottom:1px solid rgba(255,255,255,0.05)"><span style="color:var(--cyan)">Why:</span> ' + (p.reasoning || p.reason || '') + '</td></tr>';
    });
    html += '</tbody></table></div>';
    html += '<div style="margin-top:20px;padding:12px 16px;background:rgba(34,211,238,0.05);border:1px solid rgba(34,211,238,0.15);border-radius:8px;font-size:12px;color:var(--text-dim)">';
    html += '<strong style="color:var(--cyan)">Methodology:</strong> ' + (data.methodology || 'Multi-factor analysis');
    html += '<br><strong style="color:var(--cyan)">Auto-check:</strong> Prices checked against TP/SL every scan cycle. Picks expire after 24h if neither TP nor SL hit.';
    html += '</div>';
    container.innerHTML = html;
  });
}

// ?? Retry same-origin site JSON before rendering if the embedded payload is stale ??
async function tryFetchFreshData() {
  return await loadExternalDashboardDataIfFresher();
}

// ?? Initial render ??
async function init() {
  let freshLoaded = await loadExternalDashboardDataIfFresher();
  // Safety: ensure D.picks exists even if data payload was malformed/missing
  if (!D.picks) D.picks = { active: [], recent_closed: [], active_raw: [] };

  // Pre-fetch regime_flip_detector report + HMM regime + Fear & Greed data (non-blocking)
  try {
    fetch('https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/alpha_engine/data/regime_report.json?' + Date.now())
      .then(r => r.json()).then(d => { window._regimeFlipData = d; }).catch(() => {});
    fetch('https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/alpha_engine/data/hmm_regime.json')
      .then(r => r.json()).then(d => { window._hmmRegimeData = d; }).catch(() => {});
    fetch('https://api.alternative.me/fng/?limit=1')
      .then(r => r.json()).then(d => { window._fearGreedValue = parseInt(d?.data?.[0]?.value || 50); }).catch(() => {});
    (function loadStrongSignalsChain() {
      function ingestStrong(d) {
        if (!d || !d.picks) return;
        window._strongSignals = Object.create(null);
        d.picks.forEach(function (p) {
          const key = (p.symbol||'') + '|' + String(_resolveStrategyAlias(p.strategy) || p.strategy || '');
          window._strongSignals[key] = {score: p.strong_score || 0, rr: p.risk_reward || 0, pos_pct: p.position_size_pct || 0};
        });
        if (typeof renderPicks === 'function') {
          try { renderPicks(); } catch (e) {}
        }
      }
      var urls = [
        window.location.origin + '/audit/data/strong_signals.json',
        window.location.origin + '/audit_dashboard/data/strong_signals.json',
        'https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/alpha_engine/data/strong_signals.json'
      ];
      var i = 0;
      function next() {
        if (i >= urls.length) return;
        var base = urls[i++];
        var u = base + (base.indexOf('?') >= 0 ? '&' : '?') + '_=' + Date.now();
        fetch(u, {credentials: 'same-origin'})
          .then(function (r) { if (!r.ok) throw new Error('bad'); return r.json(); })
          .then(function (d) { if (d && d.picks) ingestStrong(d); })
          .catch(next);
      }
      next();
    })();
    // Load symbol-level stats from correlation report
    fetch('https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/audit_trail/data/correlation_report.json?' + Date.now())
      .then(r => r.ok ? r.json() : null).then(d => {
        if (d) {
          window._symbolStats = d.symbol_stats || {};
          window._symbolDirStats = d.symbol_direction_stats || {};
          window._provenWinners = d.proven_winners || {};
          window._provenLosers = d.proven_losers || {};
        }
      }).catch(() => {});
    // Investment Hub integrations (Protocol v4.0)
    // 1) Multi-dimensional market context (Fear/Greed, regime, VIX, conviction)
    fetch('https://findtorontoevents.ca/live-monitor/api/multi_dimensional.php?action=market')
      .then(r => r.ok ? r.json() : null).then(d => {
        if (d) { window._multiDimMarket = d; renderMarketIntelCard(); }
      }).catch(() => {});
    // 2) Edge Finder algorithm win rates
    fetch('https://findtorontoevents.ca/live-monitor/api/edge_finder.php?action=edge_stats')
      .then(r => r.ok ? r.json() : null).then(d => {
        if (d) { window._edgeStats = d; }
      }).catch(() => {});
    // 3) Goldmine system health
    fetch('https://findtorontoevents.ca/live-monitor/api/goldmine_tracker.php?action=dashboard')
      .then(r => r.ok ? r.json() : null).then(d => {
        if (d) { window._goldmineHealth = d; }
      }).catch(() => {});
    // 4) KIMI unified picks (GitHub raw)
    fetch('https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/data/goldmine/unified_picks.json?' + Date.now())
      .then(r => r.ok ? r.json() : null).then(d => {
        if (d) { window._kimiPicks = d; }
      }).catch(() => {});
  } catch(e) {}
  // Retry same-origin site JSON if we still only have embedded data and it looks stale.
  if (!freshLoaded && D.generated_at) {
    const embeddedAge = (Date.now() - new Date(D.generated_at).getTime()) / 60000;
    if (embeddedAge > 5) {
      freshLoaded = await tryFetchFreshData();
    }
  } else {
    freshLoaded = freshLoaded || await tryFetchFreshData();
  }

  if (!D.generated_at) {
    document.body.innerHTML = '<div class="empty-state" style="margin-top:100px"><h2>No data loaded</h2><p>Run the generator: <code>python -m audit_trail.dashboard_generator</code></p></div>';
    return;
  }
  // Start from a true cleared state so the default page shows the full visible universe.
  resetPickFilters();
  renderPerfAlerts();
  renderSummary();
  renderConvictionBar();
  renderCryptoPanel();
  renderNonCryptoPanel();
  populateFilters();

  renderAgreementMatrix();
  renderOverview();
  renderMarketIntelCard();
  renderKimiComparison();
  renderResearchReports();
  renderPicks();
  renderVerifiedAlpha();
  // Fetch live prices and update PnL after initial render
  fetchLivePrices();
  await yieldToMain();

  renderPortfolios();
  renderClaudePortfolios();
  renderClaudeTopPicks();
  renderAIBattle();
  await yieldToMain();

  renderDashboards();
  renderSystems();
  renderBtVsFwd();
  renderLeaderboard();
  renderBundles();
  renderPermutations();
  await yieldToMain();

  // Guard: ensure D.picks structure exists before renderPerformance accesses it
  if (!D.picks) D.picks = { recent_closed: [], active: [], active_raw: [], smart_picks: [] };
  renderPerformance();
  renderAuditLog();
  renderMLHealth();

  // Show data age and auto-refresh countdown
  const genAt = new Date(D.generated_at);
  function updateAge() {
    const mins = Math.floor((Date.now() - genAt.getTime()) / 60000);
    const ageText = mins < 1 ? 'just now' : mins < 60 ? mins + 'm ago' : Math.floor(mins/60) + 'h ' + (mins%60) + 'm ago';
    const ageColor = mins > 60 ? 'var(--red)' : mins > 15 ? 'var(--yellow)' : 'var(--green)';
    const staleWarn = mins > 60 ? ' \u2014 DATA STALE! Check workflow status.' : '';
    const sourceMeta = getAuditDataSourceMeta();
    const sourceBadge = ' <span style="color:' + sourceMeta.color + ';font-size:10px;" title="' + String(_auditDataSourceNote || '').replace(/"/g, '&quot;') + '">' + sourceMeta.label + '</span>';
    const freshBadge = freshLoaded ? ' <span style="color:#22c55e;font-size:10px;" title="Fresh data fetched from same-origin site JSON on page load">\u26a1 LIVE</span>' : '';
    el('last-updated').innerHTML = 'Data from ' + ageText + staleWarn + sourceBadge + freshBadge + ' <span style="color:' + ageColor + '">\u25cf</span>';
    // Also update the filter bar data age indicator
    const ageIndicator = document.getElementById('data-age-indicator');
    if (ageIndicator) {
      ageIndicator.innerHTML = `<span style="color:${ageColor}">\u25cf</span> Data: ${ageText} · <span style="color:${sourceMeta.color}">${sourceMeta.label}</span>`;
      ageIndicator.title = `Data generated at ${genAt.toLocaleString('en-US', {timeZone: 'America/New_York'})} EST. Source: ${sourceMeta.label}. ${_auditDataSourceNote} Reload Page = force browser refresh. Full Refresh = trigger GitHub Actions pipeline to re-collect all data (needs ~3-5 min).`;
    }
    if (mins > 15) {
      el('last-updated').title = 'Data may be stale (>' + mins + 'm old). Auto-refreshes every 5 min via meta tag, or click Refresh button.';
    }
  }
  updateAge();
  setInterval(updateAge, 30000);
  showToast('Data loaded', 2000);
}
// Default asset filter: show all (was CRYPTO-only, hid non-crypto picks)
el('f-asset').value = '';

// ?? Symbol Deep-Dive Modal ??
async function openSymModal(symbol) {
  const overlay = document.getElementById('symModalOverlay');
  const title = document.getElementById('symModalTitle');
  const body = document.getElementById('symModalBody');
  overlay.style.display = 'flex';
  title.textContent = symbol;
  body.innerHTML = '<div style="text-align:center;padding:40px;color:var(--text-dim)">Loading stats...</div>';

  const allPicks = [...(D.picks?.active||[]), ...(D.picks?.recent_closed||[])];
  const symPicks = allPicks.filter(p => p.symbol === symbol);
  const activePicks = (D.picks?.active||[]).filter(p => p.symbol === symbol);
  const closedPicks = (D.picks?.recent_closed||[]).filter(p => p.symbol === symbol);

  const closedPnls = closedPicks.map(p => parseFloat(p.pnl_pct)||0);
  const internalWR = closedPnls.length ? (closedPnls.filter(x=>x>0).length/closedPnls.length*100).toFixed(1) : 'N/A';
  const avgPnl = closedPnls.length ? (closedPnls.reduce((a,b)=>a+b,0)/closedPnls.length).toFixed(2) : 'N/A';
  const systems = [...new Set(symPicks.map(p=>p.source_system||'unknown'))];
  const directions = symPicks.map(p=>(p.direction||'').toUpperCase());
  const longCount = directions.filter(d=>d==='LONG'||d==='BUY').length;
  const shortCount = directions.filter(d=>d==='SHORT'||d==='SELL').length;

  const base = symbol.replace(/USDT$|USD$/,'').toLowerCase();
  const cgMap = {btc:'bitcoin',eth:'ethereum',sol:'solana',xrp:'ripple',bnb:'binancecoin',
    doge:'dogecoin',ada:'cardano',avax:'avalanche-2',link:'chainlink',dot:'polkadot',
    ton:'the-open-network',inj:'injective-protocol',kas:'kaspa',hype:'hyperliquid',
    fet:'fetch-ai',render:'render-token',uni:'uniswap',aave:'aave',arb:'arbitrum',
    sui:'sui',apt:'aptos',near:'near',tia:'celestia',tao:'bittensor',stx:'blockstack',
    rune:'thorchain',pendle:'pendle',pepe:'pepe',shib:'shiba-inu',bonk:'bonk',floki:'floki',
    op:'optimism',matic:'matic-network',sei:'sei-network',wif:'dogwifcoin',bera:'berachain',
    hbar:'hedera-hashgraph',mana:'decentraland',trx:'tron',xmr:'monero',ltc:'litecoin',
    atom:'cosmos',fil:'filecoin',algo:'algorand',vet:'vechain',grt:'the-graph',
    mkr:'maker',snx:'synthetix-network-token',comp:'compound-governance-token',
    dydx:'dydx',gmx:'gmx',mnt:'mantle',imx:'immutable-x',flow:'flow',
    sand:'the-sandbox',axs:'axie-infinity',gala:'gala',ape:'apecoin',
    ldo:'lido-dao',crv:'curve-dao-token',sushi:'sushi'};
  const cgId = cgMap[base] || base;

  let cgData = null;
  try {
    const r = await fetch('https://api.coingecko.com/api/v3/coins/' + cgId + '?localization=false&tickers=false&community_data=false&developer_data=false&sparkline=false');
    if (r.ok) cgData = await r.json();
  } catch(e) {}

  let html = '<div class="sym-modal-grid">';

  if (cgData) {
    const md = cgData.market_data || {};
    const price = md.current_price?.usd;
    const vol = md.total_volume?.usd;
    const mcap = md.market_cap?.usd;
    const high24 = md.high_24h?.usd;
    const low24 = md.low_24h?.usd;
    const ath = md.ath?.usd;
    const athDate = md.ath_date?.usd ? new Date(md.ath_date.usd).toLocaleDateString() : '';
    const athDrop = md.ath_change_percentage?.usd;

    html += `<div class="sym-stat"><span class="sym-stat-label">Price</span><span class="sym-stat-value">$${price ? price.toLocaleString(undefined,{maximumFractionDigits:6}) : '?'}</span></div>`;
    html += `<div class="sym-stat"><span class="sym-stat-label">24h Volume</span><span class="sym-stat-value">$${vol ? (vol/1e6).toFixed(1)+'M' : '?'}</span></div>`;
    html += `<div class="sym-stat"><span class="sym-stat-label">Market Cap</span><span class="sym-stat-value">$${mcap ? (mcap/1e9).toFixed(2)+'B' : '?'}</span></div>`;
    html += `<div class="sym-stat"><span class="sym-stat-label">24h Range</span><span class="sym-stat-value">$${low24 != null ? low24.toLocaleString(undefined,{maximumFractionDigits:4}) : '?'} - $${high24 != null ? high24.toLocaleString(undefined,{maximumFractionDigits:4}) : '?'}</span></div>`;
    html += `<div class="sym-stat"><span class="sym-stat-label">ATH</span><span class="sym-stat-value">$${ath != null ? ath.toLocaleString() : '?'} (${athDate})</span></div>`;
    html += `<div class="sym-stat"><span class="sym-stat-label">From ATH</span><span class="sym-stat-value" style="color:var(--red)">${athDrop != null ? athDrop.toFixed(1) : '?'}%</span></div>`;

    const perfs = [
      ['24h', md.price_change_percentage_24h],
      ['7d', md.price_change_percentage_7d],
      ['14d', md.price_change_percentage_14d],
      ['30d', md.price_change_percentage_30d],
      ['1y', md.price_change_percentage_1y],
    ];
    html += `</div><div style="margin-top:16px"><div style="font-weight:600;color:var(--text-bright,#fff);margin-bottom:8px">Performance</div><div class="sym-perf-grid">`;
    for (const [label, val] of perfs) {
      if (val == null) continue;
      const color = val >= 0 ? '#22c55e' : '#ef4444';
      const bgColor = val >= 0 ? '#22c55e22' : '#ef444422';
      html += `<div class="sym-perf-item" style="background:${bgColor};border:1px solid ${color}44"><span style="color:${color};font-weight:700;font-size:14px">${val>=0?'+':''}${val.toFixed(2)}%</span><span style="color:var(--text-dim);font-size:11px">${label}</span></div>`;
    }
    html += '</div>';
  } else {
    html += `<div class="sym-stat" style="grid-column:span 2"><span class="sym-stat-label">External data unavailable for ${symbol}</span></div></div>`;
  }

  // Technical Analysis section (from technical_analyzer.py enrichment)
  const taRef = symPicks.find(p => p.technical_v_4h && p.technical_v_4h !== '?');
  if (taRef) {
    html += '<div style="margin-top:16px;border-top:1px solid #30363d;padding-top:12px">';
    html += '<div style="font-weight:600;color:var(--text-bright,#fff);margin-bottom:8px">Technical Analysis (RSI/MACD/SMA)</div>';
    const aligned = taRef.technical_alignment;
    const alignColor = aligned ? '#22c55e' : '#ef4444';
    const alignLabel = aligned ? 'ALIGNED' : 'MISALIGNED';
    html += `<div style="margin-bottom:8px;padding:6px 10px;border-radius:6px;background:${aligned ? '#22c55e18' : '#ef444418'};border:1px solid ${alignColor}44;display:inline-block">`;
    html += `<span style="color:${alignColor};font-weight:700;font-size:13px">${alignLabel}</span>`;
    html += ` <span style="color:var(--text-dim);font-size:11px">(${taRef.technical_alignment_str||'?'})</span></div>`;
    html += '<div class="sym-modal-grid">';
    const tfData = [
      {label:'1H', verdict: taRef.technical_v_1h||'?'},
      {label:'4H', verdict: taRef.technical_v_4h||'?'},
      {label:'1D', verdict: taRef.technical_v_1d||'?'}
    ];
    for (const tf of tfData) {
      const vColor = tf.verdict.includes('BUY') ? '#22c55e' : tf.verdict.includes('SELL') ? '#ef4444' : '#f59e0b';
      html += `<div class="sym-stat"><span class="sym-stat-label">${tf.label} Verdict</span><span class="sym-stat-value" style="color:${vColor}">${tf.verdict}</span></div>`;
    }
    const rsi4h = taRef.technical_rsi_4h;
    if (rsi4h != null) {
      const rsiColor = rsi4h < 30 ? '#22c55e' : rsi4h > 70 ? '#ef4444' : '#f59e0b';
      const rsiLabel = rsi4h < 30 ? 'Oversold' : rsi4h > 70 ? 'Overbought' : 'Neutral';
      html += `<div class="sym-stat"><span class="sym-stat-label">RSI 4H</span><span class="sym-stat-value" style="color:${rsiColor}">${rsi4h.toFixed(1)} (${rsiLabel})</span></div>`;
    }
    html += '</div></div>';
  }

  html += '<div style="margin-top:16px;border-top:1px solid #30363d;padding-top:12px">';
  html += '<div style="font-weight:600;color:var(--text-bright,#fff);margin-bottom:8px">Our System Data</div>';
  html += '<div class="sym-modal-grid">';
  html += `<div class="sym-stat"><span class="sym-stat-label">Active Picks</span><span class="sym-stat-value">${activePicks.length}</span></div>`;
  html += `<div class="sym-stat"><span class="sym-stat-label">Closed Picks</span><span class="sym-stat-value">${closedPicks.length}</span></div>`;
  html += `<div class="sym-stat"><span class="sym-stat-label">Our Win Rate</span><span class="sym-stat-value" style="color:${parseFloat(internalWR)>=50?'var(--green)':'var(--red)'}">${internalWR}%</span></div>`;
  html += `<div class="sym-stat"><span class="sym-stat-label">Avg PnL</span><span class="sym-stat-value" style="color:${parseFloat(avgPnl)>=0?'var(--green)':'var(--red)'}">${avgPnl}%</span></div>`;
  html += `<div class="sym-stat"><span class="sym-stat-label">Direction Bias</span><span class="sym-stat-value">${longCount}L / ${shortCount}S</span></div>`;
  html += `<div class="sym-stat"><span class="sym-stat-label">Systems</span><span class="sym-stat-value">${systems.length} (${systems.join(', ').substring(0,40)})</span></div>`;
  html += '</div>';

  if (activePicks.length > 0) {
    html += '<div style="margin-top:12px"><div style="font-weight:600;color:var(--text-bright,#fff);font-size:12px;margin-bottom:4px">Active Positions</div>';
    html += '<table style="width:100%;font-size:11px;border-collapse:collapse"><tr style="color:var(--text-dim)"><th style="text-align:left;padding:2px 4px">Dir</th><th>Entry</th><th>TP</th><th>SL</th><th>Score</th><th>Strategy</th></tr>';
    for (const p of activePicks.slice(0,10)) {
      const dir = (p.direction||'?').toUpperCase();
      const dirColor = dir==='LONG'||dir==='BUY' ? 'var(--green)' : 'var(--red)';
      html += `<tr style="border-top:1px solid #21262d"><td style="color:${dirColor};font-weight:600;padding:2px 4px">${dir}</td><td class="num">${Number(p.entry_price||0).toPrecision(6)}</td><td class="num" style="color:var(--green)">${p.take_profit ? Number(p.take_profit).toPrecision(6) : '\u2014'}</td><td class="num" style="color:var(--red)">${p.stop_loss ? Number(p.stop_loss).toPrecision(6) : '\u2014'}</td><td class="num">${p.score||'?'}</td><td style="color:var(--text-dim)">${(p.strategy||'').substring(0,25)}</td></tr>`;
    }
    html += '</table></div>';
  }

  html += `<div style="margin-top:12px;text-align:center"><a href="https://www.tradingview.com/chart/?symbol=BINANCE:${symbol}" target="_blank" style="color:var(--cyan);text-decoration:none;font-size:12px">Open on TradingView &#x2197;</a>&nbsp;&nbsp;<a href="https://www.coingecko.com/en/coins/${cgId}" target="_blank" style="color:var(--cyan);text-decoration:none;font-size:12px">CoinGecko &#x2197;</a></div>`;

  html += '</div>';
  body.innerHTML = html;
}

async function fetchBinanceKlinesWithFailover(symbol, interval, limit) {
  // data-api.binance.vision is CORS-friendly (no Access-Control-Allow-Origin issues)
  const hosts = ['data-api.binance.vision', 'api.binance.com', 'api1.binance.com', 'api2.binance.com'];
  for (const host of hosts) {
    try {
      const resp = await fetch(`https://${host}/api/v3/klines?symbol=${symbol}&interval=${interval}&limit=${limit}`, {signal: AbortSignal.timeout(8000)});
      if (!resp.ok) continue;
      const data = await resp.json();
      if (Array.isArray(data) && data.length) return data;
    } catch (e) {}
  }
  // CORS proxy fallback — allorigins wraps the request to bypass browser CORS blocks
  try {
    const proxyUrl = 'https://api.allorigins.win/raw?url=' + encodeURIComponent(`https://data-api.binance.vision/api/v3/klines?symbol=${symbol}&interval=${interval}&limit=${limit}`);
    const resp = await fetch(proxyUrl, {signal: AbortSignal.timeout(10000)});
    if (resp.ok) {
      const data = await resp.json();
      if (Array.isArray(data) && data.length) return data;
    }
  } catch (e) {}
  // CryptoCompare OHLCV fallback — different provider, different CORS policy
  try {
    const base = symbol.replace(/USDT$|USD$/, '');
    const ccInterval = interval === '1h' ? 'histohour' : interval === '1d' ? 'histoday' : 'histominute';
    const resp = await fetch(`https://min-api.cryptocompare.com/data/v2/${ccInterval}?fsym=${base}&tsym=USD&limit=${limit}`, {signal: AbortSignal.timeout(8000)});
    if (resp.ok) {
      const json = await resp.json();
      const entries = json?.Data?.Data || [];
      if (entries.length) {
        // Convert CryptoCompare format to Binance kline format [openTime, O, H, L, C, V, ...]
        return entries.map(e => [e.time * 1000, String(e.open), String(e.high), String(e.low), String(e.close), String(e.volumeto), 0, 0, 0, 0, 0, 0]);
      }
    }
  } catch (e) {}
  return []; // Fail silently - RSI/sparklines are optional enrichment
}

function closeSymModal() {
  document.getElementById('symModalOverlay').style.display = 'none';
}
document.addEventListener('keydown', function(e) { if (e.key === 'Escape') closeSymModal(); });

setTimeout(function() { init(); }, 0);



(function(){
  const tip = document.getElementById('sys-float-tip');
  document.addEventListener('mouseover', function(e) {
    const icon = e.target.closest('.sys-desc-tip');
    if (!icon) return;
    const popup = icon.querySelector('.sys-desc-popup');
    if (!popup) return;
    tip.innerHTML = popup.innerHTML;
    tip.style.display = 'block';
    const r = icon.getBoundingClientRect();
    let top = r.bottom + 6;
    let left = r.left;
    // Keep within viewport
    if (left + 360 > window.innerWidth) left = window.innerWidth - 370;
    if (left < 8) left = 8;
    if (top + 200 > window.innerHeight) top = r.top - 210;
    tip.style.top = top + 'px';
    tip.style.left = left + 'px';
  });
  document.addEventListener('mouseout', function(e) {
    const icon = e.target.closest('.sys-desc-tip');
    if (icon) tip.style.display = 'none';
  });
})();



(function(){
  const ST_KEY = 'antigravity_score_snapshots';
  const MAX_SNAPSHOTS = 500; // ~5 days at 15-min intervals
  const TOP_N = 10; // track top 10 scored picks per snapshot

  function getSnapshots() {
    try { return JSON.parse(localStorage.getItem(ST_KEY) || '[]'); } catch { return []; }
  }
  function saveSnapshots(snaps) {
    while (snaps.length > MAX_SNAPSHOTS) snaps.shift();
    localStorage.setItem(ST_KEY, JSON.stringify(snaps));
  }

  // Take snapshot of current top picks (called once on page load after scoring)
  function takeSnapshot() {
    const active = (D.picks?.active || []).slice();
    if (!active.length) return;
    const now = new Date();
    const nowISO = now.toISOString();
    // Don't snapshot more than once per 10 minutes
    const snaps = getSnapshots();
    if (snaps.length > 0) {
      const last = new Date(snaps[snaps.length - 1].ts);
      if ((now - last) < 10 * 60 * 1000) return;
    }
    // Score all active picks
    active.forEach(p => {
      const _now = Date.now();
      if (p.timestamp) {
        const t = new Date(p.timestamp).getTime();
        if (!isNaN(t)) p.age_hours = Math.max(0, (_now - t) / 3600000);
      }
      const result = Number.isFinite(Number(p.score)) ? { score: Number(p.score), breakdown: p._scoreBreakdown || {} } : computeScore(p);
      p._score = result.score;
    });
    // Take top N by score
    active.sort((a, b) => (b._score || 0) - (a._score || 0));
    const topPicks = active.slice(0, TOP_N).map(p => ({
      sym: p.symbol,
      dir: p.direction,
      score: p._score || 0,
      entry: parseFloat(p.entry_price) || 0,
      tp: parseFloat(p.take_profit) || 0,
      sl: parseFloat(p.stop_loss) || 0,
      pnl: p.pnl_pct ?? 0,
      conf: p.confidence ?? 0,
      strat: p.strategy || '?',
      sys: p.source_system || '?',
      tier: p.trust_tier || '?'
    }));
    snaps.push({ ts: nowISO, picks: topPicks });
    saveSnapshots(snaps);
  }

  // Calculate what-if: if you entered each snapshot's top picks at their entry price,
  // what's the current PnL based on the latest snapshot's data?
  function calcWhatIf(snaps) {
    if (snaps.length < 2) return { totalPnl: 0, wins: 0, losses: 0, trades: 0, bestPick: null, worstPick: null };
    const latest = snaps[snaps.length - 1];
    const latestPrices = {};
    (latest.picks||[]).forEach(p => { latestPrices[p.sym] = p; });
    let totalPnl = 0, wins = 0, losses = 0, trades = 0;
    let bestPick = null, worstPick = null;
    // For each historical snapshot (except the latest), check how top picks evolved
    snaps.forEach((snap, idx) => {
      if (idx === snaps.length - 1) return;
      (snap.picks||[]).forEach(pick => {
        // Look for this symbol in later snapshots to see PnL evolution
        const laterSnap = snaps[Math.min(idx + 4, snaps.length - 1)]; // check ~1h later (4 x 15min)
        const laterPick = (laterSnap.picks||[]).find(p => p.sym === pick.sym);
        if (laterPick && pick.entry > 0) {
          const pnlDelta = laterPick.pnl - pick.pnl; // PnL change from snapshot to +1h
          totalPnl += pnlDelta;
          trades++;
          if (pnlDelta > 0) wins++;
          else if (pnlDelta < 0) losses++;
          if (!bestPick || pnlDelta > bestPick.pnl) bestPick = { sym: pick.sym, pnl: pnlDelta, ts: snap.ts };
          if (!worstPick || pnlDelta < worstPick.pnl) worstPick = { sym: pick.sym, pnl: pnlDelta, ts: snap.ts };
        }
      });
    });
    const wr = trades > 0 ? (wins / trades * 100).toFixed(1) : '0.0';
    return { totalPnl: totalPnl.toFixed(3), wins, losses, trades, wr, bestPick, worstPick };
  }

  function renderScoreTracker() {
    const snaps = getSnapshots();
    el('st-count').textContent = snaps.length + ' snapshots stored (' + (snaps.length > 0 ? new Date(snaps[0].ts).toLocaleDateString() + ' - ' + new Date(snaps[snaps.length-1].ts).toLocaleDateString() : 'none') + ')';

    // Summary cards
    const wif = calcWhatIf(snaps);
    const pnlColor = parseFloat(wif.totalPnl) >= 0 ? 'var(--green)' : 'var(--red)';
    el('st-summary').innerHTML = `
      <div style="background:var(--bg);border:1px solid var(--border);border-radius:8px;padding:14px;text-align:center">
        <div style="font-size:11px;color:var(--text-dim);text-transform:uppercase">Cumulative PnL</div>
        <div style="font-size:24px;font-weight:700;color:${pnlColor};margin-top:4px">${wif.totalPnl}%</div>
      </div>
      <div style="background:var(--bg);border:1px solid var(--border);border-radius:8px;padding:14px;text-align:center">
        <div style="font-size:11px;color:var(--text-dim);text-transform:uppercase">Win Rate</div>
        <div style="font-size:24px;font-weight:700;color:var(--cyan);margin-top:4px">${wif.wr || '0.0'}%</div>
        <div style="font-size:11px;color:var(--text-dim)">${wif.wins}W / ${wif.losses}L / ${wif.trades} total</div>
      </div>
      <div style="background:var(--bg);border:1px solid var(--border);border-radius:8px;padding:14px;text-align:center">
        <div style="font-size:11px;color:var(--text-dim);text-transform:uppercase">Best Pick</div>
        <div style="font-size:16px;font-weight:700;color:var(--green);margin-top:4px">${wif.bestPick ? wif.bestPick.sym + ' +' + wif.bestPick.pnl.toFixed(2) + '%' : 'N/A'}</div>
      </div>
      <div style="background:var(--bg);border:1px solid var(--border);border-radius:8px;padding:14px;text-align:center">
        <div style="font-size:11px;color:var(--text-dim);text-transform:uppercase">Worst Pick</div>
        <div style="font-size:16px;font-weight:700;color:var(--red);margin-top:4px">${wif.worstPick ? wif.worstPick.sym + ' ' + wif.worstPick.pnl.toFixed(2) + '%' : 'N/A'}</div>
      </div>
    `;

    // Equity curve (text-based mini chart using Unicode blocks)
    if (snaps.length >= 2) {
      let cumPnl = 0;
      const curve = [];
      snaps.forEach((snap, idx) => {
        if (idx === 0) { curve.push(0); return; }
        const prev = snaps[idx - 1];
        let delta = 0;
        (snap.picks||[]).forEach(p => {
          const prevPick = (prev.picks||[]).find(pp => pp.sym === p.sym);
          if (prevPick) delta += (p.pnl - prevPick.pnl);
        });
        cumPnl += delta;
        curve.push(cumPnl);
      });
      const maxV = Math.max(...curve.map(Math.abs), 0.01);
      const barWidth = Math.max(2, Math.floor(600 / curve.length));
      const chartH = 120;
      const mid = chartH / 2;
      let svg = `<svg width="100%" height="${chartH}" viewBox="0 0 ${curve.length * barWidth} ${chartH}" preserveAspectRatio="none">`;
      svg += `<line x1="0" y1="${mid}" x2="${curve.length * barWidth}" y2="${mid}" stroke="#444" stroke-width="1"/>`;
      curve.forEach((v, i) => {
        const h = Math.abs(v) / maxV * (chartH / 2 - 4);
        const y = v >= 0 ? mid - h : mid;
        const color = v >= 0 ? '#4caf50' : '#f44336';
        svg += `<rect x="${i * barWidth}" y="${y}" width="${Math.max(1, barWidth - 1)}" height="${Math.max(1, h)}" fill="${color}" opacity="0.8"/>`;
      });
      svg += '</svg>';
      el('st-equity-chart').innerHTML = `<div style="font-size:12px;color:var(--text-dim);margin-bottom:8px">Cumulative PnL curve (each bar = one snapshot interval)</div>${svg}`;
    } else {
      el('st-equity-chart').innerHTML = '<div style="text-align:center;color:var(--text-dim);padding:40px">Need at least 2 snapshots to show equity curve. Check back in ~30 min.</div>';
    }

    // Timeline of snapshots
    const reversed = [...snaps].reverse();
    let html = '<div style="display:flex;flex-direction:column;gap:12px">';
    reversed.slice(0, 50).forEach(snap => {
      const dt = new Date(snap.ts);
      const timeStr = dt.toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: true });
      const avgScore = (snap.picks||[]).length ? ((snap.picks||[]).reduce((s, p) => s + p.score, 0) / (snap.picks||[]).length).toFixed(0) : 0;
      const avgPnl = (snap.picks||[]).length ? ((snap.picks||[]).reduce((s, p) => s + p.pnl, 0) / (snap.picks||[]).length).toFixed(2) : '0.00';
      const pnlC = parseFloat(avgPnl) >= 0 ? 'var(--green)' : 'var(--red)';
      html += `<div style="background:var(--bg);border:1px solid var(--border);border-radius:8px;padding:12px">`;
      html += `<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">`;
      html += `<span style="font-weight:600;font-size:13px;color:var(--text)">${timeStr}</span>`;
      html += `<span style="font-size:12px">Avg Score: <span style="color:var(--yellow);font-weight:600">${avgScore}</span> | Avg PnL: <span style="color:${pnlC};font-weight:600">${avgPnl}%</span></span>`;
      html += '</div>';
      html += '<div style="display:flex;flex-wrap:wrap;gap:6px">';
      (snap.picks||[]).forEach(p => {
        const pc = p.pnl >= 0 ? 'var(--green)' : 'var(--red)';
        const dirBg = (p.dir || '').toUpperCase().includes('SHORT') ? '#7c3aed33' : '#22c55e22';
        html += `<div style="background:${dirBg};border:1px solid var(--border);border-radius:6px;padding:4px 8px;font-size:11px;display:inline-flex;align-items:center;gap:4px" title="Strategy: ${p.strat}\nSystem: ${p.sys}\nTier: ${p.tier}\nEntry: ${p.entry}\nTP: ${p.tp} | SL: ${p.sl}">`;
        html += `<span style="font-weight:600">${p.sym}</span>`;
        html += `<span style="color:var(--text-dim)">${(p.dir || '?').substring(0, 1)}</span>`;
        html += `<span style="background:var(--bg);border-radius:3px;padding:0 4px;color:var(--yellow);font-weight:600">${p.score}</span>`;
        html += `<span style="color:${pc};font-weight:600">${p.pnl >= 0 ? '+' : ''}${p.pnl.toFixed(2)}%</span>`;
        html += '</div>';
      });
      html += '</div></div>';
    });
    if (reversed.length > 50) html += `<div style="text-align:center;color:var(--text-dim);font-size:12px">... and ${reversed.length - 50} more snapshots</div>`;
    html += '</div>';
    const _stEl = el('st-timeline');
    if (_stEl) _stEl.innerHTML = html;
  }

  // Wire up buttons (null-safe — elements may not exist in template mode)
  if (el('st-clear')) el('st-clear').addEventListener('click', () => {
    if (confirm('Clear all score tracking history? This cannot be undone.')) {
      localStorage.removeItem(ST_KEY);
      renderScoreTracker();
    }
  });
  if (el('st-export')) el('st-export').addEventListener('click', () => {
    const snaps = getSnapshots();
    let csv = 'snapshot_time,rank,symbol,direction,score,entry,tp,sl,pnl_pct,confidence,strategy,system,trust_tier\n';
    snaps.forEach(snap => {
      (snap.picks||[]).forEach((p, i) => {
        csv += `${snap.ts},${i+1},${p.sym},${p.dir},${p.score},${p.entry},${p.tp},${p.sl},${p.pnl},${p.conf},${p.strat},${p.sys},${p.tier}\n`;
      });
    });
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = 'score_tracker_' + new Date().toISOString().slice(0,10) + '.csv';
    a.click(); URL.revokeObjectURL(url);
  });

  // Auto-snapshot after a short delay (let init() score everything first)
  setTimeout(() => {
    takeSnapshot();
    renderScoreTracker();
  }, 3000);

  // Re-render when switching to the tab
  document.querySelectorAll('[data-tab="scoretracker"]').forEach(btn => {
    btn.addEventListener('click', renderScoreTracker);
  });
})();



(function() {
  // ?? Store rendered picks for lookup ??
  window._renderedPicks = window._renderedPicks || [];

  const modal = document.getElementById('ai-analysis-modal');
  const content = document.getElementById('ai-analysis-content');

  // Close on backdrop click or Escape
  modal.addEventListener('click', e => { if (e.target === modal) modal.style.display = 'none'; });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') modal.style.display = 'none'; });

  // Delegate click on brain icons
  document.addEventListener('click', e => {
    const btn = e.target.closest('.ai-analyze-btn');
    if (!btn) return;
    e.stopPropagation();
    const pickId = btn.dataset.pickId;
    const pick = window._renderedPicks.find(p => (p.id || p.symbol + '_' + p.source_system) === pickId);
    if (!pick) return;
    content.innerHTML = generateAnalysis(pick);
    modal.style.display = 'block';
  });

  // ?? Helper functions ??
  function fmt(v, d=2) { return v != null ? Number(v).toFixed(d) : '-'; }
  function fmtPct(v) { return v != null ? (v >= 0 ? '+' : '') + Number(v).toFixed(2) + '%' : '-'; }
  function pctColor(v) { return v > 0 ? '#22c55e' : v < 0 ? '#ef4444' : '#9ca3af'; }
  function tierColor(t) { return t === 'PROVEN' ? '#22c55e' : t === 'PROBATION' ? '#ef4444' : t === 'DEMOTED' ? '#f97316' : '#eab308'; }
  function tierBg(t) { return tierColor(t) + '22'; }

  function bar(pct, color) {
    const w = Math.min(100, Math.max(0, pct));
    return `<div style="flex:1;height:8px;background:#1e293b;border-radius:4px;overflow:hidden"><div style="width:${w}%;height:100%;background:${color || '#3b82f6'};border-radius:4px"></div></div>`;
  }

  function riskMeter(score) {
    const labels = ['Very Low', 'Low', 'Moderate', 'High', 'Very High'];
    const colors = ['#22c55e', '#84cc16', '#eab308', '#f97316', '#ef4444'];
    const idx = Math.min(4, Math.floor(score / 20));
    return `<span style="color:${colors[idx]};font-weight:600">${labels[idx]}</span>`;
  }

  // ?? Find all picks for same symbol across all systems ??
  function findRelatedPicks(pick) {
    const sym = (pick.symbol || '').toUpperCase().replace(/-/g, '').replace(/USDT$|USD$/i, '');
    return (window._renderedPicks || []).filter(p => {
      const ps = (p.symbol || '').toUpperCase().replace(/-/g, '').replace(/USDT$|USD$/i, '');
      return ps === sym && p !== pick;
    });
  }

  // ?? Get system stats from dashboard data ??
  function getSysStats(sysName) {
    if (!D.systems) return null;
    return D.systems.find(s => (s.name || '').toLowerCase().includes(sysName.toLowerCase()));
  }

  // ?? Kelly Criterion ??
  function kellyFraction(winRate, avgWin, avgLoss) {
    if (!avgLoss || avgLoss === 0) return 0;
    const rr = Math.abs(avgWin / avgLoss);
    const f = (winRate * rr - (1 - winRate)) / rr;
    return Math.max(0, Math.min(0.25, f)); // cap at 25%
  }

  // ?? Expected Value per trade ??
  function expectedValue(winRate, avgWin, avgLoss) {
    return (winRate * avgWin) - ((1 - winRate) * Math.abs(avgLoss));
  }

  // ?? Data integrity assessment ??
  function getIntegrity(sys, sysName) {
    const issues = [];
    let level = 'VERIFIED';
    if (!sys || (sys.closed_picks || 0) < 5) { level = 'UNVERIFIED'; issues.push('Fewer than 5 closed trades'); }
    else if ((sys.closed_picks || 0) < 30) { level = 'LIMITED'; issues.push(`Only ${sys.closed_picks} trades - needs 30+ for confidence`); }

    const nm = sysName.toLowerCase();
    if (nm.includes('alpha_engine') && !nm.includes('fast')) issues.push('Simulated fills at exact TP/SL (slippage added Mar 14)');
    if (nm.includes('luxalgo')) { level = 'UNVERIFIED'; issues.push('All trades from single session (Mar 13)'); }
    if (nm.includes('crypto_ml_edge')) { level = 'UNVERIFIED'; issues.push('Zero closed picks - no verifiable history'); }
    if (nm.includes('battleground') && !nm.includes('revival')) issues.push('248 overlapping concurrent positions in history');
    if (nm.includes('mercury2') && !nm.includes('fast')) issues.push('PnL computed retroactively (was NULL until Mar 14)');

    if (sys && sys.closed_picks >= 50 && (sys.win_rate || 0) > 0) level = 'VERIFIED';
    return { level, issues };
  }

  // ?? Main analysis generator ??
  function generateAnalysis(p) {
    const b = p._scoreBreakdown || {};
    const score = p.score || 0;
    // v99: ADJUSTED GRADE THRESHOLDS - 98% F grades was meaningless
    const grade = score >= 70 ? 'A' : score >= 55 ? 'B' : score >= 40 ? 'C' : score >= 25 ? 'D' : 'F';
    const dir = (p.direction || '').toUpperCase();
    const entry = parseFloat(p.entry_price) || 0;
    const tp = parseFloat(p.take_profit) || 0;
    const sl = parseFloat(p.stop_loss) || 0;
    const conf = (p.confidence || 0);
    const age = p.age_hours || 0;
    const pnl = p.pnl_pct || 0;
    const sys = getSysStats(p.source_system || '');
    const related = findRelatedPicks(p);
    const integrity = getIntegrity(sys, p.source_system || '');
    const tier = p.trust_tier || 'SANDBOX';

    // Risk/reward
    let rrRatio = 0, upsidePct = 0, downsidePct = 0;
    if (entry && tp && sl) {
      upsidePct = Math.abs((tp - entry) / entry * 100);
      downsidePct = Math.abs((entry - sl) / entry * 100);
      rrRatio = downsidePct > 0 ? upsidePct / downsidePct : 0;
    }

    // Kelly & EV
    const wr = sys ? (sys.win_rate || 0) / 100 : 0.5;
    const avgWin = sys ? Math.abs(sys.avg_win || upsidePct || 3) : upsidePct || 3;
    const avgLoss = sys ? Math.abs(sys.avg_loss || downsidePct || 2) : downsidePct || 2;
    const kelly = kellyFraction(wr, avgWin, avgLoss);
    const ev = expectedValue(wr, avgWin, avgLoss);

    // Risk score (0-100, higher = riskier)
    let riskScore = 50;
    if (tier === 'PROBATION') riskScore += 20;
    if (tier === 'SANDBOX') riskScore += 10;
    if (integrity.level === 'UNVERIFIED') riskScore += 15;
    if (rrRatio < 1.5) riskScore += 10;
    if (age > 24) riskScore += 10;
    if (pnl < -2) riskScore += 15;
    if (conf < 0.5) riskScore += 10;
    if (dir === 'LONG' && typeof _marketRegime !== 'undefined' && _marketRegime === 'BEARISH') riskScore += 15;
    if (tier === 'PROVEN') riskScore -= 15;
    if (rrRatio > 2) riskScore -= 10;
    if (b.consensus >= 80) riskScore -= 10;
    riskScore = Math.max(0, Math.min(100, riskScore));

    // Consensus breakdown
    const provenAgree = related.filter(r => r.trust_tier === 'PROVEN' && (r.direction || '').toUpperCase() === dir);
    const sandboxAgree = related.filter(r => r.trust_tier !== 'PROVEN' && r.trust_tier !== 'PROBATION' && (r.direction || '').toUpperCase() === dir);
    const opposing = related.filter(r => (r.direction || '').toUpperCase() !== dir);

    // ?? Build executive summary ??
    let summary = '';
    const sysName = (p.source_system || 'unknown').replace(/_/g, ' ');
    const stratName = (p.strategy || 'unknown').replace(/_/g, ' ');

    if (score >= 70) summary = `<strong>${p.symbol} ${dir}</strong> is a <span style="color:#22c55e">high-conviction</span> signal scoring ${score}/100 (Grade ${grade}).`;
    else if (score >= 55) summary = `<strong>${p.symbol} ${dir}</strong> is a <span style="color:#eab308">moderate-conviction</span> signal scoring ${score}/100 (Grade ${grade}).`;
    else summary = `<strong>${p.symbol} ${dir}</strong> is a <span style="color:#ef4444">low-conviction</span> signal scoring ${score}/100 (Grade ${grade}).`;

    summary += ` Generated by <strong>${sysName}</strong>`;
    if (sys && sys.closed_picks >= 10) summary += ` (${sys.closed_picks} trades, ${fmt(sys.win_rate,1)}% WR)`;
    summary += ` using the <em>${stratName}</em> strategy.`;

    if (provenAgree.length > 0) summary += ` <span style="color:#22c55e">${provenAgree.length} proven system${provenAgree.length>1?'s':''}</span> also ${dir === 'LONG' ? 'long' : 'short'} this asset.`;
    if (opposing.length > 0) summary += ` <span style="color:#ef4444">Warning: ${opposing.length} system${opposing.length>1?'s':''} have opposing signals.</span>`;

    // ?? Score Explanation for profitable but low-scoring picks ??
    let scoreExplainHtml = '';
    const isProfitableButLow = pnl >= 2 && score < 55;
    if (isProfitableButLow) {
      const reasons = [];
      const crushers = []; // what's killing the score

      // Allocation tier penalty
      const at = p._allocTier;
      if (at && at.score_multiplier < 0.50) {
        const pctPenalty = Math.round((1 - at.score_multiplier) * 100);
        crushers.push({label: `${at.label} Tier`, penalty: `${pctPenalty}%`, detail: `Strategy forward-test WR is below threshold. ${at.promotion_path || ''}`});
      }

      // Trust tier penalty
      const trustW = p.trust_weight || 0.25;
      if (trustW < 0.50) {
        const pctPenalty = Math.round((1 - trustW) * 100);
        crushers.push({label: `${tier} Trust`, penalty: `${pctPenalty}%`, detail: `System has insufficient proven track record. Need 50+ trades with WR > 50% for higher trust.`});
      }

      // Signal insight penalty
      const si = p._signalInsight;
      if (si && (si.tier === 'DANGER' || si.tier === 'WARNING')) {
        crushers.push({label: `${si.label}`, penalty: si.tier === 'DANGER' ? '65%' : '35%', detail: si.detail || 'Historical performance below threshold.'});
      }

      // Time decay
      if (age > 48) {
        crushers.push({label: 'Time Decay', penalty: age > 72 ? '50%' : age > 48 ? '25-40%' : '10%', detail: `Pick is ${Math.round(age)}h old. Even profitable picks lose score over time as the entry opportunity passes.`});
      }

      // PnL floor active?
      const isPnlFloored = (pnl >= 3 && score <= 25) || (pnl >= 5 && score <= 35) || (pnl >= 10 && score <= 50);
      if (isPnlFloored) {
        reasons.push(`Score is at the PnL safety floor (${pnl >= 10 ? '50' : pnl >= 5 ? '35' : '25'}) - without this floor, the computed score would be near 0.`);
      }

      // Check if other systems scanned this symbol
      const otherSystems = related.filter(r => r.source_system !== p.source_system);
      const agreedSystems = otherSystems.filter(r => (r.direction||'').toUpperCase() === dir);
      const missedBy = [];
      const expectedSystems = ['super_signals', 'aggregated_picks', 'battleground', 'incubator_gainer', 'alpha_engine'];
      for (const es of expectedSystems) {
        const found = otherSystems.find(r => (r.source_system||'').includes(es));
        if (!found) missedBy.push(es.replace(/_/g,' '));
      }

      if (agreedSystems.length > 0) {
        reasons.push(`${agreedSystems.length} other system${agreedSystems.length>1?'s':''} agree (${agreedSystems.map(r=>(r.source_system||'').replace(/_/g,' ')).join(', ')}). A multi-system consensus pick would score significantly higher.`);
      }
      if (missedBy.length > 0) {
        reasons.push(`Not picked up by: ${missedBy.join(', ')}. If these systems also flagged this asset, consensus scoring would boost the score significantly.`);
      }

      // Build the explanation HTML
      scoreExplainHtml = `<div style="padding:16px 20px;border-bottom:1px solid #1e293b;background:linear-gradient(135deg,#1a1005,#0f172a)">
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">
          <span style="font-size:16px">&#x26A0;&#xFE0F;</span>
          <div style="font-size:12px;color:#fbbf24;text-transform:uppercase;letter-spacing:1px;font-weight:700">Why Low Score Despite +${fmt(pnl,1)}% Profit?</div>
        </div>
        <div style="color:#fde68a;font-size:12px;margin-bottom:12px">This pick is currently profitable but scores low because the scoring system evaluates <em>predictive reliability</em>, not just current P&L. The market is validating this trade, but the system behind it has a poor historical track record.</div>`;

      if (crushers.length > 0) {
        scoreExplainHtml += `<div style="font-size:11px;color:#9ca3af;margin-bottom:6px;font-weight:600">Score Crushers:</div>`;
        for (const c of crushers) {
          scoreExplainHtml += `<div style="display:flex;align-items:center;gap:8px;margin-bottom:4px;font-size:11px">
            <span style="background:#ef444433;color:#fca5a5;border-radius:4px;padding:1px 6px;font-weight:700;min-width:45px;text-align:center">-${c.penalty}</span>
            <span style="color:#f8fafc;font-weight:600">${c.label}</span>
            <span style="color:#6b7280">- ${c.detail}</span>
          </div>`;
        }
      }

      if (reasons.length > 0) {
        scoreExplainHtml += `<div style="font-size:11px;color:#9ca3af;margin:8px 0 4px;font-weight:600">Context:</div>`;
        for (const r of reasons) {
          scoreExplainHtml += `<div style="font-size:11px;color:#94a3b8;margin-bottom:3px;padding-left:12px;border-left:2px solid #334155">${r}</div>`;
        }
      }

      scoreExplainHtml += `<div style="margin-top:10px;padding:8px 12px;background:#22c55e15;border:1px solid #22c55e33;border-radius:6px;font-size:11px;color:#86efac">
        <strong>Bottom line:</strong> The market says this trade is right (+${fmt(pnl,1)}%), but the system that generated it hasn't proven itself over enough trades. Consider this a <em>lucky hit until the system proves consistent</em>. If you trust the current price action, the trade is valid - but size accordingly.
      </div></div>`;
    }

    // ?? Build HTML ??
    let html = '';

    // Header
    html += `<div style="padding:16px 20px;border-bottom:1px solid #334155;display:flex;justify-content:space-between;align-items:center">
      <div style="display:flex;align-items:center;gap:12px">
        <span style="font-size:24px">??</span>
        <div>
          <div style="font-size:18px;font-weight:700;color:#f8fafc">${p.symbol} <span style="background:${dir==='LONG'?'#22c55e33':'#ef444433'};color:${dir==='LONG'?'#22c55e':'#ef4444'};padding:2px 8px;border-radius:4px;font-size:13px">${dir}</span></div>
          <div style="font-size:11px;color:#64748b">AI Pick Analysis - ${new Date().toLocaleString('en-US', {timeZone:'America/New_York'})} EST</div>
        </div>
      </div>
      <div style="text-align:right">
        <div style="font-size:28px;font-weight:700;color:${score>=70?'#22c55e':score>=45?'#eab308':'#ef4444'}">${score}<span style="font-size:14px;opacity:0.7">/${100}</span></div>
        <div style="font-size:11px;color:#64748b">Grade ${grade} - ${tier}</div>
      </div>
    </div>`;

    // Executive Summary
    html += `<div style="padding:16px 20px;border-bottom:1px solid #1e293b;background:#0f172acc">
      <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px">Executive Summary</div>
      <div style="color:#cbd5e1">${summary}</div>
    </div>`;

    // Score Explanation (for profitable but low-scoring picks)
    if (scoreExplainHtml) html += scoreExplainHtml;

    // Risk/Reward Section
    html += `<div style="padding:16px 20px;border-bottom:1px solid #1e293b">
      <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-bottom:10px">Risk / Reward Analysis</div>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-bottom:12px">
        <div style="background:#1e293b;border-radius:6px;padding:10px;text-align:center">
          <div style="font-size:10px;color:#64748b">Entry</div>
          <div style="font-size:16px;font-weight:600;color:#f8fafc">$${entry > 1 ? fmt(entry,2) : fmt(entry,6)}</div>
        </div>
        <div style="background:#1e293b;border-radius:6px;padding:10px;text-align:center">
          <div style="font-size:10px;color:#64748b">Take Profit</div>
          <div style="font-size:16px;font-weight:600;color:#22c55e">${tp ? '$'+(tp>1?fmt(tp,2):fmt(tp,6)) : '-'} <span style="font-size:11px">(+${fmt(upsidePct,1)}%)</span></div>
        </div>
        <div style="background:#1e293b;border-radius:6px;padding:10px;text-align:center">
          <div style="font-size:10px;color:#64748b">Stop Loss</div>
          <div style="font-size:16px;font-weight:600;color:#ef4444">${sl ? '$'+(sl>1?fmt(sl,2):fmt(sl,6)) : '-'} <span style="font-size:11px">(-${fmt(downsidePct,1)}%)</span></div>
        </div>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:8px">
        <div style="background:#1e293b;border-radius:6px;padding:8px;text-align:center">
          <div style="font-size:10px;color:#64748b">R:R Ratio</div>
          <div style="font-size:14px;font-weight:600;color:${rrRatio>=2?'#22c55e':rrRatio>=1.5?'#eab308':'#ef4444'}">${fmt(rrRatio,2)}</div>
          <div style="font-size:9px;color:#475569">${rrRatio>=2?'Excellent':''}${rrRatio>=1.5&&rrRatio<2?'Acceptable':''}${rrRatio<1.5?'Below standard':''}</div>
        </div>
        <div style="background:#1e293b;border-radius:6px;padding:8px;text-align:center">
          <div style="font-size:10px;color:#64748b">Kelly Size</div>
          <div style="font-size:14px;font-weight:600;color:#3b82f6">${fmt(kelly*100,1)}%</div>
          <div style="font-size:9px;color:#475569">of portfolio</div>
        </div>
        <div style="background:#1e293b;border-radius:6px;padding:8px;text-align:center">
          <div style="font-size:10px;color:#64748b">Expected Value</div>
          <div style="font-size:14px;font-weight:600;color:${pctColor(ev)}">${fmtPct(ev)}</div>
          <div style="font-size:9px;color:#475569">per trade</div>
        </div>
        <div style="background:#1e293b;border-radius:6px;padding:8px;text-align:center">
          <div style="font-size:10px;color:#64748b">Risk Level</div>
          <div style="font-size:14px;font-weight:600">${riskMeter(riskScore)}</div>
          <div style="font-size:9px;color:#475569">${riskScore}/100</div>
        </div>
      </div>
      ${pnl !== 0 ? `<div style="margin-top:10px;padding:8px;background:${pnl<-2?'#ef444415':pnl>3?'#22c55e15':'#1e293b'};border-radius:6px;font-size:12px;color:${pctColor(pnl)}"><strong>Current P/L: ${fmtPct(pnl)}</strong>${pnl<-2?' - Entry has drifted significantly. Consider if entry is still valid.':pnl>5?' - Price has moved well past entry. Late entry carries chase risk.':''}</div>` : ''}
    </div>`;

    // Score Breakdown
    html += `<div style="padding:16px 20px;border-bottom:1px solid #1e293b">
      <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-bottom:10px">Score Breakdown</div>
      <div style="display:grid;gap:6px">
        ${[['Strategy Performance', b.strategy, 15], ['Signal Quality', b.signal, 15], ['Freshness', b.freshness, 10], ['Forward Performance', b.forward, 10], ['Consensus', b.consensus, 20], ['No Conflict', b.noConflict, 5], ['Live PnL', b.livePnl, 20], ['Timeframe', b.timeframe, 5]].map(([label, val, weight]) => {
          const v = val || 0;
          const c = v >= 70 ? '#22c55e' : v >= 45 ? '#eab308' : '#ef4444';
          return `<div style="display:flex;align-items:center;gap:8px"><span style="width:130px;font-size:11px;color:#94a3b8;text-align:right">${label} <span style="color:#475569">(${weight}%)</span></span>${bar(v, c)}<span style="width:30px;font-size:12px;font-weight:600;color:${c}">${Math.round(v)}</span></div>`;
        }).join('')}
      </div>
    </div>`;

    // System Consensus Panel
    const allDir = related.filter(r => (r.direction||'').toUpperCase() === dir);
    html += `<div style="padding:16px 20px;border-bottom:1px solid #1e293b">
      <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-bottom:10px">System Consensus</div>
      <div style="display:flex;gap:12px;margin-bottom:10px;flex-wrap:wrap">
        <div style="background:#22c55e15;border:1px solid #22c55e40;border-radius:6px;padding:6px 12px;font-size:12px"><span style="color:#22c55e;font-weight:600">${provenAgree.length + (tier==='PROVEN'?1:0)}</span> <span style="color:#94a3b8">Proven</span></div>
        <div style="background:#eab30815;border:1px solid #eab30840;border-radius:6px;padding:6px 12px;font-size:12px"><span style="color:#eab308;font-weight:600">${sandboxAgree.length + (tier!=='PROVEN'&&tier!=='PROBATION'?1:0)}</span> <span style="color:#94a3b8">Sandbox</span></div>
        ${opposing.length > 0 ? `<div style="background:#ef444415;border:1px solid #ef444440;border-radius:6px;padding:6px 12px;font-size:12px"><span style="color:#ef4444;font-weight:600">${opposing.length}</span> <span style="color:#94a3b8">Opposing</span></div>` : ''}
        <div style="background:#3b82f615;border:1px solid #3b82f640;border-radius:6px;padding:6px 12px;font-size:12px"><span style="color:#3b82f6;font-weight:600">${allDir.length + 1}</span> <span style="color:#94a3b8">Total agreeing</span></div>
      </div>`;

    // Per-system breakdown table
    if (allDir.length > 0 || opposing.length > 0) {
      const allRelated = [...allDir, ...opposing].sort((a,b) => {
        const ta = a.trust_tier === 'PROVEN' ? 0 : a.trust_tier === 'PROBATION' ? 2 : 1;
        const tb = b.trust_tier === 'PROVEN' ? 0 : b.trust_tier === 'PROBATION' ? 2 : 1;
        return ta - tb;
      });
      html += `<div style="font-size:11px;color:#64748b;margin-bottom:6px">Per-system signals for ${p.symbol}:</div>`;
      html += `<table style="width:100%;font-size:11px;border-collapse:collapse">
        <thead><tr style="color:#64748b;border-bottom:1px solid #1e293b">
          <th style="text-align:left;padding:4px">System</th><th>Tier</th><th>Dir</th><th>Entry</th><th>Conf</th><th>Strategy</th><th title="Strategy-specific forward-tested trade count (not system-wide)">Strat Trades</th><th title="Strategy-specific forward win rate (not system-wide). Based on closed trades for THIS strategy.">Strat WR</th>
        </tr></thead><tbody>`;
      // Include the current pick's own system first
      const curSys = getSysStats(p.source_system || '');
      // Per-strategy WR: prefer strat_fwd_wr (enriched by generator), fallback to forward_wr on pick, then system WR
      const pStratTrades = p.strat_fwd_trades || p.forward_trades || null;
      const pStratWr = p.strat_fwd_wr ?? p.forward_wr ?? null;
      const pStratWrDisplay = pStratWr != null ? `<span style="color:${pStratWr>=60?'#22c55e':pStratWr>=50?'#fbbf24':'#ef4444'};font-weight:600">${fmt(pStratWr,1)}%</span>` : (curSys ? `<span style="color:#64748b" title="System-wide WR (no strategy-specific data)">${fmt(curSys.win_rate,1)}%*</span>` : '-');
      html += `<tr style="border-bottom:1px solid #1e293b22;background:#1e293b44">
        <td style="padding:4px;font-weight:600">${sysName} <span style="font-size:9px;color:#64748b">(this pick)</span></td>
        <td style="text-align:center"><span style="color:${tierColor(tier)};font-size:10px;font-weight:600">${tier}</span></td>
        <td style="text-align:center;color:${dir==='LONG'?'#22c55e':'#ef4444'}">${dir}</td>
        <td style="text-align:center">$${entry>1?fmt(entry,2):fmt(entry,6)}</td>
        <td style="text-align:center">${fmt(conf,2)}</td>
        <td style="font-size:10px">${stratName}</td>
        <td style="text-align:center">${pStratTrades || '-'}</td>
        <td style="text-align:center">${pStratWrDisplay}</td>
      </tr>`;
      allRelated.slice(0, 15).forEach(r => {
        const rDir = (r.direction||'').toUpperCase();
        const rSys = getSysStats(r.source_system || '');
        const isOpposing = rDir !== dir;
        // Per-strategy WR for related picks
        const rStratTrades = r.strat_fwd_trades || r.forward_trades || null;
        const rStratWr = r.strat_fwd_wr ?? r.forward_wr ?? null;
        const rStratWrDisplay = rStratWr != null ? `<span style="color:${rStratWr>=60?'#22c55e':rStratWr>=50?'#fbbf24':'#ef4444'};font-weight:600">${fmt(rStratWr,1)}%</span>` : (rSys ? `<span style="color:#64748b" title="System-wide WR (no strategy-specific data)">${fmt(rSys.win_rate,1)}%*</span>` : '-');
        html += `<tr style="border-bottom:1px solid #1e293b22;${isOpposing?'background:#ef444410':''}">
          <td style="padding:4px">${(r.source_system||'').replace(/_/g,' ')}</td>
          <td style="text-align:center"><span style="color:${tierColor(r.trust_tier||'SANDBOX')};font-size:10px;font-weight:600">${r.trust_tier||'SANDBOX'}</span></td>
          <td style="text-align:center;color:${rDir==='LONG'?'#22c55e':'#ef4444'}">${rDir}${isOpposing?' ?-?':''}</td>
          <td style="text-align:center">${r.entry_price ? '$'+(parseFloat(r.entry_price)>1?fmt(parseFloat(r.entry_price),2):fmt(parseFloat(r.entry_price),6)) : '-'}</td>
          <td style="text-align:center">${fmt(r.confidence,2)}</td>
          <td style="font-size:10px">${(r.strategy||'').replace(/_/g,' ')}</td>
          <td style="text-align:center">${rStratTrades || '-'}</td>
          <td style="text-align:center">${rStratWrDisplay}</td>
        </tr>`;
      });
      html += `</tbody></table>`;
    } else {
      html += `<div style="color:#64748b;font-size:12px;font-style:italic">No other systems have active signals for ${p.symbol}.</div>`;
    }
    html += `</div>`;

    // Market Context
    const regime = typeof _marketRegime !== 'undefined' ? _marketRegime : 'UNKNOWN';
    const _popupRegimeColors = {'BULLISH':'#22c55e','LEANING_BULL':'#86efac','WEAKENING_BULL':'#eab308','BEARISH':'#ef4444','LEANING_BEAR':'#fca5a5','WEAKENING_BEAR':'#f97316','CHOPPY':'#eab308','UNKNOWN':'#6b7280'};
    const regimeColor = _popupRegimeColors[regime] || '#eab308';
    const _bearishRegimes = ['BEARISH','LEANING_BEAR','WEAKENING_BEAR'];
    const _bullishRegimes = ['BULLISH','LEANING_BULL','WEAKENING_BULL'];
    const directionMismatch = (_bearishRegimes.includes(regime) && dir === 'LONG') || (_bullishRegimes.includes(regime) && dir === 'SHORT');
    html += `<div style="padding:16px 20px;border-bottom:1px solid #1e293b">
      <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-bottom:10px">Market Context</div>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px">
        <div style="background:#1e293b;border-radius:6px;padding:8px">
          <div style="font-size:10px;color:#64748b">Market Regime</div>
          <div style="font-size:13px;font-weight:600;color:${regimeColor}">${regime}</div>
        </div>
        <div style="background:#1e293b;border-radius:6px;padding:8px">
          <div style="font-size:10px;color:#64748b">Direction Alignment</div>
          <div style="font-size:13px;font-weight:600;color:${directionMismatch?'#ef4444':'#22c55e'}">${directionMismatch?'?-? MISALIGNED':'? Aligned'}</div>
        </div>
        <div style="background:#1e293b;border-radius:6px;padding:8px">
          <div style="font-size:10px;color:#64748b">Signal Age</div>
          <div style="font-size:13px;font-weight:600;color:${age<=1?'#22c55e':age<=4?'#84cc16':age<=12?'#eab308':'#ef4444'}">${age < 1 ? Math.round(age*60)+'m' : fmt(age,1)+'h'}</div>
        </div>
      </div>
      ${directionMismatch ? `<div style="margin-top:8px;padding:8px;background:#ef444415;border:1px solid #ef444440;border-radius:6px;font-size:12px;color:#fca5a5"><strong>?-? Regime Warning:</strong> Going ${dir} in a ${regime} market increases risk. Consider reduced position size or tighter stops.</div>` : ''}
      ${typeof isMeme === 'function' && isMeme(p.symbol) ? `<div style="margin-top:8px;padding:8px;background:#f59e0b15;border:1px solid #f59e0b40;border-radius:6px;font-size:12px;color:#fbbf24"><strong>? Meme Coin:</strong> High volatility, thin liquidity, vulnerable to social media sentiment. Wider stops and smaller position size recommended.</div>` : ''}
    </div>`;

    // Data Integrity
    const intColor = integrity.level === 'VERIFIED' ? '#22c55e' : integrity.level === 'LIMITED' ? '#eab308' : '#ef4444';
    html += `<div style="padding:16px 20px;border-bottom:1px solid #1e293b">
      <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-bottom:10px">Data Integrity</div>
      <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
        <span style="background:${intColor}22;color:${intColor};border:1px solid ${intColor}40;padding:3px 10px;border-radius:4px;font-weight:700;font-size:12px">${integrity.level === 'VERIFIED' ? '? VERIFIED' : integrity.level === 'LIMITED' ? '? LIMITED SAMPLE' : '? UNVERIFIED'}</span>
        ${sys ? `<span style="font-size:11px;color:#64748b">${sys.closed_picks || 0} closed trades on record</span>` : ''}
      </div>
      ${integrity.issues.length > 0 ? `<ul style="margin:0;padding-left:16px;font-size:11px;color:#94a3b8">${integrity.issues.map(i => `<li style="margin:2px 0">${i}</li>`).join('')}</ul>` : ''}
    </div>`;

    // Max drawdown scenario
    html += `<div style="padding:16px 20px;border-bottom:1px solid #1e293b">
      <div style="font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;margin-bottom:10px">Worst-Case Scenario</div>
      <div style="font-size:12px;color:#cbd5e1">
        <strong>Max loss on this trade:</strong> <span style="color:#ef4444">-${fmt(downsidePct,1)}%</span> of position (SL hit)<br>
        <strong>If Kelly-sized (${fmt(kelly*100,1)}% of portfolio):</strong> <span style="color:#ef4444">-${fmt(downsidePct * kelly,2)}%</span> portfolio impact<br>
        ${sys && sys.max_drawdown ? `<strong>System historical max drawdown:</strong> <span style="color:#ef4444">${fmt(sys.max_drawdown,1)}%</span><br>` : ''}
        <strong>Recovery trades needed after SL:</strong> ~${Math.ceil(downsidePct / (ev > 0 ? ev : 1))} winning trades at current EV
      </div>
    </div>`;

    // Disclaimer
    html += `<div style="padding:12px 20px;background:#1e293b44;font-size:10px;color:#475569;border-radius:0 0 12px 12px">
      <strong>Disclaimer:</strong> This analysis is generated from historical system performance data and does not constitute financial advice. Past performance does not guarantee future results. All metrics are computed from self-reported system data${integrity.level === 'VERIFIED' ? ' that has been cross-verified against market prices' : ''}. Position sizing suggestions assume independent, uncorrelated trades.
      <div style="margin-top:4px;text-align:right"><button onclick="document.getElementById('ai-analysis-modal').style.display='none'" style="background:#334155;color:#94a3b8;border:none;border-radius:4px;padding:4px 12px;cursor:pointer;font-size:11px">Close</button></div>
    </div>`;

    return html;
  }

  window.generateAnalysis = generateAnalysis;
})();



// === EXCEL/CSV EXPORT ===
function exportTableToExcel(tableEl, filename) {
    if (typeof tableEl === 'string') tableEl = document.getElementById(tableEl) || document.querySelector(tableEl);
    if (!tableEl) { alert('No table found'); return; }
    const rows = tableEl.querySelectorAll('tr');
    let csv = '';
    rows.forEach(row => {
        if (row.classList.contains('filter-row')) return;
        const cells = row.querySelectorAll('th, td');
        const vals = Array.from(cells).map(c => {
            let t = c.innerText.replace(/,/g, '').replace(/\n/g, ' ').replace(/"/g, "'").trim();
            return '"' + t + '"';
        });
        csv += vals.join(',') + '\n';
    });
    const blob = new Blob(['\ufeff' + csv], {type: 'text/csv;charset=utf-8;'});
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = (filename || 'audit_export') + '_' + new Date().toISOString().slice(0,10) + '.csv';
    link.click();
}

// Add export buttons + sortable headers + column filters (deferred: avoids blocking main thread with init())
function auditEnhanceAllTables() {
    document.querySelectorAll('table').forEach((table, idx) => {
        if (table.dataset.auditTableEnhanced === '1') return;
        if (table.querySelectorAll('tr').length < 3) return;

        // --- Export CSV button ---
        const btn = document.createElement('button');
        btn.innerHTML = '\ud83d\udcca Export CSV';
        btn.title = 'Export this table to CSV/Excel';
        btn.style.cssText = 'background:#217346;color:white;border:none;padding:4px 10px;border-radius:4px;cursor:pointer;font-size:0.8em;margin-bottom:6px;float:right;';
        btn.onclick = function() { exportTableToExcel(table, 'audit_table_' + idx); };
        if (table.parentElement) {
            table.parentElement.insertBefore(btn, table);
        }

        // --- Sortable column headers ---
        const headers = table.querySelectorAll('thead > tr:first-child > th');
        if (headers.length < 2) return;

        headers.forEach((th, colIdx) => {
            th.style.cursor = 'pointer';
            th.style.userSelect = 'none';
            th.title = (th.title ? th.title + ' | ' : '') + 'Click to sort';

            th.addEventListener('click', function() {
                const tbody = table.querySelector('tbody') || table;
                const rows = Array.from(tbody.querySelectorAll('tr')).filter(r => r.querySelectorAll('td').length > 0);
                if (rows.length === 0) return;

                const asc = this.dataset.sortDir !== 'asc';
                this.dataset.sortDir = asc ? 'asc' : 'desc';

                headers.forEach(h => {
                    if (h !== this) {
                        delete h.dataset.sortDir;
                        h.textContent = h.textContent.replace(/ [\u25B2\u25BC]/g, '');
                    }
                });
                this.textContent = this.textContent.replace(/ [\u25B2\u25BC]/g, '') + (asc ? ' \u25B2' : ' \u25BC');

                rows.sort((a, b) => {
                    const aText = (a.cells[colIdx]?.textContent || '').trim();
                    const bText = (b.cells[colIdx]?.textContent || '').trim();
                    const aNum = parseFloat(aText.replace(/[^0-9.\-]/g, ''));
                    const bNum = parseFloat(bText.replace(/[^0-9.\-]/g, ''));
                    if (!isNaN(aNum) && !isNaN(bNum)) {
                        return asc ? aNum - bNum : bNum - aNum;
                    }
                    return asc ? aText.localeCompare(bText) : bText.localeCompare(aText);
                });

                rows.forEach(r => tbody.appendChild(r));
            });
        });

        // --- Column filter inputs (skip agreement matrix - not useful there) ---
        if (headers.length < 3) return;
        if (table.querySelectorAll('tr').length < 5) return;
        if (table.closest('#agreement-matrix') || table.closest('#matrix-body')) return;

        const filterRow = document.createElement('tr');
        filterRow.className = 'filter-row';
        headers.forEach((th, colIdx) => {
            const td = document.createElement('th');
            td.style.padding = '2px';
            const input = document.createElement('input');
            input.type = 'text';
            input.placeholder = 'Filter...';
            input.style.cssText = 'width:90%;padding:2px 4px;background:#1a1a2e;color:#ccc;border:1px solid #333;border-radius:3px;font-size:0.75em;';
            input.addEventListener('click', function(e) { e.stopPropagation(); });
            input.addEventListener('input', function() {
                const val = this.value.toLowerCase();
                const tbody = table.querySelector('tbody') || table;
                tbody.querySelectorAll('tr').forEach(row => {
                    if (row.classList.contains('filter-row')) return;
                    if (row.querySelectorAll('td').length === 0) return;
                    const cell = row.cells[colIdx];
                    if (!cell) return;
                    const match = cell.textContent.toLowerCase().includes(val);
                    row.style.display = (val === '' || match) ? '' : 'none';
                });
            });
            td.appendChild(input);
            filterRow.appendChild(td);
        });

        const thead = table.querySelector('thead');
        if (thead) {
            thead.appendChild(filterRow);
        } else if (headers[0]?.parentElement) {
            headers[0].parentElement.parentElement.insertBefore(filterRow, headers[0].parentElement.nextSibling);
        }
        table.dataset.auditTableEnhanced = '1';
    });
}

document.addEventListener('DOMContentLoaded', function() {
    function scheduleEnhance() {
        if (typeof requestIdleCallback !== 'undefined') {
            requestIdleCallback(function() { auditEnhanceAllTables(); }, { timeout: 4000 });
        } else {
            setTimeout(auditEnhanceAllTables, 800);
        }
    }
    init().catch(e => console.error("[Audit] init() failed:", e));
    scheduleEnhance();
    setTimeout(auditEnhanceAllTables, 3500);
});




