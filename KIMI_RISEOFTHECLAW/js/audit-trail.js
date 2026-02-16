/**
 * Data Audit Trail and Missing Data Explanations
 *
 * Provides transparency about:
 * - Whether data is live/forward-facing or back-tested
 * - When trades were made
 * - Why data might be missing
 * - When missing data will be populated
 */

// Data source information
const DATA_SOURCE_INFO = {
    type: 'SIMULATED', // or 'LIVE'
    description: 'Back-tested simulation data from January 2024',
    startDate: '2024-01-15',
    auditTrail: {
        algorithms: 'Created 2024-01-15, simulated performance over 30 days',
        picks: 'Entry dates range from 2026-01-25 to 2026-02-13 (paper trading)',
        lastUpdated: null // Will be set dynamically
    }
};

// Initialize audit trail display
document.addEventListener('DOMContentLoaded', () => {
    setupDataSourceBadge();
    setupMissingDataTooltips();
});

/**
 * Setup clickable data source badge with audit trail
 */
function setupDataSourceBadge() {
    const badge = document.getElementById('dataSourceBadge');
    if (!badge) return;

    badge.addEventListener('click', showDataAuditTrail);

    // Update badge based on data source
    if (DATA_SOURCE_INFO.type === 'LIVE') {
        badge.style.background = '#3b82f6'; // Blue for live
        badge.textContent = '🔴 LIVE DATA';
        badge.title = 'Click for data audit trail - LIVE forward-facing trades';
    }
}

/**
 * Show detailed data audit trail modal
 */
function showDataAuditTrail() {
    const modal = document.createElement('div');
    modal.className = 'modal active';
    modal.style.zIndex = '10000';

    const isLive = DATA_SOURCE_INFO.type === 'LIVE';

    modal.innerHTML = `
        <div class="modal-content" style="max-width: 600px;">
            <div class="modal-header">
                <h3>📋 Data Audit Trail</h3>
                <button class="modal-close" onclick="this.closest('.modal').remove()">&times;</button>
            </div>
            <div class="modal-body">
                <div style="background: ${isLive ? '#1e3a5f' : '#2a2a3e'}; padding: 16px; border-radius: 8px; margin-bottom: 16px;">
                    <div style="font-size: 18px; font-weight: 700; margin-bottom: 8px;">
                        ${isLive ? '🔴 LIVE Forward-Facing Data' : '📊 Simulated Back-Testing Data'}
                    </div>
                    <div style="color: #8888aa; font-size: 14px;">
                        ${DATA_SOURCE_INFO.description}
                    </div>
                </div>

                <div style="margin-bottom: 20px;">
                    <h4 style="margin-bottom: 12px; color: #e0e0f0;">Data Sources</h4>

                    <div style="background: rgba(18, 18, 42, 0.5); padding: 12px; border-radius: 6px; margin-bottom: 8px;">
                        <div style="font-weight: 600; margin-bottom: 4px;">📈 Algorithms</div>
                        <div style="font-size: 13px; color: #8888aa;">${DATA_SOURCE_INFO.auditTrail.algorithms}</div>
                        ${!isLive ? '<div style="font-size: 12px; color: #f59e0b; margin-top: 4px;">⚠️ Performance metrics are simulated, not real trades</div>' : ''}
                    </div>

                    <div style="background: rgba(18, 18, 42, 0.5); padding: 12px; border-radius: 6px; margin-bottom: 8px;">
                        <div style="font-weight: 600; margin-bottom: 4px;">💼 Active Picks</div>
                        <div style="font-size: 13px; color: #8888aa;">${DATA_SOURCE_INFO.auditTrail.picks}</div>
                        ${!isLive ? '<div style="font-size: 12px; color: #f59e0b; margin-top: 4px;">⚠️ Entry dates are for paper trading demonstration</div>' : ''}
                    </div>

                    <div style="background: rgba(18, 18, 42, 0.5); padding: 12px; border-radius: 6px;">
                        <div style="font-weight: 600; margin-bottom: 4px;">🔄 Update Frequency</div>
                        <div style="font-size: 13px; color: #8888aa;">${isLive ? 'Every 15 minutes via GitHub Actions' : 'Static simulated data (no live updates)'}</div>
                    </div>
                </div>

                ${!isLive ? `
                <div style="background: rgba(251, 146, 60, 0.1); border-left: 3px solid #f59e0b; padding: 12px; border-radius: 4px; margin-bottom: 16px;">
                    <div style="font-weight: 600; color: #f59e0b; margin-bottom: 6px;">📌 Important Note</div>
                    <div style="font-size: 13px; color: #e0e0f0;">
                        This dashboard currently displays <strong>simulated back-testing data</strong> to demonstrate the UI and algorithm comparison features.
                        <br><br>
                        <strong>For LIVE forward-facing data:</strong> Switch to the live competition view (coming soon) which tracks real-time paper trades starting from ${new Date().toLocaleDateString()}.
                    </div>
                </div>
                ` : ''}

                <div style="margin-top: 16px;">
                    <h4 style="margin-bottom: 8px; color: #e0e0f0;">Trade Timeline Verification</h4>
                    <div style="font-size: 13px; color: #8888aa;">
                        ${isLive ?
                            'All entry timestamps are UTC and can be verified against API logs. Each trade includes entry date, price, and algorithm ID.' :
                            'Simulated entry dates show hypothetical trades. Check algorithms.json and active_picks.json for full dataset.'
                        }
                    </div>
                </div>

                <div style="margin-top: 20px; padding-top: 16px; border-top: 1px solid rgba(136, 136, 170, 0.2);">
                    <div style="font-size: 12px; color: #8888aa;">
                        Last Updated: <span style="color: #e0e0f0;">${new Date().toLocaleString()}</span>
                    </div>
                </div>
            </div>
        </div>
    `;

    document.body.appendChild(modal);

    // Close on outside click
    modal.addEventListener('click', (e) => {
        if (e.target === modal) {
            modal.remove();
        }
    });
}

