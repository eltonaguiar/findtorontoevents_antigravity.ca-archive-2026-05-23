#!/usr/bin/env node
/**
 * What-if analysis: past 4 days (2026-04-24 to 2026-04-27)
 * How would different filter tiers have performed?
 * Which asset classes won/lost?
 */
'use strict';
const fs = require('fs');
const path = require('path');
const hc = require(path.join(__dirname, '..', 'audit_dashboard', 'hc_filter.js'));

function normalizeAc(p) {
  let ac = String(p.asset_class || p.asset_class_type || '').toUpperCase();
  if (!ac) return 'CRYPTO';
  if (ac === 'STOCKS' || ac === 'PENNY_STOCK' || ac === 'EQUITIES') return 'EQUITY';
  if (ac === 'COMMODITIES') return 'COMMODITY';
  if (ac === 'BONDS') return 'BOND';
  return ac;
}

function passesValidatedEdgePerClass(p) {
  if (!p) return false;
  var ac = normalizeAc(p);
  var score = Number(p.score || 0);
  var trust = Number(p.trust_score || p.trust_score_1 || 0);
  var fwdWr = Number(p.strat_fwd_wr || p.forward_wr || 0);
  if (fwdWr > 1.5) fwdWr = fwdWr / 100;
  var _hcP = hc.getHcGateParams();
  var cryptoFwdWr = (Number(_hcP.forwardWRMinPctCrypto) || 45) / 100;
  var cryptoScore = Number(_hcP.scoreFloorCrypto) || 55;
  var eqFwdWr = (Number(_hcP.forwardWRMinPctEquity) || 55) / 100;
  var eqScore = Number(_hcP.scoreFloorEquity) || 50;
  var fxScore = Number(_hcP.scoreFloorForex) || 40;
  var trustFloor = ac === 'CRYPTO' ? (Number(_hcP.trustScoreMinCrypto) || 6) : (Number(_hcP.trustScoreMinOther) || 5);
  if (ac === 'CRYPTO') return fwdWr >= cryptoFwdWr && score >= cryptoScore && trust >= trustFloor;
  if (ac === 'EQUITY') return fwdWr >= eqFwdWr && score >= eqScore && trust >= trustFloor;
  if (ac === 'FOREX') {
    var fwdN = parseInt(String(p.strat_fwd_trades != null ? p.strat_fwd_trades : p.forward_trades || 0), 10) || 0;
    var forexNormalWR = (Number(_hcP.forwardWRMinPctForex) || 55) / 100;
    var forexRelaxedWR = (Number(_hcP.forexRelaxedWRMinPct) || 50) / 100;
    var forexWRFloor = fwdN < 20 ? forexRelaxedWR : forexNormalWR;
    return fwdWr >= forexWRFloor && score >= fxScore && trust >= trustFloor;
  }
  return false;
}

function filterHcStrict(picks) {
  const base = hc.filterHighConvictionOrdered(picks);
  return base.filter(passesValidatedEdgePerClass);
}

function fold(rows) {
  const by = {};
  let sum = 0, w = 0;
  for (const p of rows) {
    const ac = normalizeAc(p);
    if (!by[ac]) by[ac] = { n: 0, wins: 0, pnl: 0 };
    const pnl = Number(p.pnl_pct || 0);
    by[ac].n++;
    by[ac].pnl += pnl;
    if (pnl > 0) { by[ac].wins++; w++; }
    sum += pnl;
  }
  return { by, n: rows.length, sumPnl: sum, wins: w, wr: rows.length ? (w / rows.length) * 100 : 0 };
}

function byDay(closed, dayPrefix) {
  return closed.filter(p => (p.timestamp || '').startsWith(dayPrefix));
}

function analyzeDay(day, picks) {
  const all = fold(picks);
  const hcLoose = fold(hc.filterHighConvictionOrdered(picks));
  const hcStrict = fold(filterHcStrict(picks));
  return { day, all, hcLoose, hcStrict };
}

