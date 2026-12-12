# CombineLLM

A local, self-hosted chat workspace that will bring multiple LLM providers together.
**Current release: Phase 55 — choose a routing priority for one message.**

Select **Use for this message** in the routing comparison to try another priority without changing Settings. The choice appears in the collapsed routing bar and clears after an accepted send, a chat switch or a change of routing mode. [Phase 55 guide](docs/PHASE_55.md).

In chat, expand **Model & routing**, enable built-in Automatic and choose **Compare routing priorities**. See which models, review calls, backup order and estimated costs each priority would use for your draft. [Phase 54 guide](docs/PHASE_54.md).

Choose **Least used** in Settings for Automatic or a saved routing profile. CombineLLM favors quieter quota groups and shows recent attempt counts in the chat preview. [Phase 53 guide](docs/PHASE_53.md).

An OpenRouter login stops if its saved connection changes before sign-in finishes. A late callback can no longer overwrite a newer key or report success for a deleted connection. [Phase 52 guide](docs/PHASE_52.md).

When a connection changes during editing, Settings lists the changed configuration fields and keeps your unsaved form open. Choose Discard my edits and load saved settings to start again from the saved revision. [Phase 51 guide](docs/PHASE_51.md).
Settings checks that a model connection still matches the version you opened before saving a full edit. If another tab changes it, the editor keeps your input and reports a conflict. [Phase 50 guide](docs/PHASE_50.md).
Enable or disable a saved model directly from its card. The action updates only its enabled flag, even when the list was opened before a later edit to the connection. [Phase 49 guide](docs/PHASE_49.md).
Choose View usage on a saved model connection to open its filtered report. From the By model table, Edit connection opens that connection in Settings. [Phase 48 guide](docs/PHASE_48.md).
In Settings, search your saved connections by display name, provider kind, model ID or task tag. Combine the search with Enabled or Disabled to narrow the list. [Phase 47 guide](docs/PHASE_47.md).
Select a date in Daily usage (UTC) to open its recent requests. Use browser Back to return to your original report. [Phase 46 guide](docs/PHASE_46.md).
Expand Daily usage (UTC) to compare activity across days for the applied date, model, attempt type and outcome filters. [Phase 45 guide](docs/PHASE_45.md).
Choose Today, Last 7 days, or Month to date on Usage statistics to apply an inclusive UTC date range with the current model, attempt type, and outcome filters. [Phase 44 guide](docs/PHASE_44.md).
Apply filters on Usage statistics, then bookmark the page to return to the same report. Clear filters returns to the full report and removes the filter values from the address. [Phase 43 guide](docs/PHASE_43.md).
In Recent requests, choose View attempt to inspect the complete recorded group, ordered from first to last. The selected attempt is labeled in the dialog. [Phase 42 guide](docs/PHASE_42.md).
Choose an outcome on Usage statistics to isolate failed, skipped, cancelled, interrupted, running or completed attempts. [Phase 41 guide](docs/PHASE_41.md).
Filter Usage statistics and its CSV export to primary chat attempts, backups, coordinated steps or connection tests. [Phase 40 guide](docs/PHASE_40.md).
After a backup delivers an answer, the collapsed Response details row names the connection and its backup position. Expand the row to inspect the primary and each subsequent attempt. [Phase 39 guide](docs/PHASE_39.md).
Open Model & routing with built-in Automatic enabled to see the primary estimate and the combined estimate if every listed backup runs. [Phase 38 guide](docs/PHASE_38.md).
Set Maximum backups per Automatic reply under Settings → Workspace defaults. Zero sends to the primary model only. One to three allow that many additional eligible connections after retryable failures before any answer text appears. [Phase 37 guide](docs/PHASE_37.md).
Choose the priority for built-in Automatic routing in Settings → Workspace defaults. Options are Balanced, Lowest entered price, Recent completion rate and Fastest observed completion. [Phase 36 guide](docs/PHASE_36.md).
Speed-based routing profiles now show the selected models’ observed median durations and sample counts in the chat preview and in Response details. [Phase 35 guide](docs/PHASE_35.md).
Choose Fastest observed completion in a saved routing profile to prefer models with shorter median completion times. [Phase 34 guide](docs/PHASE_34.md).
Open Compare my models to see each connection’s median completion time and how many timed calls contributed. [Phase 33 guide](docs/PHASE_33.md).
Type a search term, then choose My messages or Model answers to narrow the results. [Phase 32 guide](docs/PHASE_32.md).
Press Escape in conversation search to clear the query. Press Escape with an empty search field to return to the composer. [Phase 31 guide](docs/PHASE_31.md).
Press **Ctrl+K** (Mac: **⌘K**) to focus conversation search and select the current query. [Phase 30 guide](docs/PHASE_30.md).

