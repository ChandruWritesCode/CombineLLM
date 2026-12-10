# Phase 26 — conversation search

Find a saved chat by searching its title or message text in the sidebar.

On mobile, open Chats & pages. Type part of a title, question, or response into Search titles and messages. Matching chats appear in order of recent activity. Open a match to resume the chat, or clear the search field to see all chats. Switching the filter preserves your current conversation and draft.

Search uses case-insensitive literal substring matching in local SQLite, including Unicode case folding. It searches saved transcripts, including imports. Unsent tab drafts are outside the search. POST /api/v1/conversations/search accepts a query up to 200 characters and returns matching conversation summaries.
