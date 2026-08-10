-- AutoApply AI Database Schema (SQLite)
-- Created for local jobs.db management

-- 1. Applications Table
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_title TEXT NOT NULL,
    institution_or_company TEXT NOT NULL,
    job_type TEXT CHECK(job_type IN ('academic', 'industry')) NOT NULL DEFAULT 'industry',
    portal_url TEXT,
    status TEXT CHECK(status IN ('saved', 'applied', 'interviewing', 'rejected', 'accepted')) NOT NULL DEFAULT 'saved',
    applied_date DATETIME,
    notes TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 2. Documents Table
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT CHECK(type IN ('cv', 'cover_letter', 'research_statement', 'teaching_statement', 'portfolio')) NOT NULL,
    file_path TEXT NOT NULL,
    version_name TEXT NOT NULL,
    extracted_text TEXT,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 3. Field Mappings / User Profile Table
CREATE TABLE IF NOT EXISTS field_mappings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    field_category TEXT NOT NULL,
    field_key TEXT UNIQUE NOT NULL,
    field_value TEXT NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 4. Automation Logs Table
CREATE TABLE IF NOT EXISTS automation_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER,
    step_name TEXT NOT NULL,
    status TEXT CHECK(status IN ('pending', 'in_progress', 'completed', 'paused_for_review', 'failed')) NOT NULL,
    log_message TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(application_id) REFERENCES applications(id) ON DELETE CASCADE
);

-- 5. Platform Credentials Table (New)
CREATE TABLE IF NOT EXISTS platform_credentials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform_name TEXT NOT NULL, -- e.g. 'linkedin', 'workday', 'indeed', 'custom'
    username TEXT NOT NULL,
    password TEXT NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for optimal lookup
CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status);
CREATE INDEX IF NOT EXISTS idx_applications_job_type ON applications(job_type);
CREATE INDEX IF NOT EXISTS idx_documents_type ON documents(type);
CREATE INDEX IF NOT EXISTS idx_field_mappings_key ON field_mappings(field_key);
CREATE INDEX IF NOT EXISTS idx_credentials_platform ON platform_credentials(platform_name);
