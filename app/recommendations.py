"""Read-only model suggestions from local observations and user-entered rates."""

from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from math import ceil
from statistics import median
from typing import Literal

from fastapi import APIRouter, Query, Request

from app.costs import current_budgets
from app.limits import current_limits
from app.policies import is_local, remaining
from app.quota import observed as observed_quota
from app.spending import current_spending, estimated_charge

router = APIRouter(prefix="/api/v1", tags=["recommendations"])


MIN_TIMED_COMPLETIONS = 3


def _observations(store, model_id):
    with store.connect() as db:
        rows = db.execute(
            "SELECT status,duration_ms FROM usage_events WHERE model_id=? "
            "AND source!='connection_test' AND status IN ('complete','failed') "
            "ORDER BY started_at DESC LIMIT 20",
            (model_id,),
        ).fetchall()
    completed = sum(row["status"] == "complete" for row in rows)
    durations = [
        row["duration_ms"]
        for row in rows
        if row["status"] == "complete"
        and row["duration_ms"] is not None
        and row["duration_ms"] >= 0
    ]
    return {
        "observed_requests": len(rows),
        "completed": completed,
        "failed": len(rows) - completed,
        "timed_completions": len(durations),
        "median_duration_ms": median(durations) if durations else None,
    }


def _recent_load(store):
    """Count attempted calls, including running ones, in their original quota groups."""
    now = datetime.now(UTC)
    by_model, by_group = Counter(), Counter()
    with store.connect() as db:
        rows = db.execute(
            "SELECT model_id,usage_group,count(*) FROM usage_events "
            "WHERE started_at >= ? AND started_at <= ? "
            "AND source != 'connection_test' AND status != 'skipped' "
            "GROUP BY model_id,usage_group",
            ((now - timedelta(hours=24)).isoformat(), now.isoformat()),
        )
        for model_id, group, count in rows:
            by_model[model_id] += count
            if group:
                by_group[group] += count
    return by_model, by_group


def _price(config):
    input_rate = config.get("input_price_per_million")
    output_rate = config.get("output_price_per_million")
    if input_rate is None or output_rate is None:
        return None
    # One thousand input plus one thousand output tokens, using manual rates.
    return (Decimal(str(input_rate)) + Decimal(str(output_rate))) / Decimal(1000)


