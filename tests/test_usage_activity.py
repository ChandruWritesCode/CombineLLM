import csv
import io

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app(Settings(_env_file=None, environment="test"))) as client:
        with client.app.state.store.connect() as db:
            for label, source, number in [
                ("legacy", "saved_chat", None),
                ("first", "stateless_chat", 1),
                ("backup", "saved_chat", 2),
                ("stage", "coordination_review", 2),
                ("test", "connection_test", 1),
            ]:
                db.execute(
                    "INSERT INTO usage_events (id,label,source,attempt_number,status,started_at) "
                    "VALUES (?,?,?,?,'complete','2026-12-01')",
                    (label, label, source, number),
                )
        yield client


@pytest.mark.parametrize(
    "kind,expected",
    [
        ("primary", {"legacy", "first"}),
        ("backup", {"backup"}),
        ("coordination", {"stage"}),
        ("test", {"test"}),
    ],
)
def test_attempt_type_filters_report_and_export(client, kind, expected):
    params = {"attempt_type": kind}
    report = client.get("/api/v1/usage", params=params).json()
    assert report["requests"] == len(expected)
    assert {r["label"] for r in report["recent"]} == expected
    exported = client.get("/api/v1/usage/export", params=params)
    assert {r["label"] for r in csv.DictReader(io.StringIO(exported.text))} == expected


def test_outcome_and_error_counts_cover_all_matching_rows(client):
    with client.app.state.store.connect() as db:
        db.executemany(
            "INSERT INTO usage_events "
            "(id,label,model_id,source,attempt_number,status,error_code,started_at) "
            "VALUES (?,?,'a','saved_chat',2,'failed','provider_timeout','2026-12-03')",
            [(str(i), "retry") for i in range(105)],
        )
    params = {"attempt_type": "backup", "status": "failed", "model_id": "a", "start": "2026-12-03"}
    report = client.get("/api/v1/usage", params=params).json()
    assert len(report["recent"]) == 100
    assert report["error_counts"] == [{"code": "provider_timeout", "count": 105}]
    csv_rows = csv.DictReader(io.StringIO(client.get("/api/v1/usage/export", params=params).text))
    assert len(list(csv_rows)) == report["failed"] == 105
    assert (
        client.get("/api/v1/usage", params={**params, "status": "complete"}).json()["error_counts"]
        == []
    )
    assert client.get("/api/v1/usage/export", params={"status": "invalid"}).status_code == 422
