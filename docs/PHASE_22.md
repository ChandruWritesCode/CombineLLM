# Phase 22 — provider model discovery

Browse a saved provider’s model list from Settings and use a returned ID in chat.

Choose **Browse provider models** on a connection. Filter its list by name or ID and inspect any token limits the provider reports. **Edit existing connection** opens a draft for review. **Add connection** creates another selectable model with a copy of the saved credential and connection options. Prices, character limits and task labels start empty for the new model. Future credential changes apply separately to each connection.

Discovery contacts the saved endpoint without sending a prompt. A directory listing alone cannot establish whether generation is available on your plan. If the endpoint lacks a model list, enter the model ID in Edit.
