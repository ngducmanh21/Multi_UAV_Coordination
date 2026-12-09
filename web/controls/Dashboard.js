import { icon } from "./icons.js";
import { routeColors } from "../layers/uav/UavLayer.js";
import { bindMetricTables } from "./LiveMetrics.js";
import { batteryPercent, liveMetrics, percent, unit, vehicleOrder, vehicleStatus } from "../data/liveMetrics.js";

const $ = id => document.getElementById(id);

export function bindDashboard(C, viewer, run, uavs) {
  const panel = $("panel");
  const compact = matchMedia("(max-width: 900px)");
  const toggle = $("panel-toggle");
  const tabs = [...document.querySelectorAll("[data-fleet-tab]")];
  const rows = new Map();
  const padCode = new Map(run.scenario.campus.pads.map(p => [p.node, p.code]));
  const showPad = id => padCode.get(id) ?? id ?? "—";
  const first = run.online.snapshot.vehicles[0];
  let selected = first.uav_id;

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
    selected = id;
    selectTab("fleet");
    uavs.entities.forEach((entity, i) => {
      const active = entity.id === id;
      if (entity.billboard) entity.billboard.scale = active ? 1.12 : 0.85;
      entity.label.backgroundColor = C.Color.fromCssColorString(
        active ? "#132e49" : routeColors[i % routeColors.length],
      ).withAlpha(0.94);
    });
    render();
  }
  function locate(id) {
    const entity = uavs.entities.find(uav => uav.id === id);
    if (!entity) return;
    select(id);
    viewer.flyTo(entity, {duration: 0.6, offset: new C.HeadingPitchRange(0, -0.8, 210)});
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
    rows.set(v.uav_id, {row, note, status, battery});
    $("list").append(row);
  }

  function render() {
    const {snapshot} = run.online;
    const metrics = liveMetrics(run.online);
    $("stat-airborne").textContent = metrics.airborne;
    $("stat-parked").textContent = metrics.aircraft - metrics.airborne;
    $("stat-charging").textContent = metrics.charging;
    $("stat-alerts").textContent = metrics.alerts;
    $("stat-alerts").closest("a").dataset.tone = metrics.alerts ? "warning" : "";
    for (const v of snapshot.vehicles) {
      const {row, note, status, battery} = rows.get(v.uav_id);
      const active = v.uav_id === selected;
      const {order} = vehicleOrder(snapshot, v);
      row.classList.toggle("selected", active);
      row.setAttribute("aria-pressed", String(active));
      note.textContent = order ? showPad(order.goal) : showPad(v.home);
      status.textContent = vehicleStatus(v, snapshot.workflow);
      status.classList.toggle("idle", !v.target && !v.charging);
      battery.textContent = percent(batteryPercent(v));
    }

    const v = snapshot.vehicles.find(vehicle => vehicle.uav_id === selected);
    const {id, order, flow, load} = vehicleOrder(snapshot, v);
    const packet = snapshot.monitor?.fleet?.[selected];
    $("map-uav-name").textContent = v.uav_id;
    $("map-uav-state").textContent = vehicleStatus(v, snapshot.workflow);
    $("map-uav-order").textContent = id ?? "Chưa nhận đơn";
    $("map-uav-route").textContent = order
      ? `${showPad(flow?.pickup_node)} → ${showPad(order.goal)}` : `Ô ${showPad(v.home)}`;
    $("map-uav-load").textContent = `${load.toFixed(2)} / ${unit(v.capacity_kg, "kg", 0)}`;
    $("map-uav-energy").textContent = `${percent(batteryPercent(v))} · ${unit(v.energy_wh, "Wh", 2)}`;
    $("map-uav-altitude").textContent = unit(v.position[2], "m");
    $("map-uav-speed").textContent = unit(packet?.speed_mps, "m/s");
    renderMetricTables(metrics);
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
  $("locate-uav").onclick = () => locate(selected);
  tabs.forEach(tab => { tab.onclick = () => selectTab(tab.dataset.fleetTab); });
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
  if (rows.has(requested)) locate(requested);
}
