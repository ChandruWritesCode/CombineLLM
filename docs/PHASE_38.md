# Phase 38 — fallback cost preview

Open Model & routing with built-in Automatic enabled to see the primary estimate and the combined estimate if every listed backup runs.

The combined figure uses each connection’s entered prices, the primary prompt size estimate, and the smaller of the primary and backup output limits. Any unpriced attempt makes the combined figure unknown. Typically a successful primary or early backup ends the chain. Actual charges depend on provider usage and billing. Previewing a route is local and uses no provider quota.

Single-model automatic previews expose all_attempts_estimated_usd as a decimal string or null. Each outgoing attempt still checks active local ceilings before sending.
