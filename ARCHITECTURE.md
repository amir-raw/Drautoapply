# AutoApply AI - System Architecture Document

## 1. High-Level Architecture

AutoApply AI is structured into a decoupled local architecture:

```
                                 +------------------------+
                                 |   Web UI (Frontend)    |
                                 | (HTML/CSS/JS Engine)   |
                                 +-----------+------------+
                                             | HTTP REST API
                                             v
                                 +------------------------+
                                 | FastAPI Backend Server |
                                 +-----+-----+------+-----+
                                       |     |      |
                    +------------------+     |      +-------------------+
                    |                        v                          |
        +-----------+-----------+  +-------------------+    +-----------+-----------+
        | SQLite DB (jobs.db)   |  | Playwright Engine |    | Local LLM (Ollama)    |
        | - Applications        |  | - Portal Detection|    | - JSON Schema Mode    |
        | - Profile & Documents |  | - Form Auto-Fill  |    | - Context Matcher     |
        | - Field Mappings      |  | - Safety Pause    |    | - Text Generator      |
        +-----------------------+  +-------------------+    +-----------------------+
```

---

## 2. Component Design & Responsibilities

### 2.1 Backend Core (FastAPI)
- **Application Services (`backend/app/routes/`):** Exposes clean REST API endpoints for application CRUD, profile management, document parsing, and browser automation lifecycle.
- **ORM & Data Layer (`backend/app/database.py` & `models.py`):** Uses SQLite (`jobs.db`) with SQLAlchemy ORM.
- **Config & Environment (`backend/app/config.py`):** Configures database paths, upload directories, Ollama host URL, default models (`llama3:8b`, `qwen2.5:7b`, `gemma2:9b`), and safety settings.

### 2.2 Local AI Engine & Document Intelligence (`backend/app/services/`)
- **LLM Client (`llm_client.py`):** Connects to `http://localhost:11434/api/generate` or `http://localhost:8080/completion`. Enforces JSON Schema using Ollama's `format` parameter. Includes heuristic fallback for offline LLM mode.
- **Document Parser (`doc_parser.py`):** Extracts full text and section blocks from user PDFs (CVs, cover letters, research/teaching statements) and Word documents (`.docx`).
- **Matcher (`matcher.py`):** Constructs prompt payloads combining job post requirements, user profile field mappings, and extracted document text to return structured fill values for each target form input.

### 2.3 Browser Automation Engine (`backend/app/services/playwright_engine.py`)
- **Portal Recognition:** Classifies portals into **Academic** (Interfolio, AcademicJobsOnline, University HR) or **Industry** (Workday, Greenhouse, Lever, SmartRecruiters, Indeed, HigherEd).
- **Form Inspection:** Scans live DOM inputs, textareas, dropdowns, and file upload inputs.
- **Automated Filling:** Fills basic contact fields, populates dropdowns, and injects generated/matched response text for open-ended questions.
- **Safety Pause:** Pauses automation at the final review step, requiring user manual confirmation on the browser window before submission.

### 2.4 Data Models & SQLite Schema
- **`applications`**: Job title, organization, job type, status, portal URL, applied date, notes.
- **`documents`**: Document type, file path, version name, extracted text.
- **`field_mappings`**: Contact information, education, work history, references, EEO self-identification details.
- **`automation_logs`**: Step logs for debugging and audit compliance.

---

## 3. Security & Privacy Guarantees
1. **Zero External API Calls:** No data leaves the local machine.
2. **Local Storage Only:** SQLite database and document uploads stay strictly on localhost.
3. **User Control Safeguard:** Submission is never performed autonomously unless explicitly confirmed by the user.
