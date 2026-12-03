"use strict";

const $ = (id) => document.getElementById(id);
const state = { batchId: null, outFolder: null, selected: null, tracks: [], poll: null };

const FLAG_TEXT = {
  variable_tempo: ["Variable tempo", "warn"],
  no_beat: ["No reliable beat", "warn"],
  partially_filled: ["Partially filled", "warn"],
  has_existing_cues: ["Has cues", ""],
  off_phrase: ["Off phrase", "warn"],
};
const TARGET_NAME = { serato_tags: "Serato tags", rekordbox_xml: "rekordbox.xml", traktor_nml: "Traktor .nml" };
const STATUS_CLASS = { approved: "ok", delivered: "ok", rejected: "danger", analyzed: "", pending: "" };

async function call(method, ...args) {
  const result = await window.pywebview.api[method](...args);
  if (result && result.error) throw new Error(result.error);
  return result;
}

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  for (const c of children) node.append(c);
  return node;
}

function show(view) {
  for (const v of ["start", "review", "report"]) $(`view-${v}`).classList.toggle("hidden", v !== view);
  $("footer").classList.toggle("hidden", view === "start");
  $("btn-back").classList.toggle("hidden", view !== "report");
  for (const id of ["btn-approve-all", "btn-reanalyze-folder", "btn-reanalyze-variable", "btn-out-folder", "btn-deliver"]) $(id).classList.toggle("hidden", view === "report");
}

const fileName = (p) => p.split(/[\\/]/).pop();
const timeText = (t) => `${Math.floor(t / 60)}:${(t % 60).toFixed(2).padStart(5, "0")}`;

function flagChips(flags) {
  return flags.map((f) => el("span", { className: `chip ${FLAG_TEXT[f][1]}`, textContent: FLAG_TEXT[f][0] }));
}

function toast(err) {
  alert(err.message || String(err));
}

// --- start -------------------------------------------------------------------------------------

async function chooseFolder() {
  try {
    const { folder } = await call("choose_folder");
    if (!folder) return;
    await startBatch(folder, false);
  } catch (e) {
    $("start-error").textContent = e.message;
    $("start-error").classList.remove("hidden");
  }
}

async function startBatch(folder, reanalyze) {
  const { batch_id, output_folder } = await call("start_batch", folder, reanalyze);
  Object.assign(state, { batchId: batch_id, outFolder: output_folder, selected: null, tracks: [] });
  $("folder-label").textContent = folder;
  $("out-folder").textContent = output_folder;
  $("detail-body").classList.add("hidden");
  $("detail-empty").classList.remove("hidden");
  show("review");
  clearInterval(state.poll);
  state.poll = setInterval(poll, 500);
  poll();
}

// --- review ------------------------------------------------------------------------------------

async function poll() {
  try {
    const s = await call("batch_status", state.batchId);
    const pct = s.total ? Math.round((100 * s.done) / s.total) : 0;
    $("progress-bar").style.width = `${s.phase === "done" ? 100 : pct}%`;
    $("progress-text").textContent =
      s.phase === "done" ? `${s.tracks.length} tracks, ${s.skipped.length} skipped`
      : `${s.phase === "scanning" ? "Reading files" : "Analyzing"} ${s.done}/${s.total}`;
    state.tracks = s.tracks;
    renderList();
    if (s.phase === "done") clearInterval(state.poll);
  } catch (e) {
    clearInterval(state.poll);
    toast(e);
  }
}

function renderList() {
  const list = $("track-list");
  list.replaceChildren(...state.tracks.map((t) => {
    const li = el("li", { role: "option", tabIndex: 0 },
      el("span", { className: "name", textContent: fileName(t.paths[0]) }),
      el("div", { className: "row" },
        el("span", { className: `chip ${STATUS_CLASS[t.status] || ""}`, textContent: t.status }),
        ...(t.paths.length > 1 ? [el("span", { className: "chip", textContent: `${t.paths.length} copies` })] : []),
        ...flagChips(t.flags)));
    li.setAttribute("aria-selected", String(t.fingerprint === state.selected));
    li.onclick = () => select(t.fingerprint);
    li.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(t.fingerprint); } };
    return li;
  }));
}

