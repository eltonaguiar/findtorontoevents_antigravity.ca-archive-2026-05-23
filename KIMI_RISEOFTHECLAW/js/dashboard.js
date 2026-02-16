// Main dashboard logic
let currentData = null;
let refreshInterval = null;
let currentCategory = 'all';
let currentSort = 'return';

// Initialize dashboard
document.addEventListener('DOMContentLoaded', async () => {
    await loadDashboardData();
    startAutoRefresh();
    updateLastUpdated();
});

// Load dashboard data
async function loadDashboardData() {
    try {
        currentData = await fetchAlgorithmData();
        
        // Filter by time range
        const filteredData = filterDataByTimeRange(currentData, currentTimeRange);
        
        // Update all sections
        updatePerformanceCards(filteredData);
        initPortfolioChart(filteredData);
        renderLeaderboard(filteredData);
        renderActivePicks(filteredData);
        renderCategoryBreakdown(filteredData);
        
        updateLastUpdated();
    } catch (error) {
        console.error('Error loading dashboard:', error);
    }
}

// Update performance cards
function updatePerformanceCards(data) {
    const algorithms = data.algorithms;

    // Handle empty algorithms array
    if (!algorithms || algorithms.length === 0) {
        console.warn('No algorithms data available');
        document.getElementById('topPerformer').textContent = 'Waiting for data...';
        document.getElementById('topPerformerReturn').textContent = '0%';
        document.getElementById('bestWinRate').textContent = '0%';
        document.getElementById('bestWinRateAlgo').textContent = 'Waiting for data...';
        document.getElementById('mostActive').textContent = 'Waiting for data...';
        document.getElementById('mostActiveCount').textContent = '0 picks';
        document.getElementById('bestSharpe').textContent = '0.00';
        document.getElementById('bestSharpeAlgo').textContent = 'Waiting for data...';
        document.getElementById('lowestDrawdown').textContent = '0%';
        document.getElementById('lowestDrawdownAlgo').textContent = 'Waiting for data...';
        return;
    }

    // Top performer - with initial value
    const topPerformer = algorithms.reduce((best, algo) =>
        algo.totalReturn > best.totalReturn ? algo : best,
        algorithms[0]
    );
    document.getElementById('topPerformer').textContent = topPerformer.name;
    document.getElementById('topPerformerReturn').textContent =
        `${topPerformer.totalReturn >= 0 ? '+' : ''}${topPerformer.totalReturn.toFixed(2)}%`;
    document.getElementById('topPerformerReturn').className =
        `perf-sub ${topPerformer.totalReturn >= 0 ? 'return-positive' : 'return-negative'}`;

    // Best win rate - with initial value
    const bestWinRate = algorithms.reduce((best, algo) =>
        algo.winRate > best.winRate ? algo : best,
        algorithms[0]
    );
    document.getElementById('bestWinRate').textContent = `${bestWinRate.winRate.toFixed(1)}%`;
    document.getElementById('bestWinRateAlgo').textContent = bestWinRate.name;

    // Most active - with initial value
    const mostActive = algorithms.reduce((most, algo) =>
        algo.activePicks > most.activePicks ? algo : most,
        algorithms[0]
    );
    document.getElementById('mostActive').textContent = mostActive.name;
    document.getElementById('mostActiveCount').textContent = `${mostActive.activePicks} picks`;

    // Best Sharpe - with initial value
    const bestSharpe = algorithms.reduce((best, algo) =>
        algo.sharpeRatio > best.sharpeRatio ? algo : best,
        algorithms[0]
    );
    document.getElementById('bestSharpe').textContent = bestSharpe.sharpeRatio.toFixed(2);
    document.getElementById('bestSharpeAlgo').textContent = bestSharpe.name;

    // Lowest drawdown - with initial value
    const lowestDrawdown = algorithms.reduce((best, algo) =>
        algo.maxDrawdown > best.maxDrawdown ? algo : best,
        algorithms[0]
    );
    document.getElementById('lowestDrawdown').textContent = `${lowestDrawdown.maxDrawdown.toFixed(1)}%`;
    document.getElementById('lowestDrawdownAlgo').textContent = lowestDrawdown.name;
}

