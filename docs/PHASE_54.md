# Phase 54 — compare automatic routes before sending

In chat, expand **Model & routing**, enable built-in Automatic and choose **Compare routing priorities**. See which models, review calls, backup order and estimated costs each priority would use for your draft.

The workspace default appears first. The comparison uses local history, task detection, entered prices, the current chat context and the local-only switch. Missing prices remain unknown. Backup totals assume every listed attempt runs. If review is enabled and feasible, the estimate includes all three stages.

`POST /api/v1/routing/automatic/compare` takes `content`, optional `conversation_id` and `local_only`. All priorities reuse the same model observations. The backend checks the route again at send time. Missing chats return 404 and unavailable routes return 422.

Inspired by [OmniRouter](https://github.com/omnilabs-ai/OmniRouter), this is a local planning comparison. It makes no model requests, runs no shadow replay and makes no claim about answer quality.
