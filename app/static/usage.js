"use strict";
let refreshVersion = 0;
const savedConnectionIds = new Set();
function formatCost(value) {
  const amount = Number(value);
  return amount > 0 && amount < 0.000001 ? "<0.000001" : amount.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 6});
}
let historyVersion = 0;
async function showAttempts(event) {
  const version = ++historyVersion;
  const dialog = $("attempt-dialog");
  const history = $("attempt-history");
  $("attempt-id").textContent = event.attempt_group_id;
  history.textContent = "Loading attempts…";
  dialog.showModal();
  try {
    const group = await api(`/usage/attempt-groups/${encodeURIComponent(event.attempt_group_id)}`);
    if (!dialog.open || version !== historyVersion) return;
    const list = node("ol");
    for (const attempt of group.attempts) {
      const item = node("li");
      const selected = attempt.attempt_number === event.attempt_number ? " · Selected" : "";
      item.append(node("strong", `${attempt.label || attempt.model} · ${attempt.status}${selected}`));
      const details = [(attempt.source || "Source unknown").replaceAll("_", " ")];
      if (attempt.error_code) details.push(attempt.error_code);
      if (attempt.status !== "skipped") {
        details.push(attempt.total_tokens == null ? "Tokens unknown" : `${attempt.total_tokens} tokens`);
        details.push(attempt.estimated_cost_usd == null ? "Cost unknown" : `$${formatCost(attempt.estimated_cost_usd)} estimated`);
      }
      item.append(node("p", details.join(" · ")));
      list.append(item);
    }
    history.replaceChildren(list);
  } catch (error) {
    if (dialog.open && version === historyVersion) history.textContent = error.message;
  }
}

const filterFields = {
  start: "start", end: "end", model_id: "filter-model",
  attempt_type: "filter-attempt", status: "filter-status",
};

function restoreFilters() {
  const params = new URLSearchParams(location.search);
  for (const [key, id] of Object.entries(filterFields)) {
    const field = $(id);
    const value = params.get(key) || "";
    if (key === "model_id" && value && !Array.from(field.options).some(o => o.value === value)) {
      field.append(new Option("Historical model connection", value));
    }
    field.value = value;
    if (!field.value) field.value = "";
  }
}

