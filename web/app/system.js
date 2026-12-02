import { loadRun } from "../data/loadRun.js";
import { icon } from "../controls/icons.js";
import {
  buildMonitor,
  sampleAt,
  speedAt,
  filterEvents,
} from "../data/systemModel.js";
const $ = (id) => document.getElementById(id);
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
try {
  document.querySelector(".brand").innerHTML =
    icon("drone") +
    "<span>UAV Control Center<small>UTC CAMPUS NETWORK</small></span>";
  const run = await loadRun(),
    model = buildMonitor(run),
    duration = Math.max(0, run.metrics.duration_s);
  let selected = model.ids[0],
    time = Math.min(36, duration),
    playing = false,
    last = performance.now(),
    lastPaint = 0;
  $("source").textContent = run.preview ? "SIMULATED DATA" : "RECORDED RUN";
  $("notice").textContent = run.preview
    ? "Preview environment · Simulated telemetry and derived events. No live aircraft connected."
    : "Recorded environment · Dataset replay and derived events. No live hardware connection.";
  $("metrics").innerHTML = [
    ["Aircraft", model.ids.length, "Unique UAVs in this dataset"],
    [
      "Telemetry samples",
      run.telemetry.length.toLocaleString(),
      "Recorded position and state packets",
    ],
    ["Run duration", `${num(duration)} s`, "Replay window"],
    [
      "Data warnings",
      model.events.filter((e) => e.level === "WARN").length,
      "Invalid positions or empty streams",
    ],
  ]
    .map(
      ([label, value, note], i) =>
        `<article class="metric"><span class="metric-icon">${icon(["drone", "chart", "clock", "bell"][i])}</span><div><small>${escape(label)}</small><strong>${escape(value)}</strong></div><p>${escape(note)}</p></article>`,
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
      render();
    });
    $("fleet").append(button);
    const option = document.createElement("option");
    option.value = id;
    option.textContent = id;
    $("log-uav").append(option);
  }
  $("services").innerHTML = [
    [
      "Dataset loaded",
      `${run.preview ? "Built-in preview" : "run.json"} · ${run.telemetry.length} samples`,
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
      time,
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
            `<tr><td>T+${e.time.toFixed(1)}s</td><td><span class="level ${e.level === "WARN" ? "warn" : ""}">${e.level}</span></td><td>${escape(e.source)}</td><td>${escape(e.message)}</td></tr>`,
        )
        .join("") ||
      '<tr><td colspan="4" class="empty">No events match these filters at the current replay time.</td></tr>';
    if (events.length > 200)
      $("log-count").textContent += " · showing latest 200";
  }
  function renderChart(samples) {
    const signal = $("signal").value,
      points = samples
        .map((s, i) => ({
          t: s.time_s,
          v: signal === "speed" ? speedAt(samples, i) : s[signal],
        }))
        .filter((p) => p.t <= time && Number.isFinite(p.v));
    if (!points.length) {
      $("chart").innerHTML =
        '<p class="empty">No signal samples available at this time.</p>';
      return;
    }
    let min = Math.min(...points.map((p) => p.v)),
      max = Math.max(...points.map((p) => p.v));
    if (max === min) {
      min -= 5;
      max += 5;
    }
    const width = Math.max(280, $("chart").clientWidth - 24);
    const x = (t) => 45 + (t / Math.max(duration, 1)) * (width - 65),
      y = (v) => 125 - ((v - min) / (max - min)) * 105;
    const path = points
      .map((p) => `${x(p.t).toFixed(2)},${y(p.v).toFixed(2)}`)
      .join(" ");
    $("chart").innerHTML =
      `<svg viewBox="0 0 ${width} 155" preserveAspectRatio="none" role="img" aria-label="${escape(signal)} history up to ${time.toFixed(1)} seconds"><defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#448df7" stop-opacity=".18"/><stop offset="1" stop-color="#448df7" stop-opacity=".01"/></linearGradient></defs>${[0, 0.5, 1].map((f) => `<line x1="45" x2="${width - 20}" y1="${20 + 105 * f}" y2="${20 + 105 * f}" stroke="#edf1f7" stroke-dasharray="3 4"/><text x="2" y="${24 + 105 * f}">${(max - (max - min) * f).toFixed(1)}</text>`).join("")}<polygon points="${x(points[0].t)},125 ${path} ${x(points.at(-1).t)},125" fill="url(#fill)"/><polyline points="${path}" fill="none" stroke="#3987f5" stroke-width="2.5" stroke-linejoin="round"/><line x1="${x(time)}" x2="${x(time)}" y1="15" y2="125" stroke="#8bb7f9" stroke-dasharray="4 4"/><circle cx="${x(points.at(-1).t)}" cy="${y(points.at(-1).v)}" r="4" fill="#3987f5" stroke="white" stroke-width="2"/><text x="45" y="148">0 s</text><text x="${width / 2}" y="148">${num(duration / 2)} s</text><text x="${width - 20}" text-anchor="end" y="148">${num(duration)} s</text></svg>`;
  }
  function render() {
    $("time").textContent = `${num(time)} / ${num(duration)} s`;
    $("scrubber").value = time;
    for (const button of $("fleet").children) {
      const sample = sampleAt(model.streams.get(button.dataset.uav), time);
      button.setAttribute(
        "aria-pressed",
        String(button.dataset.uav === selected),
      );
      button.querySelector("small").textContent =
        sample?.status ?? "No sample yet";
    }
    const samples = model.streams.get(selected) ?? [],
      sample = sampleAt(samples, time),
      speed = sample ? speedAt(samples, samples.indexOf(sample)) : null;
    $("aircraft-title").textContent = selected;
    $("aircraft-status").textContent = sample?.status ?? "No data";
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
  $("signal").onchange = render;
  new ResizeObserver(() =>
    renderChart(model.streams.get(selected) ?? []),
  ).observe($("chart"));
  for (const id of ["search", "level", "log-uav"])
    $(id).addEventListener("input", renderLogs);
  $("export").onclick = () =>
    download(
      "telemetry.json",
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
          provenance: "Derived from telemetry transitions; not server logs",
          replay_time_s: time,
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
  $("notice").textContent = `Unable to initialize monitor: ${error.message}`;
  $("notice").setAttribute("role", "alert");
  $("source").textContent = "DATA UNAVAILABLE";
}
