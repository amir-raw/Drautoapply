// User Profile & Field Mappings Controller
document.addEventListener('DOMContentLoaded', () => {
    initProfileEvents();
    loadProfile();
});

function initProfileEvents() {
    const form = document.getElementById('form-profile-fields');
    if (form) form.addEventListener('submit', handleSaveProfile);
}

async function loadProfile() {
    try {
        const dictionary = await apiFetch('/profile/dictionary');
        populateProfileFields(dictionary);
    } catch (err) {
        showToast('Failed to load user profile data: ' + err.message, 'error');
    }
}

function populateProfileFields(dict) {
    const inputs = document.querySelectorAll('.profile-field');
    inputs.forEach(input => {
        const key = input.getAttribute('data-key');
        if (key && dict[key] !== undefined) {
            input.value = dict[key];
        }
    });
}

async function handleSaveProfile(e) {
    e.preventDefault();
    const inputs = document.querySelectorAll('.profile-field');
    const mappings = [];

    inputs.forEach(input => {
        const key = input.getAttribute('data-key');
        const val = input.value.trim();
        let cat = 'personal';

        if (['highest_degree', 'university', 'major', 'years_experience'].includes(key)) cat = 'education';
        if (['eeo_gender', 'eeo_ethnicity', 'eeo_veteran', 'eeo_disability'].includes(key)) cat = 'eeo';

        if (key) {
            mappings.push({
                field_category: cat,
                field_key: key,
                field_value: val
            });
        }
    });

    try {
        await apiFetch('/profile/batch', {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ mappings })
        });
        showToast('Profile data saved successfully!', 'success');
    } catch (err) {
        showToast('Failed to save profile: ' + err.message, 'error');
    }
}

window.loadProfile = loadProfile;
