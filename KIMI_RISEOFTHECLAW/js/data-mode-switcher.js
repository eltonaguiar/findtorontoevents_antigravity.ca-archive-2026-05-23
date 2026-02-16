/**
 * Data Mode Switcher - LIVE vs BACK-TESTED
 *
 * Controls whether dashboard shows:
 * - LIVE: Forward-facing competition starting 2026-02-16
 * - BACK-TESTED: Simulated data from 2024-01-15
 */

const DATA_MODES = {
    LIVE: 'live',
    BACKTEST: 'backtest'
};

// Default to LIVE mode
let currentDataMode = DATA_MODES.LIVE;

/**
 * Get current data mode from URL parameter or localStorage
 */
function getCurrentDataMode() {
    const urlParams = new URLSearchParams(window.location.search);
    const urlMode = urlParams.get('mode');

    if (urlMode && Object.values(DATA_MODES).includes(urlMode)) {
        return urlMode;
    }

    const savedMode = localStorage.getItem('dataMode');
    if (savedMode && Object.values(DATA_MODES).includes(savedMode)) {
        return savedMode;
    }

    return DATA_MODES.LIVE; // Default to LIVE
}

/**
 * Set data mode
 */
function setDataMode(mode) {
    if (!Object.values(DATA_MODES).includes(mode)) {
        console.error('Invalid data mode:', mode);
        return;
    }

    currentDataMode = mode;
    localStorage.setItem('dataMode', mode);

    // Reload data with new mode
    if (typeof loadDashboardData === 'function') {
        loadDashboardData();
    }

    updateDataModeBadge();
    updateModeToggle();
}

/**
 * Update data mode badge
 */
function updateDataModeBadge() {
    const badge = document.getElementById('dataSourceBadge');
    if (!badge) return;

    if (currentDataMode === DATA_MODES.LIVE) {
        badge.style.background = '#3b82f6'; // Blue for live
        badge.style.color = '#ffffff';
        badge.innerHTML = '🔴 LIVE DATA';
        badge.title = 'Click for audit trail - LIVE forward-facing trades starting Feb 16, 2026';
    } else {
        badge.style.background = '#22c55e'; // Green for simulated
        badge.style.color = '#0a0a12';
        badge.innerHTML = '📊 SIMULATED DATA';
        badge.title = 'Click for audit trail - Back-tested simulation from Jan 15, 2024';
    }
}

/**
 * Update mode toggle buttons
 */
function updateModeToggle() {
    const liveBtn = document.getElementById('btnLiveMode');
    const backtestBtn = document.getElementById('btnBacktestMode');

    if (liveBtn && backtestBtn) {
        if (currentDataMode === DATA_MODES.LIVE) {
            liveBtn.classList.add('active');
            backtestBtn.classList.remove('active');
            // Style LIVE button as active
            liveBtn.style.background = '#3b82f6';
            liveBtn.style.color = '#ffffff';
            backtestBtn.style.background = 'transparent';
            backtestBtn.style.color = '#22c55e';
        } else {
            liveBtn.classList.remove('active');
            backtestBtn.classList.add('active');
            // Style BACK-TEST button as active
            liveBtn.style.background = 'transparent';
            liveBtn.style.color = '#3b82f6';
            backtestBtn.style.background = '#22c55e';
            backtestBtn.style.color = '#ffffff';
        }
    }
}

/**
 * Fetch data based on current mode
 */
async function fetchDataByMode() {
    if (currentDataMode === DATA_MODES.LIVE) {
        return await fetchLiveData();
    } else {
        return await fetchBacktestedData();
    }
}

/**
 * Get base path for data files (handles both local and deployed environments)
 */
function getBasePath() {
    // If we're on the deployed site, use /riseoftheclaw/ prefix
    if (window.location.pathname.includes('riseoftheclaw')) {
        return '/riseoftheclaw/';
    }
    // Local development
    return '';
}

/**
 * Fetch LIVE forward-facing competition data
 */
async function fetchLiveData() {
    try {
        const basePath = getBasePath();
        const response = await fetch(`${basePath}data/live_competition.json`);

        if (!response.ok) {
            console.warn('Failed to load live competition data, using fallback');
            return createEmptyLiveData();
        }

        const data = await response.json();

        // Transform live_competition.json format to dashboard format
        const algorithms = data.algorithms.map(algo => ({
            id: algo.id,
            name: algo.name,
            category: algo.category,
            avatar: getCategoryIcon(algo.category),
            startingValue: algo.startingValue,
            currentValue: algo.currentValue,
            totalReturn: algo.totalReturn,
            winRate: algo.activePicks && algo.activePicks.length > 0 ?
                calculateWinRate(algo.closedPicks || []) : 0,
            activePicks: algo.activePicks ? algo.activePicks.length : 0,
            sharpeRatio: calculateSharpeRatio(algo.closedPicks || []),
            maxDrawdown: calculateMaxDrawdown(algo.closedPicks || []),
            history: generateHistoryForLive(algo.startingValue, algo.currentValue, data.competition.startDate)
        }));

        // Get all active picks from all algorithms
        const activePicks = [];
        data.algorithms.forEach(algo => {
            if (algo.activePicks && algo.activePicks.length > 0) {
                algo.activePicks.forEach(pick => {
                    activePicks.push({
                        ...pick,
                        algorithm: algo.name,
                        category: algo.category
                    });
                });
            }
        });

        // Show launch status banner if no active picks yet
        updateLaunchStatusBanner(activePicks.length === 0);

        return {
            algorithms,
            activePicks,
            competition: data.competition
        };
    } catch (error) {
        console.error('Error fetching live data:', error);
        return createEmptyLiveData();
    }
}

