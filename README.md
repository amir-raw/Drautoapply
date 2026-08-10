# 🤖💼 AutoApply AI (Drautoapply)

> **Fully Local, Privacy-First Academic & Industry Job Application Automation & Tracking Engine**

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.128-009688.svg)](https://fastapi.tiangolo.com/)
[![Playwright](https://img.shields.io/badge/Playwright-Automated-green.svg)](https://playwright.dev/)
[![Privacy First](https://img.shields.io/badge/Privacy-100%25%20Local-purple.svg)](#-privacy--security-guarantees)

---

## 📌 Table of Contents
1. [Overview](#-overview)
2. [Key Features](#-key-features)
3. [System Architecture](#-system-architecture)
4. [Quickstart Setup Guide](#-quickstart-setup-guide)
5. [Running 24/7 on Workstation](#-running-247-on-workstation)
6. [Privacy & Security Guarantees](#-privacy--security-guarantees)
7. [Testing](#-testing)
8. [Project Structure](#-project-structure)

---

## 🎯 Overview

**AutoApply AI** is an intelligent, local web application that automates job searching, form auto-filling, document parsing, and application tracking for both **Academic positions** (Faculty, Postdoc, Research Scholar) and **Industry roles** (Software, AI/ML, Data Science).

It runs **100% locally** using `ollama` or `llama.cpp` with strict JSON schema enforcement to ensure deterministic output without cloud API costs or data privacy leaks.

---

## ✨ Key Features

- 🔒 **100% Privacy-First:** Zero external cloud APIs. All AI runs locally (`Llama 3 8B`, `Qwen 2.5 7B`, `Gemma 2 9B`).
- 🎓 **Academic & Industry Support:** Detects and fills forms on Interfolio, AcademicJobsOnline, University HR, Workday, Greenhouse, Lever, Indeed, and SmartRecruiters.
- 📄 **Document Intelligence:** Extracts text from uploaded CVs, Cover Letters, Research Statements, and Teaching Statements.
- 🕷️ **Autonomous Job Crawler:** Crawls LinkedIn Jobs, Indeed, Workday for search keywords & locations.
- 🔑 **Account Auto-Login:** Secure local credential manager for automated sign-in on target portals.
- 🛡️ **Human-in-the-Loop or Autonomous Mode:** Toggle between reviewing applications before clicking submit OR running 100% autonomously.
- 📊 **Centralized Dashboard:** Kanban board, search, filters, and metrics summary (Total Applications, Pending, Interview Rate).

---

## 🏗️ System Architecture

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
        | - Field Mappings      |  | - Auto Login      |    | - Text Generator      |
        +-----------------------+  +-------------------+    +-----------------------+
```

---

## 🚀 Quickstart Setup Guide

### Step 1: Clone the Repository
```bash
git clone https://github.com/amir-raw/Drautoapply.git
cd Drautoapply
```

### Step 2: Create Virtual Environment & Install Dependencies
```bash
# Create Python 3 virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate  # On Windows use: venv\Scripts\activate

# Install dependencies from requirements.txt
pip install -r requirements.txt

# Install Playwright Chromium browser
playwright install chromium
```

### Step 3: Launch the Application
```bash
python run.py
```
Open **`http://localhost:8000`** in your web browser.

---

## 🔄 Running 24/7 on Workstation

To run AutoApply AI continuously in the background on your workstation server:

### Option A: Using `nohup` (Linux / macOS)
```bash
nohup ./venv/bin/python run.py > app.log 2>&1 &
```
To check status or stop:
```bash
# View live server output
tail -f app.log

# Stop background process
pkill -f "python run.py"
```

### Option B: Using `systemd` Service (Linux Workstation)
Create `/etc/systemd/system/autoapply.service`:
```ini
[Unit]
Description=AutoApply AI 24/7 Background Service
After=network.target

[Service]
Type=simple
User=YOUR_USERNAME
WorkingDirectory=/path/to/Drautoapply
ExecStart=/path/to/Drautoapply/venv/bin/python run.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Enable and start the background service:
```bash
sudo systemctl enable autoapply
sudo systemctl start autoapply
sudo systemctl status autoapply
```

---

## 🛡️ Privacy & Security Guarantees

| Safeguard | Description |
|---|---|
| **Zero External Cloud APIs** | 100% local processing via `http://localhost:11434` (Ollama) & SQLite |
| **Local File Storage** | CVs and statements stay strictly inside your local `uploads/` folder |
| **Encrypted Credentials** | Credentials stored locally on machine in `jobs.db` |
| **Execution Safeguard** | Switch between review-pause mode and autonomous mode anytime |

---

## 🧪 Testing

To run the backend pytest suite:
```bash
./venv/bin/python -m pytest backend/tests/
```

---

## 📂 Project Structure

```
Drautoapply/
├── backend/
│   ├── app/
│   │   ├── main.py                   # FastAPI main app entry point
│   │   ├── config.py                 # App configuration & paths
│   │   ├── database.py               # SQLite database session builder
│   │   ├── models.py                 # SQLAlchemy models
│   │   ├── schemas.py                # Pydantic validation schemas
│   │   ├── routes/                   # REST API route handlers
│   │   │   ├── applications.py       # Application CRUD & metrics
│   │   │   ├── documents.py          # Document upload & text extraction
│   │   │   ├── profile.py            # Candidate profile manager
│   │   │   ├── automation.py         # Playwright automation trigger
│   │   │   ├── crawler.py            # Job search crawler API
│   │   │   ├── credentials.py        # Platform account credentials API
│   │   │   └── settings.py           # Ollama health & model config
│   │   └── services/
│   │       ├── llm_client.py         # Local LLM client (JSON Schema mode)
│   │       ├── doc_parser.py         # PDF & Word text extractor
│   │       ├── matcher.py            # Profile context matching engine
│   │       ├── crawler.py            # LinkedIn/Indeed/Workday crawler
│   │       └── playwright_engine.py  # Playwright browser automation
│   ├── requirements.txt              # Dependencies file
│   └── tests/                        # Pytest suite
├── frontend/                         # Modern Web UI (HTML5/CSS/JS)
│   ├── index.html                    # Main HTML application page
│   ├── css/styles.css                # Dark glassmorphic design system
│   └── js/                           # Dynamic frontend controllers
├── requirements.txt                  # Root requirements file
├── SCHEMA.sql                        # Raw SQLite database schema
├── PLAN.md                           # Multi-agent subtask roadmap
├── ARCHITECTURE.md                   # System architecture documentation
└── run.py                            # Application launcher script
```

---

## 📜 License

MIT License - Free and open source for personal use.
