let speakerFilter = null;
let searchTimer, searchVersion = 0;
function scheduleSearch() {
  clearTimeout(searchTimer);
  const version = ++searchVersion;
  const q = el("filter").value.trim();
  if (!q) return;
  searchTimer = setTimeout(async () => {
    const hits = await api("/search", "POST", new URLSearchParams({q}));
    if (searchVersion === version) library(hits);
  }, 240);
}

function speakerKey(row) {
  return (row.suggested ? "draft:" : "confirmed:") + (row.speaker || "");
}
function speakerText(row) {
  if (row.suggested) return row.speaker.replace(/^Voice /, tr("Voice ")) + " · " + tr("Review");
  return row.speaker || tr("Unlabeled");
}

function drawShares() {
  const groups = new Map();
  let confirmed = 0, total = 0;
  for (const row of current.rows) {
    const key = speakerKey(row);
    if (!groups.has(key)) groups.set(key, {name:speakerText(row), seconds:0, end:0});
    const group = groups.get(key);
    // Rows are sorted by start. Count overlapping intervals once per voice.
    const seconds = Math.max(0, row.end - Math.max(group.end, row.start));
    group.end = Math.max(group.end, row.end);
    group.seconds += seconds;
    total += seconds;
    if (row.speaker && !row.suggested) confirmed++;
  }
  const shares = el("shares");
  shares.replaceChildren();
  if (!groups.has(speakerFilter)) speakerFilter = null;
  for (const [key, group] of groups) {
    const button = document.createElement("button");
    const percent = total ? group.seconds / total * 100 : 0;
    button.innerHTML = "<span></span><i><i></i></i><small></small>";
    button.querySelector("span").textContent = group.name;
    button.querySelector("i i").style.width = percent + "%";
    button.querySelector("small").textContent =
      clock(Math.round(group.seconds)) + " · " + Math.round(percent) + "%";
    button.setAttribute("aria-pressed", key === speakerFilter);
    button.onclick = () => {
      speakerFilter = speakerFilter === key ? null : key;
      drawShares();
      render();
      [...shares.children][[...groups.keys()].indexOf(key)].focus({preventScroll:true});
    };
    shares.append(button);
  }
  el("coverage").textContent = confirmed + "/" + current.rows.length + " " +
    tr("confirmed · Estimated from segment lengths. Select a row to filter.");
}

function appendCard(list, button, item, row) {
  if (row.speaker) {
    const speaker = document.createElement("small");
    speaker.textContent = speakerText(row);
    button.querySelector("b").after(speaker);
  }
  if (mode !== "all" && item.kind !== "Task") {
    list.append(button);
    return;
  }
  const wrap = document.createElement("div");
  wrap.className = "editable";
  const action = document.createElement("button");
  action.className = "edit";
  if (mode === "all") {
    action.append(icon("edit"));
    action.title = tr("Label speaker");
    action.setAttribute("aria-label", action.title + " · " + clock(row.start));
    action.onclick = () => editSpeaker(item.source);
  } else {
    action.append(icon("check"));
    action.title = tr(item.done ? "Mark incomplete" : "Mark complete");
    action.setAttribute("aria-label", action.title);
    action.setAttribute("aria-pressed", !!item.done);
    wrap.classList.toggle("done", !!item.done);
    action.onclick = async () => {
      const meeting = current;
      action.disabled = true;
      try {
        const data = new URLSearchParams({
          index:meeting.notes.indexOf(item), source:item.source,
          text:item.text, done:item.done ? "0" : "1",
        });
        const result = await api("/" + meeting.id + "/tasks", "PATCH", data);
        if (current === meeting) {
          current.notes = result.notes;
          render();
        }
      } finally {
        action.disabled = false;
      }
    };
  }
  wrap.append(button, action);
  if (mode === "all") {
    const editText = document.createElement("button");
    editText.className = "correctText";
    editText.append(icon("text"), tr("Edit transcript"));
    editText.onclick = () => correctTranscript(item.source);
    wrap.append(editText);
  }
  list.append(wrap);
}