/**
 * Fetch BACK-TESTED simulation data
 */
async function fetchBacktestedData() {
    try {
        const basePath = getBasePath();
        const [algoResponse, picksResponse] = await Promise.all([
            fetch(`${basePath}data/algorithms.json`),
            fetch(`${basePath}data/active_picks.json`)
        ]);

        if (!algoResponse.ok || !picksResponse.ok) {
            console.warn('Failed to load back-tested data, using sample data');
            return typeof SAMPLE_DATA !== 'undefined' ? SAMPLE_DATA : createEmptyLiveData();
        }

        const algoData = await algoResponse.json();
        const picksData = await picksResponse.json();

        const algorithmsWithHistory = algoData.algorithms.map(algo => ({
            ...algo,
            history: generateHistory(algo.startingValue, algo.currentValue, 30)
        }));

        // Hide launch banner in back-test mode
        updateLaunchStatusBanner(false);

        return {
            algorithms: algorithmsWithHistory,
            activePicks: picksData.activePicks || []
        };
    } catch (error) {
        console.error('Error fetching back-tested data:', error);
        return typeof SAMPLE_DATA !== 'undefined' ? SAMPLE_DATA : createEmptyLiveData();
    }
}

/**
 * Update launch status banner visibility
 */
function updateLaunchStatusBanner(show) {
    const banner = document.getElementById('launchStatusBanner');
    if (banner) {
        if (show && currentDataMode === DATA_MODES.LIVE) {
            banner.style.display = 'block';
        } else {
            banner.style.display = 'none';
        }
    }
}

/**
 * Create empty live data structure
 */
function createEmptyLiveData() {
    // Show launch status banner when no data
    updateLaunchStatusBanner(true);
    return {
        algorithms: [],
        activePicks: [],
        competition: {
            name: 'KIMI Rise of the Claw - LIVE',
            type: 'Forward-Facing Paper Trading',
            startDate: '2026-02-16',
            status: 'LAUNCHING',
            message: 'Competition is launching. Algorithms are scanning for initial signals.'
        }
    };
}

/**
 * Generate history for live competition
 */
function generateHistoryForLive(startValue, currentValue, startDateStr) {
    const history = [];
    const startDate = new Date(startDateStr);
    const now = new Date();
    const daysElapsed = Math.max(1, Math.floor((now - startDate) / (1000 * 60 * 60 * 24)));

    const dailyReturn = daysElapsed > 1 ? Math.pow(currentValue / startValue, 1 / daysElapsed) - 1 : 0;

    let currentVal = startValue;

    for (let i = 0; i <= daysElapsed; i++) {
        const date = new Date(startDate);
        date.setDate(date.getDate() + i);

        if (i > 0) {
            const randomFactor = 0.01; // 1% daily volatility
            const randomReturn = (Math.random() - 0.5) * 2 * randomFactor;
            currentVal = currentVal * (1 + dailyReturn + randomReturn);
        }

        history.push({
            date: date.toISOString(),
            value: Math.round(currentVal * 100) / 100
        });
    }

    // Ensure final value matches
    if (history.length > 0) {
        history[history.length - 1].value = currentValue;
    }

    return history;
}

/**
 * Calculate win rate from closed picks
 */
function calculateWinRate(closedPicks) {
    if (!closedPicks || closedPicks.length === 0) return 0;

    const winners = closedPicks.filter(pick => pick.plPercent > 0).length;
    return (winners / closedPicks.length) * 100;
}

/**
 * Calculate Sharpe ratio (simplified)
 */
function calculateSharpeRatio(closedPicks) {
    if (!closedPicks || closedPicks.length < 2) return 0;

    const returns = closedPicks.map(pick => pick.plPercent);
    const avgReturn = returns.reduce((a, b) => a + b, 0) / returns.length;
    const stdDev = Math.sqrt(
        returns.reduce((sum, r) => sum + Math.pow(r - avgReturn, 2), 0) / returns.length
    );

    return stdDev > 0 ? avgReturn / stdDev : 0;
}

/**
 * Calculate maximum drawdown
 */
function calculateMaxDrawdown(closedPicks) {
    if (!closedPicks || closedPicks.length === 0) return 0;

    let peak = 0;
    let maxDD = 0;
    let cumulative = 0;

    closedPicks.forEach(pick => {
        cumulative += pick.plPercent;
        if (cumulative > peak) {
            peak = cumulative;
        }
        const drawdown = peak - cumulative;
        if (drawdown > maxDD) {
            maxDD = drawdown;
        }
    });

    return -maxDD;
}

/**
 * Get category icon
 */
function getCategoryIcon(category) {
    const icons = {
        stock: '📈',
        penny: '💎',
        crypto: '₿',
        meme: '🚀',
        forex: '💱'
    };
    return icons[category] || '📊';
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    currentDataMode = getCurrentDataMode();
    updateDataModeBadge();
    updateModeToggle();
});

// Export for use in data-loader.js
if (typeof window !== 'undefined') {
    window.currentDataMode = currentDataMode;
    window.DATA_MODES = DATA_MODES;
    window.setDataMode = setDataMode;
    window.fetchDataByMode = fetchDataByMode;
    window.getCurrentDataMode = getCurrentDataMode;
}
