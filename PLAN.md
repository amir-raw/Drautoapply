# AutoApply AI - Project Implementation Plan & Subtask Roadmap

## Executive Overview
**AutoApply AI** is a fully local, privacy-first web application for automating and tracking academic and industry job applications. All AI processing runs locally using `ollama` or `llama.cpp` (e.g., Llama 3 8B, Qwen2.5 7B, Gemma 2 8B) with strict JSON schema enforcement to ensure deterministic output.

---

## 🎯 Architecture & Component Breakdown

```
+-----------------------------------------------------------------------+
|                           USER BROWSER UI                             |
|  [Applications Dashboard] [Document Library] [Application Control]    |
+-----------------------------------------------------------------------+
                                   | REST API (HTTP)
                                   v
+-----------------------------------------------------------------------+
|                          FASTAPI BACKEND                              |
|  - Applications API      - Documents API      - Profile API           |
|  - Automation Controller - LLM Intelligence   - SQLite Manager        |
+-----------------------------------------------------------------------+
         |                       |                       |
         v                       v                       v
+-----------------+    +-------------------+    +--------------------+
|  SQLite (jobs)  |    | Playwright Engine |    | Local Ollama API   |
|  (jobs.db)      |    | (Headed Browser)  |    | (localhost:11434)  |
+-----------------+    +-------------------+    +--------------------+
```

---

## 📍 Multi-Agent Task Breakdown

### Agent 1: System Architect & Schema Design
- **Deliverables:** `SCHEMA.sql`, `ARCHITECTURE.md`, SQLite ORM integration, API routes.
- **Tech Stack:** FastAPI, SQLite (SQLAlchemy), Pydantic.
- **Database Schema:**
  - `applications`: Stores application details, job type (academic vs industry), status, portal URL, applied date.
  - `documents`: Uploaded files (CV, Research Statement, Teaching Statement, Cover Letter, Portfolio) and extracted text.
  - `field_mappings`: User profile, education history, work history, references, EEO selections.
  - `automation_logs`: Step-by-step audit logs of form detection, AI mappings, and auto-fills.

### Agent 2: Local AI Engine & Document Intelligence
- **Deliverables:** `backend/app/services/llm_client.py`, `doc_parser.py`, `matcher.py`.
- **Key Features:**
  - REST interface to `http://localhost:11434/api/generate` and `http://localhost:8080/completion`.
  - **Strict JSON Schema Enforcement:** Guarantees machine-readable output from 8B local LLMs.
  - Document parsing for PDF (`pypdf`/`pdfplumber`) and DOCX (`python-docx`).
  - Form context matching: Mapping application fields to profile & document text.
  - Fallback mechanism: Local heuristic/regex matching when local LLM is offline or un-downloaded.

### Agent 3: Browser Automation Engine (Playwright)
- **Deliverables:** `backend/app/services/playwright_engine.py`.
- **Key Features:**
  - Detection and auto-filling for Academic portals (Interfolio, AcademicJobsOnline, University HR).
  - Detection and auto-filling for Industry ATS (Greenhouse, Workday, Lever, SmartRecruiters, Indeed, HigherEd).
  - **Human-in-the-Loop Safeguard:** Runs in visible (headed) mode and explicitly **pauses at final submission** for user review and confirmation.

### Agent 4: Dashboard & UI Engineer
- **Deliverables:** Modern, dynamic web UI (`frontend/`).
- **Features:**
  - **Applications Dashboard:** Kanban view, filterable application tables, metrics summary (Total, Pending, Interview Rate).
  - **Document Library & Profile:** Upload & text extraction preview for CV/statements, demographic and EEO profile editor.
  - **Application Control Center:** URL submit -> classification -> AI analysis -> Playwright trigger -> review & confirmation.
  - **Settings & AI Diagnostics:** Ollama connection monitor, model selection, schema validation test tool.

---

## 🔒 Privacy & Safety Matrix
| Safeguard | Implementation |
|---|---|
| Zero External Cloud APIs | 100% local processing via `localhost:11434` & SQLite |
| Document Privacy | Local file storage in `uploads/` directory |
| Final Submission Control | Playwright script pauses before clicking `Submit` |
| Deterministic AI Output | Strict JSON Schemas enforced at Ollama API level |
