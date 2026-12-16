// Application Control Center Automation Controller
document.addEventListener('DOMContentLoaded', () => {
    initControlCenterEvents();
});

function initControlCenterEvents() {
    const form    = document.getElementById('form-trigger-automation');
    const btnStop = document.getElementById('btn-stop-automation');

    if (form)    form.addEventListener('submit', handleTriggerAutomation);
    if (btnStop) btnStop.addEventListener('click', handleStopAutomation);
}

// ── Helpers ───────────────────────────────────────────────────────────────
function setRunning(isRunning) {
    const btnRun  = document.getElementById('btn-run-automation');
    const btnStop = document.getElementById('btn-stop-automation');
    const urlInput = document.getElementById('input-job-url');

    if (isRunning) {
        btnRun.disabled  = true;
        urlInput.disabled = true;
        btnStop.classList.remove('hidden');
    } else {
        btnRun.disabled  = false;
        urlInput.disabled = false;
        btnStop.classList.add('hidden');
        btnStop.disabled = false;
        btnStop.innerHTML = '<i class="fa-solid fa-stop"></i> Stop';
        btnRun.innerHTML = '<i class="fa-solid fa-play"></i> Auto-Fill Job';
    }
}

// ── Stop Handler ──────────────────────────────────────────────────────────
async function handleStopAutomation() {
    const btnStop = document.getElementById('btn-stop-automation');
    const logBox  = document.getElementById('log-content-stream');
    const badge   = document.getElementById('auto-status-badge');

    btnStop.disabled = true;
    btnStop.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Stopping...';
    appendLogLine(logBox, '[User] Stop requested — sending cancel signal to agent...', 'text-warning');

    try {
        await apiFetch('/automation/cancel', { method: 'POST' });
        appendLogLine(logBox, '[Cancelled] Agent received stop signal. Browser tab closed.', 'failed');
        badge.className = 'badge error';
        badge.textContent = 'Stopped';
        showToast('Automation stopped. Browser tab was closed.', 'info');
    } catch (err) {
        appendLogLine(logBox, `[Error] Could not send stop signal: ${err.message}`, 'failed');
        showToast('Could not stop automation: ' + err.message, 'error');
    } finally {
        setRunning(false);
    }
}

// ── Run Handler ───────────────────────────────────────────────────────────
async function handleTriggerAutomation(e) {
    e.preventDefault();
    const urlInput    = document.getElementById('input-job-url');
    const portalSelect = document.getElementById('select-portal-type');
    const modeSelect  = document.getElementById('select-automation-mode');
    const btnRun      = document.getElementById('btn-run-automation');
    const logBox      = document.getElementById('log-content-stream');
    const badge       = document.getElementById('auto-status-badge');

    const url = urlInput.value.trim();
    if (!url) return;

    const isAutonomous = modeSelect ? modeSelect.value === 'autonomous' : false;

    setRunning(true);
    btnRun.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${isAutonomous ? 'Running Autonomous Auto-Apply...' : 'Running Auto-Fill...'}`;
    badge.className  = 'badge';
    badge.textContent = 'In Progress';

    logBox.innerHTML = `
        <div class="log-line text-muted">[0.0s] Initializing local Playwright browser...</div>
        <div class="log-line text-muted">[0.5s] Navigating to ${escapeHtml(url)}...</div>
        ${isAutonomous ? '<div class="log-line text-accent">[0.8s] Autonomous Submit Mode ACTIVE</div>' : ''}
        <div class="log-line text-muted" style="font-style:italic; margin-top:8px;">
            Tip: Click the red <strong>Stop</strong> button above if you entered the wrong URL.
        </div>
    `;

    try {
        const payload = {
            portal_url:  url,
            job_type:    portalSelect.value === 'auto' ? null : portalSelect.value,
            auto_submit: isAutonomous
        };

        const result = await apiFetch('/automation/run-agent', {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify(payload)
        });


        // Render returned logs
        if (result.logs && result.logs.length) {
            logBox.innerHTML = renderLogEntries(result.logs);
        }

        if (result.status === 'cancelled') {
            badge.className  = 'badge error';
            badge.textContent = 'Stopped by User';
            showToast('Automation was stopped.', 'info');
        } else if (result.status === 'success') {
            if (isAutonomous) {
                badge.className  = 'badge completed';
                badge.textContent = 'Submitted Autonomously';
                showToast('Application auto-filled and submitted autonomously!', 'success');
            } else {
                badge.className  = 'badge warning';
                badge.textContent = 'Paused — Review in Browser';
                showToast('Form filled! Browser tab left open for your review.', 'success');
            }
        } else {
            badge.className  = 'badge error';
            badge.textContent = 'Execution Failed';
            showToast('Automation warning: ' + result.message, 'error');
        }

        if (window.loadDashboard) window.loadDashboard();

    } catch (err) {
        appendLogLine(logBox, 'Error: ' + err.message, 'failed');
        badge.className  = 'badge error';
        badge.textContent = 'Failed';
        showToast('Automation error: ' + err.message, 'error');
    } finally {
        setRunning(false);
    }
}
