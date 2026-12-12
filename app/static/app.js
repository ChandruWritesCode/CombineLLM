"use strict";
const $ = (id) => document.getElementById(id);
let selected = null,
  activeMessage = null,
  stream = null,
  sending = false,
  providerReady = false;
let viewVersion = 0;
const draftMemory = new Map();
function saveDraft(id, value) {
  const key = "combinellm-draft:" + (id || "new");
  if (value) draftMemory.set(key, value);
  else draftMemory.delete(key);
  try {
    if (value) sessionStorage.setItem(key, value);
    else sessionStorage.removeItem(key);
  } catch {
    // The in-memory draft remains usable if tab storage is full or unavailable.
  }
}
function readDraft(id) {
  const key = "combinellm-draft:" + (id || "new");
  if (draftMemory.has(key)) return draftMemory.get(key);
  try { return sessionStorage.getItem(key) || ""; }
  catch { return ""; }
}
function rememberChat(id) {
  if (id) localStorage.setItem("combinellm-selected", id);
  else localStorage.removeItem("combinellm-selected");
  try { sessionStorage.setItem("combinellm-current", id || ""); } catch {}
}
function lastChat() {
  try {
    const current = sessionStorage.getItem("combinellm-current");
    if (current !== null) return current;
  } catch {}
  return localStorage.getItem("combinellm-selected");
}
function adoptNewDraft(id, draft) {
  saveDraft(id, draft);
  saveDraft(null, "");
}
let modelConnections = [],
  workspacePreferences = {};
let autoSummary = "";
let profileReady = false, profilePreviewVersion = 0;
let profileBudgetModels = [];
const rawMessageIds = new Set();
function updateJumpButton() {
  const thread = $("thread");
  const distance = thread.scrollHeight - thread.scrollTop - thread.clientHeight;
  $("jump-latest").hidden = !$("messages").children.length || distance < 250;
}
function singleCallOnly() {
  return $("routing-profile").selectedOptions[0]?.dataset.single === "true";
}
let turnPriority = null;
const priorityLabels = {
  balanced: "Balanced",
  lowest_cost: "Lowest entered price",
  reliable: "Recent completion rate",
  fastest_observed: "Fastest observed completion",
  least_used: "Least used",
};
function routePrice(amount) {
  return amount == null ? "Cost unknown" : `$${Number(amount).toFixed(6)} estimated`;
}
function routeCard(plan, defaultPriority) {
  const card = document.createElement("section");
  const title = document.createElement("strong");
  title.textContent = priorityLabels[plan.priority];
  if (plan.priority === defaultPriority) {
    card.className = "route-default";
    title.textContent += " · Workspace default";
  }
  const cost = document.createElement("span");
  cost.textContent = routePrice(plan.estimated_cost_usd);
  const route = document.createElement("div");
  const models = [plan.primary_name, plan.collaborator_name].filter(Boolean);
  route.textContent = models.join(" + ") + (plan.calls === 1 ? " · 1 call" : ` · ${plan.calls} calls`);
  const detail = document.createElement("small");
  detail.textContent = plan.reason;
  card.append(title, cost, route, detail);
  if (plan.fallback_names?.length) {
    const backups = document.createElement("small");
    backups.textContent = `Backups: ${plan.fallback_names.join(" → ")} · All attempts: ${routePrice(plan.all_attempts_estimated_usd)}`;
    card.append(backups);
  }
  const choose = document.createElement("button");
  choose.type = "button";
  choose.className = "quiet";
  const isDefault = plan.priority === defaultPriority;
  choose.textContent = isDefault ? "Use workspace default" : "Use for this message";
  choose.setAttribute("aria-label", choose.textContent + " · " + priorityLabels[plan.priority]);
  choose.disabled = isDefault ? !turnPriority : turnPriority === plan.priority;
  choose.onclick = () => {
    if (sending || activeMessage) return;
    turnPriority = isDefault ? null : plan.priority;
    $("route-comparison").close();
    refreshProfilePreview();
  };
  card.append(choose);
  return card;
}
let comparisonVersion = 0;
$("compare-priorities").onclick = async () => {
  const version = ++comparisonVersion;
  const dialog = $("route-comparison");
  const results = $("route-results");
  results.textContent = "Checking eligible routes…";
  dialog.showModal();
  dialog.scrollTop = 0;
  try {
    const data = await api("/routing/automatic/compare", {
      method: "POST",
      body: JSON.stringify({
        content: $("prompt").value.trim(),
        conversation_id: selected,
        local_only: $("local-only").checked,
      }),
    });
    if (!dialog.open || version !== comparisonVersion) return;
    results.replaceChildren(...data.plans.map(plan => routeCard(plan, data.default_priority)));
  } catch (error) {
    if (dialog.open && version === comparisonVersion) results.textContent = error.message;
  }
};
async function refreshProfilePreview() {
  const version = ++profilePreviewVersion;
  const name = $("routing-profile").value;
  if (!$("auto-select").checked || name || singleCallOnly()) turnPriority = null;
  profileBudgetModels = [];
  if (!$("auto-select").checked) {
    profileReady = false;
    $("profile-preview").textContent = name ? "Enable automatic choice to use this profile." : "Choose Automatic to preview the route.";
    controls();
    refreshBudgets();
    return;
  }
  autoSummary = "Checking…";
  $("profile-preview").textContent = "Checking the plan…";
  profileReady = false;
  controls();
  const params = new URLSearchParams({profile: name, local_only: String($("local-only").checked), input_chars: String(Math.min(50000, $("prompt").value.length))});
  if (selected) params.set("conversation_id", selected);
  if ($("task-hint").value) params.set("task_hint", $("task-hint").value);
  try {
    const plan = name ? await api(`/routing/preview?${params}`) : await api("/routing/automatic/preview", {
      method: "POST", body: JSON.stringify({content: $("prompt").value.trim(), conversation_id: selected, local_only: $("local-only").checked, single_only: singleCallOnly(), automatic_priority: turnPriority, task_hint: $("task-hint").value || null})
    });
    if (version !== profilePreviewVersion) return;
    profileReady = true;
    autoSummary = plan.primary_name;
    profileBudgetModels = [plan.primary_model_id, plan.collaborator_model_id].filter(Boolean);
    const parts = [
      [plan.primary_name, plan.collaborator_name].filter(Boolean).join(" + "),
      `${plan.calls} planned call${plan.calls === 1 ? "" : "s"}`,
      plan.estimated_cost_usd == null ? "cost unknown" : `$${Number(plan.estimated_cost_usd).toFixed(6)} estimated`,
    ];
    if (plan.max_estimated_cost_usd != null) parts.push(`$${plan.max_estimated_cost_usd} limit`);
    let preview = parts.join(" · ") + ". " + (plan.reason || "");
    if (plan.fallback_names?.length) {
      const total = plan.all_attempts_estimated_usd;
      const amount = total == null ? "cost unknown" : `$${Number(total).toFixed(6)} estimated`;
      preview += ` Fallback order: ${plan.fallback_names.join(" → ")}. If all ${plan.fallback_names.length + 1} attempts run: ${amount}.`;
    }
    $("profile-preview").textContent = preview.trim();
  } catch (error) {
    if (version !== profilePreviewVersion) return;
    autoSummary = "Route unavailable · expand for details";
    $("profile-preview").textContent = `Route unavailable: ${error.message}`;
  }
  controls();
  refreshBudgets();
}

