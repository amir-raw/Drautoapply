# 🤖💼 AutoApply AI (DrAutoApply)

> **100% Local, Privacy-First Academic & Industry Job Application Automation & Tracking Engine**

AutoApply AI automates job discovery, resume tailoring, form auto-filling, and application tracking for **Academic** (Interfolio, HigherEdJobs, PeopleAdmin) and **Industry** (Workday, Greenhouse, Lever, iCIMS, LinkedIn, Indeed) positions—without sending any personal data to external cloud APIs.

---

## 📋 Prerequisites

1. **Python 3.10+**
2. **Local LLM (Optional, recommended):**
   * [Ollama](https://ollama.com/) running locally on `http://localhost:11434` (default model: `llama3:8b`, or `qwen2.5:7b` / `gemma2:9b`), **or**
   * `llama.cpp` server on `http://localhost:8080`.
   * *Note:* If no local LLM is running, the app automatically falls back to deterministic offline heuristics.

---

## 🚀 How to Run

### 1. Clone & Set Up Virtual Environment

**Windows (PowerShell):**
```powershell
git clone https://github.com/amir-raw/Drautoapply.git
cd Drautoapply
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
venv\Scripts\playwright.exe install chromium
```

**macOS / Linux:**
```bash
git clone https://github.com/amir-raw/Drautoapply.git
cd Drautoapply
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

### 2. Start Local LLM (Optional)

```bash
ollama pull llama3:8b
ollama serve
```

### 3. Launch the Application

**Windows:**
```powershell
venv\Scripts\python.exe run.py
```

**macOS / Linux:**
```bash
python run.py
```

Open **`http://127.0.0.1:8000`** in your browser.
On first startup, the app automatically initializes `jobs.db`, runs schema migrations (`migrate.py`), and seeds a default candidate profile.

---

## 🧭 Using the Web UI

1. **Documents & Profile:** Upload your CV, cover letter, and academic statements (`.pdf`, `.docx`, `.txt`), and fill in your personal, education, work authorization, and EEO profile fields.
2. **Control Center:** Paste any job application URL to launch the 5-phase autonomous agent (`Understand → Plan → Execute → Verify → Report`).
   * **Review Mode (default):** Pauses before clicking final Submit so you can inspect the filled form in the browser.
   * **Autonomous Mode:** Submits automatically when enabled.
3. **Resume Tailor:** Analyzes a target job posting, tailors your CV (`.txt` + `.pdf`), and optionally auto-fills the application.
4. **Job Crawler:** Searches LinkedIn, Indeed, or HigherEdJobs, scores job fit, and saves/queues matching roles.
5. **Dashboard:** Kanban board and table view of all saved, applied, interviewing, rejected, and accepted applications.
6. **Settings:** Check local Ollama / `llama.cpp` connectivity and switch the active local model.

---

## ⚙️ Environment Variables (Optional)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DATABASE_URL` | `sqlite:///jobs.db` | SQLAlchemy database URL |
| `OLLAMA_URL` | `http://localhost:11434` | Local Ollama server URL |
| `LLAMA_CPP_URL` | `http://localhost:8080` | Local `llama.cpp` server URL |
| `DEFAULT_MODEL` | `llama3:8b` | Default Ollama model |
| `HEADED_BROWSER` | `true` | Show Playwright Chromium window |
| `PAUSE_BEFORE_SUBMIT` | `true` | Pause for manual review before submitting |

---

## 🧪 Running Tests

**Windows:**
```powershell
venv\Scripts\pytest.exe backend/tests/test_backend.py -v
```

**macOS / Linux:**
```bash
pytest backend/tests/test_backend.py -v
```

---

## 🛡️ Privacy & Safety

* **Zero External Cloud APIs:** All LLM inference, document parsing, and storage stay on your machine.
* **Sensitive Local State Ignored:** `jobs.db`, `uploads/`, `.browser_state/`, and `.env` are excluded from Git via `.gitignore`.
* **Human-in-the-Loop Default:** Applications pause before submission unless autonomous submit is explicitly selected.

---

## 📂 Project Structure

```text
Drautoapply/
├── run.py                          # Uvicorn entrypoint (http://127.0.0.1:8000)
├── migrate.py                      # Idempotent SQLite column/table migrations
├── SCHEMA.sql                      # Reference SQLite schema
├── AGENTS.md                       # Project rules & coding guidelines
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app, migrations, static frontend mount
│   │   ├── config.py               # Paths, local LLM URLs, safety flags
│   │   ├── database.py             # SQLAlchemy engine (SQLite WAL + FK pragmas)
│   │   ├── models.py               # ORM models
│   │   ├── schemas.py              # Pydantic request/response schemas
│   │   ├── routes/                 # REST & WebSocket API endpoints
│   │   └── services/               # Crawler, matcher, LLM client, recovery & agent loop
│   │       └── portal_strategies/  # ATS adapters (Workday, Greenhouse, Lever, iCIMS, Interfolio, PeopleAdmin, HigherEdJobs)
│   └── tests/                      # Pytest suite
└── frontend/                       # Vanilla HTML/CSS/JS UI (no build step required)
```
