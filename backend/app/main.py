import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from backend.app.database import engine, Base, SessionLocal
from backend.app.routes import applications, documents, profile, automation, settings, credentials, crawler
from backend.app.routes import analytics, tailoring, resume_tailor
from backend.app.routes.ws import router as ws_router
from backend.app.routes.profile import seed_default_profile

# Initialize SQLite Database Tables (creates missing tables)
Base.metadata.create_all(bind=engine)

# Run column-level migrations for existing tables (ALTER TABLE for new columns)
try:
    from migrate import run_migrations
    run_migrations()
except Exception as _me:
    print(f"[Migration] Warning: {_me}")

# Seed default profile on startup
db = SessionLocal()
try:
    seed_default_profile(db)
finally:
    db.close()

app = FastAPI(
    title="AutoApply AI Backend",
    description="Privacy-First Local Job Application Automation & Tracking Engine",
    version="2.0.0"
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
app.include_router(analytics.router)
app.include_router(tailoring.router)
app.include_router(resume_tailor.router)
app.include_router(ws_router)  # WebSocket live log streaming

# Mount Static Frontend Directory
FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="static")
