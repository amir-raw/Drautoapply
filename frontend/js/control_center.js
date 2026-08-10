// Application Control Center Automation Controller
document.addEventListener('DOMContentLoaded', () => {
    initControlCenterEvents();
});

function initControlCenterEvents() {
    const form = document.getElementById('form-trigger-automation');
    if (form) form.addEventListener('submit', handleTriggerAutomation);
}

async function handleTriggerAutomation(e) {
    e.preventDefault();
    const urlInput = document.getElementById('input-job-url');
    const portalSelect = document.getElementById('select-portal-type');
    const modeSelect = document.getElementById('select-automation-mode');
    const btnRun = document.getElementById('btn-run-automation');
    const logBox = document.getElementById('log-content-stream');
    const badge = document.getElementById('auto-status-badge');

    const url = urlInput.value.trim();
    if (!url) return;

    const isAutonomous = modeSelect ? modeSelect.value === 'autonomous' : false;

    btnRun.disabled = true;
    btnRun.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${isAutonomous ? 'Running Autonomous Auto-Apply...' : 'Running Auto-Fill...'}`;
    badge.className = 'badge';
    badge.textContent = 'In Progress';

    logBox.innerHTML = `
        <div class="log-line text-muted">[0.0s] Initializing local Playwright browser...</div>
        <div class="log-line text-muted">[0.5s] Navigating to ${escapeHtml(url)}...</div>
        ${isAutonomous ? '<div class="log-line text-accent">[0.8s] ⚡ Autonomous Submit Mode ACTIVE</div>' : ''}
    `;

    try {
        const payload = {
            portal_url: url,
            job_type: portalSelect.value === 'auto' ? null : portalSelect.value,
            auto_submit: isAutonomous
        };

        const result = await apiFetch('/automation/trigger', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        // Append logs
        if (result.logs && result.logs.length) {
            logBox.innerHTML = result.logs.map(l => `
                <div class="log-line ${l.status}">
                    [${l.step}] ${escapeHtml(l.message)}
                </div>
            `).join('');
        }

        if (result.status === 'success') {
            if (isAutonomous) {
                badge.className = 'badge completed';
                badge.textContent = 'Submitted Autonomously';
                showToast('Application auto-filled and submitted autonomously!', 'success');
            } else {
                badge.className = 'badge warning';
                badge.textContent = 'Paused for Review';
                showToast('Automation completed! Browser paused at submission step for your review.', 'success');
            }
        } else {
            badge.className = 'badge error';
            badge.textContent = 'Execution Failed';
            showToast('Automation warning: ' + result.message, 'error');
        }

        if (window.loadDashboard) window.loadDashboard();

    } catch (err) {
        logBox.innerHTML += `<div class="log-line failed">Error: ${escapeHtml(err.message)}</div>`;
        badge.className = 'badge error';
        badge.textContent = 'Failed';
        showToast('Automation error: ' + err.message, 'error');
    } finally {
        btnRun.disabled = false;
        btnRun.innerHTML = '<i class="fa-solid fa-play"></i> Auto-Fill Job';
    }
}

function escapeHtml(str) {
    return (str || '').replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
