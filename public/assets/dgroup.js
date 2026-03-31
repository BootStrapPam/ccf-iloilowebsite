function $(sel) {
  return document.querySelector(sel);
}

function computeAge(birthday) {
  if (!birthday) return null;
  const dob = new Date(birthday);
  if (Number.isNaN(dob.getTime())) return null;
  const now = new Date();
  let age = now.getFullYear() - dob.getFullYear();
  const m = now.getMonth() - dob.getMonth();
  if (m < 0 || (m === 0 && now.getDate() < dob.getDate())) age -= 1;
  return age < 0 ? null : age;
}

function parseAgeInput(value) {
  if (value === null || value === undefined) return null;
  const num = Number(value);
  if (!Number.isFinite(num)) return null;
  if (num < 0 || num > 120) return null;
  return Math.floor(num);
}

function ministryLabel(ministry) {
  const map = {
    nxtgen: "NxtGen",
    elevate: "Elevate Iloilo",
    wow: "WOW",
    movement: "Movement",
    b1g: "B1G",
  };
  return map[ministry] ?? ministry;
}

function statusLabel(status) {
  const map = {
    single: "Single",
    married: "Married",
    solo_parent: "Solo Parent",
    widow: "Widow",
    widower: "Widower",
  };
  return map[status] ?? status;
}

async function fetchSchedules({ ministry, gender, status }) {
  const qs = new URLSearchParams({ ministry, gender, status });
  const res = await fetch(`/api/schedules?${qs.toString()}`);
  if (!res.ok) return [];
  const json = await res.json();
  return Array.isArray(json?.schedules) ? json.schedules : [];
}

function show(el) {
  el.hidden = false;
}
function hide(el) {
  el.hidden = true;
}

function resetScheduleUI() {
  const scheduleWrap = $("#scheduleWrap");
  const schedule = $("#scheduleId");
  const scheduleHint = $("#scheduleHint");
  const followup = $("#followup");
  schedule.innerHTML = `<option value="">Select a schedule…</option>`;
  scheduleHint.textContent = "";
  followup.textContent = "";
  hide(scheduleWrap);
}

async function updateConditionalUI() {
  const ministry = $("#ministry").value;
  const gender = $("#gender").value;
  const status = $("#status").value;

  const nxtgenBox = $("#nxtgenBox");
  const scheduleWrap = $("#scheduleWrap");
  const scheduleHint = $("#scheduleHint");

  resetScheduleUI();

  if (!ministry) {
    hide(nxtgenBox);
    return;
  }

  if (ministry === "nxtgen") {
    show(nxtgenBox);
    scheduleHint.textContent =
      "For NxtGen, we’ll connect you via the official Facebook page (no schedule selection needed).";
    return;
  }

  hide(nxtgenBox);

  if (!gender || !status) {
    scheduleHint.textContent = "Select your gender and status to see available DGroup schedules.";
    show(scheduleWrap);
    return;
  }

  const schedules = await fetchSchedules({ ministry, gender, status });
  const schedule = $("#scheduleId");
  if (schedules.length === 0) {
    scheduleHint.textContent =
      "No schedules are available for this selection yet (dummy data). Submit anyway and we’ll follow up.";
    show(scheduleWrap);
    return;
  }

  for (const s of schedules) {
    const opt = document.createElement("option");
    opt.value = s.id;
    opt.textContent = s.label;
    opt.dataset.leaderName = s.leaderName;
    opt.dataset.leaderContact = s.leaderContact;
    schedule.appendChild(opt);
  }
  scheduleHint.textContent = `Schedules for ${ministryLabel(ministry)} • ${statusLabel(status)}.`;
  show(scheduleWrap);
}

function onScheduleChange() {
  const schedule = $("#scheduleId");
  const selected = schedule.selectedOptions[0];
  const followup = $("#followup");
  if (!selected || !selected.value) {
    followup.textContent = "";
    return;
  }
  const leader = selected.dataset.leaderName || "DLeader";
  const contact = selected.dataset.leaderContact || "";
  followup.textContent = contact ? `Follow up with: ${leader} (${contact})` : `Follow up with: ${leader}`;
}

async function submitForm(ev) {
  ev.preventDefault();

  const error = $("#formError");
  const success = $("#formSuccess");
  error.textContent = "";
  success.textContent = "";

  const name = $("#name").value.trim();
  const gender = $("#gender").value;
  const address = $("#address").value.trim();
  const birthday = $("#birthday").value;
  const ageInput = parseAgeInput($("#age").value);
  const status = $("#status").value;
  const ministry = $("#ministry").value;
  const scheduleId = $("#scheduleId").value;

  const computedAge = computeAge(birthday);
  const age = computedAge ?? ageInput;
  $("#agePreview").textContent =
    computedAge === null ? "Tip: If you add a birthday, we’ll auto-compute your age." : `Age (auto): ${computedAge}`;

  if (!name || !gender || !address || !status || !ministry) {
    error.textContent = "Please complete all required fields (name, gender, address, status, ministry).";
    return;
  }

  if (!birthday && age === null) {
    error.textContent = "Please provide either your birthday or your age.";
    return;
  }

  if (ministry !== "nxtgen" && !scheduleId) {
    error.textContent = "Please choose a schedule.";
    return;
  }

  const payload = { name, gender, address, birthday, age, status, ministry, scheduleId };
  const res = await fetch("/api/dgroup", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  const json = await res.json().catch(() => ({}));
  if (!res.ok) {
    error.textContent = json?.error || "Submission failed. Please try again.";
    return;
  }

  success.textContent = `Submitted! We’ll connect you with ${json?.followUpWith || "a DLeader"}.`;
  $("#dgroupForm").reset();
  $("#agePreview").textContent = "";
  resetScheduleUI();
  hide($("#nxtgenBox"));
}

function init() {
  $("#birthday").addEventListener("change", () => {
    const age = computeAge($("#birthday").value);
    $("#agePreview").textContent =
      age === null ? "Tip: If you add a birthday, we’ll auto-compute your age." : `Age (auto): ${age}`;
    if (age !== null) $("#age").value = String(age);
  });

  $("#age").addEventListener("input", () => {
    const computed = computeAge($("#birthday").value);
    if (computed !== null) return;
    const parsed = parseAgeInput($("#age").value);
    $("#agePreview").textContent =
      parsed === null ? "Tip: If you add a birthday, we’ll auto-compute your age." : `Age: ${parsed}`;
  });

  $("#ministry").addEventListener("change", updateConditionalUI);
  $("#gender").addEventListener("change", updateConditionalUI);
  $("#status").addEventListener("change", updateConditionalUI);
  $("#scheduleId").addEventListener("change", onScheduleChange);
  $("#dgroupForm").addEventListener("submit", submitForm);

  updateConditionalUI();
}

init();
