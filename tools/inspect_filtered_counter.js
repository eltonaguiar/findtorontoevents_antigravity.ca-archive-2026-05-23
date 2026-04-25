/**
 * Apply Today + Dating filters, then dump the DOM around the
 * "events found" counter and the visible-card breakdown.
 *
 * Run: node tools/inspect_filtered_counter.js
 */
const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });

  console.log('Loading https://findtorontoevents.ca/ ...');
  await page.goto('https://findtorontoevents.ca/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForFunction(() => !!document.getElementById('tbd-toggle'), { timeout: 25000 }).catch(() => {});
  await page.waitForTimeout(8000);

  // Try to click Today + Dating buttons by visible text
  const tryClick = async (label) => {
    const ok = await page.evaluate((label) => {
      const candidates = Array.from(document.querySelectorAll('button, [role="tab"], [data-category], [data-filter], a'));
      for (const el of candidates) {
        const t = (el.textContent || '').trim();
        if (t.toLowerCase() === label.toLowerCase() || t.toLowerCase() === label.toLowerCase() + ' ') {
          el.click();
          return el.outerHTML.substring(0, 200);
        }
      }
      // fallback: contains
      for (const el of candidates) {
        const t = (el.textContent || '').trim().toLowerCase();
        if (t === label.toLowerCase()) {
          el.click();
          return el.outerHTML.substring(0, 200);
        }
      }
      return null;
    }, label);
    console.log(`Click "${label}":`, ok ? 'CLICKED — ' + ok.substring(0, 100) : 'NOT FOUND');
    await page.waitForTimeout(1500);
  };

  await tryClick('Today');
  await tryClick('Dating');
  await page.waitForTimeout(3000);

  const result = await page.evaluate(() => {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
    const hits = [];
    let node;
    while ((node = walker.nextNode())) {
      const t = (node.textContent || '').trim();
      const lower = t.toLowerCase();
      if (
        (lower.includes('events found') ||
          /^\d+\s+events?\s+found/i.test(t) ||
          /\d+\s+events?\b/i.test(t)) &&
        t.length < 200
      ) {
        let el = node.parentElement;
        const chain = [];
        for (let i = 0; i < 5 && el; i++) {
          chain.push({
            tag: el.tagName,
            classes: (el.className || '').toString().substring(0, 100),
            html: el.outerHTML.substring(0, 350),
          });
          el = el.parentElement;
        }
        hits.push({ text: t, chain });
      }
    }

    const cards = document.querySelectorAll('[class*="glass-panel"]:not(.animate-pulse), [class*="event-card"], [class*="EventCard"]');
    let visible = 0, hiddenClass = 0, hiddenGroup = 0;
    const visibleTitles = [];
    for (const c of Array.from(cards)) {
      const h = c.querySelector('h2, h3');
      if (!h?.textContent?.trim()) continue;
      const isClass = c.classList.contains('event-card-hidden');
      const g = c.closest('.group');
      const isGroup = !!(g && g.style.display === 'none');
      if (isClass) hiddenClass++;
      else if (isGroup) hiddenGroup++;
      else { visible++; visibleTitles.push(h.textContent.trim().substring(0, 60)); }
    }

    // ALSO check what React/Next.js may have rendered as the counter (any digit-leaf adjacent to "events" text)
    return {
      hits: hits.slice(0, 15),
      cards: { total: cards.length, visible, hiddenClass, hiddenGroup },
      visibleTitles,
    };
  });

  console.log('\n=== Card breakdown ===');
  console.log(JSON.stringify(result.cards, null, 2));
  console.log('\n=== Visible titles ===');
  result.visibleTitles.forEach((t, i) => console.log(`  [${i}] ${t}`));
  console.log('\n=== Text hits ===');
  result.hits.forEach((h, i) => {
    console.log(`\n[${i}] "${h.text}"`);
    h.chain.forEach((c, j) =>
      console.log(`  L${j} <${c.tag}> class="${c.classes.substring(0, 80)}"\n     ${c.html.substring(0, 250)}`)
    );
  });

  await browser.close();
})();
