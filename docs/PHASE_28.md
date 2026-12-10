# Phase 28 — search result excerpts

Search results now show a short excerpt from the earliest saved message containing your search text. The label identifies who wrote it.

Search from the chat sidebar on desktop or from Chats & pages on mobile. A title-only match shows just the conversation title. Pin order and literal, case-insensitive matching still apply. Excerpts preserve the original spelling and display as plain text.

For a nonempty query, POST /api/v1/conversations/search adds a match field to each result. A message hit contains message_id, role and excerpt. A title-only hit returns null. The unfiltered conversation list keeps its existing format.
