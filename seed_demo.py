"""
Seed Demo Application & Profile
================================
Sets up fake profile information, a sample CV document, and a demo application entry
pointing to http://localhost:8000/demo-form.html for testing auto-fill and agent runs.
"""

from pathlib import Path
from backend.app.database import SessionLocal, engine, Base
from backend.app.models import Application, Document, FieldMapping
from backend.app.routes.profile import seed_default_profile

def setup_demo():
    print("Setting up demo test data with fake information...")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # 1. Seed Profile
        seed_default_profile(db)
        print("  [OK] Fake profile seeded (Dr. Alex Morgan)")

        # 2. Seed Fake CV Document
        upload_dir = Path("uploads")
        upload_dir.mkdir(parents=True, exist_ok=True)
        cv_path = upload_dir / "demo_cv.txt"
        cv_text = """
Dr. Alex Morgan, Ph.D.
Cambridge, MA | alex.morgan@university.edu | +1 (555) 234-5678
LinkedIn: https://linkedin.com/in/alexmorgan-phd | GitHub: https://github.com/alexmorgan-research

SUMMARY:
Accomplished Postdoctoral Research Fellow with 5+ years of experience in Machine Learning, Deep Learning, and Autonomous Multi-Agent Systems. Proven track record of publications and software tools.

EDUCATION:
- Ph.D. in Computer Science & AI, Massachusetts Institute of Technology (MIT)
- B.S. in Computer Science, Stanford University

EXPERIENCE:
Postdoctoral Fellow — MIT CSAIL (2023 - Present)
- Developing autonomous LLM agents and multi-agent reasoning loops.
- Published 4 tier-1 conference papers in NeurIPS and ICML.

SKILLS:
Python, PyTorch, TensorFlow, Playwright, FastAPI, SQL, LLMs, NLP, Computer Vision.
"""
        cv_path.write_text(cv_text, encoding="utf-8")

        existing_doc = db.query(Document).filter(Document.type == "cv").first()
        if not existing_doc:
            doc = Document(
                type="cv",
                version_name="Primary Demo CV",
                file_path=str(cv_path.resolve()),
                extracted_text=cv_text
            )
            db.add(doc)
            db.commit()
            print("  [OK] Fake CV document created")
        else:
            existing_doc.extracted_text = cv_text
            existing_doc.file_path = str(cv_path.resolve())
            db.commit()
            print("  [OK] Fake CV document updated")

        # 3. Create Demo Application Record
        demo_url = "http://localhost:8000/demo-form.html"
        existing_app = db.query(Application).filter(Application.portal_url == demo_url).first()
        if not existing_app:
            app = Application(
                job_title="Senior AI Engineer (Demo)",
                institution_or_company="Acme Tech Solutions",
                job_type="industry",
                portal_url=demo_url,
                status="saved",
                notes="Demo job application form for local end-to-end testing.",
                fit_score=95,
                source_platform="demo"
            )
            db.add(app)
            db.commit()
            db.refresh(app)
            print(f"  [OK] Demo application created (ID: {app.id})")
            app_id = app.id
        else:
            print(f"  [OK] Demo application already exists (ID: {existing_app.id})")
            app_id = existing_app.id

        print("\nSetup complete! You can run a demo test with:")
        print(f"  Target URL: {demo_url}")
        print(f"  Application ID: {app_id}")

    finally:
        db.close()

if __name__ == "__main__":
    setup_demo()
