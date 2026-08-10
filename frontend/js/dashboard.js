// Applications Dashboard & Kanban Controller
let allApplications = [];
let currentView = 'kanban'; // 'kanban' | 'table'

document.addEventListener('DOMContentLoaded', () => {
    initDashboardEvents();
    loadDashboard();
});

function initDashboardEvents() {
    // Search input
    const searchInput = document.getElementById('search-app-input');
    if (searchInput) searchInput.addEventListener('input', renderDashboard);

    // Filters
    const filterType = document.getElementById('filter-job-type');
    const filterStatus = document.getElementById('filter-status');
    if (filterType) filterType.addEventListener('change', renderDashboard);
    if (filterStatus) filterStatus.addEventListener('change', renderDashboard);

    // View toggles
    const btnKanban = document.getElementById('view-kanban-btn');
    const btnTable = document.getElementById('view-table-btn');
    if (btnKanban && btnTable) {
        btnKanban.addEventListener('click', () => setView('kanban'));
        btnTable.addEventListener('click', () => setView('table'));
    }

    // Add Application Modal Trigger
    const btnAdd = document.getElementById('btn-add-app');
    if (btnAdd) btnAdd.addEventListener('click', () => openAppModal());

    // Modal Close
    const modalClose = document.getElementById('btn-close-app-modal');
    const modalCancel = document.getElementById('btn-cancel-app-modal');
    if (modalClose) modalClose.addEventListener('click', closeAppModal);
    if (modalCancel) modalCancel.addEventListener('click', closeAppModal);

    // Form Save
    const formApp = document.getElementById('form-app-modal');
    if (formApp) formApp.addEventListener('submit', handleSaveApplication);
}

function setView(view) {
    currentView = view;
    const kanbanEl = document.getElementById('view-kanban');
    const tableEl = document.getElementById('view-table');
    const btnKanban = document.getElementById('view-kanban-btn');
    const btnTable = document.getElementById('view-table-btn');

    if (view === 'kanban') {
        kanbanEl.classList.remove('hidden');
        tableEl.classList.add('hidden');
        btnKanban.classList.add('active');
        btnTable.classList.remove('active');
    } else {
        kanbanEl.classList.add('hidden');
        tableEl.classList.remove('hidden');
        btnKanban.classList.remove('active');
        btnTable.classList.add('active');
    }
}

async function loadDashboard() {
    try {
        allApplications = await apiFetch('/applications/');
        const metrics = await apiFetch('/applications/metrics');
        updateMetricsUI(metrics);
        renderDashboard();
    } catch (err) {
        showToast('Failed to load applications: ' + err.message, 'error');
    }
}

function updateMetricsUI(m) {
    document.getElementById('metric-total').textContent = m.total_applications || 0;
    document.getElementById('metric-academic').textContent = m.academic_applications || 0;
    document.getElementById('metric-industry').textContent = m.industry_applications || 0;
    document.getElementById('metric-rate').textContent = (m.interview_rate_percent || 0) + '%';
}

function renderDashboard() {
    const search = (document.getElementById('search-app-input')?.value || '').toLowerCase();
    const typeFilter = document.getElementById('filter-job-type')?.value || '';
    const statusFilter = document.getElementById('filter-status')?.value || '';

    const filtered = allApplications.filter(app => {
        const matchesSearch = app.job_title.toLowerCase().includes(search) || 
                              app.institution_or_company.toLowerCase().includes(search);
        const matchesType = !typeFilter || app.job_type === typeFilter;
        const matchesStatus = !statusFilter || app.status === statusFilter;
        return matchesSearch && matchesType && matchesStatus;
    });

    renderKanban(filtered);
    renderTable(filtered);
}

