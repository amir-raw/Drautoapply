// Documents Library Controller
let uploadedDocuments = [];

document.addEventListener('DOMContentLoaded', () => {
    initDocumentEvents();
    loadDocuments();
});

function initDocumentEvents() {
    const dropzone = document.getElementById('doc-dropzone');
    const fileInput = document.getElementById('file-input-doc');
    const form = document.getElementById('form-upload-doc');

    if (dropzone && fileInput) {
        dropzone.addEventListener('click', () => fileInput.click());
        dropzone.addEventListener('dragover', (e) => {
            e.preventDefault();
            dropzone.style.borderColor = 'var(--accent-rust)';
        });
        dropzone.addEventListener('dragleave', () => {
            dropzone.style.borderColor = 'var(--border)';
        });
        dropzone.addEventListener('drop', (e) => {
            e.preventDefault();
            dropzone.style.borderColor = 'var(--border)';
            if (e.dataTransfer.files.length) {
                fileInput.files = e.dataTransfer.files;
                showToast(`Selected file: ${e.dataTransfer.files[0].name}`, 'info');
            }
        });
    }

    if (form) {
        form.addEventListener('submit', handleUploadDocument);
    }

    // ── Doc text preview modal — multiple close vectors ──────────────────────
    const modal    = document.getElementById('modal-doc-text');
    const btnClose = document.getElementById('btn-close-doc-modal');

    function closeDocModal() {
        if (modal) modal.classList.add('hidden');
    }

    // 1) × button
    if (btnClose) {
        btnClose.addEventListener('click', closeDocModal);
    }

    // 2) Click on the dark overlay backdrop (outside the modal content box)
    if (modal) {
        modal.addEventListener('click', (e) => {
            if (e.target === modal) closeDocModal();
        });
    }

    // 3) Escape key
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && modal && !modal.classList.contains('hidden')) {
            closeDocModal();
        }
    });
}

async function loadDocuments() {
    try {
        uploadedDocuments = await apiFetch('/documents/');
        renderDocuments();
    } catch (err) {
        showToast('Failed to load documents: ' + err.message, 'error');
    }
}

function renderDocuments() {
    const container = document.getElementById('doc-list');
    if (!container) return;

    if (!uploadedDocuments.length) {
        container.innerHTML = '<div class="text-muted" style="text-align:center; padding:16px;">No documents uploaded yet. Upload your CV and statements above.</div>';
        return;
    }

    container.innerHTML = uploadedDocuments.map(doc => `
        <div class="doc-item">
            <div class="doc-info">
                <i class="fa-solid fa-file-pdf"></i>
                <div>
                    <div class="doc-title">${formatDocType(doc.type)} (${escapeHtml(doc.version_name)})</div>
                    <div class="doc-meta">Updated: ${new Date(doc.updated_at).toLocaleDateString()} | ${escapeHtml((doc.file_path || '').split(/[/\\]/).pop())}</div>
                </div>
            </div>
            <div style="display:flex; gap:8px;">
                <button class="btn btn-secondary" style="padding:4px 10px; font-size:12px;" onclick="viewDocText(${doc.id})">
                    <i class="fa-solid fa-eye"></i> View Text
                </button>
                <button class="btn btn-secondary" style="padding:4px 10px; font-size:12px; color:var(--status-rejected);" onclick="deleteDoc(${doc.id})">
                    <i class="fa-solid fa-trash"></i>
                </button>
            </div>
        </div>
    `).join('');
}

function formatDocType(type) {
    const map = {
        'cv': 'Curriculum Vitae / Resume',
        'cover_letter': 'Cover Letter',
        'research_statement': 'Research Statement',
        'teaching_statement': 'Teaching Statement',
        'portfolio': 'Portfolio / References'
    };
    return map[type] || escapeHtml(String(type || '').toUpperCase());
}

async function handleUploadDocument(e) {
    e.preventDefault();
    const docType = document.getElementById('upload-doc-type').value;
    const version = document.getElementById('upload-doc-version').value;
    const fileInput = document.getElementById('file-input-doc');

    if (!fileInput.files.length) {
        showToast('Please select a file to upload.', 'error');
        return;
    }

    const formData = new FormData();
    formData.append('doc_type', docType);
    formData.append('version_name', version);
    formData.append('file', fileInput.files[0]);

    try {
        await apiFetch('/documents/upload', {
            method: 'POST',
            body: formData
        });

        showToast('Document uploaded & text extracted successfully!', 'success');
        document.getElementById('form-upload-doc').reset();
        loadDocuments();
    } catch (err) {
        showToast('Upload failed: ' + err.message, 'error');
    }
}

function viewDocText(id) {
    const doc = uploadedDocuments.find(d => d.id === id);
    if (!doc) return;

    document.getElementById('modal-doc-title').textContent = `${formatDocType(doc.type)} — Extracted Text`;
    document.getElementById('doc-text-content').textContent = doc.extracted_text || 'No text was extracted from this document.';
    document.getElementById('modal-doc-text').classList.remove('hidden');
}

async function deleteDoc(id) {
    if (!confirm('Are you sure you want to delete this document?')) return;
    try {
        await apiFetch(`/documents/${id}`, { method: 'DELETE' });
        showToast('Document deleted', 'success');
        loadDocuments();
    } catch (err) {
        showToast('Error deleting document: ' + err.message, 'error');
    }
}

window.loadDocuments = loadDocuments;
window.viewDocText = viewDocText;
window.deleteDoc = deleteDoc;