// Render leaderboard
function renderLeaderboard(data) {
    let algorithms = [...data.algorithms];
    
    // Filter by category
    if (currentCategory !== 'all') {
        algorithms = algorithms.filter(a => a.category === currentCategory);
    }
    
    // Sort
    algorithms.sort((a, b) => {
        switch(currentSort) {
            case 'return': return b.totalReturn - a.totalReturn;
            case 'winRate': return b.winRate - a.winRate;
            case 'sharpe': return b.sharpeRatio - a.sharpeRatio;
            case 'value': return b.currentValue - a.currentValue;
            default: return b.totalReturn - a.totalReturn;
        }
    });
    
    const tbody = document.getElementById('leaderboardBody');
    
    if (algorithms.length === 0) {
        tbody.innerHTML = `<tr><td colspan="10" class="loading-cell">No algorithms found for this category.</td></tr>`;
        return;
    }
    
    var isLive = currentData && currentData.dataType === 'FORWARD_TEST';

    tbody.innerHTML = algorithms.map(function(algo, index) {
        var rank = index + 1;
        var rankClass = rank === 1 ? 'gold' : rank === 2 ? 'silver' : rank === 3 ? 'bronze' : '';
        var rowClass = rank <= 3 ? 'rank-' + rank : '';
        var returnClass = algo.totalReturn >= 0 ? 'return-positive' : 'return-negative';
        var hasTraded = algo.totalReturn !== 0 || (algo.activePicks || 0) > 0;

        // Status column: in live mode show scanning status when no trades
        var statusCol = '';
        if (isLive && !hasTraded) {
            statusCol = '<span style="color: #60a5fa; font-size: 11px;" title="' + (algo.nextAction || 'Scanning') + '">🔍 Scanning</span>';
        } else {
            var sparklineData = (algo.history || []).slice(-7).map(function(h) { return h.value; });
            if (sparklineData.length >= 2 && sparklineData[0] > 0) {
                var trend = ((sparklineData[sparklineData.length-1] - sparklineData[0]) / sparklineData[0] * 100);
                var trendClass = trend >= 0 ? 'return-positive' : 'return-negative';
                statusCol = '<span class="' + trendClass + '">' + (trend >= 0 ? '+' : '') + trend.toFixed(1) + '%</span>';
            } else {
                statusCol = '<span style="color: #8888aa;">--</span>';
            }
        }

        return '<tr class="' + rowClass + '" onclick="showAlgorithmDetails(\'' + algo.id + '\')" style="cursor: pointer;">' +
            '<td><div class="rank-badge ' + rankClass + '">' + rank + '</div></td>' +
            '<td>' +
                '<div class="algo-name-cell">' +
                    '<div class="algo-avatar">' + (algo.avatar || '📊') + '</div>' +
                    '<div class="algo-info">' +
                        '<div class="algo-name">' + algo.name + '</div>' +
                        '<div class="algo-category">' + getCategoryName(algo.category) + '</div>' +
                    '</div>' +
                '</div>' +
            '</td>' +
            '<td><span class="category-badge ' + algo.category + '">' + getCategoryName(algo.category) + '</span></td>' +
            '<td>$' + (algo.currentValue || 0).toLocaleString() + '</td>' +
            '<td class="' + returnClass + '">' + (algo.totalReturn >= 0 ? '+' : '') + (algo.totalReturn || 0).toFixed(2) + '%</td>' +
            '<td>' + (algo.winRate || 0).toFixed(1) + '%</td>' +
            '<td>' + (algo.activePicks || 0) + '</td>' +
            '<td>' + (algo.sharpeRatio || 0).toFixed(2) + '</td>' +
            '<td style="color: ' + ((algo.maxDrawdown || 0) < -15 ? '#ef4444' : '#8888aa') + '">' + (algo.maxDrawdown || 0).toFixed(1) + '%</td>' +
            '<td>' + statusCol + '</td>' +
        '</tr>';
    }).join('');
}

