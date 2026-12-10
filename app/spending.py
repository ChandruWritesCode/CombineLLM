"""Monthly estimated spend ceilings and per-attempt reservations in local SQLite."""

import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal


def request_reservation(request, input_price, output_price):
    # Byte length and a per-message allowance approximate input tokenization.
    # Use the actual request after system-prompt and output-limit selection.
    input_units = len((request.system or "").encode("utf-8"))
    input_units += sum(len(message.content.encode("utf-8")) for message in request.messages)
    input_units += 32 * (1 + len(request.messages))
    return estimated_charge(input_units, request.max_output_tokens, input_price, output_price)


def estimated_charge(input_units, output_units, input_price, output_price):
    if input_price is None or output_price is None:
        return None
    return (
        Decimal(str(input_price)) * input_units + Decimal(str(output_price)) * output_units
    ) / Decimal(1_000_000)


@dataclass
class Totals:
    settled: Decimal = Decimal(0)
    reserved: Decimal = Decimal(0)
    unpriced: int = 0

    def record(self, settled, reserved):
        if settled is not None:
            self.settled += Decimal(settled)
        elif reserved is not None:
            self.reserved += Decimal(reserved)
        else:
            self.unpriced += 1

    def report(self, limit):
        available = None
        if limit is not None and not self.unpriced:
            available = max(Decimal(0), Decimal(str(limit)) - self.settled - self.reserved)
        return {
            "limit_usd": str(limit) if limit is not None else None,
            "settled_usd": str(self.settled),
            "reserved_usd": str(self.reserved),
            "unpriced_requests": self.unpriced,
            "remaining_usd": str(available) if available is not None else None,
        }


def _totals(db, month):
    workspace = Totals()
    models = defaultdict(Totals)
    rows = db.execute(
        """SELECT u.model_id, u.estimated_cost_usd, p.value AS reservation
           FROM usage_events u LEFT JOIN preferences p ON p.key = 'spend:' || u.id
           WHERE u.started_at >= ? AND u.started_at < date(?, '+1 month')
           AND u.status != 'skipped'""",
        (month + "-01", month + "-01"),
    )
    for model_id, settled, reserved in rows:
        workspace.record(settled, reserved)
        models[model_id].record(settled, reserved)
    return workspace, models


def _limit(row):
    if row:
        return json.loads(row[0]).get("monthly_spend_limit_usd")
    return None


def reserve(db, event_id, month, model_id, amount):
    """Apply current settings and reserve inside the usage insert's write transaction."""
    workspace_limit = _limit(
        db.execute("SELECT value FROM preferences WHERE key='workspace'").fetchone()
    )
    model_limit = _limit(
        db.execute("SELECT config FROM model_connections WHERE id=?", (model_id,)).fetchone()
    )
    if workspace_limit is not None or model_limit is not None:
        if amount is None:
            return "Set input and output prices for this model to use a monthly spend limit."
        workspace, models = _totals(db, month)
        for label, limit, totals in (
            ("Workspace", workspace_limit, workspace),
            ("Model", model_limit, models[model_id]),
        ):
            if limit is None:
                continue
            if totals.unpriced:
                return f"{label} monthly spend is unknown for earlier attempts without a price."
            if totals.settled + totals.reserved + amount > Decimal(str(limit)):
                return f"{label} monthly estimated spend limit would be exceeded."

    # Even when limits are disabled, retain an in-flight estimate for settings
    # enabled during this call. Missing reported usage retains the reservation.
    if amount is not None:
        db.execute("INSERT INTO preferences VALUES (?, ?)", ("spend:" + event_id, str(amount)))
    return None


def current_spending(registry, clock=None):
    month = (clock or datetime.now(UTC)).strftime("%Y-%m")
    with registry.store.connect() as db:
        db.execute("BEGIN")
        workspace, models = _totals(db, month)
        workspace_limit = _limit(
            db.execute("SELECT value FROM preferences WHERE key='workspace'").fetchone()
        )
        connections = db.execute("SELECT id, config FROM model_connections ORDER BY created_at,id")
        reports = []
        for connection_id, config_json in connections:
            config = json.loads(config_json)
            reports.append(
                {
                    "model_id": connection_id,
                    "name": config["name"],
                    **models[connection_id].report(config.get("monthly_spend_limit_usd")),
                }
            )
    return {"month_utc": month, "workspace": workspace.report(workspace_limit), "models": reports}
