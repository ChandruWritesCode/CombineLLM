# Phase 55 — choose a routing priority for one message

Select **Use for this message** in the routing comparison to try another priority without changing Settings. The choice appears in the collapsed routing bar and clears after an accepted send, a chat switch or a change of routing mode.

Select **Restore workspace priority** to cancel before sending. The preview and send both check the chosen priority against current eligibility, spending limits and local-only mode. A cooldown can change which model answers. The selection reason records the one-message choice. If the request is rejected before acceptance, you can correct it and retry.

For a saved chat, send `automatic: true` with `automatic_priority` set to `balanced`, `lowest_cost`, `reliable`, `fastest_observed` or `least_used`. The Automatic preview accepts the same priority. Omit the priority to follow Settings. Named profiles, manual routing and one-call mode cannot be combined with this override.
