/**
 * Tournament Leaderboard — Rise of the Claw v3
 * Loads data/tournament.json and renders ranked algorithm standings
 * with score, status badges, win rate, and drought indicators.
 */

var tournamentLoaded = false;

function tournamentBadge(status, tier) {
    var icons = { CHAMPION: '🏆', RISING: '📈', SCANNING: '🔍', WARNING: '⚠️', PROBATION: '🔴' };
    var colors = { CHAMPION: '#f59e0b', RISING: '#22c55e', SCANNING: '#3b82f6', WARNING: '#f59e0b', PROBATION: '#ef4444' };
    var icon = icons[status] || '📊';
    var color = colors[status] || '#8888aa';
    return '<span style="color:' + color + ';font-weight:700;">' + icon + ' ' + status + '</span>';
}

function tierBadge(tier) {
    if (tier === 'TIER_1') return '<span style="background:rgba(59,130,246,0.2);color:#60a5fa;padding:2px 7px;border-radius:10px;font-size:11px;font-weight:600;">TIER 1</span>';
    return '<span style="background:rgba(136,136,170,0.2);color:#8888aa;padding:2px 7px;border-radius:10px;font-size:11px;font-weight:600;">SCOUT</span>';
}

function scorebar(score) {
    var pct = Math.min(Math.max(score, 0), 100);
    var color = score >= 60 ? '#f59e0b' : score >= 45 ? '#22c55e' : score >= 30 ? '#3b82f6' : '#ef4444';
    return '<div style="display:flex;align-items:center;gap:6px;">' +
        '<div style="flex:1;background:rgba(136,136,170,0.15);border-radius:4px;height:6px;overflow:hidden;">' +
            '<div style="width:' + pct + '%;height:100%;background:' + color + ';border-radius:4px;"></div>' +
        '</div>' +
        '<span style="color:' + color + ';font-weight:700;min-width:32px;text-align:right;">' + score + '</span>' +
    '</div>';
}

async function loadTournament() {
    var container = document.getElementById('tournamentBody');
    var headerEl  = document.getElementById('tournamentPhase');
    if (!container) return;

    try {
        var cacheBust = '?_=' + Date.now();
        var basePath = (window.location.pathname.indexOf('riseoftheclaw') !== -1) ? '/riseoftheclaw/' : '';
        var resp = await fetch(basePath + 'data/tournament.json' + cacheBust);

        if (!resp.ok) {
            container.innerHTML = '<tr><td colspan="8" class="loading-cell" style="color:#f59e0b;">⚠ tournament.json not yet available — will appear after next scanner run</td></tr>';
            return;
        }

        var t = await resp.json();
        if (!t || !t.rankings || t.rankings.length === 0) {
            container.innerHTML = '<tr><td colspan="8" class="loading-cell">No tournament data yet.</td></tr>';
            return;
        }

        if (headerEl) {
            headerEl.innerHTML = '<span style="background:rgba(245,158,11,0.15);color:#f59e0b;border:1px solid rgba(245,158,11,0.3);padding:2px 10px;border-radius:12px;font-size:12px;font-weight:600;">' +
                t.phase + ' · Day ' + (t.daysInCompetition || 1) + '</span>';
        }

        var rows = t.rankings.map(function(r) {
            var winRateColor = r.winRate >= 60 ? '#22c55e' : r.winRate >= 40 ? '#f59e0b' : '#ef4444';
            var droughtColor = r.droughtScans === 0 ? '#22c55e' : r.droughtScans < 5 ? '#f59e0b' : '#ef4444';
            var retColor     = r.totalReturn >= 0 ? '#22c55e' : '#ef4444';
            var rankEl       = r.rank === 1 ? '<span style="color:#f59e0b;font-weight:900;">🥇 1</span>'
                             : r.rank === 2 ? '<span style="color:#aaa;font-weight:900;">🥈 2</span>'
                             : r.rank === 3 ? '<span style="color:#cd7f32;font-weight:900;">🥉 3</span>'
                             : '<span style="color:#8888aa;">' + r.rank + '</span>';
            return '<tr>' +
                '<td style="text-align:center">' + rankEl + '</td>' +
                '<td>' +
                    '<div style="font-weight:600;">' + r.name + '</div>' +
                    '<div style="margin-top:3px;">' + tierBadge(r.tier) + '</div>' +
                '</td>' +
                '<td>' + tournamentBadge(r.status, r.tier) + '</td>' +
                '<td style="min-width:120px">' + scorebar(r.score) + '</td>' +
                '<td style="color:' + retColor + ';text-align:center;font-weight:700;">' +
                    (r.totalReturn >= 0 ? '+' : '') + r.totalReturn.toFixed(2) + '%' +
                '</td>' +
                '<td style="color:' + winRateColor + ';text-align:center;">' +
                    r.winRate + '% <small style="color:#8888aa;">(' + r.wins + 'W/' + r.losses + 'L)</small>' +
                '</td>' +
                '<td style="text-align:center;color:#aaa">' + r.activePicks + '</td>' +
                '<td style="color:' + droughtColor + ';text-align:center;">' +
                    (r.droughtScans === 0 ? '✅ Active' : r.droughtScans + ' scans') +
                '</td>' +
            '</tr>';
        }).join('');

        container.innerHTML = rows;
        tournamentLoaded = true;

    } catch (err) {
        container.innerHTML = '<tr><td colspan="8" class="loading-cell" style="color:#ef4444;">Error loading tournament.json: ' + err.message + '</td></tr>';
    }
}

document.addEventListener('DOMContentLoaded', function() {
    loadTournament();
    // Refresh every 5 minutes
    setInterval(loadTournament, 300000);
});
