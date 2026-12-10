# Phase 50 — conflict-aware connection edits

Settings checks that a model connection still matches the version you opened before saving a full edit. If another tab changes it, the editor keeps your input and reports a conflict.

Configuration, saved credential and status changes participate in this check. Validation and saving use a single SQLite transaction. API clients can request GET /api/v1/models?with_revision=true and pass the returned revision as expected_revision on PUT /api/v1/models/{id}. Conflicts return 409 and deleted connections return 404. Existing clients can continue to make unconditional updates.