async function select(fp) {
  state.selected = fp;
  renderList();
  try {
    renderDetail(await call("track", fp));
  } catch (e) { toast(e); }
}

function renderDetail(t) {
  $("detail-empty").classList.add("hidden");
  $("detail-body").classList.remove("hidden");
  $("d-title").textContent = fileName(t.paths[0]);
  $("d-path").textContent = t.paths.join(" · ");
  $("d-status").textContent = t.status;
  $("d-status").className = `chip ${STATUS_CLASS[t.status] || ""}`;
  $("d-corrected").classList.toggle("hidden", !t.corrected);
  $("d-meta").textContent = `${timeText(t.duration)}${t.median_bpm ? ` · ${t.median_bpm.toFixed(1)} BPM` : ""} · ${t.candidates.length} cues${t.section_model ? ` · Sections: ${modelName(t.section_model)}` : ""}`;
  $("n-variable").classList.toggle("hidden", !t.flags.includes("variable_tempo"));
  $("n-nobeat").classList.toggle("hidden", !t.flags.includes("no_beat"));
  $("n-partial").classList.toggle("hidden", !t.flags.includes("partially_filled"));
  $("n-offphrase").classList.toggle("hidden", !t.flags.includes("off_phrase"));

  const hasExisting = t.existing_cues.length > 0;
  $("existing").classList.toggle("hidden", !hasExisting);
  if (hasExisting) {
    $("existing-text").textContent = `This track already has ${t.existing_cues.length} Hot Cues in the file: ${t.existing_cues.map((c) => `${c.slot + 1} ${c.name}`).join(", ")}.`;
    $("choice").value = t.choice;
    $("replaced").classList.toggle("hidden", t.replaced_cues.length === 0);
    $("replaced-list").textContent = t.replaced_cues.map((c) => `${c.name || "Cue " + (c.slot + 1)} · ${timeText(c.time)}`).join(", ");
  }

  edit.track = t;
  if (!t.candidates.some((c) => c.time === edit.selected)) edit.selected = null;
  const count = (k) => t.candidates.filter((c) => c[k]).length;
  $("limits").textContent = `Hot ${count("hot")}/${t.limits.hot} · Memory ${count("memory")}/${t.limits.memory} · ${t.candidates.length}/${t.limits.candidates} cues`;
  $("no-cues").classList.toggle("hidden", t.candidates.length > 0);
  const check = (c, key) => el("td", {}, el("input", {
    type: "checkbox", checked: c[key], ariaLabel: `${key === "hot" ? "Hot Cue" : "Memory Cue"}: ${c.name}`,
    onchange: (e) => runEdit("mark_cue", [c.time, key === "hot" ? e.target.checked : c.hot, key === "memory" ? e.target.checked : c.memory]),
  }));
  $("cue-rows").replaceChildren(...t.candidates.map((c) => el("tr", {
    className: c.time === edit.selected ? "selected" : "",
    onclick: (e) => { if (!e.target.closest("input, button")) selectCue(c.time); },
  },
    el("td", { textContent: c.slot === null ? "—" : c.slot + 1 }),
    el("td", {}, el("span", { className: "swatch", style: `background:${c.color}` }), c.name),
    el("td", { textContent: timeText(c.time) }),
    el("td", { textContent: c.bar ?? "—" }),
    check(c, "hot"), check(c, "memory"),
    el("td", {}, el("button", {
      type: "button", textContent: "Play", ariaLabel: `Play from ${c.name}`,
      onclick: () => playAt(c.time).catch(toast),
    })))));
  $("btn-undo").disabled = !t.can_undo;
  $("btn-reset").disabled = !t.corrected;
  $("label-select").replaceChildren(...t.labels.map((l) => el("option", { value: l, textContent: l })));

  showPlayer(t).catch(toast);

  const decided = t.status === "delivered";
  $("btn-approve").disabled = decided || t.status === "approved";
  $("btn-reject").disabled = decided || t.status === "rejected";
}

async function decide(method) {
  try {
    await call(method, [state.selected]);
    await poll();
    await select(state.selected);
  } catch (e) { toast(e); }
}

