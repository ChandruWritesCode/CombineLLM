"""Explicit routing profiles and bounded multi-model preflight."""

from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request

from app.limits import current_limits
from app.recommendations import compare_models
from app.spending import current_spending

router = APIRouter(prefix="/api/v1", tags=["routing"])


def find_profile(registry, name):
    profile = next(
        (
            p
            for p in registry.preferences().routing_profiles
            if p.name.casefold() == name.casefold()
        ),
        None,
    )
    if profile is None:
        raise HTTPException(422, "This routing profile is no longer configured")
    return profile


# Each stage lists its owner and output allowance. None uses the model's output limit.
STAGES = {
    "single": [("primary", None)],
    "review": [("primary", 1024), ("collaborator", 768), ("primary", None)],
    "split": [("primary", 256), ("primary", 1024), ("collaborator", 1024), ("primary", None)],
}


def _role_cost(config, mode, role, input_chars, workspace_prompt):
    input_rate = config.get("input_price_per_million")
    output_rate = config.get("output_price_per_million")
    if input_rate is None or output_rate is None:
        return None
    instruction = config.get("system_prompt") or workspace_prompt
    total = Decimal(0)
    for index, (owner, output_cap) in enumerate(STAGES[mode]):
        if owner != role:
            continue
        # Approximate prompt framing and prior stage output. Per-attempt spend
        # reservations use the actual outgoing prompt when each stage starts.
        estimated_input = input_chars + len(instruction) + 1000 + index * 8000
        output_limit = config["max_output_tokens"]
        output_tokens = min(output_limit, output_cap or output_limit)
        total += (
            Decimal(estimated_input) * Decimal(str(input_rate))
            + Decimal(output_tokens) * Decimal(str(output_rate))
        ) / Decimal(1_000_000)
    return total


def _fits(amount, limit):
    return limit is None or (amount is not None and amount <= Decimal(str(limit)))


def _available(scope):
    if scope["limit_usd"] is None:
        return None
    # Incomplete history blocks spending while a ceiling is active, even at zero.
    return scope["remaining_usd"] if scope["remaining_usd"] is not None else Decimal(-1)


def _choose_plan(profile, eligible, by_id, spending, workspace_prompt, input_chars):
    mode = profile.mode
    scopes = {item["model_id"]: item for item in spending["models"]}
    candidates = {}
    for role in {owner for owner, _ in STAGES[mode]}:
        candidates[role] = []
        calls = sum(owner == role for owner, _ in STAGES[mode])
        for model in eligible:
            if model["request_remaining"] is not None and model["request_remaining"] < calls:
                continue
            model_id = model["model_id"]
            estimate = _role_cost(by_id[model_id], mode, role, input_chars, workspace_prompt)
            if _fits(estimate, _available(scopes[model_id])):
                candidates[role].append((model, estimate))
    # Preserve the user's ranking among combinations that can finish the turn.
    for primary, first_cost in candidates["primary"]:
        for collaborator, second_cost in candidates.get("collaborator", [(None, Decimal(0))]):
            if collaborator and collaborator["model_id"] == primary["model_id"]:
                continue
            total = None if first_cost is None or second_cost is None else first_cost + second_cost
            if _fits(total, profile.max_estimated_cost_usd) and _fits(
                total, _available(spending["workspace"])
            ):
                return primary, collaborator, total
    raise HTTPException(
        422,
        "No plan fits the profile and monthly limits. Check remaining requests, "
        "input and output prices, and estimated spending limits.",
    )


def prepare_profile(app, name, conversation_id, content, task_hint=None, local_only=False):
    registry = app.state.connections
    profile = find_profile(registry, name)
    if conversation_id:
        registry.store.get(conversation_id)
        input_chars = registry.store.context_chars(conversation_id, content)
    else:
        input_chars = len(content)
    if profile.mode != "single" and input_chars > 30000:
        raise HTTPException(422, "Coordinated profiles support up to 30,000 characters of input")
    calls = len(STAGES[profile.mode])
    remaining = current_limits(registry)["workspace"]["remaining"]
    if remaining is not None and remaining < calls:
        raise HTTPException(422, "Too few workspace requests remain for this workflow")
    comparison = compare_models(
        app,
        local_only=local_only,
        task_hint=task_hint,
        input_chars=input_chars,
        priority=profile.priority,
        check_spending=False,
    )
    eligible = [item for item in comparison["models"] if item["eligible"]]
    if not eligible:
        raise HTTPException(422, "No eligible model is available for this routing profile")
    if profile.mode != "single" and len(eligible) < 2:
        raise HTTPException(422, "A coordinated profile needs two eligible model connections")
    primary, collaborator, estimate = _choose_plan(
        profile,
        eligible,
        {c["id"]: c for c in registry.list()},
        current_spending(registry),
        registry.preferences().system_prompt,
        input_chars,
    )
    cap = profile.max_estimated_cost_usd
    return {
        "profile": profile.name,
        "mode": profile.mode,
        "priority": profile.priority,
        "calls": calls,
        "max_calls": profile.max_calls,
        "primary_model_id": primary["model_id"],
        "primary_name": primary["name"],
        "collaborator_model_id": collaborator["model_id"] if collaborator else None,
        "collaborator_name": collaborator["name"] if collaborator else None,
        "estimated_cost_usd": str(estimate) if estimate is not None else None,
        "max_estimated_cost_usd": str(cap) if cap is not None else None,
        "input_chars": input_chars,
        "warnings": [
            "Cost is an estimate from entered prices and approximate tokens; "
            "provider billing may differ.",
            "Each planned call can consume quota or credits.",
        ],
    }


@router.get("/routing/preview")
async def preview(
    request: Request,
    profile: str,
    conversation_id: str | None = None,
    input_chars: int = Query(default=0, ge=0, le=50000),
    task_hint: Literal["general", "code", "writing", "analysis"] | None = None,
    local_only: bool = False,
):
    return prepare_profile(
        request.app,
        profile,
        conversation_id,
        "x" * input_chars,
        task_hint,
        local_only,
    )
