"""List model IDs and provider-reported capabilities for a saved connection."""

import asyncio
import json
import re

import httpx
from fastapi import APIRouter, HTTPException, Request

router = APIRouter(prefix="/api/v1", tags=["settings"])
PAGE_SIZE = 100
MAX_PAGES = 5
MAX_MODELS = 1000
MAX_BYTES = 6 * 1024 * 1024
MODEL_ID = re.compile(r"[a-zA-Z0-9_./:@+-]{1,200}")


def _tokens(value):
    return value if type(value) is int and 0 < value <= 2**31 - 1 else None


def _model(kind, item):
    if not isinstance(item, dict):
        return None
    model_id = item.get("id")
    name = item.get("name")
    context_window = item.get("context_length")
    input_limit = output_limit = None
    if kind == "gemini":
        model_id = str(item.get("name", "")).removeprefix("models/")
        methods = item.get("supportedGenerationMethods")
        if isinstance(methods, list) and "generateContent" not in methods:
            return None
        if "/" in model_id or ":" in model_id:
            return None
        name = item.get("displayName")
        input_limit, output_limit = item.get("inputTokenLimit"), item.get("outputTokenLimit")
    elif kind == "anthropic":
        name = item.get("display_name")
        input_limit, output_limit = item.get("max_input_tokens"), item.get("max_tokens")
    elif kind == "openrouter":
        top = item.get("top_provider")
        if isinstance(top, dict):
            output_limit = top.get("max_completion_tokens")
    if not isinstance(model_id, str) or not MODEL_ID.fullmatch(model_id):
        return None
    if not isinstance(name, str) or not name.isprintable() or not name.strip():
        name = model_id
    return {
        "id": model_id,
        "name": name[:200],
        "input_token_limit": _tokens(input_limit),
        "output_token_limit": _tokens(output_limit),
        "context_window_tokens": _tokens(context_window),
    }


async def _page(client, url, params, remaining_bytes):
    async with client.stream("GET", url, params=params) as response:
        if response.status_code in {401, 403}:
            raise HTTPException(502, "The provider denied access to its model list.")
        if response.status_code == 429:
            raise HTTPException(429, "The provider is rate limiting model discovery. Try later.")
        if not response.is_success:
            raise HTTPException(502, "Model discovery is unavailable at this endpoint.")
        if response.headers.get("content-encoding", "identity").lower() != "identity":
            raise HTTPException(502, "The provider did not supply the requested plain response.")
        content = bytearray()
        async for chunk in response.aiter_bytes(chunk_size=65536):
            if len(content) + len(chunk) > remaining_bytes:
                raise HTTPException(502, "The provider model list exceeds the download limit.")
            content.extend(chunk)
    payload = json.loads(content)
    if not isinstance(payload, dict):
        raise ValueError("Invalid model list")
    return payload, len(content)


def _next_page(kind, payload, rows, params):
    if kind == "openrouter" and len(rows) == PAGE_SIZE:
        return {"offset": params.get("offset", 0) + PAGE_SIZE}
    if kind == "gemini":
        cursor = payload.get("nextPageToken")
        if cursor is None or cursor == "":
            return {}
        key = "pageToken"
    elif kind == "anthropic" and payload.get("has_more"):
        key, cursor = "after_id", payload.get("last_id")
    else:
        return {}
    if not isinstance(cursor, str) or not cursor.isprintable() or not 0 < len(cursor) <= 2048:
        raise ValueError("Invalid continuation")
    return {key: cursor}


async def _discover(client, config, secret):
    kind = config["kind"]
    url = config["base_url"] + "/models"
    params = {}
    if kind == "gemini":
        params["pageSize"] = PAGE_SIZE
    elif kind in {"anthropic", "openrouter"}:
        params["limit"] = PAGE_SIZE
    if kind == "openrouter":
        params["output_modalities"] = "text"
    remaining_bytes = MAX_BYTES
    models = {}
    truncated = False
    cursors = set()
    for _ in range(MAX_PAGES):
        payload, size = await _page(client, url, params, remaining_bytes)
        remaining_bytes -= size
        rows = payload.get("models" if kind == "gemini" else "data")
        if not isinstance(rows, list):
            raise ValueError("Invalid model list")
        for item in rows:
            model = _model(kind, item)
            if model is None or model["id"] in models:
                continue
            if secret and (secret in model["id"] or secret in model["name"]):
                continue
            if len(models) == MAX_MODELS:
                truncated = True
                break
            models[model["id"]] = model
        if truncated:
            break
        page = _next_page(kind, payload, rows, params)
        if not page:
            truncated = bool(payload.get("has_more"))
            break
        cursor = tuple(page.items())
        if cursor in cursors:
            truncated = True
            break
        cursors.add(cursor)
        params.update(page)
    else:
        truncated = True
    return {"models": sorted(models.values(), key=lambda m: m["id"]), "truncated": truncated}


@router.post("/models/{model_id}/discover")
async def discover_models(model_id: str, request: Request):
    """Read the saved provider's model directory without submitting conversation data."""
    registry = request.app.state.connections
    config, secret = registry.get_with_secret(model_id)
    headers = {"accept": "application/json", "accept-encoding": "identity"}
    kind = config["kind"]
    if kind == "anthropic":
        headers["anthropic-version"] = "2023-06-01"
    if secret:
        if kind == "gemini":
            headers["x-goog-api-key"] = secret
        elif kind == "anthropic":
            headers["x-api-key"] = secret
        else:
            headers["authorization"] = f"Bearer {secret}"
    try:
        timeout = min(20, config["timeout_seconds"])
        async with (
            asyncio.timeout(timeout),
            httpx.AsyncClient(headers=headers, timeout=timeout, follow_redirects=False) as client,
        ):
            return await _discover(client, config, secret)
    except (TimeoutError, httpx.TimeoutException):
        raise HTTPException(504, "The provider timed out while listing its models.") from None
    except (ValueError, httpx.HTTPError, RecursionError):
        raise HTTPException(502, "The provider could not return a readable model list.") from None
