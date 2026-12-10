# Phase 27 — pinned conversations

Pin frequently used conversations above the rest of the chat list and search results.

Open a conversation and choose Pin chat in its header. On mobile, open the conversation actions menu first. A star marks the conversation in the sidebar. Choose Unpin chat to return it to ordinary chronological ordering. Within each group, the most recently updated chats appear first.

Pins live in the local workspace database and survive browser and backend restarts. Pinning leaves the conversation timestamp alone. Deleting the conversation removes its pin. Transcript exports omit this workspace preference. PUT /api/v1/conversations/{id}/pin accepts a boolean pinned field; sending the same value twice is safe.