// --- player and waveform (FR-011 to FR-018, research S6-S8) --------------------------------------

const player = { fp: null, duration: 0, peaks: [], downbeats: [], cues: [], playing: false, position: 0, syncedAt: 0, poll: null };

async function showPlayer(t) {
  const analyzed = t.status !== "pending";
  $("player").classList.toggle("hidden", !analyzed);  // FR-016a
  Object.assign(player, { downbeats: t.downbeats, cues: [...t.candidates, ...t.existing_cues] });
  if (analyzed && t.fingerprint === player.fp) { renderMarkers(); drawWave(); return; }
  await stopPlayer();  // another track: playback stops (spec edge case)
  Object.assign(player, { fp: null, duration: 0, peaks: [], position: 0 });
  if (!analyzed) return;
  const w = await call("waveform", t.fingerprint);
  Object.assign(player, { fp: t.fingerprint, duration: w.duration, peaks: w.peaks });
  Object.assign(edit, { detail: w.detail, rate: w.detail_rate });
  centerOn(edit.selected ?? t.candidates[0]?.time ?? 0);
  Object.assign($("wave"), { ariaValueMin: "0", ariaValueMax: w.duration.toFixed(1) });
  renderMarkers();
  drawWave();
}

const currentPos = () => Math.min(player.duration,
  player.playing ? player.position + (performance.now() - player.syncedAt) / 1000 : player.position);

function sync(position, playing) {
  Object.assign(player, { position, playing, syncedAt: performance.now() });
  $("btn-play").textContent = playing ? "❚❚ Pause" : "▶ Play";
  $("btn-play").ariaLabel = playing ? "Pause" : "Play";
}

async function playAt(time) {
  await call("play", player.fp, time);
  sync(time, true);
  clearInterval(player.poll);
  player.poll = setInterval(pollPlayer, 250);
  requestAnimationFrame(tick);
}

async function stopPlayer() {
  clearInterval(player.poll);
  if (!player.playing) return;
  const { position } = await call("stop");
  sync(position, false);
  drawWave();
}

const togglePlay = () => (player.playing ? stopPlayer() : playAt(currentPos()));

async function seek(time) {
  if (player.playing) return playAt(time);
  sync(time, false);
  drawWave();
}

async function pollPlayer() {
  try {
    const s = await call("player_state");
    sync(s.position, s.playing);
    if (!s.playing) { clearInterval(player.poll); drawWave(); }
  } catch (e) { clearInterval(player.poll); toast(e); }
}

function tick() {
  drawWave();
  if (player.playing) requestAnimationFrame(tick);
}

function adjacentBar(dir) {
  const pos = currentPos(), eps = 0.05;  // a bar starting right here counts as the current one
  const target = dir > 0 ? player.downbeats.find((d) => d > pos + eps)
    : [...player.downbeats].reverse().find((d) => d < pos - eps);
  return target ?? (dir > 0 ? pos : 0);
}

function timeAt(e) {
  const r = $("wave-canvas").getBoundingClientRect();
  return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * player.duration;
}

function drawWave() {
  const canvas = $("wave-canvas");
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !player.peaks.length) return;
  canvas.width = w * dpr; canvas.height = h * dpr;
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  const css = getComputedStyle(document.documentElement);
  const played = css.getPropertyValue("--wave-played"), unplayed = css.getPropertyValue("--wave-unplayed");
  const bars = Math.floor(w / 3), per = player.peaks.length / bars;  // 2 px bar, 1 px gap
  const playedTo = player.duration ? currentPos() / player.duration : 0;
  for (let i = 0; i < bars; i++) {
    let v = 0;
    for (let j = Math.floor(i * per); j < Math.max(Math.floor((i + 1) * per), Math.floor(i * per) + 1); j++) v = Math.max(v, player.peaks[j] || 0);
    const bh = Math.max(1, v * h);
    ctx.fillStyle = (i + 0.5) / bars <= playedTo ? played : unplayed;
    ctx.fillRect(i * 3, h - bh, 2, bh);
  }
  if (player.duration) {  // the detail window
    ctx.fillStyle = css.getPropertyValue("--wave-window");
    ctx.fillRect((edit.start / player.duration) * w, 0, (windowLen() / player.duration) * w, h);
  }
  drawDetail();
  $("p-time").textContent = `${timeText(currentPos())} / ${timeText(player.duration)}`;
  $("wave").ariaValueNow = currentPos().toFixed(1);
  $("wave").ariaValueText = timeText(currentPos());
}