// Render active picks - ONLY real trades (no fakes)
function renderActivePicks(data) {
    console.log('[Dashboard] renderActivePicks called - dataType:', data.dataType, 'picks:', data.activePicks ? data.activePicks.length : 0);
    var tbody = document.getElementById('picksBody');
    var picks = (data.activePicks || []).slice();
    var isLive = data.dataType === 'FORWARD_TEST';
    var isBacktest = data.dataType === 'BACKTEST';

    // Apply category filter
    var categoryFilter = document.getElementById('pickCategoryFilter');
    var catVal = categoryFilter ? categoryFilter.value : 'all';
    if (catVal !== 'all') {
        picks = picks.filter(function(p) { return p.category === catVal; });
    }

    // Apply search filter
    var searchEl = document.getElementById('pickSearch');
    var searchTerm = searchEl ? searchEl.value.toLowerCase() : '';
    if (searchTerm) {
        picks = picks.filter(function(p) {
            return p.symbol.toLowerCase().indexOf(searchTerm) !== -1 ||
                   p.algorithm.toLowerCase().indexOf(searchTerm) !== -1;
        });
    }

    console.log('[Dashboard] After filters - picks remaining:', picks.length);

    if (picks.length === 0) {
        var msg = '';
        if (isLive) {
            msg = '<div style="padding: 30px; text-align: center;">' +
                '<div style="font-size: 36px; margin-bottom: 12px;">🔍</div>' +
                '<div style="font-size: 16px; font-weight: 600; margin-bottom: 8px;">No Active Picks Yet</div>' +
                '<div style="font-size: 13px; color: #8888aa; max-width: 500px; margin: 0 auto; line-height: 1.6;">' +
                    'All algorithms are actively scanning markets for trade signals. ' +
                    'Picks will appear here the moment an algorithm triggers an entry condition. ' +
                    'Crypto scans run 24/7; stock scans run during US market hours.' +
                '</div>' +
                '<div style="margin-top: 12px; font-size: 12px; color: #60a5fa;">' +
                    'Click the <strong>🔴 LIVE FORWARD TEST</strong> badge above for the full audit trail.' +
                '</div>' +
            '</div>';
        } else if (isBacktest) {
            msg = '<div style="padding: 20px; text-align: center; color: #8888aa;">' +
                'Backtest summary shown in the leaderboard above. ' +
                'Individual trade logs available in <a href="/kimi-claw/data/tier1_summary.json" target="_blank" style="color: #f59e0b;">tier1_summary.json</a>.' +
            '</div>';
        } else {
            msg = 'No active picks found.';
        }
        tbody.innerHTML = '<tr><td colspan="8" class="loading-cell">' + msg + '</td></tr>';
        return;
    }

    tbody.innerHTML = picks.map(function(pick) {
        var plClass = pick.plPercent >= 0 ? 'return-positive' : 'return-negative';
        var signalClass = pick.signal === 'buy' ? 'buy' : pick.signal === 'sell' ? 'sell' : 'hold';
        var priceFormat = function(p) {
            return typeof p === 'number' && p < 1 ? p.toFixed(6) : (typeof p === 'number' ? p.toLocaleString() : p);
        };

        return '<tr>' +
            '<td><strong>' + pick.symbol + '</strong></td>' +
            '<td>' + pick.algorithm + '</td>' +
            '<td><span class="category-badge ' + pick.category + '">' + getCategoryName(pick.category) + '</span></td>' +
            '<td>' + priceFormat(pick.entryPrice) + '</td>' +
            '<td>' + priceFormat(pick.currentPrice) + '</td>' +
            '<td class="' + plClass + '">' + (pick.plPercent >= 0 ? '+' : '') + pick.plPercent.toFixed(2) + '%</td>' +
            '<td>' + (pick.daysHeld || 0) + 'd</td>' +
            '<td><span class="signal-badge ' + signalClass + '">' + (pick.signal || 'hold').toUpperCase() + '</span></td>' +
        '</tr>';
    }).join('');
}

