const fs = require('fs');
const p = JSON.parse(fs.readFileSync('audit_trail/data/dashboard_payload.json', 'utf8'));
const closed = (p.picks && p.picks.recent_closed) || [];

// Filter underperformers: CRYPTO, COMMODITY (WR<50% and PF<1)
const targets = ['CRYPTO', 'COMMODITY'];

function norm(a) {
  a = String(a || '').toUpperCase() || 'UNKNOWN';
  if (a === 'STOCKS' || a === 'EQUITIES') a = 'EQUITY';
  if (a === 'COMMODITIES') a = 'COMMODITY';
  if (a === 'BONDS') a = 'BOND';
  return a;
}

for (const cls of targets) {
  console.log('\n=== ' + cls + ' ===');
  const rows = closed.filter(r => norm(r.asset_class) === cls);
  console.log('n=' + rows.length);

  // strategy
  const strat = {};
  for (const r of rows) {
    const s = r.strat_name || r.system || r.strategy || 'UNKNOWN';
    if (!strat[s]) strat[s] = { n: 0, w: 0 };
    strat[s].n++;
    if (Number(r.pnl_pct || 0) > 0) strat[s].w++;
  }
  const stratArr = Object.entries(strat).filter(([, v]) => v.n >= 10).map(([k, v]) => ({ k, n: v.n, wr: v.w / v.n * 100 })).sort((a, b) => a.wr - b.wr);
  console.log('Bottom 5 strategies (n>=10):');
  for (const s of stratArr.slice(0, 5)) console.log('  ' + s.k + ' n=' + s.n + ' WR=' + s.wr.toFixed(1) + '%');

  // symbols
  const sym = {};
  for (const r of rows) {
    const s = r.symbol || 'UNK';
    if (!sym[s]) sym[s] = { n: 0, w: 0 };
    sym[s].n++;
    if (Number(r.pnl_pct || 0) > 0) sym[s].w++;
  }
  const poison = Object.entries(sym).filter(([, v]) => v.n > 10 && v.w / v.n < 0.30).map(([k, v]) => ({ k, n: v.n, wr: (v.w / v.n * 100).toFixed(1) }));
  console.log('Poison pills (n>10, WR<30%):', poison.length);
  for (const ps of poison.slice(0, 10)) console.log('  ' + ps.k + ' n=' + ps.n + ' WR=' + ps.wr + '%');

  // direction
  const dir = {};
  for (const r of rows) {
    const d = String(r.direction || '').toUpperCase();
    if (!dir[d]) dir[d] = { n: 0, w: 0 };
    dir[d].n++;
    if (Number(r.pnl_pct || 0) > 0) dir[d].w++;
  }
  console.log('Direction split:');
  for (const [k, v] of Object.entries(dir)) console.log('  ' + (k || '(blank)') + ' n=' + v.n + ' WR=' + (v.w / v.n * 100).toFixed(1) + '%');

  // entry day
  const day = {};
  for (const r of rows) {
    const d = (r.entry_day || r.entry_date || '').slice(0, 10);
    if (!d) continue;
    if (!day[d]) day[d] = { n: 0, w: 0 };
    day[d].n++;
    if (Number(r.pnl_pct || 0) > 0) day[d].w++;
  }
  const days = Object.entries(day).sort();
  console.log('Last 5 entry days:');
  for (const [d, v] of days.slice(-5)) console.log('  ' + d + ' n=' + v.n + ' WR=' + (v.w / v.n * 100).toFixed(1) + '%');
}

// Sample one row to see fields available
console.log('\n=== Sample row keys ===');
console.log(Object.keys(closed[0] || {}).join(', '));