function renderKanban(apps) {
    const statuses = ['saved', 'applied', 'interviewing', 'accepted', 'rejected'];

    statuses.forEach(st => {
        const container = document.getElementById(`cards-${st}`);
        const countEl = document.getElementById(`count-${st}`);
        if (!container) return;

        const items = apps.filter(a => a.status === st);
        countEl.textContent = items.length;

        container.innerHTML = items.map(app => `
            <div class="job-card" onclick="openAppModal(${app.id})">
                <div class="job-card-title">${escapeHtml(app.job_title)}</div>
                <div class="job-card-company">
                    <i class="fa-solid fa-building"></i> ${escapeHtml(app.institution_or_company)}
                </div>
                <div class="job-card-meta">
                    <span class="badge-tag ${app.job_type}">${app.job_type}</span>
                </div>
                <div class="job-card-footer">
                    <span><i class="fa-regular fa-calendar"></i> ${app.applied_date ? new Date(app.applied_date).toLocaleDateString() : 'Saved'}</span>
                    ${app.portal_url ? `<a href="${app.portal_url}" target="_blank" onclick="event.stopPropagation()"><i class="fa-solid fa-arrow-up-right-from-square"></i> Portal</a>` : ''}
                </div>
            </div>
        `).join('') || '<div class="text-muted" style="font-size:12px; text-align:center; padding: 20px 0;">No applications</div>';
    });
}

function renderTable(apps) {
    const tbody = document.getElementById('applications-table-body');
    if (!tbody) return;

    tbody.innerHTML = apps.map(app => `
        <tr>
            <td><strong>${escapeHtml(app.job_title)}</strong></td>
            <td>${escapeHtml(app.institution_or_company)}</td>
            <td><span class="badge-tag ${app.job_type}">${app.job_type}</span></td>
            <td><span class="status-indicator ${app.status}"></span> ${app.status}</td>
            <td>${app.applied_date ? new Date(app.applied_date).toLocaleDateString() : '-'}</td>
            <td>
                <button class="btn btn-secondary" style="padding:4px 8px; font-size:12px;" onclick="openAppModal(${app.id})">Edit</button>
                <button class="btn btn-secondary" style="padding:4px 8px; font-size:12px; color:#ef4444;" onclick="deleteApp(${app.id})">Delete</button>
            </td>
        </tr>
    `).join('') || '<tr><td colspan="6" class="text-muted" style="text-align:center;">No matching applications found.</td></tr>';
}

function openAppModal(id = null) {
    const modal = document.getElementById('modal-app');
    const titleEl = document.getElementById('modal-app-title');
    const form = document.getElementById('form-app-modal');
    form.reset();

    if (id) {
        const app = allApplications.find(a => a.id === id);
        if (app) {
            titleEl.textContent = 'Edit Job Application';
            document.getElementById('modal-app-id').value = app.id;
            document.getElementById('modal-job-title').value = app.job_title;
            document.getElementById('modal-company').value = app.institution_or_company;
            document.getElementById('modal-job-type').value = app.job_type;
            document.getElementById('modal-status').value = app.status;
            document.getElementById('modal-portal-url').value = app.portal_url || '';
            document.getElementById('modal-notes').value = app.notes || '';
        }
    } else {
        titleEl.textContent = 'Add Job Application';
        document.getElementById('modal-app-id').value = '';
    }

    modal.classList.remove('hidden');
}

function closeAppModal() {
    document.getElementById('modal-app').classList.add('hidden');
}

async function handleSaveApplication(e) {
    e.preventDefault();
    const id = document.getElementById('modal-app-id').value;
    const payload = {
        job_title: document.getElementById('modal-job-title').value,
        institution_or_company: document.getElementById('modal-company').value,
        job_type: document.getElementById('modal-job-type').value,
        status: document.getElementById('modal-status').value,
        portal_url: document.getElementById('modal-portal-url').value,
        notes: document.getElementById('modal-notes').value
    };

    try {
        if (id) {
            await apiFetch(`/applications/${id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            showToast('Application updated successfully!', 'success');
        } else {
            await apiFetch('/applications/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            showToast('Application created successfully!', 'success');
        }

        closeAppModal();
        loadDashboard();
    } catch (err) {
        showToast('Error saving application: ' + err.message, 'error');
    }
}

async function deleteApp(id) {
    if (!confirm('Are you sure you want to delete this application?')) return;
    try {
        await apiFetch(`/applications/${id}`, { method: 'DELETE' });
        showToast('Application deleted', 'success');
        loadDashboard();
    } catch (err) {
        showToast('Delete error: ' + err.message, 'error');
    }
}

function escapeHtml(str) {
    return (str || '').replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

window.loadDashboard = loadDashboard;