function editSpeaker(source) {
  const meeting = current;
  const row = meeting.rows[source];
  const edit = el("editor");
  el("excerpt").textContent = clock(row.start) + " · " + row.text;
  el("person").value = row.speaker || "";
  el("batch").hidden = !row.speaker;
  el("together").checked = false;
  el("editError").textContent = "";
  el("names").replaceChildren();
  for (const name of new Set(meeting.rows.filter(r => !r.suggested).map(r => r.speaker))) {
    if (name) el("names").append(new Option(name, name));
  }
  el("dismiss").onclick = () => edit.close();
  el("editForm").onsubmit = async (event) => {
    event.preventDefault();
    const data = new URLSearchParams({
      source, previous:row.speaker || "", draft:row.suggested ? "1" : "0",
      name:el("person").value.trim(), group:el("together").checked ? "1" : "0",
    });
    el("apply").disabled = true;
    try {
      const result = await api("/" + meeting.id + "/speakers", "PATCH", data);
      if (current === meeting) {
        current.rows = result.rows;
        speakerFilter = null;
        drawShares();
        render();
        library();
      }
      edit.close();
    } catch (error) {
      el("editError").textContent = tr(error.message);
    } finally {
      el("apply").disabled = false;
    }
  };
  edit.showModal();
  el("person").select();
}

document.getElementById("group").onclick = () => {
  const meeting = current;
  busy("Grouping voices…", async () => {
    const result = await api("/" + meeting.id + "/speakers", "POST",
      new URLSearchParams({count:el("count").value}));
    if (current === meeting) {
      meeting.rows = result.rows;
      speakerFilter = null;
      drawShares();
      render();
      library();
    }
  });
};


const termsDialog = document.getElementById("termsDialog");
const correction = document.getElementById("correction");
let savedTerms = [];
let termRequest = 0;
async function fetchTerms() {
  const version = ++termRequest;
  const result = await api("/glossary");
  if (version === termRequest) savedTerms = result.terms;
}
function drawTerms() {
  const field = el("wording");
  const chips = el("termChips");
  chips.replaceChildren();
  for (const term of savedTerms) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.textContent = term;
    chip.onclick = () => {
      field.setRangeText(term, field.selectionStart, field.selectionEnd, "end");
      field.focus();
    };
    chips.append(chip);
  }
}
async function openTerms() {
  toggleShelf(false);
  el("termsError").textContent = "";
  el("terms").value = "";
  el("terms").disabled = el("saveTerms").disabled = true;
  termsDialog.showModal();
  try {
    await fetchTerms();
    el("terms").value = savedTerms.join("\n");
    el("terms").disabled = el("saveTerms").disabled = false;
    if (termsDialog.open) el("terms").focus();
  } catch (e) {
    el("termsError").textContent = tr(e.message);
  }
}
document.getElementById("vocabulary").onclick = openTerms;
document.getElementById("editTerms").onclick = openTerms;
document.getElementById("cancelTerms").onclick = () => termsDialog.close();
document.getElementById("termsForm").onsubmit = async event => {
  event.preventDefault();
  el("saveTerms").disabled = true;
  try {
    const result = await api("/glossary", "PUT", new URLSearchParams({
      terms:el("terms").value, previous:savedTerms.join("\n")
    }));
    savedTerms = result.terms;
    termsDialog.close();
    if (correction.open) drawTerms();
  } catch (e) {
    el("termsError").textContent = tr(e.message);
  } finally {
    el("saveTerms").disabled = false;
  }
};

function correctTranscript(source) {
  const meeting = current;
  const row = meeting.rows[source];
  const field = el("wording");
  el("correctionError").textContent = "";
  field.value = row.text;
  el("restoreText").hidden = !row.original;
  el("restoreText").onclick = () => { field.value = row.original; field.focus(); };
  el("noteWarning").hidden = !meeting.notes.some(note => note.source === source);
  el("replaySource").querySelector("time").textContent = clock(row.start) + " – " + clock(row.end);
  el("replaySource").onclick = () => {
    end = row.end;
    audio.currentTime = row.start;
    playAudio();
    tick();
  };
  el("cancelCorrection").onclick = () => correction.close();
  correction.onclose = () => audio.pause();
  el("termChips").replaceChildren();
  correction.showModal();
  field.focus();
  fetchTerms().then(drawTerms).catch(e => el("correctionError").textContent = tr(e.message));
  el("correctionForm").onsubmit = async event => {
    event.preventDefault();
    const text = field.value.replace(/[\r\n]+/g, " ").trim();
    if (text === row.text) return correction.close();
    el("saveCorrection").disabled = true;
    try {
      const result = await api("/" + meeting.id + "/transcript", "PATCH",
        new URLSearchParams({source, previous:row.text, text}));
      if (meeting === current) {
        Object.assign(current, result);
        delete current.answers;
        delete current.question;
        drawShares();
        render();
        library();
      }
      correction.close();
    } catch (error) {
      el("correctionError").textContent = tr(error.message);
    } finally {
      el("saveCorrection").disabled = false;
    }
  };
}
