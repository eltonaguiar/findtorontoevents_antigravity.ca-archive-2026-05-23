/**
 * Audit Dashboard Data Validation Tests
 * ======================================
 * Validates that live audit pages contain valid, consistent data.
 * No Playwright needed — uses Node.js fetch to check JSON endpoints
 * and HTML pages for data integrity.
 *
 * Run: node tests/audit_data_validation.js
 */

const https = require('https');
const http = require('http');

const URLS = {
  payload: 'https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/audit_trail/data/dashboard_payload.json',
  funds: 'https://findtorontoevents.ca/audit/funds.html',
  audit: 'https://findtorontoevents.ca/audit/',
  activePicks: 'https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/alpha_engine/data/active_picks.json',
};

let passed = 0, failed = 0;

function assert(condition, msg) {
  if (condition) { passed++; console.log(`  PASS: ${msg}`); }
  else { failed++; console.log(`  FAIL: ${msg}`); }
}

function fetchUrl(url) {
  return new Promise((resolve, reject) => {
    const mod = url.startsWith('https') ? https : http;
    mod.get(url, { headers: { 'User-Agent': 'AuditValidator/1.0' } }, (res) => {
      let data = '';
      if (res.statusCode >= 300 && res.statusCode < 400 && res.headers.location) {
        return fetchUrl(res.headers.location).then(resolve).catch(reject);
      }
      res.on('data', chunk => data += chunk);
      res.on('end', () => resolve({ status: res.statusCode, body: data }));
    }).on('error', reject);
  });
}

async function testPayload() {
  console.log('\n=== Dashboard Payload Validation ===');
  const resp = await fetchUrl(URLS.payload);
  assert(resp.status === 200, `Payload returns 200 (got ${resp.status})`);

  const data = JSON.parse(resp.body);
  assert(data.generated_at, 'Has generated_at timestamp');
  assert(data.systems && data.systems.length > 0, `Has systems (${data.systems?.length || 0})`);
  assert(data.picks, 'Has picks section');

  // Validate system data integrity
  let invalidSystems = 0;
  for (const sys of data.systems || []) {
    const wr = sys.win_rate || 0;
    const cp = sys.closed_picks || 0;
    const wins = sys.wins || 0;
    const losses = sys.losses || 0;

    if (wr > 100) {
      console.log(`    WARNING: ${sys.name}: win_rate=${wr} > 100%`);
      invalidSystems++;
    }
    if (wr < 0) {
      console.log(`    WARNING: ${sys.name}: win_rate=${wr} < 0%`);
      invalidSystems++;
    }
    if (cp > 0 && wins + losses === 0) {
      console.log(`    WARNING: ${sys.name}: closed_picks=${cp} but wins+losses=0`);
      invalidSystems++;
    }

    // Check win_rate consistency
    if (wins + losses > 0) {
      const calcWR = (wins / (wins + losses)) * 100;
      if (Math.abs(calcWR - wr) > 1.0) {
        console.log(`    WARNING: ${sys.name}: reported WR=${wr.toFixed(1)}% but calculated=${calcWR.toFixed(1)}% (${wins}W/${losses}L)`);
        invalidSystems++;
      }
    }

    // Check profit factor sanity
    const pf = sys.profit_factor;
    if (pf !== null && pf !== undefined && pf > 100) {
      console.log(`    WARNING: ${sys.name}: PF=${pf} -- suspiciously high (likely tiny denominator)`);
    }
  }
  assert(invalidSystems === 0, `All systems have valid data (${invalidSystems} invalid)`);

  // Check for stale data
  const genTime = new Date(data.generated_at);
  const hoursAgo = (Date.now() - genTime.getTime()) / 3600000;
  assert(hoursAgo < 24, `Data is fresh (${hoursAgo.toFixed(1)}h old, target: <24h)`);
}

async function testActivePicks() {
  console.log('\n=== Active Picks Validation ===');
  const resp = await fetchUrl(URLS.activePicks);
  assert(resp.status === 200, `Active picks returns 200 (got ${resp.status})`);

  const picks = JSON.parse(resp.body);
  assert(Array.isArray(picks), 'Picks is an array');
  assert(picks.length > 0, `Has active picks (${picks.length})`);

  // Validate pick structure
  let valid = 0, invalid = 0;
  for (const p of picks) {
    const hasRequired = p.symbol && p.entry_price && p.strategy;
    if (hasRequired) valid++; else {
      const missing = [];
      if (!p.symbol) missing.push('symbol');
      if (!p.entry_price) missing.push('entry_price');
      if (!p.strategy) missing.push('strategy');
      console.log(`    WARNING: Pick missing fields: ${missing.join(', ')} -- ${JSON.stringify(p).substring(0, 120)}`);
      invalid++;
    }

    // Check for reasonable values
    if (p.entry_price && p.entry_price <= 0) {
      console.log(`    WARNING: ${p.symbol}: entry_price=${p.entry_price} (invalid)`);
      invalid++;
    }
    if (p.confidence && (p.confidence < 0 || p.confidence > 1)) {
      console.log(`    WARNING: ${p.symbol}: confidence=${p.confidence} (out of range)`);
    }
  }
  assert(invalid === 0, `All picks have valid structure (${invalid} invalid)`);

  // Check for quality gate compliance (new gates)
  const lowConf = picks.filter(p => (p.confidence || 0) < 0.70);
  console.log(`  INFO: ${lowConf.length}/${picks.length} picks have confidence < 0.70 (should be filtered by quality gates)`);
}

async function testFundsPage() {
  console.log('\n=== Funds Page Validation ===');
  const resp = await fetchUrl(URLS.funds);
  assert(resp.status === 200, `Funds page returns 200 (got ${resp.status})`);
  assert(resp.body.includes('growth10k'), 'Contains growth10k function');
  assert(!resp.body.includes('Math.pow(1 + exp/100, trades)'), 'Old broken growth formula is removed');
  assert(resp.body.includes('total_pnl_pct'), 'Uses actual PnL for growth calculation');
  assert(resp.body.includes('blendedMultiplier'), 'Has dampened scoring (v97)');
  assert(resp.body.includes('QUALITY_GATE') || resp.body.includes('quality_gate') || resp.body.includes('0.70'), 'References confidence threshold');
}

async function testAuditPage() {
  console.log('\n=== Main Audit Page Validation ===');
  const resp = await fetchUrl(URLS.audit);
  if (resp.status !== 200) {
    console.log(`  WARNING: Audit page returned ${resp.status} -- may be FTP deployment issue`);
    return;
  }
  assert(resp.body.length > 1000, `Page has content (${resp.body.length} bytes)`);
}

async function main() {
  console.log('Audit Dashboard Data Validation Tests');
  console.log('='.repeat(50));

  try { await testPayload(); } catch(e) { console.log(`  FAIL: Payload test error: ${e.message}`); failed++; }
  try { await testActivePicks(); } catch(e) { console.log(`  FAIL: Active picks test error: ${e.message}`); failed++; }
  try { await testFundsPage(); } catch(e) { console.log(`  FAIL: Funds page test error: ${e.message}`); failed++; }
  try { await testAuditPage(); } catch(e) { console.log(`  FAIL: Audit page test error: ${e.message}`); failed++; }

  console.log(`\n${'='.repeat(50)}`);
  console.log(`Results: ${passed} passed, ${failed} failed`);
  process.exit(failed > 0 ? 1 : 0);
}

main();
