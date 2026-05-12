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

  /** Escape user/API data before inserting into HTML to prevent XSS. */
  function htmlEscape(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function isWin(p) {
    const rl = p._resolved_live || '';
    const st = p.status || '';
    const oc = p.outcome || '';
    return rl === 'TP_HIT' || st === 'TP_HIT' || oc === 'TP_HIT';
  }

  function isLoss(p) {
    const rl = p._resolved_live || '';
    const st = p.status || '';
    const oc = p.outcome || '';
    return rl === 'SL_HIT' || st === 'SL_HIT' || oc === 'SL_HIT';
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
    `;
    document.head.appendChild(style);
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
      const sysName = htmlEscape(c.sourceSystem).replace(/_/g, ' ');
      const stratNames = c.winningStrats.map(s => `${htmlEscape(s.name).replace(/_/g, ' ')} (${fmt(s.wr, 0)}%)`).join(', ');

      html += `<tr>`;
      html += `<td style="font-weight:600;color:var(--text);">${htmlEscape(c.symbol)}</td>`;
      html += `<td style="color:${dirColor};font-weight:600;">${htmlEscape(c.direction)}</td>`;
      html += `<td style="color:var(--text-dim);">${sysName}</td>`;
      html += `<td><span class="enh-badge ${badgeCls}">${htmlEscape(c.conviction)}</span> (${c.winningStrats.length}/${c.totalStrats})</td>`;
      html += `<td style="font-size:11px;color:var(--text-dim);">${stratNames || '--'}</td>`;
      html += `<td style="text-align:center;">${fmt(c.score, 2)}</td>`;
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

  // ── DB Health Cards (async; reads audit_dashboard/data/db_health.json) ──
  // Surfaces PnL integrity %, ghost-row count, OPEN bloat warning. Generated
  // hourly by tools/db_health_check.py. Fully isolated — section is its own
  // <div id="enh-db-health">; if fetch fails, no other section is impacted.
  async function renderDbHealth() {
    let payload;
    try {
      const resp = await fetch('data/db_health.json', {cache: 'no-cache'});
      if (!resp.ok) throw new Error('HTTP ' + resp.status);
      payload = await resp.json();
    } catch (e) {
      console.warn('[Enhancements] db_health.json fetch failed:', e);
      return;
    }
    const checks = (payload && payload.checks) || {};

    // helper: extract data + tier; degrade gracefully if check failed
    function pick(name) {
      const c = checks[name];
      if (!c || !c.ok || !c.data) return null;
      return c.data;
    }

    const tierColor = t => t === 'red' ? '#e74c3c' : t === 'yellow' ? '#f39c12' : t === 'green' ? '#27ae60' : '#888';

    // build 6 cards; missing data shows a dim placeholder
    const cards = [];

    const pnl = pick('pnl_integrity');
    if (pnl) {
      cards.push({
        title: 'PnL Integrity (sampled)',
        value: (100 - pnl.mismatch_pct).toFixed(1) + '%',
        sub: htmlEscape((pnl.gt1pct_mismatch || 0).toLocaleString()) + ' / ' +
             htmlEscape((pnl.sampled || 0).toLocaleString()) + ' mismatch >1pp',
        color: tierColor(pnl.tier),
      });
    }
    const ghosts = pick('ghost_rows');
    if (ghosts) {
      cards.push({
        title: 'Ghost Rows (constant pnl_pct)',
        value: (ghosts.total_ghost_rows || 0).toLocaleString(),
        sub: htmlEscape(String(ghosts.cohort_count || 0)) + ' cohorts (n>1000, distinct_entries<5)',
        color: tierColor(ghosts.tier),
      });
    }
    const openb = pick('open_bloat');
    if (openb) {
      const hr = openb.hours_since_last_close;
      cards.push({
        title: 'Forward Validator Freshness',
        value: hr == null ? 'NULL' : hr + 'h',
        sub: htmlEscape(openb.last_terminal_write || 'never') + ' last WON/LOST',
        color: tierColor(openb.tier),
      });
    }
    const phantom = pick('phantom_expired');
    if (phantom) {
      cards.push({
        title: 'Phantom EXPIRED rows',
        value: phantom.worst_phantom_pct.toFixed(1) + '%',
        sub: htmlEscape(String((phantom.by_class || []).length)) + ' classes, worst-case',
        color: tierColor(phantom.tier),
      });
    }
    const oc = pick('outcome_coverage');
    if (oc) {
      cards.push({
        title: 'Raw-Pick Outcome Coverage',
        value: oc.raw_resolved_pct.toFixed(2) + '%',
        sub: htmlEscape((oc.raw_picks_resolved || 0).toLocaleString()) + ' / ' +
             htmlEscape((oc.raw_picks_total || 0).toLocaleString()) + ' resolved',
        color: tierColor(oc.tier),
      });
    }
    const wp = pick('won_pnl_contradiction');
    if (wp && wp.contradiction_detected !== undefined) {
      cards.push({
        title: 'WON-vs-PnL contradiction',
        value: wp.contradiction_detected ? 'YES' : 'no',
        sub: 'avg pnl per status ' + (wp.contradiction_detected ? '— writer bug' : '— OK'),
        color: tierColor(wp.tier),
      });
    }

    if (cards.length === 0) return;

    let html = '<div class="enh-section" id="enh-db-health">';
    html += '<h3>DB Health <span style="font-size:11px;color:#888;font-weight:400;">— ' +
            htmlEscape(payload.generated_at || '') + '</span></h3>';
    html += '<div class="enh-grid">';
    for (const c of cards) {
      html += '<div class="enh-card">';
      html += '<div class="enh-card-title">' + htmlEscape(c.title) + '</div>';
      html += '<div class="enh-card-value" style="color:' + c.color + '">' + htmlEscape(c.value) + '</div>';
      html += '<div class="enh-card-sub">' + c.sub + '</div>';
      html += '</div>';
    }
    html += '</div>';
    if (payload.overall && payload.overall.any_red) {
      html += '<div style="margin-top:10px;padding:10px;background:#1a2a1a;border-left:3px solid #f39c12;border-radius:4px;font-size:12px;line-height:1.6;">';
      html += '<strong style="color:#f39c12;">Remediation in progress</strong> &mdash; this panel reflects metrics generated 2026-05-08; fixes shipped since:<br>';
      html += '<span style="color:#86efac;">&check;</span> <strong>Forward Validator Freshness</strong>: Wave 1 unfreeze (commit <code>81bd0b86</code>) removed stale circuit_breaker_state.json. <br>';
      html += '<span style="color:#86efac;">&check;</span> <strong>Phantom EXPIRED rows</strong>: PR #891 (<code>486f7bf2</code>) repairs 87% NULL closed_at via entry_time/exit_time fallback. <br>';
      html += '<span style="color:#86efac;">&check;</span> <strong>PnL Integrity</strong>: PR #876 (<code>818ff966</code>) clamps pnl_pct [-100, 200]% killing FOREX unit corruption + SUPREME EDGE P0 #7 (<code>1c535a19</code>) clamps pnl_series before max_dd. <br>';
      html += '<span style="color:#fbbf24;">&deg;</span> <strong>WON-vs-PnL contradiction</strong>: confidence normalizer migrated across 9/9 callsites (commit <code>613c65cb</code>); writer bug audit pending. <br>';
      html += '<span style="color:#fbbf24;">&deg;</span> <strong>Raw-Pick Outcome Coverage (0.09%)</strong>: outcome_resolver running hourly but resolving 0 picks &mdash; <em>resolver still effectively dead, needs independent fix per kilo swarm carveout</em>. <br>';
      html += '<span style="color:#f87171;">&times;</span> <strong>Ghost Rows (655k)</strong>: unresolved &mdash; escalated to P1 #1 quarantine sweep (MATIC + meta_strategy templates). <br>';
      html += '<span style="color:#888;font-size:11px;">Status detail: <a href="/updates/2026-05-11-money-maker-master-plan.html#db-health-remediation" style="color:#06b6d4">money-maker master plan &rarr; DB Health remediation</a> &middot; Original evidence: <code>reports/db_evidence_graded_final_2026-05-08.md</code> &middot; Next refresh of this panel will reflect post-fix state.</span>';
      html += '</div>';
    }
    html += '</div>';

    // Insert at top of #enh-host (or body if missing) so it's visible
    const host = document.getElementById('enh-host') || document.body;
    const wrapper = document.createElement('div');
    wrapper.innerHTML = html;
    const node = wrapper.firstElementChild;
    // Remove existing if re-rendering
    const existing = document.getElementById('enh-db-health');
    if (existing) existing.remove();
    host.insertBefore(node, host.firstChild);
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

    try { renderSystemTrends(D); } catch (e) { console.warn('[Enhancements] System Trends error:', e); }
    try { renderStrategyConsensus(D); } catch (e) { console.warn('[Enhancements] Strategy Consensus error:', e); }
    try { renderTimeWindowBreakdown(D); } catch (e) { console.warn('[Enhancements] Time-Window Leaderboard error:', e); }
    // DB health cards — async; isolated try/catch so a fetch error never breaks other sections
    renderDbHealth().catch(e => console.warn('[Enhancements] DB Health error:', e));

    console.log('[Dashboard Enhancements] Loaded: System Trends, Strategy Consensus, Time-Window Leaderboard, DB Health');
  }

  // Start on DOM ready or immediately
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => setTimeout(initEnhancements, 1000));
  } else {
    setTimeout(initEnhancements, 1000);
  }

  // Also re-run when data refreshes (if the dashboard triggers a custom event)
  document.addEventListener('dashboard-data-loaded', function () {
    window._enhInitDone = false;
    // Clean up old sections
    ['enh-system-trends', 'enh-strategy-consensus', 'enh-time-window-leaderboard', 'enh-db-health'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.remove();
    });
    initEnhancements();
  });
})();
