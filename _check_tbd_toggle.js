const { chromium } = require('@playwright/test');
(async () => {
  const b = await chromium.launch({ headless: true });
  const p = await b.newPage();
  await p.goto('https://findtorontoevents.ca/', { waitUntil: 'networkidle', timeout: 40000 });
  const info = await p.evaluate(() => {
    const fc = document.getElementById('custom-filter-controls');
    const btns = fc ? Array.from(fc.querySelectorAll('button')).map(b => ({ id: b.id, text: b.textContent.trim().substring(0, 60), classes: b.className })) : [];
    const body = document.body;
    const allFilterBtns = Array.from(body.querySelectorAll('[class*="filter-toggle"]')).map(b => ({ id: b.id, text: b.textContent.trim().substring(0, 60), tag: b.tagName }));
    const todayStart = window.__todayStart ? window.__todayStart.toISOString() : 'NOT SET';
    const rawLen = window.__RAW_EVENTS__ ? window.__RAW_EVENTS__.length : 0;
    return { fcExists: !!fc, btns, allFilterBtns, todayStart, rawLen };
  });
  console.log(JSON.stringify(info, null, 2));
  await b.close();
})().catch(e => console.error('ERROR:', e.message));
