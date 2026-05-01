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

  // ── Feature 4: Asset-Class × Timeframe Grid (B2) ─────────────
  function renderACTimeframeGrid(D) {
    const active = D.picks?.active || [];
    if (active.length === 0) return;

    const TF_ORDER  = ['SCALP', 'INTRADAY', 'SWING', 'POSITION', 'UNKNOWN'];
    const TF_LABELS = { SCALP: 'SCALP', INTRADAY: 'INTRA', SWING: 'SWING', POSITION: 'POS', UNKNOWN: '?' };
    const TF_COLORS = {
      SCALP:    '#f472b6',
      INTRADAY: '#60a5fa',
      SWING:    '#fbbf24',
      POSITION: '#a78bfa',
      UNKNOWN:  '#6b7280',
    };

    // Build grid from active picks (mirrors Python _compute_ac_timeframe_grid)
    const grid = D.picks?.ac_timeframe_grid;
    let cells, assetClasses;
    if (grid && grid.cells && grid.asset_classes) {
      cells = grid.cells;
      assetClasses = grid.asset_classes;
    } else {
      // Fallback: compute client-side if payload key absent
      cells = {};
      for (const p of active) {
        const ac = (p.asset_class || 'UNKNOWN').toUpperCase();
        const tf = (['SCALP','INTRADAY','SWING','POSITION'].includes((p.trade_timeframe || p.timeframe || '').toUpperCase()))
          ? (p.trade_timeframe || p.timeframe).toUpperCase() : 'UNKNOWN';
        if (!cells[ac]) cells[ac] = { SCALP: 0, INTRADAY: 0, SWING: 0, POSITION: 0, UNKNOWN: 0 };
        cells[ac][tf] = (cells[ac][tf] || 0) + 1;
      }
      assetClasses = Object.keys(cells).sort((a, b) =>
        Object.values(cells[b]).reduce((s, v) => s + v, 0) -
        Object.values(cells[a]).reduce((s, v) => s + v, 0)
      );
    }

    if (assetClasses.length === 0) return;

    const totalActive = active.length;
    let html = '<div class="enh-section" id="enh-ac-tf-grid">';
    html += '<h3>Active Picks: Asset-Class × Timeframe <span class="enh-badge enh-badge-neutral">COVERAGE</span></h3>';
    html += `<p style="font-size:12px;color:var(--text-dim);margin-bottom:12px;">`;
    html += `${totalActive} active pick${totalActive !== 1 ? 's' : ''} across ${assetClasses.length} asset class${assetClasses.length !== 1 ? 'es' : ''}.`;
    html += ` ⚠ Zero-count cells indicate an empty lane — no active picks in that (class, timeframe) bucket.</p>`;

    // Table header
    html += '<div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-size:12px;">';
    html += '<thead><tr><th style="padding:7px 10px;text-align:left;color:var(--text-dim);border-bottom:1px solid var(--border, #2a2a4a);font-weight:600;">Asset Class</th>';
    for (const tf of TF_ORDER) {
      html += `<th style="padding:7px 10px;text-align:center;border-bottom:1px solid var(--border, #2a2a4a);font-weight:600;color:${TF_COLORS[tf]};">${TF_LABELS[tf]}</th>`;
    }
    html += '<th style="padding:7px 10px;text-align:center;color:var(--text-dim);border-bottom:1px solid var(--border, #2a2a4a);">Total</th></tr></thead>';

    // Table rows
    html += '<tbody>';
    for (const ac of assetClasses) {
      const row = cells[ac] || {};
      const rowTotal = TF_ORDER.reduce((s, tf) => s + (row[tf] || 0), 0);
      html += `<tr>`;
      html += `<td style="padding:7px 10px;font-weight:600;color:var(--text, #e0e0f0);border-bottom:1px solid rgba(42,42,74,0.4);">${htmlEscape(ac)}</td>`;
      for (const tf of TF_ORDER) {
        const n = row[tf] || 0;
        const isEmpty = n === 0;
        const pct = rowTotal > 0 ? Math.round(n / rowTotal * 100) : 0;
        const bg = isEmpty
          ? 'background:rgba(239,68,68,0.08);'
          : `background:rgba(${tf === 'SCALP' ? '244,114,182' : tf === 'INTRADAY' ? '96,165,250' : tf === 'SWING' ? '251,191,36' : tf === 'POSITION' ? '167,139,250' : '107,114,128'},0.12);`;
        const tooltip = isEmpty
          ? `title="⚠ Empty lane: no active ${ac} ${tf} picks"` : `title="${n} pick${n !== 1 ? 's' : ''} (${pct}% of ${ac} active)"`;
        const countColor = isEmpty ? '#ef4444' : TF_COLORS[tf];
        html += `<td ${tooltip} style="padding:7px 10px;text-align:center;${bg}border-bottom:1px solid rgba(42,42,74,0.4);cursor:default;">`;
        if (isEmpty) {
          html += `<span style="color:#ef4444;font-size:14px;" aria-label="Empty lane: no ${ac} ${tf} picks">⚠</span>`;
        } else {
          html += `<span style="color:${countColor};font-weight:700;font-size:14px;">${n}</span>`;
        }
        html += '</td>';
      }
      const rowColor = rowTotal > 0 ? 'var(--text, #e0e0f0)' : '#ef4444';
      html += `<td style="padding:7px 10px;text-align:center;font-weight:700;color:${rowColor};border-bottom:1px solid rgba(42,42,74,0.4);">${rowTotal}</td>`;
      html += '</tr>';
    }
    html += '</tbody></table></div>';

    // TF totals row
    const tfTotals = TF_ORDER.map(tf => TF_ORDER.reduce((s, t) => s, 0));
    const allTfTotals = {};
    for (const tf of TF_ORDER) {
      allTfTotals[tf] = assetClasses.reduce((s, ac) => s + ((cells[ac] || {})[tf] || 0), 0);
    }
    const unknownPct = totalActive > 0 ? Math.round((allTfTotals['UNKNOWN'] || 0) / totalActive * 100) : 0;
    if (unknownPct > 20) {
      html += `<p style="margin-top:8px;font-size:11px;color:#f59e0b;">`;
      html += `ℹ ${allTfTotals['UNKNOWN']} of ${totalActive} active picks (${unknownPct}%) have no timeframe — will resolve after next dashboard cron.`;
      html += '</p>';
    }

    html += '</div>'; // enh-ac-tf-grid

    // Insert after enh-time-window-leaderboard, or after enh-strategy-consensus, or after tab-overview
    const anchor = document.getElementById('enh-time-window-leaderboard')
      || document.getElementById('enh-strategy-consensus')
      || document.getElementById('enh-system-trends')
      || el('tab-overview');
    if (anchor) anchor.insertAdjacentHTML('afterend', html);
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
    try { renderACTimeframeGrid(D); } catch (e) { console.warn('[Enhancements] AC×TF Grid error:', e); }

    console.log('[Dashboard Enhancements] Loaded: System Trends, Strategy Consensus, Time-Window Leaderboard, AC×TF Grid');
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
    ['enh-system-trends', 'enh-strategy-consensus', 'enh-time-window-leaderboard', 'enh-ac-tf-grid'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.remove();
    });
    initEnhancements();
  });
})();
