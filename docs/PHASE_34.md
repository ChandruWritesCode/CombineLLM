# Phase 34 — speed-aware routing profiles

Choose Fastest observed completion in a saved routing profile to prefer models with shorter median completion times.

In Settings, create or edit a routing profile and set Choose by to Fastest observed completion. Select the profile in chat. Each connection needs three timed completions among its latest twenty completed or failed chat attempts before its timing affects selection. With insufficient samples, ordinary balanced tie-breakers apply. Local-only rules, remaining allowances, provider quota warnings, poor completion history and task fit retain precedence over speed. Medians reflect past full requests and vary with answer length.