// Hot Cue markers (US3, research S8)
const mss = (t) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;

function onLight(hex) {
  const lin = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  const [r, g, b] = [1, 3, 5].map((i) => lin(parseInt(hex.slice(i, i + 2), 16)));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.179;  // black text reads better than white
}

function markerEls(cues, xOf) {
  const rowEnd = [-Infinity, -Infinity];
  return [...cues].sort((a, b) => a.time - b.time).map((c) => {
    const name = c.name || `Cue ${c.slot + 1}`;
    const x = xOf(c.time);
    const row = x >= rowEnd[0] ? 0 : 1;  // markers too close stack on a second row
    rowEnd[row] = x + name.length * 7 + 18;
    const tag = el("span", { className: `tag ${onLight(c.color) ? "on-light" : "on-dark"}`, textContent: name });
    const marker = el("button", { type: "button", className: "marker", ariaLabel: `${name}, ${mss(c.time)}` }, tag);
    marker.style.left = `${x}px`;
    marker.style.setProperty("--cue", c.color);
    marker.style.setProperty("--tag-top", `${row * 24}px`);
    return { c, marker, tag };
  });
}

function renderMarkers() {
  const width = $("wave-canvas").clientWidth;
  $("markers").replaceChildren(...markerEls(player.cues, (t) => (player.duration ? (t / player.duration) * width : 0)).map(({ c, marker, tag }) => {
    tag.onclick = (e) => { e.stopPropagation(); playAt(c.time).catch(toast); };
    marker.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); playAt(c.time).catch(toast); } };
    return marker;
  }));
  renderDetailMarkers();
}

// --- cue editor (feature 003 US3, contracts/ui-bridge.md "UI-only behavior", research T8) -------

const edit = { track: null, detail: [], rate: 100, bars: 16, start: 0, selected: null };
const median = (xs) => { const d = xs.slice(1).map((x, i) => x - xs[i]).sort((a, b) => a - b); return d.length ? d[d.length >> 1] : 0; };
const barLen = () => median(edit.track?.downbeats ?? []) || 2;
const beatsPerBar = () => Math.max(1, Math.round(barLen() / (median(edit.track?.beats ?? []) || barLen())));
const windowLen = () => Math.min(edit.bars * barLen(), player.duration || Infinity);

function centerOn(time) {
  edit.start = Math.max(0, Math.min(time - windowLen() / 2, player.duration - windowLen()));
}

function snap(time) {
  const beats = edit.track?.beats ?? [];
  return beats.length ? beats.reduce((a, b) => (Math.abs(b - time) < Math.abs(a - time) ? b : a)) : time;
}

function detailTimeAt(e) {
  const r = $("detail-canvas").getBoundingClientRect();
  return edit.start + ((e.clientX - r.left) / r.width) * windowLen();
}

function drawDetail() {
  const canvas = $("detail-canvas");
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !edit.detail.length || !edit.track) return;
  const pos = currentPos(), len = windowLen();
  if (player.playing && (pos < edit.start || pos > edit.start + len)) { edit.start = pos; renderDetailMarkers(); }  // follow the playhead
  canvas.width = w * dpr; canvas.height = h * dpr;
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  const css = getComputedStyle(document.documentElement);
  const x = (t) => ((t - edit.start) / len) * w;
  for (let px = 0; px < w; px += 3) {  // 2 px bar, 1 px gap, as the overview
    const t0 = edit.start + (px / w) * len, t1 = edit.start + ((px + 3) / w) * len;
    let v = 0;
    for (let j = Math.floor(t0 * edit.rate); j < Math.max(Math.ceil(t1 * edit.rate), Math.floor(t0 * edit.rate) + 1); j++) v = Math.max(v, edit.detail[j] || 0);
    const bh = Math.max(1, v * h);
    ctx.fillStyle = css.getPropertyValue(t0 <= pos ? "--wave-played" : "--wave-unplayed");
    ctx.fillRect(px, h - bh, 2, bh);
  }
  const lines = (times, token, always) => {
    if (!always && (median(times) / len) * w < 6) return;  // only when ≥ 6 px apart (research T8)
    ctx.fillStyle = css.getPropertyValue(token);
    for (const t of times) if (t >= edit.start && t <= edit.start + len) ctx.fillRect(Math.round(x(t)), 0, 1, h);
  };
  lines(edit.track.beats, "--grid-beat", false);
  lines(edit.track.downbeats, "--grid-bar", false);
  lines(edit.track.phrase_starts, "--grid-phrase", true);
  ctx.fillStyle = css.getPropertyValue("--focus");
  ctx.fillRect(Math.round(x(pos)), 0, 2, h);  // playhead
  $("zoom-text").textContent = `${edit.bars} bars`;
}

