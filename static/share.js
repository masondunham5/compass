/* More → Share availability: free times as text for an email or LinkedIn message. */
const shareState = { days: 7 };

function shareSettings() {
  try { return JSON.parse(localStorage.getItem("compass.share") || "{}"); } catch { return {}; }
}

async function renderShare() {
  const earliest = $("#share-earliest"), latest = $("#share-latest");
  if (!earliest.dataset.ready) {
    const saved = shareSettings();
    earliest.value = String(saved.earliest ?? 540); latest.value = String(saved.latest ?? 1020);
    $("#share-min").value = String(saved.min ?? 30);
    $("#share-weekends").checked = !!saved.weekends; $("#share-keep-plan").checked = !!saved.keepPlan;
    shareState.days = saved.days || 7;
    earliest.dataset.ready = "1";
  }
  $$("#share-days [data-days]").forEach(b => b.classList.toggle("active", Number(b.dataset.days) === shareState.days));
  const options = { earliest: Number(earliest.value), latest: Number(latest.value), min: Number($("#share-min").value),
    weekends: $("#share-weekends").checked, keepPlan: $("#share-keep-plan").checked, days: shareState.days };
  try { localStorage.setItem("compass.share", JSON.stringify(options)); } catch { /* fine without it */ }
  const text = $("#share-text");
  if (options.earliest >= options.latest) { text.value = "Pick a start time before the end time."; return; }
  const query = new URLSearchParams({ days: options.days, earliest: options.earliest, latest: options.latest, min_minutes: options.min,
    weekends: options.weekends, keep_plan: options.keepPlan });
  text.value = "Finding your free time…";
  try { text.value = (await api(`/api/assistant/availability/text?${query}`)).text; }
  catch (error) { text.value = `Couldn't read your calendars: ${error.message}`; }
}

async function copyShareText() {
  const button = $("#share-copy"), field = $("#share-text");
  try { await navigator.clipboard.writeText(field.value); }
  catch { field.select(); document.execCommand("copy"); }
  button.textContent = "Copied ✓";
  setTimeout(() => { button.textContent = "Copy"; }, 1800);
}

$$("#share-days [data-days]").forEach(button => button.onclick = () => { shareState.days = Number(button.dataset.days); renderShare(); });
["#share-earliest", "#share-latest", "#share-min", "#share-weekends", "#share-keep-plan"].forEach(id => $(id).addEventListener("change", renderShare));
$("#share-copy").onclick = copyShareText;
window.renderShare = renderShare;
