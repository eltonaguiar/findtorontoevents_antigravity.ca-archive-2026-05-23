#!/usr/bin/env python3
"""
Patch thumbnail system on findtorontoevents.ca and torontoevent.net
to match tdotevent.ca's working full-width banner implementation.

Removes:
  - GHOST CARD FIX CSS hack
  - 56x56 thumbnail CSS
  - card-thumb-placeholder emoji system
  - startThumbnailEnforcer interval
  - flex-direction:row manipulation

Adds:
  - Full-width banner thumbnail CSS (width:100%, height:160px)
  - Clean applyThumbnails that inserts at card top
  - Only real images, no emoji placeholders
"""

import re
import sys
import os


# ── The replacement CSS (from tdotevent.ca) ─────────────────────────────
NEW_THUMB_CSS = """\
/* Thumbnail mode: show real event images as full-width banners on cards */
  .card-thumbnail {
    display: none;
    width: 100%;
    height: 120px;
    object-fit: cover;
    border-radius: 12px 12px 0 0;
    flex-shrink: 0;
  }
  @media (min-width: 640px) {
    .card-thumbnail { height: 140px; }
  }
  .thumbnails-on .card-thumbnail {
    display: block;
  }
  /* Ensure card has proper layout for banner thumbnail */
  .thumbnails-on [class*="glass-panel"]:not(.animate-pulse) {
    overflow: hidden;
  }
  /* Ghost card fix: prevent title squeeze when thumbnail takes space */
  .thumbnails-on [class*="glass-panel"]:not(.animate-pulse) h3 {
    flex-shrink: 0;
    min-height: 2.75em;
  }
  /* Ghost card fix: hide card containers without titles (React hydration failure) */
  [class*="glass-panel"]:not(.animate-pulse):not(:has(h3)):not(:has(h2)) {
    display: none !important;
  }"""

# ── The replacement JS function (from tdotevent.ca) ─────────────────────
NEW_APPLY_FN = """\
function applyThumbnails() {
    if (thumbnailsEnabled) {
      document.body.classList.add('thumbnails-on');
    } else {
      document.body.classList.remove('thumbnails-on');
      return;
    }
    var cards = document.querySelectorAll('[class*="glass-panel"]:not(.animate-pulse), [class*="event-card"], [class*="EventCard"]');
    cards.forEach(function(card) {
      if (card.querySelector('.card-thumbnail')) return;
      var titleEl = card.querySelector('h2, h3, [class*="title"], [class*="Title"]');
      if (!titleEl) return;
      var title = (titleEl.textContent || '').trim();
      if (!title) return;
      var imageUrl = null;
      if (window.__RAW_EVENTS__) {
        var ev = window.__RAW_EVENTS__.find(function(e) {
          return (e.title || '').toLowerCase().includes(title.toLowerCase().substring(0, 15));
        });
        if (ev) {
          imageUrl = ev.image || ev.imageUrl || ev.thumbnail || null;
        }
      }
      if (!imageUrl) return;
      var thumb = document.createElement('img');
      thumb.className = 'card-thumbnail';
      thumb.src = imageUrl;
      thumb.alt = title;
      thumb.loading = 'lazy';
      thumb.onerror = function() {
        if (this.parentNode) this.parentNode.removeChild(this);
      };
      card.insertBefore(thumb, card.firstChild);
    });
  }"""


def find_function_end(html, start_pos):
    """Find the closing brace of a function starting at start_pos."""
    brace_count = 0
    started = False
    for i in range(start_pos, len(html)):
        if html[i] == '{':
            brace_count += 1
            started = True
        elif html[i] == '}':
            brace_count -= 1
            if started and brace_count == 0:
                return i + 1
    return start_pos