function gateBreakdown(picks) {
  // Manual gate-by-gate
  const gates = [
    { name: '1: scoreAbsoluteFloor(40)', fn: p => Number(p.score||0) >= 40 },
    { name: '2: compoundScore(50)+trust(8)', fn: p => { const sc=Number(p.score||0); const tr=Number(p.trust_score||p.trust_score_1||0); return sc>=50 || tr>=8; } },
    { name: '3: trustTier not blacklisted', fn: p => !['SANDBOX','UNPROVEN','PROBATION','DEMOTED'].includes(String(p.trust_tier||'').toUpperCase()) },
    { name: '4: forwardTrades>=5', fn: p => parseInt(p.strat_fwd_trades!=null?p.strat_fwd_trades:p.forward_trades||0,10)>=5 },
    { name: '5: fwdWR>=70%', fn: p => { const fw=Number(p.strat_fwd_wr||p.forward_wr||0); return (fw>1.5?fw/100:fw)>=0.70; } },
    { name: '6: score>=55', fn: p => Number(p.score||0)>=55 },
    { name: '7: trust>=4', fn: p => Number(p.trust_score||p.trust_score_1||0)>=4 },
  ];
  
  const results = [];
  for (const pick of picks) {
    const ac = normalizeAc(pick);
    if (ac !== 'CRYPTO') continue;
    let failedAt = null;
    for (const g of gates) {
      if (!g.fn(pick)) {
        failedAt = g.name;
        break;
      }
    }
    results.push({
      symbol: pick.symbol,
      score: Number(pick.score||0),
      fwd_wr: Number(pick.strat_fwd_wr||0),
      trust: Number(pick.trust_score||pick.trust_score_1||0),
      trustTier: pick.trust_tier,
      fwd_trades: pick.strat_fwd_trades||pick.forward_trades||0,
      pnl: Number(pick.pnl_pct||0),
      conf: Number(pick.confidence||0),
      failedAt: failedAt || 'PASSED'
    });
  }
  return results;
}

