# Changelog

## Phase 55 — choose a routing priority for one message

Select **Use for this message** in the routing comparison to try another priority without changing Settings. The choice appears in the collapsed routing bar and clears after an accepted send, a chat switch or a change of routing mode.

## Phase 54 — compare automatic routes before sending

In chat, expand **Model & routing**, enable built-in Automatic and choose **Compare routing priorities**. See which models, review calls, backup order and estimated costs each priority would use for your draft.

## Phase 53 — least-used routing

Choose **Least used** in Settings for Automatic or a saved routing profile. CombineLLM favors quieter quota groups and shows recent attempt counts in the chat preview.

## Phase 52 — protect in-progress OpenRouter logins

An OpenRouter login stops if its saved connection changes before sign-in finishes. A late callback can no longer overwrite a newer key or report success for a deleted connection.

## Phase 51 — recover from connection edit conflicts

When a connection changes during editing, Settings lists the changed configuration fields and keeps your unsaved form open. Choose Discard my edits and load saved settings to start again from the saved revision.

## Phase 50 — conflict-aware connection edits

Settings checks that a model connection still matches the version you opened before saving a full edit. If another tab changes it, the editor keeps your input and reports a conflict.

## Phase 49 — safe connection status updates

Enable or disable a saved model directly from its card. The action updates only its enabled flag, even when the list was opened before a later edit to the connection.

## Phase 48 — connection usage shortcuts

Choose View usage on a saved model connection to open its filtered report. From the By model table, Edit connection opens that connection in Settings.

## Phase 47 — find saved model connections

In Settings, search your saved connections by display name, provider kind, model ID or task tag. Combine the search with Enabled or Disabled to narrow the list.

## Phase 46 — open a day’s requests

Select a date in Daily usage (UTC) to open its recent requests. Use browser Back to return to your original report.

## Phase 45 — daily usage totals

Expand Daily usage (UTC) to compare activity across days for the applied date, model, attempt type and outcome filters.

## Phase 44 — UTC reporting shortcuts

Choose Today, Last 7 days, or Month to date on Usage statistics to apply an inclusive UTC date range with the current model, attempt type, and outcome filters.

## Phase 43 — bookmarkable usage filters

Apply filters on Usage statistics, then bookmark the page to return to the same report. Clear filters returns to the full report and removes the filter values from the address.

## Phase 42 — related attempt history

In Recent requests, choose View attempt to inspect the complete recorded group, ordered from first to last. The selected attempt is labeled in the dialog.

## Phase 41 — usage outcomes and error counts

Choose an outcome on Usage statistics to isolate failed, skipped, cancelled, interrupted, running or completed attempts.

## Phase 40 — usage by attempt type

Filter Usage statistics and its CSV export to primary chat attempts, backups, coordinated steps or connection tests.

## Phase 39 — fallback outcomes in chat

After a backup delivers an answer, the collapsed Response details row names the connection and its backup position. Expand the row to inspect the primary and each subsequent attempt.

## Phase 38 — fallback cost preview

Open Model & routing with built-in Automatic enabled to see the primary estimate and the combined estimate if every listed backup runs.

## Phase 37 — automatic fallback limits

Set Maximum backups per Automatic reply under Settings → Workspace defaults. Zero sends to the primary model only. One to three allow that many additional eligible connections after retryable failures before any answer text appears.

## Phase 36 — workspace automatic routing priorities

Choose the priority for built-in Automatic routing in Settings → Workspace defaults. Options are Balanced, Lowest entered price, Recent completion rate and Fastest observed completion.

## Phase 35 — timing evidence in chat

Speed-based routing profiles now show the selected models’ observed median durations and sample counts in the chat preview and in Response details.

## Phase 34 — speed-aware routing profiles

Choose Fastest observed completion in a saved routing profile to prefer models with shorter median completion times.

## Phase 33 — observed model response times

Open Compare my models to see each connection’s median completion time and how many timed calls contributed.

## Phase 32 — search by message author

Type a search term, then choose My messages or Model answers to narrow the results.

## Phase 31 — return from search to your draft

Press Escape in conversation search to clear the query. Press Escape with an empty search field to return to the composer.

## Phase 30 — conversation search shortcut

Press **Ctrl+K** (Mac: **⌘K**) to focus conversation search and select the current query.

## Phase 29 — open the matching message

Select a sidebar search result with an excerpt to move directly to that saved message. A visible focus outline marks the destination.

## Phase 28 — search result excerpts

