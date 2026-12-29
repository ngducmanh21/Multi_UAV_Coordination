import { icon } from "./icons.js";
import { routeColors } from "../layers/uav/UavLayer.js";
import { bindMetricTables } from "./LiveMetrics.js";
import { batteryPercent, liveMetrics, percent, unit, vehicleStatus } from "../data/liveMetrics.js";
import { trackedFleet } from "../data/liveTracking.js";

const $ = id => document.getElementById(id);

export function bindDashboard(C, viewer, run, uavs, camera, layers) {
  const panel = $("panel");
  const compact = matchMedia("(max-width: 900px)");
  const toggle = $("panel-toggle");
  const tabs = [...document.querySelectorAll("[data-fleet-tab]")];
  const filters = [...document.querySelectorAll("[data-fleet-filter]")];
  const stages = [...$("map-flight-progress").children];
  const rows = new Map();
  const entities = new Map(uavs.entities.map(entity => [entity.id, entity]));
  const padCode = new Map(run.scenario.campus.pads.map(p => [p.node, p.code]));
  const riskLegend = $("risk-legend");
  let pair = [], riskStamp;
  const riskLine = viewer.entities.add({
    show:false,
    polyline:{
      positions:new C.CallbackProperty(time =>
        pair.map(id => entities.get(id)?.position.getValue(time)).filter(Boolean), false),
      material:new C.PolylineDashMaterialProperty({color:C.Color.ORANGE, dashLength:14}),
      width:3, arcType:C.ArcType.NONE,
    },
  });
  const showPad = id => padCode.get(id) ?? id ?? "—";
  let fleet = trackedFleet(run.online.snapshot, run.scenario);
  let selected = (fleet.find(item => item.airborne) ?? fleet[0]).vehicle.uav_id;
  let filter = "all", inspectedOrder;

  const renderMetricTables = bindMetricTables($("map-metric-tables"));

  function expanded(value) {
    panel.classList.toggle("expanded", value);
    toggle.setAttribute("aria-expanded", String(value));
    toggle.querySelector(".sheet-label").textContent = value ? "Thu gọn đội bay" : "Đội bay · Chạm để mở";
    document.querySelector("main").classList.toggle("sheet-expanded", compact.matches && value);
  }
  function show() {
    panel.hidden = false;
    $("open-panel").hidden = true;
    if (compact.matches) expanded(true);
  }
  function selectTab(key) {
    $("fleet-content").hidden = key !== "fleet";
    $("map-metric-tables").hidden = key !== "metrics";
    tabs.forEach(tab => tab.setAttribute("aria-pressed", String(tab.dataset.fleetTab === key)));
    $("panel-body").scrollTop = 0;
  }
  function select(id) {
    if (!rows.has(id)) return;
    const changing = id !== selected;
    selected = id;
    inspectedOrder = undefined;
    const item = fleet.find(entry => entry.vehicle.uav_id === id);
    if (filter !== "all" && !item[filter]) setFilter("all");
    selectTab("fleet");
    if (changing && camera.following()) camera.follow(entities.get(selected));
    render();
  }

  function setFilter(next) {
    filter = next;
    filters.forEach(button => button.setAttribute("aria-pressed", String(button.dataset.fleetFilter === filter)));
  }

  for (const [i, v] of run.online.snapshot.vehicles.entries()) {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "fleet-row live-fleet-row";
    row.style.setProperty("--route", routeColors[i % routeColors.length]);
    row.innerHTML = `<span class="drone-symbol">${icon("drone")}</span>
      <span class="aircraft-name"><strong></strong><small></small></span>
      <span class="pill"></span><span class="battery"></span>`;
    const [name, note, status, battery] = row.querySelectorAll("strong, small, .pill, .battery");
    name.textContent = v.uav_id;
    row.onclick = () => select(v.uav_id);
    rows.set(v.uav_id, {row, note, status, battery, color: C.Color.fromCssColorString(routeColors[i % routeColors.length])});
    $("list").append(row);
  }

  function render() {
    const {snapshot} = run.online;
    fleet = trackedFleet(snapshot, run.scenario);
    const metrics = liveMetrics(run.online);
    $("stat-airborne").textContent = metrics.airborne;
    $("stat-parked").textContent = metrics.aircraft - metrics.airborne;
    $("stat-charging").textContent = metrics.swapping + metrics.charging;
    $("stat-alerts").textContent = metrics.alerts;
    $("stat-alerts").closest("a").dataset.tone = metrics.alerts ? "warning" : "";
    let count = 0;
    for (const {vehicle: v, order, id, airborne, alert} of fleet) {
      const {row, note, status, battery, color} = rows.get(v.uav_id);
      const active = v.uav_id === selected;
      const matching = filter === "all" || (filter === "airborne" ? airborne : Boolean(alert));
      if (matching) count += 1;
      row.hidden = !matching;
      row.classList.toggle("selected", active);
      row.setAttribute("aria-pressed", String(active));
      note.textContent = order ? `${id} · ${showPad(order.goal)}` : `Ô ${showPad(v.home)}`;
      status.textContent = vehicleStatus(v, snapshot.workflow);
      status.classList.toggle("idle", !v.target && !v.charging && !v.swapping);
      status.classList.toggle("swapping", Boolean(v.swapping));
      row.dataset.alert = String(Boolean(alert));
      battery.textContent = percent(batteryPercent(v));
      const entity = entities.get(v.uav_id);
      entity.label.show = active || matching && (airborne || Boolean(alert) || Boolean(v.swapping));
      entity.label.text = alert ? `${v.uav_id} !` : v.swapping ? `${v.uav_id} ⚡` : v.uav_id;
      const critical = alert?.kind === "separation" || alert?.severity === "error";
      entity.label.backgroundColor = C.Color.fromCssColorString(
        critical ? "#8e3036" : alert ? "#7c481e" : v.swapping ? "#0f6853" : "#132e49",
      ).withAlpha(active ? 1 : 0.88);
      entity.point.color = alert ? C.Color.fromCssColorString(critical ? "#f77b78" : "#ffc078") : color;
      entity.point.pixelSize = active ? 15 : airborne || alert ? 10 : 7;
      entity.point.outlineColor = active ? C.Color.WHITE : C.Color.fromCssColorString("#132e49");
      entity.show = matching || active;
    }

    const empty = $("fleet-empty");
    empty.hidden = count > 0;
    empty.textContent = filter === "alert" ? "Không có UAV đang cảnh báo." : "Chưa có UAV đang bay.";
    const {vehicle: v, id, order, flow, load, alert} = fleet.find(item => item.vehicle.uav_id === selected);
    const packet = snapshot.monitor?.fleet?.[selected];
    const state = vehicleStatus(v, snapshot.workflow);
    const phase = v.collection ? 0 : v.cargo.length ? 1 : v.target === v.home ? 2 : -1;
    const route = order ? `${showPad(flow?.pickup_node)} → ${showPad(order.goal)}` : `Ô ${showPad(v.home)}`;
    $("map-uav-name").textContent = v.uav_id;
    $("map-uav-state").textContent = state;
    $("map-uav-order").textContent = id ?? "Chưa nhận đơn";
    $("map-uav-route").textContent = route;
    const eta = flow?.plan?.eta_s;
    $("map-uav-eta").textContent = Number.isFinite(eta)
      ? eta < snapshot.sim_time ? "Đã qua ETA" : `Còn ${eta - snapshot.sim_time} s` : "—";
    $("map-uav-load").textContent = `${load.toFixed(2)} / ${unit(v.capacity_kg, "kg", 0)}`;
    $("map-uav-energy").textContent = v.swapping
      ? `Đổi pin tại ${v.swap_station_id ?? "trạm"} (còn ${v.swap_remaining ?? 0} s) · ${percent(batteryPercent(v))}`
      : `${percent(batteryPercent(v))} · ${unit(v.energy_wh, "Wh", 2)}`;
    $("map-uav-altitude").textContent = unit(v.position[2], "m");
    $("map-uav-speed").textContent = unit(packet?.speed_mps, "m/s");
    $("map-flight-progress").hidden = phase < 0;
    stages.forEach((stage, index) => {
      stage.toggleAttribute("data-visited", phase > index);
      if (index === phase) stage.setAttribute("aria-current", "step");
      else stage.removeAttribute("aria-current");
    });
    $("map-focus-title").textContent = `${selected} · ${state}`;
    layers.showMission(inspectedOrder ?? id, Boolean(inspectedOrder));
    renderMetricTables(metrics);
    viewer.scene.requestRender();
  }

  toggle.onclick = () => expanded(!panel.classList.contains("expanded"));
  let pointerStart;
  toggle.onpointerdown = event => {
    pointerStart = event.clientY;
    toggle.setPointerCapture(event.pointerId);
  };
  toggle.onpointerup = event => {
    if (pointerStart != null && Math.abs(event.clientY - pointerStart) > 25) {
      expanded(event.clientY < pointerStart);
      toggle.addEventListener("click", click => click.stopImmediatePropagation(), {once: true, capture: true});
    }
    pointerStart = null;
  };
  toggle.onpointercancel = () => { pointerStart = null; };
  $("close-panel").onclick = () => {
    panel.hidden = true;
    $("open-panel").hidden = false;
    expanded(false);
  };
  $("open-panel").onclick = show;
  $("open-fleet").onclick = show;
  $("locate-uav").onclick = () => { expanded(false); camera.locate(entities.get(selected)); };
  $("follow-uav").onclick = () => {
    expanded(false);
    if (camera.following()) camera.stop();
    else camera.follow(entities.get(selected));
  };
  $("fit-workflow-route").onclick = () => { expanded(false); camera.fit(layers.routePoints()); };
  const fitAllRoutes = $("fit-all-routes");
  if (fitAllRoutes) {
    fitAllRoutes.onclick = () => {
      expanded(false);
      layers.showAllRoutes();
      const points = layers.allRoutePoints();
      if (points.length) camera.fit(points);
    };
  }
  const revealMap = () => {
    if (compact.matches) document.querySelector(".map-stage").scrollIntoView({block:"nearest"});
  };
  function showRoute(id, closedEdge) {
    const plan = run.online.snapshot.workflow?.orders?.[id]?.plan;
    if (!plan || !entities.has(plan.uav_id)) {
      focusEdge(closedEdge);
      return;
    }
    camera.stop();
    select(plan.uav_id);
    inspectedOrder = id;
    render();
    expanded(false);
    const points = layers.routePoints();
    if (points.length) camera.fit(points);
    else camera.focusEdge(closedEdge, run.scenario.nodes);
    revealMap();
  }
  function focusEdge(edge) {
    camera.focusEdge(edge, run.scenario.nodes);
    if (edge) revealMap();
  }
  window.addEventListener("show-workflow-route", event => showRoute(event.detail));
  tabs.forEach(tab => { tab.onclick = () => selectTab(tab.dataset.fleetTab); });
  filters.forEach(button => { button.onclick = () => { setFilter(button.dataset.fleetFilter); render(); }; });
  compact.addEventListener("change", () => {
    panel.hidden = false;
    $("open-panel").hidden = true;
    expanded(false);
  });
  document.addEventListener("keydown", event => {
    if (!event.defaultPrevented && event.key === "Escape" && compact.matches) expanded(false);
  });
  viewer.selectedEntityChanged.addEventListener(entity => {
    if (rows.has(entity?.id)) {
      select(entity.id);
      show();
    }
  });
  window.addEventListener("campus-update", render);

  expanded(false);
  select(selected);
  const requested = new URLSearchParams(location.search).get("uav");
  if (rows.has(requested)) {
    select(requested);
    camera.locate(entities.get(requested));
  }
  return {
    showRoute, focusEdge,
    focusNode(nodeId) {
      camera.focusNode(nodeId, run.scenario.nodes);
      revealMap();
    },
    focusAircraft(ids) {
      const chosen = ids.filter(id => entities.has(id));
      if (!chosen.length) return;
      camera.stop();
      setFilter("all");
      select(chosen[0]);
      if (chosen.length === 1) camera.locate(entities.get(chosen[0]));
      else camera.fit(chosen.map(id => entities.get(id).position.getValue(viewer.clock.currentTime)).filter(Boolean));
      revealMap();
    },
    markRisk(alert) {
      const next = (Array.isArray(alert?.uav_ids) ? alert.uav_ids : []).filter(id => entities.has(id));
      const stamp = JSON.stringify([alert?.kind, next]);
      if (stamp === riskStamp) return;
      riskStamp = stamp;
      pair = next;
      riskLine.show = pair.length > 1;
      const critical = alert?.kind === "separation";
      riskLine.polyline.material.color = C.Color.fromCssColorString(critical ? "#e45364" : "#fdb568");
      riskLegend.dataset.tone = critical ? "critical" : "warning";
      riskLegend.textContent = pair.join(" ↔ ");
      riskLegend.hidden = !riskLine.show;
      viewer.scene.requestRender();
    },
  };
}
