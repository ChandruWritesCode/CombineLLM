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


def test_least_used_rotates_saved_turns_and_keeps_single_choice_balanced(client, monkeypatch):
    from tests.test_auto_selection import FakeModel, wait_for_answer

    monkeypatch.setattr("app.model_api.APIProvider", FakeModel)
    cheap = add(client, "Cheap", rate="0")
    quiet = add(client, "Quiet", rate="1")
    client.put(
        "/api/v1/settings",
        json={
            "automatic_default": True,
            "automatic_priority": "least_used",
            "routing_profiles": [{"name": "test", "priority": "least_used"}],
        },
    ).raise_for_status()
    cid = client.post("/api/v1/conversations", json={}).json()["id"]
    turn = {"content": "Hi"}
    url = "/api/v1/routing/automatic/preview"
    for expected in (cheap, quiet):
        plan = client.post(url, json=turn).json()
        assert plan["primary_model_id"] == expected
        assert preview(client).json()["primary_model_id"] == expected
        assert "0 attempts in the last 24 hours" in plan["reason"]
        single = client.post(url, json={**turn, "single_only": True}).json()
        assert single["primary_model_id"] == cheap
        client.post(f"/api/v1/conversations/{cid}/messages", json=turn).raise_for_status()
        assert wait_for_answer(client, cid)["model_id"] == expected
    assert client.get("/api/v1/usage").json()["requests"] == 2


def test_least_used_respects_shared_quota_window_and_cooldowns(client):
    from datetime import UTC, datetime, timedelta

    from app.policies import cool_down

    busy = add(client, "A", usage_group="team")
    sibling = add(client, "B", usage_group="team")
    quiet = add(client, "C", rate="10")
    add(client, "Disabled", enabled=False)
    client.put("/api/v1/settings", json={"automatic_priority": "least_used"}).raise_for_status()
    now = datetime.now(UTC)
    store = client.app.state.store
    with store.connect() as db:
        for i, (model, source, status, age) in enumerate(
            [
                (busy, "saved_chat", "running", 1),
                (busy, "saved_chat", "failed", 1),
                (quiet, "saved_chat", "complete", 25),
                (quiet, "connection_test", "complete", 1),
                (quiet, "saved_chat", "skipped", 1),
                (quiet, "saved_chat", "complete", 1),
            ]
        ):
            db.execute(
                "INSERT INTO usage_events (id,model_id,source,status,started_at,usage_group) "
                "VALUES (?,?,?,?,?,?)",
                (
                    str(i),
                    model,
                    source,
                    status,
                    (now - timedelta(hours=age)).isoformat(),
                    "team" if model == busy else "",
                ),
            )
    url = "/api/v1/routing/automatic/preview"
    plan = client.post(url, json={}).json()
    assert plan["primary_model_id"] == quiet
    assert "1 attempt in" in plan["reason"]
    assert plan["fallback_ids"] == [sibling, busy]
    cool_down(store, "model:" + quiet, 60)
    plan = client.post(url, json={}).json()
    assert plan["primary_model_id"] == sibling
    assert "2 across its quota group" in plan["reason"]
    assert plan["fallback_ids"] == [busy]


@pytest.mark.parametrize("review", [False, True])
def test_compare_priorities_reuses_observations_and_matches_preview(client, monkeypatch, review):
    from app import recommendations

    cheap = add(client, "Cheap", rate="0")
    specialist = add(client, "Specialist", rate="5", task_tags=["code"])
    add(client, "Remote", kind="openai", base_url="", api_key="mock-key")
    prefs = {"automatic_priority": "lowest_cost", "automatic_multi_model": review}
    client.put("/api/v1/settings", json=prefs).raise_for_status()
    before = client.get("/api/v1/settings").json()
    seen = []
    original = recommendations._observations

    def observed(store, mid):
        seen.append(mid)
        return original(store, mid)

    monkeypatch.setattr(recommendations, "_observations", observed)
    turn = {"content": "Review this Python code", "local_only": True}
    url = "/api/v1/routing/automatic/"
    result = client.post(url + "compare", json=turn)
    assert result.status_code == 200, result.text
    assert len(seen) == len(set(seen)) == 3
    assert "Remote" not in result.text and "mock-key" not in result.text
    data = result.json()
    assert data["default_priority"] == "lowest_cost"
    plans = {p["priority"]: p for p in data["plans"]}
    assert len(plans) == 5
    assert plans["lowest_cost"] == client.post(url + "preview", json=turn).json()
    assert plans["lowest_cost"]["primary_model_id"] == cheap
    assert plans["balanced"]["primary_model_id"] == specialist
    if review:
        assert plans["balanced"]["collaborator_model_id"] == cheap
        assert all(p["calls"] == 3 and not p["fallback_ids"] for p in plans.values())
    else:
        assert plans["balanced"]["fallback_ids"] == [cheap]
        assert plans["lowest_cost"]["estimated_cost_usd"] != plans["balanced"]["estimated_cost_usd"]
    assert client.get("/api/v1/settings").json() == before
    assert client.get("/api/v1/usage").json()["requests"] == 0


