# Phase 51 — recover from connection edit conflicts

When a connection changes during editing, Settings lists the changed configuration fields and keeps your unsaved form open. Choose Discard my edits and load saved settings to start again from the saved revision.

This action replaces the form contents, including any newly typed key. Closing the dialog also leaves the saved connection untouched. A subsequent save checks the loaded revision again. GET /api/v1/models/{id} returns the current public configuration and its revision.