Select a sidebar search result with an excerpt to move directly to that saved message. A visible focus outline marks the destination. [Phase 29 guide](docs/PHASE_29.md).
Search results now show a short excerpt from the earliest saved message containing your search text. The label identifies who wrote it. [Phase 28 guide](docs/PHASE_28.md).
Pin frequently used conversations above the rest of the chat list and search results. [Phase 27 guide](docs/PHASE_27.md).
Find a saved chat by searching its title or message text in the sidebar. [Phase 26 guide](docs/PHASE_26.md).
Keep an unfinished message with its conversation as you move between chats, visit Settings, or reload the page in the same browser tab. [Phase 25 guide](docs/PHASE_25.md).
Enable Automatic in Settings → Workspace defaults to let each saved chat choose a model per turn. A manual selection in chat overrides the default for one message. [Phase 24 guide](docs/PHASE_24.md).
Set optional monthly USD ceilings for the workspace or a saved model. Routing profiles also check whether the selected combination can fit the remaining calls and estimated cost. [Phase 23 guide](docs/PHASE_23.md).
Browse a saved provider’s model list from Settings and use a returned ID in chat. [Phase 22 guide](docs/PHASE_22.md).
Connect Gemini, OpenAI, Anthropic, OpenRouter, Ollama, or compatible text APIs.
Provider availability depends on the service and your account; backend health does
not guarantee a successful model response.

## Start in VS Code

Open this folder, then open **Terminal → New Terminal**:

```bash
cp -n .env.example .env
docker compose up --build -d --wait
```

This workspace uses port **8001** in `.env`:

