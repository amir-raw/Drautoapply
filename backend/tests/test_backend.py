import os
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.services.doc_parser import extract_text_from_file
from backend.app.services.llm_client import LLMClient
from backend.app.services.matcher import FormMatcher
from backend.app.database import SessionLocal
from backend.app.config import BASE_DIR

client = TestClient(app)


def test_health_check_endpoint():
    response = client.get("/api/settings/llm/health")
    assert response.status_code == 200
    data = response.json()
    assert "online" in data
    assert "url" in data


def test_applications_crud():
    payload = {
        "job_title": "Assistant Professor of Computer Science",
        "institution_or_company": "Stanford University",
        "job_type": "academic",
        "portal_url": "https://facultypositions.stanford.edu/apply",
        "status": "saved",
        "notes": "Tenure track position in AI/ML"
    }
    response = client.post("/api/applications/", json=payload)
    assert response.status_code == 200
    created = response.json()
    assert created["id"] > 0
    assert created["job_title"] == payload["job_title"]
    app_id = created["id"]

    metrics_res = client.get("/api/applications/metrics")
    assert metrics_res.status_code == 200
    m_data = metrics_res.json()
    assert m_data["total_applications"] >= 1

    update_res = client.put(f"/api/applications/{app_id}", json={"status": "applied"})
    assert update_res.status_code == 200
    assert update_res.json()["status"] == "applied"

    del_res = client.delete(f"/api/applications/{app_id}")
    assert del_res.status_code == 200


def test_credentials_crud():
    payload = {
        "platform_name": "linkedin",
        "username": "user@example.com",
        "password": "SecurePassword123"
    }
    res = client.post("/api/credentials/", json=payload)
    assert res.status_code == 200
    created = res.json()
    assert created["platform_name"] == "linkedin"
    cred_id = created["id"]

    list_res = client.get("/api/credentials/")
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1

    del_res = client.delete(f"/api/credentials/{cred_id}")
    assert del_res.status_code == 200


def test_profile_endpoints():
    res = client.get("/api/profile/")
    assert res.status_code == 200
    dict_res = client.get("/api/profile/dictionary")
    assert dict_res.status_code == 200
    data = dict_res.json()
    assert "first_name" in data


def test_enhanced_matcher_rules():
    db = SessionLocal()
    try:
        matcher = FormMatcher(db)
        fields = [
            {"id": "salary", "name": "salary", "label": "Expected Salary", "type": "text"},
            {"id": "start", "name": "start_date", "label": "Available Start Date", "type": "text"},
            {"id": "relocate", "name": "relocate", "label": "Willing to relocate?", "type": "text"}
        ]
        matched = matcher.match_fields(fields)
        assert len(matched) == 3
        # Match types should resolve
        for m in matched:
            assert m["source"] in ["profile", "unmapped", "heuristic"]
    finally:
        db.close()


def test_doc_parser_fallback():
    sample_path = BASE_DIR / "backend" / "tests" / "sample.txt"
    sample_path.write_text("Curriculum Vitae\nDr. Alex Morgan\nEducation: Ph.D. in CS")
    text = extract_text_from_file(str(sample_path))
    assert "Curriculum Vitae" in text
    assert "Alex Morgan" in text
    sample_path.unlink()


def test_llm_json_client():
    llm = LLMClient()
    raw_markdown = "```json\n{\"status\": \"ok\", \"count\": 5}\n```"
    parsed = llm._clean_and_parse_json(raw_markdown)
    assert parsed == {"status": "ok", "count": 5}
