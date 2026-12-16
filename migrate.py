"""
Database Migration Script
=========================
Adds new columns to existing SQLite tables using ALTER TABLE.
Safe to run multiple times — skips columns that already exist.
"""

import sqlite3
from backend.app.config import DB_PATH

MIGRATIONS = {
    "applications": [
        ("fit_score",                    "INTEGER"),
        ("url_hash",                     "VARCHAR(32)"),
        ("source_platform",              "VARCHAR(50)"),
        ("job_description",              "TEXT"),
        ("tailored_cover_letter_path",   "TEXT"),
        ("tailored_summary",             "TEXT"),
        ("job_analysis_json",            "TEXT"),
    ],
    "automation_logs": [
        ("fill_attempt_count",   "INTEGER DEFAULT 1"),
        ("recovery_level_used",  "INTEGER"),
    ],
}

NEW_TABLES = [
    """
    CREATE TABLE IF NOT EXISTS unmapped_fields (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        label_text    VARCHAR(500) NOT NULL UNIQUE,
        form_url      TEXT,
        field_type    VARCHAR(50),
        suggested_key VARCHAR(100),
        approved      BOOLEAN DEFAULT 0,
        created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """
]


def run_migrations():
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()

    # 1. Add missing columns to existing tables
    for table, columns in MIGRATIONS.items():
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (table,),
        )
        if not cursor.fetchone():
            print(f"  [SKIP] Table '{table}' does not exist yet")
            continue

        cursor.execute(f"PRAGMA table_info({table})")
        existing = {row[1] for row in cursor.fetchall()}

        for col_name, col_type in columns:
            if col_name not in existing:
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_type}")
                print(f"  [OK] Added column '{col_name}' to table '{table}'")
            else:
                print(f"  [SKIP] Column '{col_name}' already exists in '{table}'")

    # Ensure index on applications.url_hash for existing databases
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='applications'"
    )
    if cursor.fetchone():
        cursor.execute("CREATE INDEX IF NOT EXISTS ix_applications_url_hash ON applications (url_hash)")

    # 2. Create new tables
    for ddl in NEW_TABLES:
        cursor.execute(ddl)
        print("  [OK] Ensured migrated table exists")

    conn.commit()
    conn.close()
    print("\nMigration complete.")


if __name__ == "__main__":
    print(f"Running migrations on: {DB_PATH}\n")
    run_migrations()
