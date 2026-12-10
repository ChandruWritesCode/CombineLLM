"""Automatic choice makes one simulated provider request per saved turn."""

import time

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.policies import cool_down
from app.providers.base import ProviderEvent
from app.schemas import Usage
from app.storage import Store


class FakeModel:
    calls = []

    def __init__(self, config, key):
        self.name = "compatible"
        self.model = config["model"]

    async def stream(self, request):
        self.calls.append(self.model)
        yield ProviderEvent("delta", text=self.model + " answered")
        yield ProviderEvent("done", finish_reason="STOP", usage=Usage(total_tokens=12))


def wait_for_answer(client, cid):
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        answer = client.get(f"/api/v1/conversations/{cid}").json()["messages"][-1]
        if answer["status"] != "streaming":
            return answer
        time.sleep(0.01)
    raise AssertionError("Answer did not finish")


def test_auto_choice_is_one_request_and_attributed(monkeypatch):
    FakeModel.calls = []
    monkeypatch.setattr("app.model_api.APIProvider", FakeModel)
    with TestClient(create_app(Settings(_env_file=None, environment="test"))) as client:
        ids = {}
        for name, rate in (("expensive", "10"), ("cheap", "1")):
            response = client.post(
                "/api/v1/models",
                json={
                    "name": name,
                    "kind": "compatible",
                    "model": name,
                    "base_url": "http://localhost:9999/v1",
                    "input_price_per_million": rate,
                    "output_price_per_million": rate,
                },
            )
            ids[name] = response.json()["id"]
        client.put("/api/v1/settings", json={"default_model_id": ids["expensive"]})
        cid = client.post("/api/v1/conversations", json={}).json()["id"]
        path = f"/api/v1/conversations/{cid}/messages"
        response = client.post(path, json={"content": "Question", "auto_select": True})
        assert response.status_code == 202
        answer = wait_for_answer(client, cid)
        assert answer["content"] == "cheap answered"
        assert answer["model_id"] == ids["cheap"]
        assert answer["selection_mode"] == "automatic"
        assert "Provider quota" in answer["selection_reason"]
        assert client.get(f"/api/v1/conversations/{cid}").json()["model_id"] == ids["cheap"]
        assert FakeModel.calls == ["cheap"]
        assert client.get("/api/v1/usage").json()["requests"] == 1
        assert len(answer["attempts"]) == 1


def test_auto_preflight_rejects_conflicts_and_no_eligible_model(monkeypatch):
    FakeModel.calls = []
    monkeypatch.setattr("app.model_api.APIProvider", FakeModel)
    with TestClient(create_app(Settings(_env_file=None, environment="test"))) as client:
        mid = client.post(
            "/api/v1/models",
            json={
                "name": "Cloud",
                "kind": "compatible",
                "model": "cloud",
                "base_url": "https://example.com/v1",
            },
        ).json()["id"]
        cid = client.post("/api/v1/conversations", json={}).json()["id"]
        path = f"/api/v1/conversations/{cid}/messages"
        for body in [
            {"model_id": mid},
            {"fallback": True},
            {"coordination": {"mode": "review", "collaborator_model_id": mid}},
        ]:
            assert (
                client.post(
                    path,
                    json={
                        "content": "Question",
                        "auto_select": True,
                        **body,
                    },
                ).status_code
                == 422
            )
        assert (
            client.post(
                path,
                json={
                    "content": "Question",
                    "auto_select": True,
                    "local_only": True,
                },
            ).status_code
            == 422
        )
        cool_down(client.app.state.store, "model:" + mid, 60)
        assert (
            client.post(
                path,
                json={
                    "content": "Question",
                    "auto_select": True,
                },
            ).status_code
            == 422
        )
        assert client.get(f"/api/v1/conversations/{cid}").json()["messages"] == []
        assert client.get("/api/v1/usage").json()["requests"] == 0
        assert FakeModel.calls == []


def test_schema_seven_preserves_conversations(tmp_path):
    path = str(tmp_path / "migration.sqlite3")
    store = Store(path)
    cid = store.create("Keep this")["id"]
    with store.connect() as db:
        db.execute("DROP TABLE coordination_steps")
        db.execute("ALTER TABLE messages DROP COLUMN selection_mode")
        db.execute("ALTER TABLE messages DROP COLUMN selection_reason")
        db.execute("PRAGMA user_version=6")
    upgraded = Store(path)
    assert upgraded.get(cid)["title"] == "Keep this"
    with upgraded.connect() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 8