def patch_file(filepath, label):
    """Patch a site's index.html to use tdotevent.ca's thumbnail system."""

    if not os.path.exists(filepath):
        print(f'  [{label}] File not found, skipping')
        return False

    with open(filepath, 'r', encoding='utf-8') as f:
        html = f.read()

    original_size = len(html)
    print(f'\n{"="*60}')
    print(f'  Patching {label} ({original_size} bytes)')
    print(f'{"="*60}')

    changes = 0

    # ─── PATCH A: Remove GHOST CARD FIX CSS block ─────────────────
    if 'GHOST CARD FIX' in html:
        # Find the comment and remove everything until we hit a line
        # that doesn't look like it's part of the CSS block
        start = html.find('/* GHOST CARD FIX')
        if start >= 0:
            # Find the end: look for the last closing brace in this block
            # The block ends with a rule for mt-auto followed by }
            end = start
            pos = start
            while True:
                next_close = html.find('}', pos + 1)
                if next_close < 0:
                    break
                # Check if there's another CSS rule starting after this brace
                after = html[next_close + 1:next_close + 100].lstrip()
                if after.startswith('.glass-panel') or after.startswith('/*'):
                    pos = next_close
                    end = next_close + 1
                    continue
                else:
                    end = next_close + 1
                    break

            if end > start:
                # Also remove any trailing whitespace/newlines
                while end < len(html) and html[end] in '\r\n ':
                    end += 1
                html = html[:start] + html[end:]
                print(f'  [OK] Removed GHOST CARD FIX CSS block ({end - start} chars)')
                changes += 1
            else:
                print(f'  [WARN] Found GHOST CARD FIX comment but could not determine block end')
    else:
        print(f'  [INFO] No GHOST CARD FIX CSS found')

    # ─── PATCH B: Replace thumbnail CSS ───────────────────────────
    # Find the old .card-thumbnail CSS block (with 56px dimensions)
    thumb_css_comment = html.find('/* Thumbnail mode:')
    if thumb_css_comment < 0:
        thumb_css_comment = html.find('.card-thumbnail {')
        if thumb_css_comment >= 0:
            # Back up to find any comment before it
            prev_comment = html.rfind('/*', max(0, thumb_css_comment - 200), thumb_css_comment)
            if prev_comment >= 0:
                thumb_css_comment = prev_comment

    if thumb_css_comment >= 0:
        # Find the end of the thumbnail CSS section
        # It ends after .thumbnails-on .card-thumb-placeholder { ... }
        # or .thumbnails-on .card-thumbnail { ... } if no placeholder
        end_pos = thumb_css_comment

        # Walk through the CSS blocks
        pos = thumb_css_comment
        for _ in range(10):  # max 10 CSS blocks
            next_brace = html.find('{', pos)
            if next_brace < 0 or next_brace > thumb_css_comment + 2000:
                break
            close_brace = html.find('}', next_brace)
            if close_brace < 0:
                break
            end_pos = close_brace + 1
            pos = close_brace + 1

            # Check what comes next
            remaining = html[pos:pos + 100].strip()
            if (remaining.startswith('.card-thumb') or
                remaining.startswith('.thumbnails-on .card-thumb') or
                remaining.startswith('@media') or
                remaining.startswith('/* Generated') or
                remaining.startswith('/* Ensure')):
                continue
            else:
                break

        if end_pos > thumb_css_comment:
            old_css = html[thumb_css_comment:end_pos]
            html = html[:thumb_css_comment] + NEW_THUMB_CSS + html[end_pos:]
            print(f'  [OK] Replaced thumbnail CSS ({len(old_css)} chars -> {len(NEW_THUMB_CSS)} chars)')
            changes += 1
        else:
            print(f'  [WARN] Could not determine thumbnail CSS block boundaries')
    else:
        if 'width: 100%' in html and '.card-thumbnail' in html:
            print(f'  [INFO] Thumbnail CSS already appears to be full-width')
        else:
            print(f'  [WARN] Could not locate thumbnail CSS section')

    # ─── PATCH C: Replace applyThumbnails function ────────────────
    fn_start = html.find('function applyThumbnails()')
    if fn_start < 0:
        fn_start = html.find('function applyThumbnails ()')

    if fn_start >= 0:
        fn_end = find_function_end(html, fn_start)
        old_fn = html[fn_start:fn_end]

        if 'thumbnailsEnabled' in old_fn or 'thumbnails-on' in old_fn:
            html = html[:fn_start] + NEW_APPLY_FN + html[fn_end:]
            print(f'  [OK] Replaced applyThumbnails function ({len(old_fn)} -> {len(NEW_APPLY_FN)} chars)')
            changes += 1
        else:
            print(f'  [WARN] Found applyThumbnails but content does not match expected')
    else:
        print(f'  [WARN] Could not find applyThumbnails function')

    # ─── PATCH D: Remove startThumbnailEnforcer ───────────────────
    enforcer_start = html.find('function startThumbnailEnforcer')
    if enforcer_start >= 0:
        enforcer_end = find_function_end(html, enforcer_start)

        # Also remove the _thumbInterval variable before it
        pre_start = html.rfind('var _thumbInterval', max(0, enforcer_start - 200), enforcer_start)
        if pre_start >= 0:
            enforcer_start = pre_start

        html = html[:enforcer_start] + html[enforcer_end:]
        print(f'  [OK] Removed startThumbnailEnforcer function')
        changes += 1
    else:
        print(f'  [INFO] No startThumbnailEnforcer found')

    # ─── PATCH E: Clean up references ─────────────────────────────
    old_len = len(html)
    html = html.replace('startThumbnailEnforcer();', '')
    html = html.replace('startThumbnailEnforcer()', '')
    if len(html) != old_len:
        print(f'  [OK] Removed startThumbnailEnforcer() calls')

    # ─── PATCH F: Remove leftover .card-thumb-placeholder CSS ─────
    leftover = re.findall(r'\.card-thumb-placeholder\s*\{[^}]*\}', html)
    for lf in leftover:
        html = html.replace(lf, '')
        print(f'  [OK] Removed leftover .card-thumb-placeholder CSS rule')

    # Also remove .thumbnails-on .card-thumb-placeholder rules
    leftover2 = re.findall(r'\.thumbnails-on\s+\.card-thumb-placeholder\s*\{[^}]*\}', html)
    for lf in leftover2:
        html = html.replace(lf, '')
        print(f'  [OK] Removed leftover .thumbnails-on .card-thumb-placeholder CSS rule')

    # ─── PATCH F2: Remove old ghost card CSS from v1/v2 ──
    old_article_rules = re.findall(r'article\[aria-label[^\}]*\}', html)
    for rule in old_article_rules:
        html = html.replace(rule, '')
        print(f'  [OK] Removed old article[aria-label] CSS rule')

    # Remove old v2 ghost rule that included :not(:has(button)) — too strict
    old_v2 = re.findall(r'\[class\*="glass-panel"\][^{]*:not\(:has\(button\)\)[^}]*\}', html)
    for rule in old_v2:
        html = html.replace(rule, '')
        print(f'  [OK] Removed old v2 ghost card CSS rule (had :not(:has(button)))')

    # ─── PATCH G: Ghost card fix (hides parent wrappers of hidden cards) ────
    ghost_fix_js = """
  // Ghost card fix v4: hide PARENT WRAPPERS of hidden cards.
  // The filter system hides the inner glass-panel card (display:none) but
  // leaves the parent wrapper (div.relative.h-[320px]) and grandparent
  // (div.relative.group.h-[400px]) visible, creating blank 286x320 spaces.
  // This JS propagates the hidden state up to the grandparent wrapper.
  function fixGhostCards() {
    var cards = document.querySelectorAll('[class*="glass-panel"]:not(.animate-pulse)');
    var hidden = 0;
    var restored = 0;
    cards.forEach(function(card) {
      var parent = card.parentElement;
      var gp = parent ? parent.parentElement : null;
      if (!parent || !gp) return;
      var cardStyle = window.getComputedStyle(card);
      var cardHidden = cardStyle.display === 'none' || card.offsetWidth === 0;
      if (cardHidden) {
        if (gp.style.display !== 'none') {
          gp.style.display = 'none';
          gp.setAttribute('data-ghost-hidden', '1');
          hidden++;
        }
      } else {
        if (gp.getAttribute('data-ghost-hidden')) {
          gp.style.display = '';
          gp.removeAttribute('data-ghost-hidden');
          restored++;
        }
      }
    });
    if (hidden > 0) console.log('[GHOST FIX] Hidden ' + hidden + ' blank card wrappers');
    if (restored > 0) console.log('[GHOST FIX] Restored ' + restored + ' card wrappers');
    return hidden;
  }
  // Run after filters apply (filters run at various times during page load)
  [2000, 4000, 6000, 8000, 12000, 20000].forEach(function(delay) {
    setTimeout(fixGhostCards, delay);
  });
  // Re-run when DOM changes (e.g. filter toggle shows/hides cards)
  var _ghostObserver = new MutationObserver(function() {
    clearTimeout(window._ghostFixTimeout);
    window._ghostFixTimeout = setTimeout(fixGhostCards, 300);
  });
  if (document.body) {
    _ghostObserver.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['style', 'class'] });
  }
"""
    script_block = '\n<script>\n' + ghost_fix_js.strip() + '\n</script>\n'

    if 'fixGhostCards' in html:
        # Replace existing ghost fix script block (v1 targeted articles, v2 targets glass-panel)
        old_start = html.find('// Ghost card fix:')
        if old_start < 0:
            old_start = html.find('function fixGhostCards')
        if old_start >= 0:
            # Find the <script> tag before it
            script_tag = html.rfind('<script>', max(0, old_start - 50), old_start)
            # Find the </script> tag after it
            script_end = html.find('</script>', old_start)
            if script_tag >= 0 and script_end >= 0:
                script_end += len('</script>')
                html = html[:script_tag] + script_block + html[script_end:]
                print(f'  [OK] Replaced ghost card fix JS (v2: targets glass-panel cards)')
                changes += 1
            else:
                print(f'  [WARN] Found fixGhostCards but could not determine script block boundaries')
        else:
            print(f'  [WARN] fixGhostCards string present but function not found')
    else:
        # Insert as a NEW script block before </body>
        insert_marker = html.rfind('</body>')
        if insert_marker < 0:
            insert_marker = html.rfind('</html>')
        if insert_marker > 0:
            html = html[:insert_marker] + script_block + html[insert_marker:]
            print(f'  [OK] Added ghost card fix JS ({len(script_block)} chars)')
            changes += 1
        else:
            print(f'  [WARN] Could not find </body> or </html> to inject ghost fix')

    # ─── Verification ─────────────────────────────────────────────
    has_flex_dir = 'target.style.flexDirection' in html
    has_ghost_fix = 'GHOST CARD FIX' in html
    has_56px = '56px' in html and '.card-thumbnail' in html
    has_placeholder = 'card-thumb-placeholder' in html
    has_fullwidth = 'width: 100%' in html and '.card-thumbnail' in html
    has_enforcer = 'startThumbnailEnforcer' in html
    has_card_insert = 'card.insertBefore(thumb, card.firstChild)' in html
    has_ghost_hydration = 'fixGhostCards' in html
    has_ghost_css = ':not(:has(h3))' in html

    print(f'\n  Verification:')
    print(f'    flexDirection in JS:          {has_flex_dir} (want: False)')
    print(f'    GHOST CARD FIX CSS:           {has_ghost_fix} (want: False)')
    print(f'    56px thumbnail size:          {has_56px} (want: False)')
    print(f'    card-thumb-placeholder:       {has_placeholder} (want: False)')
    print(f'    Full-width thumbnails:        {has_fullwidth} (want: True)')
    print(f'    startThumbnailEnforcer:       {has_enforcer} (want: False)')
    print(f'    card.insertBefore at top:     {has_card_insert} (want: True)')
    print(f'    Ghost card hydration JS:      {has_ghost_hydration} (want: True)')
    print(f'    Ghost card CSS :has() hide:   {has_ghost_css} (want: True)')
    print(f'    Total changes: {changes}')
    print(f'    File size: {original_size} -> {len(html)} bytes')

    # Check for problems
    problems = []
    if has_flex_dir:
        problems.append('flexDirection still present')
    if has_ghost_fix:
        problems.append('GHOST CARD FIX still present')
    if has_placeholder:
        problems.append('card-thumb-placeholder still present')
    if not has_fullwidth:
        problems.append('full-width thumbnails not found')
    if not has_card_insert:
        problems.append('card.insertBefore not found')

    if problems:
        print(f'\n  [WARN] Remaining issues: {", ".join(problems)}')

    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(html)

    return changes > 0


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Patch thumbnail system')
    parser.add_argument('--fte', default='/tmp/fte_index.html',
                        help='Path to findtorontoevents.ca index.html')
    parser.add_argument('--tnet', default='/tmp/tnet_index.html',
                        help='Path to torontoevent.net index.html')
    args = parser.parse_args()

    fte_ok = patch_file(args.fte, 'findtorontoevents.ca')
    tnet_ok = patch_file(args.tnet, 'torontoevent.net')

    if not fte_ok and not tnet_ok:
        print('\n[ERROR] No patches applied to either site!')
        sys.exit(1)

    print('\n[DONE] Patching complete')
