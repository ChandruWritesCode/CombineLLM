from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app(Settings(_env_file=None, environment="test"))) as client:
        yield client


def add(client, name, rate="1", **config):
    response = client.post(
        "/api/v1/models",
        json={
            "name": name,
            "kind": "compatible",
            "model": name,
            "base_url": "http://localhost:11434/v1",
            "input_price_per_million": rate,
            "output_price_per_million": rate,
            **config,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def profile(client, mode="single", cap=None, **settings):
    saved = client.put(
        "/api/v1/settings",
        json={
            "routing_profiles": [
                {"name": "test", "mode": mode, "max_calls": 4, "max_estimated_cost_usd": cap}
            ],
            **settings,
        },
    )
    assert saved.status_code == 200, saved.text


def preview(client, **params):
    return client.get("/api/v1/routing/preview", params={"profile": "test", **params})


def test_capped_profile_considers_feasible_alternatives(client):
    add(client, "specialist", "100", task_tags=["writing"])
    cheap = add(client, "cheap")
    profile(client, cap="0.01")
    result = preview(client, task_hint="writing").json()
    assert result["primary_model_id"] == cheap
    assert result["collaborator_model_id"] is None
    assert result["calls"] == 1
    assert client.get("/api/v1/usage").json()["requests"] == 0


def test_workflow_fits_known_remaining_calls_before_starting(client):
    scarce = add(client, "best", rate="0", monthly_request_limit=1)
    available = add(client, "next", monthly_request_limit=3)
    profile(client, mode="split", monthly_request_limit=4)
    plan = preview(client).json()
    assert (plan["primary_model_id"], plan["collaborator_model_id"]) == (available, scarce)
    profile(client, mode="split", monthly_request_limit=3)
    assert preview(client).status_code == 422
    cid = client.post("/api/v1/conversations", json={}).json()["id"]
    response = client.post(
        f"/api/v1/conversations/{cid}/messages",
        json={"content": "Test", "auto_select": True, "routing_profile": "test"},
    )
    assert response.status_code == 422
    assert client.get(f"/api/v1/conversations/{cid}").json()["messages"] == []
    assert client.get("/api/v1/usage").json()["requests"] == 0


def test_profile_estimate_includes_effective_system_instruction(client):
    add(client, "test")
    profile(client)
    baseline = Decimal(preview(client).json()["estimated_cost_usd"])
    profile(client, system_prompt="S" * 9000)
    new_cost = Decimal(preview(client).json()["estimated_cost_usd"])
    assert new_cost - baseline == Decimal("0.009")


@pytest.mark.parametrize("field", ["fallback", "local_only", "auto_select"])
def test_routing_booleans_match_the_json_contract(client, field):
    model = add(client, "local")
    cid = client.post("/api/v1/conversations", json={}).json()["id"]
    result = client.post(
        f"/api/v1/conversations/{cid}/messages",
        json={"content": "Test", "model_id": model, field: "true"},
    )
    assert result.status_code == 422
    if field != "auto_select":
        result = client.post(
            "/api/v1/chat",
            json={
                "messages": [{"role": "user", "content": "Test"}],
                "model_id": model,
                field: 1,
            },
        )
        assert result.status_code == 422
    assert client.get("/api/v1/usage").json()["requests"] == 0


def test_speed_profile_needs_three_samples_and_honors_cost_limit(client):
    cheap = add(client, "Cheap", rate="0")
    fast = add(client, "Fast", rate="2")
    settings = {"name": "test", "priority": "fastest_observed"}
    client.put("/api/v1/settings", json={"routing_profiles": [settings]}).raise_for_status()

    def record(model, times):
        from uuid import uuid4

        with client.app.state.store.connect() as db:
            db.executemany(
                "INSERT INTO usage_events (id,model_id,source,status,started_at,duration_ms) "
                "VALUES (?,?,'saved_chat','complete','2026-12-01',?)",
                [(str(uuid4()), model, ms) for ms in times],
            )

    record(fast, [10, 20])
    assert preview(client).json()["primary_model_id"] == cheap
    record(cheap, [1000, 3000, 2000])
    record(fast, [30])
    plan = preview(client).json()
    assert plan["primary_model_id"] == fast
    assert "0.02 s across 3 timed completions" in plan["reason"]
    settings["max_estimated_cost_usd"] = "0"
    client.put("/api/v1/settings", json={"routing_profiles": [settings]}).raise_for_status()
    assert preview(client).json()["primary_model_id"] == cheap


def test_workspace_priority_applies_to_builtin_single_fallback_and_review(client, monkeypatch):
    from tests.test_auto_selection import FakeModel, wait_for_answer

    monkeypatch.setattr("app.model_api.APIProvider", FakeModel)
    specialist = add(client, "Specialist", rate="2", task_tags=["code"])
    cheap = add(client, "Cheap", rate="0")
    other = add(client, "Other", rate="1")
    url = "/api/v1/routing/automatic/preview"
    turn = {"content": "Debug Python code"}
    assert client.post(url, json=turn).json()["primary_model_id"] == specialist
    client.put(
        "/api/v1/settings",
        json={
            "automatic_default": True,
            "automatic_priority": "lowest_cost",
            "automatic_multi_model": True,
        },
    ).raise_for_status()
    assert client.get("/api/v1/settings").json()["automatic_priority"] == "lowest_cost"
    plan = client.post(url, json=turn).json()
    assert plan["primary_model_id"] == cheap and plan["fallback_ids"] == [other, specialist]
    review = client.post(url, json={"content": "Review Python code"}).json()
    assert review["primary_model_id"] == cheap and review["collaborator_model_id"] == other
    cid = client.post("/api/v1/conversations", json={}).json()["id"]
    client.post(f"/api/v1/conversations/{cid}/messages", json=turn).raise_for_status()
    answer = wait_for_answer(client, cid)
    assert answer["model_id"] == cheap and answer["selection_reason"] == plan["reason"]
    assert client.put("/api/v1/settings", json={"automatic_priority": "invalid"}).status_code == 422


def test_fallback_chain_estimate_respects_caps_and_unknown_prices(client):
    add(client, "Primary", rate="1", max_output_tokens=200)
    add(client, "Backup", rate="2", max_output_tokens=1000)
    add(client, "Unpriced", rate=None)
    url = "/api/v1/routing/automatic/preview"
    body = {"content": "Hi"}
    assert client.post(url, json=body).json()["all_attempts_estimated_usd"] is None
    client.put("/api/v1/settings", json={"automatic_fallback_limit": 1}).raise_for_status()
    plan = client.post(url, json=body).json()
    assert plan["fallback_names"] == ["Backup"]
    assert Decimal(plan["estimated_cost_usd"]) == Decimal("0.000266")
    assert Decimal(plan["all_attempts_estimated_usd"]) == Decimal("0.000798")
    single = client.post(url, json={**body, "single_only": True}).json()
    assert single["estimated_cost_usd"] == single["all_attempts_estimated_usd"]
    assert client.get("/api/v1/usage").json()["requests"] == 0
