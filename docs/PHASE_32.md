# Phase 32 — search by message author

Type a search term, then choose My messages or Model answers to narrow the results.

A filtered result opens the first matching message by the selected author. Choose Titles and all messages to include title matches again. Clearing the search resets the filter.

POST /api/v1/conversations/search accepts the optional role field user or assistant. With an empty query the endpoint returns the ordinary conversation list.
