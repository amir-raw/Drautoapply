// Settings & AI Diagnostics Controller
document.addEventListener('DOMContentLoaded', () => {
    initSettingsEvents();
});

function initSettingsEvents() {
    const btnTest = document.getElementById('btn-test-ollama');
    if (btnTest) btnTest.addEventListener('click', checkOllamaHealth);

    const form = document.getElementById('form-settings');
    if (form) form.addEventListener('submit', handleSaveSettings);
}

async function checkOllamaHealth() {
    const pill = document.getElementById('ollama-status-pill');
    const outputBox = document.getElementById('llm-health-output');

    try {
        const health = await apiFetch('/settings/llm/health');
        if (pill) {
            const dot = pill.querySelector('.status-dot');
            const label = pill.querySelector('.status-label');
            if (health.online) {
                dot.className = 'status-dot online';
                label.textContent = `Local LLM: Online (${health.current_model})`;
            } else {
                dot.className = 'status-dot offline';
                label.textContent = `Local LLM: Offline (Heuristic Fallback Active)`;
            }
        }

        const urlInput = document.getElementById('input-ollama-url');
        const modelSelect = document.getElementById('select-llm-model');
        if (urlInput && health.url) urlInput.value = health.url;
        if (modelSelect && health.current_model) {
            if (!Array.from(modelSelect.options).some(o => o.value === health.current_model)) {
                const opt = document.createElement('option');
                opt.value = health.current_model;
                opt.textContent = health.current_model;
                modelSelect.appendChild(opt);
            }
            modelSelect.value = health.current_model;
        }

        if (outputBox) {
            outputBox.classList.remove('hidden');
            const modelsText = (health.available_models && health.available_models.length)
                ? health.available_models.map(escapeHtml).join(', ')
                : 'None detected';
            outputBox.innerHTML = `
                <div style="font-family: var(--font-mono); font-size:12px;">
                    <strong>Status:</strong> ${health.online ? '<span style="color:#34d399">ONLINE</span>' : '<span style="color:#f87171">OFFLINE / UNREACHABLE</span>'}<br>
                    <strong>Host URL:</strong> ${escapeHtml(health.url)}<br>
                    <strong>Active Model:</strong> ${escapeHtml(health.current_model)}<br>
                    <strong>Available Models:</strong> ${modelsText}
                </div>
            `;
        }
    } catch (err) {
        if (pill) {
            pill.querySelector('.status-dot').className = 'status-dot offline';
            pill.querySelector('.status-label').textContent = 'Local LLM: Server Offline';
        }
        if (outputBox) {
            outputBox.classList.remove('hidden');
            outputBox.innerHTML = `<div style="font-family: var(--font-mono); font-size:12px; color:#f87171;">Failed to reach backend health endpoint: ${escapeHtml(err.message)}</div>`;
        }
    }
}

async function handleSaveSettings(e) {
    e.preventDefault();
    const url = document.getElementById('input-ollama-url').value;
    const model = document.getElementById('select-llm-model').value;

    try {
        await apiFetch('/settings/llm/configure', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ollama_url: url, default_model: model })
        });
        showToast('LLM Settings updated successfully!', 'success');
        checkOllamaHealth();
    } catch (err) {
        showToast('Failed to update settings: ' + err.message, 'error');
    }
}

window.checkOllamaHealth = checkOllamaHealth;
