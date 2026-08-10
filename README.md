# AutoApply AI 🤖💼

> **Privacy-First, Fully Local Academic & Industry Job Application Engine & Tracking System**

AutoApply AI is a local browser-based web application for automating, tracking, and executing job applications for both academic positions (faculty, postdoc, research scholar) and industry roles (software, AI/ML, data science).

It features zero external cloud API dependencies (100% local AI via `ollama` / `llama.cpp`), strict JSON schema enforcement for 8B models, Playwright browser automation with automated sign-in, and toggleable **Human-in-the-Loop** or **⚡ Fully Autonomous Auto-Apply Mode**.

---

## 🌟 Key Features

- **🔒 100% Local & Privacy-First:** No paid/proprietary cloud APIs. Runs locally on `ollama` or `llama.cpp` using ~8B parameter models (`Llama 3 8B`, `Qwen 2.5 7B`, `Gemma 2 9B`).
- **🎯 Academic & Industry Engine:** Detects and auto-fills Academic portals (Interfolio, AcademicJobsOnline, University HR) and Industry ATS (Workday, Greenhouse, Lever, Indeed, SmartRecruiters).
- **📄 Document Intelligence:** Extracts text from uploaded CVs, Cover Letters, Research Statements, and Teaching Statements to generate custom question answers.
- **🕷️ Autonomous Job Crawler:** Search LinkedIn Jobs, Indeed, Workday for keywords & locations, automatically discovering and queuing jobs.
- **🔑 Saved Credentials & Auto-Login:** Secure local credential management for automated platform sign-in.
- **🛡️ Human-in-the-Loop Safeguard:** Toggle between reviewing applications before clicking submit OR running 100% autonomously.
- **📊 Centralized Tracking Dashboard:** Kanban board, filterable tables, search, and metrics summary (Total Applications, Pending Responses, Interview Rate).

---

## 🚀 Quickstart Guide (Running on Workstation 24/7)

### 1. Prerequisites
- Python 3.9+ installed
- Node.js / Playwright dependencies
- (Optional) [Ollama](https://ollama.com) installed and running locally with `llama3:8b` (`ollama pull llama3:8b`)

### 2. Installation
Clone your GitHub repository:
```bash
git clone <YOUR_GITHUB_REPO_URL>
cd autoapply-ai
```

Set up virtual environment & install dependencies:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
playwright install chromium
```

### 3. Start the Server
To launch AutoApply AI locally:
```bash
python run.py
```
Open **`http://localhost:8000`** in your browser.

---

## ⚙️ Running 24/7 on a Workstation / Server

To keep AutoApply AI running continuously in the background on your workstation:

### Option A: Using `nohup` (Linux / macOS)
```bash
nohup ./venv/bin/python run.py > app.log 2>&1 &
```

### Option B: Using `systemd` Service (Linux)
Create `/etc/systemd/system/autoapply.service`:
```ini
[Unit]
Description=AutoApply AI Background Service
After=network.target

[Service]
Type=simple
User=YOUR_USERNAME
WorkingDirectory=/path/to/autoapply-ai
ExecStart=/path/to/autoapply-ai/venv/bin/python run.py
Restart=always

[Install]
WantedBy=multi-user.target
```
Enable and start the service:
```bash
sudo systemctl enable autoapply
sudo systemctl start autoapply
```

---

## 📂 Project Architecture

```
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI main server
│   │   ├── config.py            # Local settings
│   │   ├── models.py            # SQLite ORM models
│   │   ├── schemas.py           # Pydantic schemas
│   │   ├── routes/              # REST API endpoints
│   │   └── services/
│   │       ├── llm_client.py    # Local Ollama client (JSON Schema Mode)
│   │       ├── doc_parser.py    # PDF & Word text extractor
│   │       ├── matcher.py       # Candidate profile context matcher
│   │       ├── crawler.py       # LinkedIn / Indeed / Workday search crawler
│   │       └── playwright_engine.py # Browser automation engine
│   └── tests/                   # Pytest suite
├── frontend/                    # Web UI (HTML/CSS/JS Engine)
├── SCHEMA.sql                   # Raw SQLite schema
├── PLAN.md                      # Subtask plan
├── ARCHITECTURE.md              # Technical architecture details
└── run.py                       # Server launcher
```

---

## 🧪 Testing

Run the pytest test suite:
```bash
./venv/bin/python -m pytest backend/tests/
```

---

## 📄 License
MIT License - Free and Open Source for personal use.
