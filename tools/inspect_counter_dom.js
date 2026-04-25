/**
 * Quick diagnostic script: load the live site with Playwright and
 * inspect the exact DOM structure of the "EVENTS FOUND" counter.
 *
 * Run: node tools/inspect_counter_dom.js
 */
const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();

  console.log('Loading https://findtorontoevents.ca/ ...');
  await page.goto('https://findtorontoevents.ca/', { waitUntil: 'domcontentloaded', timeout: 60000 });

  // Wait for the tbd-toggle to appear (overlay filter ran)
  await page.waitForFunction(() => !!document.getElementById('tbd-toggle'), { timeout: 25000 }).catch(() => {});
  await page.waitForTimeout(8000);

  const result = await page.evaluate(() => {
    // 1. Find ALL text that contains "events found" (case-insensitive)
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
    const hits = [];
    let node;
    while ((node = walker.nextNode())) {
      const t = (node.textContent || '').trim();
      if (t.toLowerCase().includes('events found') || t.toLowerCase().includes('event')) {
        if (t.length < 100) { // avoid dumping huge text blocks
          // Walk up to capture the ancestor chain
          let el = node.parentElement;
          const chain = [];
          for (let i = 0; i < 6 && el; i++) {
            chain.push({
              tag: el.tagName,
              id: el.id || '',
              classes: el.className || '',
              text: (el.textContent || '').trim().substring(0, 80),
              html: el.outerHTML.substring(0, 200),
            });
            el = el.parentElement;
          }
          hits.push({ textContent: t, chain });
        }
      }
    }

    // 2. Also look for any element with purely digit text near "found"
    const allEls = document.querySelectorAll('*');
    const digitEls = [];
    for (const el of Array.from(allEls)) {
      const t = (el.textContent || '').trim();
      if (/^\d+$/.test(t) && el.children.length === 0) {
        digitEls.push({
          tag: el.tagName,
          classes: el.className || '',
          text: t,
          parentHtml: (el.parentElement?.outerHTML || '').substring(0, 300),
        });
      }
    }

    // 3. Count visible cards + sample what the selector is actually matching
    const cards = document.querySelectorAll('[class*="glass-panel"]:not(.animate-pulse), [class*="event-card"], [class*="EventCard"]');
    let visible = 0;
    const sampleMatches = [];
    for (const c of Array.from(cards)) {
      const heading = c.querySelector('h2, h3');
      if (sampleMatches.length < 25) {
        sampleMatches.push({
          className: (c.className || '').toString().substring(0, 140),
          heading: heading ? (heading.textContent || '').trim().substring(0, 80) : '(none)',
          inEventFeed: !!c.closest('#event-feed-section'),
          nearestGroup: !!c.closest('.group'),
        });
      }
      if (!heading) continue;
      if (c.classList.contains('event-card-hidden')) continue;
      const g = c.closest('.group');
      if (g && g.style.display === 'none') continue;
      visible++;
    }

    return {
      hits: hits.slice(0, 10),
      digitEls: digitEls.slice(0, 20),
      visibleCards: visible,
      totalMatchedBySelector: cards.length,
      sampleMatches,
    };
  });

  console.log('\n=== Visible cards:', result.visibleCards);
  console.log('=== Total matched by selector:', result.totalMatchedBySelector);

  console.log('\n=== Text nodes containing "events" / "found" ===');
  result.hits.forEach((h, i) => {
    console.log(`\n[Hit ${i}] "${h.textContent}"`);
    h.chain.forEach((c, j) => {
      console.log(`  Level ${j}: <${c.tag}> id="${c.id}" class="${c.classes.substring(0, 60)}"`);
      console.log(`    text: "${c.text}"`);
      console.log(`    html: ${c.html}`);
    });
  });

  console.log('\n=== Digit-only leaf elements ===');
  result.digitEls.forEach((d, i) => {
    console.log(`\n[Digit ${i}] <${d.tag}> text="${d.text}" class="${d.classes.substring(0, 60)}"`);
    console.log(`  parentHtml: ${d.parentHtml}`);
  });

  console.log('\n=== Selector Sample Matches (first 25) ===');
  result.sampleMatches.forEach((m, i) => {
    console.log(`\n[Match ${i}] heading="${m.heading}"`);
    console.log(`  inEventFeed=${m.inEventFeed}, nearestGroup=${m.nearestGroup}`);
    console.log(`  className=${m.className}`);
  });

  await browser.close();
})();
