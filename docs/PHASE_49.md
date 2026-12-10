# Phase 49 — safe connection status updates

Enable or disable a saved model directly from its card. The action updates only its enabled flag, even when the list was opened before a later edit to the connection.

API clients can PATCH /api/v1/models/{id} with an enabled boolean. Repeating the same value is safe. A removed connection returns 404. Use the full edit form to change other fields.
