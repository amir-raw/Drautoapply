// Credentials Manager Controller
let platformCredentials = [];

document.addEventListener('DOMContentLoaded', () => {
    initCredentialEvents();
    loadCredentials();
});

function initCredentialEvents() {
    const form = document.getElementById('form-save-credential');
    if (form) form.addEventListener('submit', handleSaveCredential);
}

async function loadCredentials() {
    try {
        platformCredentials = await apiFetch('/credentials/');
        renderCredentials();
    } catch (err) {
        console.error('Failed to load credentials:', err);
    }
}

function renderCredentials() {
    const container = document.getElementById('credentials-list');
    if (!container) return;

    if (!platformCredentials.length) {
        container.innerHTML = '<div class="text-muted" style="text-align:center; padding:12px; font-size:12px;">No saved account credentials yet.</div>';
        return;
    }

    container.innerHTML = platformCredentials.map(c => `
        <div class="doc-item">
            <div class="doc-info">
                <i class="fa-solid fa-key" style="color:var(--primary);"></i>
                <div>
                    <div class="doc-title">${escapeHtml(c.platform_name.toUpperCase())}</div>
                    <div class="doc-meta">User: ${escapeHtml(c.username)}</div>
                </div>
            </div>
            <button class="btn btn-secondary" style="padding:4px 8px; font-size:12px; color:#ef4444;" onclick="deleteCredential(${c.id})">
                <i class="fa-solid fa-trash"></i>
            </button>
        </div>
    `).join('');
}

async function handleSaveCredential(e) {
    e.preventDefault();
    const platform = document.getElementById('cred-platform').value;
    const username = document.getElementById('cred-username').value.trim();
    const password = document.getElementById('cred-password').value;

    if (!username || !password) return;

    try {
        await apiFetch('/credentials/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ platform_name: platform, username, password })
        });
        showToast(`Saved account credentials for ${platform.toUpperCase()}!`, 'success');
        document.getElementById('form-save-credential').reset();
        loadCredentials();
    } catch (err) {
        showToast('Failed to save credentials: ' + err.message, 'error');
    }
}

async function deleteCredential(id) {
    if (!confirm('Are you sure you want to delete this platform credential?')) return;
    try {
        await apiFetch(`/credentials/${id}`, { method: 'DELETE' });
        showToast('Credential deleted', 'success');
        loadCredentials();
    } catch (err) {
        showToast('Error deleting credential: ' + err.message, 'error');
    }
}

function escapeHtml(str) {
    return (str || '').replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

window.loadCredentials = loadCredentials;
window.deleteCredential = deleteCredential;