def test_workspace_automatic_retries_and_attributes_turn(monkeypatch):
    from app.providers.base import ProviderError

    class UnavailableFirst(FakeModel):
        async def stream(self, request):
            if self.model == "a":
                self.calls.append("a")
                raise ProviderError("provider_rate_limited", "Try later", 429)
            async for event in super().stream(request):
                yield event

    FakeModel.calls = []
    monkeypatch.setattr("app.model_api.APIProvider", UnavailableFirst)
    with TestClient(create_app(Settings(_env_file=None, environment="test"))) as client:
        ids = {}
        for name, endpoint, fallback in [
            ("a", "http://localhost:9999/v1", True),
            ("b", "http://localhost:9999/v1", False),
            ("c", "https://example.com/v1", True),
            ("d", "http://localhost:9999/v1", True),
        ]:
            model = client.post(
                "/api/v1/models",
                json={
                    "name": name,
                    "model": name,
                    "kind": "compatible",
                    "base_url": endpoint,
                    "allow_fallback": fallback,
                },
            )
            model.raise_for_status()
            ids[name] = model.json()["id"]
        client.put("/api/v1/settings", json={"automatic_default": True}).raise_for_status()
        cid = client.post("/api/v1/conversations", json={}).json()["id"]
        turn = {"content": "Hello", "local_only": True}
        plan = client.post(
            "/api/v1/routing/automatic/preview", json={**turn, "conversation_id": cid}
        ).json()
        assert plan["primary_model_id"] == ids["a"]
        assert plan["fallback_ids"] == [ids["d"]]
        assert plan["estimated_cost_usd"] is None
        assert FakeModel.calls == []
        path = f"/api/v1/conversations/{cid}/messages"
        client.post(path, json=turn).raise_for_status()
        answer = wait_for_answer(client, cid)
        assert answer["model_id"] == ids["d"]
        assert [a["status"] for a in answer["attempts"]] == ["failed", "complete"]
        assert answer["selection_mode"] == "automatic"
        assert FakeModel.calls == ["a", "d"]
        client.post(path, json={**turn, "model_id": ids["b"]}).raise_for_status()
        assert wait_for_answer(client, cid)["selection_mode"] == "manual"
        client.post(path, json=turn).raise_for_status()
        assert wait_for_answer(client, cid)["selection_mode"] == "automatic"


def test_automatic_review_requires_opt_in_and_capacity(monkeypatch):
    FakeModel.calls = []
    monkeypatch.setattr("app.model_api.APIProvider", FakeModel)
    with TestClient(create_app(Settings(_env_file=None, environment="test"))) as client:
        for name in ("a", "b"):
            client.post(
                "/api/v1/models",
                json={
                    "name": name,
                    "model": name,
                    "kind": "compatible",
                    "base_url": "http://localhost:9999/v1",
                },
            ).raise_for_status()
        url = "/api/v1/routing/automatic/preview"
        turn = {"content": "Please review my draft"}
        assert client.post(url, json=turn).json()["calls"] == 1
        client.put("/api/v1/settings", json={"automatic_multi_model": True}).raise_for_status()
        assert client.post(url, json=turn).json()["calls"] == 3
        single = client.post(url, json={**turn, "single_only": True}).json()
        assert single["calls"] == 1 and single["fallback_ids"] == []
        assert client.post(url, json={"content": "Hello"}).json()["calls"] == 1
        client.put(
            "/api/v1/settings", json={"automatic_multi_model": True, "monthly_request_limit": 1}
        ).raise_for_status()
        assert client.post(url, json=turn).json()["calls"] == 1
        client.put("/api/v1/settings", json={"monthly_spend_limit_usd": "1"}).raise_for_status()
        blocked = client.post(url, json=turn)
        assert blocked.status_code == 422 and "ceiling" in blocked.text
        assert FakeModel.calls == []


@pytest.mark.parametrize("limit", [0, 1, 2, 3])
def test_automatic_backup_limit_bounds_actual_attempts(monkeypatch, limit):
    from app.providers.base import ProviderError

    class Offline(FakeModel):
        async def stream(self, request):
            raise ProviderError("provider_unavailable", "Offline", 503)
            yield

    monkeypatch.setattr("app.model_api.APIProvider", Offline)
    with TestClient(create_app(Settings(_env_file=None, environment="test"))) as client:
        for model in "abcd":
            client.post(
                "/api/v1/models",
                json={
                    "name": model,
                    "model": model,
                    "kind": "compatible",
                    "base_url": "http://localhost:9999/v1",
                },
            ).raise_for_status()
        assert client.get("/api/v1/settings").json()["automatic_fallback_limit"] == 3
        client.put(
            "/api/v1/settings", json={"automatic_default": True, "automatic_fallback_limit": limit}
        ).raise_for_status()
        turn = {"content": "hello"}
        plan = client.post("/api/v1/routing/automatic/preview", json=turn).json()
        assert plan["fallback_names"] == list("bcd")[:limit]
        cid = client.post("/api/v1/conversations", json={}).json()["id"]
        client.post(f"/api/v1/conversations/{cid}/messages", json=turn).raise_for_status()
        answer = wait_for_answer(client, cid)
        assert answer["status"] == "failed"
        assert [a["model"] for a in answer["attempts"]] == list("abcd")[: 1 + limit]
