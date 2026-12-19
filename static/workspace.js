function download(blob, name) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}

el("save").onclick = () => {
  el("exportError").textContent = "";
  el("formats").showModal();
};
el("closeFormats").onclick = () => el("formats").close();
for (const button of document.querySelectorAll("[data-fmt]")) {
  button.onclick = async () => {
    const {fmt} = button.dataset;
    const id = current.id;
    button.disabled = true;
    try {
      if (fmt === "txt") saveText();
      else {
        const result = await fetch("/meetings/" + id + "/export/" + fmt + "?lang=" + (chinese ? "zh" : "en"));
        if (!result.ok) throw Error();
        download(await result.blob(), "meeting-" + id + "." + fmt);
      }
      el("formats").close();
    } catch {
      el("exportError").textContent = tr("Export failed. Try again.");
    } finally {
      button.disabled = false;
    }
  };
}

let tasks = [];
function showTasks() {
  const list = el("taskRows");
  list.replaceChildren();
  const filter = el("taskStatus").value;
  const query = el("taskQuery").value.trim().toLowerCase();
  const done = tasks.filter(t => t.note.done).length;
  el("taskCount").textContent = (tasks.length - done) + " " + tr("Open") + " · " + done + " " + tr("Completed");
  for (const task of tasks) {
    const {meeting, title, note, index} = task;
    if (filter !== "any" && (filter === "done") !== !!note.done) continue;
    if (![title, note.text, note.owner, note.due].some(v => v?.toLowerCase().includes(query))) continue;
    const row = document.createElement("div");
    row.innerHTML = '<input type="checkbox"><button><strong></strong><small></small><span></span></button>';
    const check = row.querySelector("input");
    check.checked = !!note.done;
    check.setAttribute("aria-label", note.text);
    row.querySelector("strong").textContent = (note.stale ? tr("Source edited, review") + " · " : "") + note.text;
    row.querySelector("small").textContent = (note.owner || tr("Unassigned")) + " · " + (note.due || tr("No deadline"));
    row.querySelector("span").textContent = title + " ↗";
    row.querySelector("button").onclick = async () => {
      el("board").close();
      if (current?.id !== meeting) await select(meeting);
      if (current?.id !== meeting) return;
      view("all");
      const clip = el("cards").querySelector('[data-source="' + note.source + '"]');
      clip?.focus();
      clip?.scrollIntoView({block:"center"});
    };
    check.onchange = async () => {
      check.disabled = true;
      try {
        const data = new URLSearchParams({index, source:note.source, text:note.text, done:check.checked ? "1" : "0"});
        const result = await api("/" + meeting + "/tasks", "PATCH", data);
        task.note = result.notes[index];
        if (current?.id === meeting) {
          current.notes = result.notes;
          render();
        }
        showTasks();
      } catch (error) {
        check.checked = !!note.done;
        check.disabled = false;
        el("boardError").textContent = tr(error.message);
      }
    };
    list.append(row);
  }
  if (!list.children.length) list.textContent = tr(tasks.length ? "No matching tasks" : "Generate AI notes in a meeting to collect tasks here.");
}
el("inbox").onclick = async () => {
  toggleShelf(false);
  tasks = await api("/tasks");
  el("taskQuery").value = el("boardError").textContent = "";
  el("taskStatus").value = "any";
  showTasks();
  el("board").showModal();
};
el("taskQuery").oninput = el("taskStatus").onchange = showTasks;
el("closeBoard").onclick = () => el("board").close();

const studio = el("studio");
let session;
function studioState(state, message) {
  el("state").textContent = tr(message);
  studio.dataset.state = state;
  el("micSpeech").disabled = state !== "idle";
  el("begin").hidden = state !== "idle";
  el("hold").hidden = el("finish").hidden = !["recording", "paused"].includes(state);
  el("hold").textContent = tr(state === "paused" ? "Resume" : "Pause");
  el("commitAudio").hidden = el("backup").hidden = state !== "ready";
  el("closeStudio").disabled = ["saving", "stopping"].includes(state);
  el("consent").hidden = state !== "idle";
  el("draft").hidden = state === "idle";
}
function releaseMic(s) {
  clearInterval(s.timer);
  s.stream?.getTracks().forEach(track => track.stop());
  s.node?.disconnect();
  if (s.context && s.context.state !== "closed") s.context.close();
  s.pending = null;
  el("level").value = 0;
}
function closeStudio() {
  if (el("closeStudio").disabled) return;
  if (session && !confirm(tr("Discard this unsaved recording?"))) return;
  const old = session;
  session = null;
  if (old) releaseMic(old);
  el("draft").replaceChildren();
  studio.close();
}
studio.oncancel = event => { event.preventDefault(); closeStudio(); };
el("closeStudio").onclick = closeStudio;
window.addEventListener("beforeunload", event => {
  if (session) { event.preventDefault(); event.returnValue = true; }
});
window.addEventListener("pagehide", () => { if (session) releaseMic(session); });
el("record").onclick = el("micStart").onclick = () => {
  audio.pause();
  toggleShelf(false);
  el("micSpeech").value = "auto";
  resetSignal();
  el("timer").textContent = "00:00";
  el("recordTitle").value = el("studioError").textContent = "";
  el("draft").replaceChildren();
  studioState("idle", "Microphone off");
  studio.showModal();
};