function renderDetailMarkers() {
  if (!edit.track) return;
  const width = $("detail-canvas").clientWidth, len = windowLen();
  const xOf = (t) => ((t - edit.start) / len) * width;
  const inView = player.cues.filter((c) => c.time >= edit.start && c.time <= edit.start + len);
  $("detail-markers").replaceChildren(...markerEls(inView, xOf).map(({ c, marker, tag }) => {
    marker.tabIndex = -1;  // the editor itself takes the keys
    if (!("hot" in c)) {  // an existing Hot Cue: not editable
      tag.onclick = (e) => { e.stopPropagation(); playAt(c.time).catch(toast); };
      return marker;
    }
    marker.classList.toggle("selected", c.time === edit.selected);
    tag.ondblclick = (e) => e.stopPropagation();
    tag.onpointerdown = (e) => {
      e.preventDefault(); e.stopPropagation();
      $("detail").focus();
      tag.setPointerCapture(e.pointerId);
      const fromX = e.clientX;
      let to = c.time;
      tag.onpointermove = (m) => {
        to = snap(c.time + ((m.clientX - fromX) / width) * len);  // live snap
        marker.style.left = `${xOf(to)}px`;
      };
      tag.onpointerup = () => {
        tag.onpointermove = tag.onpointerup = null;
        if (to !== c.time) runEdit("move_cue", [c.time, to], to);
        else selectCue(c.time, false);
      };
    };
    return marker;
  }));
}

function selectCue(time, center = true) {
  edit.selected = time;
  if (center && (time < edit.start || time > edit.start + windowLen())) centerOn(time);
  renderDetail(edit.track);
}

async function runEdit(method, args, nextSelected = edit.selected) {
  try {
    const t = await call(method, edit.track.fingerprint, ...args);
    edit.selected = nextSelected;
    renderDetail(t);
    await poll();  // an edit sends an approved track back to analyzed (FR-014a)
  } catch (e) {
    toast(e);
    renderDetail(edit.track);  // put a refused drag back
  }
}

function askLabel(title, current, done) {
  $("label-title").textContent = title;
  if (current) $("label-select").value = current;
  $("label-dialog").onclose = () => { if ($("label-dialog").returnValue === "ok") done($("label-select").value); };
  $("label-dialog").showModal();
}

function moveBy(beats) {
  const all = edit.track.beats, i = all.indexOf(snap(edit.selected)), to = all[i + beats];
  if (to === undefined) return toast(new Error("A cue would move outside the track."));
  runEdit("move_cue", [edit.selected, to], to);
}

function editorKey(e) {
  const c = edit.track?.candidates.find((x) => x.time === edit.selected);
  const key = e.key.toLowerCase();
  if ((e.ctrlKey || e.metaKey) && key === "z") { e.preventDefault(); return runEdit("undo", []); }
  if (e.key === " ") { e.preventDefault(); return togglePlay().catch(toast); }
  if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
    e.preventDefault();
    const dir = e.key === "ArrowRight" ? 1 : -1;
    if (!c) return seek(adjacentBar(dir)).catch(toast);
    return moveBy(dir * (e.shiftKey ? beatsPerBar() : 1));
  }
  if (!c) return;
  if (key === "h") runEdit("mark_cue", [c.time, !c.hot, c.memory]);
  else if (key === "m") runEdit("mark_cue", [c.time, c.hot, !c.memory]);
  else if (key === "l") askLabel(`Label of ${c.name}`, c.label, (label) => runEdit("relabel_cue", [c.time, label]));
  else if (e.key === "Delete" || e.key === "Backspace") runEdit("delete_cue", [c.time], null);
  else return;
  e.preventDefault();
}

