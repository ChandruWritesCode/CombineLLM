# CombineLLM development phases

Each phase should leave the application runnable.

1. **Backend and Docker foundation (complete):** FastAPI, configuration, health endpoint,
   API documentation, tests, local development, and a non-root Docker image.
   Complete when tests pass and the container reports healthy.
2. **First model connection (implemented; live generation blocked by provider availability):**
   provider adapter interface, Gemini official REST API integration,
   server-side credentials, a chat endpoint, streaming, timeouts, and clear errors.
3. **Saved chat and basic frontend (implemented):** SQLite, migrations, conversations/messages,
   a simple HTML/CSS/JS chat page, and cancellation.
4. **Model connections and usage (implemented):** unlimited configured connections,
   manual chat selection, dedicated Settings and Usage pages, encrypted credentials,
   OpenRouter PKCE login and text adapters. Automatic routing is deliberately deferred.
5. **Manual budgets and cost estimates (implemented; user-confirmed scope):** user-entered
   prices, estimated costs, explicit manual monthly budgets and usage warnings.
   Keep model selection manual; estimates are not provider bills or quota guarantees.
6. **Ordered fallback (implemented):** opt-in primary plus up to three fallback
   connections, transient pre-output failures only, 120-second total deadline,
   per-attempt accounting and accurate response attribution. Manual mode remains default.
7. **Routing controls (implemented):** persistent shared cooldowns, usage groups,
   fallback permissions, local endpoint restrictions and chat attempt history.
   Saved-provider model discovery and estimated spend reservations shipped in Phases 22 and 23.
8. **Provider discovery and guided setup (implemented):** dated curated directory,
   free/trial/local classifications, official links and prefilled setup walkthroughs.
9. **Interface and usability refresh (implemented):** vibrant colors, responsive
   layouts, accessible navigation, reduced-motion support and copy actions.
10. **Coordinated models (implemented):** opt-in draft/review/revision and two-subtask
    synthesis, per-step usage and cost estimates, and saved answer ratings.
11. **Appearance themes (implemented):** five browser-side choices including the
    original vibrant palette, a light palette, and a system-following option.
12. **Usage-aware suggestions (implemented):** show model comparison from manual
    rates, recent local outcomes, advisory budgets, cooldowns and endpoint policy.
13. **Guarded automatic selection (implemented):** opt-in one-request model choice
    from the Phase 12 ranking, with clear attribution and no hidden provider calls.
14. **Local request ceilings (implemented):** optional workspace and per-model
    monthly counts, transactional reservations and visible skipped attempts.
15. **Conversation portability (implemented):** versioned JSON transcript export
    and import, readable text export, and explicit credential/usage boundaries.
16. **Model capability hints (implemented):** manual context-size and task-strength
    labels stored with each connection, with explicit unknown values.
17. **Task-aware routing (implemented):** apply those hints during one-call automatic
    selection with a visible explanation and safeguards.
18. **Collaboration clarity (implemented):** retain bounded intermediate results
    and show each coordinated step's result, status, tokens, and cost estimate.
19. **Release readiness (implemented):** local diagnostics, backup verification,
    non-overwriting restore tooling, and clearer setup/recovery guidance.
20. **Compact routing and profiles (implemented):** foldable chat controls,
    advisory provider quota signals, saved routing profiles with call and
    estimated-cost limits, and bounded one-model/review/split plans.
21. **Formatted chat and mobile layout (implemented):** safe local Markdown
    rendering, code-copy and source-view actions, a spacious message layout,
    and a compact mobile chats menu.

22. **Provider model discovery (implemented).** [Phase guide](PHASE_22.md).

23. **Monthly spending controls (implemented).** [Phase guide](PHASE_23.md).

24. **Automatic workspace routing (implemented).** [Phase guide](PHASE_24.md).

25. **Conversation drafts (implemented).** [Phase guide](PHASE_25.md).

26. **Conversation search (implemented).** [Phase guide](PHASE_26.md).

27. **Pinned conversations (implemented).** [Phase guide](PHASE_27.md).

28. **Search result excerpts (implemented).** [Phase guide](PHASE_28.md).

29. **Open the matching message (implemented).** [Phase guide](PHASE_29.md).

30. **Conversation search shortcut (implemented).** [Phase guide](PHASE_30.md).

31. **Return from search to your draft (implemented).** [Phase guide](PHASE_31.md).

32. **Search by message author (implemented).** [Phase guide](PHASE_32.md).

33. **Observed model response times (implemented).** [Phase guide](PHASE_33.md).

34. **Speed-aware routing profiles (implemented).** [Phase guide](PHASE_34.md).

35. **Timing evidence in chat (implemented).** [Phase guide](PHASE_35.md).

36. **Workspace automatic routing priorities (implemented).** [Phase guide](PHASE_36.md).

37. **Automatic fallback limits (implemented).** [Phase guide](PHASE_37.md).

38. **Fallback cost preview (implemented).** [Phase guide](PHASE_38.md).

39. **Fallback outcomes in chat (implemented).** [Phase guide](PHASE_39.md).

40. **Usage by attempt type (implemented).** [Phase guide](PHASE_40.md).

41. **Usage outcomes and error counts (implemented).** [Phase guide](PHASE_41.md).

42. **Related attempt history (implemented).** [Phase guide](PHASE_42.md).

43. **Bookmarkable usage filters (implemented).** [Phase guide](PHASE_43.md).

44. **Utc reporting shortcuts (implemented).** [Phase guide](PHASE_44.md).

45. **Daily usage totals (implemented).** [Phase guide](PHASE_45.md).

46. **Open a day’s requests (implemented).** [Phase guide](PHASE_46.md).

47. **Find saved model connections (implemented).** [Phase guide](PHASE_47.md).

48. **Connection usage shortcuts (implemented).** [Phase guide](PHASE_48.md).

49. **Safe connection status updates (implemented).** [Phase guide](PHASE_49.md).

50. **Conflict-aware connection edits (implemented).** [Phase guide](PHASE_50.md).

51. **Recover from connection edit conflicts (implemented).** [Phase guide](PHASE_51.md).

52. **Protect in-progress OpenRouter logins (implemented).** [Phase guide](PHASE_52.md).

53. **Least-used routing (implemented).** [Phase guide](PHASE_53.md).

54. **Compare automatic routes before sending (implemented).** [Phase guide](PHASE_54.md).

55. **Choose a routing priority for one message (implemented).** [Phase guide](PHASE_55.md).

The scope was revised at the user's request: settings and basic usage moved into
Phase 4; ordered fallback and coordination are opt-in. Website subscriptions do
not automatically grant API access. See [Phase 4](PHASE_4.md),
[Phase 5](PHASE_5.md), [Phase 6](PHASE_6.md), [Phase 15](PHASE_15.md),
[the changelog](../CHANGELOG.md), and [Git workflow](CONTRIBUTING.md). The user
reported successful live Groq generation after Phase 6.
