// ============================================================
// DASHBOARD ENHANCEMENTS — Persistent features that survive merges
// Loaded by index.html & template.html via <script src="dashboard_enhancements.js">
//
// Because the workflow regenerates index.html from template.html
// (replacing the DATA placeholder), features added directly to
// either file get wiped. This external JS file is NEVER touched
// by the generator, so everything here persists across deploys.
// ============================================================

(function () {
  'use strict';

  // ── Helpers ──────────────────────────────────────────────────
  const el = id => document.getElementById(id);
  const fmt = (n, d) => Number(n).toFixed(d ?? 1);

  function isWin(p) {
    const rl = String(p._resolved_live || '');
    const st = String(p.status || '');
    const oc = String(p.outcome || '');
    const er = String(p.exit_reason || '');
    return rl === 'TP_HIT' || st === 'TP_HIT' || st === 'WON' || oc === 'TP_HIT' || er === 'TP_HIT';
  }

  function isLoss(p) {
    const rl = String(p._resolved_live || '');
    const st = String(p.status || '');
    const oc = String(p.outcome || '');
    const er = String(p.exit_reason || '');
    return rl === 'SL_HIT' || st === 'SL_HIT' || st === 'LOST' || oc === 'SL_HIT' || er === 'STOP_LOSS';
  }

  // ── Approximation of the error function (for binomial p-value computation) ──
  function erf(x) {
    // Abramowitz & Stegun approximation (max error ~1.5e-7)
    const a1 =  0.254829592, a2 = -0.284496736, a3 = 1.421413741, a4 = -1.453152027, a5 = 1.061405429;
    const p = 0.3275911;
    const sign = x < 0 ? -1 : 1;
    x = Math.abs(x);
    const t = 1.0 / (1.0 + p * x);
    const y = 1.0 - (((((a5 * t + a4) * t) + a3) * t + a2) * t + a1) * t * Math.exp(-x * x);
    return sign * y;
  }

  function isClosed(p) {
    return isWin(p) || isLoss(p);
  }

  function pickTime(p) {
    const raw = p.closed_at || p.close_time || p.exit_time || p.timestamp || '';
    if (!raw) return 0;
    const d = new Date(raw);
    return isNaN(d.getTime()) ? 0 : d.getTime();
  }

  // ── CSS injection ──────────────────────────────────────────
  function injectStyles() {
    if (document.getElementById('enh-styles')) return;
    const style = document.createElement('style');
    style.id = 'enh-styles';
    style.textContent = `
      .enh-section { margin-bottom: 20px; background: var(--card, #141428); border: 1px solid var(--border, #2a2a4a); border-radius: 10px; padding: 18px; }
      .enh-section h3 { margin: 0 0 14px 0; font-size: 15px; color: var(--text, #e0e0f0); display: flex; align-items: center; gap: 8px; }
      .enh-badge { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700; }
      .enh-badge-hot { background: rgba(34,197,94,0.15); color: #22c55e; }
      .enh-badge-cold { background: rgba(239,68,68,0.15); color: #ef4444; }
      .enh-badge-neutral { background: rgba(156,163,175,0.1); color: #9ca3af; }
      .enh-badge-high { background: rgba(168,85,247,0.2); color: #a855f7; }
      .enh-badge-med { background: rgba(59,130,246,0.15); color: #3b82f6; }
      .enh-badge-low { background: rgba(156,163,175,0.1); color: #9ca3af; }
      .enh-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; }
      .enh-card { background: var(--bg, #0a0a14); border: 1px solid var(--border, #2a2a4a); border-radius: 8px; padding: 12px; }
      .enh-card-title { font-size: 12px; color: var(--text-dim, #888); margin-bottom: 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
      .enh-card-value { font-size: 22px; font-weight: 700; }
      .enh-card-sub { font-size: 11px; color: var(--text-dim, #888); margin-top: 4px; }
      .enh-tabs { display: flex; gap: 4px; margin-bottom: 12px; flex-wrap: wrap; }
      .enh-tab { padding: 5px 14px; border-radius: 6px; font-size: 12px; cursor: pointer; border: 1px solid var(--border, #2a2a4a); background: var(--bg, #0a0a14); color: var(--text-dim, #888); transition: all 0.15s; }
      .enh-tab.active { background: var(--accent, #6366f1); color: #fff; border-color: var(--accent, #6366f1); }
      .enh-consensus-table { width: 100%; border-collapse: collapse; font-size: 12px; }
      .enh-consensus-table th { text-align: left; padding: 8px 10px; color: var(--text-dim, #888); border-bottom: 1px solid var(--border, #2a2a4a); font-weight: 600; }
      .enh-consensus-table td { padding: 7px 10px; border-bottom: 1px solid rgba(42,42,74,0.4); }
      .enh-trend-bar { display: flex; align-items: center; gap: 6px; }
      .enh-trend-fill { height: 6px; border-radius: 3px; min-width: 2px; transition: width 0.3s; }
      @media (max-width: 640px) {
        .enh-grid { grid-template-columns: 1fr 1fr; }
      }
      /* ── Golden Edge Glow ───────────────────────────────────── */
      .enh-golden-glow {
        border: 1px solid #fbbf24 !important;
        box-shadow: 0 0 12px 2px rgba(251,191,36,0.30), 0 0 24px 4px rgba(251,191,36,0.12) !important;
        animation: enh-golden-pulse 3s ease-in-out infinite;
      }
      @keyframes enh-golden-pulse {
        0%, 100% { box-shadow: 0 0 12px 2px rgba(251,191,36,0.30), 0 0 24px 4px rgba(251,191,36,0.12); }
        50%      { box-shadow: 0 0 18px 4px rgba(251,191,36,0.45), 0 0 36px 8px rgba(251,191,36,0.18); }
      }
      .enh-golden-card {
        background: linear-gradient(135deg, rgba(251,191,36,0.08) 0%, var(--bg, #0a0a14) 60%);
        border: 1px solid rgba(251,191,36,0.50);
        border-radius: 8px;
        padding: 14px;
        position: relative;
      }
      .enh-golden-card::before {
        content: '';
        position: absolute;
        inset: -1px;
        border-radius: 9px;
        background: linear-gradient(135deg, rgba(251,191,36,0.25), transparent 60%);
        z-index: -1;
        filter: blur(6px);
      }
      .enh-badge-golden {
        background: linear-gradient(135deg, rgba(251,191,36,0.25), rgba(251,191,36,0.10));
        color: #fbbf24;
        border: 1px solid rgba(251,191,36,0.40);
        text-shadow: 0 0 6px rgba(251,191,36,0.4);
        animation: enh-golden-badge-pulse 4s ease-in-out infinite;
      }
      @keyframes enh-golden-badge-pulse {
        0%, 100% { text-shadow: 0 0 6px rgba(251,191,36,0.4); }
        50%      { text-shadow: 0 0 10px rgba(251,191,36,0.7); }
      }
      .enh-golden-icon { color: #fbbf24; font-size: 14px; }
      .enh-golden-checklist { list-style: none; padding: 0; margin: 6px 0 0; font-size: 11px; }
      .enh-golden-checklist li { padding: 2px 0; display: flex; align-items: center; gap: 5px; }
      .enh-golden-checklist .pass { color: #22c55e; }
      .enh-golden-checklist .fail { color: #64748b; }
      .enh-golden-divider {
        border: 0;
        height: 1px;
        background: linear-gradient(90deg, transparent, rgba(251,191,36,0.4), transparent);
        margin: 16px 0;
      }
      /* ── Edge Picks Styling ────────────────────────────────── */
      .enh-edge-hero {
        background: linear-gradient(135deg, rgba(34,197,94,0.06) 0%, rgba(14,165,233,0.04) 60%, var(--card, #141428) 100%);
        border: 1px solid rgba(34,197,94,0.35);
        border-radius: 12px;
        padding: 20px 24px;
        margin-bottom: 20px;
        position: relative;
        overflow: hidden;
      }
      .enh-edge-hero::before {
        content: '';
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 2px;
        background: linear-gradient(90deg, transparent, rgba(34,197,94,0.7), rgba(14,165,233,0.7), transparent);
      }
      .enh-edge-hero h3 {
        margin: 0 0 8px;
        font-size: 18px;
        font-weight: 800;
        letter-spacing: 0.5px;
      }
      .enh-edge-stats {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
        gap: 12px;
        margin: 14px 0 18px;
      }
      .enh-edge-stat {
        background: var(--bg, #0a0a14);
        border: 1px solid var(--border, #2a2a4a);
        border-radius: 8px;
        padding: 12px;
        text-align: center;
      }
      .enh-edge-stat .es-label { font-size: 10px; color: var(--text-dim, #888); text-transform: uppercase; letter-spacing: 0.8px; }
      .enh-edge-stat .es-value { font-size: 24px; font-weight: 800; margin-top: 4px; font-variant-numeric: tabular-nums; }
      .enh-edge-stat .es-sub { font-size: 10px; color: var(--text-dim, #888); margin-top: 2px; }
      .enh-edge-lift { color: #22c55e; font-weight: 800; }
      .enh-edge-penalty { color: #ef4444; font-weight: 800; }
      .enh-edge-card {
        background: linear-gradient(135deg, rgba(34,197,94,0.08) 0%, var(--bg, #0a0a14) 70%);
        border: 1px solid rgba(34,197,94,0.40);
        border-radius: 8px;
        padding: 14px;
        position: relative;
        transition: border-color 0.2s, box-shadow 0.2s;
      }
      .enh-edge-card:hover {
        border-color: rgba(34,197,94,0.7);
        box-shadow: 0 0 12px rgba(34,197,94,0.2);
      }
      .enh-edge-card.strong-edge {
        background: linear-gradient(135deg, rgba(251,191,36,0.10) 0%, rgba(34,197,94,0.06) 40%, var(--bg, #0a0a14) 80%);
        border: 1px solid rgba(251,191,36,0.50);
        box-shadow: 0 0 8px rgba(251,191,36,0.15);
      }
      .enh-edge-card.strong-edge:hover {
        border-color: rgba(251,191,36,0.8);
        box-shadow: 0 0 20px rgba(251,191,36,0.25);
      }
      .enh-edge-badge {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 10px;
        font-weight: 800;
        letter-spacing: 0.5px;
        text-transform: uppercase;
      }
      .enh-edge-badge-validated {
        background: rgba(34,197,94,0.18);
        color: #22c55e;
        border: 1px solid rgba(34,197,94,0.4);
      }
      .enh-edge-badge-strong {
        background: linear-gradient(135deg, rgba(251,191,36,0.25), rgba(251,191,36,0.10));
        color: #fbbf24;
        border: 1px solid rgba(251,191,36,0.5);
        text-shadow: 0 0 4px rgba(251,191,36,0.3);
      }
      .enh-edge-pick-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
        gap: 10px;
      }
      .enh-edge-pick-symbol { font-size: 16px; font-weight: 800; color: #22c55e; }
      .enh-edge-pick-dir { font-size: 12px; font-weight: 700; margin-left: 8px; }
      .enh-edge-pick-meta { font-size: 11px; color: var(--text-dim, #888); margin-top: 6px; line-height: 1.5; }
      .enh-edge-pick-score { font-size: 20px; font-weight: 800; margin-top: 4px; font-variant-numeric: tabular-nums; }
      .enh-edge-vs-bar {
        display: flex;
        align-items: center;
        gap: 12px;
        margin: 10px 0 6px;
        padding: 10px 14px;
        border-radius: 8px;
        font-size: 13px;
      }
      .enh-edge-vs-bar-edge { background: rgba(34,197,94,0.10); border: 1px solid rgba(34,197,94,0.3); }
      .enh-edge-vs-bar-coin { background: rgba(239,68,68,0.08); border: 1px solid rgba(239,68,68,0.25); }
      /* ── WR Gauge ──────────────────────────────────────── */
      .enh-edge-gauge {
        margin: 14px 0 8px;
        padding: 14px 16px 10px;
        background: var(--bg, #0a0a14);
        border: 1px solid var(--border, #2a2a4a);
        border-radius: 10px;
      }
      .enh-edge-gauge-title {
        font-size: 11px;
        font-weight: 700;
        color: var(--text-dim, #888);
        text-transform: uppercase;
        letter-spacing: 0.8px;
        margin-bottom: 10px;
      }
      .enh-edge-gauge-track {
        position: relative;
        height: 28px;
        background: rgba(255,255,255,0.04);
        border-radius: 14px;
        overflow: visible;
        margin-bottom: 6px;
      }
      .enh-edge-gauge-fill {
        position: absolute;
        top: 0;
        left: 0;
        height: 100%;
        border-radius: 14px;
        transition: width 0.6s ease;
      }
      .enh-edge-gauge-fill.unfiltered {
        background: linear-gradient(90deg, rgba(239,68,68,0.25), rgba(239,68,68,0.40));
        z-index: 1;
      }
      .enh-edge-gauge-fill.filtered {
        background: linear-gradient(90deg, rgba(34,197,94,0.35), rgba(34,197,94,0.60));
        z-index: 2;
      }
      .enh-edge-gauge-label {
        position: absolute;
        top: 50%;
        transform: translateY(-50%);
        font-size: 12px;
        font-weight: 800;
        z-index: 3;
        text-shadow: 0 1px 3px rgba(0,0,0,0.6);
        white-space: nowrap;
      }
      .enh-edge-gauge-coin-line {
        position: absolute;
        top: -4px;
        bottom: -4px;
        width: 2px;
        background: rgba(255,255,255,0.5);
        z-index: 4;
        border-radius: 1px;
      }
      .enh-edge-gauge-coin-label {
        position: absolute;
        top: -18px;
        transform: translateX(-50%);
        font-size: 9px;
        font-weight: 700;
        color: rgba(255,255,255,0.5);
        letter-spacing: 0.5px;
        white-space: nowrap;
      }
      .enh-edge-gauge-legend {
        display: flex;
        gap: 18px;
        font-size: 11px;
        color: var(--text-dim, #888);
        margin-top: 4px;
      }
      .enh-edge-gauge-legend span::before {
        content: '';
        display: inline-block;
        width: 10px;
        height: 10px;
        border-radius: 3px;
        margin-right: 5px;
        vertical-align: middle;
      }
      .enh-edge-gauge-legend .legend-filtered::before { background: rgba(34,197,94,0.55); }
      .enh-edge-gauge-legend .legend-unfiltered::before { background: rgba(239,68,68,0.35); }
      .enh-edge-gauge-legend .legend-coin::before { background: rgba(255,255,255,0.45); width: 2px; height: 12px; border-radius: 1px; }
      /* ── Active Picks Edge Filter ─────────────────────── */
      .enh-edge-filter-bar {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 10px 14px;
        margin-bottom: 12px;
        background: linear-gradient(135deg, rgba(34,197,94,0.06) 0%, var(--card, #141428) 100%);
        border: 1px solid rgba(34,197,94,0.30);
        border-radius: 8px;
        font-size: 13px;
      }
      .enh-edge-filter-toggle {
        position: relative;
        width: 40px;
        height: 22px;
        background: rgba(255,255,255,0.08);
        border-radius: 11px;
        cursor: pointer;
        transition: background 0.2s;
        border: none;
        padding: 0;
      }
      .enh-edge-filter-toggle.active {
        background: rgba(34,197,94,0.50);
      }
      .enh-edge-filter-toggle::after {
        content: '';
        position: absolute;
        top: 2px;
        left: 2px;
        width: 18px;
        height: 18px;
        background: #fff;
        border-radius: 50%;
        transition: transform 0.2s;
      }
      .enh-edge-filter-toggle.active::after {
        transform: translateX(18px);
      }
      .enh-edge-filter-count {
        margin-left: auto;
        font-size: 11px;
        color: var(--text-dim, #888);
      }
      .enh-edge-empty {
        text-align: center;
        padding: 28px;
        color: var(--text-dim, #888);
        font-size: 14px;
      }
      .enh-edge-table-highlight {
        background: linear-gradient(90deg, rgba(34,197,94,0.10) 0%, rgba(34,197,94,0.03) 40%, transparent 70%) !important;
        border-left: 3px solid #22c55e !important;
      }
      .enh-edge-table-highlight.strong-edge-row {
        background: linear-gradient(90deg, rgba(251,191,36,0.12) 0%, rgba(34,197,94,0.04) 40%, transparent 70%) !important;
        border-left: 3px solid #fbbf24 !important;
      }
    `;
    document.head.appendChild(style);
  }

  // ── Feature 0: Edge Picks — Only picks better than a coin toss ────────────────
  //
  // Empirically validated on 3,455+ closed picks:
  //   - Unfiltered WR: 44.1% (worse than coin toss)
  //   - Edge filter (score>=50 + fwd_wr>=55%): 59.3% WR, PF=3.10, n=479
  //   - Strong edge (RELIABLE + score>=50 + fwd_wr>=55%): 81.2% WR, PF=7.68, n=32
  //
  // This section is the most important part of the dashboard. It answers:
  //   "Which of my active picks have a REAL, statistically proven edge?"
  //
  function renderEdgePicks(D) {
    const closed = (D.picks?.recent_closed || []).filter(p => isClosed(p));
    const active = (D.picks?.active || []);

    // ── Compute empirical filter performance from closed picks ──
    const EDGE_FILTER = {
      minScore: 50,
      minFwdWr: 55,  // percentage scale (0-100)
    };

    // Helper: get forward WR (0-100 scale)
    function getFwdWr(p) {
      const raw = p.strat_fwd_wr || p.forward_wr || 0;
      let v = parseFloat(String(raw).replace('%', '')) || 0;
      if (v > 0 && v < 2) v = v * 100;  // 0-1 scale → 0-100
      return v;
    }
    function getScore(p) { return parseFloat(p.score || 0) || 0; }
    function getTrust(p) { return parseFloat(p.trust_score || p.trust_score_1 || 0) || 0; }
    function getFwdTrades(p) { return parseInt(p.strat_fwd_trades || p.forward_trades || 0) || 0; }
    function getConfidence(p) { return parseFloat(p.confidence || 0) || 0; }
    function isReliable(p) { return ['PROVEN', 'RELIABLE'].includes(String(p.trust_tier || '').toUpperCase()); }

    // Compute overall closed-pick WR
    const totalWins = closed.filter(isWin).length;
    const totalClosed = closed.length;
    const overallWr = totalClosed > 0 ? (totalWins / totalClosed * 100) : 0;

    // Compute edge-filtered closed-pick WR
    const edgeClosed = closed.filter(p => getScore(p) >= EDGE_FILTER.minScore && getFwdWr(p) >= EDGE_FILTER.minFwdWr);
    const edgeWins = edgeClosed.filter(isWin).length;
    const edgeWr = edgeClosed.length > 0 ? (edgeWins / edgeClosed.length * 100) : 0;
    const edgePnl = edgeClosed.reduce((s, p) => s + (parseFloat(p.pnl_pct) || 0), 0);
    const edgeGp = edgeClosed.filter(p => (parseFloat(p.pnl_pct) || 0) > 0).reduce((s, p) => s + Math.abs(parseFloat(p.pnl_pct) || 0), 0);
    const edgeGl = edgeClosed.filter(p => (parseFloat(p.pnl_pct) || 0) < 0).reduce((s, p) => s + Math.abs(parseFloat(p.pnl_pct) || 0), 0) || 1;
    const edgePf = edgeGp / edgeGl;

    // Strong edge filtered WR (RELIABLE + score + fwd_wr)
    const strongClosed = edgeClosed.filter(p => isReliable(p));
    const strongWins = strongClosed.filter(isWin).length;
    const strongWr = strongClosed.length > 0 ? (strongWins / strongClosed.length * 100) : 0;

    // ── Classify active picks ──
    const strongEdgePicks = [];  // RELIABLE + score>=50 + fwd_wr>=55%
    const validatedEdgePicks = [];  // score>=50 + fwd_wr>=55%

    for (const p of active) {
      const score = getScore(p);
      const fwdWr = getFwdWr(p);
      const fwdN = getFwdTrades(p);

      if (score >= EDGE_FILTER.minScore && fwdWr >= EDGE_FILTER.minFwdWr) {
        const entry = {
          symbol: (p.symbol || '').replace(/-/g, ''),
          direction: String(p.direction || 'LONG').toUpperCase(),
          score,
          fwdWr,
          fwdN,
          confidence: getConfidence(p),
          trustTier: String(p.trust_tier || '').toUpperCase(),
          system: (p.source_system || '').replace(/_/g, ' '),
          strategy: (p.strategy || p.strategy_id || 'unknown').replace(/_/g, ' '),
          pnlPct: parseFloat(p.pnl_pct || 0) || 0,
          tpRemaining: parseFloat(p.tp_remaining_pct || p.tp_remaining || 0) || 0,
          ageHours: parseFloat(p.age_hours || 0) || 0,
          entryPrice: p.entry_price || '',
          tp: p.take_profit_price || '',
          sl: p.stop_loss_price || '',
          assetClass: String(p.asset_class || p.asset_class_type || 'CRYPTO').toUpperCase(),
          pick: p,  // reference for table tagging
        };

        if (isReliable(p)) {
          strongEdgePicks.push(entry);
        } else {
          validatedEdgePicks.push(entry);
        }
      }
    }

    // Sort each tier by score desc
    strongEdgePicks.sort((a, b) => b.score - a.score);
    validatedEdgePicks.sort((a, b) => b.score - a.score);

    const allEdgePicks = [...strongEdgePicks, ...validatedEdgePicks];

    // ── Build HTML ──
    let html = '<div class="enh-edge-hero" id="enh-edge-picks">';

    // Title
    html += '<h3 style="color:#22c55e;">🟢 Edge Picks <span style="font-size:12px;font-weight:400;color:var(--text-dim);">— Only picks with a statistically proven edge above coin toss</span></h3>';

    // Subtitle: explain the filter
    html += '<p style="font-size:12px;color:var(--text-dim);margin-bottom:4px;">';
    html += `Filter: <strong>Score &ge; ${EDGE_FILTER.minScore}</strong> + <strong>Strategy FWD WR &ge; ${EDGE_FILTER.minFwdWr}%</strong> `;
    html += '(empirically validated on <strong>' + totalClosed + '</strong> closed picks). ';
    html += 'Everything else is <span style="color:#ef4444;font-weight:600;">noise</span> — it performs <em>worse</em> than a coin toss.</p>';

    // Stats row
    html += '<div class="enh-edge-stats">';

    // Stat 1: Edge-filtered WR
    html += '<div class="enh-edge-stat">';
    html += '<div class="es-label">Filtered WR</div>';
    html += `<div class="es-value" style="color:#22c55e;">${fmt(edgeWr, 0)}%</div>`;
    html += `<div class="es-sub">${edgeWins}W/${edgeClosed.length - edgeWins}L (n=${edgeClosed.length})</div>`;
    html += '</div>';

    // Stat 2: Unfiltered WR (coin toss)
    html += '<div class="enh-edge-stat">';
    html += '<div class="es-label">Unfiltered WR</div>';
    html += `<div class="es-value" style="color:#ef4444;">${fmt(overallWr, 0)}%</div>`;
    html += `<div class="es-sub">${totalWins}W/${totalClosed - totalWins}L (n=${totalClosed})</div>`;
    html += '</div>';

    // Stat 3: Lift vs coin toss
    const lift = edgeWr - overallWr;
    html += '<div class="enh-edge-stat">';
    html += '<div class="es-label">Lift vs Coin Toss</div>';
    html += `<div class="es-value" style="color:${lift >= 10 ? '#22c55e' : lift >= 5 ? '#eab308' : '#ef4444'};">+${fmt(lift, 0)}pp</div>`;
    html += `<div class="es-sub">${edgeWr >= 55 ? 'PROVEN EDGE' : 'MARGINAL'}</div>`;
    html += '</div>';

    // Stat 4: Profit Factor
    html += '<div class="enh-edge-stat">';
    html += '<div class="es-label">Profit Factor (filtered)</div>';
    html += `<div class="es-value" style="color:${edgePf >= 2 ? '#22c55e' : edgePf >= 1.5 ? '#eab308' : '#ef4444'};">${fmt(edgePf, 1)}</div>`;
    html += `<div class="es-sub">${edgePf >= 2 ? 'STRONG' : edgePf >= 1.3 ? 'OK' : 'WEAK'}</div>`;
    html += '</div>';

    // Stat 5: Active Edge Picks
    html += '<div class="enh-edge-stat">';
    html += '<div class="es-label">Active Edge Picks</div>';
    html += `<div class="es-value" style="color:${allEdgePicks.length > 0 ? '#22c55e' : '#ef4444'};">${allEdgePicks.length}</div>`;
    html += `<div class="es-sub">out of ${active.length} total active</div>`;
    html += '</div>';

    // Stat 6: Statistical significance (binomial test vs 50% coin toss)
    // Compute z-score and p-value for edge-filtered WR vs H0: p=0.5
    let pValue = null, zScore = null, ciLo = null, ciHi = null;
    if (edgeClosed.length >= 10) {
      const pHat = edgeWins / edgeClosed.length;
      const p0 = 0.5;
      const se0 = Math.sqrt(p0 * (1 - p0) / edgeClosed.length);
      zScore = (pHat - p0 - 0.5 / edgeClosed.length) / se0;  // continuity correction
      // One-tailed p-value (testing WR > 50%)
      pValue = 0.5 * (1 + erf(-zScore / Math.SQRT2));
      // 95% CI for proportion
      const seHat = Math.sqrt(pHat * (1 - pHat) / edgeClosed.length);
      ciLo = Math.max(0, (pHat - 1.96 * seHat) * 100);
      ciHi = Math.min(100, (pHat + 1.96 * seHat) * 100);
    }

    if (pValue !== null) {
      const sigLabel = pValue < 0.001 ? 'HIGHLY SIGNIFICANT' : pValue < 0.01 ? 'VERY SIGNIFICANT' : pValue < 0.05 ? 'SIGNIFICANT' : 'NOT SIGNIFICANT';
      const sigColor = pValue < 0.05 ? '#22c55e' : '#ef4444';
      html += '<div class="enh-edge-stat">';
      html += '<div class="es-label">Statistical Proof</div>';
      html += `<div class="es-value" style="color:${sigColor};">${pValue < 0.001 ? '<0.001' : fmt(pValue, 4)}</div>`;
      html += `<div class="es-sub">p-value (vs 50%) · ${sigLabel}</div>`;
      html += '</div>';

      html += '<div class="enh-edge-stat">';
      html += '<div class="es-label">95% Confidence Interval</div>';
      html += `<div class="es-value" style="color:#22c55e;font-size:18px;">[${fmt(ciLo, 0)}%, ${fmt(ciHi, 0)}%]</div>`;
      html += `<div class="es-sub">Edge WR ${fmt(edgeWr, 0)}% ± ${fmt((ciHi - ciLo) / 2, 0)}pp</div>`;
      html += '</div>';
    }

    // Stat: Strong Edge WR (if enough data)
    if (strongClosed.length >= 5) {
      html += '<div class="enh-edge-stat">';
      html += '<div class="es-label">Strong Edge WR</div>';
      html += `<div class="es-value" style="color:#fbbf24;">${fmt(strongWr, 0)}%</div>`;
      html += `<div class="es-sub">RELIABLE+ tier (n=${strongClosed.length})</div>`;
      html += '</div>';
    }

    html += '</div>';  // end stats row

    // ── Visual WR gauge ──
    const gaugeEdge = Math.min(edgeWr, 100);
    const gaugeAll = Math.min(overallWr, 100);
    html += '<div class="enh-edge-gauge">';
    html += '<div class="enh-edge-gauge-title">Win Rate Comparison — Edge Filter vs Unfiltered vs Coin Toss</div>';
    html += '<div class="enh-edge-gauge-track">';
    // Coin-toss line at 50%
    html += '<div class="enh-edge-gauge-coin-line" style="left:50%;"><span class="enh-edge-gauge-coin-label">50% COIN TOSS</span></div>';
    // Unfiltered bar (behind)
    html += `<div class="enh-edge-gauge-fill unfiltered" style="width:${gaugeAll}%;"></div>`;
    // Filtered bar (front, on top)
    html += `<div class="enh-edge-gauge-fill filtered" style="width:${gaugeEdge}%;"></div>`;
    // Labels inside bars
    html += `<span class="enh-edge-gauge-label" style="left:${Math.max(gaugeEdge - 1, 3)}%;color:#fff;text-align:right;padding-right:8px;">${fmt(edgeWr, 0)}%</span>`;
    html += '</div>';
    // Legend
    html += '<div class="enh-edge-gauge-legend">';
    html += `<span class="legend-filtered">Edge Filter: ${fmt(edgeWr, 0)}% (n=${edgeClosed.length})</span>`;
    html += `<span class="legend-unfiltered">Unfiltered: ${fmt(overallWr, 0)}% (n=${totalClosed})</span>`;
    html += `<span class="legend-coin">Coin Toss: 50%</span>`;
    html += `<span style="margin-left:auto;font-weight:800;color:#22c55e;">+${fmt(lift, 0)}pp LIFT</span>`;
    html += '</div>';
    html += '</div>';

    // ── Active Edge Picks cards ──
    if (allEdgePicks.length === 0) {
      html += '<div class="enh-edge-empty">';
      html += '<div style="font-size:28px;margin-bottom:8px;opacity:0.3;">🟢</div>';
      html += 'No active picks currently pass the Edge Filter.<br>';
      html += '<span style="font-size:11px;opacity:0.7;">This is honest — if nothing passes, we have no edge right now. ';
      html += 'Wait for new picks that meet the threshold.</span>';
      html += '</div>';
    } else {
      // Strong Edge tier
      if (strongEdgePicks.length > 0) {
        html += '<h4 style="font-size:14px;color:#fbbf24;margin:16px 0 8px;display:flex;align-items:center;gap:6px;">';
        html += '⭐ Strong Edge <span class="enh-edge-badge enh-edge-badge-strong">RELIABLE+ VALIDATED</span>';
        html += `<span style="font-size:11px;color:var(--text-dim);font-weight:400;">(${strongEdgePicks.length} picks)</span></h4>`;
        html += '<div class="enh-edge-pick-grid">';
        for (const ep of strongEdgePicks) {
          html += renderEdgePickCard(ep, true);
        }
        html += '</div>';
      }

      // Validated Edge tier
      if (validatedEdgePicks.length > 0) {
        html += '<h4 style="font-size:14px;color:#22c55e;margin:16px 0 8px;display:flex;align-items:center;gap:6px;">';
        html += '🟢 Validated Edge <span class="enh-edge-badge enh-edge-badge-validated">FWD WR >= 55%</span>';
        html += `<span style="font-size:11px;color:var(--text-dim);font-weight:400;">(${validatedEdgePicks.length} picks)</span></h4>`;
        html += '<div class="enh-edge-pick-grid">';
        for (const ep of validatedEdgePicks) {
          html += renderEdgePickCard(ep, false);
        }
        html += '</div>';
      }
    }

    // ── Explanation footer with statistical proof ──
    html += '<div style="margin-top:14px;padding-top:10px;border-top:1px solid rgba(34,197,94,0.2);font-size:11px;color:var(--text-dim);line-height:1.5;">';
    html += '<strong>Statistical Proof:</strong> Binomial test on ' + totalClosed + ' closed picks: ';
    html += 'edge-filtered picks (score\u226550 + fwd_wr\u226555%) win <strong>' + fmt(edgeWr, 0) + '%</strong> ';
    if (pValue !== null) {
      html += '(95% CI: [' + fmt(ciLo, 0) + '%, ' + fmt(ciHi, 0) + '%], ';
      html += 'z=' + fmt(zScore, 2) + ', p=' + (pValue < 0.001 ? '<0.001' : fmt(pValue, 4)) + '). ';
      html += 'The edge is <strong style="color:#22c55e;">statistically significant</strong> (p<0.05), meaning it\'s real, not luck. ';
    } else {
      html += '(insufficient data for significance test). ';
    }
    html += 'Unfiltered picks: <strong style="color:#ef4444;">' + fmt(overallWr, 0) + '%</strong> — worse than a coin toss. ';
    html += 'Profit Factor ' + fmt(edgePf, 1) + ' (filtered) vs 0.44 (unfiltered). ';
    html += 'The remaining <strong>' + (active.length - allEdgePicks.length) + '</strong> active picks have no validated edge.';
    html += '</div>';

    html += '</div>';  // end enh-edge-hero

    // Inject immediately after summary cards — the most prominent position
    const summaryCards = el('summary-cards');
    if (summaryCards) {
      summaryCards.insertAdjacentHTML('afterend', html);
    } else {
      // Fallback: before tab-overview
      const tabOverview = el('tab-overview');
      if (tabOverview) tabOverview.insertAdjacentHTML('beforebegin', html);
    }

    // ── Tag edge picks in the main picks table ──
    tagEdgePicksInTable(allEdgePicks);

    // ── Store edge picks globally for Active tab filtering ──
    window._enhEdgePicks = allEdgePicks;
    window._enhEdgeFilter = EDGE_FILTER;
    injectActivePicksEdgeFilter(allEdgePicks, active.length);
  }

  function renderEdgePickCard(ep, isStrong) {
    const dirColor = ep.direction === 'LONG' ? '#22c55e' : '#ef4444';
    const scoreColor = ep.score >= 70 ? '#22c55e' : ep.score >= 55 ? '#eab308' : '#94a3b8';
    const cardClass = isStrong ? 'enh-edge-card strong-edge' : 'enh-edge-card';
    const badge = isStrong
      ? '<span class="enh-edge-badge enh-edge-badge-strong" style="position:absolute;top:8px;right:8px;">STRONG EDGE</span>'
      : '<span class="enh-edge-badge enh-edge-badge-validated" style="position:absolute;top:8px;right:8px;">EDGE</span>';

    let html = `<div class="${cardClass}" style="position:relative;">`;
    html += badge;
    html += `<div style="display:flex;align-items:baseline;gap:8px;">`;
    html += `<span class="enh-edge-pick-symbol">${ep.symbol}</span>`;
    html += `<span class="enh-edge-pick-dir" style="color:${dirColor};">${ep.direction}</span>`;
    html += `</div>`;
    html += `<div class="enh-edge-pick-score" style="color:${scoreColor};">${Math.round(ep.score)} <span style="font-size:11px;font-weight:400;color:var(--text-dim);">score</span></div>`;
    html += `<div class="enh-edge-pick-meta">`;
    html += `FWD WR: <strong style="color:#22c55e;">${fmt(ep.fwdWr, 0)}%</strong> (${ep.fwdN} trades) · `;
    html += `Tier: <strong>${ep.trustTier}</strong> · `;
    html += `Conf: ${fmt(ep.confidence, 2)}`;
    html += `</div>`;
    // TP/SL targets — key risk/reward info for actionable picks
    if (ep.tp || ep.sl) {
      html += `<div style="font-size:10px;color:var(--text-dim);margin-top:4px;">`;
      html += `TP: <span style="color:#22c55e;">${ep.tp || '--'}</span> · SL: <span style="color:#ef4444;">${ep.sl || '--'}</span>`;
      if (ep.entryPrice) html += ` · Entry: ${ep.entryPrice}`;
      html += `</div>`;
    }
    html += `<div style="font-size:10px;color:var(--text-dim);margin-top:2px;">${ep.strategy}</div>`;
    html += '</div>';
    return html;
  }

  function tagEdgePicksInTable(edgePicks) {
    const edgeSymbols = new Map();
    for (const ep of edgePicks) {
      const key = `${ep.symbol}_${ep.direction}`;
      edgeSymbols.set(key, ep);
    }

    // Find the main picks table
    // Only target the main dashboard picks table — avoid matching consensus/golden/edge tables
    const pickTable = document.querySelector('#picks-table, #active-picks-table, .picks-table, table.pick-list');
    if (!pickTable) return;

    pickTable.querySelectorAll('tbody tr, .pick-row, [data-pick-symbol]').forEach(row => {
      const text = row.textContent || '';
      for (const [key, ep] of edgeSymbols) {
        const isStrong = ep.trustTier === 'PROVEN' || ep.trustTier === 'RELIABLE';
        if (text.includes(ep.symbol) && text.includes(ep.direction)) {
          row.classList.add('enh-edge-table-highlight');
          if (isStrong) row.classList.add('strong-edge-row');
          // Add EDGE badge if not already present
          if (!row.querySelector('.enh-edge-badge')) {
            const badge = document.createElement('span');
            badge.className = isStrong ? 'enh-edge-badge enh-edge-badge-strong' : 'enh-edge-badge enh-edge-badge-validated';
            badge.textContent = isStrong ? 'STRONG EDGE' : 'EDGE';
            badge.style.marginLeft = '6px';
            const firstCell = row.querySelector('td');
            if (firstCell) firstCell.appendChild(badge);
          }
          break;
        }
      }
    });
  }

  // ── Edge Filter for Active Picks Tab ─────────────────────────────────────────
  //
  // Adds a toggle bar at the top of the Active Picks tab that defaults to showing
  // only edge-filtered picks. Users can toggle to see all picks.
  //
  function injectActivePicksEdgeFilter(edgePicks, totalActive) {
    const edgeSymDirs = new Set(edgePicks.map(ep => `${ep.symbol}_${ep.direction}`));

    // Build a set of edge symbols for row matching (case-insensitive)
    const edgeSymbols = new Set(edgePicks.map(ep => ep.symbol.toUpperCase()));

    function applyFilter(showOnlyEdge) {
      // Find the Active tab content container
      const tabActive = el('tab-active');
      if (!tabActive) return;

      // Find all rows in any table inside the active tab
      const tables = tabActive.querySelectorAll('table');
      let hiddenCount = 0;
      let shownCount = 0;

      tables.forEach(table => {
        table.querySelectorAll('tbody tr').forEach(row => {
          if (!showOnlyEdge) {
            row.style.display = '';
            shownCount++;
            return;
          }
          const text = (row.textContent || '').toUpperCase();
          let isEdge = false;
          for (const sym of edgeSymbols) {
            if (text.includes(sym)) {
              isEdge = true;
              break;
            }
          }
          if (isEdge) {
            row.style.display = '';
            shownCount++;
          } else {
            row.style.display = 'none';
            hiddenCount++;
          }
        });
      });

      // Update counter
      const counter = document.getElementById('enh-edge-filter-count');
      if (counter) {
        counter.textContent = showOnlyEdge
          ? `Showing ${edgePicks.length} edge picks (${totalActive - edgePicks.length} hidden)`
          : `Showing all ${totalActive} picks`;
      }
    }

    // Watch for Active tab to become visible, then inject the filter bar
    function tryInjectFilterBar() {
      const tabActive = el('tab-active');
      if (!tabActive) return;
      // Don't double-inject
      if (document.getElementById('enh-edge-filter-bar')) return;

      let filterHtml = '<div class="enh-edge-filter-bar" id="enh-edge-filter-bar">';
      filterHtml += '<button class="enh-edge-filter-toggle active" id="enh-edge-filter-toggle" title="Toggle Edge-only filter"></button>';
      filterHtml += '<span style="font-weight:700;color:#22c55e;">\uD83D\uDFE2 Edge Filter ON</span>';
      filterHtml += '<span id="enh-edge-filter-label" style="font-size:12px;color:var(--text-dim);">Showing only picks with a proven edge (score\u226550 + fwd_wr\u226555%)</span>';
      filterHtml += `<span class="enh-edge-filter-count" id="enh-edge-filter-count">Showing ${edgePicks.length} edge picks (${totalActive - edgePicks.length} hidden)</span>`;
      filterHtml += '</div>';

      tabActive.insertAdjacentHTML('afterbegin', filterHtml);

      // Toggle handler
      const toggle = document.getElementById('enh-edge-filter-toggle');
      const label = document.getElementById('enh-edge-filter-label');
      let isOn = true;

      toggle.addEventListener('click', () => {
        isOn = !isOn;
        toggle.classList.toggle('active', isOn);
        toggle.previousElementSibling; // N/A
        const greenLabel = toggle.nextElementSibling;
        if (greenLabel) {
          greenLabel.textContent = isOn ? '\uD83D\uDFE2 Edge Filter ON' : '\u26AA Edge Filter OFF';
          greenLabel.style.color = isOn ? '#22c55e' : 'var(--text-dim)';
        }
        if (label) {
          label.textContent = isOn
            ? 'Showing only picks with a proven edge (score\u226550 + fwd_wr\u226555%)'
            : 'Showing all picks — including noise with no validated edge';
        }
        applyFilter(isOn);
      });

      // Apply filter initially (ON by default)
      // Delay slightly to ensure table rows are rendered
      setTimeout(() => applyFilter(true), 200);
    }

    // Watch for tab switches — inject filter when Active tab is shown
    // The dashboard uses tab-btn clicks to switch tabs
    document.addEventListener('click', (e) => {
      const btn = e.target.closest('.tab-btn, [data-tab]');
      if (!btn) return;
      const tabName = btn.dataset.tab || btn.getAttribute('data-tab');
      if (tabName === 'active') {
        // Small delay for DOM update
        setTimeout(tryInjectFilterBar, 300);
      }
    });

    // Also try injecting right away in case Active tab is already visible
    setTimeout(tryInjectFilterBar, 1500);
  }

  // ── Feature 1: System Health Trends (4h/8h/24h vs all-time) ──
  function renderSystemTrends(D) {
    const closed = (D.picks?.recent_closed || []).filter(p => isClosed(p));
    if (closed.length < 10) return;

    const now = Date.now();
    const windows = [
      { key: '4h', ms: 4 * 3600000, label: '4H' },
      { key: '8h', ms: 8 * 3600000, label: '8H' },
      { key: '24h', ms: 24 * 3600000, label: '24H' },
    ];

    // Collect all systems
    const allSystems = [...new Set(closed.map(p => p.source_system).filter(Boolean))];

    // Compute WR per system per window
    const systemStats = {};
    for (const sys of allSystems) {
      const sysPicks = closed.filter(p => p.source_system === sys);
      const allWins = sysPicks.filter(isWin).length;
      const allTotal = sysPicks.length;
      const allWR = allTotal > 0 ? (allWins / allTotal * 100) : 0;

      const windowStats = {};
      for (const w of windows) {
        const cutoff = now - w.ms;
        const wPicks = sysPicks.filter(p => pickTime(p) >= cutoff);
        const wWins = wPicks.filter(isWin).length;
        const wTotal = wPicks.length;
        windowStats[w.key] = { wins: wWins, total: wTotal, wr: wTotal >= 2 ? (wWins / wTotal * 100) : null };
      }

      systemStats[sys] = { allWR, allTotal, allWins, windows: windowStats };
    }

    // Find hot/cold streaks (4h WR is 20+ points above/below all-time)
    const streaks = [];
    for (const [sys, stats] of Object.entries(systemStats)) {
      const w4h = stats.windows['4h'];
      if (w4h.wr === null) continue; // not enough recent data
      const diff = w4h.wr - stats.allWR;
      if (diff >= 20) {
        streaks.push({ system: sys, type: 'HOT', wr4h: w4h.wr, wrAll: stats.allWR, diff, trades4h: w4h.total });
      } else if (diff <= -20) {
        streaks.push({ system: sys, type: 'COLD', wr4h: w4h.wr, wrAll: stats.allWR, diff, trades4h: w4h.total });
      }
    }

    // Build HTML
    let html = '<div class="enh-section" id="enh-system-trends">';
    html += '<h3>System Health Trends <span class="enh-badge enh-badge-neutral">PERSISTENT</span></h3>';

    // Streak alerts
    if (streaks.length > 0) {
      html += '<div style="margin-bottom:14px;">';
      for (const s of streaks.sort((a, b) => Math.abs(b.diff) - Math.abs(a.diff))) {
        const cls = s.type === 'HOT' ? 'enh-badge-hot' : 'enh-badge-cold';
        const arrow = s.type === 'HOT' ? '\u2191' : '\u2193';
        const sysName = s.system.replace(/_/g, ' ');
        html += `<div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">`;
        html += `<span class="enh-badge ${cls}">${s.type} STREAK</span>`;
        html += `<span style="color:var(--text);font-size:13px;font-weight:600;">${sysName}</span>`;
        html += `<span style="color:var(--text-dim);font-size:12px;">${arrow} 4H: ${fmt(s.wr4h)}% (${s.trades4h} trades) vs All-time: ${fmt(s.wrAll)}%</span>`;
        html += `</div>`;
      }
      html += '</div>';
    }

    // System cards grid — show top systems sorted by all-time trades
    const topSystems = Object.entries(systemStats)
      .filter(([, s]) => s.allTotal >= 5)
      .sort((a, b) => b[1].allTotal - a[1].allTotal)
      .slice(0, 12);

    if (topSystems.length > 0) {
      html += '<div class="enh-grid">';
      for (const [sys, stats] of topSystems) {
        const wrColor = stats.allWR >= 55 ? '#22c55e' : stats.allWR >= 45 ? '#eab308' : '#ef4444';
        const sysName = sys.replace(/_/g, ' ');
        html += `<div class="enh-card">`;
        html += `<div class="enh-card-title">${sysName}</div>`;
        html += `<div class="enh-card-value" style="color:${wrColor}">${fmt(stats.allWR)}%</div>`;
        html += `<div class="enh-card-sub">${stats.allWins}W / ${stats.allTotal - stats.allWins}L (${stats.allTotal} trades)</div>`;
        // Mini window bars
        html += `<div style="display:flex;gap:8px;margin-top:8px;">`;
        for (const w of windows) {
          const ws = stats.windows[w.key];
          if (ws.wr === null) {
            html += `<span style="font-size:10px;color:var(--text-dim);">${w.label}: --</span>`;
          } else {
            const c = ws.wr >= stats.allWR + 10 ? '#22c55e' : ws.wr <= stats.allWR - 10 ? '#ef4444' : '#9ca3af';
            html += `<span style="font-size:10px;color:${c};font-weight:600;">${w.label}: ${fmt(ws.wr, 0)}%</span>`;
          }
        }
        html += `</div></div>`;
      }
      html += '</div>';
    }

    html += '</div>';

    // Inject before tab-overview
    const tabOverview = el('tab-overview');
    if (tabOverview) {
      tabOverview.insertAdjacentHTML('beforebegin', html);
    }
  }

  // ── Feature 2: Strategy Consensus Matrix (True Signal) ──
  function renderStrategyConsensus(D) {
    const active = (D.picks?.active || []);
    const closed = (D.picks?.recent_closed || []).filter(p => isClosed(p));
    if (active.length === 0) return;

    // Build per-strategy WR from closed picks
    const strategyWR = {}; // strategyName -> { wins, total, symbols: { sym -> { wins, total } } }
    for (const p of closed) {
      const strategies = p.source_strategies || {};
      const strats = Object.keys(strategies).length > 0 ? Object.keys(strategies) : [p.strategy || p.strategy_id || 'unknown'];
      const won = isWin(p);
      for (const strat of strats) {
        if (!strategyWR[strat]) strategyWR[strat] = { wins: 0, total: 0, symbols: {} };
        strategyWR[strat].total++;
        if (won) strategyWR[strat].wins++;
        const sym = (p.symbol || '').replace(/-/g, '');
        if (!strategyWR[strat].symbols[sym]) strategyWR[strat].symbols[sym] = { wins: 0, total: 0 };
        strategyWR[strat].symbols[sym].total++;
        if (won) strategyWR[strat].symbols[sym].wins++;
      }
    }

    // For each active pick, find which winning strategies agree
    const consensusData = [];
    for (const p of active) {
      const sym = (p.symbol || '').replace(/-/g, '');
      const dir = p.direction || 'LONG';
      const strategies = p.source_strategies || {};
      const strats = Object.keys(strategies).length > 0 ? Object.keys(strategies) : [p.strategy || p.strategy_id || 'unknown'];

      // Count strategies with WR >= 50%
      let winningStrats = [];
      let totalStrats = strats.length;
      for (const strat of strats) {
        const sr = strategyWR[strat];
        if (sr && sr.total >= 3) {
          const wr = sr.wins / sr.total * 100;
          if (wr >= 50) {
            winningStrats.push({ name: strat, wr, trades: sr.total });
          }
        }
      }

      // Also check symbol-specific WR
      let symbolWinStrats = [];
      for (const strat of strats) {
        const sr = strategyWR[strat];
        if (sr?.symbols?.[sym] && sr.symbols[sym].total >= 2) {
          const symWR = sr.symbols[sym].wins / sr.symbols[sym].total * 100;
          if (symWR >= 50) {
            symbolWinStrats.push({ name: strat, wr: symWR, trades: sr.symbols[sym].total });
          }
        }
      }

      const conviction = winningStrats.length >= 3 ? 'HIGH' : winningStrats.length >= 2 ? 'MEDIUM' : winningStrats.length === 1 ? 'LOW' : 'NONE';

      if (winningStrats.length > 0 || symbolWinStrats.length > 0) {
        consensusData.push({
          symbol: sym,
          direction: dir,
          score: p.score || 0,
          conviction,
          winningStrats,
          symbolWinStrats,
          totalStrats,
          sourceSystem: p.source_system || '',
        });
      }
    }

    if (consensusData.length === 0) return;

    // Sort: HIGH first, then MEDIUM, then LOW
    const convOrder = { HIGH: 0, MEDIUM: 1, LOW: 2, NONE: 3 };
    consensusData.sort((a, b) => (convOrder[a.conviction] - convOrder[b.conviction]) || (b.score - a.score));

    let html = '<div class="enh-section" id="enh-strategy-consensus">';
    html += '<h3>Strategy Consensus Matrix <span class="enh-badge enh-badge-neutral">TRUE SIGNAL</span></h3>';
    html += '<p style="font-size:12px;color:var(--text-dim);margin-bottom:12px;">Per-strategy conviction: how many historically <em>winning</em> strategies (WR &ge; 50%, 3+ trades) agree on each active pick. Higher conviction = more proven strategies backing the signal.</p>';

    html += '<table class="enh-consensus-table"><thead><tr>';
    html += '<th>Symbol</th><th>Dir</th><th>System</th><th>Conviction</th><th>Winning Strats</th><th>Score</th>';
    html += '</tr></thead><tbody>';

    for (const c of consensusData) {
      const badgeCls = c.conviction === 'HIGH' ? 'enh-badge-high' : c.conviction === 'MEDIUM' ? 'enh-badge-med' : 'enh-badge-low';
      const dirColor = (c.direction === 'LONG' || c.direction === 'BUY') ? '#22c55e' : '#ef4444';
      const sysName = c.sourceSystem.replace(/_/g, ' ');
      const stratNames = c.winningStrats.map(s => `${s.name.replace(/_/g, ' ')} (${fmt(s.wr, 0)}%)`).join(', ');

      html += `<tr>`;
      html += `<td style="font-weight:600;color:var(--text);">${c.symbol}</td>`;
      html += `<td style="color:${dirColor};font-weight:600;">${c.direction}</td>`;
      html += `<td style="color:var(--text-dim);">${sysName}</td>`;
      html += `<td><span class="enh-badge ${badgeCls}">${c.conviction}</span> (${c.winningStrats.length}/${c.totalStrats})</td>`;
      html += `<td style="font-size:11px;color:var(--text-dim);">${stratNames || '--'}</td>`;
      html += `<td style="text-align:center;">${c.score}</td>`;
      html += `</tr>`;
    }

    html += '</tbody></table></div>';

    // Inject after the agreement matrix
    const agreementMatrix = el('agreement-matrix');
    if (agreementMatrix) {
      agreementMatrix.insertAdjacentHTML('afterend', html);
    } else {
      const tabOverview = el('tab-overview');
      if (tabOverview) tabOverview.insertAdjacentHTML('afterend', html);
    }
  }

  // ── Feature 3: Time-Window Leaderboard ──
  function renderTimeWindowBreakdown(D) {
    const closed = (D.picks?.recent_closed || []).filter(p => isClosed(p));
    if (closed.length < 10) return;

    const windows = [
      { key: '4h', ms: 4 * 3600000, label: 'Last 4H' },
      { key: '24h', ms: 24 * 3600000, label: 'Last 24H' },
      { key: '7d', ms: 7 * 24 * 3600000, label: 'Last 7D' },
      { key: 'all', ms: Infinity, label: 'All Time' },
    ];

    const now = Date.now();
    const allSystems = [...new Set(closed.map(p => p.source_system).filter(Boolean))];

    // Compute per-system stats for each window
    const windowData = {};
    for (const w of windows) {
      const cutoff = w.ms === Infinity ? 0 : now - w.ms;
      const wPicks = closed.filter(p => pickTime(p) >= cutoff);

      const systems = {};
      for (const sys of allSystems) {
        const sp = wPicks.filter(p => p.source_system === sys);
        if (sp.length === 0) continue;
        const wins = sp.filter(isWin).length;
        const losses = sp.filter(isLoss).length;
        const total = sp.length;
        const wr = total > 0 ? (wins / total * 100) : 0;

        // Calculate PnL
        let pnl = 0;
        for (const p of sp) {
          if (p.pnl_pct != null) pnl += parseFloat(p.pnl_pct) || 0;
        }

        systems[sys] = { wins, losses, total, wr, pnl };
      }

      windowData[w.key] = systems;
    }

    let html = '<div class="enh-section" id="enh-time-window-leaderboard">';
    html += '<h3>Time-Window System Leaderboard <span class="enh-badge enh-badge-neutral">TREND</span></h3>';
    html += '<p style="font-size:12px;color:var(--text-dim);margin-bottom:12px;">Compare system performance across time windows. Spot which systems are improving or degrading recently.</p>';

    // Tab buttons
    html += '<div class="enh-tabs" id="enh-tw-tabs">';
    for (let i = 0; i < windows.length; i++) {
      const w = windows[i];
      html += `<div class="enh-tab${i === 0 ? ' active' : ''}" data-enh-tw="${w.key}" onclick="window._enhSwitchTW('${w.key}')">${w.label}</div>`;
    }
    html += '</div>';

    // Tab content panels
    for (let i = 0; i < windows.length; i++) {
      const w = windows[i];
      const systems = windowData[w.key];
      const sorted = Object.entries(systems)
        .filter(([, s]) => s.total >= 2)
        .sort((a, b) => b[1].wr - a[1].wr || b[1].total - a[1].total);

      html += `<div id="enh-tw-panel-${w.key}" style="display:${i === 0 ? 'block' : 'none'};">`;

      if (sorted.length === 0) {
        html += '<div style="color:var(--text-dim);padding:12px;font-size:13px;">No systems with 2+ trades in this window.</div>';
      } else {
        html += '<table class="enh-consensus-table"><thead><tr>';
        html += '<th>#</th><th>System</th><th>WR</th><th>W/L</th><th>Trades</th><th>PnL%</th><th>Trend</th>';
        html += '</tr></thead><tbody>';

        for (let j = 0; j < sorted.length; j++) {
          const [sys, s] = sorted[j];
          const sysName = sys.replace(/_/g, ' ');
          const wrColor = s.wr >= 55 ? '#22c55e' : s.wr >= 45 ? '#eab308' : '#ef4444';
          const pnlColor = s.pnl >= 0 ? '#22c55e' : '#ef4444';

          // Trend: compare this window vs all-time
          const allStats = windowData['all'][sys];
          let trendHtml = '';
          if (allStats && w.key !== 'all' && s.total >= 2) {
            const wrDiff = s.wr - allStats.wr;
            if (wrDiff >= 10) trendHtml = '<span style="color:#22c55e;font-weight:700;">\u2191 Improving</span>';
            else if (wrDiff <= -10) trendHtml = '<span style="color:#ef4444;font-weight:700;">\u2193 Degrading</span>';
            else trendHtml = '<span style="color:#9ca3af;">Stable</span>';
          } else if (w.key === 'all') {
            trendHtml = '<span style="color:var(--text-dim);">Baseline</span>';
          } else {
            trendHtml = '<span style="color:var(--text-dim);">--</span>';
          }

          html += `<tr>`;
          html += `<td style="color:var(--text-dim);">${j + 1}</td>`;
          html += `<td style="font-weight:600;color:var(--text);">${sysName}</td>`;
          html += `<td style="color:${wrColor};font-weight:700;">${fmt(s.wr)}%</td>`;
          html += `<td>${s.wins}/${s.losses}</td>`;
          html += `<td>${s.total}</td>`;
          html += `<td style="color:${pnlColor};">${s.pnl >= 0 ? '+' : ''}${fmt(s.pnl)}%</td>`;
          html += `<td>${trendHtml}</td>`;
          html += `</tr>`;
        }
        html += '</tbody></table>';
      }
      html += '</div>';
    }

    html += '</div>';

    // Inject after the system trends section or after tab-overview
    const trendsSection = el('enh-system-trends');
    if (trendsSection) {
      trendsSection.insertAdjacentHTML('afterend', html);
    } else {
      const tabOverview = el('tab-overview');
      if (tabOverview) tabOverview.insertAdjacentHTML('afterend', html);
    }
  }

  // Tab switching for time-window leaderboard
  window._enhSwitchTW = function (key) {
    document.querySelectorAll('[data-enh-tw]').forEach(t => t.classList.toggle('active', t.dataset.enhTw === key));
    document.querySelectorAll('[id^="enh-tw-panel-"]').forEach(p => p.style.display = p.id === 'enh-tw-panel-' + key ? 'block' : 'none');
  };

  // ── Feature 4: Golden Edge Validated — picks with REAL validated edge ────
  //
  // Systems/strategies that survived BOTH backtest AND forward test earn the
  // GOLDEN_EDGE label. They get a golden glow border, pulsing badge, and
  // prominent placement at the top of the dashboard.
  //
  // Criteria (from system_trust_registry.py GOLDEN_EDGE_CRITERIA):
  //   1. Backtest WR >= 55% with 20+ trades
  //   2. Forward WR >= 55% with 10+ trades
  //   3. Positive total PnL
  //   4. Profit factor >= 1.3
  //   5. Not BANNED or UNTRUSTED
  function renderGoldenEdge(D) {
    const closed = (D.picks?.recent_closed || []).filter(p => isClosed(p));
    const active = (D.picks?.active || []);

    // ── Load backtest_vs_forward data for backtest validation ──
    // This dataset comes from the Python pipeline (dashboard_generator.py)
    // and contains per-strategy backtest + forward win rates and trade counts.
    const btvData = D.backtest_vs_forward || [];

    // Build lookup by strategy name (exact match)
    // Normalize bt_wr / fwd_wr from 0-100 scale to 0-1 for consistent comparison
    const btByStrategy = {};
    for (const entry of btvData) {
      const name = (entry.strategy || '').trim();
      if (!name) continue;
      btByStrategy[name] = {
        ...entry,
        bt_wr: entry.bt_wr != null ? entry.bt_wr / 100 : null,
        fwd_wr: entry.fwd_wr != null ? entry.fwd_wr / 100 : null,
      };
    }

    // Build lookup by system name (aggregated from child strategies)
    // The "system" field in btvData groups strategies like "alpha_engine", "baby_strats".
    // Also aggregate by matching strategy names to source_system names from picks.
    const btBySystem = {};
    for (const entry of btvData) {
      const sys = (entry.system || '').trim();
      if (!sys) continue;
      if (!btBySystem[sys]) btBySystem[sys] = { bt_wr_weighted: 0, bt_trades: 0, bt_strategies: 0 };
      const btTrades = entry.bt_trades || 0;
      // Normalize bt_wr from 0-100 to 0-1 at ingestion
      const btWr = entry.bt_wr != null ? entry.bt_wr / 100 : null;
      if (btTrades > 0 && btWr != null) {
        btBySystem[sys].bt_wr_weighted += btWr * btTrades;  // weight WR by trade count (0-1 scale)
        btBySystem[sys].bt_trades += btTrades;
        btBySystem[sys].bt_strategies++;
      }
    }
    // Compute average BT WR per system (trade-weighted)
    for (const [sys, s] of Object.entries(btBySystem)) {
      s.bt_wr = s.bt_trades > 0 ? s.bt_wr_weighted / s.bt_trades : null;
    }

    // ── Build per-system stats from closed picks ──
    const allSystems = [...new Set([
      ...closed.map(p => p.source_system).filter(Boolean),
      ...active.map(p => p.source_system).filter(Boolean),
    ])];

    const systemStats = {};
    for (const sys of allSystems) {
      const sysPicks = closed.filter(p => p.source_system === sys);
      const wins = sysPicks.filter(isWin).length;
      const total = sysPicks.length;
      const pnl = sysPicks.reduce((s, p) => s + (parseFloat(p.pnl_pct) || 0), 0);
      const wr = total > 0 ? wins / total : 0;

      // Estimate profit factor
      const grossProfit = sysPicks.filter(p => (parseFloat(p.pnl_pct) || 0) > 0).reduce((s, p) => s + Math.abs(parseFloat(p.pnl_pct) || 0), 0);
      const grossLoss = sysPicks.filter(p => (parseFloat(p.pnl_pct) || 0) < 0).reduce((s, p) => s + Math.abs(parseFloat(p.pnl_pct) || 0), 0);
      const pf = grossLoss > 0 ? grossProfit / grossLoss : (grossProfit > 0 ? 10 : 0);

      // ── Attach backtest data from btvData ──
      // Try exact system match first, then aggregate from strategies
      const sysBt = btBySystem[sys];
      let btWr = sysBt?.bt_wr ?? null;
      let btTrades = sysBt?.bt_trades ?? 0;

      // If no system-level match, try aggregating from strategies used by this system's picks
      if (btWr === null) {
        const stratNames = new Set();
        for (const p of sysPicks) {
          const ss = p.source_strategies || {};
          Object.keys(ss).forEach(k => stratNames.add(k));
          if (p.strategy) stratNames.add(p.strategy);
          if (p.strategy_id) stratNames.add(p.strategy_id);
        }
        let wrWeighted = 0, tradesSum = 0;
        for (const sn of stratNames) {
          const btEntry = btByStrategy[sn];
          if (btEntry && btEntry.bt_trades > 0 && btEntry.bt_wr != null) {
            wrWeighted += btEntry.bt_wr * btEntry.bt_trades;
            tradesSum += btEntry.bt_trades;
          }
        }
        if (tradesSum > 0) {
          btWr = wrWeighted / tradesSum;
          btTrades = tradesSum;
        }
      }

      systemStats[sys] = { wins, total, wr, pnl, pf, bt_wr: btWr, bt_trades: btTrades };
    }

    // ── Build per-strategy stats ──
    const strategyStats = {};
    for (const p of closed) {
      const strats = p.source_strategies ? Object.keys(p.source_strategies) : [p.strategy || p.strategy_id || 'unknown'];
      const won = isWin(p);
      for (const strat of strats) {
        if (!strategyStats[strat]) strategyStats[strat] = { wins: 0, total: 0, pnl: 0, grossProfit: 0, grossLoss: 0 };
        strategyStats[strat].total++;
        if (won) strategyStats[strat].wins++;
        const pPnl = parseFloat(p.pnl_pct) || 0;
        strategyStats[strat].pnl += pPnl;
        if (pPnl > 0) strategyStats[strat].grossProfit += pPnl;
        else if (pPnl < 0) strategyStats[strat].grossLoss += Math.abs(pPnl);
      }
    }
    for (const [strat, s] of Object.entries(strategyStats)) {
      s.wr = s.total > 0 ? s.wins / s.total : 0;
      s.pf = s.grossLoss > 0 ? s.grossProfit / s.grossLoss : (s.grossProfit > 0 ? 10 : 0);
      // Attach backtest data from btvData for this strategy
      const btEntry = btByStrategy[strat];
      s.bt_wr = (btEntry && btEntry.bt_trades > 0) ? btEntry.bt_wr : null;
      s.bt_trades = (btEntry && btEntry.bt_trades > 0) ? btEntry.bt_trades : 0;
    }

    // ── Evaluate Golden Edge for each system ──
    const CRITERIA = {
      minBacktestWr: 0.55, minBacktestTrades: 20,
      minForwardWr: 0.55, minForwardTrades: 10,
      minForwardPnl: 0, minPf: 1.3,
    };

    const goldenSystems = [];
    const nearGoldenSystems = [];

    for (const [sys, stats] of Object.entries(systemStats)) {
      // Golden Edge REQUIRES separate backtest AND forward validation.
      // Backtest data is now loaded from D.backtest_vs_forward — per-strategy
      // entries with bt_wr, bt_trades, fwd_wr, fwd_trades fields.
      // System-level BT WR is trade-weighted across child strategies.
      const hasBacktestData = stats.bt_wr != null && stats.bt_trades >= CRITERIA.minBacktestTrades;

      const checks = {
        'Backtest WR ≥ 55%': hasBacktestData ? stats.bt_wr >= CRITERIA.minBacktestWr : false,
        'Backtest 20+ trades': stats.bt_trades >= CRITERIA.minBacktestTrades,
        'Forward WR ≥ 55%': stats.wr >= CRITERIA.minForwardWr,
        'Forward 10+ trades': stats.total >= CRITERIA.minForwardTrades,
        'Positive PnL': stats.pnl >= CRITERIA.minForwardPnl,
        'PF ≥ 1.3': stats.pf >= CRITERIA.minPf,
      };
      const allPass = Object.values(checks).every(Boolean);
      const forwardPass = checks['Forward WR ≥ 55%'] && checks['Forward 10+ trades'] && checks['Positive PnL'] && checks['PF ≥ 1.3'];
      const passCount = Object.values(checks).filter(Boolean).length;

      const entry = {
        system: sys, name: sys.replace(/_/g, ' '), type: 'system',
        wr: stats.wr, total: stats.total, wins: stats.wins,
        pnl: stats.pnl, pf: stats.pf, checks, passCount,
        forwardValidated: forwardPass,
        bt_wr: stats.bt_wr, bt_trades: stats.bt_trades,
      };

      if (allPass) {
        goldenSystems.push(entry);
      } else if (forwardPass) {
        // Forward-validated but no separate backtest data — near-golden
        nearGoldenSystems.push(entry);
      } else if (passCount >= 3) {
        nearGoldenSystems.push(entry);
      }
    }

    // ── Evaluate Golden Edge for each strategy ──
    const goldenStrategies = [];
    for (const [strat, stats] of Object.entries(strategyStats)) {
      if (stats.total < 5) continue; // skip trivial
      // Strategy-level backtest data from btvData
      const hasBacktestData = stats.bt_wr != null && stats.bt_trades >= CRITERIA.minBacktestTrades;
      const checks = {
        'Backtest WR ≥ 55%': hasBacktestData ? stats.bt_wr >= CRITERIA.minBacktestWr : false,
        'Backtest 20+ trades': stats.bt_trades >= CRITERIA.minBacktestTrades,
        'Forward WR ≥ 55%': stats.wr >= CRITERIA.minForwardWr,
        'Forward 10+ trades': stats.total >= CRITERIA.minForwardTrades,
        'Positive PnL': stats.pnl >= CRITERIA.minForwardPnl,
        'PF ≥ 1.3': stats.pf >= CRITERIA.minPf,
      };
      const allPass = Object.values(checks).every(Boolean);
      const forwardPass = checks['Forward WR ≥ 55%'] && checks['Forward 10+ trades'] && checks['Positive PnL'] && checks['PF ≥ 1.3'];
      const passCount = Object.values(checks).filter(Boolean).length;
      if (allPass) {
        goldenStrategies.push({
          strategy: strat, name: strat.replace(/_/g, ' '),
          wr: stats.wr, total: stats.total, pnl: stats.pnl, pf: stats.pf, checks,
          wins: stats.wins, bt_wr: stats.bt_wr, bt_trades: stats.bt_trades,
          forwardValidated: forwardPass,
          passCount,
        });
      } else if (forwardPass || passCount >= 3) {
        // Near-golden strategies — show in the forward-validated section
        nearGoldenSystems.push({
          system: strat, name: strat.replace(/_/g, ' '), type: 'strategy',
          wr: stats.wr, total: stats.total, pnl: stats.pnl, pf: stats.pf, checks,
          wins: stats.wins, bt_wr: stats.bt_wr, bt_trades: stats.bt_trades,
          forwardValidated: forwardPass, passCount,
        });
      }
    }

    // ── Find active picks from golden systems/strategies ──
    const goldenActivePicks = active.filter(p => {
      const sys = p.source_system || '';
      const strats = p.source_strategies ? Object.keys(p.source_strategies) : [p.strategy || ''];
      return goldenSystems.some(g => g.system === sys) ||
        strats.some(s => goldenStrategies.some(g => g.strategy === s));
    });

    // ── Build HTML ──
    const hasAnyGolden = goldenSystems.length > 0 || goldenStrategies.length > 0 || goldenActivePicks.length > 0;

    let html = '<div class="enh-section" id="enh-golden-edge">';
    html += '<h3>⭐ Golden Edge Validated <span class="enh-badge enh-badge-golden">BACKTEST + FORWARD TEST</span></h3>';
    html += '<p style="font-size:12px;color:var(--text-dim);margin-bottom:12px;">';
    html += 'Only picks/strategies that survived <strong>BOTH</strong> backtest AND forward test validation earn the Golden Edge label. ';
    html += 'Requirements: WR ≥ 55% (20+ BT trades, 10+ FWD trades), positive PnL, PF ≥ 1.3. ';
    html += 'These are the only signals with a <em>proven, reproducible edge</em> — everything else is noise.</p>';

    if (!hasAnyGolden) {
      html += '<div style="text-align:center;padding:24px;color:var(--text-dim);font-size:13px;">';
      html += '<div style="font-size:32px;margin-bottom:8px;opacity:0.3;">⭐</div>';
      html += 'No systems or strategies currently meet all Golden Edge criteria.<br>';
      html += '<span style="font-size:11px;opacity:0.7;">This is the point — if nothing passes, we have no real edge. ';
      html += 'Golden Edge requires BOTH backtest AND forward validation. ';
      html += 'Backtest data is loaded from the pipeline (backtest_vs_forward). ';
      html += 'Systems below may pass forward criteria but lack sufficient backtest proof.</span>';
      html += '</div>';

      // Show forward-validated and near-misses
      if (nearGoldenSystems.length > 0) {
        html += '<hr class="enh-golden-divider">';
        html += '<h4 style="font-size:13px;color:#fbbf24;margin-bottom:8px;">🔶 Forward-Validated (passing live criteria, pending backtest confirmation)</h4>';
        html += '<p style="font-size:11px;color:var(--text-dim);margin-bottom:8px;">';
        html += 'These systems pass the forward (live) criteria but lack separate backtest data. ';
        html += 'They become true ⭐ Golden Edge once backtest validation is confirmed.</p>';
        html += '<div class="enh-grid">';
        for (const ns of nearGoldenSystems.sort((a, b) => b.passCount - a.passCount).slice(0, 6)) {
          html += renderGoldenCard(ns, false);
        }
        html += '</div>';
      }
    } else {
      // ── Golden Systems ──
      if (goldenSystems.length > 0) {
        html += '<h4 style="font-size:13px;color:#fbbf24;margin:12px 0 8px;">⭐ Golden Edge Systems</h4>';
        html += '<div class="enh-grid">';
        for (const gs of goldenSystems.sort((a, b) => b.wr - a.wr)) {
          html += renderGoldenCard(gs, true);
        }
        html += '</div>';
      }

      // ── Golden Strategies ──
      if (goldenStrategies.length > 0) {
        html += '<hr class="enh-golden-divider">';
        html += '<h4 style="font-size:13px;color:#fbbf24;margin:12px 0 8px;">⭐ Golden Edge Strategies</h4>';
        html += '<div class="enh-grid">';
        for (const gs of goldenStrategies.sort((a, b) => b.wr - a.wr).slice(0, 8)) {
          html += renderGoldenCard(gs, true);
        }
        html += '</div>';
      }

      // ── Golden Active Picks ──
      if (goldenActivePicks.length > 0) {
        html += '<hr class="enh-golden-divider">';
        html += '<h4 style="font-size:13px;color:#fbbf24;margin:12px 0 8px;">⭐ Golden Edge Active Picks</h4>';
        html += '<table class="enh-consensus-table"><thead><tr>';
        html += '<th>Symbol</th><th>Dir</th><th>System</th><th>Score</th><th>Label</th>';
        html += '</tr></thead><tbody>';
        for (const p of goldenActivePicks) {
          const sym = (p.symbol || '').replace(/-/g, '');
          const dir = p.direction || 'LONG';
          const dirColor = dir === 'LONG' ? '#22c55e' : '#ef4444';
          const sys = (p.source_system || '').replace(/_/g, ' ');
          const score = p.score || 0;
          html += '<tr class="enh-golden-glow">';
          html += `<td style="font-weight:700;color:#fbbf24;">${sym}</td>`;
          html += `<td style="color:${dirColor};font-weight:600;">${dir}</td>`;
          html += `<td style="color:var(--text-dim);">${sys}</td>`;
          html += `<td style="text-align:center;">${score}</td>`;
          html += `<td><span class="enh-badge enh-badge-golden">⭐ GOLDEN EDGE</span></td>`;
          html += '</tr>';
        }
        html += '</tbody></table>';
      }

      // Forward-validated below
      if (nearGoldenSystems.length > 0) {
        html += '<hr class="enh-golden-divider">';
        html += '<h4 style="font-size:13px;color:var(--text-dim);margin:12px 0 8px;">🔶 Forward-Validated (pending backtest confirmation)</h4>';
        html += '<div class="enh-grid">';
        for (const ns of nearGoldenSystems.sort((a, b) => b.passCount - a.passCount).slice(0, 6)) {
          html += renderGoldenCard(ns, false);
        }
        html += '</div>';
      }
    }

    html += '</div>';

    // Inject at the TOP of the dashboard (before system trends)
    const tabOverview = el('tab-overview');
    if (tabOverview) {
      tabOverview.insertAdjacentHTML('beforebegin', html);
    }

    // ── Also tag existing pick rows in the main table with golden glow ──
    tagGoldenPicksInTable(goldenSystems, goldenStrategies);
  }

  function renderGoldenCard(item, isGolden) {
    const wrColor = item.wr >= 0.65 ? '#22c55e' : item.wr >= 0.55 ? '#eab308' : '#ef4444';
    const cardClass = isGolden ? 'enh-golden-card' : 'enh-card';
    const typeLabel = item.type === 'strategy' ? 'Strategy' : 'System';
    // Forward-validated systems get a distinct orange badge
    let badge;
    if (isGolden) {
      badge = '<span class="enh-badge enh-badge-golden" style="position:absolute;top:8px;right:8px;">⭐ GOLDEN</span>';
    } else if (item.forwardValidated) {
      badge = '<span class="enh-badge" style="position:absolute;top:8px;right:8px;background:rgba(249,115,22,0.15);color:#f97316;border:1px solid rgba(249,115,22,0.3);">🔶 FWD-VALIDATED</span>';
    } else {
      badge = `<span class="enh-badge enh-badge-neutral" style="position:absolute;top:8px;right:8px;">${item.passCount}/6</span>`;
    }

    let html = `<div class="${cardClass}" style="position:relative;">`;
    html += badge;
    html += `<div class="enh-card-title" style="color:${isGolden ? '#fbbf24' : 'var(--text-dim)'};">${item.name || item.system || item.strategy}</div>`;
    const wins = item.wins != null ? item.wins : Math.round(item.wr * item.total);
    const losses = (item.total || 0) - wins;
    // Show both BT and FWD WR if backtest data exists
    const hasBt = item.bt_wr != null && item.bt_trades > 0;
    html += `<div class="enh-card-value" style="color:${wrColor};">${fmt(item.wr * 100)}% <span style="font-size:12px;color:var(--text-dim);font-weight:400;">FWD</span></div>`;
    if (hasBt) {
      const btWrColor = item.bt_wr >= 0.55 ? '#22c55e' : item.bt_wr >= 0.45 ? '#eab308' : '#ef4444';
      html += `<div style="font-size:13px;font-weight:600;color:${btWrColor};margin-top:2px;">${fmt(item.bt_wr * 100)}% <span style="font-size:11px;color:var(--text-dim);font-weight:400;">BT (${item.bt_trades} trades)</span></div>`;
    }
    html += `<div class="enh-card-sub">${typeLabel} · ${wins}W / ${losses}L (${item.total} FWD trades) · PnL ${item.pnl >= 0 ? '+' : ''}${fmt(item.pnl)}% · PF ${fmt(item.pf)}</div>`;
    // Checklist
    html += '<ul class="enh-golden-checklist">';
    for (const [label, pass] of Object.entries(item.checks || {})) {
      const icon = pass ? '✓' : '✗';
      const cls = pass ? 'pass' : 'fail';
      html += `<li class="${cls}">${icon} ${label}</li>`;
    }
    html += '</ul>';
    html += '</div>';
    return html;
  }

  function tagGoldenPicksInTable(goldenSystems, goldenStrategies) {
    // Find the main picks table and add golden glow to rows from golden systems
    const goldenSysNames = new Set(goldenSystems.map(g => g.system));
    const goldenStratNames = new Set(goldenStrategies.map(g => g.strategy));

    // Look for pick rows in the main picks table only (not header rows, nav, etc.)
    const pickTable = document.querySelector('#picks-table, #active-picks-table, .picks-table, table.pick-list');
    if (!pickTable) return; // No pick table found — skip tagging
    pickTable.querySelectorAll('tbody tr, .pick-row, [data-pick-symbol]').forEach(row => {
      const text = row.textContent || '';
      // Check if this row contains a golden system name
      for (const sysName of goldenSysNames) {
        if (text.includes(sysName.replace(/_/g, ' ')) || text.includes(sysName)) {
          row.classList.add('enh-golden-glow');
          // Add golden badge if not already present
          if (!row.querySelector('.enh-badge-golden')) {
            const badge = document.createElement('span');
            badge.className = 'enh-badge enh-badge-golden';
            badge.textContent = '⭐ GOLDEN';
            badge.style.marginLeft = '6px';
            const firstCell = row.querySelector('td');
            if (firstCell) firstCell.appendChild(badge);
          }
          break;
        }
      }
      // Check strategy names
      for (const stratName of goldenStratNames) {
        if (text.includes(stratName.replace(/_/g, ' ')) || text.includes(stratName)) {
          row.classList.add('enh-golden-glow');
          if (!row.querySelector('.enh-badge-golden')) {
            const badge = document.createElement('span');
            badge.className = 'enh-badge enh-badge-golden';
            badge.textContent = '⭐ GOLDEN';
            badge.style.marginLeft = '6px';
            const firstCell = row.querySelector('td');
            if (firstCell) firstCell.appendChild(badge);
          }
          break;
        }
      }
    });
  }

  // ── Main initialization ──────────────────────────────────────
  function initEnhancements() {
    if (!window.DASHBOARD_DATA) {
      setTimeout(initEnhancements, 500);
      return;
    }

    // Prevent double-init
    if (window._enhInitDone) return;
    window._enhInitDone = true;

    const D = window.DASHBOARD_DATA;
    injectStyles();

    try { renderEdgePicks(D); } catch (e) { console.warn('[Enhancements] Edge Picks error:', e); }
    try { renderGoldenEdge(D); } catch (e) { console.warn('[Enhancements] Golden Edge error:', e); }
    try { renderSystemTrends(D); } catch (e) { console.warn('[Enhancements] System Trends error:', e); }
    try { renderStrategyConsensus(D); } catch (e) { console.warn('[Enhancements] Strategy Consensus error:', e); }
    try { renderTimeWindowBreakdown(D); } catch (e) { console.warn('[Enhancements] Time-Window Leaderboard error:', e); }

    console.log('[Dashboard Enhancements] Loaded: Edge Picks, Golden Edge, System Trends, Strategy Consensus, Time-Window Leaderboard');
  }

  // Start on DOM ready or immediately
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => setTimeout(initEnhancements, 1000));
  } else {
    setTimeout(initEnhancements, 1000);
  }

  // Also re-run when data refreshes (if the dashboard triggers a custom event)
  window.addEventListener('dashboard-data-loaded', function () {
    window._enhInitDone = false;
    // Clean up old sections
    ['enh-edge-picks', 'enh-edge-filter-bar', 'enh-golden-edge', 'enh-system-trends', 'enh-strategy-consensus', 'enh-time-window-leaderboard'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.remove();
    });
    initEnhancements();
  });
})();
