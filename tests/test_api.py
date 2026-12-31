import os, tempfile
os.environ.setdefault("SHIFTGUARD_DB", os.path.join(tempfile.mkdtemp(prefix="sg-api-"), "test.db"))

from fastapi.testclient import TestClient

from shiftguard.api import app

client = TestClient(app)


def test_seed_audit_and_overview():
    seed = client.post("/api/seed").json()
    assert seed["locations"] == 2
    data = client.get("/api/overview").json()
    assert data["totals"]["violations"] > 0
    assert data["totals"]["exposure"] > 0
    assert data["by_type"]


def test_report_endpoint():
    locs = client.get("/api/locations").json()["locations"]
    schedule_id = locs[0]["schedules"][0]["id"]
    report = client.get(f"/api/schedules/{schedule_id}/report")
    assert report.status_code == 200
    assert "Compliance report" in report.text
    assert "Source:" in report.text


def test_violation_filter():
    all_rows = client.get("/api/violations").json()["violations"]
    filtered = client.get("/api/violations?kind=clopening").json()["violations"]
    assert filtered and all(v["type"] == "clopening" for v in filtered)
    assert len(filtered) <= len(all_rows)
