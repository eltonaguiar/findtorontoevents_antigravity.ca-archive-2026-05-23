/**
 * Video Manager for MovieShows3
 *
 * Fixes:
 * 1. ENFORCE: Only ONE video plays at a time
 * 2. SCROLL: Pause during scroll, resume autoplay when scroll settles on a slide
 * 3. STATE SYNC: Detect autoplay failures and show a play overlay button
 * 4. MEMORY: Unload distant iframes, clean up stale instances
 *
 * Architecture:
 * - This script runs AFTER React hydration as a DOM-level patch
 * - React manages iframe creation/removal via isActive state
 * - This script adds: scroll-aware pause/resume, autoplay recovery, memory cleanup
 * - Uses YouTube postMessage API for play/pause commands
 * - Uses MutationObserver to track React's iframe additions
 */
(function () {
  'use strict';

  var CONFIG = {
    BUFFER_SLIDES: 1,            // Adjacent slides to keep loaded (but paused)
    SCROLL_END_DELAY: 350,       // ms after last scroll event to consider scroll "ended"
    SCROLL_PAUSE_DELAY: 50,      // ms into scrolling before pausing active video
    PERIODIC_CLEANUP_MS: 5000,   // Safety-net periodic enforcement
    AUTOPLAY_CHECK_DELAY: 3000,  // ms after iframe load to check if autoplay worked
    DEBUG: false
  };

  function log() {
    if (CONFIG.DEBUG) {
      console.log.apply(console, ['[VM]'].concat(Array.from(arguments)));
    }
  }

  // ---- State ----
  var scrollContainer = null;
  var isScrolling = false;
  var scrollEndTimer = null;
  var scrollPauseTimer = null;
  var lastActiveIndex = -1;

  // ---- YouTube postMessage helpers ----

  function ytCommand(iframe, cmd) {
    if (!iframe || !iframe.contentWindow) return;
    if (!iframe.src || iframe.src === 'about:blank') return;
    try {
      iframe.contentWindow.postMessage(
        JSON.stringify({ event: 'command', func: cmd, args: [] }),
        '*'
      );
    } catch (e) { /* cross-origin expected */ }
  }

  function pauseIframe(iframe) { ytCommand(iframe, 'pauseVideo'); }
  function playIframe(iframe)  { ytCommand(iframe, 'playVideo'); }

  /**
   * Listen for YouTube player state change messages.
   * State codes: -1=unstarted, 0=ended, 1=playing, 2=paused, 3=buffering, 5=cued
   */
  var playerStates = {};  // slideIndex -> last known state
  window.addEventListener('message', function (event) {
    if (!event.data || typeof event.data !== 'string') return;
    try {
      var data = JSON.parse(event.data);
      if (data.event === 'onStateChange' || data.event === 'infoDelivery') {
        // Track player state per iframe
        var info = data.info || {};
        if (typeof info.playerState === 'number') {
          var sourceIframe = findIframeBySource(event.source);
          if (sourceIframe) {
            var slide = getSlideForIframe(sourceIframe);
            if (slide) {
              var idx = parseInt(slide.dataset.index, 10);
              playerStates[idx] = info.playerState;
              log('Slide ' + idx + ' state: ' + info.playerState);
            }
          }
        }
      }
    } catch (e) { /* not JSON or not from YouTube */ }
  });

  function findIframeBySource(source) {
    var iframes = getAllIframes();
    for (var i = 0; i < iframes.length; i++) {
      try {
        if (iframes[i].contentWindow === source) return iframes[i];
      } catch (e) { /* cross-origin */ }
    }
    return null;
  }

  // ---- iframe src management ----

  function unloadIframe(iframe) {
    if (!iframe) return;
    var src = iframe.src;
    if (src && src !== 'about:blank' && src !== '') {
      iframe.dataset.vmOriginalSrc = src;
      iframe.src = 'about:blank';
      log('Unloaded iframe');
    }
  }

  function reloadIframe(iframe) {
    if (!iframe) return;
    var originalSrc = iframe.dataset.vmOriginalSrc;
    if (originalSrc && (iframe.src === 'about:blank' || iframe.src === '')) {
      iframe.src = originalSrc;
      log('Reloaded iframe');
    }
  }

  // ---- DOM helpers ----

  function getSlideForIframe(iframe) {
    var el = iframe;
    while (el && el.parentElement) {
      if (el.dataset && el.dataset.index !== undefined) return el;
      el = el.parentElement;
    }
    return null;
  }

  function getAllIframes() {
    if (!scrollContainer) return [];
    return Array.from(scrollContainer.querySelectorAll('iframe'));
  }

  function findScrollContainer() {
    var containers = document.querySelectorAll('[class*="overflow-y"]');
    for (var i = 0; i < containers.length; i++) {
      var cls = containers[i].className || '';
      if (cls.indexOf('snap-y') !== -1 || cls.indexOf('snap-mandatory') !== -1) {
        return containers[i];
      }
    }
    var indexed = document.querySelector('[data-index]');
    return indexed ? indexed.parentElement : null;
  }

  function findAllSlides() {
    if (!scrollContainer) return [];
    return Array.from(scrollContainer.querySelectorAll('[data-index]'));
  }

  function detectActiveSlide() {
    var slides = findAllSlides();
    if (!scrollContainer || slides.length === 0) return -1;
    var containerRect = scrollContainer.getBoundingClientRect();
    var containerCenter = containerRect.top + containerRect.height / 2;
    var bestIndex = -1;
    var bestDistance = Infinity;
    for (var i = 0; i < slides.length; i++) {
      var rect = slides[i].getBoundingClientRect();
      var slideCenter = rect.top + rect.height / 2;
      var distance = Math.abs(slideCenter - containerCenter);
      if (distance < bestDistance) {
        bestDistance = distance;
        bestIndex = parseInt(slides[i].dataset.index, 10);
      }
    }
    return bestIndex;
  }

  // ---- Play overlay for autoplay failures ----

  var OVERLAY_CLASS = 'vm-play-overlay';

  function createPlayOverlay(slide) {
    // Don't double-add
    if (slide.querySelector('.' + OVERLAY_CLASS)) return;
    var overlay = document.createElement('div');
    overlay.className = OVERLAY_CLASS;
    overlay.style.cssText =
      'position:absolute;inset:0;z-index:25;display:flex;align-items:center;' +
      'justify-content:center;cursor:pointer;background:rgba(0,0,0,0.3);';
    overlay.innerHTML =
      '<div style="width:72px;height:72px;background:rgba(0,0,0,0.6);border-radius:50%;' +
      'display:flex;align-items:center;justify-content:center;backdrop-filter:blur(4px);' +
      'border:2px solid rgba(255,255,255,0.3);transition:transform 0.2s">' +
      '<svg width="32" height="32" viewBox="0 0 24 24" fill="white">' +
      '<polygon points="6,3 20,12 6,21"/></svg></div>';
    overlay.addEventListener('click', function (e) {
      e.stopPropagation();
      var iframe = slide.querySelector('iframe');
      if (iframe) {
        playIframe(iframe);
      }
      removePlayOverlay(slide);
    });
    // Hover effect
    overlay.addEventListener('mouseenter', function () {
      var btn = overlay.firstChild;
      if (btn) btn.style.transform = 'scale(1.1)';
    });
    overlay.addEventListener('mouseleave', function () {
      var btn = overlay.firstChild;
      if (btn) btn.style.transform = 'scale(1)';
    });
    // Insert into the snap-center container (the parent of the iframe container)
    var snapDiv = slide.querySelector('.snap-center') || slide.firstElementChild || slide;
    snapDiv.appendChild(overlay);
    log('Added play overlay to slide ' + slide.dataset.index);
  }

  function removePlayOverlay(slide) {
    var overlays = slide.querySelectorAll('.' + OVERLAY_CLASS);
    for (var i = 0; i < overlays.length; i++) {
      overlays[i].remove();
    }
  }

  /**
   * After an iframe has been active for a few seconds, check if YouTube
   * actually started playing. If not, show a play button overlay.
   */
  function scheduleAutoplayCheck(slideIndex) {
    setTimeout(function () {
      var active = detectActiveSlide();
      if (active !== slideIndex) return; // User already scrolled away
      if (isScrolling) return; // Still scrolling

      var state = playerStates[slideIndex];
      // If we have no state info or state is not "playing" (1) or "buffering" (3)
      // we might have an autoplay failure
      if (state !== undefined && state !== 1 && state !== 3) {
        log('Autoplay may have failed on slide ' + slideIndex + ' (state=' + state + ')');
        var slides = findAllSlides();
        for (var i = 0; i < slides.length; i++) {
          if (parseInt(slides[i].dataset.index, 10) === slideIndex) {
            createPlayOverlay(slides[i]);
            break;
          }
        }
      }
      // If state is undefined, postMessage might not be working.
      // In that case, we can't reliably detect autoplay failure - do nothing.
    }, CONFIG.AUTOPLAY_CHECK_DELAY);
  }

  // ---- Core enforcement ----

  /**
   * PAUSE ALL iframes. Called when scrolling starts.
   */
  function pauseAll() {
    var iframes = getAllIframes();
    for (var i = 0; i < iframes.length; i++) {
      pauseIframe(iframes[i]);
    }
    log('Paused all (' + iframes.length + ' iframes)');
  }

  /**
   * Main policy enforcement. Called when scroll ends or periodically.
   * Ensures only the active slide's iframe is playing.
   */
  function enforceVideoPolicy() {
    var currentActive = detectActiveSlide();
    if (currentActive === -1) return;

    var iframes = getAllIframes();
    if (iframes.length === 0) return;

    log('Enforce: active=' + currentActive + ', iframes=' + iframes.length + ', scrolling=' + isScrolling);

    for (var i = 0; i < iframes.length; i++) {
      var iframe = iframes[i];
      var slide = getSlideForIframe(iframe);
      if (!slide) continue;

      var slideIndex = parseInt(slide.dataset.index, 10);
      if (isNaN(slideIndex)) continue;

      var distance = Math.abs(slideIndex - currentActive);

      if (slideIndex === currentActive) {
        // Active slide: ensure loaded
        reloadIframe(iframe);
        // If scroll just ended, resume playback
        if (!isScrolling) {
          playIframe(iframe);
          removePlayOverlay(slide);
        }
      } else if (distance <= CONFIG.BUFFER_SLIDES) {
        // Adjacent: keep loaded but always paused
        reloadIframe(iframe);
        pauseIframe(iframe);
        removePlayOverlay(slide);
      } else {
        // Distant: fully unload
        pauseIframe(iframe);
        unloadIframe(iframe);
        removePlayOverlay(slide);
      }
    }

    // Track if active slide changed - schedule autoplay check for new slide
    if (currentActive !== lastActiveIndex && !isScrolling) {
      lastActiveIndex = currentActive;
      scheduleAutoplayCheck(currentActive);
    }
  }

  // ---- Scroll handling ----

  function onScrollStart() {
    if (isScrolling) return;
    isScrolling = true;
    log('Scroll started');
  }

  function onScrollEnd() {
    isScrolling = false;
    log('Scroll ended');
    // Enforce policy now that scroll has settled
    enforceVideoPolicy();
  }

  function onScroll() {
    // Scroll start: pause after a short delay to avoid pausing on tiny scroll adjustments
    if (!isScrolling) {
      onScrollStart();
      // Pause all videos shortly after scroll begins
      if (scrollPauseTimer) clearTimeout(scrollPauseTimer);
      scrollPauseTimer = setTimeout(function () {
        if (isScrolling) pauseAll();
      }, CONFIG.SCROLL_PAUSE_DELAY);
    }

    // Reset scroll-end timer on each scroll event
    if (scrollEndTimer) clearTimeout(scrollEndTimer);
    scrollEndTimer = setTimeout(onScrollEnd, CONFIG.SCROLL_END_DELAY);
  }

  // ---- MutationObserver ----

  function setupMutationObserver() {
    if (!scrollContainer) return;

    var observer = new MutationObserver(function (mutations) {
      var hasIframeChange = false;
      for (var i = 0; i < mutations.length && !hasIframeChange; i++) {
        var m = mutations[i];
        if (m.type !== 'childList') continue;
        for (var j = 0; j < m.addedNodes.length; j++) {
          var node = m.addedNodes[j];
          if (node.nodeType === Node.ELEMENT_NODE) {
            if (node.tagName === 'IFRAME' || (node.querySelector && node.querySelector('iframe'))) {
              hasIframeChange = true;
              break;
            }
          }
        }
      }
      if (hasIframeChange) {
        log('Iframe added to DOM');
        // When React adds a new iframe (slide became active), enforce immediately
        // but give React a tick to finish rendering
        setTimeout(function () {
          if (!isScrolling) {
            enforceVideoPolicy();
          }
        }, 100);
      }
    });

    observer.observe(scrollContainer, { childList: true, subtree: true });
    log('MutationObserver attached');
  }

  // ---- Initialization ----

  function init() {
    log('Initializing...');

    scrollContainer = findScrollContainer();
    if (!scrollContainer) {
      log('Scroll container not found, retrying...');
      setTimeout(init, 1000);
      return;
    }

    var slideCount = findAllSlides().length;
    log('Found ' + slideCount + ' slides');

    // Scroll listener with start/end detection
    scrollContainer.addEventListener('scroll', onScroll, { passive: true });

    // Watch for React DOM changes
    setupMutationObserver();

    // Initial enforcement
    setTimeout(function () {
      enforceVideoPolicy();
      lastActiveIndex = detectActiveSlide();
    }, 500);

    // Periodic safety-net enforcement
    setInterval(function () {
      if (!isScrolling) enforceVideoPolicy();
    }, CONFIG.PERIODIC_CLEANUP_MS);

    // Tab visibility: pause all when hidden, resume when visible
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) {
        log('Tab hidden');
        pauseAll();
      } else {
        log('Tab visible');
        if (!isScrolling) enforceVideoPolicy();
      }
    });

    // Enable YouTube JS API event listening by injecting enablejsapi
    // into iframes as they appear. We do this via a separate attribute observer.
    setupIframeSrcObserver();

    log('Ready');
  }

  /**
   * Watch for iframe src attribute changes and ensure enablejsapi=1 is present.
   * This allows us to receive postMessage state updates from YouTube.
   * Checks for enablejsapi=1 in the src to avoid infinite re-patching loops.
   */
  function setupIframeSrcObserver() {
    var observer = new MutationObserver(function (mutations) {
      for (var i = 0; i < mutations.length; i++) {
        var m = mutations[i];
        if (m.type !== 'attributes' || m.attributeName !== 'src') continue;
        var iframe = m.target;
        if (iframe.tagName !== 'IFRAME' || !iframe.src) continue;
        // Only patch YouTube embeds that don't already have enablejsapi=1
        // The check for enablejsapi=1 prevents infinite loops since our
        // patched URL will contain it and won't match this condition again.
        if (iframe.src.indexOf('youtube.com/embed') !== -1 &&
            iframe.src.indexOf('enablejsapi=1') === -1 &&
            iframe.src.indexOf('about:blank') === -1) {
          var sep = iframe.src.indexOf('?') !== -1 ? '&' : '?';
          iframe.dataset.vmOriginalSrc = iframe.src;
          iframe.src = iframe.src + sep + 'enablejsapi=1';
          log('Patched iframe with enablejsapi=1');
        }
      }
    });

    if (scrollContainer) {
      observer.observe(scrollContainer, {
        attributes: true,
        attributeFilter: ['src'],
        subtree: true
      });
    }
  }

  // Wait for React hydration
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      setTimeout(init, 2000);
    });
  } else {
    setTimeout(init, 2000);
  }
})();
