/**
 * Debug why the main path (find digit sibling in flex-col) fails.
 * We replay the exact algorithm on the live page (post-hydration) and report.
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const URL = 'https://findtorontoevents.ca/';
const LOCAL_HTML = path.join(__dirname, '..', 'TORONTOEVENTS_ANTIGRAVITY', 'index.html');

(async () => {
  const html = fs.readFileSync(LOCAL_HTML, 'utf8');
  const browser = await chromium.launch({ headless: true });
  const page = await (await browser.newContext()).newPage();
  await page.route('https://findtorontoevents.ca/', async (r) => {
    if (r.request().resourceType() === 'document') {
      await r.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: html });
    } else { await r.continue(); }
  });
  await page.goto(URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForFunction(() => !!document.getElementById('tbd-toggle'), { timeout: 30000 }).catch(()=>{});
  await page.waitForTimeout(7000);

  const out = await page.evaluate(() => {
    const trace = [];
    const cw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null, false);
    let ct;
    while ((ct = cw.nextNode())) {
      const raw = (ct.textContent || '');
      if (raw.toLowerCase().indexOf('events found') === -1) continue;
      trace.push({ step: 'found-text-node', raw });
      const labelSpan = ct.parentElement;
      trace.push({
        step: 'labelSpan',
        tag: labelSpan ? labelSpan.tagName : null,
        class: labelSpan ? (labelSpan.className||'').substring(0,80) : null,
        text: labelSpan ? (labelSpan.textContent||'').substring(0,80) : null,
      });
      const flexDiv = labelSpan ? labelSpan.parentElement : null;
      trace.push({
        step: 'flexDiv',
        tag: flexDiv ? flexDiv.tagName : null,
        class: flexDiv ? (flexDiv.className||'').substring(0,80) : null,
        childCount: flexDiv ? flexDiv.children.length : null,
      });
      if (flexDiv) {
        const kids = flexDiv.children;
        for (let i = 0; i < kids.length; i++) {
          const k = kids[i];
          const kt = (k.textContent||'').trim();
          trace.push({
            step: `kid[${i}]`,
            tag: k.tagName, class: (k.className||'').substring(0,60),
            childCount: k.children.length,
            textPrefix: kt.substring(0, 40),
            isLabelSpan: k === labelSpan,
            childZeroAndDigit: k.children.length === 0 && /^\d+$/.test(kt),
          });
        }
      }
      break;
    }
    return trace;
  });

  console.log(JSON.stringify(out, null, 2));
  await browser.close();
})();