// --- preferences & credits (FR-001 to FR-008) ---------------------------------------------------

const prefs = { data: null, poll: null };
const modelName = (id) => prefs.data?.models.find((m) => m.id === id)?.name ?? id;
const DOWNLOAD_TEXT = { checking_space: "Checking free disk space…", downloading: "Downloading", verifying: "Verifying the download…" };

async function loadPrefs() {
  renderPrefs(await call("preferences"));
  renderLearning(await call("learning"));
}

// learning (feature 003 US4, FR-021): what the app learned, in plain words
function renderLearning(l) {
  const r = l.rules;
  $("learning-text").textContent = l.corrections_used
    ? `Learned from ${l.corrections_used} corrected tracks you approved. New analyses use these rules; tracks already analyzed change only when you reanalyze them.`
    : "Nothing learned yet. Correct cues and approve the track to teach the app.";
  const bars = (n) => `${Math.abs(n)} bar${Math.abs(n) === 1 ? "" : "s"}`;
  const rules = [
    `Phrases are ${r.phrase_bars} bars long${r.phrase_bars === 4 ? " (default)" : ""}.`,
    ...r.renames.map((x) => `${x.label} between ${x.prev ?? "the start"} and ${x.next ?? "the end"} becomes ${x.to}.`),
    ...r.offsets.map((x) => `${x.label} starts ${bars(x.bars)} ${x.bars < 0 ? "earlier" : "later"}.`),
  ];
  $("learning-rules").replaceChildren(...rules.map((t) => el("li", { textContent: t })));
  $("btn-reset-learning").disabled = !l.corrections_used;
}

function renderPrefs(p) {
  prefs.data = p;
  const d = p.download;
  const busy = d && d.state !== "idle";
  $("model-list").replaceChildren(...p.models.map((m) => {
    const radio = el("input", { type: "radio", name: "section-model", value: m.id, checked: m.id === p.active });
    radio.onchange = () => call("set_section_model", m.id).then(renderPrefs).then(watchDownload).catch(toast);
    const size = m.installed ? "Installed" : `Download ${(m.download_bytes / 1e9).toFixed(2)} GB`;
    return el("label", { className: "model" }, radio,
      el("span", { className: "row", style: "flex-direction:column;align-items:flex-start;gap:2px" },
        el("span", { className: "name", textContent: `${m.name}${m.id === p.active ? " (active)" : ""}` }),
        el("span", { className: "faint", textContent: `${m.authors} · ${size}` }),
        ...m.components.map((c) => el("span", { className: "comp" },
          `${c.name}: ${c.license} · `, el("a", { href: c.url, target: "_blank", rel: "noopener", textContent: "source" })))));
  }));
  $("download").classList.toggle("hidden", !d);
  if (d) {
    const failed = d.outcome === "failed", cancelled = d.outcome === "cancelled";
    $("download").className = `notice ${failed ? "danger" : "info"}`;
    $("download-text").textContent = busy
      ? `${modelName(d.model)}: ${DOWNLOAD_TEXT[d.state]}${d.state === "downloading" ? ` ${(d.done_bytes / 1e9).toFixed(2)} of ${(d.total_bytes / 1e9).toFixed(2)} GB` : ""}`
      : failed ? `${modelName(d.model)} was not installed. ${d.error} ${modelName(p.active)} is still active.`
      : cancelled ? `Download cancelled. ${modelName(p.active)} is still active.`
      : `${modelName(d.model)} is installed and active.`;
    $("download-bar").classList.toggle("hidden", !busy);
    $("download-bar").value = d.total_bytes ? d.done_bytes / d.total_bytes : 0;
    $("btn-download-cancel").classList.toggle("hidden", !busy);
    $("btn-download-retry").classList.toggle("hidden", !(failed || cancelled));
  }
  $("credits").replaceChildren(...p.credits.map((c) => el("li", {},
    el("span", { className: "name", textContent: `${c.name} · ${c.license}` }),
    el("span", { className: "faint" }, `${c.authors} · `, el("a", { href: c.url, target: "_blank", rel: "noopener", textContent: c.url })))));
}