// Render category breakdown
function renderCategoryBreakdown(data) {
    const categories = ['stock', 'penny', 'crypto', 'meme', 'forex'];
    const grid = document.getElementById('breakdownGrid');
    
    grid.innerHTML = categories.map(cat => {
        const algos = data.algorithms.filter(a => a.category === cat);
        if (algos.length === 0) return '';
        
        const avgReturn = algos.reduce((sum, a) => sum + a.totalReturn, 0) / algos.length;
        const avgWinRate = algos.reduce((sum, a) => sum + a.winRate, 0) / algos.length;
        const totalPicks = algos.reduce((sum, a) => sum + a.activePicks, 0);
        const bestAlgo = algos.reduce((best, a) => a.totalReturn > best.totalReturn ? a : best, algos[0]);
        
        return `
            <div class="breakdown-card">
                <div class="breakdown-header">
                    <div class="breakdown-title">${getCategoryIcon(cat)} ${getCategoryName(cat)}</div>
                    <div class="breakdown-return ${avgReturn >= 0 ? 'return-positive' : 'return-negative'}">
                        ${avgReturn >= 0 ? '+' : ''}${avgReturn.toFixed(1)}%
                    </div>
                </div>
                <div class="breakdown-stats">
                    <div class="breakdown-stat">
                        <div class="breakdown-stat-value">${algos.length}</div>
                        <div class="breakdown-stat-label">Algorithms</div>
                    </div>
                    <div class="breakdown-stat">
                        <div class="breakdown-stat-value">${avgWinRate.toFixed(1)}%</div>
                        <div class="breakdown-stat-label">Avg Win Rate</div>
                    </div>
                    <div class="breakdown-stat">
                        <div class="breakdown-stat-value">${totalPicks}</div>
                        <div class="breakdown-stat-label">Active Picks</div>
                    </div>
                </div>
                <div style="margin-top: 12px; font-size: 12px; color: #8888aa;">
                    Top: <span style="color: #e0e0f0;">${bestAlgo.name}</span> 
                    (${bestAlgo.totalReturn >= 0 ? '+' : ''}${bestAlgo.totalReturn.toFixed(1)}%)
                </div>
            </div>
        `;
    }).join('');
}

// Filter by category
function filterCategory(category) {
    currentCategory = category;
    
    // Update button states
    document.querySelectorAll('.cat-btn').forEach(btn => {
        btn.classList.remove('active');
        if (btn.dataset.category === category) {
            btn.classList.add('active');
        }
    });
    
    renderLeaderboard(currentData);
}

// Sort leaderboard
function sortLeaderboard() {
    currentSort = document.getElementById('sortBy').value;
    renderLeaderboard(currentData);
}

// Filter picks
function filterPicks() {
    renderActivePicks(currentData);
}

