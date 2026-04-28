const fs = require('fs');
const p = JSON.parse(fs.readFileSync('audit_trail/data/dashboard_payload.json', 'utf8'));
const closed = (p.picks && p.picks.recent_closed) || [];

function norm(a) {
  a = String(a || '').toUpperCase() || 'UNKNOWN';
  if (a === 'STOCKS' || a === 'EQUITIES') a = 'EQUITY';
  if (a === 'COMMODITIES') a = 'COMMODITY';
  if (a === 'BONDS') a = 'BOND';
  return a;
}

const classes = ['CRYPTO', 'EQUITY', 'FOREX', 'COMMODITY', 'ETF', 'BOND'];

for (const cls of classes) {
  console.log('\n============== ' + cls + ' ==============');
  const rows = closed.filter(r => norm(r.asset_class) === cls);
  console.log('n=' + rows.length);
  if (!rows.length) continue;

  // strategy
  const strat = {};
  for (const r of rows) {
    const s = r.strategy || r.source_system || 'UNKNOWN';
    if (!strat[s]) strat[s] = { n: 0, w: 0, sum: 0, gw: 0, gl: 0, noise: 0 };
    const pnl = Number(r.pnl_pct || 0);
    strat[s].n++; strat[s].sum += pnl;
    if (pnl > 0) { strat[s].w++; strat[s].gw += pnl; if (Math.abs(pnl) < 0.05) strat[s].noise++; }
    else if (pnl < 0) strat[s].gl += Math.abs(pnl);
  }
  const stratArr = Object.entries(strat).map(([k, v]) => ({
    k, n: v.n, wr: v.n ? v.w / v.n * 100 : 0, sum: v.sum,
    pf: v.gl ? v.gw / v.gl : (v.gw ? Infinity : 0),
    noisePct: v.w ? v.noise / v.w * 100 : 0
  }));

  console.log('\nTop 5 strategies (n>=15) by sum PnL:');
  for (const s of stratArr.filter(s => s.n >= 15).sort((a, b) => b.sum - a.sum).slice(0, 5)) {
    console.log('  + ' + s.k + ' n=' + s.n + ' WR=' + s.wr.toFixed(1) + '% PF=' + s.pf.toFixed(2) + ' sum=' + s.sum.toFixed(2) + ' noise=' + s.noisePct.toFixed(0) + '%');
  }
  console.log('Bottom 5 strategies (n>=15) by sum PnL:');
  for (const s of stratArr.filter(s => s.n >= 15).sort((a, b) => a.sum - b.sum).slice(0, 5)) {
    console.log('  - ' + s.k + ' n=' + s.n + ' WR=' + s.wr.toFixed(1) + '% PF=' + s.pf.toFixed(2) + ' sum=' + s.sum.toFixed(2));
  }

  // symbols
  const sym = {};
  for (const r of rows) {
    const s = r.symbol || 'UNK';
    if (!sym[s]) sym[s] = { n: 0, w: 0, sum: 0 };
    sym[s].n++;
    const pnl = Number(r.pnl_pct || 0);
    sym[s].sum += pnl;
    if (pnl > 0) sym[s].w++;
  }
  const poison = Object.entries(sym).filter(([, v]) => v.n >= 10 && v.w / v.n < 0.30)
    .map(([k, v]) => ({ k, n: v.n, wr: v.w / v.n * 100, sum: v.sum }))
    .sort((a, b) => a.sum - b.sum);
  console.log('\nPoison symbols (n>=10 WR<30%): ' + poison.length);
  for (const ps of poison.slice(0, 8)) console.log('  ' + ps.k + ' n=' + ps.n + ' WR=' + ps.wr.toFixed(1) + '% sum=' + ps.sum.toFixed(2));

  // direction
  const dir = { LONG: { n: 0, w: 0, sum: 0 }, SHORT: { n: 0, w: 0, sum: 0 }, OTHER: { n: 0, w: 0, sum: 0 } };
  for (const r of rows) {
    let d = String(r.direction || '').toUpperCase();
    if (d === 'BUY') d = 'LONG'; if (d === 'SELL') d = 'SHORT';
    if (!dir[d]) d = 'OTHER';
    const pnl = Number(r.pnl_pct || 0);
    dir[d].n++; dir[d].sum += pnl;
    if (pnl > 0) dir[d].w++;
  }
  console.log('\nDirection split:');
  for (const [k, v] of Object.entries(dir)) if (v.n) console.log('  ' + k + ' n=' + v.n + ' WR=' + (v.w / v.n * 100).toFixed(1) + '% sum=' + v.sum.toFixed(2));

  // monthly
  const mon = {};
  for (const r of rows) {
    const t = String(r.entry_time || r.timestamp || '').slice(0, 7);
    if (!t) continue;
    if (!mon[t]) mon[t] = { n: 0, w: 0, sum: 0 };
    const pnl = Number(r.pnl_pct || 0);
    mon[t].n++; mon[t].sum += pnl;
    if (pnl > 0) mon[t].w++;
  }
  console.log('\nMonthly trend:');
  for (const [k, v] of Object.entries(mon).sort()) console.log('  ' + k + ' n=' + v.n + ' WR=' + (v.w / v.n * 100).toFixed(1) + '% sum=' + v.sum.toFixed(2));
}