async function refresh() {
  const version = ++refreshVersion;
  const params = new URLSearchParams();
  for (const [key, id] of Object.entries(filterFields)) {
    if ($(id).value) params.set(key, $(id).value);
  }
  const [data, budgets, quality, limits, quota, spending] = await Promise.all([
    api(`/usage?${params}`), api("/budgets"), api("/quality"), api("/limits"), api("/quota"), api("/spending"),
  ]);
  if (version !== refreshVersion) return;
  const url = new URL(location.href);
  url.search = params.toString();
  history.replaceState(null, "", url);
  $("export").href = `/api/v1/usage/export?${params}`;
  $("summary").replaceChildren();
  for (const [label, value] of [
    ["Requests", data.requests],
    ["Completed", data.complete],
    ["Failed", data.failed],
    ["Skipped locally", data.skipped],
    ["Reported tokens", data.reported_tokens],
    ["Unknown usage", data.unknown_usage],
  ]) {
    const card = node("div", null, "stat");
    card.append(
      node("span", label),
      node("strong", Number(value).toLocaleString()),
    );
    $("summary").append(card);
  }
  const costCard = node("div", null, "stat");
  costCard.append(node("span", "Estimated cost (USD)"), node("strong", formatCost(data.estimated_cost_usd)), node("small", `${data.unknown_cost_requests} requests with unknown cost`));
  $("summary").append(costCard);
  $("budgets").replaceChildren();
  for (const budget of [{name: "Workspace", ...budgets.workspace}, ...budgets.models.filter(m => m.budget_usd !== null)]) {
    const text = `${budget.name} · ${budgets.month_utc}: $${formatCost(budget.estimated_cost_usd)} estimated / ${budget.budget_usd === null ? "no budget set" : "$" + budget.budget_usd + " target"} · ${budget.status.replace("_", " ")} · ${budget.unknown_cost_requests} unknown-cost requests`;
    $("budgets").append(node("p", text));
  }
  $("request-limits").replaceChildren();
  for (const item of [{name:"Workspace", ...limits.workspace}, ...limits.models.filter(m => m.limit !== null)]) {
    $("request-limits").append(node("p", `${item.name}: ${item.count} attempted / ${item.limit === null ? "no ceiling" : item.limit + " allowed"}${item.reached ? " · ceiling reached" : ""}`));
  }
  $("spending").replaceChildren();
  for (const item of [{ name: "Workspace", ...spending.workspace }, ...spending.models.filter(model => model.limit_usd != null)]) {
    const remaining = item.limit_usd == null ? "No ceiling" : item.remaining_usd == null
      ? "Available amount unknown" : "$" + formatCost(item.remaining_usd) + " available of $" + item.limit_usd;
    $("spending").append(node("p", item.name + " · $" + formatCost(item.settled_usd) + " settled · $" +
      formatCost(item.reserved_usd) + " reserved · " + remaining + " · " + item.unpriced_requests + " unpriced attempts"));
  }
  $("quota-signals").replaceChildren();
  for (const item of quota.models) {
    const signal = item.signal;
    if (!signal) {
      $("quota-signals").append(node("p", `${item.name}: no provider quota headers observed yet.`));
      continue;
    }
    const age = Date.now() - Date.parse(signal.observed_at);
    const old = !Number.isFinite(age) || age > 24 * 60 * 60 * 1000;
    const requests = signal.remaining_requests == null ? "requests unknown" : `${signal.remaining_requests} requests reported remaining`;
    const tokens = signal.remaining_tokens == null ? "tokens unknown" : `${signal.remaining_tokens} tokens reported remaining`;
    const reset = signal.requests_reset_at && Date.parse(signal.requests_reset_at) > Date.now()
      ? ` · request reset around ${new Date(signal.requests_reset_at).toLocaleString()}` : "";
    const warning = !old && (signal.remaining_requests === 0 || signal.remaining_tokens === 0) ? " · limit warning" : "";
    $("quota-signals").append(node("p", `${item.name}: ${requests} · ${tokens}${reset}${warning} · observed ${new Date(signal.observed_at).toLocaleString()}${old ? " (old observation)" : ""}.`));
  }
  if (!quota.models.length) $("quota-signals").append(node("p", "Add a model connection to see provider signals."));
  $("quality").replaceChildren();
  for (const group of quality.groups) {
    const card = node("div", null, "stat");
    const label = {single: "One model", review: "Draft + review", split: "Split + synthesize"}[group.mode] || group.mode;
    card.append(node("span", label), node("strong", `${Number(group.average_rating).toFixed(1)} / 5`), node("small", `${group.rated} rated answer(s)`));
    $("quality").append(card);
  }
  if (!quality.groups.length) $("quality").append(node("p", "Rate a completed answer in chat to see it here."));
  $("error-counts").replaceChildren();
  if (data.error_counts.length) {
    for (const error of data.error_counts) {
      $("error-counts").append(node("p", `${error.code} · ${error.count} matching attempt${error.count === 1 ? "" : "s"}`));
    }
  } else {
    $("error-counts").append(node("p", "No error codes recorded for these filters."));
  }
  $("days-body").replaceChildren();
  $("days-empty").hidden = data.days.length > 0;
  for (const day of data.days) {
    const row = node("tr");
    const dayUrl = new URL(url);
    dayUrl.searchParams.set("start", day.date);
    dayUrl.searchParams.set("end", day.date);
    dayUrl.hash = "recent-requests";
    const dateLink = node("a", day.date);
    dateLink.href = dayUrl.href;
    dateLink.setAttribute("aria-label", `View matching requests for ${day.date} UTC`);
    const dateCell = node("td");
    dateCell.append(dateLink);
    row.append(dateCell);
    for (const value of [day.requests, day.failed, day.skipped, day.reported_tokens,
      day.unknown_usage, formatCost(day.estimated_cost_usd), day.unknown_cost_requests]) {
      row.append(node("td", value));
    }
    $("days-body").append(row);
  }
  $("models-body").replaceChildren();
  $("empty").hidden = !!data.models.length;
  for (const model of data.models) {
    const row = node("tr");
    const identity = node("td", `${model.label} · ${model.provider} / ${model.model}`);
    if (savedConnectionIds.has(model.model_id)) {
      const editLink = node("a", "Edit connection");
      editLink.href = `/settings?${new URLSearchParams({model_id: model.model_id})}`;
      identity.append(document.createElement("br"), editLink);
    }
    row.append(identity);
    for (const value of [
      model.requests,
      model.complete,
      model.failed,
      model.cancelled + model.interrupted,
      model.reported_tokens,
      model.unknown_usage,
      formatCost(model.estimated_cost_usd),
      model.unknown_cost_requests,
    ])
      row.append(node("td", value));
    $("models-body").append(row);
  }
  $("recent-body").replaceChildren();
  for (const event of data.recent) {
    const row = node("tr");
    for (const value of [
      new Date(event.started_at).toISOString().replace("T", " ").slice(0, 19),
      event.label,
      event.source,
      event.status,
      event.input_tokens ?? "Unknown",
      event.output_tokens ?? "Unknown",
      event.total_tokens ?? "Unknown",
      event.duration_ms == null ? "—" : `${event.duration_ms} ms`,
      event.estimated_cost_usd == null ? "Unknown" : formatCost(event.estimated_cost_usd),
      event.error_code || "—",
    ])
      row.append(node("td", value));
    const related = node("td");
    if (event.attempt_group_id) {
      const button = node("button", `View attempt ${event.attempt_number ?? ""}`.trim(), "quiet");
      button.type = "button";
      button.onclick = () => showAttempts(event);
      related.append(button);
    } else {
      related.textContent = "Legacy request";
    }
    row.append(related);
    $("recent-body").append(row);
  }
  const groups = await api("/usage-groups");
  if (version !== refreshVersion) return;
  $("usage-groups").replaceChildren();
  for (const group of groups) $("usage-groups").append(node("p", `${group.name}: ${group.requests} attempts, ${group.reported_tokens} reported tokens, ${group.cooldown_seconds}s cooldown remaining`));
  if (!groups.length) $("usage-groups").append(node("p", "No shared usage groups configured."));
  notice();
}
document.querySelectorAll("[data-period]").forEach(button => {
  button.onclick = () => {
    const today = new Date();
    const start = new Date(today);
    if (button.dataset.period === "week") start.setUTCDate(start.getUTCDate() - 6);
    if (button.dataset.period === "month") start.setUTCDate(1);
    $("start").value = start.toISOString().slice(0, 10);
    $("end").value = today.toISOString().slice(0, 10);
    $("filters").requestSubmit();
  };
});
$("filters").onsubmit = (event) => {
  event.preventDefault();
  refresh().catch((e) => notice(e.message));
};
$("clear-filters").onclick = () => {
  $("filters").reset();
  refresh().catch(e => notice(e.message));
};
api("/models")
  .then(async (models) => {
    for (const model of models) {
      savedConnectionIds.add(model.id);
      $("filter-model").append(new Option(model.name, model.id));
    }
    restoreFilters();
    await refresh();
    if (location.hash === "#recent-requests") {
      $("recent-requests").focus({preventScroll: true});
      $("recent-requests").scrollIntoView({block: "start"});
    }
  })
  .catch((e) => notice(e.message));
