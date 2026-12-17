const $ = (s) => document.querySelector(s),
  el = (id) => $("#" + id);
const audio = $("audio"),
  dialog = $("dialog");
let meetings = [],
  current,
  mode = "high",
  end = Infinity,
  revision = 0;
const clock = (t) =>
  Math.floor(t / 60) + ":" + String(Math.floor(t % 60)).padStart(2, "0");
const statusText = (t) => (el("status").textContent = t);
async function api(path = "", method = "GET", body) {
  const r = await fetch("/meetings" + path, {
    method,
    body,
    headers: { "X-Echo": "1", Prefer: "respond-async" },
  });
  if (r.status === 204) return;
  const data = await r.json().catch(() => null);
  if (!r.ok)
    throw Error(
      data?.error ||
        { 413: "Recording too large", 415: "Unsupported file format" }[
          r.status
        ] ||
        "Request failed (" + r.status + ")",
    );
  if (data?.job) {
    for (;;) {
      const job = await api("/jobs/" + data.job);
      if (job.result) {
        if (job.result.error) throw Error(job.result.error);
        return job.result;
      }
      statusText(job.state);
      await new Promise((resolve) => setTimeout(resolve, 550));
    }
  }
  return data;
}
window.onunhandledrejection = (e) => statusText(e.reason.message);
function library() {
  const list = el("library");
  list.replaceChildren();
  for (const m of meetings) {
    if (!m.title.toLowerCase().includes(el("filter").value.toLowerCase()))
      continue;
    const b = document.createElement("button");
    b.textContent = m.title;
    b.setAttribute("aria-pressed", m.id === current?.id);
    b.onclick = () => select(m.id);
    list.append(b);
  }
}
async function refresh(id) {
  meetings = await api();
  el("filter").value = "";
  await select(id ?? meetings[0]?.id);
}
async function select(id) {
  const v = ++revision;
  const m = id ? await api("/" + id) : null;
  if (v !== revision) return;
  current = m;
  el("question").value = "";
  library();
  audio.pause();
  end = Infinity;
  el("empty").hidden = !!m;
  el("meeting").hidden = el("tools").hidden = !m;
  if (!m) {
    audio.removeAttribute("src");
    audio.load();
    return;
  }
  el("title").textContent = m.title;
  el("date").textContent =
    "Added " +
    new Date(m.created.replace(" ", "T") + "Z").toLocaleString() +
    "   ·   " +
    m.rows.length +
    " segments";
  audio.src = "/meetings/" + id + "/audio";
  el("wave").replaceChildren();
  drawWave(audio.src, v);
  view(m.notes.length ? "notes" : "high");
}
async function drawWave(url, v) {
  try {
    const data = await (await fetch(url)).arrayBuffer();
    const buffer = await new OfflineAudioContext(1, 1, 8000).decodeAudioData(
      data,
    );
    if (v !== revision) return;
    const samples = buffer.getChannelData(0);
    for (let i = 0; i < 144; i++) {
      let peak = 0;
      for (
        let j = Math.floor((i * samples.length) / 144);
        j < ((i + 1) * samples.length) / 144;
        j++
      )
        peak = Math.max(peak, Math.abs(samples[j]));
      const bar = document.createElement("i");
      bar.style.height = Math.min(100, 5 + 115 * Math.sqrt(peak)) + "%";
      el("wave").append(bar);
    }
  } catch {
    if (v === revision) el("wave").textContent = "Waveform unavailable";
  }
}
function tick() {
  if (audio.currentTime >= end) {
    audio.pause();
    end = Infinity;
  }
  if (!audio.paused && isFinite(end)) requestAnimationFrame(tick);
}
audio.onplay = tick;
audio.onended = () => (end = Infinity);
function view(next) {
  mode = next;
  el("qa").hidden = mode !== "answers";
  el("query").value = "";
  for (const k of ["all", "high", "notes", "tasks", "answers"])
    el(k).setAttribute("aria-pressed", k === mode);
  el("hint").textContent = {
    tasks:
      "Generate AI notes to extract tasks. Verify owners and dates against the recording.",
    answers: current.question || "Ask a question to find supporting clips.",
    high: "Rule-based suggestions · Select a quote to play it.",
    all: "Select a segment to hear the original audio.",
    notes: "AI notes may contain mistakes. Select a note to check its source.",
  }[mode];
  render();
}
function label(n) {
  return n.kind === "Task"
    ? "Task · " + (n.owner || "Unassigned") + " · " + (n.due || "No deadline")
    : n.kind || "Note";
}
function render() {
  const list = el("cards");
  list.replaceChildren();
  const items =
    mode === "answers"
      ? current.answers || []
      : mode === "tasks"
        ? current.notes.filter((n) => n.kind === "Task")
        : mode === "notes"
          ? current.notes
          : current.rows.map((r, i) => ({ source: i, text: r.text }));
  for (const item of items) {
    const r = current.rows[item.source];
    if (mode === "high" && r.kind === "Context") continue;
    if (!item.text.toLowerCase().includes(el("query").value.toLowerCase()))
      continue;
    const b = document.createElement("button");
    b.innerHTML = "<time></time><div><b></b><span></span></div>";
    b.querySelector("time").textContent = "▶ " + clock(r.start);
    b.querySelector("b").textContent =
      mode === "answers"
        ? "Source " + (item.source + 1)
        : ["tasks", "notes"].includes(mode)
          ? label(item)
          : r.kind;
    b.querySelector("span").textContent = item.text;
    if (["notes", "tasks", "answers"].includes(mode)) {
      const quote = document.createElement("p");
      quote.textContent = "“" + r.text + "”";
      b.querySelector("div").append(quote);
    }
    b.onclick = () => {
      list
        .querySelector("[aria-pressed=true]")
        ?.setAttribute("aria-pressed", false);
      b.setAttribute("aria-pressed", true);
      end = r.end;
      audio.currentTime = r.start;
      audio.play();
    };
    list.append(b);
  }
  if (!list.children.length)
    list.textContent =
      mode === "answers" && !items.length
        ? current.question
          ? "No supported answer found."
          : ""
        : mode === "tasks" && !items.length
          ? "No tasks extracted yet."
          : mode === "notes" && !items.length
            ? "Generate notes with local Ollama."
            : "No matches. Try the transcript or clear the search.";
}
async function busy(message, fn) {
  statusText(message);
  const buttons = ["ask", "generate", "demo", "add", "remove", "rename"].map(
    el,
  );
  buttons.forEach((b) => (b.disabled = true));
  try {
    await fn();
    statusText("");
  } catch (e) {
    statusText(e.message);
  } finally {
    buttons.forEach((b) => (b.disabled = false));
  }
}
const upload = (data) =>
  busy("Preparing transcript… Keep this page open.", async () =>
    refresh((await api("", "POST", data)).id),
  );
