// AutoApply AI Core Router & Utilities
const API_BASE = '/api';

// Shared HTML & URL sanitization helpers
function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function safeUrl(url) {
    if (!url || typeof url !== 'string') return '#';
    const trimmed = url.trim();
    if (/^https?:\/\//i.test(trimmed) || trimmed.startsWith('/')) {
        return escapeHtml(trimmed);
    }
    return '#';
}

function appendLogLine(logBox, text, cls = '') {
    if (!logBox) return;
    const div = document.createElement('div');
    div.className = `log-line ${cls}`;
    div.textContent = text;
    logBox.appendChild(div);
    logBox.scrollTop = logBox.scrollHeight;
}

function renderLogEntries(logs) {
    return (logs || []).map(l =>
        `<div class="log-line ${escapeHtml(l.status)}">[${escapeHtml(l.step)}] ${escapeHtml(l.message)}</div>`
    ).join('');
}

// Toast Notification Manager
function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;

    let iconClass = 'fa-info-circle';
    if (type === 'success') iconClass = 'fa-circle-check';
    if (type === 'error') iconClass = 'fa-circle-exclamation';

    const icon = document.createElement('i');
    icon.className = `fa-solid ${iconClass}`;
    const span = document.createElement('span');
    span.textContent = message;
    toast.appendChild(icon);
    toast.appendChild(document.createTextNode(' '));
    toast.appendChild(span);
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// Fetch Helper API Wrapper
async function apiFetch(endpoint, options = {}) {
    try {
        const res = await fetch(`${API_BASE}${endpoint}`, options);
        if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            let errorMsg = `API Error: ${res.status}`;
            if (errData.detail) {
                if (typeof errData.detail === 'string') {
                    errorMsg = errData.detail;
                } else if (Array.isArray(errData.detail)) {
                    errorMsg = errData.detail.map(d => (d.loc ? d.loc.join('.') + ': ' : '') + d.msg).join(' | ');
                } else if (typeof errData.detail === 'object') {
                    errorMsg = JSON.stringify(errData.detail);
                }
            }
            throw new Error(errorMsg);
        }
        return await res.json();
    } catch (err) {
        console.error(`API Fetch Error [${endpoint}]:`, err);
        throw err;
    }
}

// Navigation Tab Router
document.addEventListener('DOMContentLoaded', () => {
    const navTabs = document.querySelectorAll('.nav-tab');
    const tabContents = document.querySelectorAll('.tab-content');

    navTabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const targetTab = tab.getAttribute('data-tab');

            navTabs.forEach(t => t.classList.remove('active'));
            tabContents.forEach(c => c.classList.remove('active'));

            tab.classList.add('active');
            const targetElement = document.getElementById(targetTab);
            if (targetElement) {
                targetElement.classList.add('active');
            }

            // Trigger tab specific refresh handlers
            if (targetTab === 'tab-dashboard' && window.loadDashboard) window.loadDashboard();
            if (targetTab === 'tab-documents' && window.loadDocuments) window.loadDocuments();
            if (targetTab === 'tab-documents' && window.loadProfile) window.loadProfile();
            if (targetTab === 'tab-crawler' && window.loadCredentials) window.loadCredentials();
            if (targetTab === 'tab-settings' && window.checkOllamaHealth) window.checkOllamaHealth();
        });
    });

    // Check Ollama Health on initial load
    if (window.checkOllamaHealth) window.checkOllamaHealth();
});
