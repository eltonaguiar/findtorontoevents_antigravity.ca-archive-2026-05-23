"""
Display health check results on audit dashboard.
This script loads system_health_check.json and renders alerts.
"""

async function loadSystemHealthChecks() {
    try {
        const response = await fetch('data/system_health_check.json');
        if (!response.ok) return; // File may not exist yet

        const data = await response.json();
        const alerts = data.health_check?.alerts || [];

        if (alerts.length === 0) {
            return; // No alerts to display
        }

        // Create health alerts container
        const container = document.getElementById('perf-alerts') ||
                         document.querySelector('.perf-alerts') ||
                         document.querySelector('.summary-row')?.parentElement;

        if (!container) return;

        // Add system health alerts
        const healthSection = document.createElement('div');
        healthSection.id = 'system-health-alerts';
        healthSection.className = 'perf-alerts';
        healthSection.style.marginBottom = '12px';

        const title = document.createElement('div');
        title.style.fontSize = '12px';
        title.style.fontWeight = '700';
        title.style.color = '#f59e0b';
        title.textContent = '🔧 System Health Alerts';
        healthSection.appendChild(title);

        // Map severity to CSS class
        const severityMap = {
            'error': 'sev-CRITICAL',
            'warn': 'sev-HIGH'
        };

        for (const alert of alerts) {
            const alertEl = document.createElement('div');
            const severity = alert.severity === 'error' ? 'CRITICAL' : 'HIGH';
            alertEl.className = `perf-alert ${severityMap[alert.severity] || 'sev-HIGH'}`;

            alertEl.innerHTML = `
                <span class="pa-sev">${severity}</span>
                <span class="pa-msg"><strong>${alert.check}</strong><br/>${alert.message}</span>
                <span class="pa-action">${alert.action}</span>
            `;

            healthSection.appendChild(alertEl);
        }

        // Insert before first section
        const firstCard = container.querySelector('.summary-row') ||
                         container.querySelector('.stat-card')?.closest('.summary-row');

        if (firstCard) {
            firstCard.parentElement.insertBefore(healthSection, firstCard);
        } else {
            container.insertBefore(healthSection, container.firstChild);
        }

        // Update header with health status badge
        const header = document.querySelector('.header h1');
        if (header && !header.querySelector('.health-badge')) {
            const badge = document.createElement('span');
            badge.className = 'health-badge';
            badge.style.fontSize = '14px';
            badge.style.marginLeft = '8px';
            badge.style.display = 'inline-block';
            badge.style.padding = '4px 8px';
            badge.style.borderRadius = '4px';

            if (alerts.some(a => a.severity === 'error')) {
                badge.style.background = 'rgba(239, 68, 68, 0.2)';
                badge.style.color = '#f87171';
                badge.textContent = '🔴 System Alert';
            } else {
                badge.style.background = 'rgba(249, 115, 22, 0.15)';
                badge.style.color = '#fd9b00';
                badge.textContent = '🟡 Warning';
            }

            header.appendChild(badge);
        }

    } catch (error) {
        console.log('Health check data not available yet');
    }
}

// Run on page load
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', loadSystemHealthChecks);
} else {
    loadSystemHealthChecks();
}

// Refresh health checks every 5 minutes
setInterval(loadSystemHealthChecks, 5 * 60 * 1000);
