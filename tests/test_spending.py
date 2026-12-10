import asyncio
from decimal import Decimal

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.model_api import build_provider
from app.providers.base import ProviderError, ProviderEvent
from app.schemas import ChatRequest, Message, Usage


class MeteredProvider:
    def __init__(self, config, key):
        self.name = "compatible"
        self.model = config["model"]

    async def stream(self, request):
        await asyncio.sleep(0.02)
        usage = Usage(input_tokens=10, output_tokens=3) if self.model == "metered" else None
        yield ProviderEvent("done", finish_reason="STOP", usage=usage)


def add(client, model, **config):
    response = client.post(
        "/api/v1/models",
        json={
            "name": model,
            "model": model,
            "kind": "compatible",
            "base_url": "http://localhost:9999/v1",
            **config,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_simultaneous_reservations_settle_once(monkeypatch):
    monkeypatch.setattr("app.model_api.APIProvider", MeteredProvider)
    app = create_app(Settings(_env_file=None, environment="test"))
    with TestClient(app) as client:
        model = add(client, "metered", input_price_per_million="1", output_price_per_million="1")
        client.put(
            "/api/v1/settings", json={"monthly_spend_limit_usd": "0.0015"}
        ).raise_for_status()

        async def consume():
            provider = build_provider(app, model)
            request = ChatRequest(messages=[Message(role="user", content="Hello")])
            return [event async for event in provider.stream(request)]

        async def run():
            return await asyncio.gather(consume(), consume(), return_exceptions=True)

        results = asyncio.run(run())
        assert [item.code for item in results if isinstance(item, ProviderError)] == [
            "local_spend_limit"
        ]
        report = client.get("/api/v1/spending").json()["workspace"]
        assert Decimal(report["settled_usd"]) == Decimal("0.000013")
        assert Decimal(report["reserved_usd"]) == 0
        assert report["unpriced_requests"] == 0


def test_missing_usage_retains_reservation_and_routes_elsewhere(monkeypatch):
    monkeypatch.setattr("app.model_api.APIProvider", MeteredProvider)
    with TestClient(create_app(Settings(_env_file=None, environment="test"))) as client:
        capped = add(
            client,
            "capped",
            monthly_spend_limit_usd="0.0015",
            input_price_per_million="1",
            output_price_per_million="1",
            max_output_tokens=1024,
        )
        other = add(client, "other")
        body = {"messages": [{"role": "user", "content": "Hello"}], "model_id": capped}
        assert client.post("/api/v1/chat", json=body).status_code == 200
        assert client.post("/api/v1/chat", json=body).status_code == 429
        report = client.get("/api/v1/spending").json()["workspace"]
        assert Decimal(report["reserved_usd"]) > 0
        assert client.get("/api/v1/recommendations").json()["suggested_model_id"] == other
        assert client.post("/api/v1/chat", json={**body, "model_id": other}).status_code == 200
        client.put("/api/v1/settings", json={"monthly_spend_limit_usd": "100"}).raise_for_status()
        assert client.get("/api/v1/spending").json()["workspace"]["remaining_usd"] is None
        assert client.post("/api/v1/chat", json=body).json()["error"]["code"] == "local_spend_limit"