function watchDownload() {
  clearInterval(prefs.poll);
  if (prefs.data.download && prefs.data.download.state !== "idle") {
    prefs.poll = setInterval(async () => {
      try {
        await loadPrefs();
        if (prefs.data.download.state === "idle") clearInterval(prefs.poll);
      } catch (e) { clearInterval(prefs.poll); toast(e); }
    }, 500);
  }
}

// --- delivery and report -----------------------------------------------------------------------

async function deliver() {
  $("btn-deliver").disabled = true;
  try {
    renderReport(await call("deliver", state.batchId, state.outFolder));
    show("report");
  } catch (e) { toast(e); } finally { $("btn-deliver").disabled = false; }
}

function stat(label, n, note) {
  return el("div", { className: "stat glass" },
    el("span", { className: "muted", textContent: label }),
    el("span", { className: "n", textContent: n }),
    ...(note ? [el("span", { className: "faint", textContent: note })] : []));
}

function renderReport(r) {
  const reviewed = r.approved + r.rejected;
  const rate = reviewed ? `${Math.round((100 * r.approved) / reviewed)}%` : "—";
  $("stats").replaceChildren(
    stat("Processed", r.processed), stat("Approved", r.approved), stat("Rejected", r.rejected),
    stat("Approval rate", rate, "Target ≥ 90%"), stat("Flagged", r.flagged),
    stat("Files skipped", r.skipped.length), stat("Duplicate audio", r.duplicates.length));
  const item = (title, text) => el("li", {}, el("span", { className: "name", textContent: title }), el("span", { className: "faint", textContent: text }));
  $("issues").replaceChildren(
    ...r.skipped.map((s) => item(fileName(s.path), `Skipped: ${s.reason}`)),
    ...r.delivery_failures.map((f) => item(fileName(f.path), `${TARGET_NAME[f.target]} not delivered: ${f.reason}`)),
    ...r.notes.map((n) => item(fileName(n.path), `${TARGET_NAME[n.target]}: ${n.note}`)),
    ...r.duplicates.map((d) => item(`Same audio in ${d.paths.length} files`, d.paths.map(fileName).join(", "))));
  if (!$("issues").children.length) $("issues").append(item("Nothing", "Every approved track was delivered."));
  $("outputs").replaceChildren(...r.outputs.map((o) => item(fileName(o.path), o.warning)));
  if (!r.outputs.length) $("outputs").append(item("No import files", "Approve tracks first."));
}

// --- wiring ------------------------------------------------------------------------------------

window.addEventListener("pywebviewready", async () => {
  try {
    const { device } = await call("device");
    $("device").textContent = `Analysis on ${{ cuda: "GPU (CUDA)", mps: "GPU (Apple)", cpu: "CPU" }[device]}`;
    await loadPrefs();
  } catch (e) { $("device").textContent = "Device unknown"; }
});

