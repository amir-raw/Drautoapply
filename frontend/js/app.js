// AutoApply AI Core Router & Utilities
const API_BASE = '/api';

// Toast Notification Manager
function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;

    let iconClass = 'fa-info-circle';
    if (type === 'success') iconClass = 'fa-circle-check';
    if (type === 'error') iconClass = 'fa-circle-exclamation';

    toast.innerHTML = `<i class="fa-solid ${iconClass}"></i> <span>${message}</span>`;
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
            throw new Error(errData.detail || `API Error: ${res.status}`);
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