def compare_models(
    app, local_only=False, task_hint=None, input_chars=0, priority="balanced", check_spending=True
):
    registry = app.state.connections
    workspace_prompt = registry.preferences().system_prompt
    budgets = current_budgets(registry)
    budget_by_id = {item["model_id"]: item for item in budgets["models"]}
    limits = current_limits(registry)
    limit_by_id = {item["model_id"]: item for item in limits["models"]}
    quota_by_id = {item["model_id"]: item["signal"] for item in observed_quota(registry)}
    spending = current_spending(registry) if check_spending else None
    model_spend = {m["model_id"]: m for m in spending["models"]} if spending else {}
    by_model, by_group = _recent_load(registry.store)
    items = []
    for config in registry.list():
        model_id = config["id"]
        local = is_local(config)
        pool = (
            "group:" + config["usage_group"] if config.get("usage_group") else "model:" + model_id
        )
        cooldown = ceil(remaining(registry.store, pool))
        budget = budget_by_id[model_id]
        model_limit = limit_by_id[model_id]
        observed = _observations(registry.store, model_id)
        price = _price(config)
        tags = config.get("task_tags", [])
        context_limit = config.get("context_limit_chars")
        required_chars = input_chars + len(config.get("system_prompt") or workspace_prompt)
        context_too_small = context_limit is not None and required_chars > context_limit
        quota = quota_by_id.get(model_id)
        quota_warning = bool(
            quota
            and quota.get("remaining_requests") == 0
            and quota.get("requests_reset_at")
            and quota["requests_reset_at"] > datetime.now(UTC).isoformat()
            and quota.get("observed_at")
            and quota["observed_at"] > (datetime.now(UTC) - timedelta(days=1)).isoformat()
        )
        reasons = []
        if not config["enabled"]:
            reasons.append("Disabled in Settings")
        if local_only and not local:
            reasons.append("Excluded by local-only mode")
        if cooldown:
            reasons.append(f"Shared cooldown: about {cooldown}s remaining")
        if limits["workspace"]["reached"]:
            reasons.append("Workspace monthly request ceiling reached")
        if model_limit["reached"]:
            reasons.append("Model monthly request ceiling reached")
        blockers = reasons.copy()
        if budget["status"] in {"warning", "exceeded"}:
            reasons.append(f"Manual budget {budget['status']}")
        if budget["unknown_cost_requests"]:
            reasons.append("Monthly cost estimate is incomplete")
        if price is None:
            reasons.append("Configured price is unknown")
        if not observed["observed_requests"]:
            reasons.append("No recent chat outcomes recorded")
        if quota_warning:
            reasons.append("Provider reported no requests remaining until its reset (advisory)")
        if task_hint:
            if task_hint in tags:
                reasons.append(f"User-labeled strength: {task_hint}")
            else:
                reasons.append(f"No user-labeled {task_hint} strength")
        if context_too_small:
            blockers.append(f"User-entered context limit below {required_chars} characters")
            reasons.append(blockers[-1])
        elif input_chars and context_limit is None:
            reasons.append("Context limit is unknown")
        spend_blocked = False
        if spending:
            expected = estimated_charge(
                required_chars + 64,
                config["max_output_tokens"],
                config.get("input_price_per_million"),
                config.get("output_price_per_million"),
            )
            for scope in (spending["workspace"], model_spend[model_id]):
                if scope["limit_usd"] is not None and (
                    expected is None
                    or scope["remaining_usd"] is None
                    or expected > Decimal(scope["remaining_usd"])
                ):
                    spend_blocked = True
                    reason = (
                        "Enter model prices in Settings to use a spending ceiling"
                        if expected is None
                        else "Monthly spend is unknown for earlier attempts"
                        if scope["remaining_usd"] is None
                        else "Current estimated spend ceiling cannot cover this request"
                    )
                    blockers.append(reason)
                    reasons.append(reason)
                    break
        eligible = (
            not spend_blocked
            and config["enabled"]
            and (not local_only or local)
            and cooldown == 0
            and not limits["workspace"]["reached"]
            and not model_limit["reached"]
            and not context_too_small
        )
        group = config.get("usage_group")
        items.append(
            {
                "model_id": model_id,
                "name": config["name"],
                "model": config["model"],
                "local": local,
                "task_tags": tags,
                "context_limit_chars": context_limit,
                "required_chars": required_chars,
                "quota_warning": quota_warning,
                "eligible": eligible,
                "blocked_reasons": blockers,
                "cooldown_seconds": cooldown,
                "budget_status": budget["status"],
                "request_limit": model_limit["limit"],
                "request_remaining": model_limit["remaining"],
                "cost_per_1k_each_usd": str(price) if price is not None else None,
                "attempts_24h": by_model[model_id],
                "group_attempts_24h": by_group[group] if group else None,
                **observed,
                "reasons": reasons,
            }
        )

    items = rank_models(items, priority, task_hint)
    suggestion = next((item["model_id"] for item in items if item["eligible"]), None)
    return {
        "suggested_model_id": suggestion,
        "task_hint": task_hint,
        "input_chars": input_chars,
        "models": items,
        "scope": (
            "Read-only suggestion from configured prices, local request outcomes, "
            "manual budgets, task labels, context hints, and cooldowns. "
            "Provider quota signals are advisory observations from prior responses, "
            "not live balances. "
            "It does not know live availability or answer quality. "
            "Selection is manual unless you explicitly enable automatic choice."
        ),
    }


def rank_models(items, priority, task_hint):
    def ranking(item):
        observed = item["observed_requests"]
        completion_rate = item["completed"] / observed if observed else 0
        poor_history = observed >= 3 and completion_rate < 0.5
        budget_rank = {"exceeded": 2, "warning": 1}.get(item["budget_status"], 0)
        price = item["cost_per_1k_each_usd"]
        common = (
            not item["eligible"],
            item["quota_warning"],
            budget_rank,
        )
        match = bool(task_hint and task_hint not in item["task_tags"])
        cost = (price is None, Decimal(price) if price is not None else Decimal(0))
        if priority == "lowest_cost":
            return (*common, *cost, poor_history, match, -completion_rate, item["name"].casefold())
        if priority == "reliable":
            return (*common, poor_history, -completion_rate, match, *cost, item["name"].casefold())
        load = ()
        if priority == "least_used":
            group = item["group_attempts_24h"]
            count = item["attempts_24h"]
            load = (group if group is not None else count, count)
        speed = ()
        if priority == "fastest_observed":
            measured = item["timed_completions"] >= MIN_TIMED_COMPLETIONS
            speed = (not measured, item["median_duration_ms"] if measured else 0)
        return (
            *common,
            poor_history,
            *load,
            match,
            *speed,
            *cost,
            -completion_rate,
            item["name"].casefold(),
        )

    return sorted(items, key=ranking)


@router.get("/recommendations")
async def recommendations(
    request: Request,
    local_only: bool = False,
    task_hint: Literal["general", "code", "writing", "analysis"] | None = None,
    input_chars: int = Query(default=0, ge=0, le=100000),
):
    return compare_models(request.app, local_only, task_hint, input_chars)
