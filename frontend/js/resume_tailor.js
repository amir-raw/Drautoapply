// Resume Tailor Specialist Controller
document.addEventListener('DOMContentLoaded', () => {
    initResumeTailorEvents();
});

function initResumeTailorEvents() {
    const form = document.getElementById('form-trigger-tailor');
    const btnStop = document.getElementById('btn-stop-tailor');

    if (form) form.addEventListener('submit', handleTriggerTailor);
    if (btnStop) btnStop.addEventListener('click', handleStopTailor);
}

function setTailorRunning(isRunning) {
    const btnRun = document.getElementById('btn-run-tailor');
    const btnStop = document.getElementById('btn-stop-tailor');
    const urlInput = document.getElementById('input-tailor-url');

    if (isRunning) {
        btnRun.disabled = true;
        urlInput.disabled = true;
        btnStop.classList.remove('hidden');
    } else {
        btnRun.disabled = false;
        urlInput.disabled = false;
        btnStop.classList.add('hidden');
        btnStop.disabled = false;
        btnStop.innerHTML = '<i class="fa-solid fa-stop"></i> Stop';
        btnRun.innerHTML = '<i class="fa-solid fa-wand-magic-sparkles"></i> Tailor & Apply';
    }
}

async function handleStopTailor() {
    const btnStop = document.getElementById('btn-stop-tailor');
    const logBox = document.getElementById('log-content-tailor');
    const badge = document.getElementById('tailor-status-badge');

    btnStop.disabled = true;
    btnStop.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Stopping...';
    appendLogLine(logBox, '[User] Stop requested — sending cancel signal to agent...', 'text-warning');

    try {
        await apiFetch('/automation/cancel', { method: 'POST' });
        appendLogLine(logBox, '[Cancelled] Agent stopped.', 'failed');
        badge.className = 'badge error';
        badge.textContent = 'Stopped';
        showToast('Tailor Agent stopped.', 'info');
    } catch (err) {
        appendLogLine(logBox, `[Error] Could not send stop signal: ${err.message}`, 'failed');
        showToast('Could not stop Tailor Agent: ' + err.message, 'error');
    } finally {
        setTailorRunning(false);
    }
}

async function handleTriggerTailor(e) {
    e.preventDefault();
    const urlInput = document.getElementById('input-tailor-url');
    const modeSelect = document.getElementById('select-tailor-mode');
    const submitSelect = document.getElementById('select-tailor-submit');
    const btnRun = document.getElementById('btn-run-tailor');
    const logBox = document.getElementById('log-content-tailor');
    const badge = document.getElementById('tailor-status-badge');

    const grid = document.getElementById('tailor-results-grid');
    const jobTitleEl = document.getElementById('tailor-job-title');
    const companyEl = document.getElementById('tailor-company');
    const skillsChipsEl = document.getElementById('tailor-skills-chips');
    const keywordsChipsEl = document.getElementById('tailor-keywords-chips');
    const changesListEl = document.getElementById('tailor-changes-list');
    const cvPreviewEl = document.getElementById('tailor-cv-preview');

    const url = urlInput.value.trim();
    if (!url) return;

    const isPreview = modeSelect.value === 'preview';
    const isAutonomous = submitSelect.value === 'autonomous';

    setTailorRunning(true);
    btnRun.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${isPreview ? 'Analysing & Tailoring...' : 'Tailoring & Applying...'}`;
    badge.className = 'badge';
    badge.textContent = 'In Progress';

    grid.classList.remove('hidden');
    grid.style.display = 'grid';
    jobTitleEl.textContent = 'Analysing...';
    companyEl.textContent = '';
    skillsChipsEl.innerHTML = '';
    keywordsChipsEl.innerHTML = '';
    changesListEl.innerHTML = '';
    cvPreviewEl.textContent = '';
    logBox.innerHTML = `
        <div class="log-line text-muted">[0.0s] Initializing Resume Tailor Specialist Agent...</div>
        <div class="log-line text-muted">[0.3s] Scraping target job URL: ${escapeHtml(url)}...</div>
    `;

    try {
        const endpoint = isPreview ? '/resume-tailor/analyse' : '/resume-tailor/tailor-and-apply';
        const payload = {
            job_url: url,
            auto_submit: isAutonomous
        };

        const result = await apiFetch(endpoint, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        // 1. Render job analysis panel
        if (result.job_analysis) {
            const ja = result.job_analysis;
            jobTitleEl.textContent = ja.job_title || 'Target Position';
            companyEl.textContent = ja.company ? `${ja.company} • ${ja.location || 'Remote/US'}` : (ja.location || 'Company');

            skillsChipsEl.innerHTML = (ja.required_skills || []).map(s =>
                `<span class="badge" style="background: rgba(176,140,80,0.2); color: var(--text-primary); border: 1px solid rgba(176,140,80,0.4); font-size:11px;">${escapeHtml(s)}</span>`
            ).join('') || '<span class="text-muted" style="font-size:12px;">None detected</span>';

            keywordsChipsEl.innerHTML = (ja.keywords || []).map(k =>
                `<span class="badge" style="background: rgba(80,140,176,0.2); color: var(--text-primary); border: 1px solid rgba(80,140,176,0.4); font-size:11px;">${escapeHtml(k)}</span>`
            ).join('') || '<span class="text-muted" style="font-size:12px;">None detected</span>';
        }

        // 2. Render CV edits panel
        if (result.changes && result.changes.length) {
            changesListEl.innerHTML = `<strong style="display:block; margin-bottom:4px; color:var(--text-accent);">AI Enhancements (${result.changes.length}):</strong>` +
                result.changes.map(c => `<div style="margin-bottom:3px;">• ${escapeHtml(c)}</div>`).join('');
        } else {
            changesListEl.innerHTML = '<span class="text-muted">Original CV used (no changes needed).</span>';
        }

        if (result.tailored_cv_full || result.tailored_cv_excerpt) {
            cvPreviewEl.textContent = result.tailored_cv_full || result.tailored_cv_excerpt;
        }

        // 3. Render Logs
        if (result.logs && result.logs.length) {
            logBox.innerHTML = renderLogEntries(result.logs);
        }

        const applyStatus = result.apply_result && result.apply_result.status;
        if (isPreview) {
            badge.className = 'badge completed';
            badge.textContent = 'Preview Ready';
            showToast('Resume tailoring analysis complete! Review CV changes below.', 'success');
        } else if (result.status === 'success' && (!applyStatus || applyStatus === 'success')) {
            badge.className = isAutonomous ? 'badge completed' : 'badge warning';
            badge.textContent = isAutonomous ? 'Submitted' : 'Paused for Review';
            showToast('Tailored CV generated & application filled in browser!', 'success');
        } else if (applyStatus === 'cancelled' || result.status === 'cancelled') {
            badge.className = 'badge error';
            badge.textContent = 'Stopped by User';
            showToast('Tailor Agent was stopped.', 'info');
        } else {
            badge.className = 'badge error';
            badge.textContent = 'Warning';
            showToast('Tailor Agent completed with warning.', 'info');
        }

        if (window.loadDashboard) window.loadDashboard();

    } catch (err) {
        appendLogLine(logBox, 'Error: ' + err.message, 'failed');
        badge.className = 'badge error';
        badge.textContent = 'Failed';
        showToast('Tailor Agent error: ' + err.message, 'error');
    } finally {
        setTailorRunning(false);
    }
}