Search results now show a short excerpt from the earliest saved message containing your search text. The label identifies who wrote it.

## Phase 27 — pinned conversations

Pin frequently used conversations above the rest of the chat list and search results.

## Phase 26 — conversation search

Find a saved chat by searching its title or message text in the sidebar.

## Phase 25 — conversation drafts

Keep an unfinished message with its conversation as you move between chats, visit Settings, or reload the page in the same browser tab.

## Phase 24 — automatic workspace routing

Enable Automatic in Settings → Workspace defaults to let each saved chat choose a model per turn. A manual selection in chat overrides the default for one message.

## Phase 23 — monthly spending controls

Set optional monthly USD ceilings for the workspace or a saved model. Routing profiles also check whether the selected combination can fit the remaining calls and estimated cost.

## Phase 22 — provider model discovery

Browse a saved provider’s model list from Settings and use a returned ID in chat.

## Phase 21 — formatted chat and mobile layout

- Rendered assistant Markdown with headings, lists, tables, quotes, links, and
  copyable code blocks using a locally bundled parser.
- Kept raw HTML inactive, blocked script links, and displayed image alt text
  without fetching remote images.
- Refreshed chat with right-aligned user bubbles, an open assistant reading
  surface, a compact composer, and a mobile Chats & pages menu.
- Added per-answer source view and Copy actions plus a jump-to-latest control.
- Moved conversation actions into a compact menu on narrow screens.

## Phase 20 — compact routing and profiles

- Folded chat model and routing controls into a compact section that remembers
  its open state in the browser.
- Added up to eight saved routing profiles with explicit one, three, or four-call
  workflows, routing priority, and optional estimated-cost preflight limits.
- Added a read-only chat preview and recorded automatic profile selection on answers.
- Displayed sanitized last-seen provider quota headers in Usage and flagged recent
  reported request exhaustion in model comparison. Signals remain advisory.

## Phase 19 — release readiness

- Added a local Settings status panel and a read-only diagnostics endpoint.
- Added backup verification and restore-to-new-path tooling that checks SQLite
  integrity and matching credential keys without replacing live data.
- Expanded setup and recovery guidance, including Docker backup copies and safe
  restore steps.

## Phase 18 — collaboration clarity

- Saved bounded intermediate results for coordinated answers and displayed them
  with each step's status, token count, and estimated cost in chat.
- Added schema 8 for local step storage while preserving existing conversations.
- Kept intermediate results out of the portable JSON transcript; database backups
  include them because they are private conversation data.

## Phase 17 — task-aware routing

- Added optional task focus to automatic model choice and the comparison panel.
- Preferred matching user-entered task labels and excluded known insufficient
  context limits while keeping budget, cooldown and request-ceiling safeguards.
- Rechecked full saved conversation context when sending; retained one provider
  call and recorded the selection explanation on the answer.

## Phase 16 — model capability hints

- Added manually entered context limits and task-strength labels to model settings.
- Displayed the hints on model cards and validated them in the API.
- Kept unknown context limits explicit; these fields do not claim provider verification.

## Phase 15 — conversation portability

- Added JSON and readable text exports for saved conversations.
- Added validated JSON import that creates a new chat without copying credentials,
  model connections or usage ledger entries.
- Preserved message text, completion status, model labels and timestamps; rejected
  active exports and malformed archives.

## Phase 14 — local request ceilings

- Added optional monthly workspace and per-model request ceilings in Settings.
- Reserved an attempt slot atomically before provider calls, including concurrent requests.
- Recorded blocked calls as skipped without counting them as unknown token or cost usage.
- Added a Usage summary and excluded capped models from suggestions and automatic choice.

## Phase 13 — guarded automatic selection

- Added an opt-in one-message automatic model choice in saved chat.
- Rechecked the Phase 12 ranking at send time and recorded the chosen model and reason.
- Rejected conflicting fallback/coordination choices and unavailable candidates before sending.
- Made exactly one provider request per automatic turn; no automatic retries or hidden fallback.

## Phase 12 — usage-aware model suggestions

- Added a read-only Compare my models panel in chat with an explicit Choose action.
- Explained manual price estimates, recent observed outcomes, advisory budgets,
  cooldowns, and local-only exclusions for each configured model.
- Kept provider quota and live availability unknown unless a real request proves an outcome.

## Phase 11 — appearance themes

- Added Violet, Ocean, Ember, Daylight, and System theme choices in Settings.
- Saved the choice in this browser and applied it across all four pages before styles load.
- Kept the original vibrant theme as the default, with readable light and dark palettes.

