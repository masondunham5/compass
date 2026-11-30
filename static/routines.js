/* Settings → Planning: auto-plan on/off, "Plan now", and your routines (meals, job applications…)
   that Compass places in every day. Global names are prefixed "routines" (all scripts share one scope). */

const routinesState = { data: null, editing: null, days: "01234" };
const ROUTINE_DAY_LETTERS = ["M", "T", "W", "T", "F", "S", "S"];
const ROUTINE_PRESETS = [
  { title: "Eat and shower", minutes: 40, days: "0123456", window_start: 7 * 60 + 30, window_end: 9 * 60 + 30 },
  { title: "Apply to jobs", minutes: 60, days: "01234", window_start: 9 * 60, window_end: 12 * 60 },
  { title: "LinkedIn requests", minutes: 20, days: "01234", window_start: 12 * 60, window_end: 17 * 60 },
  { title: "Weekly review", minutes: 30, days: "6", window_start: 17 * 60, window_end: 20 * 60 },
];

function routinesDays(days) {
  if (days === "0123456") return "Every day";
  if (days === "01234") return "Weekdays";
  if (days === "56") return "Weekends";
  return days.split("").map(d => ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][Number(d)]).join(", ");
}

const routinesTime = minutes => clockLabel(minutes);  // from calendar.js
const routinesHHMM = minutes => `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;

async function routinesLoad() {
  try { routinesRender(await api("/api/assistant/routines")); } catch { /* settings stays empty */ }
}

function routinesStatus(auto) {
  if (!auto.enabled) return "Off: suggested blocks wait for you to accept them in Week.";
  if (!auto.last_run) return "On: the next run is within 30 minutes.";
  const when = new Date(auto.last_run).toLocaleString(undefined, { weekday: "short", hour: "numeric", minute: "2-digit" });
  return `On · last planned ${when}${auto.last_added ? ` · added ${auto.last_added} block${auto.last_added === 1 ? "" : "s"}` : ""}${auto.last_note ? ` · ${auto.last_note}` : ""}`;
}

function routinesRender(data) {
  routinesState.data = data;
  const box = $("#routines-body");
  if (!box) return;
  const auto = data.autoplan;
  const editing = data.routines.find(r => r.id === routinesState.editing) || null;
  if (editing && routinesState.days === null) routinesState.days = editing.days;
  const list = data.routines.length
    ? data.routines.map(r => `<div class="row-item${r.active ? "" : " paused"}"><div class="grow"><b>${esc(r.title)} <span class="muted">· ${r.minutes} min</span></b>
        <small>${esc(routinesDays(r.days))} · between ${esc(routinesTime(r.window_start))} and ${esc(routinesTime(r.window_end))}${r.active ? "" : " · paused"}</small></div>
        <div class="record-actions"><button type="button" data-routine-pause="${esc(r.id)}">${r.active ? "Pause" : "Resume"}</button><button type="button" data-routine-edit="${esc(r.id)}">Edit</button><button type="button" data-routine-remove="${esc(r.id)}">Remove</button></div></div>`).join("")
    : `<p class="muted">No routines yet. Add the things you do most days, and Compass fits them around classes and work.</p>`;
  const presets = ROUTINE_PRESETS.filter(p => !data.routines.some(r => r.title.toLowerCase() === p.title.toLowerCase()));
  const days = routinesState.days ?? "01234";
  box.innerHTML = `
    <label class="toggle-row"><input type="checkbox" id="autoplan-on" ${auto.enabled ? "checked" : ""}>
      <span><b>Build my days automatically</b><small>Compass plans today and tomorrow and puts it in your personal Outlook. Move or delete anything there and it plans around you.</small></span></label>
    <p class="faint" id="autoplan-status">${esc(routinesStatus(auto))}</p>
    <div class="sheet-actions"><button type="button" class="btn btn-ghost" id="autoplan-run">Plan now</button></div>
    <h4 class="settings-sub">Routines</h4>
    <div class="list-card routine-list">${list}</div>
    ${presets.length && !editing ? `<div class="chip-row">${presets.map((p, i) => `<button type="button" class="chip" data-routine-preset="${i}">+ ${esc(p.title)}</button>`).join("")}</div>` : ""}
    <form id="routine-form" class="routine-form">
      <div class="form-grid"><label>${editing ? "Edit routine" : "New routine"}<input id="routine-title" maxlength="80" required placeholder="e.g. Apply to jobs" value="${esc(editing?.title || "")}"></label>
      <label>Minutes<input id="routine-minutes" type="number" min="5" max="480" step="5" inputmode="numeric" required value="${editing?.minutes ?? 30}"></label></div>
      <div class="day-chips" role="group" aria-label="Days">${ROUTINE_DAY_LETTERS.map((letter, i) => `<button type="button" class="chip${days.includes(String(i)) ? " active" : ""}" data-routine-day="${i}" aria-pressed="${days.includes(String(i))}">${letter}</button>`).join("")}</div>
      <div class="form-grid"><label>Not before<input id="routine-from" type="time" step="300" required value="${routinesHHMM(editing?.window_start ?? 9 * 60)}"></label>
      <label>Done by<input id="routine-to" type="time" step="300" required value="${routinesHHMM(editing?.window_end ?? 12 * 60)}"></label></div>
      <div class="sheet-actions"><button type="submit" class="btn btn-primary">${editing ? "Save" : "Add routine"}</button>${editing ? `<button type="button" class="btn btn-ghost" id="routine-cancel">Cancel</button>` : ""}</div>
      <p class="note error" id="routine-error" hidden></p>
    </form>`;

  $("#autoplan-on").onchange = async event => {
    const result = await api("/api/assistant/autoplan", { method: "PUT", body: JSON.stringify({ enabled: event.target.checked }) });
    routinesRender({ ...routinesState.data, autoplan: result });
    if (typeof load === "function") load();
  };
  $("#autoplan-run").onclick = async event => {
    event.target.disabled = true; event.target.textContent = "Planning…";
    try {
      const result = await api("/api/assistant/autoplan/run", { method: "POST" });
      routinesRender({ ...routinesState.data, autoplan: result.autoplan });
      $("#autoplan-status").textContent = `Done: added ${result.added} block${result.added === 1 ? "" : "s"} through ${fmtShort(result.through)}.${result.warnings?.length ? ` ${result.warnings[0]}` : ""}`;
      if (typeof load === "function") load();
    } catch (error) { $("#autoplan-status").textContent = error.message; event.target.disabled = false; event.target.textContent = "Plan now"; }
  };
  box.querySelectorAll("[data-routine-day]").forEach(button => button.onclick = () => {
    const d = button.dataset.routineDay;
    const current = routinesState.days ?? "01234";
    routinesState.days = current.includes(d) ? current.replace(d, "") : [...current, d].sort().join("");
    button.classList.toggle("active", routinesState.days.includes(d));
    button.setAttribute("aria-pressed", String(routinesState.days.includes(d)));
  });
  box.querySelectorAll("[data-routine-preset]").forEach(button => button.onclick = () => {
    const p = presets[Number(button.dataset.routinePreset)];
    routinesSave(null, p);
  });
  box.querySelectorAll("[data-routine-edit]").forEach(button => button.onclick = () => {
    routinesState.editing = button.dataset.routineEdit;
    routinesState.days = data.routines.find(r => r.id === routinesState.editing).days;
    routinesRender(routinesState.data);
    $("#routine-title").focus();
  });
  box.querySelectorAll("[data-routine-pause]").forEach(button => button.onclick = async () => {
    const r = data.routines.find(item => item.id === button.dataset.routinePause);
    routinesRender({ ...data, ...(await api(`/api/assistant/routines/${r.id}`, { method: "PATCH", body: JSON.stringify({ active: !r.active }) })) });
  });
  box.querySelectorAll("[data-routine-remove]").forEach(button => button.onclick = async () => {
    const r = data.routines.find(item => item.id === button.dataset.routineRemove);
    if (!confirm(`Remove “${r.title}”? Its upcoming blocks come out of your calendar too.`)) return;
    routinesRender({ ...data, ...(await api(`/api/assistant/routines/${r.id}`, { method: "DELETE" })) });
  });
  const cancel = $("#routine-cancel");
  if (cancel) cancel.onclick = () => { routinesState.editing = null; routinesState.days = "01234"; routinesRender(routinesState.data); };
  $("#routine-form").onsubmit = event => {
    event.preventDefault();
    const from = fromHHMM($("#routine-from").value), to = fromHHMM($("#routine-to").value);
    routinesSave(routinesState.editing, { title: $("#routine-title").value.trim(), minutes: Number($("#routine-minutes").value),
      days: routinesState.days ?? "01234", window_start: from, window_end: to });
  };
}

async function routinesSave(id, body) {
  try {
    const result = await api(id ? `/api/assistant/routines/${id}` : "/api/assistant/routines", { method: id ? "PATCH" : "POST", body: JSON.stringify(body) });
    routinesState.editing = null; routinesState.days = "01234";
    routinesRender({ ...routinesState.data, routines: result.routines });
    if (typeof load === "function") load();
  } catch (error) {
    const note = $("#routine-error");
    if (note) { note.textContent = error.message; note.hidden = false; }
  }
}

routinesLoad();
