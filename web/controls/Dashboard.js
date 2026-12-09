import { routeColors, droneImage } from "../layers/uav/UavLayer.js";
import { flightState } from "../data/demoPresentation.js";
import { icon } from "./icons.js";
const esc = (v) =>
  String(v ?? "—").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
export function bindDashboard(C, viewer, run, start, uavs) {
  const $ = (s) => document.querySelector(s),
    panel = $("#panel"),
    compact = matchMedia("(max-width: 900px)"),
    toggle = $("#panel-toggle");
  let selected = run.plans[0].uav_id,
    view = "fleet",
    activeNav = "map",
    last = -1,
    currentTime = 0;
  const padName = n => run.online?.config.campus.pads.find(p=>p.node===n)?.code ?? n;
  const mission = (p) =>
    run.scenario.missions.find((m) => m.uav_id === p.uav_id);
  const state = (p) => flightState(run, p, currentTime);
  function expanded(value) {
    panel.classList.toggle("expanded", value);
    toggle.setAttribute("aria-expanded", String(value));
    toggle.querySelector(".sheet-label").textContent = value
      ? "Back to campus map"
      : "Fleet overview · Tap to expand";
    $("main").classList.toggle("sheet-expanded", compact.matches && value);
  }
  function show() {
    panel.hidden = false;
    $("#open-panel").hidden = true;
    if (compact.matches) expanded(true);
  }
  toggle.onclick = () => expanded(!panel.classList.contains("expanded"));
  let pointerStart = null;
  toggle.onpointerdown = (e) => {
    pointerStart = e.clientY;
    toggle.setPointerCapture(e.pointerId);
  };
  toggle.onpointerup = (e) => {
    if (pointerStart !== null && Math.abs(e.clientY - pointerStart) > 25) {
      expanded(e.clientY < pointerStart);
      toggle.addEventListener("click", (e) => e.stopImmediatePropagation(), {
        once: true,
        capture: true,
      });
    }
    pointerStart = null;
  };
  toggle.onpointercancel = () => {
    pointerStart = null;
  };
  compact.addEventListener("change", () => {
    panel.hidden = false;
    $("#open-panel").hidden = true;
    expanded(false);
  });
  expanded(false);
  $("#summary").innerHTML = [
    ["total", "Fleet", "drone"],
    ["active", "In flight", "play"],
    ["idle", "Standby", "pause"],
    ["alerts", "Alerts", "bell"],
  ]
    .map(
      ([key, label, i]) =>
        `<div class="stat">${icon(i)}<strong data-stat="${key}">0</strong><small>${label}</small></div>`,
    )
    .join("");
  const set = (selector, value) => {
    const element = $(selector);
    if (element && element.textContent !== String(value))
      element.textContent = value;
  };
  function buildDetails() {
    const p = run.plans.find((p) => p.uav_id === selected),
      m = mission(p),
      s = state(p),
      i = run.plans.indexOf(p);
    $("#details").innerHTML =
      `<div class="detail-title"><div><small class="overline">AIRCRAFT TELEMETRY</small><h3>${icon("drone")} ${esc(selected)}<span class="model">${run.preview ? " · M350 RTK" : run.live ? " · Live" : " · Replay"}</span></h3></div><span class="pill" data-detail="status"></span></div>
 <div class="drone-card"><div class="drone-art"><img src="${droneImage}" alt="Delivery quadcopter"><span class="aircraft-halo"></span></div><dl><div><dt>Mission</dt><dd class="accent">${run.online ? esc(selected) : s.meta ? esc(s.meta.order) : "MSN-" + String(i + 1).padStart(3, "0")}</dd></div><div><dt>Destination</dt><dd data-detail="destination">${esc(m?.goal)}</dd></div><div><dt>Payload</dt><dd>${run.online ? '<span data-detail="cargo"></span>' : s.meta ? `1 parcel · ${esc(s.meta.weight)}` : "Not provided"}</dd></div><div><dt>${run.online ? "Replay còn" : "ETA"}</dt><dd data-detail="remaining"></dd></div></dl></div>
 <div class="telemetry"><div>${icon("battery")}<strong data-detail="battery"></strong><small>Battery</small></div><div>${icon("target")}<strong data-detail="speed"></strong><small>Ground speed</small></div><div>${icon("layers")}<strong data-detail="altitude"></strong><small>Altitude · ENU</small></div></div>
 <div class="progress-title"><span>Delivery progress</span><span data-detail="progress"></span></div><div class="progress-track"><div id="mission-progress"></div></div><div class="steps">${["Pickup", "In transit", "Arriving", "Delivered"].map((l, i) => `<div class="step" data-stage="${i}"><i>${icon("check")}</i>${l}</div>`).join("")}</div>
 <div class="route-strip">${icon("pin")}<span>${esc(m?.start)}<b>→</b>${esc(m?.goal)}</span><button id="locate-uav" aria-label="Locate selected UAV" title="Locate aircraft">${icon("target")}</button></div>
 <div class="signal-line"><span><i class="status-dot"></i>${run.preview ? "GPS strong · " + s.meta.signal + "% link" : "Simulation telemetry"}</span><span data-detail="updated">Updated just now</span></div>`;
    $("#locate-uav").onclick = () => {
      const entity = uavs.entities.find((e) => e.id === selected);
      if (entity)
        viewer.flyTo(entity, {
          duration: 0.8,
          offset: new C.HeadingPitchRange(0, -0.8, 250),
        });
    };
  }
  function buildView() {
    $("#list").dataset.view = view;
    $("#panel-body").scrollTop = 0;
    $(".panel-heading h2").textContent =
      view === "analytics" ? "Campus performance" : "Fleet & Operation";
    $("#details").hidden = view !== "fleet";
    if (view === "fleet") {
      $("#list").innerHTML =
        `<div class="list-caption"><span>AIRCRAFT</span><span>STATUS / BATTERY</span></div>` +
        run.plans
          .map(
            (p, i) =>
              `<button class="fleet-row" data-uav="${esc(p.uav_id)}" style="--route:${routeColors[i % 4]}" aria-pressed="false"><span class="drone-symbol">${icon("drone")}</span><span class="aircraft-name"><strong>${esc(p.uav_id)}</strong><small>${esc(mission(p)?.goal)}</small></span><span class="pill" data-row-status></span><span class="battery" data-row-battery></span>${icon("chevron", "chevron")}</button>`,
          )
          .join("");
      buildDetails();
    } else if (view === "analytics") {
      const chart = [32, 45, 41, 65, 58, 83, 72, 95];
      $("#list").innerHTML =
        `<div class="section-intro"><span class="overline">TODAY'S OVERVIEW</span><h3>Small flights. Big impact.</h3><p>${run.preview ? "A day of campus logistics, at a glance." : "Metrics for the current simulation."}</p></div><div class="analytics-grid">${(run.preview
          ? [
              [128, "Deliveries today", "↑ 18% vs yesterday"],
              ["98.4%", "On-time arrival", "↑ 2.1% this week"],
              ["42.6 km", "Distance flown", "Across 4 aircraft"],
              ["8.2 kg", "CO₂ avoided", "Estimated demo value"],
            ]
          : [
              [
                run.metrics.duration_s.toFixed(1) + " s",
                "Duration",
                "Toàn bộ replay",
              ],
              [
                run.metrics.minimum_separation_m?.toFixed(2) ?? "—",
                "Min. separation (m)",
                "Toàn bộ replay",
              ],
              [
                run.metrics.total_delay_s + " s",
                "Scheduling delay",
                "Toàn bộ replay",
              ],
            ]
        )
          .map(
            ([value, label, note]) =>
              `<div><small>${label}</small><strong>${value}</strong><span>${note}</span></div>`,
          )
          .join(
            "",
          )}</div>${run.preview ? `<div class="chart-card"><div class="chart-title"><b>Delivery activity</b><span>Today</span></div><div class="bars">${chart.map((v, i) => `<div><span style="height:${v}%"></span><small>${["08", "09", "10", "11", "12", "13", "14", "15"][i]}</small></div>`).join("")}</div><div class="chart-legend"><i></i> Completed deliveries · hourly</div></div><div class="insight">${icon("check")}<div><b>Campus running smoothly</b><p>All routes available. Next maintenance in 12 flight hours.</p></div></div>` : ""}`;
    } else if (run.online) {
      $("#list").innerHTML = run.online.snapshot.orders.map(order =>
        `<div class="delivery-card" data-order-card><div class="delivery-heading"><strong>${esc(order.order_id)}</strong><span class="pill" data-order="${esc(order.order_id)}"></span></div><div class="delivery-route">${esc(padName(order.goal))} · ${order.mass_kg} kg</div><div class="delivery-footer"><span data-assigned></span> · Hạn ${order.deadline_s}s</div></div>`,
      ).join("");
    } else {
      $("#list").innerHTML =
        `<div class="section-intro"><span class="overline">${view === "orders" ? "DELIVERY QUEUE" : "MISSION CONTROL"}</span><h3>${view === "orders" ? "Every parcel, in view." : "On course. On time."}</h3><p>Select a delivery to inspect its aircraft.</p></div>` +
        run.plans
          .map((p, i) => {
            const s = state(p),
              m = mission(p);
            return `<button class="delivery-card" data-uav="${esc(p.uav_id)}" style="--route:${routeColors[i % 4]}"><div class="delivery-heading"><span class="parcel-icon">${icon(view === "orders" ? "box" : "mission")}</span><div><strong>${s.meta ? esc(s.meta.order) : "MSN-" + (i + 1)}</strong><small>${s.meta ? esc(s.meta.cargo) : esc(p.uav_id)}</small></div><span class="pill" data-card-status></span></div><div class="delivery-route"><span class="route-origin">Operations hub</span><span>${icon("pin")}${esc(m?.goal)} ${s.meta ? `<b>${esc(s.meta.zone)}</b>` : ""}</span></div><div class="delivery-footer"><span>${esc(p.uav_id)}${s.meta ? " · " + esc(s.meta.weight) : ""}</span><span data-card-eta></span>${icon("chevron")}</div></button>`;
          })
          .join("");
    }
    $("#source").textContent = run.preview
      ? "● Demo workspace · All operational values are simulated"
      : run.live ? "● Live campus · backend" : run.online ? `● ${run.online.snapshot.policy.name} · Replay campus · kết quả toàn phiên: ${run.online.snapshot.status}` : "● Simulation replay · Imported run";
    tick();
  }
  window.addEventListener("campus-update", () => {
    if (view === "orders" || view === "missions" || view === "analytics") buildView();
    else tick();
  });
  function select(id) {
    const previous = view;
    selected = id;
    view = "fleet";
    activeNav = "fleet";
    syncNav();
    if (previous === "fleet") {
      buildDetails();
      tick();
    } else buildView();
    highlight();
  }
  function highlight() {
    uavs.entities.forEach((e, i) => {
      const active = e.id === selected;
      if(e.billboard)e.billboard.scale = active ? 1.12 : 0.85;
      e.label.backgroundColor = C.Color.fromCssColorString(
        active ? "#132e49" : routeColors[i % 4],
      ).withAlpha(0.94);
    });
  }
  function syncNav() {
    document.querySelectorAll("[data-view]").forEach((b) => {
      const active = b.dataset.view === (b.closest("nav") ? activeNav : view);
      b.classList.toggle("active", active);
      b.setAttribute("aria-pressed", String(active));
    });
  }
  $("#list").onclick = (e) => {
    const row = e.target.closest("[data-uav]");
    if (row) select(row.dataset.uav);
  };
  document.querySelectorAll("[data-view]").forEach(
    (b) =>
      (b.onclick = () => {
        activeNav = b.closest("nav") ? b.dataset.view : activeNav;
        view = b.dataset.view === "map" ? "fleet" : b.dataset.view;
        syncNav();
        if (b.dataset.view === "map" && compact.matches) expanded(false);
        else show();
        buildView();
      }),
  );
  $("#close-panel").onclick = () => {
    if (compact.matches) {
      expanded(false);
      return;
    }
    panel.hidden = true;
    $("#open-panel").hidden = false;
  };
  $("#open-panel").onclick = show;
  viewer.selectedEntityChanged.addEventListener((e) => {
    if (e && run.plans.some((p) => p.uav_id === e.id)) {
      select(e.id);
      show();
    }
  });
  function tick() {
    const states = run.plans.map(state);
    if(run.online) {
      document.querySelectorAll("[data-order]").forEach(element => {
        const order = run.online.snapshot.orders.find(item => item.order_id === element.dataset.order);
        const card = element.closest("[data-order-card]");
        card.hidden = order.release_time_s > currentTime;
        const assigned = run.online.assignments.findLast(item =>
          item.order_id === order.order_id && item.time_s <= currentTime,
        );
        const status = order.delivered_at != null && order.delivered_at <= currentTime
          ? "Đã giao" : assigned ? "Đã phân công" : "Chờ";
        if (element.textContent !== status) element.textContent = status;
        const assignee = card.querySelector("[data-assigned]");
        const name = assigned?.uav_id ?? "Chưa phân công";
        if (assignee.textContent !== name) assignee.textContent = name;
      });
      const v=run.online.vehicle_state.filter(v=>v.uav_id===selected && v.time_s<=currentTime).at(-1);
      set('[data-detail="cargo"]',v ? `${v.cargo?.length ?? 0} kiện` : "—");
      const goal=run.online.snapshot.orders.find(o=>o.order_id===v?.cargo?.[0])?.goal ?? run.online.config.fleet.find(v=>v.uav_id===selected)?.home;
      set('[data-detail="destination"]',padName(goal));
    }
    set('[data-stat="total"]', run.plans.length);
    set('[data-stat="active"]', states.filter((s) => s.moving).length);
    set('[data-stat="idle"]', states.filter((s) => !s.moving).length);
    set('[data-stat="alerts"]', run.preview ? "0" : "—");
    document.querySelectorAll("[data-uav]").forEach((row) => {
      const p = run.plans.find((p) => p.uav_id === row.dataset.uav),
        s = state(p);
      row.classList.toggle("selected", p.uav_id === selected);
      row.setAttribute("aria-pressed", String(p.uav_id === selected));
      const status = row.querySelector("[data-row-status],[data-card-status]");
      status.textContent = s.status;
      status.classList.toggle("idle", s.waiting);
      const battery = row.querySelector("[data-row-battery]");
      if (battery) {
        battery.innerHTML =
          icon("battery") + (s.battery === null ? "N/A" : s.battery + "%");
      }
      const eta = row.querySelector("[data-card-eta]");
      if (eta)
        eta.textContent = s.complete
          ? "Delivered"
          : s.waiting
            ? "Scheduled"
            : "ETA " + s.remaining + "s";
    });
    if (view === "fleet") {
      const s = state(run.plans.find((p) => p.uav_id === selected));
      for (const [key, value] of Object.entries({
        status: s.status,
        remaining: run.live ? "Live · không dự đoán" : s.complete
          ? "Delivered"
          : s.waiting
            ? "Awaiting dispatch"
            : s.remaining + " sec",
        battery: s.battery === null ? "N/A" : s.battery + "%",
        speed: s.speed.toFixed(1) + " m/s",
        altitude: s.position[2].toFixed(0) + " m",
        progress: s.progress + "%",
      }))
        set(`[data-detail="${key}"]`, value);
      $("#mission-progress").style.width = s.progress + "%";
      document.querySelectorAll("[data-stage]").forEach((e) => {
        e.classList.toggle("done", +e.dataset.stage < s.stage || s.complete);
        e.classList.toggle(
          "current",
          +e.dataset.stage === s.stage && !s.complete,
        );
      });
    }
  }
  $("#activity-toggle").onclick = () => {
    const pop = $("#activity-popover");
    pop.hidden = !pop.hidden;
    $("#activity-toggle").setAttribute("aria-expanded", String(!pop.hidden));
  };
  document.addEventListener("click", (e) => {
    if (!e.target.closest("#activity-popover,#activity-toggle")) {
      $("#activity-popover").hidden = true;
      $("#activity-toggle").setAttribute("aria-expanded", "false");
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      $("#activity-popover").hidden = true;
      if (compact.matches) expanded(false);
    }
  });
  if (!run.preview) {
    $("#weather-strip").hidden = true;
    $("#activity-toggle").hidden = true;
  }
  viewer.clock.onTick.addEventListener((clock) => {
    currentTime = C.JulianDate.secondsDifference(clock.currentTime, start);
    const stamp = run.live ? Math.floor(currentTime) :
      currentTime >= run.metrics.duration_s - 1e-6
        ? "ended"
        : Math.floor(currentTime);
    if (stamp !== last) {
      last = stamp;
      tick();
    }
  });
  buildView();
  highlight();
}
