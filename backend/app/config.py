import os
from pathlib import Path

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
DB_PATH = BASE_DIR / "jobs.db"

# Ensure upload directory exists
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Database Configuration
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH}")

# Local LLM Configuration
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
LLAMA_CPP_URL = os.getenv("LLAMA_CPP_URL", "http://localhost:8080")
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "llama3:8b")

# Safety Configuration
HEADED_BROWSER = os.getenv("HEADED_BROWSER", "true").lower() == "true"
PAUSE_BEFORE_SUBMIT = os.getenv("PAUSE_BEFORE_SUBMIT", "true").lower() == "true"
