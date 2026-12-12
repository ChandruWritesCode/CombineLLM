"""Explicit routing profiles and bounded multi-model preflight."""

import re
from decimal import Decimal
from typing import Literal, get_args

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field, StrictBool

from app.connections import RoutingPriority, RoutingProfile
from app.limits import current_limits
from app.recommendations import MIN_TIMED_COMPLETIONS, compare_models, rank_models
from app.spending import current_spending, estimated_charge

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


def unavailable_reason(comparison):
    reasons = sorted({reason for m in comparison["models"] for reason in m["blocked_reasons"]})
    return ". ".join(reasons) or "Enable a model in Settings to use automatic routing."


def timing_evidence(model):
    count = model["timed_completions"]
    if count < MIN_TIMED_COMPLETIONS:
        return (
            f"{model['name']} has {count} of the {MIN_TIMED_COMPLETIONS} timed completions "
            "needed to rank it by speed."
        )
    seconds = model["median_duration_ms"] / 1000
    return f"{model['name']} had a median of {seconds:g} s across {count} timed completions."


def load_evidence(model):
    count = model["attempts_24h"]
    group = model["group_attempts_24h"]
    shared = f", {group} across its quota group" if group is not None else ""
    return (
        f"Least used · {model['name']} had {count} attempt{'s' if count != 1 else ''}"
        f" in the last 24 hours{shared}."
    )


def prepare_profile(app, name, conversation_id, content, task_hint=None, local_only=False):
    registry = app.state.connections
    profile = name if isinstance(name, RoutingProfile) else find_profile(registry, name)
    return _profile_plans(
        app, profile, [profile.priority], conversation_id, content, task_hint, local_only
    )[0]


def _profile_plans(app, profile, priorities, conversation_id, content, task_hint, local_only):
    registry = app.state.connections
    if conversation_id:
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
        raise HTTPException(422, unavailable_reason(comparison))
    if profile.mode != "single" and len(eligible) < 2:
        raise HTTPException(422, "A coordinated profile needs two eligible model connections")
    configs = {c["id"]: c for c in registry.list()}
    spending = current_spending(registry)
    prompt = registry.preferences().system_prompt
    return [
        _profile_result(
            profile.model_copy(update={"priority": priority}),
            eligible
            if priority == profile.priority
            else rank_models(eligible, priority, task_hint),
            configs,
            spending,
            prompt,
            input_chars,
            task_hint,
        )
        for priority in priorities
    ]


