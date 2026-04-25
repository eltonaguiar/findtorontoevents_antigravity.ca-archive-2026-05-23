const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ headless: true });
  const p = await (await b.newContext()).newPage();
  await p.goto('https://findtorontoevents.ca/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await p.waitForTimeout(8000);

  const out = await p.evaluate(() => {
    // Find span containing pure digits with glow-text
    const cands = Array.from(document.querySelectorAll('.glow-text')).filter(g =>
      /^\d+$/.test((g.textContent||'').trim())
    );
    if (cands.length === 0) return { error: 'no digit glow-text' };
    const counter = cands[0];

    // Walk up 6 ancestors and dump their structure
    const chain = [];
    let el = counter;
    for (let i = 0; i < 7 && el; i++) {
      chain.push({
        i, tag: el.tagName, id: el.id || '',
        class: (el.className||'').substring(0, 100),
        childCount: el.children.length,
        firstHtml: el.outerHTML.substring(0, 500)
      });
      el = el.parentElement;
    }
    return { chain, counterText: counter.textContent.trim() };
  });

  console.log('Counter value:', out.counterText);
  console.log('\nAncestor chain (counter → 6 levels up):');
  out.chain.forEach(c => {
    console.log(`\n[Level ${c.i}] <${c.tag}> id="${c.id}" class="${c.class}" children=${c.childCount}`);
    console.log('  ', c.firstHtml.replace(/\n\s*/g, ' '));
  });
  await b.close();
})();