async function preview(s, data) {
  if (session !== s || s.stopped) return;
  if (s.previewing) {
    if (s.pending) el("studioError").textContent = tr("Draft is behind. Save for a full transcript.");
    s.pending = data;
    return;
  }
  s.previewing = true;
  try {
    const response = await fetch("/meetings/preview?speech=" + s.language, {
      method:"POST", body:data, headers:{"Content-Type":"application/octet-stream", "X-Echo":"1"},
    });
    if (!response.ok) throw Error();
    const {text} = await response.json();
    if (session !== s || s.stopped || !text) return;
    const line = document.createElement("p");
    line.textContent = text;
    el("draft").append(line);
    el("draft").scrollTop = el("draft").scrollHeight;
  } catch {
    if (session === s && !s.stopped)
      el("studioError").textContent = tr("Draft unavailable. Audio is still recording.");
  } finally {
    s.previewing = false;
    const next = s.pending;
    s.pending = null;
    if (next) preview(s, next);
  }
}

function stopCapture(s) {
  if (session !== s || s.stopped) return;
  s.stopped = true;
  studioState("stopping", "Finishing recording…");
  if (s.recorder.state !== "inactive") s.recorder.stop();
  releaseMic(s);
}
el("begin").onclick = async () => {
  const s = session = {parts:[], bytes:0, elapsed:0, language:el("micSpeech").value};
  studioState("starting", "Waiting for microphone…");
  el("studioError").textContent = "";
  try {
    const type = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/mp4"].find(t => MediaRecorder.isTypeSupported(t));
    if (!type) throw Error();
    s.stream = await navigator.mediaDevices.getUserMedia({audio:true});
    if (session !== s) { releaseMic(s); return; }
    s.ext = type.includes("mp4") ? "m4a" : type.includes("ogg") ? "ogg" : "webm";
    const recorder = s.recorder = new MediaRecorder(s.stream, {mimeType:type, audioBitsPerSecond:64000});
    recorder.ondataavailable = ({data}) => {
      if (session !== s || !data.size) return;
      s.parts.push(data);
      s.bytes += data.size;
      if (s.bytes >= 62 * 1024 * 1024) stopCapture(s);
    };
    recorder.onstop = () => {
      if (session !== s) return;
      stopCapture(s);
      el("studioError").textContent = "";
      s.file = new File(s.parts, "meeting-" + Date.now() + "." + s.ext, {type});
      s.parts = [];
      studioState("ready", "Microphone off");
      if (!s.file.size || s.file.size > 63 * 1024 * 1024) {
        el("commitAudio").hidden = true;
        el("studioError").textContent = tr(s.file.size ? "Recording too large" : "Empty file");
      }
    };
    recorder.onerror = () => stopCapture(s);
    s.stream.getAudioTracks()[0].onended = () => stopCapture(s);
    recorder.start(1000);
    s.started = performance.now();
    studioState("recording", "Recording · Live draft");
    s.timer = setInterval(() => {
      if (recorder.state !== "recording") return;
      el("timer").textContent = clock((s.elapsed + performance.now() - s.started) / 1000).padStart(5,"0");
      if (s.analyser) {
        s.analyser.getFloatTimeDomainData(s.values);
        let power = 0;
        for (const sample of s.values) power += sample * sample;
        el("level").value = Math.min(1, Math.sqrt(power / s.values.length) * 2);
        pushLevel(el("level").value);
      }
    }, 120);
  } catch (error) {
    if (session !== s) return;
    releaseMic(s);
    session = null;
    studioState("idle", "Microphone off");
    el("studioError").textContent = tr(error.name === "NotAllowedError" ? "Allow microphone access to record." : "Recording unavailable. Check the microphone and browser.");
    return;
  }
  try {
    s.context = new AudioContext({sampleRate:16000});
    const source = s.context.createMediaStreamSource(s.stream);
    s.analyser = s.context.createAnalyser();
    s.values = new Float32Array(s.analyser.fftSize);
    source.connect(s.analyser);
    await s.context.audioWorklet.addModule("/static/pcm.js");
    if (session !== s || s.stopped) return;
    s.node = new AudioWorkletNode(s.context, "draft-input");
    s.node.port.onmessage = event => preview(s, event.data);
    s.node.port.postMessage(s.recorder.state === "recording");
    source.connect(s.node).connect(s.context.destination);
    await s.context.resume();
  } catch {
    if (session === s && !s.stopped) el("studioError").textContent = tr("Draft unavailable. Audio is still recording.");
  }
};
el("hold").onclick = () => {
  const s = session;
  const resume = s.recorder.state === "paused";
  if (resume) {
    s.started = performance.now();
    s.recorder.resume();
  } else {
    s.elapsed += performance.now() - s.started;
    s.recorder.pause();
    el("level").value = 0;
  }
  s.node?.port.postMessage(resume);
  studioState(resume ? "recording" : "paused", resume ? "Recording · Live draft" : "Paused");
};
el("finish").onclick = () => stopCapture(session);
el("backup").onclick = () => download(session.file, session.file.name);
el("commitAudio").onclick = async () => {
  const s = session;
  const data = new FormData();
  data.append("audio", s.file);
  data.append("speech", s.language);
  data.append("title", el("recordTitle").value.trim() || s.file.name.split(".")[0]);
  studioState("saving", "Preparing transcript…");
  el("studioError").textContent = "";
  await busy("Preparing transcript…", async () => {
    try {
      const result = await api("", "POST", data, () => {
        session = null;
        studio.close();
        el("draft").replaceChildren();
      });
      await refresh(result.id);
    } catch (error) {
      if (session !== s) throw error;
      studioState("ready", "Microphone off");
      el("studioError").textContent = tr(error.message);
    }
  });
  await showImports();
};
