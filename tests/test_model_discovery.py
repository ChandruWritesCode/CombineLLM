"""Exercise discovery through the Settings API using isolated provider directories."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app(Settings(_env_file=None))) as client:
        yield client


def transport(monkeypatch, handler):
    original = httpx.AsyncClient
    monkeypatch.setattr(
        "app.model_discovery.httpx.AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(handler), **kw),
    )


def endpoint(client, kind, secret="test-secret"):
    config = {"name": "Work", "model": "original", "kind": kind, "api_key": secret}
    if kind in {"compatible", "ollama"}:
        config["base_url"] = "http://localhost:11434/v1"
    saved = client.post("/api/v1/models", json=config)
    assert saved.status_code == 201
    return "/api/v1/models/" + saved.json()["id"] + "/discover"


def test_google_pages_filter_and_normalize_without_touching_model_or_usage(client, monkeypatch):
    path = endpoint(client, "gemini")
    before = client.get("/api/v1/models").json()
    pages = []

    def google(request):
        assert request.method == "GET" and not request.content
        assert request.url.host == "generativelanguage.googleapis.com"
        assert request.url.path == "/v1beta/models"
        assert request.headers["x-goog-api-key"] == "test-secret"
        assert "test-secret" not in str(request.url)
        pages.append(request.url.params.get("pageToken"))
        model = {
            "name": "models/text-one",
            "displayName": "Text One",
            "supportedGenerationMethods": ["generateContent"],
            "inputTokenLimit": 32768,
            "outputTokenLimit": 2048,
        }
        if pages[-1] is None:
            return httpx.Response(
                200,
                json={
                    "nextPageToken": "another",
                    "models": [{"name": "models/embed", "supportedGenerationMethods": ["embed"]}],
                },
            )
        return httpx.Response(200, json={"models": [model, model]})

    transport(monkeypatch, google)
    response = client.post(path)
    assert response.status_code == 200 and pages == [None, "another"]
    assert response.json() == {
        "truncated": False,
        "models": [
            {
                "id": "text-one",
                "name": "Text One",
                "input_token_limit": 32768,
                "output_token_limit": 2048,
                "context_window_tokens": None,
            }
        ],
    }
    assert client.get("/api/v1/models").json() == before
    assert client.get("/api/v1/usage").json()["requests"] == 0


def test_anthropic_pages_and_unknown_token_limits(client, monkeypatch):
    path = endpoint(client, "anthropic")
    cursors = []

    def claude(request):
        assert request.headers["x-api-key"] == "test-secret"
        assert request.headers["anthropic-version"] == "2023-06-01"
        cursors.append(request.url.params.get("after_id"))
        if len(cursors) == 1:
            return httpx.Response(
                200, json={"data": [{"id": "abc"}], "has_more": True, "last_id": "abc"}
            )
        return httpx.Response(
            200,
            json={"data": [{"id": "xyz", "max_input_tokens": 1000, "max_tokens": 500}]},
        )

    transport(monkeypatch, claude)
    result = client.post(path).json()
    assert cursors == [None, "abc"]
    first, second = result["models"]
    assert first["name"] == "abc" and first["input_token_limit"] is None
    assert (second["input_token_limit"], second["output_token_limit"]) == (1000, 500)


@pytest.mark.parametrize("kind", ["compatible", "ollama", "openai", "openrouter"])
def test_compatible_model_directories(client, monkeypatch, kind):
    secret = None if kind == "ollama" else "test-secret"
    path = endpoint(client, kind, secret)

    def listed(request):
        assert request.url.path.endswith("/v1/models")
        assert request.headers.get("authorization") == ("Bearer test-secret" if secret else None)
        return httpx.Response(
            200, json={"data": [{"id": "writer", "context_length": 16000}, {"id": "invalid id"}]}
        )

    transport(monkeypatch, listed)
    result = client.post(path).json()
    assert len(result["models"]) == 1
    assert result["models"][0]["context_window_tokens"] == 16000


@pytest.mark.parametrize("status", [302, 400, 401, 429, 500])
def test_errors_are_sanitized_and_redirects_never_forward_keys(client, monkeypatch, status):
    path = endpoint(client, "compatible")
    calls = []

    def fail(request):
        calls.append(request.url.host)
        return httpx.Response(
            status,
            headers={"location": "https://unrelated.example"},
            text="test-secret and private-account-details",
        )

    transport(monkeypatch, fail)
    denied = client.post(path)
    assert denied.status_code == (429 if status == 429 else 502)
    assert "test-secret" not in denied.text and "private-account-details" not in denied.text
    assert calls == ["localhost"]


def test_size_and_continuation_bounds(client, monkeypatch):
    path = endpoint(client, "anthropic")
    calls = []

    def repeat(request):
        calls.append(request.url)
        return httpx.Response(200, json={"data": [{"id": "abc"}], "has_more": True, "last_id": "x"})

    transport(monkeypatch, repeat)
    result = client.post(path)
    assert result.status_code == 200
    assert result.json()["truncated"] and len(calls) == 2
    monkeypatch.setattr("app.model_discovery.MAX_BYTES", 4)
    assert client.post(path).status_code == 502