def test_comparison_handles_missing_prices_and_excluded_routes(client):
    add(client, "Unpriced", rate=None, context_limit_chars=1000)
    url = "/api/v1/routing/automatic/compare"
    assert all(p["estimated_cost_usd"] is None for p in client.post(url, json={}).json()["plans"])
    assert client.post(url, json={"content": "a" * 1001}).status_code == 422
    assert client.post(url, json={"local_only": "false"}).status_code == 422
    for action in ("compare", "preview"):
        missing = client.post(
            f"/api/v1/routing/automatic/{action}", json={"conversation_id": "missing"}
        )
        assert missing.status_code == 404
    assert client.get("/api/v1/usage").json()["requests"] == 0


def test_one_turn_priority_rechecks_eligibility_without_saving_defaults(client, monkeypatch):
    from app.policies import cool_down
    from tests.test_auto_selection import FakeModel, wait_for_answer

    monkeypatch.setattr("app.model_api.APIProvider", FakeModel)
    cheap = add(client, "Cheap", rate="0")
    specialist = add(client, "Specialist", rate="2", task_tags=["code"])
    client.put("/api/v1/settings", json={"automatic_default": True}).raise_for_status()
    cid = client.post("/api/v1/conversations", json={}).json()["id"]
    path = f"/api/v1/conversations/{cid}/messages"
    url = "/api/v1/routing/automatic/preview"
    turn = {"content": "Debug Python code", "automatic_priority": "lowest_cost"}
    plan = client.post(url, json=turn).json()
    assert plan["primary_model_id"] == cheap
    client.post(path, json={**turn, "automatic": True}).raise_for_status()
    answer = wait_for_answer(client, cid)
    assert answer["model_id"] == cheap and answer["selection_reason"] == plan["reason"]
    assert "One-message priority" in answer["selection_reason"]
    client.post(path, json={"content": turn["content"]}).raise_for_status()
    assert wait_for_answer(client, cid)["model_id"] == specialist
    cool_down(client.app.state.store, "model:" + cheap, 60)
    client.post(path, json={**turn, "automatic": True}).raise_for_status()
    assert wait_for_answer(client, cid)["model_id"] == specialist
    assert client.get("/api/v1/settings").json()["automatic_priority"] == "balanced"


def test_invalid_priority_combinations_rejected_before_generation(client):
    mid = add(client, "Only")
    cid = client.post("/api/v1/conversations", json={}).json()["id"]
    path = f"/api/v1/conversations/{cid}/messages"
    turn = {"content": "test", "automatic_priority": "least_used"}
    for more in (
        {},
        {"model_id": mid},
        {"auto_select": True},
        {"automatic": True, "model_id": mid},
        {"automatic": True, "automatic_priority": "unknown"},
        {"automatic": True, "automatic_priority": []},
    ):
        assert client.post(path, json={**turn, **more}).status_code == 422
    assert (
        client.post(
            "/api/v1/routing/automatic/preview", json={**turn, "single_only": True}
        ).status_code
        == 422
    )
    assert client.get(f"/api/v1/conversations/{cid}").json()["messages"] == []
    assert client.get("/api/v1/usage").json()["requests"] == 0
