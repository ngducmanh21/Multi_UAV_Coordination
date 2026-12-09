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
export function bindDashboard(C, viewer, run, start, uavs, initialView) {
  const $ = (s) => document.querySelector(s),
    panel = $("#panel"),
    compact = matchMedia("(max-width: 900px)"),
    toggle = $("#panel-toggle");
  let selected = run.plans[0].uav_id,
    view = "fleet",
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
  ]
    .map(([key, label, iconName]) =>
      `<div class="stat">${icon(iconName)}<strong data-stat="${key}">—</strong><small>${label}</small></div>`,
    ).join("");
  $("#summary").insertAdjacentHTML("afterend", '<p id="run-alert" class="run-alert" hidden></p>');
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
      `<div class="detail-title"><div><small class="overline">AIRCRAFT TELEMETRY</small><h3>${icon("drone")} ${esc(selected)}<span class="model">${run.live ? " · Live" : " · Replay"}</span></h3></div><span class="pill" data-detail="status"></span></div>
 <div class="drone-card"><div class="drone-art"><img src="${droneImage}" alt="Delivery quadcopter"><span class="aircraft-halo"></span></div><dl><div><dt>Mission</dt><dd class="accent">${run.online ? esc(selected) : s.meta ? esc(s.meta.order) : "MSN-" + String(i + 1).padStart(3, "0")}</dd></div><div><dt>Destination</dt><dd data-detail="destination">${esc(m?.goal)}</dd></div><div><dt>Payload</dt><dd>${run.online ? '<span data-detail="cargo"></span>' : s.meta ? `1 parcel · ${esc(s.meta.weight)}` : "Not provided"}</dd></div><div><dt>${run.live ? "Nguồn" : run.online ? "Replay còn" : "ETA"}</dt><dd data-detail="remaining"></dd></div></dl></div>
 <div class="telemetry"><div>${icon("battery")}<strong data-detail="battery"></strong><small>Battery</small></div><div>${icon("target")}<strong data-detail="speed"></strong><small>Ground speed</small></div><div>${icon("layers")}<strong data-detail="altitude"></strong><small>Altitude · ENU</small></div></div>
 <div class="progress-title"><span>Delivery progress</span><span data-detail="progress"></span></div><div class="progress-track"><div id="mission-progress"></div></div><div class="steps">${["Pickup", "In transit", "Arriving", "Delivered"].map((l, i) => `<div class="step" data-stage="${i}"><i>${icon("check")}</i>${l}</div>`).join("")}</div>
 <div class="route-strip">${icon("pin")}<span>${esc(m?.start)}<b>→</b>${esc(m?.goal)}</span><button id="locate-uav" aria-label="Locate selected UAV" title="Locate aircraft">${icon("target")}</button></div>
 <div class="signal-line"><span><i class="status-dot"></i>Telemetry mô phỏng</span></div>`;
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
    $(".panel-heading h2").textContent = {
      fleet: "Fleet & Operation",
      missions: "Missions",
      analytics: "Báo cáo phiên",
    }[view];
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
      $("#list").innerHTML = `
        <div class="section-intro"><p>${run.live ? "Tổng hợp dữ liệu backend đã nhận" : "Tổng hợp toàn bộ replay"}</p></div>
        <div class="analytics-grid">
          <div><small>Thời lượng mô phỏng</small><strong data-report="duration"></strong></div>
          <div><small>Khoảng cách nhỏ nhất</small><strong data-report="separation"></strong></div>
          <div><small>Tổng thời gian chờ</small><strong data-report="wait"></strong></div>
          <div><small>Đơn đã giao</small><strong data-report="delivery"></strong></div>
        </div>`;
    } else if (run.online) {
      $("#list").innerHTML = '<p class="mission-list-title">Đơn giao</p><p id="orders-empty" hidden>Chưa có đơn giao tại thời điểm này.</p>' + run.online.snapshot.orders.map(order =>
        `<div class="delivery-card" data-order-card><div class="delivery-heading"><strong>${esc(order.order_id)}</strong><span class="pill" data-order="${esc(order.order_id)}"></span></div><div class="delivery-route">${esc(padName(order.goal))} · ${order.mass_kg} kg</div><div class="delivery-footer"><span data-assigned></span> · Hạn ${order.deadline_s}s</div></div>`,
      ).join("");
    } else {
      $("#list").innerHTML =
        `<div class="section-intro"><span class="overline">MISSION CONTROL</span><h3>Đơn giao</h3><p>Chọn đơn giao để xem UAV phụ trách.</p></div>` +
        run.plans
          .map((p, i) => {
            const s = state(p),
              m = mission(p);
            return `<button class="delivery-card" data-uav="${esc(p.uav_id)}" style="--route:${routeColors[i % 4]}"><div class="delivery-heading"><span class="parcel-icon">${icon("mission")}</span><div><strong>${s.meta ? esc(s.meta.order) : "MSN-" + (i + 1)}</strong><small>${s.meta ? esc(s.meta.cargo) : esc(p.uav_id)}</small></div><span class="pill" data-card-status></span></div><div class="delivery-route"><span class="route-origin">Operations hub</span><span>${icon("pin")}${esc(m?.goal)} ${s.meta ? `<b>${esc(s.meta.zone)}</b>` : ""}</span></div><div class="delivery-footer"><span>${esc(p.uav_id)}${s.meta ? " · " + esc(s.meta.weight) : ""}</span><span data-card-eta></span>${icon("chevron")}</div></button>`;
          })
          .join("");
    }
    $("#source").textContent = run.preview
      ? "● Demo workspace · All operational values are simulated"
      : run.live ? "● Live campus · backend" : run.online ? `● ${run.online.snapshot.policy.name} · Replay campus · kết quả toàn phiên: ${run.online.snapshot.status}` : "● Simulation replay · Imported run";
    tick();
  }
  window.addEventListener("campus-update", () => {
    if (view === "missions") buildView();
    else tick();
  });
  function select(id) {
    const previous = view;
    selected = id;
    view = "fleet";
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
    document.querySelectorAll(".control-nav [data-view], .tabs [data-view]").forEach(button => {
      const nav = button.closest(".control-nav");
      const target = nav && view === "fleet" ? "map" : view;
      const active = button.dataset.view === target;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", String(active));
    });
  }
  $("#list").onclick = event => {
    const row = event.target.closest("[data-uav]");
    if (row) select(row.dataset.uav);
  };
  function openView(target) {
    view = target === "map" ? "fleet" : target;
    syncNav();
    show();
    if (target === "map" && compact.matches) expanded(false);
    buildView();
  }
  document.querySelectorAll("[data-view]").forEach(button => {
    button.disabled = false;
    button.onclick = () => {
      const menu = button.closest("details");
      if (menu) {
        menu.open = false;
        menu.querySelector("summary").focus();
      }
      openView(button.dataset.view);
    };
  });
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
      const orders = document.querySelectorAll("[data-order]");
      let visibleOrders = 0;
      orders.forEach(element => {
        const order = run.online.snapshot.orders.find(item => item.order_id === element.dataset.order);
        const card = element.closest("[data-order-card]");
        card.hidden = order.release_time_s > currentTime;
        if (!card.hidden) visibleOrders++;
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
      if ($("#orders-empty")) $("#orders-empty").hidden = visibleOrders > 0;
      const v=run.online.vehicle_state.filter(v=>v.uav_id===selected && v.time_s<=currentTime).at(-1);
      set('[data-detail="cargo"]',v ? `${v.cargo?.length ?? 0} kiện` : "—");
      const goal=run.online.snapshot.orders.find(o=>o.order_id===v?.cargo?.[0])?.goal ?? run.online.config.fleet.find(v=>v.uav_id===selected)?.home;
      set('[data-detail="destination"]',padName(goal));
    }
    set('[data-stat="total"]', run.plans.length);
    const inFlight = states.filter(s => run.live ? s.airborne : s.moving).length;
    set('[data-stat="active"]', inFlight);
    set('[data-stat="idle"]', states.length - inFlight);
    const alerts = (run.events ?? []).filter(event =>
      event.time_s <= currentTime && ["warning", "error"].includes(event.severity),
    ).length;
    const alert = $("#run-alert");
    alert.hidden = alerts === 0;
    if (alerts) set("#run-alert", `${alerts} cảnh báo hoặc lỗi đến mốc đang xem`);
    if (view === "analytics") {
      const m = run.metrics;
      set('[data-report="duration"]', `${m.duration_s.toFixed(1)} s`);
      set('[data-report="separation"]', m.minimum_separation_m == null ? "—" : `${m.minimum_separation_m.toFixed(2)} m`);
      set('[data-report="wait"]', `${m.total_delay_s.toFixed(1)} s`);
      set('[data-report="delivery"]', m.delivered == null ? "—" : `${m.delivered}/${m.total_orders}`);
    }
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
        remaining: run.live ? "Ca mô phỏng" : s.complete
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
  document.addEventListener("keydown", event => {
    if (!event.defaultPrevented && event.key === "Escape" && compact.matches) expanded(false);
  });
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
  if (["missions", "analytics"].includes(initialView)) openView(initialView);
  else {
    syncNav();
    buildView();
  }
  highlight();
}
