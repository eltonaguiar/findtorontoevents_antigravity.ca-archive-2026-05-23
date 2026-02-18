/**
 * MS2 Enhancer v1.2 — Works with Next.js React UI
 * Adds: Motivation, Freestyle, Top 50, Genre Categories, TMDB ID fix
 * Detects actual Tailwind-styled buttons and injects matching UI.
 * v1.1: Full-screen theater player, multi-tier freestyle search (MS3 parity)
 * v1.2: Native fullscreen player (matches page's browse overlay), Top 50 scrollable list
 */
(function() {
    'use strict';

    // ════════════════════════════════════════════════════════════════
    //  TMDB GENRE ID → NAME MAPPING
    // ════════════════════════════════════════════════════════════════
    const TMDB_GENRES = {
        28:'Action',12:'Adventure',16:'Animation',35:'Comedy',80:'Crime',
        99:'Documentary',18:'Drama',10751:'Family',14:'Fantasy',36:'History',
        27:'Horror',10402:'Music',9648:'Mystery',10749:'Romance',878:'Sci-Fi',
        10770:'TV Movie',53:'Thriller',10752:'War',37:'Western',10759:'Action & Adventure',
        10762:'Kids',10763:'News',10764:'Reality',10765:'Sci-Fi & Fantasy',
        10766:'Soap',10767:'Talk',10768:'War & Politics',10110:'Fantasy',
        16:'Animation',99:'Documentary'
    };

    // ════════════════════════════════════════════════════════════════
    //  DOM DETECTION HELPERS
    // ════════════════════════════════════════════════════════════════
    function findFilterContainer() {
        // The filter buttons are inside a flex div with rounded-full bg-black/40
        const allBtns = document.querySelectorAll('button');
        for (const btn of allBtns) {
            const txt = btn.textContent.trim();
            if (/^All\s*\(/.test(txt) || /^All$/.test(txt)) {
                const parent = btn.parentElement;
                if (parent && parent.querySelectorAll('button').length >= 3) {
                    return parent;
                }
            }
        }
        return null;
    }

    function findMainContent() {
        // The main scroll container: overflow-y-scroll snap-y
        return document.querySelector('.overflow-y-scroll.snap-y') ||
               document.querySelector('[class*="overflow-y-scroll"]') ||
               document.querySelector('main');
    }

    function getButtonStyle(active) {
        return active
            ? 'px-3 py-1.5 rounded-full text-xs font-bold transition-all bg-white text-black shadow-lg cursor-pointer border-0'
            : 'px-3 py-1.5 rounded-full text-xs font-bold transition-all text-white/70 hover:text-white cursor-pointer border-0 bg-transparent';
    }

    // ════════════════════════════════════════════════════════════════
    //  1. TMDB GENRE FIX — MutationObserver
    // ════════════════════════════════════════════════════════════════
    function fixGenreIds(root) {
        // Find elements that look like genre pills with numeric text
        const candidates = (root || document).querySelectorAll('button, span, div, a');
        let fixed = 0;
        for (const el of candidates) {
            if (el.children.length > 0) continue; // Only leaf nodes
            const txt = el.textContent.trim();
            if (/^\d+$/.test(txt) && TMDB_GENRES[parseInt(txt)]) {
                el.textContent = TMDB_GENRES[parseInt(txt)];
                fixed++;
            }
        }
        return fixed;
    }

    function startGenreObserver() {
        fixGenreIds(); // Initial pass
        const observer = new MutationObserver((mutations) => {
            for (const m of mutations) {
                for (const node of m.addedNodes) {
                    if (node.nodeType === 1) fixGenreIds(node);
                }
            }
        });
        observer.observe(document.body, { childList: true, subtree: true });
    }

    // ════════════════════════════════════════════════════════════════
    //  2. MOTIVATION OVERLAY (YouTube channels)
    // ════════════════════════════════════════════════════════════════
    const MOTIVATION_CHANNELS = [
        { channel: 'Motiversity', videos: [
            { id: 'wnHW6o8WMas', title: 'NO EXCUSES - Best Motivational Video', dur: '10:15' },
            { id: 'mgmVOAJgBKI', title: 'WINNERS MINDSET - Powerful Speech', dur: '11:32' },
            { id: 'tbnzAVRZ9Xc', title: 'THIS IS YOUR SIGN - Best Speech', dur: '13:45' },
            { id: 'qzOFs4hSG5I', title: 'THE MINDSET OF A WINNER', dur: '15:20' },
            { id: 'Ur_kBBVKauw', title: 'PROVE THEM WRONG', dur: '12:08' },
            { id: '1XHfiEoNQBI', title: 'NEVER GIVE UP - Best Speech', dur: '14:52' },
            { id: 'k9zTr2MAFRg', title: 'RISE UP - Powerful Motivation', dur: '11:40' },
            { id: 'pxBQLFLei70', title: 'MAKE IT HAPPEN', dur: '16:22' }
        ]},
        { channel: 'MotivationHub', videos: [
            { id: 'A14OxK7iOcI', title: 'THE LION MINDSET - Compilation', dur: '28:15' },
            { id: 'bMknL96fwbI', title: 'OBSESSED - Motivational Speech', dur: '12:45' },
            { id: 'g_SwGy0YAzc', title: 'DISCIPLINE YOUR MIND', dur: '22:10' },
            { id: 'kNMbZ8KUCGQ', title: 'WHEN LIFE HITS YOU', dur: '18:30' }
        ]},
        { channel: 'Ben Lionel Scott', videos: [
            { id: 'DGKMb0f0Ndw', title: 'NOTHING IS IMPOSSIBLE', dur: '10:00' },
            { id: 'JwLayhG5F0s', title: 'THE COMEBACK', dur: '15:30' },
            { id: 'TjnDYkkcDwk', title: 'GO AFTER YOUR DREAMS', dur: '12:00' },
            { id: '2GvyYWD-HTI', title: 'BECOME UNSTOPPABLE', dur: '14:20' }
        ]},
        { channel: 'Be Inspired', videos: [
            { id: '5fsm-QzhL0M', title: 'STAY HARD (David Goggins)', dur: '20:15' },
            { id: '1Ho2oY1CkjE', title: 'BELIEVE IN YOURSELF', dur: '18:45' }
        ]},
        { channel: 'Fearless Motivation', videos: [
            { id: 'gXvuJu1kt48', title: 'RELENTLESS - Best Speech', dur: '10:30' },
            { id: 'DOuMFazoXrw', title: 'THE WARRIOR MINDSET', dur: '8:45' }
        ]},
        { channel: 'Eddie Pinero (Your World Within)', videos: [
            { id: '7Oxz060iedY', title: 'THE REAL YOU - Motivational Speech', dur: '12:40' },
            { id: 'aDJkR4HBGVE', title: 'START BEFORE YOU\'RE READY', dur: '11:15' }
        ]},
        { channel: 'Marcus Taylor', videos: [
            { id: '0PjnU-D6pMw', title: 'PAIN IS YOUR FRIEND', dur: '15:20' },
            { id: 'RdX0VPblhFE', title: 'OUTWORK EVERYONE', dur: '13:40' }
        ]},
        { channel: 'T&H Inspiration', videos: [
            { id: 'xJ20jYkL2rQ', title: 'YOU VS YOU - Motivational Video', dur: '19:50' },
            { id: 'WxfZkMm3wcg', title: 'DESTROY YOUR LIMITS', dur: '14:10' }
        ]},
        { channel: 'Absolute Motivation', videos: [
            { id: 'MLU-XvEkbk4', title: 'FOCUS - Motivational Video', dur: '10:00' },
            { id: 'NlWMnF-ZCQI', title: 'CHAMPIONS MENTALITY', dur: '16:30' }
        ]},
        { channel: 'Mulligan Brothers', videos: [
            { id: 'WDDmCrIZsBg', title: 'HARD WORK BEATS TALENT', dur: '11:25' },
            { id: 'L_jWHffIx5E', title: 'SUCCESS IS NOT COMFORT', dur: '13:50' }
        ]}
    ];

    function buildMotivationOverlay() {
        const overlay = document.createElement('div');
        overlay.id = 'ms2-motivation-overlay';
        overlay.innerHTML = `
            <div class="mot-header">
                <button class="mot-close" onclick="document.getElementById('ms2-motivation-overlay').classList.remove('active')">✕</button>
                <h2>💪 Motivation Videos</h2>
                <p>${MOTIVATION_CHANNELS.reduce((n,c)=>n+c.videos.length,0)} curated videos from ${MOTIVATION_CHANNELS.length} channels</p>
            </div>
            <div class="mot-grid" id="ms2MotGrid"></div>
        `;
        document.body.appendChild(overlay);

        // Populate grid
        const grid = overlay.querySelector('#ms2MotGrid');
        for (const ch of MOTIVATION_CHANNELS) {
            for (const v of ch.videos) {
                const card = document.createElement('div');
                card.className = 'mot-card';
                card.innerHTML = `
                    <div class="mot-thumb">
                        <img src="https://img.youtube.com/vi/${v.id}/hqdefault.jpg" alt="${v.title.replace(/"/g,'&quot;')}" loading="lazy">
                        <div class="mot-play">▶</div>
                        <div class="mot-dur">${v.dur}</div>
                    </div>
                    <div class="mot-info">
                        <div class="mot-title">${v.title}</div>
                        <div class="mot-channel">${ch.channel}</div>
                    </div>
                `;
                card.addEventListener('click', () => playYouTubeFullscreen(v.id, v.title, ch.channel));
                grid.appendChild(card);
            }
        }
    }

    // ── Native fullscreen player — matches the page's own browse overlay pattern ──
    // The MS2 page uses playMovieFromBrowse() which creates a 100vw x 100vh
    // overlay with a YouTube iframe. We replicate the exact same pattern so
    // motivation/freestyle videos feel identical to the native player.

    let _playerMuted = true;

    function playYouTubeFullscreen(youtubeId, title, channel) {
        // Close any open overlays
        document.getElementById('ms2-motivation-overlay')?.classList.remove('active');
        document.getElementById('ms2-freestyle-overlay')?.classList.remove('active');
        document.getElementById('ms2-top-panel')?.classList.remove('active');

        // Pause any currently playing iframes in the main feed
        document.querySelectorAll('#container iframe[src*="youtube.com"]').forEach(iframe => {
            try {
                iframe.contentWindow.postMessage(JSON.stringify({
                    event: 'command', func: 'pauseVideo', args: []
                }), '*');
            } catch(e) {}
        });

        // Remove old overlay if exists
        document.getElementById('ms2-play-overlay')?.remove();

        // Build fullscreen overlay — same pattern as the page's own browse overlay
        const overlay = document.createElement('div');
        overlay.id = 'ms2-play-overlay';

        const muteParam = _playerMuted ? 1 : 0;
        const ytSrc = `https://www.youtube.com/embed/${youtubeId}?autoplay=1&mute=${muteParam}&controls=1&playsinline=1&loop=0&modestbranding=1&rel=0&enablejsapi=1`;

        overlay.innerHTML = `
            <iframe id="ms2-play-frame" src="${ytSrc}"
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                allowfullscreen></iframe>
            <button class="ms2-play-close" onclick="window._ms2ClosePlayer()">✕</button>
            <button class="ms2-play-sound" id="ms2PlaySound" onclick="window._ms2ToggleSound()">
                ${_playerMuted ? '🔇 Tap to Unmute' : '🔊 Sound On'}
            </button>
            <div class="ms2-play-info">
                <div class="ms2-play-title">${title}</div>
                <div class="ms2-play-channel">${channel}</div>
            </div>
        `;
        document.body.appendChild(overlay);

        // Escape key closes
        overlay._keyHandler = (e) => { if (e.key === 'Escape') window._ms2ClosePlayer(); };
        document.addEventListener('keydown', overlay._keyHandler);
    }

    window._ms2ClosePlayer = function() {
        const overlay = document.getElementById('ms2-play-overlay');
        if (!overlay) return;
        const frame = overlay.querySelector('#ms2-play-frame');
        if (frame) frame.src = 'about:blank';
        document.removeEventListener('keydown', overlay._keyHandler);
        overlay.remove();
    };

    window._ms2ToggleSound = function() {
        const frame = document.getElementById('ms2-play-frame');
        const btn = document.getElementById('ms2PlaySound');
        if (!frame || !btn) return;

        _playerMuted = !_playerMuted;
        try {
            frame.contentWindow.postMessage(JSON.stringify({
                event: 'command',
                func: _playerMuted ? 'mute' : 'unMute',
                args: []
            }), '*');
            if (!_playerMuted) {
                frame.contentWindow.postMessage(JSON.stringify({
                    event: 'command', func: 'setVolume', args: [80]
                }), '*');
            }
        } catch(e) {}
        btn.textContent = _playerMuted ? '🔇 Tap to Unmute' : '🔊 Sound On';
        btn.style.background = _playerMuted ? 'rgba(0,0,0,0.7)' : 'rgba(34,197,94,0.9)';
    };

    // ════════════════════════════════════════════════════════════════
    //  3. FREESTYLE SEARCH OVERLAY
    // ════════════════════════════════════════════════════════════════
    let _fsResults = [];

    function buildFreestyleOverlay() {
        const overlay = document.createElement('div');
        overlay.id = 'ms2-freestyle-overlay';
        overlay.innerHTML = `
            <div class="fs-header">
                <button class="fs-close" onclick="document.getElementById('ms2-freestyle-overlay').classList.remove('active')">✕</button>
                <h2>🎯 Freestyle <span class="fs-beta">Beta</span></h2>
                <p>Search for anything — movies, TV shows, motivation, tutorials, or any YouTube content</p>
                <div class="fs-search-row">
                    <input type="text" id="ms2FsInput" placeholder="Try: how to be more positive, sci-fi thriller, best motivation 2025..." onkeydown="if(event.key==='Enter')window._ms2DoFreestyle()">
                    <select id="ms2FsType">
                        <option value="youtube">YouTube</option>
                        <option value="multi">Movies & TV (TMDB)</option>
                        <option value="movie">Movies Only</option>
                        <option value="tv">TV Shows Only</option>
                    </select>
                    <button class="fs-search-btn" onclick="window._ms2DoFreestyle()">Search</button>
                </div>
            </div>
            <div class="fs-results" id="ms2FsResults">
                <div class="fs-empty"><div style="font-size:48px;margin-bottom:16px;">🔍</div><div>Search for anything above — defaults to YouTube</div></div>
            </div>
        `;
        document.body.appendChild(overlay);
    }

    let _fsSearching = false;

    window._ms2DoFreestyle = async function() {
        const query = document.getElementById('ms2FsInput')?.value?.trim();
        const type = document.getElementById('ms2FsType')?.value || 'youtube';
        const results = document.getElementById('ms2FsResults');
        if (!query || !results || _fsSearching) return;

        _fsSearching = true;
        results.innerHTML = '<div class="fs-loading">Searching...</div>';

        try {
            const isYouTube = (type === 'youtube');

            if (isYouTube) {
                // MS3-style multi-tier search: PHP proxy → Piped → Invidious → Dailymotion
                let data = null;

                // Tier 1: Server-side PHP proxy
                try {
                    const r = await fetch(API_BASE + 'freestyle-search.php?q=' + encodeURIComponent(query) + '&type=youtube',
                        { signal: AbortSignal.timeout(10000) });
                    const d = await r.json();
                    if (d && d.success && d.results?.length) {
                        data = d.results.map(i => ({
                            title: i.title, id: i.trailer_id || i.videoId,
                            thumb: i.thumbnail, type: 'youtube', desc: i.channelTitle || i.description || '',
                            _channel: i.channelTitle || ''
                        }));
                    }
                } catch(e) { console.log('[Freestyle] PHP proxy failed:', e.message); }

                // Tier 2: Client-side Piped API (5 hosts, shuffled)
                if (!data) data = await searchPiped(query);

                // Tier 3: Client-side Invidious API (4 hosts)
                if (!data) data = await searchInvidious(query);

                // Tier 4: Dailymotion API (free, CORS-enabled)
                if (!data) data = await searchDailymotion(query);

                if (data && data.length) {
                    renderFreestyleResults(data, results);
                } else {
                    // All APIs failed — show fallback with YouTube.com link
                    const ytUrl = 'https://www.youtube.com/results?search_query=' + encodeURIComponent(query);
                    results.innerHTML = `
                        <div class="fs-empty">
                            <div style="font-size:48px;margin-bottom:16px;">😔</div>
                            <div>All search APIs are temporarily unavailable.</div>
                            <div style="margin-top:12px;">
                                <a href="${ytUrl}" target="_blank" style="color:#f59e0b;text-decoration:underline;font-size:15px;">
                                    🔍 Search on YouTube.com directly →
                                </a>
                            </div>
                        </div>`;
                }
            } else {
                // TMDB search (movies/TV)
                const data = await searchTMDB(query, type);
                renderFreestyleResults(data, results);
            }
        } catch(e) {
            results.innerHTML = '<div class="fs-empty">Search failed: ' + (e.message || 'Unknown error') + '</div>';
        }
        _fsSearching = false;
    };

    // ── Piped API (YouTube frontend, CORS-friendly) ──
    async function searchPiped(query) {
        const hosts = [
            'https://pipedapi.kavin.rocks',
            'https://pipedapi-libre.kavin.rocks',
            'https://pipedapi.adminforge.de',
            'https://pipedapi.in.projectsegfau.lt',
            'https://api.piped.yt'
        ];
        // Shuffle for load balancing
        for (let i = hosts.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            [hosts[i], hosts[j]] = [hosts[j], hosts[i]];
        }
        for (const host of hosts) {
            try {
                console.log('[Freestyle] Trying Piped:', host);
                const r = await fetch(host + '/search?q=' + encodeURIComponent(query) + '&filter=videos',
                    { signal: AbortSignal.timeout(5000) });
                if (!r.ok) continue;
                const d = await r.json();
                if (d?.items?.length) {
                    const mapped = d.items.slice(0, 20).map(i => ({
                        title: i.title,
                        id: i.url?.includes('v=') ? i.url.split('v=')[1] : i.url?.split('/').pop(),
                        thumb: i.thumbnail,
                        type: 'youtube',
                        desc: i.uploaderName || '',
                        _channel: i.uploaderName || '',
                        _duration: i.duration ? formatDuration(i.duration) : ''
                    }));
                    if (mapped.length) {
                        console.log('[Freestyle] Piped success:', mapped.length, 'results');
                        return mapped;
                    }
                }
            } catch(e) { console.log('[Freestyle] Piped failed:', e.message); }
        }
        return null;
    }

    // ── Invidious API (YouTube frontend, CORS-friendly) ──
    async function searchInvidious(query) {
        const hosts = [
            'https://inv.nadeko.net',
            'https://invidious.fdn.fr',
            'https://vid.puffyan.us',
            'https://invidious.privacydev.net'
        ];
        for (const host of hosts) {
            try {
                console.log('[Freestyle] Trying Invidious:', host);
                const r = await fetch(host + '/api/v1/search?q=' + encodeURIComponent(query) + '&type=video',
                    { signal: AbortSignal.timeout(5000) });
                if (!r.ok) continue;
                const d = await r.json();
                if (Array.isArray(d) && d.length) {
                    const mapped = d.slice(0, 20).map(i => ({
                        title: i.title,
                        id: i.videoId,
                        thumb: i.videoThumbnails?.[0]?.url || '',
                        type: 'youtube',
                        desc: i.author || '',
                        _channel: i.author || '',
                        _duration: i.lengthSeconds ? formatDuration(i.lengthSeconds) : ''
                    }));
                    if (mapped.length) {
                        console.log('[Freestyle] Invidious success:', mapped.length, 'results');
                        return mapped;
                    }
                }
            } catch(e) { console.log('[Freestyle] Invidious failed:', e.message); }
        }
        return null;
    }

    // ── Dailymotion API (free, CORS-enabled, no auth) ──
    async function searchDailymotion(query) {
        try {
            console.log('[Freestyle] Trying Dailymotion...');
            const r = await fetch('https://api.dailymotion.com/videos?search=' + encodeURIComponent(query) +
                '&fields=id,title,description,thumbnail_url,duration,owner.screenname,views_total' +
                '&limit=20&sort=relevance',
                { signal: AbortSignal.timeout(6000) });
            if (!r.ok) return null;
            const d = await r.json();
            if (d?.list?.length) {
                const mapped = d.list.map(i => ({
                    title: i.title,
                    id: null,
                    thumb: i.thumbnail_url,
                    type: 'dailymotion',
                    desc: i['owner.screenname'] || '',
                    _channel: i['owner.screenname'] || '',
                    _duration: i.duration ? formatDuration(i.duration) : '',
                    _dmId: i.id
                }));
                console.log('[Freestyle] Dailymotion success:', mapped.length, 'results');
                return mapped;
            }
        } catch(e) { console.log('[Freestyle] Dailymotion failed:', e.message); }
        return null;
    }

    function formatDuration(seconds) {
        const m = Math.floor(seconds / 60);
        const s = seconds % 60;
        return m + ':' + (s < 10 ? '0' : '') + s;
    }

    async function searchTMDB(query, type) {
        try {
            const r = await fetch(API_BASE + 'freestyle-search.php?q=' + encodeURIComponent(query) + '&type=' + type,
                { signal: AbortSignal.timeout(10000) });
            const d = await r.json();
            return (d.results || []).slice(0, 20).map(i => ({
                title: i.title || i.name, thumb: i.poster_path ? 'https://image.tmdb.org/t/p/w300' + i.poster_path : '',
                id: i.id, year: (i.release_date || i.first_air_date || '').slice(0,4),
                type: i.media_type || type, desc: (i.overview || '').slice(0, 120)
            }));
        } catch { return []; }
    }

    function renderFreestyleResults(items, container) {
        if (!items.length) {
            container.innerHTML = '<div class="fs-empty">No results found</div>';
            return;
        }
        container.innerHTML = '<div class="fs-grid"></div>';
        const grid = container.querySelector('.fs-grid');
        for (const item of items) {
            const card = document.createElement('div');
            card.className = 'fs-card';
            const isYT = item.type === 'youtube';
            const isDM = item.type === 'dailymotion';
            const thumb = isYT && item.id ? 'https://img.youtube.com/vi/' + item.id + '/hqdefault.jpg'
                : item.thumb || 'data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 width=%22300%22 height=%22169%22%3E%3Crect fill=%22%231a1a1a%22 width=%22300%22 height=%22169%22/%3E%3C/svg%3E';
            const sourceLabel = isYT ? 'YouTube' : isDM ? 'Dailymotion' : item.type === 'tv' ? 'TV' : 'Movie';
            card.innerHTML = `
                <div class="fs-card-thumb">
                    <img src="${thumb}" alt="" loading="lazy">
                    <div class="fs-card-play">▶</div>
                    ${item._duration ? '<div class="fs-card-dur">' + item._duration + '</div>' : ''}
                </div>
                <div class="fs-card-body">
                    <div class="fs-card-title">${item.title || ''}</div>
                    <div class="fs-card-meta">${item._channel || item.desc ? (item._channel || item.desc) + ' · ' : ''}${item.year ? item.year + ' · ' : ''}${sourceLabel}</div>
                </div>
            `;
            card.addEventListener('click', () => {
                if (isYT && item.id) {
                    playYouTubeFullscreen(item.id, item.title, item._channel || 'YouTube');
                } else if (isDM && item._dmId) {
                    window.open('https://www.dailymotion.com/video/' + item._dmId, '_blank');
                }
            });
            grid.appendChild(card);
        }
    }

    // ════════════════════════════════════════════════════════════════
    //  4. TOP 10 + GENRE CATEGORIES
    // ════════════════════════════════════════════════════════════════
    const API_BASE = (() => {
        const h = location.hostname;
        if (h.includes('torontoevent.net'))    return 'https://torontoevent.net/MOVIESHOWS2/api/';
        if (h.includes('tdotevent'))           return 'https://tdotevent.ca/MOVIESHOWS2/api/';
        return 'https://findtorontoevents.ca/MOVIESHOWS2/api/';
    })();

    function buildTopCard(m, rank, source) {
        const card = document.createElement('div');
        card.className = 'top-card';
        const thumb = m.thumbnail || (m.trailer_id ? 'https://img.youtube.com/vi/' + m.trailer_id + '/mqdefault.jpg' : '');
        card.innerHTML = `
            <img src="${thumb}" alt="${(m.title||'').replace(/"/g,'&quot;')}" loading="lazy" onerror="this.style.background='#222'">
            ${rank ? '<div class="top-rank">' + rank + '</div>' : ''}
            <div class="top-card-title">${m.title || ''}</div>
            ${m.imdb_rating ? '<div class="top-badge-rating">★ ' + parseFloat(m.imdb_rating).toFixed(1) + '</div>' : ''}
        `;
        card.addEventListener('click', () => {
            if (m.trailer_id) playYouTubeFullscreen(m.trailer_id, m.title, source);
        });
        return card;
    }

    async function buildTopSection(container) {
        try {
            // Fetch top 50 overall from API (scrollable list like MS3)
            const r = await fetch(API_BASE + 'movies.php?action=list&limit=50');
            const d = await r.json();
            if (!d.success || !d.movies?.length) return;

            const section = document.createElement('div');
            section.className = 'ms2-top-section';
            section.innerHTML = `
                <div class="top-header">
                    <span class="top-icon">🏆</span>
                    <span class="top-title">Top ${d.movies.length} — Highest Rated</span>
                    <span class="top-badge">FROM DATABASE</span>
                </div>
                <div class="top-row"></div>
            `;
            const row = section.querySelector('.top-row');
            d.movies.forEach((m, i) => row.appendChild(buildTopCard(m, i + 1, 'Top Rated')));
            container.appendChild(section);

            // Fetch genre categories (also expanded to 20 per genre)
            const r2 = await fetch(API_BASE + 'movies.php?action=top_by_genre&limit=20');
            const d2 = await r2.json();
            if (d2.success && d2.categories?.length) {
                for (const cat of d2.categories) {
                    const genreSection = document.createElement('div');
                    genreSection.className = 'ms2-top-section';
                    genreSection.innerHTML = `
                        <div class="top-header">
                            <span class="top-title">Top ${cat.genre}</span>
                            <span class="top-count">${cat.movies.length} titles</span>
                        </div>
                        <div class="top-row"></div>
                    `;
                    const genreRow = genreSection.querySelector('.top-row');
                    cat.movies.forEach(m => genreRow.appendChild(buildTopCard(m, null, cat.genre)));
                    container.appendChild(genreSection);
                }
            }
        } catch(e) { console.warn('[MS2 Enhancer] Top section failed:', e); }
    }

    // ════════════════════════════════════════════════════════════════
    //  5. INJECT FILTER BUTTONS
    // ════════════════════════════════════════════════════════════════
    function injectFilterButtons(filterContainer) {
        if (!filterContainer || filterContainer.querySelector('#ms2BtnMotivation')) return;

        // Motivation button
        const motBtn = document.createElement('button');
        motBtn.id = 'ms2BtnMotivation';
        motBtn.className = getButtonStyle(false);
        motBtn.style.cssText = 'color:#c4b5fd; background:rgba(139,92,246,0.15); border:1px solid rgba(139,92,246,0.3);';
        motBtn.textContent = '💪 Motivation';
        motBtn.addEventListener('click', () => {
            document.getElementById('ms2-motivation-overlay')?.classList.add('active');
        });

        // Freestyle button
        const fsBtn = document.createElement('button');
        fsBtn.id = 'ms2BtnFreestyle';
        fsBtn.className = getButtonStyle(false);
        fsBtn.style.cssText = 'color:#f59e0b; background:rgba(245,158,11,0.15); border:1px solid rgba(245,158,11,0.3);';
        fsBtn.innerHTML = '🎯 Freestyle';
        fsBtn.addEventListener('click', () => {
            document.getElementById('ms2-freestyle-overlay')?.classList.add('active');
            setTimeout(() => document.getElementById('ms2FsInput')?.focus(), 200);
        });

        // Categories button (scrolls to top section)
        const catBtn = document.createElement('button');
        catBtn.id = 'ms2BtnCategories';
        catBtn.className = getButtonStyle(false);
        catBtn.style.cssText = 'color:#22c55e; background:rgba(34,197,94,0.15); border:1px solid rgba(34,197,94,0.3);';
        catBtn.textContent = '📂 Top 50';
        catBtn.addEventListener('click', () => {
            const panel = document.getElementById('ms2-top-panel');
            if (panel) {
                const isOpen = panel.classList.toggle('active');
                catBtn.style.background = isOpen ? 'rgba(34,197,94,0.3)' : 'rgba(34,197,94,0.15)';
            }
        });

        filterContainer.appendChild(motBtn);
        filterContainer.appendChild(fsBtn);
        filterContainer.appendChild(catBtn);
    }

    // ════════════════════════════════════════════════════════════════
    //  6. CSS
    // ════════════════════════════════════════════════════════════════
    function injectStyles() {
        const style = document.createElement('style');
        style.textContent = `
            /* ── Motivation Overlay ── */
            #ms2-motivation-overlay {
                position:fixed;inset:0;z-index:400;background:rgba(10,10,18,0.98);
                backdrop-filter:blur(20px);display:none;flex-direction:column;overflow:hidden;
            }
            #ms2-motivation-overlay.active { display:flex; }
            .mot-header {
                position:sticky;top:0;z-index:10;background:rgba(15,15,25,0.95);
                padding:20px;border-bottom:1px solid rgba(255,255,255,0.08);
            }
            .mot-header h2 { color:white;margin:0 0 4px;font-size:20px; }
            .mot-header p { color:rgba(255,255,255,0.5);margin:0;font-size:13px; }
            .mot-close,.fs-close,.yt-close {
                position:absolute;top:16px;right:20px;width:36px;height:36px;
                border-radius:50%;border:1px solid rgba(255,255,255,0.2);
                background:rgba(255,255,255,0.1);color:white;font-size:18px;
                cursor:pointer;display:flex;align-items:center;justify-content:center;
            }
            .mot-grid {
                display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));
                gap:16px;padding:20px;overflow-y:auto;flex:1;
            }
            .mot-card { cursor:pointer;border-radius:12px;overflow:hidden;background:rgba(255,255,255,0.04);transition:transform 0.2s; }
            .mot-card:hover { transform:scale(1.03); }
            .mot-thumb { position:relative;aspect-ratio:16/9; }
            .mot-thumb img { width:100%;height:100%;object-fit:cover;display:block; }
            .mot-play {
                position:absolute;inset:0;display:flex;align-items:center;justify-content:center;
                background:rgba(0,0,0,0.3);opacity:0;transition:opacity 0.2s;font-size:32px;color:white;
            }
            .mot-card:hover .mot-play { opacity:1; }
            .mot-dur {
                position:absolute;bottom:6px;right:6px;background:rgba(0,0,0,0.8);
                color:white;padding:2px 6px;border-radius:4px;font-size:11px;font-weight:600;
            }
            .mot-info { padding:10px 12px; }
            .mot-title { color:white;font-size:13px;font-weight:600;line-height:1.3; }
            .mot-channel { color:rgba(255,255,255,0.4);font-size:11px;margin-top:4px; }

            /* ── Freestyle Overlay ── */
            #ms2-freestyle-overlay {
                position:fixed;inset:0;z-index:400;background:rgba(10,10,18,0.98);
                backdrop-filter:blur(20px);display:none;flex-direction:column;
            }
            #ms2-freestyle-overlay.active { display:flex; }
            .fs-header {
                position:sticky;top:0;z-index:10;background:rgba(15,15,25,0.95);
                padding:20px;border-bottom:1px solid rgba(255,255,255,0.08);
            }
            .fs-header h2 { color:white;margin:0 0 4px;font-size:20px; }
            .fs-header p { color:rgba(255,255,255,0.5);margin:0 0 16px;font-size:13px; }
            .fs-beta {
                background:rgba(245,158,11,0.2);border:1px solid rgba(245,158,11,0.4);
                color:#f59e0b;padding:2px 8px;border-radius:10px;font-size:11px;font-weight:700;
            }
            .fs-search-row { display:flex;gap:8px; }
            .fs-search-row input {
                flex:1;padding:12px 16px;border-radius:10px;border:1px solid rgba(255,255,255,0.15);
                background:rgba(255,255,255,0.08);color:white;font-size:14px;outline:none;
            }
            .fs-search-row select {
                padding:12px;border-radius:10px;border:1px solid rgba(255,255,255,0.15);
                background:rgba(255,255,255,0.08);color:white;font-size:13px;cursor:pointer;
            }
            .fs-search-btn {
                padding:12px 24px;border-radius:10px;border:none;
                background:linear-gradient(135deg,#f59e0b,#d97706);color:white;
                font-weight:700;cursor:pointer;font-size:14px;
            }
            .fs-results { padding:20px;overflow-y:auto;flex:1; }
            .fs-grid { display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px; }
            .fs-card { cursor:pointer;border-radius:12px;overflow:hidden;background:rgba(255,255,255,0.04);transition:transform 0.2s; }
            .fs-card:hover { transform:scale(1.03); }
            .fs-card-thumb { position:relative;aspect-ratio:16/9; }
            .fs-card-thumb img { width:100%;height:100%;object-fit:cover;display:block;background:#1a1a1a; }
            .fs-card-play {
                position:absolute;inset:0;display:flex;align-items:center;justify-content:center;
                background:rgba(0,0,0,0.3);opacity:0;transition:opacity 0.2s;font-size:32px;color:white;
            }
            .fs-card:hover .fs-card-play { opacity:1; }
            .fs-card-body { padding:10px 12px; }
            .fs-card-title { color:white;font-size:13px;font-weight:600;line-height:1.3; }
            .fs-card-meta { color:rgba(255,255,255,0.4);font-size:11px;margin-top:4px; }
            .fs-card-desc { color:rgba(255,255,255,0.3);font-size:11px;margin-top:4px;line-height:1.4; }
            .fs-empty,.fs-loading { text-align:center;padding:60px 20px;color:rgba(255,255,255,0.3);font-size:16px; }

            /* ── Native Fullscreen Player Overlay ── */
            /* Matches the page's own #browse-play-overlay pattern */
            #ms2-play-overlay {
                position:fixed;top:0;left:0;width:100vw;height:100vh;
                z-index:99990;background:#000;
            }
            #ms2-play-frame {
                position:absolute;top:0;left:0;width:100vw;height:100vh;border:none;
            }
            .ms2-play-close {
                position:absolute;top:16px;right:16px;z-index:2;
                width:48px;height:48px;background:rgba(0,0,0,0.7);color:#fff;
                border-radius:50%;border:2px solid rgba(255,255,255,0.3);
                font-size:22px;cursor:pointer;display:flex;align-items:center;
                justify-content:center;backdrop-filter:blur(8px);
            }
            .ms2-play-close:hover { background:rgba(255,255,255,0.2); }
            .ms2-play-sound {
                position:absolute;bottom:100px;left:50%;transform:translateX(-50%);z-index:2;
                padding:12px 24px;border-radius:30px;border:none;
                background:rgba(0,0,0,0.7);color:white;font-size:15px;font-weight:700;
                cursor:pointer;backdrop-filter:blur(8px);
                border:1px solid rgba(255,255,255,0.2);
            }
            .ms2-play-sound:hover { background:rgba(255,255,255,0.2); }
            .ms2-play-info {
                position:absolute;bottom:20px;left:20px;z-index:2;
                max-width:60%;pointer-events:none;
            }
            .ms2-play-title {
                color:white;font-size:18px;font-weight:800;line-height:1.2;
                text-shadow:0 2px 8px rgba(0,0,0,0.8);
            }
            .ms2-play-channel {
                color:rgba(255,255,255,0.6);font-size:13px;margin-top:4px;
                text-shadow:0 1px 4px rgba(0,0,0,0.8);
            }
            @media (max-width:600px) {
                .ms2-play-title { font-size:15px; }
                .ms2-play-sound { bottom:80px;padding:10px 20px;font-size:13px; }
            }

            /* ── Freestyle duration badge ── */
            .fs-card-dur {
                position:absolute;bottom:6px;right:6px;background:rgba(0,0,0,0.8);
                color:white;padding:2px 6px;border-radius:4px;font-size:11px;font-weight:600;
            }

            /* ── Top 50 / Categories Panel ── */
            #ms2-top-panel {
                position:fixed;inset:0;z-index:350;background:rgba(10,10,18,0.98);
                backdrop-filter:blur(20px);display:none;flex-direction:column;overflow-y:auto;
            }
            #ms2-top-panel.active { display:flex; }
            .ms2-top-header {
                position:sticky;top:0;z-index:10;background:rgba(15,15,25,0.95);
                padding:20px;border-bottom:1px solid rgba(255,255,255,0.08);
                display:flex;align-items:center;justify-content:space-between;
            }
            .ms2-top-header h2 { color:white;margin:0;font-size:20px; }
            .ms2-top-content { padding:20px; }
            .ms2-top-section { margin-bottom:24px; }
            .top-header {
                display:flex;align-items:center;gap:8px;padding:0 4px;margin-bottom:10px;
            }
            .top-icon { font-size:20px; }
            .top-title { font-size:15px;font-weight:800;color:white; }
            .top-count { font-size:11px;color:#888; }
            .top-badge {
                background:rgba(245,158,11,0.2);color:#fbbf24;
                padding:2px 8px;border-radius:6px;font-size:10px;font-weight:700;
            }
            .top-row {
                display:flex;gap:12px;overflow-x:auto;padding:4px 0;
                scroll-snap-type:x mandatory;-webkit-overflow-scrolling:touch;
            }
            .top-row::-webkit-scrollbar { height:4px; }
            .top-row::-webkit-scrollbar-thumb { background:rgba(255,255,255,0.15);border-radius:4px; }
            .top-card {
                flex:0 0 120px;position:relative;cursor:pointer;overflow:hidden;
                border-radius:8px;transition:transform 0.2s;scroll-snap-align:start;
                background:rgba(255,255,255,0.04);
            }
            .top-card:hover { transform:scale(1.05); }
            .top-card img { width:100%;aspect-ratio:2/3;object-fit:cover;display:block;background:#1a1a1a; }
            .top-rank {
                position:absolute;bottom:28px;left:4px;font-size:36px;font-weight:900;
                color:white;text-shadow:2px 2px 4px rgba(0,0,0,0.8);
                -webkit-text-stroke:1px rgba(0,0,0,0.5);line-height:1;
            }
            .top-card-title {
                position:absolute;bottom:0;left:0;right:0;padding:4px 6px;
                background:linear-gradient(transparent,rgba(0,0,0,0.9));
                color:white;font-size:10px;font-weight:600;line-height:1.2;
            }
            .top-badge-rating {
                position:absolute;top:6px;right:6px;background:rgba(0,0,0,0.7);
                color:#fbbf24;padding:2px 6px;border-radius:4px;font-size:10px;font-weight:700;
            }
        `;
        document.head.appendChild(style);
    }

    // ════════════════════════════════════════════════════════════════
    //  7. BUILD TOP PANEL
    // ════════════════════════════════════════════════════════════════
    function buildTopPanel() {
        const panel = document.createElement('div');
        panel.id = 'ms2-top-panel';
        panel.innerHTML = `
            <div class="ms2-top-header">
                <h2>📂 Top 50 & Categories</h2>
                <button class="mot-close" onclick="document.getElementById('ms2-top-panel').classList.remove('active');document.getElementById('ms2BtnCategories').style.background='rgba(34,197,94,0.15)'">✕</button>
            </div>
            <div class="ms2-top-content" id="ms2TopContent">
                <div class="fs-loading">Loading Top 50 & Categories...</div>
            </div>
        `;
        document.body.appendChild(panel);
        buildTopSection(panel.querySelector('#ms2TopContent'));
    }

    // ════════════════════════════════════════════════════════════════
    //  INIT — Poll until React renders, then enhance
    // ════════════════════════════════════════════════════════════════
    function init() {
        const fc = findFilterContainer();
        if (!fc) {
            // React may not have rendered yet — retry
            setTimeout(init, 500);
            return;
        }

        console.log('[MS2 Enhancer] Filter container found, injecting enhancements');

        injectStyles();
        injectFilterButtons(fc);
        buildMotivationOverlay();
        buildFreestyleOverlay();
        buildTopPanel();
        startGenreObserver();

        // Re-inject buttons if React re-renders
        const observer = new MutationObserver(() => {
            const fc2 = findFilterContainer();
            if (fc2 && !fc2.querySelector('#ms2BtnMotivation')) {
                injectFilterButtons(fc2);
            }
        });
        observer.observe(document.body, { childList: true, subtree: true });
    }

    // Wait for page to be ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => setTimeout(init, 1000));
    } else {
        setTimeout(init, 1000);
    }
})();