function main() {
  const payloadPath = path.join(__dirname, '..', 'audit_trail', 'data', 'dashboard_payload.json');
  const raw = fs.readFileSync(payloadPath, 'utf8');
  const data = JSON.parse(raw);
  const closed = (data.picks && data.picks.recent_closed) || [];
  
  const days = ['2026-04-24', '2026-04-25', '2026-04-26', '2026-04-27'];
  
  console.log('='.repeat(80));
  console.log('WHAT-IF ANALYSIS: Past 4 Days (2026-04-24 to 2026-04-27)');
  console.log('Payload generated:', data.metadata?.generated_at || 'unknown');
  console.log('='.repeat(80));
  
  // Per-day aggregates
  let totalAllN = 0, totalAllPnl = 0;
  let totalHcN = 0, totalHcPnl = 0, totalHcWins = 0;
  let totalStrictN = 0, totalStrictPnl = 0, totalStrictWins = 0;
  
  for (const day of days) {
    const picks = byDay(closed, day);
    const a = analyzeDay(day, picks);
    
    console.log(`\n--- ${day} ---`);
    console.log(`  ALL closed:        n=${a.all.n.toString().padEnd(4)} sumPnl=${a.all.sumPnl.toFixed(2).padStart(8)}%  WR=${a.all.wr.toFixed(1)}%`);
    for (const [ac, v] of Object.entries(a.all.by).sort()) {
      console.log(`    ${ac.padEnd(10)} n=${v.n.toString().padEnd(4)} pnl=${v.pnl.toFixed(2).padStart(8)}%  WR=${(v.n?(v.wins/v.n*100):0).toFixed(1)}%`);
    }
    
    if (a.hcLoose.n > 0) {
      console.log(`  HC LOOSE:           n=${a.hcLoose.n.toString().padEnd(4)} sumPnl=${a.hcLoose.sumPnl.toFixed(2).padStart(8)}%  WR=${a.hcLoose.wr.toFixed(1)}%`);
      for (const [ac, v] of Object.entries(a.hcLoose.by).sort()) {
        console.log(`    ${ac.padEnd(10)} n=${v.n.toString().padEnd(4)} pnl=${v.pnl.toFixed(2).padStart(8)}%  WR=${(v.n?(v.wins/v.n*100):0).toFixed(1)}%`);
      }
    } else {
      console.log(`  HC LOOSE:           ZERO picks passed`);
    }
    
    if (a.hcStrict.n > 0) {
      console.log(`  HC STRICT:          n=${a.hcStrict.n.toString().padEnd(4)} sumPnl=${a.hcStrict.sumPnl.toFixed(2).padStart(8)}%  WR=${a.hcStrict.wr.toFixed(1)}%`);
    } else {
      console.log(`  HC STRICT:          ZERO picks passed`);
    }
    
    totalAllN += a.all.n;
    totalAllPnl += a.all.sumPnl;
    totalHcN += a.hcLoose.n;
    totalHcPnl += a.hcLoose.sumPnl;
    totalHcWins += a.hcLoose.wins;
    totalStrictN += a.hcStrict.n;
    totalStrictPnl += a.hcStrict.sumPnl;
    totalStrictWins += a.hcStrict.wins;
  }
  
  // 4-day totals
  console.log('\n' + '='.repeat(80));
  console.log('4-DAY AGGREGATE');
  console.log('='.repeat(80));
  console.log(`  ALL closed:        n=${totalAllN}  sumPnl=${totalAllPnl.toFixed(2)}%  avgPnl=${(totalAllPnl/totalAllN).toFixed(4)}%`);
  console.log(`  HC LOOSE:          n=${totalHcN}  sumPnl=${totalHcPnl.toFixed(2)}%  WR=${totalHcN?(totalHcWins/totalHcN*100).toFixed(1):0}%  avgPnl=${totalHcN?(totalHcPnl/totalHcN).toFixed(4):0}%`);
  console.log(`  HC STRICT:         n=${totalStrictN}  sumPnl=${totalStrictPnl.toFixed(2)}%  WR=${totalStrictN?(totalStrictWins/totalStrictN*100).toFixed(1):0}%  avgPnl=${totalStrictN?(totalStrictPnl/totalStrictN).toFixed(4):0}%`);
  
  // By asset class across all 4 days
  console.log('\n' + '-'.repeat(80));
  console.log('PER-ASSET-CLASS BREAKDOWN (all 4 days, unfiltered)');
  console.log('-'.repeat(80));
  const acMap = {};
  for (const day of days) {
    const picks = byDay(closed, day);
    for (const p of picks) {
      const ac = normalizeAc(p);
      if (!acMap[ac]) acMap[ac] = { n: 0, wins: 0, pnl: 0, days: {} };
      acMap[ac].n++;
      const pnl = Number(p.pnl_pct || 0);
      acMap[ac].pnl += pnl;
      if (pnl > 0) acMap[ac].wins++;
      if (!acMap[ac].days[day]) acMap[ac].days[day] = { n: 0, pnl: 0 };
      acMap[ac].days[day].n++;
      acMap[ac].days[day].pnl += pnl;
    }
  }
  for (const [ac, v] of Object.entries(acMap).sort((a,b)=>b[1].n-a[1].n)) {
    console.log(`  ${ac.padEnd(10)} n=${v.n.toString().padEnd(4)} sumPnl=${v.pnl.toFixed(2).padStart(8)}%  WR=${(v.n?(v.wins/v.n*100):0).toFixed(1)}%`);
    for (const [d, dv] of Object.entries(v.days)) {
      console.log(`    ${d}  n=${dv.n}  pnl=${dv.pnl.toFixed(2)}%`);
    }
  }
  
  // Apr 27 gate breakdown
  const apr27Picks = byDay(closed, '2026-04-27');
  console.log('\n' + '-'.repeat(80));
  console.log('APR 27 GATE BREAKDOWN (why 0 HC picks?)');
  console.log('-'.repeat(80));
  const crypto27 = apr27Picks.filter(p => normalizeAc(p) === 'CRYPTO');
  console.log(`Total Apr 27 picks: ${apr27Picks.length}, Crypto: ${crypto27.length}`);
  
  const gb = gateBreakdown(apr27Picks);
  const failCounts = {};
  for (const r of gb) {
    if (r.failedAt === 'PASSED') {
      console.log(`  PASSED ALL: ${r.symbol} score=${r.score} fwd_wr=${r.fwd_wr} trust=${r.trust} pnl=${r.pnl}%`);
    } else {
      failCounts[r.failedAt] = (failCounts[r.failedAt] || 0) + 1;
    }
  }
  console.log('  Crypto gate failure counts:');
  for (const [gate, count] of Object.entries(failCounts).sort((a,b)=>b[1]-a[1])) {
    console.log(`    ${gate}: ${count}`);
  }
  
  // Show top 20 crypto picks by score on Apr 27 that failed
  const sorted27 = gb.filter(r => r.failedAt !== 'PASSED').sort((a,b) => b.score - a.score).slice(0, 15);
  console.log('\n  Top 15 unfiltered Apr 27 crypto picks by score:');
  for (const r of sorted27) {
    console.log(`    ${r.symbol.padEnd(12)} score=${r.score.toString().padEnd(3)} fwd_wr=${r.fwd_wr.toString().padEnd(6)} trust=${r.trust.toString().padEnd(3)} fwdTrades=${r.fwd_trades.toString().padEnd(3)} pnl=${r.pnl}%  FAILED: ${r.failedAt}`);
  }
  
  // Best hours analysis for Apr 24-27
  console.log('\n' + '-'.repeat(80));
  console.log('WINNING vs LOSING SYMBOLS (all 4 days, top/bottom by frequency)');
  console.log('-'.repeat(80));
  const symMap = {};
  for (const day of days) {
    const picks = byDay(closed, day);
    for (const p of picks) {
      const sym = p.symbol || 'UNKNOWN';
      if (!symMap[sym]) symMap[sym] = { n: 0, wins: 0, pnl: 0 };
      symMap[sym].n++;
      const pnl = Number(p.pnl_pct || 0);
      symMap[sym].pnl += pnl;
      if (pnl > 0) symMap[sym].wins++;
    }
  }
  const sortedSym = Object.entries(symMap).sort((a,b) => b[1].n - a[1].n);
  console.log('  Most active symbols:');
  for (const [sym, v] of sortedSym.slice(0, 10)) {
    console.log(`    ${sym.padEnd(12)} n=${v.n.toString().padEnd(3)} WR=${(v.n?(v.wins/v.n*100):0).toFixed(1)}%  sumPnl=${v.pnl.toFixed(2)}%`);
  }
  console.log('  Worst symbols (by pnl):');
  const worstSym = Object.entries(symMap).sort((a,b) => a[1].pnl - b[1].pnl);
  for (const [sym, v] of worstSym.slice(0, 5)) {
    console.log(`    ${sym.padEnd(12)} n=${v.n} sumPnl=${v.pnl.toFixed(2)}%  WR=${(v.n?(v.wins/v.n*100):0).toFixed(1)}%`);
  }
  console.log('  Best symbols (by pnl):');
  const bestSym = Object.entries(symMap).sort((a,b) => b[1].pnl - a[1].pnl);
  for (const [sym, v] of bestSym.slice(0, 5)) {
    console.log(`    ${sym.padEnd(12)} n=${v.n} sumPnl=${v.pnl.toFixed(2)}%  WR=${(v.n?(v.wins/v.n*100):0).toFixed(1)}%`);
  }
}

main();
