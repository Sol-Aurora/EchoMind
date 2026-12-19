// The meter keeps its native accessible value. The bars show the last 7.2 seconds.
const levels = new Float32Array(60);
const bars = Array.from(levels, () => {
  const bar = document.createElement("i");
  el("signal").append(bar);
  return bar;
});
function pushLevel(value) {
  levels.copyWithin(0, 1);
  levels[levels.length - 1] = value;
  bars.forEach((bar, i) => {
    bar.style.height = (5 + Math.sqrt(levels[i]) * 95) + "%";
  });
}
function resetSignal() {
  levels.fill(0);
  pushLevel(0);
}
resetSignal();

function drawOverview() {
  const notes = current.notes;
  el("overview").hidden = !notes.length;
  for (const button of el("overview").children) {
    const kind = button.dataset.section;
    const group = notes.filter(note => note.kind === kind);
    button.disabled = !group.length;
    button.querySelector("strong").textContent = kind === "Task"
      ? group.filter(note => note.done).length + " / " + group.length
      : group.length;
  }
}
for (const button of el("overview").children) {
  button.onclick = () => {
    const kind = button.dataset.section;
    view(kind === "Task" ? "tasks" : "notes");
    const target = kind === "Task" ? el("cards").querySelector("[data-source]")
      : el("cards").querySelector('[data-kind="' + kind + '"]')?.nextElementSibling;
    target?.focus({preventScroll:true});
    target?.scrollIntoView({block:"center"});
  };
}
if (current) drawOverview();

let inventory = {};
function refreshModelLabels() {
  const {whisper, ollama, model} = inventory;
  const states = {installed:"Installed", incomplete:"Missing files", unknown:"Not verified",
    offline:"Offline", missing:"Not installed", failed:"Check failed"};
  const draft = inventory.draft_state;
  el("asrState").textContent = tr(states[whisper] || "Checking…");
  el("asrNames").textContent = inventory.final
    ? tr("Final transcript") + " · " + inventory.final + "\n" +
      tr("Live draft") + " · " + inventory.draft + " (" + tr(states[draft]) + ")" : "";
  el("llmState").textContent = tr(states[ollama] || "Checking…");
  el("modelName").textContent = model || "";
  el("asrTip").textContent = tr(({
    installed:"Local files found for transcription.",
    incomplete:"Check the model folder in ECHO_ASR and restart EchoMind.",
    unknown:"Whisper may download weights on first use.",
    failed:"Failed to fetch"
  })[whisper] || "");
  el("llmTip").textContent = tr(({
    installed:"Used for AI notes and meeting questions.",
    offline:"Start Ollama, then check again. Playback and highlights still work.",
    missing:"Install this model in Ollama, then check again."
  })[ollama] || "");
  const state = !ollama ? "checking" :
    ollama === "installed" && whisper === "installed" && draft === "installed" ? "installed" : "review";
  el("health").dataset.state = state;
  el("health").title = tr("Local models") + " · " + tr(
    {checking:"Checking…", installed:"Installed", review:"Review setup"}[state]);
}
async function checkModels() {
  if (el("recheck").disabled) return;
  el("recheck").disabled = true;
  inventory = {};
  refreshModelLabels();
  try {
    const response = await fetch("/local-models");
    if (!response.ok) throw Error();
    inventory = await response.json();
  } catch {
    inventory = {whisper:"failed", ollama:"failed"};
  } finally {
    el("recheck").disabled = false;
    refreshModelLabels();
  }
}
el("health").onclick = () => {
  el("models").showModal();
  checkModels();
};
el("closeModels").onclick = () => el("models").close();
el("recheck").onclick = checkModels;
checkModels();
