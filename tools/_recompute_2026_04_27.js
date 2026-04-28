const fs = require('fs');
const p = JSON.parse(fs.readFileSync('audit_trail/data/dashboard_payload.json', 'utf8'));
const closed = (p.picks && p.picks.recent_closed) || [];
console.log('generated_at:', p.metadata && p.metadata.generated_at);
console.log('rows:', closed.length);

const ac = {};
for (const r of closed) {
  let a = String(r.asset_class || '').toUpperCase() || 'UNKNOWN';
  if (a === 'STOCKS' || a === 'EQUITIES') a = 'EQUITY';
  if (a === 'COMMODITIES') a = 'COMMODITY';
  if (a === 'BONDS') a = 'BOND';
  const pnl = Number(r.pnl_pct || 0);
  if (!ac[a]) ac[a] = { n: 0, wins: 0, losses: 0, sum: 0, ssq: 0, gw: 0, gl: 0, noise: 0, pnls: [] };
  const o = ac[a]; o.n++; o.sum += pnl; o.ssq += pnl * pnl; o.pnls.push(pnl);
  if (pnl > 0) { o.wins++; o.gw += pnl; if (Math.abs(pnl) < 0.05) o.noise++; }
  else if (pnl < 0) { o.losses++; o.gl += Math.abs(pnl); }
}

console.log('');
console.log('| Asset Class | n | WR% | Sum PnL% | PF | Avg PnL% | StdDev | Sharpe | MaxDD% | NoiseWin% |');
console.log('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|');
for (const [k, o] of Object.entries(ac).sort()) {
  const wr = o.n ? (o.wins / o.n * 100).toFixed(2) : '0';
  const pf = o.gl ? (o.gw / o.gl).toFixed(3) : 'inf';
  const avg = o.n ? (o.sum / o.n) : 0;
  const std = o.n ? Math.sqrt(o.ssq / o.n - avg * avg) : 0;
  const sharpe = std ? (avg / std).toFixed(4) : '0';
  let cum = 0, peak = 0, maxdd = 0;
  for (const v of o.pnls) { cum += v; if (cum > peak) peak = cum; const dd = peak - cum; if (dd > maxdd) maxdd = dd; }
  const noisePct = o.wins ? (o.noise / o.wins * 100).toFixed(1) : '0';
  console.log('| ' + k + ' | ' + o.n + ' | ' + wr + ' | ' + o.sum.toFixed(2) + ' | ' + pf + ' | ' + avg.toFixed(4) + ' | ' + std.toFixed(4) + ' | ' + sharpe + ' | ' + maxdd.toFixed(2) + ' | ' + noisePct + ' |');
}

// Secondary cross-check
try {
  const s = JSON.parse(fs.readFileSync('audit_dashboard/data/dashboard_data.json', 'utf8'));
  const sClosed = (s.picks && s.picks.recent_closed) || [];
  console.log('');
  console.log('SECONDARY generated_at:', s.metadata && s.metadata.generated_at);
  console.log('SECONDARY rows:', sClosed.length);
  console.log('SECONDARY hf_stats keys:', Object.keys(s.hf_stats || {}).length);
  const div = Math.abs(sClosed.length - closed.length) / closed.length * 100;
  console.log('SECONDARY divergence %:', div.toFixed(2));
} catch (e) {
  console.log('SECONDARY error:', e.message);
}
