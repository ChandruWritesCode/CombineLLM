# Phase 52 — protect in-progress OpenRouter logins

An OpenRouter login stops if its saved connection changes before sign-in finishes. A late callback can no longer overwrite a newer key or report success for a deleted connection.

If Settings reports a failed login, review the saved connection and start again. The backend checks the original revision before exchanging the code and again inside the SQLite transaction that saves the encrypted credential. A failed callback consumes the login session. A key issued remotely during a concurrent edit may still exist at OpenRouter.