// Show algorithm details modal
function showAlgorithmDetails(algoId) {
    const algo = currentData.algorithms.find(a => a.id === algoId);
    if (!algo) return;
    
    document.getElementById('modalAlgoName').textContent = algo.name;
    
    const returnClass = algo.totalReturn >= 0 ? 'return-positive' : 'return-negative';
    
    document.getElementById('modalBody').innerHTML = `
        <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 16px; margin-bottom: 24px;">
            <div style="background: rgba(18, 18, 42, 0.5); padding: 16px; border-radius: 12px;">
                <div style="font-size: 12px; color: #8888aa; text-transform: uppercase;">Portfolio Value</div>
                <div style="font-size: 24px; font-weight: 700;">$${algo.currentValue.toLocaleString()}</div>
            </div>
            <div style="background: rgba(18, 18, 42, 0.5); padding: 16px; border-radius: 12px;">
                <div style="font-size: 12px; color: #8888aa; text-transform: uppercase;">Total Return</div>
                <div style="font-size: 24px; font-weight: 700;" class="${returnClass}">
                    ${algo.totalReturn >= 0 ? '+' : ''}${algo.totalReturn.toFixed(2)}%
                </div>
            </div>
            <div style="background: rgba(18, 18, 42, 0.5); padding: 16px; border-radius: 12px;">
                <div style="font-size: 12px; color: #8888aa; text-transform: uppercase;">Win Rate</div>
                <div style="font-size: 24px; font-weight: 700;">${algo.winRate.toFixed(1)}%</div>
            </div>
            <div style="background: rgba(18, 18, 42, 0.5); padding: 16px; border-radius: 12px;">
                <div style="font-size: 12px; color: #8888aa; text-transform: uppercase;">Sharpe Ratio</div>
                <div style="font-size: 24px; font-weight: 700;">${algo.sharpeRatio.toFixed(2)}</div>
            </div>
        </div>
        
        <div style="margin-bottom: 16px;">
            <div style="font-size: 14px; font-weight: 600; margin-bottom: 12px;">Performance Metrics</div>
            <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px;">
                <div style="text-align: center; padding: 12px; background: rgba(18, 18, 42, 0.3); border-radius: 8px;">
                    <div style="font-size: 20px; font-weight: 700;">${algo.activePicks}</div>
                    <div style="font-size: 11px; color: #8888aa;">Active Picks</div>
                </div>
                <div style="text-align: center; padding: 12px; background: rgba(18, 18, 42, 0.3); border-radius: 8px;">
                    <div style="font-size: 20px; font-weight: 700; color: ${algo.maxDrawdown < -15 ? '#ef4444' : '#e0e0f0'};">${algo.maxDrawdown.toFixed(1)}%</div>
                    <div style="font-size: 11px; color: #8888aa;">Max Drawdown</div>
                </div>
                <div style="text-align: center; padding: 12px; background: rgba(18, 18, 42, 0.3); border-radius: 8px;">
                    <div style="font-size: 20px; font-weight: 700;">$${algo.startingValue.toLocaleString()}</div>
                    <div style="font-size: 11px; color: #8888aa;">Starting Value</div>
                </div>
            </div>
        </div>
        
        <div style="font-size: 14px; font-weight: 600; margin-bottom: 12px;">Category</div>
        <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 16px;">
            <span class="category-badge ${algo.category}">${getCategoryName(algo.category)}</span>
        </div>
    `;
    
    document.getElementById('algoModal').classList.add('active');
}

// Close modal
function closeModal() {
    document.getElementById('algoModal').classList.remove('active');
}

// Close modal on outside click
document.addEventListener('click', (e) => {
    const modal = document.getElementById('algoModal');
    if (e.target === modal) {
        closeModal();
    }
});

// Auto refresh
function startAutoRefresh() {
    const interval = parseInt(document.getElementById('refreshInterval')?.value || '60');
    
    if (refreshInterval) {
        clearInterval(refreshInterval);
    }
    
    if (interval > 0) {
        refreshInterval = setInterval(() => {
            loadDashboardData();
        }, interval * 1000);
    }
}

function setRefreshInterval() {
    startAutoRefresh();
}

function manualRefresh() {
    loadDashboardData();
}

// Update last updated timestamp
function updateLastUpdated() {
    const now = new Date();
    document.getElementById('lastUpdated').textContent = 
        now.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

// Export data
function exportData() {
    if (!currentData) return;
    
    const exportObj = {
        timestamp: new Date().toISOString(),
        algorithms: currentData.algorithms,
        activePicks: currentData.activePicks
    };
    
    const blob = new Blob([JSON.stringify(exportObj, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `rise-of-the-claw-${new Date().toISOString().split('T')[0]}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}
