import json
import httpx

BASE_URL = "http://127.0.0.1:8000/api"

def seed():
    print("🌱 Seeding sample application data...")

    sample_apps = [
        {
            "job_title": "Assistant Professor of Computer Science (Tenure Track)",
            "institution_or_company": "Massachusetts Institute of Technology (MIT)",
            "job_type": "academic",
            "portal_url": "https://facultysearches.mit.edu/eecs/apply",
            "status": "applied",
            "notes": "Focus areas: Machine Learning, Privacy-Preserving AI, Local Systems."
        },
        {
            "job_title": "Senior AI Systems Research Scientist",
            "institution_or_company": "DeepMind / Google",
            "job_type": "industry",
            "portal_url": "https://careers.google.com/jobs/results/12345",
            "status": "interviewing",
            "notes": "First round technical interview scheduled."
        },
        {
            "job_title": "Assistant Professor of Data Science",
            "institution_or_company": "Harvard University",
            "job_type": "academic",
            "portal_url": "https://academicpositions.harvard.edu/postings/9981",
            "status": "saved",
            "notes": "Application deadline end of month. Requires teaching & research statements."
        },
        {
            "job_title": "Lead Staff ML Engineer (LLM Infrastructure)",
            "institution_or_company": "Anthropic",
            "job_type": "industry",
            "portal_url": "https://job-boards.greenhouse.io/anthropic/jobs/401928",
            "status": "applied",
            "notes": "Submitted custom resume and cover letter."
        },
        {
            "job_title": "Postdoctoral Research Fellow in Privacy-Preserving Computing",
            "institution_or_company": "Oxford University",
            "job_type": "academic",
            "portal_url": "https://my.corehr.com/pls/uoxrecruit/apply",
            "status": "accepted",
            "notes": "Offer accepted for Fall term."
        }
    ]

    for app in sample_apps:
        res = httpx.post(f"{BASE_URL}/applications/", json=app)
        if res.status_code == 200:
            print(f"  + Added: {app['job_title']} @ {app['institution_or_company']}")

    print("✅ Seed complete!")

if __name__ == "__main__":
    seed()
