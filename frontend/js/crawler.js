// Autonomous Crawler Controller
document.addEventListener('DOMContentLoaded', () => {
    initCrawlerEvents();
});

function initCrawlerEvents() {
    const form = document.getElementById('form-run-crawler');
    if (form) form.addEventListener('submit', handleRunCrawler);
}

async function handleRunCrawler(e) {
    e.preventDefault();
    const query = document.getElementById('crawl-query').value.trim();
    const location = document.getElementById('crawl-location').value.trim();
    const platform = document.getElementById('crawl-platform').value;
    const maxResults = parseInt(document.getElementById('crawl-max').value) || 5;
    const autoApply = document.getElementById('crawl-auto-apply').checked;

    const btnRun = document.getElementById('btn-start-crawler');
    const badge = document.getElementById('crawler-status-badge');
    const stream = document.getElementById('crawler-log-stream');

    if (!query) return;

    btnRun.disabled = true;
    btnRun.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Running Autonomous Crawler...';
    badge.className = 'badge';
    badge.textContent = 'Crawling Jobs';

    stream.innerHTML = `<div class="log-line text-muted">[Crawler] Launching search for '${escapeHtml(query)}' across ${platform.toUpperCase()}...</div>`;

    try {
        const payload = {
            query: query,
            location: location,
            platform: platform,
            max_results: maxResults,
            auto_apply: autoApply
        };

        const result = await apiFetch('/crawler/run', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        // Display logs
        let htmlLogs = (result.logs || []).map(l => `
            <div class="log-line ${l.status}">
                [${l.step}] ${escapeHtml(l.message)}
            </div>
        `).join('');

        if (result.jobs && result.jobs.length) {
            htmlLogs += `<div class="log-line completed" style="margin-top:12px; font-weight:bold;">=== Discovered Job Postings (${result.jobs.length}) ===</div>`;
            htmlLogs += result.jobs.map(j => `
                <div class="log-line text-muted" style="padding-left:12px;">
                    📌 <strong>${escapeHtml(j.title)}</strong> @ ${escapeHtml(j.company)} [Status: ${j.apply_status || 'saved'}]<br>
                    <a href="${j.url}" target="_blank" style="color:var(--primary); font-size:11px;">${escapeHtml(j.url)}</a>
                </div>
            `).join('');
        }

        stream.innerHTML = htmlLogs;
        badge.className = 'badge completed';
        badge.textContent = 'Crawl Complete';

        showToast(`Discovered ${result.total_crawled} jobs! Dashboard updated.`, 'success');

        // Refresh dashboard if loaded
        if (window.loadDashboard) window.loadDashboard();

    } catch (err) {
        stream.innerHTML += `<div class="log-line failed">Error: ${escapeHtml(err.message)}</div>`;
        badge.className = 'badge error';
        badge.textContent = 'Crawl Error';
        showToast('Crawler failed: ' + err.message, 'error');
    } finally {
        btnRun.disabled = false;
        btnRun.innerHTML = '<i class="fa-solid fa-magnifying-glass"></i> Launch Autonomous Crawl & Apply';
    }
}

function escapeHtml(str) {
    return (str || '').replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
