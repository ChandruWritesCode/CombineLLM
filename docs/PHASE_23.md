# Phase 23 — monthly spending controls

Set optional monthly USD ceilings for the workspace or a saved model. Routing profiles also check whether the selected combination can fit the remaining calls and estimated cost.

In Settings, enter the input and output prices per million tokens for each model. Use zero for a free rate and leave an unknown price blank. Enter a monthly estimated spend ceiling for the model, the workspace, or both. An empty ceiling disables that limit. The existing budget target still gives warnings.

Open Usage statistics to see settled estimates, reservations, and the remaining allowance for the current UTC calendar month. Each provider attempt, including tests and fallback attempts, checks its allowance inside a SQLite transaction before sending. Concurrent chats share that allowance. Cost is estimated from the outgoing prompt and output allowance, then updated when the provider reports input and output tokens. If those counts never arrive, the reservation stays in that month. Earlier attempts with neither usable prices nor a reservation make the affected remaining allowance unknown and block new calls while that ceiling is enabled.

A blocked direct request returns HTTP 429 with local_spend_limit. A profile without a feasible plan returns HTTP 422 before starting. Usage estimates depend on the entered rates and provider reporting. Provider charges may differ, and activity outside CombineLLM is excluded. Read the same monthly report through GET /api/v1/spending.