$("choose-folder").onclick = chooseFolder;
$("btn-new-folder").onclick = () => { clearInterval(state.poll); show("start"); };
$("btn-reanalyze-folder").onclick = () => {
  if (confirm("Reanalyze every track in this folder, including approved ones?")) startBatch($("folder-label").textContent, true).catch(toast);
};
$("btn-reanalyze-variable").onclick = async () => {
  const fps = state.tracks.filter((t) => t.flags.includes("variable_tempo")).map((t) => t.fingerprint);
  if (!fps.length) return toast(new Error("No track is flagged variable tempo."));
  if (!confirm(`Reanalyze the ${fps.length} tracks flagged variable tempo?`)) return;
  try {
    await call("reanalyze_tracks", fps);
    clearInterval(state.poll);
    state.poll = setInterval(poll, 500);
  } catch (e) { toast(e); }
};
$("btn-approve").onclick = () => decide("approve");
$("btn-reject").onclick = () => decide("reject");
$("btn-prefs").onclick = async () => {
  try { await loadPrefs(); $("prefs").showModal(); watchDownload(); } catch (e) { toast(e); }
};
$("btn-prefs-close").onclick = () => $("prefs").close();
$("btn-reset-learning").onclick = () => {
  if (confirm("Forget every correction the app learned from? Your tracks and cues stay as they are.")) call("reset_learning").then(renderLearning).catch(toast);
};
$("btn-download-cancel").onclick = () => call("cancel_download").then(renderPrefs).catch(toast);
$("btn-download-retry").onclick = () => call("set_section_model", prefs.data.download.model).then(renderPrefs).then(watchDownload).catch(toast);
$("btn-play").onclick = () => togglePlay().catch(toast);
$("wave").onclick = (e) => {
  if (e.target.closest(".marker")) return;
  const t = timeAt(e);
  centerOn(t);
  renderDetailMarkers();
  seek(t).catch(toast);
};
$("detail").onclick = (e) => {
  if (e.target.closest(".marker")) return;
  edit.selected = null;
  renderDetail(edit.track);
  seek(detailTimeAt(e)).catch(toast);
};
$("detail").ondblclick = (e) => {
  if (e.target.closest(".marker")) return;
  const time = detailTimeAt(e);
  askLabel("Add a cue", null, (label) => runEdit("add_cue", [time, label], snap(time)));
};
$("detail").onkeydown = editorKey;
const zoom = (f) => { const mid = edit.start + windowLen() / 2; edit.bars = Math.max(8, Math.min(64, edit.bars * f)); centerOn(mid); renderDetailMarkers(); drawWave(); };
$("btn-zoom-in").onclick = () => zoom(0.5);
$("btn-zoom-out").onclick = () => zoom(2);
$("btn-bar-back").onclick = () => runEdit("shift_bar", [-1], null);
$("btn-bar-fwd").onclick = () => runEdit("shift_bar", [1], null);
$("btn-undo").onclick = () => runEdit("undo", [], null);
$("btn-reset").onclick = () => { if (confirm("Put back the cues and bar 1 the analysis found?")) runEdit("reset_cues", [], null); };
$("wave").onmousemove = (e) => {
  const hover = $("wave-hover");
  hover.textContent = timeText(timeAt(e));
  hover.style.left = `${e.clientX - $("wave").getBoundingClientRect().left}px`;
  hover.classList.remove("hidden");
};
$("wave").onmouseleave = () => $("wave-hover").classList.add("hidden");
$("wave").onkeydown = (e) => {
  if (e.target !== $("wave")) return;  // markers handle their own keys
  if (e.key === " ") { e.preventDefault(); togglePlay().catch(toast); }
  else if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); seek(adjacentBar(e.key === "ArrowRight" ? 1 : -1)).catch(toast); }
};
window.addEventListener("resize", () => { renderMarkers(); drawWave(); });
$("btn-back").onclick = () => show("review");
$("btn-deliver").onclick = deliver;
$("btn-approve-all").onclick = async () => {
  const fps = state.tracks.filter((t) => t.status === "analyzed").map((t) => t.fingerprint);
  try { await call("approve", fps); await poll(); if (state.selected) await select(state.selected); } catch (e) { toast(e); }
};
$("btn-out-folder").onclick = async () => {
  try {
    const { folder } = await call("choose_output_folder");
    if (folder) { state.outFolder = folder; $("out-folder").textContent = folder; }
  } catch (e) { toast(e); }
};
$("choice").onchange = async (e) => {
  try { renderDetail(await call("set_existing_cue_choice", state.selected, e.target.value)); } catch (err) { toast(err); }
};
$("btn-reanalyze").onclick = async () => {
  const btn = $("btn-reanalyze");
  btn.disabled = true; btn.textContent = "Reanalyzing…";
  const discard = edit.track?.corrected && confirm("This track has your corrections. Discard them? (Cancel keeps them.)");
  try { renderDetail(await call("reanalyze_track", state.selected, Boolean(discard))); await poll(); }
  catch (e) { toast(e); } finally { btn.disabled = false; btn.textContent = "Reanalyze"; }
};
