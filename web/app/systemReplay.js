import { mountControlHeader, setSessionStatus } from "../controls/ControlHeader.js";
import { campusReplayFor } from "../data/campusSessions.js";
import { loadRun } from "../data/loadRun.js";
import { icon } from "../controls/icons.js";
import {
  buildMonitor,
  sampleAt,
  speedAt,
  filterEvents,
  operationState,
  separationAssessment,
  signalDomain,
} from "../data/systemModel.js";
const $ = (id) => document.getElementById(id);
$("archive-system").hidden = false;
$("archive-controls").hidden = false;
const escape = (value) =>
  String(value ?? "—").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const num = (value) => (Number.isFinite(value) ? value.toFixed(1) : "—");
function download(name, content, type = "application/json") {
  const url = URL.createObjectURL(new Blob([content], { type })),
    link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function selectInspectorTab(name, focus = false) {
  for (const tab of document.querySelectorAll('[role="tab"]')) {
    const active = tab.id === "tab-" + name;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    $(tab.getAttribute("aria-controls")).hidden = !active;
    if (active && focus) tab.focus();
  }
}
const inspectorTabs = [...document.querySelectorAll('[role="tab"]')];
for (const [index, tab] of inspectorTabs.entries()) {
  tab.onclick = () => selectInspectorTab(tab.id.slice(4));
  tab.onkeydown = (event) => {
    let next;
    if (event.key === "ArrowRight") next = (index + 1) % inspectorTabs.length;
    if (event.key === "ArrowLeft")
      next = (index + inspectorTabs.length - 1) % inspectorTabs.length;
    if (event.key === "Home") next = 0;
    if (event.key === "End") next = inspectorTabs.length - 1;
    if (next === undefined) return;
    event.preventDefault();
    selectInspectorTab(inspectorTabs[next].id.slice(4), true);
  };
}
$("guide-aircraft").onclick = () =>
  document.querySelector("#fleet button")?.focus();
$("guide-replay").onclick = () => {
  selectInspectorTab("mission", true);
};
$("guide-events").onclick = () => {
  selectInspectorTab("events", true);
};
const query = new URLSearchParams(location.search);
mountControlHeader("system", query);
const replay = campusReplayFor(query);
let failedRun;
try {
  const run = await loadRun(replay.file),
    model = buildMonitor(run),
    duration = Math.max(0, run.metrics.duration_s);
  $("run-facts").innerHTML = [
    ["Run ID", run.run_id],
    ["Schema", run.schema_version],
    [
      "Scheduler",
      run.scheduler
        ? run.scheduler.name + " / " + run.scheduler.version
        : "Not recorded",
    ],
    ["Delay step", num(run.scheduler?.parameters?.delay_step_s) + " s"],
    ["Delay limit", num(run.scheduler?.parameters?.max_delay_s) + " s"],
    ["Separation rule", num(run.metrics.separation?.required_m) + " m"],
    [
      "Obstacle check",
      run.metrics.obstacles?.status?.replaceAll("_", " ") ?? "Not recorded",
    ],
  ]
    .map(
      ([label, value]) =>
        `<div><dt>${escape(label)}</dt><dd>${escape(value)}</dd></div>`,
    )
    .join("");
  setSessionStatus("replay");
  if (!run.online && run.run_status && run.run_status !== "success") {
    failedRun = run;
    throw new Error(run.failure_reason);
  }
  let selected = model.ids[0],
    time = Math.min(36, duration),
    playing = false,
    last = performance.now(),
    lastPaint = 0;
  $("source").textContent = run.preview ? "SIMULATED DATA" : "RECORDED RUN";
  const outcome = run.online?.snapshot;
  $("notice").textContent = outcome
    ? `${replay.title} · Replay · ${outcome.status}${outcome.failure_reason ? " · " + outcome.failure_reason : ""}`
    : run.preview ? "Simulated telemetry and derived events." : "Recorded telemetry and events.";
  const assessment = separationAssessment(run);
  const warningCount = model.events.filter((e) =>
    ["WARN", "ERROR"].includes(e.level),
  ).length;
  $("metrics").innerHTML =
    '<div class="coordination ' +
    assessment.kind +
    '"><div><strong>' +
    escape(assessment.label) +
    "</strong><p>" +
    escape(assessment.detail) +
    "</p></div><div><strong>" +
    run.plans.length +
    " flight plans loaded</strong><p>Scheduled delay: " +
    num(run.metrics.total_delay_s) +
    " s total · " +
    (run.preview ? "illustrative schedule" : "recorded plan") +
    "</p></div></div>" +
    ["Active missions", "Queued", "Completed", "Run warnings / errors"]
      .map(
        (label, i) =>
          '<article class="metric"><span class="metric-icon">' +
          icon(["drone", "clock", "check", "bell"][i]) +
          "</span><div><small>" +
          label +
          '</small><strong id="overview-' +
          i +
          '">0</strong></div></article>',
      )
      .join("");
  $("fleet-count").textContent = `${model.ids.length} UAVs`;
  for (const id of model.ids) {
    const button = document.createElement("button");
    button.className = "aircraft";
    button.dataset.uav = id;
    button.innerHTML = `<span class="aircraft-icon">${icon("drone")}</span><span><strong>${escape(id)}</strong><small>Awaiting sample</small></span><span class="dot"></span>`;
    button.addEventListener("click", () => {
      selected = id;
      $("log-uav").value = id;
      $("search").value = "";
      $("level").value = "all";
      $("jump-status").textContent = "";
      render();
    });
    $("fleet").append(button);
    const option = document.createElement("option");
    option.value = id;
    option.textContent = id;
    $("log-uav").append(option);
  }
  $("log-uav").value = selected;
  document.querySelector(".log-foot").textContent = run.events
    ? "Events from the run contract. Export includes each event’s origin. Select a time to inspect that moment."
    : "Events derived from telemetry; not server logs. Select a time to inspect that moment.";
  $("services").innerHTML = [
    [
      "Dataset loaded",
      `${run.preview ? "Built-in preview" : replay.title} · ${run.telemetry.length} samples`,
    ],
    [
      "Replay engine ready",
      "Local browser clock · independent of map playback",
    ],
    [
      "Telemetry indexed",
      `${model.ids.length} aircraft streams · ordered by timestamp`,
    ],
  ]
    .map(
      ([title, note]) =>
        `<div class="service"><span class="pulse"></span><div><strong>${escape(title)}</strong><p>${escape(note)}</p></div></div>`,
    )
    .join("");
  function currentEvents() {
    return filterEvents(model.events, {
      time: $("event-window").value === "all" ? duration : time,
      level: $("level").value,
      uav: $("log-uav").value,
      query: $("search").value,
    });
  }
  function renderLogs() {
    const events = currentEvents();
    $("log-count").textContent = `${events.length} events`;
    $("logs").innerHTML =
      events
        .slice(0, 200)
        .map(
          (e) =>
            `<tr><td><button class="event-jump" data-time="${e.time}" data-uav="${escape(e.source)}" aria-label="Inspect ${escape(e.source)} at ${e.time.toFixed(1)} seconds">T+${e.time.toFixed(1)}s ↗</button></td><td><span class="level ${["WARN", "ERROR"].includes(e.level) ? "warn" : ""}">${e.level}</span></td><td>${escape(e.source)}<small class="event-origin">${escape(e.origin ?? "derived")}</small></td><td>${escape(e.message)}</td></tr>`,
        )
        .join("") ||
      '<tr><td colspan="4" class="empty">No events match these filters at the current replay time.</td></tr>';
    $("log-context").textContent =
      ($("log-uav").value === "all" ? "All aircraft" : $("log-uav").value) +
      " · " +
      ($("event-window").value === "all"
        ? "entire run"
        : "through T+" + num(time) + " s");
    if (events.length > 200)
      $("log-count").textContent += " · showing latest 200";
  }
  let chartPoints = [];
  let sampleSelection = null,
    sampleContext = "",
    chartPosition;
  let scheduleSelection = "";
  function renderChart(samples) {
    const signal = $("signal").value,
      points = samples
        .map((s, i) => ({
          t: s.time_s,
          v: signal === "speed" ? speedAt(samples, i) : s[signal],
        }))
        .filter((p) => p.t <= time && Number.isFinite(p.v));
    chartPoints = points;
    $("sample-picker").max = Math.max(0, points.length - 1);
    $("sample-picker").disabled = !points.length;
    const context = selected + signal + time;
    if (context !== sampleContext) sampleSelection = null;
    sampleContext = context;
    $("sample-picker").value =
      sampleSelection ?? Math.max(0, points.length - 1);
    showSample();
    if (!points.length) {
      $("chart").innerHTML =
        '<p class="empty">No signal samples available at this time.</p>';
      return;
    }
    const { min, max } = signalDomain(
      points.map((p) => p.v),
      signal,
    );
    const width = Math.max(280, $("chart").clientWidth - 24);
    const x = (t) => 45 + (t / Math.max(duration, 1)) * (width - 65),
      y = (v) => 125 - ((v - min) / (max - min)) * 105;
    chartPosition = { x, y };
    const path = points
      .map((p) => `${x(p.t).toFixed(2)},${y(p.v).toFixed(2)}`)
      .join(" ");
    $("chart").innerHTML =
      `<svg viewBox="0 0 ${width} 155" preserveAspectRatio="none" role="img" aria-label="${escape(signal)} history up to ${time.toFixed(1)} seconds"><defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#448df7" stop-opacity=".18"/><stop offset="1" stop-color="#448df7" stop-opacity=".01"/></linearGradient></defs>${[0, 0.5, 1].map((f) => `<line x1="45" x2="${width - 20}" y1="${20 + 105 * f}" y2="${20 + 105 * f}" stroke="#edf1f7" stroke-dasharray="3 4"/><text x="2" y="${24 + 105 * f}">${(max - (max - min) * f).toFixed(1)}</text>`).join("")}<polygon points="${x(points[0].t)},125 ${path} ${x(points.at(-1).t)},125" fill="url(#fill)"/><polyline points="${path}" fill="none" stroke="#3987f5" stroke-width="2.5" stroke-linejoin="round"/><line x1="${x(time)}" x2="${x(time)}" y1="15" y2="125" stroke="#8bb7f9" stroke-dasharray="4 4"/><circle id="selected-sample" cx="${x(points.at(-1).t)}" cy="${y(points.at(-1).v)}" r="4" fill="#3987f5" stroke="white" stroke-width="2"/><text x="45" y="148">0 s</text><text x="${width / 2}" y="148">${num(duration / 2)} s</text><text x="${width - 20}" text-anchor="end" y="148">${num(duration)} s</text></svg>`;
    showSample();
  }
  function showSample() {
    const point = chartPoints[Number($("sample-picker").value)];
    const marker = $("selected-sample");
    if (point && marker && chartPosition) {
      marker.setAttribute("cx", chartPosition.x(point.t));
      marker.setAttribute("cy", chartPosition.y(point.v));
    }
    $("sample-value").textContent = point
      ? "T+" +
        num(point.t) +
        " s · " +
        num(point.v) +
        ($("signal").value === "speed" ? " m/s" : " m")
      : "No sample";
  }
  $("sample-picker").oninput = () => {
    setPlaying(false);
    sampleSelection = Number($("sample-picker").value);
    showSample();
  };
  function render() {
    const states = model.ids.map((id) =>
      operationState(run, id, sampleAt(model.streams.get(id), time), time),
    );
    ["In flight", "Queued", "Completed"].forEach(
      (state, i) =>
        ($("overview-" + i).textContent = states.filter((s) =>
          i === 0
            ? ["In flight", "Picking up", "Delivering"].includes(s)
            : s === state,
        ).length),
    );
    $("overview-3").textContent = warningCount;
    $("export").textContent = "↓ Export " + selected;
    $("export-scope").textContent = "Telemetry JSON · 0–" + num(time) + " s";
    $("time").textContent = `${num(time)} / ${num(duration)} s`;
    $("scrubber").value = time;
    for (const button of $("fleet").children) {
      const sample = sampleAt(model.streams.get(button.dataset.uav), time);
      button.setAttribute(
        "aria-pressed",
        String(button.dataset.uav === selected),
      );
      button.querySelector("small").textContent = operationState(
        run,
        button.dataset.uav,
        sample,
        time,
      );
    }
    const samples = model.streams.get(selected) ?? [],
      sample = sampleAt(samples, time),
      speed = sample ? speedAt(samples, samples.indexOf(sample)) : null;
    $("aircraft-title").textContent = selected;
    $("aircraft-status").textContent = operationState(
      run,
      selected,
      sample,
      time,
    );
    const plan = run.plans.find((p) => p.uav_id === selected),
      mission = run.scenario.missions?.find((m) => m.uav_id === selected);
    if (scheduleSelection !== selected) {
      scheduleSelection = selected;
      const at = (value) =>
        Number.isFinite(value) ? "T+" + num(value) + " s" : "Not recorded";
      $("mission-facts").innerHTML = [
        ["Mission", mission?.mission_id ?? "Not recorded"],
        ["Priority", mission?.priority ?? "Not recorded"],
        ["Release", at(mission?.release_time_s)],
        [
          "Deadline",
          mission?.deadline_s == null ? "No deadline" : at(mission.deadline_s),
        ],
        ["Departure", at(plan?.departure_time_s)],
        ["Completion", at(plan?.completion_time_s)],
      ]
        .map(
          ([label, value]) =>
            `<div><small>${label}</small><strong>${escape(value)}</strong></div>`,
        )
        .join("");
      const names = {
        waiting: "Waiting",
        pickup: "Pickup",
        flying: "Flight",
        transit: "Flight",
        delivery: "Delivery",
      };
      $("schedule-stages").innerHTML =
        (plan?.segments ?? [])
          .map(
            ([start, end, , , status]) =>
              `<button class="schedule-stage" data-start="${start}" data-end="${end}" title="Pause replay at ${num(start)} seconds"><span>${escape(names[status] ?? status)}</span><strong>${num(start)}-${num(end)} s</strong><small>${num(end - start)} s duration</small></button>`,
          )
          .join("") || "<p>No segment schedule recorded.</p>";
      $("schedule-note").textContent =
        "Times relative to run start. " +
        (run.preview
          ? "Illustrative schedule; not an evaluated scheduling result."
          : "Recorded plan; changing replay time does not reschedule missions.");
    }
    for (const stage of $("schedule-stages").querySelectorAll("button")) {
      stage.setAttribute(
        "aria-current",
        time >= Number(stage.dataset.start) && time < Number(stage.dataset.end)
          ? "step"
          : "false",
      );
    }
    const route = mission
      ? mission.start + " → " + mission.goal
      : "Route not provided";
    const delay = Number.isFinite(plan?.delay_s) ? plan.delay_s : null;
    const pickupStart = plan?.pickup_start_s ?? delay;
    $("mission-context").textContent =
      route +
      " · " +
      (delay === null
        ? "Schedule not provided"
        : time < pickupStart
          ? "Queued for " +
            num(pickupStart - time) +
            " s more. " +
            (run.preview
              ? "Demonstration departure delay"
              : "Waiting until pickup at T+" +
                num(pickupStart) +
                " s; reason: " +
                (plan?.delay_reason ?? "not recorded"))
          : "Scheduled delay " + num(delay) + " s") +
      ".";
    $("readings").innerHTML = [
      ["East / X", sample?.x, "m"],
      ["North / Y", sample?.y, "m"],
      ["Altitude / Z", sample?.z, "m"],
      ["Derived speed", speed, "m/s"],
    ]
      .map(
        ([label, value, unit]) =>
          `<div class="reading"><small>${label}</small><strong>${num(value)}<em>${unit}</em></strong></div>`,
      )
      .join("");
    $("sample-age").textContent = sample
      ? `Sample T+${num(sample.time_s)} s · age ${num(time - sample.time_s)} s`
      : "No sample at current time";
    $("raw").textContent = sample
      ? JSON.stringify(sample, null, 2)
      : "No sample available.";
    renderChart(samples);
    renderLogs();
  }
  function setPlaying(value) {
    playing = value;
    $("play").textContent = playing ? "Pause" : "Play";
    $("play").setAttribute(
      "aria-label",
      playing ? "Pause replay" : "Play replay",
    );
  }
  $("scrubber").max = duration;
  for (const id of ["play", "reset", "scrubber", "export", "export-logs"])
    $(id).disabled = false;
  $("play").onclick = () => {
    if (time >= duration) time = 0;
    setPlaying(!playing);
    render();
  };
  $("reset").onclick = () => {
    time = 0;
    setPlaying(false);
    render();
  };
  $("scrubber").oninput = () => {
    time = Number($("scrubber").value);
    setPlaying(false);
    render();
  };
  $("schedule-stages").onclick = (event) => {
    const stage = event.target.closest("button[data-start]");
    if (!stage) return;
    time = Math.min(duration, Number(stage.dataset.start));
    setPlaying(false);
    render();
  };
  $("signal").onchange = render;
  new ResizeObserver(() =>
    renderChart(model.streams.get(selected) ?? []),
  ).observe($("chart"));
  $("logs").onclick = (event) => {
    const button = event.target.closest(".event-jump");
    if (!button) return;
    time = Math.min(duration, Number(button.dataset.time));
    setPlaying(false);
    if (model.ids.includes(button.dataset.uav)) {
      selected = button.dataset.uav;
      $("log-uav").value = selected;
    }
    render();
    $("jump-status").textContent =
      "Paused at T+" + num(time) + " s · " + selected;
    selectInspectorTab("telemetry", true);
    $("aircraft-title").scrollIntoView({
      block: "center",
      behavior: "instant",
    });
  };
  $("log-uav").onchange = () => {
    if (model.ids.includes($("log-uav").value)) {
      selected = $("log-uav").value;
      render();
    } else renderLogs();
  };
  $("clear-filters").onclick = () => {
    $("search").value = "";
    $("level").value = "all";
    $("log-uav").value = selected;
    $("event-window").value = "current";
    renderLogs();
  };
  for (const id of ["search", "level", "event-window"])
    $(id).addEventListener("input", renderLogs);
  $("export").onclick = () =>
    download(
      selected + "-telemetry-0-" + time.toFixed(1) + "s.json",
      JSON.stringify(
        {
          source: run.preview ? "simulated" : "recorded",
          uav_id: selected,
          replay_time_s: time,
          telemetry: model.streams
            .get(selected)
            .filter((s) => s.time_s <= time),
        },
        null,
        2,
      ),
    );
  $("export-logs").onclick = () =>
    download(
      "events.json",
      JSON.stringify(
        {
          provenance: run.events
            ? "Versioned run events; origin stored per event"
            : "Derived from telemetry transitions; not server logs",
          replay_time_s: time,
          filters: {
            aircraft: $("log-uav").value,
            severity: $("level").value,
            query: $("search").value,
            time_window: $("event-window").value,
          },
          events: currentEvents(),
        },
        null,
        2,
      ),
    );
  function tick(now) {
    if (playing) {
      time = Math.min(
        duration,
        time + ((now - last) / 1000) * Number($("rate").value),
      );
      if (time >= duration) setPlaying(false);
      if (now - lastPaint > 100 || !playing) {
        render();
        lastPaint = now;
      }
    }
    last = now;
    requestAnimationFrame(tick);
  }
  render();
  requestAnimationFrame(tick);
} catch (error) {
  setSessionStatus("error");
  $("notice").textContent = `Unable to initialize monitor: ${error.message}`;
  $("notice").setAttribute("role", "alert");
  $("source").textContent = failedRun
    ? "RUN " + failedRun.run_status.toUpperCase()
    : "DATA UNAVAILABLE";
  if (failedRun) {
    $("notice").textContent = "No feasible replay: " + failedRun.failure_reason;
    $("metrics").innerHTML =
      '<div class="coordination warning"><strong>No schedule produced by this baseline</strong><p>This does not prove that every scheduling method is infeasible.</p></div>';
    $("aircraft-title").textContent = "No trajectory available";
    selectInspectorTab("events");
    $("logs").innerHTML = failedRun.events
      .map(
        (e) =>
          "<tr><td>" +
          num(e.time_s) +
          " s</td><td>" +
          escape(e.severity) +
          "</td><td>" +
          escape(e.source) +
          "</td><td>" +
          escape(e.message) +
          "</td></tr>",
      )
      .join("");
    $("log-count").textContent = failedRun.events.length + " events";
    $("log-context").textContent = "Failure report · full run";
    for (const id of [
      "search",
      "level",
      "log-uav",
      "event-window",
      "clear-filters",
    ])
      $(id).disabled = true;
  }
}
