# Phase 37 — automatic fallback limits

Set Maximum backups per Automatic reply under Settings → Workspace defaults. Zero sends to the primary model only. One to three allow that many additional eligible connections after retryable failures before any answer text appears.

The default of three preserves existing workspaces. The preview and the actual send apply the same limit. Named coordinated workflows and manually ordered fallback retain their own settings. API clients can set automatic_fallback_limit to an integer from zero through three.