## Phase 10 — coordinated model workflows

- Added opt-in draft/review/revision and two-subtask synthesis in saved chat.
- Recorded each step in the existing usage ledger, with per-answer cost estimates.
- Added progress stages, answer ratings with a Usage summary, bounded calls, and cancellation handling.
- Kept manual model selection and ordered fallback as separate options.

## Phase 9 — interface and usability refresh

- Added a vibrant violet, aqua, and coral palette across chat and management pages.
- Improved navigation, responsive cards and forms, focus visibility, and skip links.
- Added subtle motion with reduced-motion support and a Copy response action.
- Moved coordinated models to Phase 10; theme choices remain future work.

## Phase 8 — provider discovery and guided setup

- Added Find a model with nine dated provider guides and prefilled connection forms.
- Distinguished recurring offers, evaluations, trials, conditional access and local inference.
- Added official signup/source links, explicit optional testing and outdated-offer exclusions.
- Kept keys in the encrypted registry and preserved defaults/fallback settings.
- Moved coordinated models to Phase 9. No guarantee of exhaustive coverage or free eligibility.


## Phase 7 — shared cooldowns and routing controls

- Added persistent Retry-After cooldowns shared by user-defined usage groups.
- Added fallback permission and local-endpoint-only request restrictions.
- Added attempt details in saved chats, group usage totals and skipped attempt counts.
- Improved sanitized diagnostics; schema 5 preserves earlier history and costs.
- Budgets remain advisory; no quota inference or automatic task coordination.


## Phase 6 — opt-in ordered fallback

- Added a saved order of up to three fallback connections and an explicit chat toggle.
- Limited fallback to transient failures before answer text, with four total attempts
  and a 120-second overall deadline; cancellation never starts another attempt.
- Preserved the selected primary while attributing answers to the actual model.
- Added attempt group/number tracking in usage and CSV; schema 4 preserves prior data.
- Retained manual defaults and advisory budgets. Cloud availability remains unverified.


## Phase 5 — manual budgets and cost estimates

- Added optional user-entered USD input/output rates and per-request price snapshots.
- Added workspace and per-model monthly UTC budgets with configurable warning thresholds.
- Showed costs, unknown-cost counts and budget status in Usage, CSV and chat warnings.
- Kept historical costs unchanged when prices change; schema 3 preserves old usage
  as unknown-cost instead of inventing historical rates.
- Budgets are advisory only; no requests are blocked and no models are switched.
- Tested with simulated providers; these estimates are not verified provider bills.


## Phase 4 — model connections, settings and usage

- Added multiple named model connections and explicit selection per chat.
- Added Gemini, OpenAI-compatible, Anthropic, OpenRouter and Ollama text adapters.
- Added Settings and Usage pages, UTC filters and CSV export.
- Encrypted saved credentials and added official OpenRouter PKCE account connection.
- Migrated SQLite to schema 2 while preserving chats; backups now include the key file.
- Imported existing environment Gemini credentials once; future changes use Settings.
- No automatic routing or fallback. Provider tests are simulated; live cloud generation
  and live OpenRouter login have not been verified for this release.


## 0.3.0 — Phase 3

- Added a responsive local chat workspace at `/` with saved conversation navigation.
- Added SQLite persistence, schema version 1, crash recovery, and Docker storage.
- Added create/read/rename/delete APIs and persistent response snapshot streaming.
- Added explicit response cancellation and prompt reuse after provider failures.
- Retained partial failed answers and excluded failed turns from future model context.
- Moved service metadata from `/` to `/api/v1`; retained the stateless chat endpoint.
- Added backup utility, operations/architecture guides, and phase-based Git history.
- Known limits: single process, no authentication, no rich Markdown, no budget
  enforcement or fallback; current cloud availability is not guaranteed.

## 0.2.0 — Phase 2

- Added the official Gemini REST adapter and extensible provider interface.
- Added stateless text chat, optional SSE, request validation, and token metadata.
- Added sanitized errors, timeouts, cancellation cleanup, and simulated adapter tests.
- Live tests encountered retired-model and high-demand errors; listing a model alone
  was insufficient to confirm successful generation for the configured account.

## 0.1.0 — Phase 1

- Added FastAPI health/service endpoints, environment configuration, and API docs.
- Added Docker Compose, a non-root container, locked dependencies, and VS Code debugging.
- Added initial tests and the project roadmap.