def _profile_result(profile, eligible, configs, spending, prompt, input_chars, task_hint):
    calls = len(STAGES[profile.mode])
    primary, collaborator, estimate = _choose_plan(
        profile, eligible, configs, spending, prompt, input_chars
    )
    cap = profile.max_estimated_cost_usd
    reason = f"Profile {profile.name} selected {calls} calls for {task_hint or 'general use'}."
    if profile.priority in {"fastest_observed", "least_used"}:
        evidence = timing_evidence if profile.priority == "fastest_observed" else load_evidence
        reason += " " + evidence(primary)
        if collaborator:
            reason += " " + evidence(collaborator)
    return {
        "profile": profile.name,
        "reason": reason,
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


class ComparisonRequest(BaseModel, extra="forbid"):
    content: str = Field(default="", max_length=50000)
    conversation_id: str | None = None
    local_only: StrictBool = False


class AutomaticPreview(ComparisonRequest):
    automatic_priority: RoutingPriority | None = None
    single_only: StrictBool = False
    task_hint: Literal["general", "code", "writing", "analysis"] | None = None


def automatic_plan(
    app,
    conversation_id,
    content,
    local_only,
    *,
    single_only=False,
    task_hint=None,
    automatic_priority=None,
):
    if automatic_priority is not None:
        if single_only or automatic_priority not in get_args(RoutingPriority):
            raise HTTPException(422, "Choose a valid priority for built-in Automatic routing.")
    plan = _automatic_plans(
        app,
        conversation_id,
        content,
        local_only,
        single_only=single_only,
        task_hint=task_hint,
        override=automatic_priority,
    )[0]
    if automatic_priority is not None:
        label = automatic_priority.replace("_", " ")
        plan["reason"] = f"One-message priority: {label}. " + plan["reason"]
    return plan


def _automatic_plans(
    app,
    conversation_id,
    content,
    local_only,
    *,
    single_only=False,
    task_hint=None,
    compare=False,
    override=None,
):
    """Re-rank the same observations for every priority without repeating database reads."""
    registry = app.state.connections
    prefs = registry.preferences()
    priority = "balanced" if single_only else (override or prefs.automatic_priority)
    priorities = [priority]
    if compare:
        priorities.extend(p for p in get_args(RoutingPriority) if p != priority)
    task = None
    for hint, words in (
        ("code", r"code|debug|function|python|javascript|sql"),
        ("writing", r"write|draft|rewrite|essay"),
        ("analysis", r"analyze|analyse|compare|evaluate"),
    ):
        if re.search(r"\b(?:" + words + r")\b", content, re.I):
            task = hint
            break
    if single_only:
        task = task_hint
    wants_review = (
        not single_only
        and prefs.automatic_multi_model
        and re.search(r"\b(review|critique|proofread|double.check)\b", content, re.I)
    )
    if wants_review:
        try:
            plans = _profile_plans(
                app,
                RoutingProfile(name="Automatic", mode="review", max_calls=3, priority=priority),
                priorities,
                conversation_id,
                content,
                task,
                local_only,
            )
        except HTTPException as exc:
            if exc.status_code != 422:
                raise
        else:
            return [
                {
                    **plan,
                    "fallback_ids": [],
                    "reason": "The first model drafts and revises. The second reviews. "
                    + plan["reason"],
                }
                for plan in plans
            ]

    chars = (
        registry.store.context_chars(conversation_id, content) if conversation_id else len(content)
    )
    comparison = compare_models(app, local_only, task, chars, priority=priority)
    eligible = [m for m in comparison["models"] if m["eligible"]]
    if not eligible:
        raise HTTPException(422, unavailable_reason(comparison))
    configs = {c["id"]: c for c in registry.list()}
    limit = 0 if single_only else prefs.automatic_fallback_limit
    return [
        _single_plan(
            eligible if p == priority else rank_models(eligible, p, task), configs, limit, p, task
        )
        for p in priorities
    ]


def _single_plan(eligible, configs, limit, priority, task):
    first = eligible[0]
    backups = [m for m in eligible[1:] if configs[m["model_id"]].get("allow_fallback", True)][
        :limit
    ]
    output_limit = configs[first["model_id"]]["max_output_tokens"]
    estimates = []
    for candidate in [first, *backups]:
        config = configs[candidate["model_id"]]
        # Backups inherit the primary prompt and can reduce its output allowance.
        estimates.append(
            estimated_charge(
                first["required_chars"] + 64,
                min(output_limit, config["max_output_tokens"]),
                config.get("input_price_per_million"),
                config.get("output_price_per_million"),
            )
        )
    estimate = estimates[0]
    chain_estimate = sum(estimates) if None not in estimates else None
    reason = f"Selected {first['name']} for {task or 'general use'}."
    if priority == "fastest_observed":
        reason += " " + timing_evidence(first)
    elif priority == "least_used":
        reason += " " + load_evidence(first)
    else:
        labels = {
            "balanced": "balanced selection",
            "lowest_cost": "entered price",
            "reliable": "recent completion rate",
        }
        reason += f" Routing priority: {labels[priority]}."
    return {
        "priority": priority,
        "mode": "single",
        "calls": 1,
        "primary_model_id": first["model_id"],
        "primary_name": first["name"],
        "collaborator_model_id": None,
        "collaborator_name": None,
        "estimated_cost_usd": str(estimate) if estimate is not None else None,
        "fallback_ids": [m["model_id"] for m in backups],
        "fallback_names": [m["name"] for m in backups],
        "all_attempts_estimated_usd": str(chain_estimate) if chain_estimate is not None else None,
        "reason": reason,
    }


@router.post("/routing/automatic/preview")
async def preview_automatic(body: AutomaticPreview, request: Request):
    return automatic_plan(
        request.app,
        body.conversation_id,
        body.content,
        body.local_only,
        single_only=body.single_only,
        automatic_priority=body.automatic_priority,
        task_hint=body.task_hint,
    )


@router.post("/routing/automatic/compare")
async def compare_priorities(body: ComparisonRequest, request: Request):
    plans = _automatic_plans(
        request.app, body.conversation_id, body.content, body.local_only, compare=True
    )
    return {"default_priority": plans[0]["priority"], "plans": plans}