el("demo").onclick = () => upload(new URLSearchParams({ demo: "1" }));
el("add").onclick = () => dialog.showModal();
el("cancel").onclick = () => dialog.close();
$("form").onsubmit = (e) => {
  e.preventDefault();
  dialog.close();
  upload(new FormData(e.target));
  e.target.reset();
};
el("generate").onclick = () =>
  busy("Summarizing with local Ollama…", async () => {
    const result = await api("/" + current.id + "/summary", "POST");
    if (current?.id === result.id) {
      current.notes = result.notes;
      view("notes");
    }
  });
el("ask").onclick = () =>
  busy("Looking for evidence…", async () => {
    const question = el("question").value.trim();
    if (!question) throw Error("Enter a question first.");
    const result = await api(
      "/" + current.id + "/ask",
      "POST",
      new URLSearchParams({ question }),
    );
    if (result.id === current?.id) {
      Object.assign(current, result);
      view("answers");
    }
  });
el("remove").onclick = async () => {
  if (
    confirm("Delete this recording, transcript and notes from the library?")
  ) {
    await api("/" + current.id, "DELETE");
    await refresh();
  }
};
el("rename").onclick = async () => {
  const title = prompt("Meeting title", current.title)?.trim();
  if (title) {
    const m = await api(
      "/" + current.id,
      "PATCH",
      new URLSearchParams({ title }),
    );
    await refresh(m.id);
  }
};
el("save").onclick = () => {
  const text = [
    current.title,
    "",
    "AI notes",
    ...current.notes.map(
      (n) =>
        "[" +
        clock(current.rows[n.source].start) +
        "] " +
        label(n) +
        " — " +
        n.text,
    ),
    "",
    "Transcript",
    ...current.rows.map((r) => "[" + clock(r.start) + "] " + r.text),
  ].join("\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  a.download = "meeting-" + current.id + ".txt";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
for (const k of ["high", "all", "notes", "tasks", "answers"]) el(k).onclick = () => view(k);
el("filter").oninput = library;
el("query").oninput = render;
refresh();
