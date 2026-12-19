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
let latestStatus = "";
function statusText(message) {
  latestStatus = message;
  el("status").textContent = tr(message);
}
async function api(path = "", method = "GET", body, accepted, update) {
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
    accepted?.(data.job);
    if (!path || path.startsWith("/imports/")) await showImports();
    for (;;) {
      const job = await api("/jobs/" + data.job);
      if (job.cancelled) return {cancelled:true};
      if (job.result) {
        if (job.result.error) throw Error(job.result.error);
        return job.result;
      }
      if (update) update(job);
      else statusText(job.state);
      await new Promise((resolve) => setTimeout(resolve, 550));
    }
  }
  return data;
}
window.onunhandledrejection = (e) => statusText(e.reason.message);
let importRevision = 0;
async function showImports() {
  const version = ++importRevision;
  const pending = await api("/imports");
  if (version !== importRevision) return;
  el("pending").hidden = !pending.length;
  el("imports").replaceChildren();
  for (const { token, title } of pending) {
    const row = document.createElement("div");
    const name = document.createElement("strong");
    name.textContent = title;
    const retry = document.createElement("button");
    retry.textContent = tr("Retry / track");
    retry.disabled = el("add").disabled;
    retry.onclick = () => upload(undefined, "/imports/" + token);
    const discard = document.createElement("button");
    discard.textContent = tr("Discard");
    discard.onclick = async () => {
      if (!confirm(tr("Cancel this import and discard its local recording?"))) return;
      try {
        await api("/imports/" + token, "DELETE");
      } finally {
        await showImports();
      }
    };
    row.append(name, retry, discard);
    el("imports").append(row);
  }
}
function library(hits = null) {
  if (!hits) scheduleSearch();
  const list = el("library");
  list.replaceChildren();
  for (const m of meetings) {
    const hit = hits?.find((item) => item.id === m.id);
    if (!hit && !m.title.toLowerCase().includes(el("filter").value.trim().toLowerCase()))
      continue;
    const b = document.createElement("button");
    const name = document.createElement("span");
    name.textContent = m.title;
    if (hit) {
      const excerpt = document.createElement("small");
      excerpt.textContent = hit.text;
      name.append(excerpt);
    }
    if (!hit) {
      const date = document.createElement("small");
      date.textContent = new Date(m.created.replace(" ", "T") + "Z").toLocaleDateString(
        chinese ? "zh-CN" : "en-US", {month:"short", day:"numeric", year:"numeric"});
      name.append(date);
    }
    b.title = m.title;
    b.append(icon("wave"), name);
    b.setAttribute("aria-pressed", m.id === current?.id);
    b.onclick = async () => {
      toggleShelf(false);
      if (m.id !== current?.id) await select(m.id);
      if (hit && current?.id === m.id) {
        view("all");
        const card = el("cards").querySelector('[data-source="' + hit.source + '"]');
        card?.focus();
        card?.scrollIntoView({block:"center"});
      }
    };
    list.append(b);
  }
  if (meetings.length && !list.children.length)
    list.textContent = tr("No meetings found");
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
  speakerFilter = null;
  decodedDuration = 0;
  current = m;
  drawAnalysis();
  window.scrollTo(0, 0);
  el("more").open = false;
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
  showDate();
  audio.src = "/meetings/" + id + "/audio";
  audio.load();
  el("wave").replaceChildren();
  // Long recordings use the transcript timeline without decoding another audio copy.
  if (m.rows.at(-1)?.end > 900) {
    decodedDuration = m.rows.reduce((last, row) => Math.max(last, row.end), 0);
    drawActivity(m.rows, decodedDuration);
    syncPlayer();
  } else {
    drawWave(audio.src, v);
  }
  view(m.notes.length ? "notes" :
    m.rows.some((row) => row.kind !== "Context") ? "high" : "all");
}
function drawActivity(rows, duration) {
  // Show transcript coverage in each time bin, independent of recording volume.
  const bins = new Float32Array(144);
  const step = duration / bins.length;
  let covered = 0;
  for (const row of rows) {
    const start = Math.max(row.start, covered);
    if (start >= row.end) continue;
    for (let i = Math.floor(start / step); i < bins.length && i * step < row.end; i++) {
      bins[i] += (Math.min(row.end, (i + 1) * step) - Math.max(start, i * step)) / step;
    }
    covered = Math.max(covered, row.end);
  }
  for (const fraction of bins) {
    const bar = document.createElement("i");
    bar.style.height = (5 + 75 * fraction) + "%";
    el("wave").append(bar);
  }
}
async function drawWave(url, v) {
  try {
    const data = await (await fetch(url)).arrayBuffer();
    if (v !== revision) return;
    const buffer = await new OfflineAudioContext(1, 1, 8000).decodeAudioData(
      data,
    );
    if (v !== revision) return;
    decodedDuration = buffer.duration;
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
    syncPlayer();
  } catch {
    if (v === revision) el("wave").textContent = tr("Waveform unavailable");
  }
}
let frame;
function tick() {
  cancelAnimationFrame(frame);
  if (audio.currentTime >= end) {
    audio.pause();
    audio.currentTime = end;
    end = Infinity;
  }
  if (!audio.paused && isFinite(end)) frame = requestAnimationFrame(tick);
}
audio.onplay = audio.ontimeupdate = tick;
audio.onended = () => (end = Infinity);
function showDate() {
  const date = new Date(current.created.replace(" ", "T") + "Z");
  el("date").textContent = date.toLocaleDateString(chinese ? "zh-CN" : "en-US", {
    month: "short", day: "numeric", year: "numeric",
  });
  el("segments").textContent = current.rows.length +
    (chinese ? " 个片段" : current.rows.length === 1 ? " segment" : " segments");
}
let checkWording = false;
el("reviewSpeech").onclick = () => {
  checkWording = !checkWording;
  render();
};
function view(next, keepSearch = false) {
  if (!keepSearch) checkWording = false;
  if (!keepSearch) speakerFilter = null;
  mode = next;
  el("voices").hidden = mode !== "all";
  if (mode === "all") drawShares();
  el("qa").hidden = mode !== "answers";
  el("generate").hidden = mode === "answers";
  if (mode === "answers" && !keepSearch) el("question").focus();
  if (!keepSearch) el("query").value = "";
  for (const k of ["all", "high", "notes", "tasks", "answers"])
    el(k).setAttribute("aria-pressed", k === mode);
  const hints = {
    tasks: current.notes.some(n => n.kind === "Task") ? "Select a task to hear its source. Use the checkbox to mark it complete." :
      "Generate AI notes to extract tasks. Verify owners and dates against the recording.",
    answers: "Ask a question to find supporting clips.",
    high: "Rule-based suggestions · Select a quote to play it.",
    all: "Select a segment to hear the original audio.",
    notes: "AI notes may contain mistakes. Select a note to check its source.",
  };
  el("hint").textContent = mode === "answers" && current.question
    ? current.question : tr(hints[mode]);
  render();
}
function label(n) {
  const title = n.kind === "Task"
    ? tr("Task") + " · " + (n.owner || tr("Unassigned")) + " · " + (n.due || tr("No deadline"))
    : tr(n.kind || "Note");
  return n.stale ? tr("Source edited, review") + " · " + title : title;
}
let matchIndex = -1;
function showMatch(step) {
  const hits = el("cards").querySelectorAll("button[data-source]");
  if (!hits.length) return;
  if (matchIndex >= 0) hits[matchIndex]?.classList.remove("activeMatch");
  if (matchIndex === -1 && step < 0) matchIndex = 0;
  matchIndex = (matchIndex + step + hits.length) % hits.length;
  const target = hits[matchIndex];
  target.classList.add("activeMatch");
  target.scrollIntoView({block:"center"});
  el("matchCount").textContent = (matchIndex + 1) + " / " + hits.length;
}
el("previousMatch").onclick = () => showMatch(-1);
el("nextMatch").onclick = () => showMatch(1);
el("query").onkeydown = event => {
  if (event.key === "Enter" && !event.isComposing && !el("matches").hidden) {
    event.preventDefault();
    showMatch(event.shiftKey ? -1 : 1);
  }
};
function highlight(node, pattern) {
  const text = node.textContent;
  const pieces = text.split(pattern);
  if (pieces.length === 1) return;
  node.replaceChildren();
  pieces.forEach((part, i) => {
    if (i % 2 === 0) return node.append(part);
    const mark = document.createElement("mark");
    mark.textContent = part;
    node.append(mark);
  });
}
function render() {
  const term = el("query").value.trim();
  const pattern = term && new RegExp("(" + term.replace(/[.*+?^$(){}|[\]\\]/g, "\\$&") + ")", "iu");
  matchIndex = -1;
  let matches = 0;
  window.drawOverview?.();
  const flagged = current.rows.filter(row => row.uncertain).length;
  const review = el("reviewSpeech");
  review.hidden = mode !== "all" || !flagged;
  review.setAttribute("aria-pressed", checkWording);
  review.querySelector("strong").textContent = flagged;
  if (mode === "all") el("hint").textContent = tr(checkWording
    ? "Whisper was unsure about some words. Play a clip to check them."
    : "Select a segment to hear the original audio.");
  const list = el("cards");
  list.replaceChildren();
  const order = ["Decision", "Task", "Question", "Note"];
  const items =
    mode === "answers"
      ? current.answers || []
      : mode === "tasks"
        ? current.notes.filter((n) => n.kind === "Task")
        : mode === "notes"
          ? [...current.notes].sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind))
          : current.rows.map((r, i) => ({ source: i, text: r.text }));


  let lastKind;
  for (const item of items) {
    const r = current.rows[item.source];
    if (mode === "all" && checkWording && !r.uncertain) continue;
    if (mode === "high" && r.kind === "Context") continue;
    if (mode === "all" && speakerFilter !== null && speakerKey(r) !== speakerFilter) continue;
    if (pattern && ![item.text, r.speaker, item.owner, item.due].some(v => pattern.test(v || "")))
      continue;
    const b = document.createElement("button");
    b.innerHTML = "<time></time><div><b></b><span></span></div>";
    if (mode === "notes" && item.kind !== lastKind) {
      const heading = document.createElement("h3");
      heading.textContent = tr(({Decision:"Decisions", Task:"Tasks", Question:"Open questions", Note:"Key points"})[item.kind] || "Key points");
      heading.dataset.kind = item.kind;
      list.append(heading);
      lastKind = item.kind;
    }
    b.dataset.source = item.source;
    b.dataset.from = r.start;
    b.dataset.to = r.end;
    const kind = item.kind || r.kind;
    if (["Task", "Action", "Decision"].includes(kind)) b.classList.add(kind);
    b.querySelector("time").append(icon("play"), clock(r.start));
    b.querySelector("b").textContent =
      mode === "answers"
        ? tr("Source") + " " + (item.source + 1)
        : ["tasks", "notes"].includes(mode)
          ? label(item)
          : tr(r.kind);
    b.querySelector("span").textContent = item.text;
    if (r.original && mode === "all") {
      const badge = document.createElement("small");
      badge.textContent = tr("Edited");
      b.querySelector("b").after(badge);
    }
    if (r.uncertain) {
      const cue = document.createElement("em");
      cue.className = "reviewCue";
      cue.textContent = tr("Check wording");
      b.querySelector("b").after(cue);
    }
    if (["notes", "tasks", "answers"].includes(mode)) {
      const quote = document.createElement("p");
      quote.textContent = "“" + r.text + "”";
      b.querySelector("div").append(quote);
    }
    b.onclick = () => {
      if (b.classList.contains("playing")) {
        audio.pause();
        return;
      }
      end = r.end;
      audio.currentTime = r.start;
      playAudio();
      tick();
    };
    appendCard(list, b, item, r);
    if (pattern) {
      matches++;
      for (const node of b.querySelectorAll("span, p, small, b")) {
        if (!node.children.length) highlight(node, pattern);
      }
    }
  }
  syncPlayer();
  el("matches").hidden = !matches;
  el("matchCount").textContent = matches + " " + tr("matches");
  if (!list.children.length)
    list.textContent =
      mode === "answers" && !items.length
        ? current.question
          ? tr("No supported answer found.")
          : ""
        : mode === "tasks" && !items.length
          ? tr("No tasks extracted yet.")
          : mode === "notes" && !items.length
            ? tr("Generate notes with local Ollama.")
            : tr("No matches. Try the transcript or clear the search.");
}
async function busy(message, fn) {
  statusText(message);
  const buttons = ["ask", "generate", "demo", "add", "remove", "rename", "try", "start", "submit", "group", "record", "micStart"].map(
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
async function upload(data, path = "") {
  await busy("Preparing transcript…", async () => {
    toggleShelf(false);
    await refresh((await api(path, "POST", data)).id);
  });
  await showImports();
}
el("home").onclick = () => {
  toggleShelf(false);
  el("filter").value = "";
  select(null);
};
el("demo").onclick = () => upload(new URLSearchParams({ demo: "1" }));
el("try").onclick = () => el("demo").click();
el("start").onclick = () => el("add").click();
el("add").onclick = () => {
  $("form").reset();
  updateFile();
  dialog.showModal();
};
el("cancel").onclick = () => dialog.close();
$("form").onsubmit = (e) => {
  e.preventDefault();
  if (!updateFile() || el("add").disabled) return;
  dialog.close();
  upload(new FormData(e.target));
  e.target.reset();
};
let analysis;
function drawAnalysis() {
  const task = analysis;
  const panel = el("analysis");
  panel.hidden = !task || task.id !== current?.id;
  if (panel.hidden) return;
  const job = task.job;
  panel.classList.toggle("failed", !!task.error);
  el("analysisTitle").textContent = tr(task.question ? "Finding evidence" : "Live notes");
  el("elapsedAI").textContent = clock((task.finished ?? performance.now()) / 1000 - task.start / 1000);
  el("stageAI").textContent = tr(task.error || (task.stopping ? "Stopping…" : job.state));
  el("retryAI").hidden = el("closeAI").hidden = !task.error;
  el("stopAI").hidden = !!task.error;
  el("stopAI").disabled = !task.token || task.stopping || job.cancellable === false;
  const bar = el("progressAI");
  bar.hidden = !!task.error;
  if (job.total > 1) {
    bar.max = job.total;
    bar.value = job.part - 1;
  } else bar.removeAttribute("value");
  const list = el("previewAI");
  const entries = task.error || task.stopping ? [] : job.preview || [];
  const key = JSON.stringify([task.id, job.part, entries]);
  if (task.rendered === key) return;
  task.rendered = key;
  if (task.lastPart !== job.part || !entries.length) list.replaceChildren();
  task.lastPart = job.part;
  for (const note of entries.slice(list.childElementCount)) {
    const row = current.rows[note.source];
    if (!row) continue;
    const li = document.createElement("li");
    const time = document.createElement("time");
    time.textContent = clock(row.start);
    const text = document.createElement("span");
    text.textContent = note.text;
    li.append(time, text);
    list.append(li);
  }
}
function analyzeMeeting(question = "") {
  const task = {id:current.id, question, start:performance.now(), job:{state:"Queued"}};
  analysis = task;
  el("previewAI").replaceChildren();
  drawAnalysis();
  return busy("", async () => {
    const timer = setInterval(drawAnalysis, 1000);
    try {
      const result = await api("/" + task.id + (question ? "/ask" : "/summary"), "POST",
        question ? new URLSearchParams({question}) : undefined,
        token => { task.token = token; drawAnalysis(); },
        job => { task.job = job; drawAnalysis(); });
      analysis = null;
      if (result.cancelled) throw Error("Cancelled");
      if (current?.id === task.id) {
        Object.assign(current, result);
        view(question ? "answers" : "notes");
      }
    } catch (e) {
      if (!analysis) throw e;
      task.error = e.message;
      task.finished = performance.now();
    } finally {
      clearInterval(timer);
      drawAnalysis();
    }
  });
}
el("stopAI").onclick = async () => {
  const task = analysis;
  task.stopping = true;
  drawAnalysis();
  try {
    const res = await fetch("/meetings/jobs/" + task.token, {method:"DELETE",headers:{"X-Echo":"1"}});
    if (!res.ok && res.status !== 409) throw Error();
  } catch {
    task.stopping = false;
    if (task === analysis) statusText("Cancel failed. Try again.");
  }
  drawAnalysis();
};
el("closeAI").onclick = () => { analysis = null; drawAnalysis(); };
el("retryAI").onclick = () => {
  if (analysis.question) el("question").value = analysis.question;
  analyzeMeeting(analysis.question);
};
el("generate").onclick = () => {
  if (current.notes.some((n) => n.done) &&
      !confirm(tr("Regenerate notes? Only unchanged tasks keep their completion status."))) return;
  return analyzeMeeting();
};
el("ask").onclick = () => {
  const question = el("question").value.trim();
  if (!question) return statusText("Enter a question first.");
  return analyzeMeeting(question);
};
el("remove").onclick = async () => {
  if (
    confirm(tr("Delete this recording, transcript and notes from the library?"))
  ) {
    await api("/" + current.id, "DELETE");
    await refresh();
  }
};
el("rename").onclick = async () => {
  const title = prompt(tr("Meeting title"), current.title)?.trim();
  if (title) {
    const m = await api(
      "/" + current.id,
      "PATCH",
      new URLSearchParams({ title }),
    );
    if (m.id === current?.id) {
      current.title = el("title").textContent = m.title;
      meetings.find((row) => row.id === m.id).title = m.title;
      library();
    }
  }
};
function saveText() {
  const text = [
    current.title,
    "",
    tr("AI notes"),
    ...current.notes.map(
      (n) =>
        "[" +
        clock(current.rows[n.source].start) +
        "] " +
        (n.kind === "Task" ? (n.done ? "[x] " : "[ ] ") : "") + label(n) +
        " — " +
        n.text,
    ),
    "",
    tr("Transcript"),
    ...current.rows.map((r) => "[" + clock(r.start) + "] " + (r.speaker ? speakerText(r) + " — " : "") + r.text),
  ].join("\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  a.download = "meeting-" + current.id + ".txt";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
for (const k of ["high", "all", "notes", "tasks", "answers"]) el(k).onclick = () => view(k);
el("filter").oninput = () => library();
el("query").oninput = render;
function localize() {
  translateTemplate();
  window.refreshModelLabels?.();
  drawAnalysis();
  updateFile();
  library();
  syncPlayer();
  statusText(latestStatus);
  if (current) {
    showDate();
    view(mode, true);
    if (!el("wave").children.length && el("wave").textContent)
      el("wave").textContent = tr("Waveform unavailable");
  }
  showImports();
}
el("language").onclick = () => {
  chinese = !chinese;
  localize();
  try { localStorage.setItem("language", document.documentElement.lang); } catch {}
};
function toggleShelf(open) {
  el("side").classList.toggle("open", open);
  el("menu").setAttribute("aria-expanded", open);
}
el("menu").onclick = () => toggleShelf(!el("side").classList.contains("open"));
el("question").onkeydown = (event) => {
  if (event.key === "Enter" && !event.isComposing) el("ask").click();
};
document.addEventListener("click", (event) => {
  if (!event.target.closest("summary")) el("more").open = false;
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !dialog.open) {
    el("more").open = false;
    toggleShelf(false);
  }
});

const fileInput = $('input[type="file"]');
function updateFile() {
  const file = fileInput.files[0];
  el("fileName").textContent = file?.name || tr("Choose a file");
  const error = !file ? "" : !/\.(wav|m4a|ogg|mp3|webm)$/i.test(file.name)
    ? "Unsupported file format" : file.size > 63 * 1024 * 1024
      ? "Recording too large" : !file.size ? "Empty file" : "";
  el("fileError").textContent = tr(error);
  return !!file && !error;
}
fileInput.onchange = updateFile;
document.ondragover = (event) => {
  if (!event.dataTransfer.types.includes("Files")) return;
  event.preventDefault();
  document.body.classList.add("dragging");
};
document.ondragleave = (event) => {
  if (!event.relatedTarget) document.body.classList.remove("dragging");
};
document.ondrop = (event) => {
  event.preventDefault();
  document.body.classList.remove("dragging");
  if ($("dialog[open]") && !dialog.open) return;
  if (el("add").disabled || !event.dataTransfer.files.length) return;
  if (!dialog.open) el("add").click();
  if (event.dataTransfer.files.length !== 1) {
    fileInput.value = "";
    updateFile();
    el("fileError").textContent = tr("Choose one recording");
    return;
  }
  fileInput.files = event.dataTransfer.files;
  updateFile();
};

// Decorative curves on the welcome screen are separate from the audio waveform.
const art = document.createElementNS("http://www.w3.org/2000/svg", "svg");
art.setAttribute("viewBox", "0 0 720 180");
for (let i = 0; i < 34; i++) {
  const curve = document.createElementNS(art.namespaceURI, "path");
  curve.setAttribute("d", `M0 90 C130 90 140 ${5+i*5} 230 ${55+i*2}
    S340 ${195-i*6} 440 ${90-i} S565 ${185-i*5} 720 90`);
  curve.setAttribute("opacity", 0.24 + i / 80);
  art.append(curve);
}
$(".art").append(art);
setupPlayer();
localize();
refresh();