function notice(text = "") {
  $("notice").textContent = text;
  $("notice").hidden = !text;
}
async function api(path, options = {}) {
  const response = await fetch(`/api/v1${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(
      data.error?.message ||
        (typeof data.detail === "string"
          ? data.detail
          : Array.isArray(data.detail) && data.detail.length
            ? data.detail[0].msg
          : `Request failed (${response.status}).`),
    );
  }
  return response.status === 204 ? null : response.json();
}
let budgetRefresh = 0;
async function refreshBudgets() {
  const version = ++budgetRefresh;
  try {
    const data = await api("/budgets");
    if (version !== budgetRefresh) return;
    let budgetModels = [$("chat-model").value];
    if ($("auto-select").checked) {
      budgetModels = profileBudgetModels;
    } else if ($("coordination-mode").value && $("collaborator-model").value) {
      budgetModels.push($("collaborator-model").value);
    }
    const selectedBudgets = data.models.filter(m => budgetModels.includes(m.model_id));
    const warnings = [{name: "Workspace", ...data.workspace}, ...selectedBudgets]
      .filter(b => b.budget_usd !== null && (["warning", "exceeded"].includes(b.status) || b.unknown_cost_requests > 0));
    $("budget-notice").textContent = warnings.map(b => `${b.name}: ${b.status === "below" ? "budget estimate incomplete" : "budget " + b.status}, $${b.estimated_cost_usd} estimated; ${b.unknown_cost_requests} unknown-cost requests.`).join(" ") + (warnings.length ? " See Usage for budgets and spending limits." : "");
    $("budget-notice").hidden = !warnings.length;
  } catch {
    if (version !== budgetRefresh) return;
    $("budget-notice").textContent = "Budget information is unavailable.";
    $("budget-notice").hidden = false;
  }
}
let recommendationRefresh = 0;
async function loadRecommendations() {
  const version = ++recommendationRefresh;
  const params = new URLSearchParams({
    local_only: String($("local-only").checked),
    input_chars: String(Math.min(100000, $("prompt").value.length)),
  });
  if ($("task-hint").value) params.set("task_hint", $("task-hint").value);
  const data = await api(`/recommendations?${params}`);
  if (version !== recommendationRefresh) return;
  $("recommendations").replaceChildren();
  if (!data.models.length) {
    const empty = document.createElement("p");
    empty.textContent = "Add a model in Settings to compare choices.";
    $("recommendations").append(empty);
  }
  for (const model of data.models) {
    const card = document.createElement("div");
    card.className = "recommendation-card";
    const copy = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = `${model.name}${model.model_id === data.suggested_model_id ? " · Suggested" : ""}`;
    const details = document.createElement("small");
    const price = model.cost_per_1k_each_usd == null
      ? "price unknown" : `$${Number(model.cost_per_1k_each_usd).toFixed(6)} per 1k input + 1k output tokens`;
    const timing = model.median_duration_ms == null ? "No completion times yet"
      : `Median ${(model.median_duration_ms / 1000).toLocaleString(undefined, {maximumFractionDigits: 2})} s across ${model.timed_completions} timed completion${model.timed_completions === 1 ? "" : "s"}`;
    details.textContent = `${price} · ${timing} · ${model.completed}/${model.observed_requests} recent completed attempts${model.reasons.length ? " · " + model.reasons.join("; ") : ""}`;
    copy.append(title, details);
    const choose = document.createElement("button");
    choose.className = "quiet";
    choose.type = "button";
    choose.textContent = "Choose";
    choose.dataset.eligible = String(model.eligible);
    choose.disabled = !model.eligible || sending || !!activeMessage;
    choose.onclick = () => {
      if (sending || activeMessage) return;
      turnPriority = null;
      $("auto-select").checked = false;
      $("coordination-mode").value = "";
      $("use-fallback").checked = false;
      $("chat-model").value = model.model_id;
      $("chat-model").dispatchEvent(new Event("change"));
      notice(`${model.name} selected. No prompt was sent.`);
    };
    card.append(copy, choose);
    $("recommendations").append(card);
  }
}
function controls() {
  const automatic = $("auto-select").checked;
  providerReady = automatic ? profileReady : !!modelConnections.find(
    (m) => m.id === $("chat-model").value && m.enabled,
  );
  $("chat-model").disabled = sending || !!activeMessage || automatic;
  $("auto-select").disabled = sending || !!activeMessage;
  $("task-hint").disabled = sending || !!activeMessage || !automatic || (!singleCallOnly() && !$("routing-profile").value);
  $("routing-profile").disabled = sending || !!activeMessage || !automatic;
  $("auto-description").textContent = automatic ? "The route is checked again when you send." : "Select a model or enable Automatic.";
  $("compare-priorities").hidden = !automatic || !!$("routing-profile").value || singleCallOnly();
  $("compare-priorities").disabled = sending || !!activeMessage;
  $("clear-priority").hidden = !turnPriority;
  $("clear-priority").disabled = sending || !!activeMessage;
  $("manual-override").hidden = !automatic;
  $("manual-override").disabled = sending || !!activeMessage;
  $("local-only").disabled = sending || !!activeMessage;
  const coordinating = !!$("coordination-mode").value;
  $("coordination-mode").disabled = sending || !!activeMessage || automatic || modelConnections.filter(m => m.enabled).length < 2;
  $("collaborator-label").hidden = !coordinating;
  $("collaborator-model").hidden = !coordinating;
  $("collaborator-model").disabled = sending || !!activeMessage || !coordinating;
  const collaboratorReady = !coordinating || modelConnections.some(
    m => m.id === $("collaborator-model").value && m.enabled && m.id !== $("chat-model").value,
  );
  const fallbackIds = workspacePreferences.fallback_model_ids || [];
  $("use-fallback").disabled = sending || !!activeMessage || !fallbackIds.length || coordinating || automatic;
  $("provider-state").textContent = automatic ? ($("routing-profile").value || "Automatic") : coordinating
    ? ($("coordination-mode").value === "review" ? "Draft + review" : "Split + synthesize")
    : $("use-fallback").checked ? "Ordered fallback enabled" : "Manual selection";
  const chosen = modelConnections.find(m => m.id === $("chat-model").value)?.name || "Choose a model";
  $("routing-summary").textContent = automatic ? `Auto · ${turnPriority ? priorityLabels[turnPriority] + " · " : ""}${autoSummary}` : `${chosen} · ${$("provider-state").textContent}`;
  $("fallback-description").textContent = fallbackIds.length
    ? `After the selected model: ${fallbackIds.map(id => modelConnections.find(m => m.id === id)?.name || "Unavailable model").join(" → ")}. Enabling this can send history to each provider and use credits. No fallback after partial text.`
    : "For manual selection, configure an optional fallback order in Settings.";
  $("coordination-description").textContent = coordinating
    ? "The selected model writes the final answer. Both models receive conversation context; each step uses quota and is recorded in Usage. No automatic retry."
    : "Choose a second model to review a draft or work on a subtask. Each step uses provider quota and appears in Usage.";
  $("send").disabled = sending || !!activeMessage || !providerReady || !collaboratorReady;
  $("stop").hidden = !activeMessage;
  $("pin-chat").disabled = !selected || sending || changingPin;
  $("pin-chat").textContent = selected && selectedPinned ? "Unpin chat" : "Pin chat";
  $("rename").disabled = !selected || sending;
  $("delete").disabled = !selected || sending;
  $("new-chat").disabled = sending;
  $("import-chat").disabled = sending;
  for (const [id, format] of [["export-json", "json"], ["export-text", "text"]]) {
    $(id).hidden = !selected || !!activeMessage;
    if (selected) $(id).href = `/api/v1/conversations/${selected}/export?format=${format}`;
  }
  document.querySelectorAll("#conversations button").forEach((button) => {
    button.disabled = sending;
  });
  document.querySelectorAll("#recommendations button").forEach((button) => {
    button.disabled = button.dataset.eligible !== "true" || sending || !!activeMessage;
  });
}
function closeStream() {
  if (stream) stream.close();
  stream = null;
}
let selectedPinned = false;
let changingPin = false;
let chatListVersion = 0;
let chatSearchTimer;
document.addEventListener("keydown", (event) => {
  if (event.defaultPrevented || event.isComposing || event.altKey || event.shiftKey ||
      !(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== "k" ||
      document.querySelector("dialog[open]")) return;
  event.preventDefault();
  const search = $("chat-search");
  if (!search.getClientRects().length) $("mobile-menu-toggle").click();
  search.focus();
  search.select();
});
$("chat-search").addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || event.isComposing) return;
  event.preventDefault();
  const search = $("chat-search");
  if (search.value) {
    search.value = "";
    search.dispatchEvent(new Event("input"));
    return;
  }
  if ($("mobile-menu-toggle").getClientRects().length &&
      document.body.classList.contains("mobile-menu-open")) $("mobile-menu-toggle").click();
  $("prompt").focus();
});
$("search-author").onchange = () => listChats().catch(e => notice(e.message));
$("chat-search").addEventListener("input", () => {
  const empty = !$("chat-search").value.trim();
  $("search-author").hidden = empty;
  if (empty) $("search-author").value = "";
  ++chatListVersion;
  clearTimeout(chatSearchTimer);
  chatSearchTimer = setTimeout(() => listChats().catch(e => notice(e.message)), 180);
});
async function listChats() {
  const version = ++chatListVersion;
  const query = $("chat-search").value.trim();
  const chats = query ? await api("/conversations/search", {
    method: "POST", body: JSON.stringify({query, role: $("search-author").value || null}),
  }) : await api("/conversations");
  if (version !== chatListVersion) return;
  $("chat-count").textContent = chats.length;
  $("conversations").replaceChildren();
  if (!chats.length) {
    const p = document.createElement("p");
    p.className = "empty-list";
    p.textContent = query ? "No matching conversations." :
      "Your next idea starts here. Saved chats will appear in this space.";
    $("conversations").append(p);
  }
  for (const chat of chats) {
    const button = document.createElement("button");
    button.textContent = chat.pinned ? "★ " + chat.title : chat.title;
    if (chat.match) {
      const excerpt = document.createElement("small");
      excerpt.className = "chat-excerpt";
      excerpt.textContent = (chat.match.role === "user" ? "You · " : "Answer · ") + chat.match.excerpt;
      button.append(excerpt);
    }
    if (chat.pinned) button.setAttribute("aria-label", "Pinned: " + button.textContent.slice(2));
    button.className = chat.id === selected ? "active" : "";
    button.setAttribute(
      "aria-current",
      chat.id === selected ? "page" : "false",
    );
    button.disabled = sending;
    button.onclick = () => openChat(chat.id, chat.match?.message_id).catch((e) => notice(e.message));
    $("conversations").append(button);
  }
}
function drawMessage(message) {
  let article = document.getElementById(`message-${message.id}`);
  if (!article) {
    article = document.createElement("article");
    article.id = `message-${message.id}`;
    $("messages").append(article);
  }
  article.className = `message ${message.role}`;
  article.dataset.status = message.status;
  article.replaceChildren();
  const head = document.createElement("div");
  head.className = "message-head";
  const avatar = document.createElement("span");
  avatar.className = "message-avatar";
  avatar.setAttribute("aria-hidden", "true");
  avatar.textContent = message.role === "user" ? "Y" : "✦";
  const name = document.createElement("span");
  name.textContent = message.role === "user" ? "You" : "CombineLLM";
  const meta = document.createElement("span");
  meta.textContent =
    message.role === "assistant"
      ? `${message.provider || "Model"} / ${message.model || "Unknown"} · ${message.coordination_stage && message.status === "streaming" ? message.coordination_stage : message.status}${message.coordination_mode ? " · " + (message.coordination_mode === "review" ? "draft + review" : "split + synthesize") : ""}`
      : "";
  head.append(avatar, name, meta);
  const content = document.createElement("div");
  content.className = "message-content";
  const source = message.content ||
    (message.status === "streaming" ? (message.coordination_stage || "Thinking…") : "No answer was generated.");
  if (message.role === "assistant" && message.content && renderMarkdown && !rawMessageIds.has(message.id)) {
    content.classList.add("rendered-markdown");
    content.innerHTML = renderMarkdown(message.content);
  } else {
    content.textContent = source;
  }
  article.append(head, content);
  if (message.role === "assistant" && message.content && message.status !== "streaming") {
    const actions = document.createElement("div");
    actions.className = "message-actions";
    const copy = document.createElement("button");
    copy.className = "quiet copy-response";
    copy.type = "button";
    copy.textContent = "Copy";
    copy.onclick = async () => {
      try { await navigator.clipboard.writeText(message.content); copy.textContent = "Copied!"; }
      catch { notice("Clipboard access is unavailable. Select the response text to copy it."); }
    };
    const raw = document.createElement("button");
    raw.className = "quiet raw-toggle";
    raw.type = "button";
    raw.textContent = rawMessageIds.has(message.id) ? "Rendered view" : "View source";
    raw.setAttribute("aria-pressed", String(rawMessageIds.has(message.id)));
    raw.onclick = () => {
      if (rawMessageIds.has(message.id)) rawMessageIds.delete(message.id);
      else rawMessageIds.add(message.id);
      drawMessage(message);
    };
    actions.append(copy, raw);
    article.append(actions);
  }
  if (message.attempts?.length) {
    const attempts = document.createElement("details");
    const summary = document.createElement("summary");
    const last = message.attempts[message.attempts.length - 1];
    const usedBackup = !message.coordination_mode && message.attempts.length > 1;
    const delivered = message.status === "complete" && last.status === "complete";
    summary.textContent = `Response details · ${message.attempts.length} attempt${message.attempts.length === 1 ? "" : "s"}`;
    if (usedBackup && delivered) {
      summary.textContent += ` · Answered by ${last.label || last.model} (backup ${last.attempt_number - 1})`;
    } else if (usedBackup && message.status === "failed") {
      summary.textContent += " · No completed answer";
    }
    attempts.append(summary);
    if (message.selection_reason) {
      const reason = document.createElement("p");
      reason.textContent = message.selection_reason;
      attempts.append(reason);
    }
    for (const attempt of message.attempts) {
      const line = document.createElement("p");
      const stage = attempt.source?.startsWith("coordination_")
        ? attempt.source.replace("coordination_", "").replaceAll("_", " ") + " · " : "";
      line.textContent = `${attempt.attempt_number}. ${stage}${attempt.label} (${attempt.model}): ${attempt.status}${attempt.error_code ? " — " + attempt.error_code.replaceAll("_", " ") : ""}`;
      attempts.append(line);
      {
        const usage = document.createElement("small");
        const tokens = attempt.total_tokens == null ? "tokens unknown" : `${attempt.total_tokens} tokens`;
        const price = attempt.estimated_cost_usd == null ? "cost unknown" : `$${Number(attempt.estimated_cost_usd).toFixed(6)} estimated`;
        usage.textContent = attempt.status === "skipped" ? "Skipped before contacting the provider" : `${tokens} · ${price}`;
        attempts.append(usage);
        const step = message.steps?.find(s => s.step_number === attempt.attempt_number);
        if (step) {
          const result = document.createElement("pre");
          result.className = "step-result";
          result.textContent = step.content;
          attempts.append(result);
        } else if (attempt.source?.endsWith("revision") || attempt.source?.endsWith("synthesis")) {
          const result = document.createElement("small");
          result.textContent = "Final answer shown above.";
          attempts.append(result);
        }
      }
    }
    const attempted = message.attempts.filter(a => a.status !== "skipped");
    const knownCosts = attempted.filter(a => a.estimated_cost_usd != null);
    const unknownCosts = attempted.length - knownCosts.length;
    const cost = knownCosts.reduce((sum, a) => sum + Number(a.estimated_cost_usd), 0);
    const total = document.createElement("p");
    if (!unknownCosts) {
      total.textContent = `Estimated cost: $${cost.toFixed(6)}.`;
    } else if (!knownCosts.length) {
      total.textContent = "Estimated cost unknown.";
    } else {
      total.textContent = `Known cost: $${cost.toFixed(6)} · ${unknownCosts} unpriced attempt${unknownCosts === 1 ? "" : "s"}.`;
    }
    attempts.append(total);
    article.append(attempts);
  }
  if (message.role === "assistant" && message.status === "complete") {
    const rating = document.createElement("div");
    rating.className = "answer-rating";
    const label = document.createElement("span");
    label.textContent = "Answer quality: ";
    rating.append(label);
    for (let score = 1; score <= 5; score++) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "quiet";
      button.textContent = String(score);
      button.setAttribute("aria-label", `Rate answer ${score} out of 5`);
      button.setAttribute("aria-pressed", String(message.rating === score));
      button.onclick = async () => {
        try {
          const updated = await api(`/conversations/${message.conversation_id}/messages/${message.id}/rating`, {
            method: "PUT", body: JSON.stringify({ rating: score }),
          });
          drawMessage(updated);
        } catch (e) { notice(e.message); }
      };
      rating.append(button);
    }
    article.append(rating);
  }
  if (message.error) {
    const error = document.createElement("div");
    error.className = "message-error";
    error.textContent = message.error;
    article.append(error);
  }
  if (message.usage || message.finish_reason === "MAX_TOKENS") {
    const usage = document.createElement("div");
    usage.className = "message-meta";
    usage.textContent =
      message.finish_reason === "MAX_TOKENS"
        ? "Output limit reached. This answer may be incomplete. "
        : "";
    if (message.usage?.total_tokens != null)
      usage.textContent += `${message.usage.total_tokens} total tokens reported by provider`;
    article.append(usage);
  }
  if (message.role === "user") {
    const reuse = document.createElement("button");
    reuse.className = "quiet reuse-prompt";
    reuse.textContent = "Reuse prompt";
    reuse.onclick = () => {
      $("prompt").value = message.content;
      $("prompt").dispatchEvent(new Event("input"));
      $("prompt").focus();
    };
    article.append(reuse);
  }
  updateJumpButton();
}
$("messages").addEventListener("click", async (event) => {
  const button = event.target.closest(".copy-code");
  if (!button) return;
  const content = button.closest(".code-block")?.querySelector("code")?.textContent;
  if (content == null) return;
  try { await navigator.clipboard.writeText(content); button.textContent = "Copied!"; }
  catch { notice("Clipboard access is unavailable. Select the code to copy it."); }
});
$("thread").addEventListener("scroll", updateJumpButton, { passive: true });
$("jump-latest").onclick = () => {
  $("thread").scrollTo({ top: $("thread").scrollHeight, behavior: "smooth" });
  $("jump-latest").hidden = true;
};
function attach(conversationId, messageId) {
  closeStream();
  activeMessage = messageId;
  controls();
  const source = new EventSource(
    `/api/v1/conversations/${conversationId}/messages/${messageId}/events`,
  );
  stream = source;
  source.addEventListener("message", (event) => {
    if (selected !== conversationId || stream !== source) return;
    const nearBottom =
      $("thread").scrollHeight -
        $("thread").scrollTop -
        $("thread").clientHeight <
      140;
    drawMessage(JSON.parse(event.data));
    if (nearBottom) $("thread").scrollTop = $("thread").scrollHeight;
  });
  source.addEventListener("done", () => {
    if (stream !== source) return;
    closeStream();
    activeMessage = null;
    controls();
    refreshProfilePreview();
    if ($("model-guide").open) loadRecommendations().catch((e) => notice(e.message));
    listChats().catch((e) => notice(e.message));
  });
  source.addEventListener("removed", () => {
    if (stream !== source) return;
    closeStream();
    activeMessage = null;
    controls();
    notice("This conversation was removed.");
  });
  source.onerror = () => {
    if (stream !== source) return;
    notice("Connection interrupted. Reconnecting to the saved response…");
  };
  source.onopen = () => {
    if (stream === source) notice();
  };
}
function resetRouting() {
  turnPriority = null;
  $("auto-select").checked = !!workspacePreferences.automatic_default;
  $("routing-profile").value = "";
  if ($("auto-select").checked) {
    $("coordination-mode").value = "";
    $("use-fallback").checked = false;
  }
}
async function openChat(id, matchId = null) {
  const version = ++viewVersion;
  const chat = await api(`/conversations/${id}`);
  if (version !== viewVersion) return;
  closeStream();
  if (selected !== id) {
    $("prompt").value = readDraft(id);
    $("use-fallback").checked = false;
    resetRouting();
    $("coordination-mode").value = "";
    $("collaborator-model").value = "";
  }
  selected = id;
  selectedPinned = chat.pinned;
  document.body.classList.remove("mobile-menu-open");
  $("mobile-menu-toggle").setAttribute("aria-expanded", "false");
  $("mobile-menu-toggle").textContent = "☰ Chats & pages";
  activeMessage = null;
  rememberChat(id);
  $("chat-title").textContent = chat.title;
  $("chat-model").value =
    chat.model_id || workspacePreferences.default_model_id || "";
  if (
    chat.model_id &&
    !modelConnections.some((m) => m.id === chat.model_id && m.enabled)
  ) {
    $("chat-model").value = "";
    notice(
      "The previous model is unavailable or disabled. Select another model to continue.",
    );
  }
  $("messages").replaceChildren();
  $("welcome").hidden = !!chat.messages.length;
  chat.messages.forEach(drawMessage);
  refreshProfilePreview();
  refreshBudgets();
  const running = chat.messages.find((m) => m.status === "streaming");
  if (running) attach(id, running.id);
  controls();
  await listChats();
  if (version !== viewVersion) return;
  const destination = matchId && document.getElementById(`message-${matchId}`);
  if (destination) {
    destination.tabIndex = -1;
    destination.classList.add("search-destination");
    destination.focus({preventScroll: true});
    destination.scrollIntoView({block: "start", behavior: "instant"});
  } else {
    $("thread").scrollTop = $("thread").scrollHeight;
  }
  updateJumpButton();
}
$("new-chat").onclick = async () => {
  try {
    const chat = await api("/conversations", {
      method: "POST",
      body: JSON.stringify({}),
    });
    adoptNewDraft(chat.id, selected ? readDraft(null) : $("prompt").value);
    await openChat(chat.id);
    $("prompt").focus();
    notice();
  } catch (e) {
    notice(e.message);
  }
};
$("mobile-menu-toggle").onclick = () => {
  const open = document.body.classList.toggle("mobile-menu-open");
  $("mobile-menu-toggle").setAttribute("aria-expanded", String(open));
  $("mobile-menu-toggle").textContent = open ? "✕ Close menu" : "☰ Chats & pages";
};
$("chat-actions-toggle").onclick = () => {
  const open = $("chat-action-items").classList.toggle("open");
  $("chat-actions-toggle").setAttribute("aria-expanded", String(open));
};
$("import-chat").onclick = () => $("import-file").click();
$("import-file").onchange = async () => {
  const file = $("import-file").files?.[0];
  if (!file) return;
  try {
    if (file.size > 5_000_000) throw new Error("The archive is too large to import.");
    const archive = JSON.parse(await file.text());
    const chat = await api("/conversations/import", {
      method: "POST", body: JSON.stringify(archive),
    });
    await openChat(chat.id);
    notice("Conversation imported. Check the selected model before sending a new message.");
  } catch (e) {
    notice(`Import failed: ${e.message}`);
  } finally {
    $("import-file").value = "";
  }
};
$("composer").onsubmit = async (event) => {
  event.preventDefault();
  const submitted = $("prompt").value;
  const content = submitted.trim();
  if (!content || sending || activeMessage || !providerReady) return;
  sending = true;
  controls();
  notice();
  try {
    if (!selected) {
      const chat = await api("/conversations", { method: "POST", body: "{}" });
      adoptNewDraft(chat.id, $("prompt").value);
      selected = chat.id;
      selectedPinned = false;
      rememberChat(chat.id);
    }
    const id = selected;
    await api(`/conversations/${id}/messages`, {
      method: "POST",
      body: JSON.stringify({ content, model_id: $("auto-select").checked ? null : $("chat-model").value,
        automatic_priority: turnPriority,
        automatic: $("auto-select").checked && !$("routing-profile").value && !singleCallOnly(),
        auto_select: $("auto-select").checked && (!!$("routing-profile").value || singleCallOnly()), task_hint: $("auto-select").checked ? $("task-hint").value || null : null,
        routing_profile: $("auto-select").checked ? $("routing-profile").value || null : null,
        fallback: $("use-fallback").checked, local_only: $("local-only").checked,
        coordination: $("coordination-mode").value ? {mode: $("coordination-mode").value, collaborator_model_id: $("collaborator-model").value} : null }),
    });
    resetRouting();
    if ($("prompt").value === submitted) {
      $("prompt").value = "";
      saveDraft(id, "");
    }
    await openChat(id);
  } catch (e) {
    notice(e.message);
  } finally {
    sending = false;
    controls();
    refreshBudgets();
    listChats().catch((e) => notice(e.message));
  }
};
$("prompt").onkeydown = (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    $("composer").requestSubmit();
  }
};
$("stop").onclick = async () => {
  const id = selected,
    message = activeMessage;
  if (!message) return;
  try {
    await api(`/conversations/${id}/messages/${message}/cancel`, {
      method: "POST",
    });
    if (selected === id) await openChat(id);
  } catch (e) {
    notice(e.message);
  }
};
let dialogAction = null,
  dialogConversation = null;
function showDialog(action) {
  dialogAction = action;
  dialogConversation = selected;
  const rename = action === "rename";
  $("dialog-title").textContent = rename
    ? "Rename conversation"
    : "Delete conversation?";
  $("dialog-description").textContent = rename
    ? "Give this conversation a name you will recognize."
    : "This permanently removes its messages and stops any active response. This cannot be undone.";
  $("name-label").hidden = !rename;
  $("conversation-name").hidden = !rename;
  $("conversation-name").required = rename;
  $("conversation-name").value = $("chat-title").textContent;
  $("dialog-confirm").textContent = rename
    ? "Save name"
    : "Delete conversation";
  $("action-dialog").showModal();
  if (rename) $("conversation-name").focus();
  else $("dialog-cancel").focus();
}
$("pin-chat").onclick = async () => {
  if (!selected || changingPin) return;
  const id = selected;
  changingPin = true;
  controls();
  try {
    const result = await api(`/conversations/${id}/pin`, {
      method: "PUT", body: JSON.stringify({pinned: !selectedPinned}),
    });
    if (id === selected) selectedPinned = result.pinned;
    await listChats();
  } catch (e) {
    notice(e.message);
  } finally {
    changingPin = false;
    controls();
  }
};
$("rename").onclick = () => showDialog("rename");
$("delete").onclick = () => showDialog("delete");
$("dialog-cancel").onclick = () => $("action-dialog").close();
$("action-form").onsubmit = async (event) => {
  event.preventDefault();
  const id = dialogConversation,
    action = dialogAction;
  const title = $("conversation-name").value.trim();
  if (action === "rename" && !title) return;
  $("dialog-confirm").disabled = true;
  try {
    if (action === "rename") {
      await api(`/conversations/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ title }),
      });
      await openChat(id);
    } else {
      await api(`/conversations/${id}`, { method: "DELETE" });
      closeStream();
      ++viewVersion;
      saveDraft(id, "");
      selected = null;
      $("prompt").value = readDraft(null);
      activeMessage = null;
      rememberChat(null);
      resetRouting();
      refreshProfilePreview();
      $("messages").replaceChildren();
      updateJumpButton();
      $("welcome").hidden = false;
      $("chat-title").textContent = "A little space to think.";
      controls();
      await listChats();
    }
    $("action-dialog").close();
    notice();
  } catch (e) {
    $("action-dialog").close();
    notice(e.message);
  } finally {
    $("dialog-confirm").disabled = false;
  }
};
document.querySelectorAll("[data-prompt]").forEach((button) => {
  button.onclick = () => {
    $("prompt").value = button.dataset.prompt;
    $("prompt").dispatchEvent(new Event("input"));
    $("prompt").focus();
  };
});
async function init() {
  $("prompt").value = readDraft(null);
  $("prompt").readOnly = true;
  try {
    [modelConnections, workspacePreferences] = await Promise.all([
      api("/models"),
      api("/settings"),
    ]);
    $("chat-model").replaceChildren(new Option("Choose a model", ""));
    for (const model of modelConnections.filter((m) => m.enabled))
      $("chat-model").append(
        new Option(`${model.name} · ${model.model}`, model.id),
      );
    $("collaborator-model").replaceChildren(new Option("Choose a collaborator", ""));
    for (const model of modelConnections.filter(m => m.enabled))
      $("collaborator-model").append(new Option(`${model.name} · ${model.model}`, model.id));
    $("chat-model").value = workspacePreferences.default_model_id || "";
    $("routing-profile").replaceChildren(new Option("Automatic · built-in routing", ""));
    const single = new Option("Automatic · one call only", "");
    single.dataset.single = "true";
    $("routing-profile").append(single);
    for (const profile of workspacePreferences.routing_profiles || [])
      $("routing-profile").append(new Option(`${profile.name} · ${profile.mode}`, profile.name));
    if (!modelConnections.some((m) => m.enabled))
      notice("Add an enabled model in Settings to start chatting.");
    resetRouting();
    refreshProfilePreview();
    await listChats();
    const last = lastChat();
    if (last) {
      try {
        await openChat(last);
      } catch {
        rememberChat(null);
      }
    }
  } catch (e) {
    notice(`Unable to load the workspace: ${e.message}`);
  }
  $("prompt").readOnly = false;
  controls();
  refreshBudgets();
}
$("use-fallback").onchange = controls;
$("routing-panel").open = localStorage.getItem("combinellm-routing-open") === "true";
$("routing-panel").ontoggle = () => localStorage.setItem("combinellm-routing-open", String($("routing-panel").open));
$("auto-select").onchange = () => {
  if ($("auto-select").checked) {
    $("use-fallback").checked = false;
    $("coordination-mode").value = "";

  }
  refreshProfilePreview();
  controls();
};
$("clear-priority").onclick = () => {
  turnPriority = null;
  refreshProfilePreview();
  $("compare-priorities").focus();
};
$("manual-override").onclick = () => {
  $("auto-select").checked = false;
  refreshProfilePreview();
  $("chat-model").focus();
};
$("routing-profile").onchange = refreshProfilePreview;
$("model-guide").ontoggle = () => {
  if ($("model-guide").open) loadRecommendations().catch((e) => notice(e.message));
};
$("refresh-recommendations").onclick = () => loadRecommendations().catch((e) => notice(e.message));
$("local-only").onchange = () => {
  controls();
  refreshProfilePreview();
  if ($("model-guide").open)
    loadRecommendations().catch((e) => notice(e.message));
};
$("task-hint").onchange = () => {
  controls();
  refreshProfilePreview();
  if ($("model-guide").open)
    loadRecommendations().catch((e) => notice(e.message));
};
$("coordination-mode").onchange = () => {
  if ($("coordination-mode").value) $("use-fallback").checked = false;
  controls(); refreshBudgets();
};
$("collaborator-model").onchange = () => { controls(); refreshBudgets(); };
$("chat-model").onchange = () => {
  refreshBudgets();
  controls();
  notice(
    "The selected model will receive the completed conversation history on your next message.",
  );
};
let previewTimer;
$("prompt").addEventListener("input", () => {
  saveDraft(selected, $("prompt").value);
  if (!$("auto-select").checked) return;
  clearTimeout(previewTimer);
  previewTimer = setTimeout(refreshProfilePreview, 300);
});
init();
