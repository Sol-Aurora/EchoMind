const paths = {
  plus: "M12 5v14M5 12h14",
  list: "M4 6h16M4 12h16M4 18h16",
  lock: "M6 10h12a1 1 0 0 1 1 1v9H5v-9a1 1 0 0 1 1-1M8 10V7a4 4 0 0 1 8 0v3M12 14v2",
  folder: "M3 19V5h7l2 3h9v11zM3 10h18",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  sample: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M10 8.5l5 3.5-5 3.5z",
  upload: "M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5",
  export: "M12 3v13m-5-5 5 5 5-5M4 15v5h16v-5",
  more: "M5 12h.2M12 12h.2M19 12h.2",
  edit: "M4 20l4-1L21 6l-3-3L5 16zM15 6l3 3",
  trash: "M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
  calendar: "M4 5h16v15H4zM8 3v4m8-4v4M4 10h16",
  clock: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2",
  text: "M4 4h16v16H4zM8 8h8m-8 4h8m-8 4h5",
  back: "M8 3 4 7l4 4M4 7h10a7 7 0 1 1-7 10",
  forward: "m16 3 4 4-4 4m4-4H10a7 7 0 1 0 7 10",
  play: "M7 4 20 12 7 20Z", pause: "M6 5h4v14H6zM14 5h4v14h-4z",
  sound: "M3 9h4l5-4v14l-5-4H3zM16 9q3 3 0 6m3-9q5 6 0 12",
  muted: "M3 9h4l5-4v14l-5-4H3zM16 10l5 5m0-5-5 5",
  bolt: "M14 2 4 14h7l-1 8 10-13h-7z",
  spark: "M10 4q0 8 8 9-8 1-8 9-1-8-9-9 8-1 9-9zM19 2v6m-3-3h6",
  check: "M19 12v8H4V5h10M8 11l4 4 9-10",
  chat: "M4 18V6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-5 3zM8 9h8m-8 4h5",
  send: "M3 10 21 3l-7 18-3-8zM11 13 21 3",
  moon: "M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11Z",
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2",
  wave: "M3 10v4m4-8v12m5-15v18m5-14v10m4-7v4",
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", paths[name]);
  if (["play","pause"].includes(name)) path.setAttribute("fill","currentColor");
  if (name === "more") path.setAttribute("stroke-width","3.6");
  svg.append(path);
  return svg;
}
for (const node of document.querySelectorAll("[data-icon]"))
  node.prepend(icon(node.dataset.icon));

let decodedDuration = 0;
function playbackLength() {
  return Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : decodedDuration;
}
async function playAudio() {
  try {
    await audio.play();
  } catch (error) {
    // Switching clips or pausing during startup interrupts a pending play().
    if (error.name !== "AbortError") statusText("Audio unavailable");
  }
}
function setupPlayer() {
  const seek = el("seek");
  const prefersDark = matchMedia("(prefers-color-scheme: dark)");
  let theme;
  try { theme = localStorage.getItem("theme"); } catch {}
  function paintTheme() {
    const dark = theme ? theme === "dark" : prefersDark.matches;
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    el("theme").replaceChildren(icon(dark ? "sun" : "moon"));
  }
  paintTheme();
  prefersDark.onchange = paintTheme;
  el("theme").onclick = () => {
    theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    paintTheme();
    try { localStorage.setItem("theme", theme); } catch {}
  };
  function position(value) {
    end = Infinity;
    if (playbackLength())
      audio.currentTime = Math.min(playbackLength(), Math.max(0, value));
    syncPlayer();
  }
  seek.oninput = () => position(seek.valueAsNumber);
  // A sub-step offset may already display as zero, suppressing the range input event.
  seek.onkeydown = event => {
    if (event.key !== "Home" && event.key !== "End") return;
    event.preventDefault();
    position(event.key === "Home" ? 0 : playbackLength());
  };
  el("back").onclick = () => position(audio.currentTime - 5);
  el("forward").onclick = () => position(audio.currentTime + 5);
  el("play").onclick = () => audio.paused ? playAudio() : audio.pause();
  el("mute").onclick = () => { audio.muted = !audio.muted; };
  el("speed").onclick = () => {
    const speeds = [1, 1.25, 1.5, 2, 0.75];
    audio.defaultPlaybackRate = audio.playbackRate =
      speeds[(speeds.indexOf(audio.playbackRate) + 1) % speeds.length];
  };
  for (const event of ["timeupdate","loadedmetadata","play","pause","ended",
    "volumechange","ratechange","emptied","seeked","durationchange"])
    audio.addEventListener(event, syncPlayer);
  audio.onerror = () => { if (audio.hasAttribute("src")) statusText("Audio unavailable"); };
  document.addEventListener("keydown", (event) => {
    if (event.target !== document.body || !current || $("dialog[open]") || event.repeat) return;
    if (event.code === "Space") {
      event.preventDefault();
      el("play").click();
    }
  });
}
function syncPlayer() {
  const time = audio.currentTime;
  const duration = playbackLength();
  el("duration").lastChild.textContent = el("total").textContent = clock(duration);
  el("elapsed").textContent = clock(time);
  el("seek").max = duration || 1;
  el("seek").value = time;
  el("seek").setAttribute("aria-valuetext", clock(time) + " / " + clock(duration));
  const ratio = duration ? time / duration : 0;
  el("needle").style.left = ratio * 100 + "%";
  const bars = el("wave").children;
  for (let i = 0; i < bars.length; i++)
    bars[i].classList.toggle("played", i < ratio * bars.length);
  for (const row of el("cards").querySelectorAll("[data-from]")) {
    const active = !audio.paused && time >= +row.dataset.from && time < +row.dataset.to;
    if (active !== row.classList.contains("playing")) {
      row.classList.toggle("playing", active);
      row.querySelector("time svg").replaceWith(icon(active ? "pause" : "play"));
    }
  }
  for (const [id, name, label] of [
    ["play", audio.paused ? "play" : "pause", audio.paused ? "Play" : "Pause"],
    ["mute", audio.muted ? "muted" : "sound", audio.muted ? "Unmute" : "Mute"],
  ]) {
    const button = el(id);
    if (button.dataset.state !== name) {
      button.replaceChildren(icon(name));
      button.dataset.state = name;
    }
    button.title = tr(label);
    button.setAttribute("aria-label", tr(label));
  }
  const speed = audio.playbackRate + "×";
  if (el("speed").textContent !== speed) el("speed").textContent = speed;
  el("speed").setAttribute("aria-label", tr("Playback speed") + " " + speed);
}