- [Chat workspace](http://localhost:8001/)
- [Interactive API documentation](http://localhost:8001/docs)
- [Backend health](http://localhost:8001/api/v1/health)

Fresh installations default to port 8000; use the port set in your `.env`.
The container runs as a non-root user and listens on your machine only.

## Connect models

Open **Find a model** in the sidebar for provider walkthroughs and prefilled setup,
or use **Settings** to add custom connections, credentials and model IDs.
Choose a model in chat. OpenRouter also supports account connection through PKCE.
See [Phase 4 setup and options](docs/PHASE_4.md). Use **Usage** for per-model request
and token statistics, estimated costs and monthly budget warnings. Enter your own
prices and budgets in Settings. Budgets are advisory: requests remain enabled.
Manual selection remains the default. Configure an optional fallback order in
Settings, then explicitly enable it in chat. See [Phase 6](docs/PHASE_6.md).
For coordinated answers, choose **Draft, review, revise** or **Split and synthesize**
in chat, then choose a different collaborator model. The selected model writes the
final answer. See [Phase 10](docs/PHASE_10.md) for the number of calls, limits and
privacy behavior.
Choose a color theme in **Settings → Appearance**. The preference applies across
pages in the same browser. See [Phase 11](docs/PHASE_11.md).
Open **Compare my models** in chat to inspect a read-only suggestion based on
configured prices, recent local request outcomes, advisory budgets, and cooldowns.
Click **Choose** to use one; no prompt is sent until you submit it. See
[Phase 12](docs/PHASE_12.md).
For one saved-chat message, enable **Choose a model automatically for my next
message**. The app checks the ranking when you send and makes one provider request.
It records the selected model on the answer and turns the option off after that
message. See [Phase 13](docs/PHASE_13.md).
Set optional monthly **request ceilings** for the workspace or a model in Settings.
These stop new calls through CombineLLM after its local count is reached. They do
not control provider-side billing. See [Phase 14](docs/PHASE_14.md).
Export a saved conversation as JSON for reimport or as a readable text transcript.
Use **Import conversation** in the sidebar to create a new chat from a JSON archive.
Exports include conversation text, so keep downloaded files private. See
[Phase 15](docs/PHASE_15.md).
In Settings, add your own context-size and task-strength hints to each model. They
are labels for future routing, not provider-verified capabilities. See
[Phase 16](docs/PHASE_16.md).
For automatic choice, you can optionally choose a task focus. The app prefers
models you tagged for that task and excludes models whose entered context limit
is below the estimated input size. It still makes one provider call per message;
see [Phase 17](docs/PHASE_17.md).
Coordinated answers now retain their intermediate draft, review, planning, or
subtask results locally. Expand **Model attempts** on the answer to inspect each
step alongside token counts and estimated costs. See [Phase 18](docs/PHASE_18.md).
Open **Settings → Local status** to check storage health, saved conversations,
model connections, and the credential-key file without contacting providers.
Backups can be verified and restored to a new path with the local restore command.
See [Phase 19](docs/PHASE_19.md) and [Operations](docs/OPERATIONS.md).
The chat's **Model & routing** section folds down to a single row so conversation
messages have more room. In Settings, save routing profiles for one-model,
draft/review/revise, or split/synthesize responses. Enable automatic choice in
chat, select a profile, and inspect its read-only preview before sending.
Optional limits check a price-based estimate before sending; actual provider
charges can differ. Usage now shows sanitized quota signals from past provider
responses, when supplied. See [Phase 20](docs/PHASE_20.md).
Assistant answers now render Markdown headings, lists, tables, links, and code
blocks. Code blocks have a Copy code button; each answer also offers Copy and
View source. The conversation view uses a spacious assistant layout and a
compact Chats & pages menu on narrow screens. The Markdown parser is bundled
locally; raw HTML and remote images are not rendered. See
[Phase 21](docs/PHASE_21.md).

### Import Gemini from the environment

Edit `.env` in VS Code:

```dotenv
COMBINELLM_GEMINI_API_KEY=your-key
COMBINELLM_GEMINI_MODEL=your-available-text-model-id
```

Get a key from [Google AI Studio](https://aistudio.google.com/apikey). Choose a text
model available to your account; listing a model does not prove your account can
successfully generate with it. Check account limits and billing before use.
Credentials stay on the backend. `.env` is plaintext, ignored by Git, and excluded
from the image. Never commit it or share it in chat.

Environment credentials are imported once into each database. Afterwards, edit
the model in Settings. For initial import or server configuration changes:

```bash
docker compose up -d --wait
```

Use `--build` as well after changing source or dependencies. See
[the Gemini setup guide](docs/PHASE_2.md) for API examples and provider error codes.

## What works now

- Create, open, rename, and delete saved conversations.
- See incremental responses and stop an in-progress generation.
- Resume viewing a response after refreshing or switching conversations.
- Keep prompts and partial answers when a provider fails.
- Reuse a prompt and send it again explicitly; no automatic retries.
- View model attribution, completion status, and reported token totals.
- Review each coordinated step's usage and estimated cost; rate completed answers.
- Preserve chats across Docker container rebuilds using a named SQLite volume.

Failed, cancelled, and interrupted turns remain visible but are excluded from
future model context. Successful turns are sent as history on subsequent messages.
Cloud prompts leave your machine; select a local endpoint for local inference.
OpenRouter login is supported; other connections use API keys. Paid-use caps and
multi-user support are not included. Ordered fallback and coordination are separate
opt-in modes; budgets remain advisory.

## Develop without Docker

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then:

```bash
uv sync --locked
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8002 --no-access-log
```

Open [the development workspace](http://localhost:8002/). Changes to Python reload
automatically; refresh the page after CSS or JavaScript changes. Restart after
changing `.env`. For breakpoints, install the recommended VS Code Python extensions,
select `.venv/bin/python`, and press **F5**. Stop any server using port 8002 first.

Native development stores chats in `data/combinellm.sqlite3`. Docker uses a separate
named volume. Each mode has its own history. Run exactly **one backend process**
per database: the current generation manager and restart recovery assume this.

## Checks

```bash
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
node --check app/static/app.js
docker compose config --quiet
```

Node is only needed for the optional JavaScript syntax check; the frontend has no
build step or package installation. Automated provider tests use simulated
responses and do not spend API credits. Tests use temporary databases.

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `COMBINELLM_PUBLIC_BASE_URL` | `http://localhost:8001` | Browser origin for login; Compose derives it from host port |
| `COMBINELLM_APP_NAME` | `CombineLLM` | Service name in API metadata |
| `COMBINELLM_ENVIRONMENT` | `development` | Validated environment label |
| `COMBINELLM_PORT` | `8000` | Docker host port |
| `COMBINELLM_GEMINI_API_KEY` | empty | Backend-only provider credential |
| `COMBINELLM_GEMINI_MODEL` | empty | Text model ID, without `models/` |
| `COMBINELLM_PROVIDER_TIMEOUT_SECONDS` | `60` | Provider timeout (1–300 seconds) |
| `COMBINELLM_DATABASE_PATH` | `data/combinellm.sqlite3` | Native database path; Compose fixes its own volume path |

Environment variables override `.env`. The container only receives the settings
listed in `compose.yaml`. `uv.lock` fixes Python dependencies for both run modes.

## Project documentation

- [Development roadmap](docs/ROADMAP.md) — scope and completion of each phase.
- [Phase 2: Gemini setup](docs/PHASE_2.md) — stateless API, errors, and streaming.
- [Phase 3: saved chat](docs/PHASE_3.md) — UI behavior and conversation API.
- [Phase 4: connections and usage](docs/PHASE_4.md) — settings, credentials, login and statistics.
- [Phase 5: budgets and estimates](docs/PHASE_5.md) — manual rates, warnings and limitations.
- [Phase 6: ordered fallback](docs/PHASE_6.md) — opt-in routing, attempt limits and policy.
- [Phase 7: routing controls](docs/PHASE_7.md) — shared cooldowns, local-only policy and attempt history.
- [Phase 8: guided setup](docs/PHASE_8.md) — free offers, trials, official links and setup walkthroughs.
- [Phase 9: interface refresh](docs/PHASE_9.md) — colors, responsive layout and accessibility.
- [Phase 10: coordinated models](docs/PHASE_10.md) — review, subtask synthesis, ratings and costs.
- [Phase 11: appearance themes](docs/PHASE_11.md) — color presets and system preference.
- [Phase 12: model suggestions](docs/PHASE_12.md) — explainable, read-only comparison.
- [Phase 13: automatic selection](docs/PHASE_13.md) — opt-in one-call choice and attribution.
- [Phase 14: request ceilings](docs/PHASE_14.md) — local monthly call limits and accounting.
- [Phase 15: conversation portability](docs/PHASE_15.md) — transcript export and import.
- [Phase 16: model capability hints](docs/PHASE_16.md) — manual context and task labels.
- [Phase 17: task-aware routing](docs/PHASE_17.md) — one-call choice using your hints.
- [Phase 18: collaboration clarity](docs/PHASE_18.md) — saved step results and usage.
- [Phase 19: release readiness](docs/PHASE_19.md) — diagnostics and safe restore.
- [Phase 20: compact routing and profiles](docs/PHASE_20.md) — foldable controls, quota signals, bounded plans.
- [Phase 21: formatted chat](docs/PHASE_21.md) — Markdown, code actions, and mobile navigation.
- [Architecture](docs/ARCHITECTURE.md) — storage, migrations, generation lifecycle.
- [Operations and troubleshooting](docs/OPERATIONS.md) — backups, recovery, provider outages.
- [Contributing and Git workflow](docs/CONTRIBUTING.md) — phase commits and validation.
- [Changelog](CHANGELOG.md) — user-facing changes and known limits.

## Source layout

```text
app/main.py             Application lifecycle, routes, static frontend
app/config.py           Environment settings
app/chat.py             Original stateless chat endpoint
app/conversations.py    Saved chat endpoints and generation tasks
app/storage.py          SQLite repository and versioned migrations
app/schemas.py          Provider-neutral chat messages
app/connections.py      Model registry and encrypted credentials
app/model_api.py        Settings and application usage ledger
app/costs.py            Decimal cost estimates and advisory budgets
app/limits.py           Transactional local request ceilings
app/portability.py      Versioned text-only conversation archive contract
app/routing.py          Bounded opt-in ordered fallback
app/coordination.py     Bounded draft/review and split/synthesis workflows
app/recommendations.py  Read-only model comparisons from local data
app/profiles.py         Saved routing-profile preflight and read-only preview
app/quota.py            Sanitized provider quota observations
app/oauth.py            OpenRouter PKCE account connection
app/providers/          Gemini, Anthropic and compatible text adapters
app/static/             HTML, CSS, and JavaScript frontend
scripts/backup.py       Consistent SQLite backup utility
tests/                 API, storage, lifecycle, and adapter tests
```

To stop Docker without losing chats: `docker compose down`. Do not add `-v` unless
you intend to delete the saved-chat volume. See the operations guide before restoring
or relocating a database.
