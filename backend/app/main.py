import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from backend.app.database import engine, Base, SessionLocal
from backend.app.routes import applications, documents, profile, automation, settings, credentials, crawler
from backend.app.routes.profile import seed_default_profile

# Initialize SQLite Database Tables
Base.metadata.create_all(bind=engine)

# Seed default profile on startup
db = SessionLocal()
try:
    seed_default_profile(db)
finally:
    db.close()

app = FastAPI(
    title="AutoApply AI Backend",
    description="Privacy-First Local Job Application Automation & Tracking Engine",
    version="1.1.0"
)

# CORS middleware for local frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount REST API Routers
app.include_router(applications.router)
app.include_router(documents.router)
app.include_router(profile.router)
app.include_router(automation.router)
app.include_router(settings.router)
app.include_router(credentials.router)
app.include_router(crawler.router)

# Mount Static Frontend Directory
FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="static")
