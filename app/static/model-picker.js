"use strict";
let pickerConnection = null;
let pickerCatalog = [];
let pickerRequest = 0;
let pickerSaving = false;

function updatePickerSelection() {
  const choice = pickerCatalog.find(item => item.id === $("picker-model").value);
  $("picker-name").value = choice ? (choice.name || choice.id).slice(0, 100) : "";
  const limits = [];
  if (choice) {
    for (const [field, label] of [
      ["context_window_tokens", "Context window"],
      ["input_token_limit", "Input limit"],
      ["output_token_limit", "Output limit"],
    ]) {
      if (choice[field] != null) limits.push(label + " " + choice[field].toLocaleString() + " tokens");
    }
  }
  $("picker-limits").textContent = choice
    ? limits.join(" · ") || "The provider did not include token limits for this model."
    : "No models match your search.";
  $("picker-edit").disabled = !choice || pickerSaving;
  $("picker-add").disabled = !choice || pickerSaving;
}

function filterPicker() {
  const query = $("picker-search").value.trim().toLowerCase();
  const matches = pickerCatalog.filter(item => (item.id + " " + item.name).toLowerCase().includes(query));
  $("picker-model").replaceChildren(...matches.map(item => new Option(
    item.name && item.name !== item.id ? item.name + " · " + item.id : item.id,
    item.id,
  )));
  if (matches.some(item => item.id === pickerConnection.model)) $("picker-model").value = pickerConnection.model;
  updatePickerSelection();
}

async function browseProviderModels(connection) {
  const request = ++pickerRequest;
  pickerConnection = connection;
  pickerCatalog = [];
  $("picker-provider").textContent = connection.name + " · " + connection.base_url;
  $("picker-search").value = "";
  $("picker-results").hidden = true;
  $("picker-edit").disabled = true;
  $("picker-add").disabled = true;
  $("picker-status").textContent = "Requesting the model list from the saved endpoint…";
  $("model-picker").showModal();
  try {
    const data = await api("/models/" + connection.id + "/discover", { method: "POST" });
    if (request !== pickerRequest) return;
    pickerCatalog = data.models;
    $("picker-status").textContent = pickerCatalog.length
      ? pickerCatalog.length + " models returned." + (data.truncated ? " The provider list was limited." : "")
      : "The provider returned no usable model IDs. You can still enter an ID in Edit.";
    $("picker-results").hidden = !pickerCatalog.length;
    filterPicker();
    if (pickerCatalog.length) $("picker-search").focus();
  } catch (error) {
    if (request === pickerRequest) $("picker-status").textContent = error.message + " You can enter a model ID in Edit.";
  }
}

$("picker-search").oninput = filterPicker;
$("picker-model").onchange = updatePickerSelection;
$("picker-close").onclick = () => $("model-picker").close();
$("model-picker").onclose = () => { pickerRequest++; };
$("model-picker").oncancel = event => { if (pickerSaving) event.preventDefault(); };
$("picker-edit").onclick = () => {
  const modelID = $("picker-model").value;
  $("model-picker").close();
  edit(pickerConnection);
  $("model-code").value = modelID;
  if (modelID !== pickerConnection.model) {
    for (const id of ["input-price", "output-price", "context-limit"]) $(id).value = "";
    document.querySelectorAll('input[name="task-tag"]').forEach(input => { input.checked = false; });
  }
  $("model-code").focus();
};
$("picker-add").onclick = async () => {
  const name = $("picker-name").value.trim();
  if (!name) { $("picker-name").focus(); return; }
  if (pickerSaving) return;
  pickerSaving = true;
  for (const id of ["picker-edit", "picker-add", "picker-close", "picker-search", "picker-model", "picker-name"]) $(id).disabled = true;
  try {
    await api("/models/" + pickerConnection.id + "/related", {
      method: "POST", body: JSON.stringify({ name, model: $("picker-model").value }),
    });
    $("model-picker").close();
    await load();
    notice(name + " added. Review its prices in Settings before using cost limits.");
  } catch (error) {
    if ($("model-picker").open) $("picker-status").textContent = error.message;
    else notice(error.message);
  } finally {
    pickerSaving = false;
    for (const id of ["picker-edit", "picker-add", "picker-close", "picker-search", "picker-model", "picker-name"]) $(id).disabled = false;
  }
};
