import os
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.services.doc_parser import extract_text_from_file
from backend.app.services.llm_client import LLMClient
from backend.app.services.matcher import FormMatcher
from backend.app.services.playwright_engine import should_pause_for_review
from backend.app.database import SessionLocal
from backend.app.config import BASE_DIR

client = TestClient(app)


def test_review_pause_logic():
    assert should_pause_for_review(False, True) is True
    assert should_pause_for_review(True, True) is False
    assert should_pause_for_review(False, False) is False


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

    noisy = "Note {ignore this} here is output: {\"score\": 88} and trailing {braces}"
    assert llm._clean_and_parse_json(noisy) == {"score": 88}


def test_llm_client_reads_runtime_config():
    from backend.app import config
    orig_url, orig_model = config.OLLAMA_URL, config.DEFAULT_MODEL
    try:
        config.OLLAMA_URL = "http://127.0.0.1:19999/"
        config.DEFAULT_MODEL = "qwen2.5:7b"
        llm = LLMClient()
        assert llm.base_url == "http://127.0.0.1:19999"
        assert llm.model == "qwen2.5:7b"
    finally:
        config.OLLAMA_URL, config.DEFAULT_MODEL = orig_url, orig_model


def test_matcher_statement_and_work_auth_rules():
    db = SessionLocal()
    try:
        matcher = FormMatcher(db)
        fields = [
            {"id": "stmt", "name": "personal_statement", "label": "Personal Statement", "type": "textarea"},
            {"id": "auth", "name": "work_auth", "label": "Are you authorized to work in the United States?", "type": "text"},
            {"id": "accomm", "name": "accomm", "label": "Do you require accommodations?", "type": "text"},
            {"id": "state", "name": "state", "label": "State / Province", "type": "text"},
        ]
        matched = matcher.match_fields(fields)
        by_id = {m["id"]: m["matched_value"] for m in matched}
        assert by_id["stmt"] != "MA"
        assert by_id["auth"] == "Yes"
        assert by_id["accomm"] != "No"
        assert by_id["state"] == "MA"
    finally:
        db.close()


def test_application_response_includes_metadata_fields():
    payload = {
        "job_title": "ML Research Scientist",
        "institution_or_company": "Test Lab",
        "job_type": "industry",
        "status": "saved",
    }
    res = client.post("/api/applications/", json=payload)
    assert res.status_code == 200
    data = res.json()
    try:
        for key in ("fit_score", "url_hash", "source_platform", "tailored_summary", "tailored_cover_letter_path"):
            assert key in data
    finally:
        client.delete(f"/api/applications/{data['id']}")


def test_analytics_zero_fit_score():
    from backend.app.models import Application
    db = SessionLocal()
    app_row = Application(
        job_title="Zero Fit Test",
        institution_or_company="Test Co",
        job_type="industry",
        status="saved",
        fit_score=0,
    )
    db.add(app_row)
    db.commit()
    db.refresh(app_row)
    try:
        res = client.get("/api/analytics/summary")
        assert res.status_code == 200
        assert res.json()["rates"]["avg_fit_score"] is not None
    finally:
        db.delete(app_row)
        db.commit()
        db.close()


def test_portal_strategies_icims_and_interfolio():
    import inspect
    from playwright.async_api import Page
    from backend.app.services.portal_strategies import ICIMSStrategy, InterfolioStrategy
    from backend.app.services.portal_strategies import interfolio_strategy

    assert InterfolioStrategy is interfolio_strategy.InterfolioStrategy
    sig = inspect.signature(ICIMSStrategy.prepare)
    assert sig.return_annotation is Page
