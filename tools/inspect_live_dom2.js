const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ headless: true });
  const p = await (await b.newContext()).newPage();
  await p.goto('https://findtorontoevents.ca/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await p.waitForTimeout(8000);

  const out = await p.evaluate(() => {
    const glows = Array.from(document.querySelectorAll('.glow-text')).map(g => ({
      tag: g.tagName, text: (g.textContent||'').trim().substring(0,80),
      className: g.className.substring(0, 80)
    }));

    const all = Array.from(document.querySelectorAll('*'));
    const ef = [];
    for (const el of all) {
      const t = (el.textContent || '').trim();
      if (t.toLowerCase().includes('events found') && t.length < 120 && el.children.length <= 3) {
        ef.push({
          tag: el.tagName, text: t.substring(0, 100),
          className: (el.className||'').substring(0, 80),
          html: el.outerHTML.substring(0, 500)
        });
      }
    }

    // Find candidate date/category buttons
    const labels = ['Today','Tomorrow','Dating','All','Music','Tonight','This Week'];
    const found = {};
    for (const lab of labels) {
      const btns = Array.from(document.querySelectorAll('button, [role="tab"], a, [data-category]'));
      for (const b of btns) {
        const t = (b.textContent || '').trim();
        if (t === lab || t.toLowerCase() === lab.toLowerCase()) {
          found[lab] = {
            tag: b.tagName, role: b.getAttribute('role'),
            class: (b.className||'').substring(0, 100),
            outer: b.outerHTML.substring(0, 280)
          };
          break;
        }
      }
    }

    return { glows, ef: ef.slice(0,8), buttons: found };
  });

  console.log('GLOW-TEXT elements:'); out.glows.forEach((g,i) => console.log(`[${i}]`, g));
  console.log('\n"Events Found" containers (top 8):');
  out.ef.forEach((e,i) => { console.log(`\n[${i}] <${e.tag}> class="${e.className}"`); console.log('  text:', e.text); console.log('  html:', e.html); });
  console.log('\nButtons by label:'); for (const k of Object.keys(out.buttons)) console.log(`  ${k}:`, out.buttons[k]);
  await b.close();
})();
