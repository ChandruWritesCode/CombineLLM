# Phase 53 — least-used routing

Choose **Least used** in Settings for Automatic or a saved routing profile. CombineLLM favors quieter quota groups and shows recent attempt counts in the chat preview.

## How the priority works

The rolling 24-hour window counts local attempts, including failures, cancellations and calls in progress. Connection tests and skipped calls are excluded. Each attempt stays with the usage group recorded when the request started. An ungrouped connection uses its own count. Within a group, fewer individual attempts win.

Eligibility, quota warnings, budget warnings and poor completion history take precedence. Task labels, entered rates and the usual tie breakers still apply. This setting can choose a more expensive model. Keep spending limits enabled where needed. Manual selection and one-call balanced selection are unchanged.

This adapts the [OmniRoute least-used strategy](https://github.com/cheaper-inference/OmniRoute/blob/release/v3.8.56/docs/guides/USER_GUIDE.md) to local usage records. Counts cannot measure traffic outside this installation or reserve a position for concurrent requests.
