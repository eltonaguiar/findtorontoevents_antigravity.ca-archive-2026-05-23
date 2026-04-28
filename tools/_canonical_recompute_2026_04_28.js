// Canonical asset-class recompute (claude-opus-4-7 owner, replacing mercury's jammed run)
// Uses CORRECT field names per Workstream E: r.strategy (not r.strat_name) and r.entry_time (not r.entry_day)
const fs = require('fs');
const p = JSON.parse(fs.readFileSync('audit_trail/data/dashboard_payload.json', 'utf8'));
const closed = (p.picks && p.picks.recent_closed) || [];

function norm(a) {
  let s = String(a || '').toUpperCase() || 'UNKNOWN';
  if (s === 'STOCKS' || s === 'EQUITIES') s = 'EQUITY';
  if (s === 'COMMODITIES') s = 'COMMODITY';
  if (s === 'BONDS') s = 'BOND';
  return s;
}

console.log('=== METADATA ===');
console.log('generated_at:', p.metadata && p.metadata.generated_at);
console.log('age_hours:', ((Date.now() - new Date(p.metadata.generated_at).getTime()) / 3600000).toFixed(2));
console.log('recent_closed rows:', closed.length);

// Field-population audit per Workstream E
let stratPop = 0, entryTimePop = 0;
for (const r of closed) {
  if (r.strategy && String(r.strategy).trim() && r.strategy !== 'unknown') stratPop++;
  if (r.entry_time && String(r.entry_time).trim()) entryTimePop++;
}
console.log('strategy populated:', stratPop + '/' + closed.length, '=', (stratPop / closed.length * 100).toFixed(1) + '%');
console.log('entry_time populated:', entryTimePop + '/' + closed.length, '=', (entryTimePop / closed.length * 100).toFixed(1) + '%');

// === PART 1: Per-class scorecard with Sharpe + ordered MaxDD ===
const ac = {};
for (const r of closed) {
  const cls = norm(r.asset_class);
  if (!ac[cls]) ac[cls] = { n: 0, wins: 0, losses: 0, sum: 0, ssq: 0, gw: 0, gl: 0, picks: [] };
  const o = ac[cls];
  const pnl = Number(r.pnl_pct || 0);
  o.n++; o.sum += pnl; o.ssq += pnl * pnl;
  if (pnl > 0) { o.wins++; o.gw += pnl; }
  else if (pnl < 0) { o.losses++; o.gl += Math.abs(pnl); }
  o.picks.push({ pnl, t: r.entry_time || '', sym: r.symbol, dir: r.direction, strat: r.strategy, src: r.source_system });
}

console.log('\n=== PART 1: PER-CLASS SCORECARD ===');
console.log('| Class | n | WR% | Sum% | PF | AvgPnl% | StdDev | Sharpe | MaxDD% |');
console.log('|---|---:|---:|---:|---:|---:|---:|---:|---:|');
const ordered = Object.entries(ac).sort();
for (const [k, o] of ordered) {
  const wr = o.n ? (o.wins / o.n * 100) : 0;
  const pf = o.gl ? (o.gw / o.gl) : (o.gw ? Infinity : 0);
  const avg = o.n ? (o.sum / o.n) : 0;
  const std = o.n ? Math.sqrt(o.ssq / o.n - avg * avg) : 0;
  const sh = std > 0 ? avg / std : 0;
  // MaxDD on time-ordered cumulative
  const sorted = o.picks.slice().sort((a, b) => String(a.t).localeCompare(String(b.t)));
  let cum = 0, peak = 0, mdd = 0;
  for (const x of sorted) { cum += x.pnl; if (cum > peak) peak = cum; const dd = peak - cum; if (dd > mdd) mdd = dd; }
  console.log('| ' + k + ' | ' + o.n + ' | ' + wr.toFixed(2) + ' | ' + o.sum.toFixed(2) + ' | ' + (isFinite(pf) ? pf.toFixed(3) : 'inf') + ' | ' + avg.toFixed(4) + ' | ' + std.toFixed(4) + ' | ' + sh.toFixed(4) + ' | ' + mdd.toFixed(2) + ' |');
}

// === PART 2: Resolver-noise share (non-crypto) ===
console.log('\n=== PART 2: RESOLVER-NOISE SHARE (NON-CRYPTO) ===');
console.log('| Class | Wins | NoiseWins(<0.05%) | Share% | Reliable? |');
console.log('|---|---:|---:|---:|---|');
for (const cls of ['FOREX', 'COMMODITY', 'EQUITY', 'ETF', 'BOND']) {
  const o = ac[cls];
  if (!o) continue;
  const noise = o.picks.filter(x => x.pnl > 0 && Math.abs(x.pnl) < 0.05).length;
  const share = o.wins ? (noise / o.wins * 100) : 0;
  console.log('| ' + cls + ' | ' + o.wins + ' | ' + noise + ' | ' + share.toFixed(2) + ' | ' + (share > 30 ? 'NO' : 'yes') + ' |');
}

