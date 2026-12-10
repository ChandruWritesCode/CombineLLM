# Phase 24 — automatic workspace routing

Enable Automatic in Settings → Workspace defaults to let each saved chat choose a model per turn. A manual selection in chat overrides the default for one message.

Open Model & routing to preview the primary model, estimated cost, planned calls and available fallback order. The preview runs locally without contacting a provider. Automatic infers simple task hints from the message and ranks enabled models using configured task tags, context limits, local outcomes, observed quota signals, prices and remaining limits. Unknown prices stay unknown. Local endpoints only restricts the entire route.

For a single-model answer, Automatic can try up to three eligible backup models on retryable failures before any answer text appears. Each attempt sends conversation context and can use credits. Models excluded from fallback in Settings are skipped as backups. Expand Response details below the answer to inspect attempts, costs and reported tokens.

Enable Allow multi-model answers to use draft, review and revision for messages asking for review, critique, proofreading or a double-check. Two eligible models and capacity for three calls are required. Otherwise Automatic uses a single model. Coordinated workflows do not retry across models.

For API clients, a saved conversation turn containing only content follows the workspace default. Pass automatic true to opt in for one turn or select a model explicitly to override. POST /api/v1/routing/automatic/preview takes content, optional conversation_id and local_only. Existing named routing profiles and the one-call auto_select API retain their behavior.