/**
 * Setup tooltips for missing data scenarios
 */
function setupMissingDataTooltips() {
    // Monitor for empty states and add helpful tooltips
    const observer = new MutationObserver(() => {
        checkForEmptyStates();
    });

    observer.observe(document.body, {
        childList: true,
        subtree: true
    });

    checkForEmptyStates();
}

/**
 * Check for empty states and add helpful messages
 */
function checkForEmptyStates() {
    // Check leaderboard
    const leaderboardBody = document.getElementById('leaderboardBody');
    if (leaderboardBody) {
        const rows = leaderboardBody.querySelectorAll('tr');
        if (rows.length === 1) {
            const cell = rows[0].querySelector('td');
            if (cell && cell.colSpan > 1) {
                if (!cell.querySelector('.help-icon')) {
                    addHelpIcon(cell, 'No algorithms found for this filter combination. Try selecting "All Algorithms" or a different category.');
                }
            }
        }
    }

    // Check active picks
    const picksBody = document.getElementById('picksBody');
    if (picksBody) {
        const rows = picksBody.querySelectorAll('tr');
        if (rows.length === 1) {
            const cell = rows[0].querySelector('td');
            if (cell && cell.colSpan > 1) {
                if (!cell.querySelector('.help-icon')) {
                    addHelpIcon(cell, 'No active picks found. This could mean:\n• No trades match your filters\n• Algorithms are in "scan mode" waiting for signals\n• All positions have been closed\n\nCheck back after the next market scan (every 15 minutes).');
                }
            }
        }
    }

    // Check category breakdown
    const breakdownGrid = document.getElementById('breakdownGrid');
    if (breakdownGrid && breakdownGrid.children.length === 0) {
        if (!breakdownGrid.querySelector('.empty-message')) {
            breakdownGrid.innerHTML = `
                <div class="empty-message" style="grid-column: 1 / -1; text-align: center; padding: 40px; background: rgba(18, 18, 42, 0.5); border-radius: 12px;">
                    <div style="font-size: 48px; margin-bottom: 16px;">📊</div>
                    <div style="font-size: 16px; font-weight: 600; margin-bottom: 8px;">No Category Data Available</div>
                    <div style="font-size: 14px; color: #8888aa;">
                        Category breakdown will appear once algorithms start trading.<br>
                        Expected population time: Within 24 hours of launch
                    </div>
                </div>
            `;
        }
    }
}

/**
 * Add help icon with tooltip
 */
function addHelpIcon(element, message) {
    const icon = document.createElement('span');
    icon.className = 'help-icon';
    icon.innerHTML = ' ❓';
    icon.style.cursor = 'help';
    icon.style.marginLeft = '8px';
    icon.style.fontSize = '14px';
    icon.title = message;

    icon.addEventListener('click', () => {
        showHelpModal(message);
    });

    element.appendChild(icon);
}

/**
 * Show help modal with detailed explanation
 */
function showHelpModal(message) {
    const modal = document.createElement('div');
    modal.className = 'modal active';
    modal.style.zIndex = '10000';

    modal.innerHTML = `
        <div class="modal-content" style="max-width: 500px;">
            <div class="modal-header">
                <h3>ℹ️ Why is this data missing?</h3>
                <button class="modal-close" onclick="this.closest('.modal').remove()">&times;</button>
            </div>
            <div class="modal-body">
                <div style="background: rgba(59, 130, 246, 0.1); border-left: 3px solid #3b82f6; padding: 16px; border-radius: 4px; white-space: pre-wrap;">
                    ${message}
                </div>

                <div style="margin-top: 20px; padding-top: 16px; border-top: 1px solid rgba(136, 136, 170, 0.2);">
                    <div style="font-size: 14px; font-weight: 600; margin-bottom: 8px;">What you can do:</div>
                    <ul style="margin: 0; padding-left: 20px; color: #8888aa; font-size: 13px;">
                        <li>Try changing your filter settings</li>
                        <li>Check back after the next update (every 15 minutes)</li>
                        <li>Click "🔄 Refresh" to manually reload data</li>
                        <li>View the data audit trail for more information</li>
                    </ul>
                </div>
            </div>
        </div>
    `;

    document.body.appendChild(modal);

    modal.addEventListener('click', (e) => {
        if (e.target === modal) {
            modal.remove();
        }
    });
}

// Export functions for testing
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        showDataAuditTrail,
        setupMissingDataTooltips,
        DATA_SOURCE_INFO
    };
}