// === PART 3: Sample picks per class (proof) ===
console.log('\n=== PART 3: SAMPLE PICKS (first 2 per class, sorted by entry_time) ===');
for (const [cls, o] of ordered) {
  const sorted = o.picks.slice().filter(x => x.t).sort((a, b) => String(b.t).localeCompare(String(a.t)));
  console.log('\n' + cls + ' (n=' + o.n + '):');
  for (const x of sorted.slice(0, 2)) {
    console.log('  t=' + x.t + ' sym=' + x.sym + ' dir=' + x.dir + ' strat=' + (x.strat || x.src || '?') + ' pnl=' + x.pnl.toFixed(4));
  }
}

// === PART 4: Strategy breakdown for underperformers (WR<50% OR PF<1) ===
console.log('\n=== PART 4: STRATEGY BREAKDOWN (underperformers WR<50% OR PF<1) ===');
for (const [cls, o] of ordered) {
  const wr = o.wins / o.n * 100;
  const pf = o.gl ? o.gw / o.gl : 0;
  if (wr >= 50 && pf >= 1.0) continue;
  if (o.n < 50) continue;
  console.log('\n--- ' + cls + ' (WR=' + wr.toFixed(2) + '%, PF=' + pf.toFixed(3) + ') ---');

  // Strategy-level breakdown using r.strategy (correct field per Workstream E)
  const byStrat = {};
  for (const x of o.picks) {
    const s = x.strat || x.src || 'unknown';
    if (!byStrat[s]) byStrat[s] = { n: 0, w: 0, sum: 0 };
    byStrat[s].n++;
    byStrat[s].sum += x.pnl;
    if (x.pnl > 0) byStrat[s].w++;
  }
  const sArr = Object.entries(byStrat).map(([s, v]) => ({ s, n: v.n, wr: v.w / v.n * 100, sum: v.sum })).filter(x => x.n >= 10).sort((a, b) => a.sum - b.sum);
  console.log('  Bottom 5 strategies (n>=10) by sum PnL:');
  for (const x of sArr.slice(0, 5)) console.log('    ' + x.s + ' | n=' + x.n + ' | WR=' + x.wr.toFixed(2) + '% | sum=' + x.sum.toFixed(2));

  // Symbol-level poison pills (n>10, WR<30%)
  const bySym = {};
  for (const x of o.picks) {
    const s = x.sym || 'UNK';
    if (!bySym[s]) bySym[s] = { n: 0, w: 0, sum: 0 };
    bySym[s].n++; bySym[s].sum += x.pnl; if (x.pnl > 0) bySym[s].w++;
  }
  const poison = Object.entries(bySym).map(([s, v]) => ({ s, n: v.n, wr: v.w / v.n * 100, sum: v.sum })).filter(x => x.n > 10 && x.wr < 30).sort((a, b) => a.sum - b.sum);
  console.log('  Poison pills (n>10, WR<30%): ' + poison.length);
  for (const x of poison.slice(0, 8)) console.log('    ' + x.s + ' | n=' + x.n + ' | WR=' + x.wr.toFixed(2) + '% | sum=' + x.sum.toFixed(2));

  // Direction asymmetry
  const byDir = { LONG: { n: 0, w: 0, sum: 0 }, SHORT: { n: 0, w: 0, sum: 0 }, OTHER: { n: 0, w: 0, sum: 0 } };
  for (const x of o.picks) {
    const d = String(x.dir || '').toUpperCase();
    const k = (d === 'LONG' || d === 'BUY') ? 'LONG' : (d === 'SHORT' || d === 'SELL') ? 'SHORT' : 'OTHER';
    byDir[k].n++; byDir[k].sum += x.pnl; if (x.pnl > 0) byDir[k].w++;
  }
  console.log('  Direction:');
  for (const [k, v] of Object.entries(byDir)) if (v.n) console.log('    ' + k + ' | n=' + v.n + ' | WR=' + (v.w / v.n * 100).toFixed(2) + '% | sum=' + v.sum.toFixed(2));

  // Temporal: monthly trend (entry_time → YYYY-MM)
  const byMonth = {};
  for (const x of o.picks) {
    const m = String(x.t || '').slice(0, 7);
    if (!m) continue;
    if (!byMonth[m]) byMonth[m] = { n: 0, w: 0, sum: 0 };
    byMonth[m].n++; byMonth[m].sum += x.pnl; if (x.pnl > 0) byMonth[m].w++;
  }
  const months = Object.entries(byMonth).sort();
  console.log('  Monthly trend (entry_time YYYY-MM):');
  for (const [m, v] of months) console.log('    ' + m + ' | n=' + v.n + ' | WR=' + (v.w / v.n * 100).toFixed(2) + '% | sum=' + v.sum.toFixed(2));
}
