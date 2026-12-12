from fastapi.testclient import TestClient

from app.main import app
from rag.matcher import JobFitReport, MatchResult

client = TestClient(app)


def test_short_jd_is_rejected():
    r = client.post("/api/analyze", json={"jd_text": "too short"})
    assert r.status_code == 422


def test_analyze_returns_the_report(monkeypatch):
    fake = JobFitReport(
        role_title="Dev",
        seniority_level="mid",
        overall_fit_score=50.0,
        matches=[MatchResult(requirement="Docker", category="must_have", match_level="none", reasoning="not on resume")],
    )
    monkeypatch.setattr("app.routes.analyze.analyze_job_fit", lambda jd_text: fake)
    r = client.post("/api/analyze", json={"jd_text": "A" * 50})
    assert r.status_code == 200
    body = r.json()
    assert body["overall_fit_score"] == 50.0
    assert body["matches"][0]["match_level"] == "none"
    assert body["matches"][0]["drafted_bullet"] is None
