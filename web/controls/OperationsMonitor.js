import { batteryPercent, percent, vehicleOrder, vehicleStatus } from "../data/liveMetrics.js";
import { maintenanceButton } from "./WorkflowPanels.js";
import { renderTelemetryChart } from "./LiveTelemetryChart.js";

const $ = id => document.getElementById(id);
const pageSize = 30;

export const monitorMarkup = `
  <section id="fleet-view" class="monitor-card" aria-labelledby="fleet-monitor-title">
    <div class="live-section-heading"><div><h2 id="fleet-monitor-title">Đội UAV & trạm đổi pin</h2>
      <p>Chọn UAV để xem telemetry và nhiệm vụ.</p></div><span class="live-label">P-HUB</span></div>
    <div id="monitor-vehicles" class="monitor-vehicles"></div>
    <section class="live-telemetry" aria-labelledby="monitor-vehicle-name">
      <div class="monitor-head"><div><h3 id="monitor-vehicle-name">UAV</h3><p id="monitor-vehicle-state"></p></div>
        <a id="monitor-locate" class="system-link" href="./">Định vị trên Live Map ↗</a>
      </div>
      <div class="chart-header">
        <label>Tín hiệu<select id="monitor-signal">
          <option value="battery">Pin (%)</option><option value="energy">Pin (Wh)</option>
          <option value="altitude">Độ cao (m)</option><option value="speed">Tốc độ ngang (m/s)</option>
        </select></label>
        <small>300 giây mô phỏng gần nhất</small>
      </div>
      <div id="monitor-chart"></div>
      <p id="monitor-chart-note" class="monitor-muted"></p>
      <details class="live-inspector"><summary>Chi tiết tín hiệu, tuyến và hoạt động</summary>
        <dl id="monitor-telemetry" class="monitor-telemetry"></dl>
        <h4>Nhiệm vụ và tuyến</h4><dl id="monitor-route" class="monitor-telemetry"></dl>
        <h4>Hoạt động gần nhất</h4><ol id="monitor-activity" class="monitor-events"></ol>
      </details>
    </section>
  </section>`;

export const alertMarkup = `
  <section id="alerts" class="monitor-card" aria-labelledby="alerts-heading">
    <div class="live-section-heading"><h2 id="alerts-heading">Cảnh báo xung đột</h2><span id="alert-count" class="live-label"></span></div>
    <div id="monitor-alerts"></div>
    <details id="monitor-queued-details" class="live-inspector"><summary id="monitor-queue-count">Đơn chờ điều phối</summary>
      <div id="monitor-queue"></div></details>
  </section>`;

export const logsMarkup = `
  <section id="live-logs" class="monitor-card" aria-label="Nhật ký điều phối">
    <div class="monitor-head"><h3>Nhật ký ca</h3><small id="monitor-log-count" class="monitor-muted"></small></div>
    <div class="monitor-filters">
      <label>UAV<select id="monitor-log-uav"><option value="">Tất cả UAV</option></select></label>
      <label>Nhóm<select id="monitor-log-category">
        <option value="">Tất cả nhóm</option><option value="dispatch">Đơn và điều phối</option>
        <option value="safety">Cảnh báo và sự cố</option><option value="fleet">Đội bay và pin</option>
        <option value="system">Hệ thống</option>
      </select></label>
      <label>Mức<select id="monitor-log-level">
        <option value="">Tất cả mức</option><option value="error">Lỗi</option>
        <option value="warning">Cảnh báo</option><option value="info">Thông tin</option>
      </select></label>
      <label>Tìm theo mã đơn hoặc nội dung<input id="monitor-log-search" type="search" placeholder="VD: UTC-001"></label>
    </div>
    <ol id="monitor-log" class="monitor-events"></ol>
    <div class="monitor-pagination"><button type="button" id="monitor-log-back">Trang trước</button>
      <span id="monitor-log-page"></span><button type="button" id="monitor-log-next">Trang sau</button></div>
  </section>`;

function el(tag, value, className) {
  const node = document.createElement(tag);
  if (value != null) node.textContent = value;
  if (className) node.className = className;
  return node;
}

const fixed = (v, digits = 1) => Number.isFinite(v) ? v.toFixed(digits) : "—";
const sim = value => Number.isFinite(value) ? `t=${value} s` : "—";
const idsOf = event => new Set([event.uav_id, ...(event.payload?.uav_ids ?? [])].filter(Boolean));
const levels = {error:"Lỗi", warning:"Cảnh báo", info:"Thông tin"};
const groups = {safety:"An toàn", dispatch:"Điều phối", fleet:"Đội bay", system:"Hệ thống"};
const reusedEvents = new WeakMap();
const category = ({event_type: kind}) => {
  if (/^(conflict_|incident_|route_review|external_event|deadlock|flight_failure)/.test(kind)) return "safety";
  if (/^(order|mission|receipt|delivered|speed_adjusted|reservation_feedback|dpdptw_)/.test(kind)) return "dispatch";
  if (/^(charge|fleet|energy_feedback|battery_swap)/.test(kind)) return "fleet";
  return "system";
};

function setPairs(target, entries) {
  target.replaceChildren(...entries.map(([key, value]) => {
    const group = el("div");
    group.append(el("dt", key), el("dd", value));
    return group;
  }));
}

function eventList(target, events, empty) {
  const signature = events.map(e => e.event_id).join(",");
  if (reusedEvents.get(target) === signature) return;
  reusedEvents.set(target, signature);
  target.replaceChildren(...(events.length ? events.map(event => {
    const item = el("li");
    const detail = el("details");
    const heading = el("summary");
    const severity = event.severity ?? "info";
    const relates = [...idsOf(event), event.order_id].filter(Boolean).join(" · ");
    heading.append(el("time", sim(event.time_s)), el("span", levels[severity], `monitor-tag ${severity}`),
                   el("strong", event.message), el("small", relates));
    const metadata = el("dl", null, "monitor-event-meta");
    setPairs(metadata, [["Nhóm", groups[category(event)]], ["Mã sự kiện", event.event_id],
      ["Loại", event.event_type], ["UAV / đơn", relates || "Toàn ca"]]);
    detail.append(heading, metadata);
    if (event.payload && Object.keys(event.payload).length) detail.append(el("pre", JSON.stringify(event.payload, null, 2)));
    item.append(detail);
    return item;
  }) : [el("li", empty, "monitor-muted")]));
}

export function bindOperationsMonitor(run, command) {
  const names = new Map(run.config.campus.pads.map(p => [p.node, p.code]));
  const location = node => node == null ? "—" : names.get(node) ?? `Nút ${node}`;
  const crew = run.config.fleet.map(v => v.uav_id);
  let selected = crew[0], page = 0, lastSnapshot, lastWritable;
  const filter = $("monitor-log-uav");
  filter.replaceChildren(new Option("Tất cả UAV", ""), ...crew.map(uid => new Option(uid, uid)));
  reusedEvents.delete($("monitor-log"));
  reusedEvents.delete($("monitor-activity"));
  const crewButtons = new Map();
  $("monitor-vehicles").replaceChildren();
  for (const uid of crew) {
    const card = el("article", null, "monitor-vehicle-card");
    const button = el("button", null, "monitor-vehicle");
    button.type = "button";
    const title = el("strong", uid);
    const status = el("small");
    const bay = el("small", null, "monitor-bay");
    const battery = el("span", null, "monitor-battery");
    const meter = el("progress");
    meter.max = 100;
    meter.setAttribute("aria-label", `Pin ${uid}`);
    const cargo = el("p", null, "monitor-payload");
    const maintenance = el("div");
    button.append(title, bay, status, battery, meter, cargo);
    card.append(button, maintenance);
    button.onclick = () => { selected = uid; renderFleet(lastSnapshot, lastWritable); };
    crewButtons.set(uid, {button, status, bay, battery, meter, cargo, maintenance});
    $("monitor-vehicles").append(card);
  }
  $("monitor-signal").onchange = () => renderFleet(lastSnapshot, lastWritable);

  function renderFleet(snapshot, writable) {
    lastSnapshot = snapshot;
    lastWritable = writable;
    const monitor = snapshot.monitor;
    const vehicle = snapshot.vehicles.find(v => v.uav_id === selected);
    for (const v of snapshot.vehicles) {
      const row = crewButtons.get(v.uav_id);
      row.button.setAttribute("aria-pressed", String(v.uav_id === selected));
      const {id, load} = vehicleOrder(snapshot, v);
      const charge = batteryPercent(v);
      row.bay.textContent = location(v.home);
      row.status.textContent = vehicleStatus(v, snapshot.workflow);
      row.battery.textContent = `${percent(charge)} · ${fixed(v.energy_wh,2)} Wh`;
      row.meter.value = charge ?? 0;
      row.meter.dataset.low = String(charge < 20);
      row.cargo.textContent = `${fixed(v.position[2])} m · ${fixed(load,2)} kg · ${id ?? "Trống"}`;
      const maintenance = maintenanceButton(v, snapshot.workflow, writable, command);
      const previous = row.maintenance.firstChild;
      if (!previous || previous.textContent !== maintenance.textContent) row.maintenance.replaceChildren(maintenance);
      else {
        previous.disabled = maintenance.disabled;
        previous.onclick = maintenance.onclick;
      }
    }
    const sample = monitor?.fleet[vehicle.uav_id] ?? {};
    const {id, order, flow, load} = vehicleOrder(snapshot, vehicle);
    const heading = sample.heading_deg == null ? "—" : `${fixed(sample.heading_deg,0)}°`;
    $("monitor-vehicle-name").textContent = selected;
    $("monitor-vehicle-state").textContent = `${vehicleStatus(vehicle, snapshot.workflow)} · Mẫu ${sim(sample.sample_s ?? snapshot.sim_time)}`;
    $("monitor-locate").href = `./?${new URLSearchParams({uav: selected})}`;
    const metric = (value, unit, digits = 1) => Number.isFinite(value) ? `${fixed(value,digits)} ${unit}` : "—";
    setPairs($("monitor-telemetry"), [
      ["Pin", `${fixed(vehicle.energy_wh,2)} / ${fixed(vehicle.battery_wh,0)} Wh`],
      ["Dự trữ", metric(vehicle.reserve_wh, "Wh", 2)],
      ["Đổi / sạc còn", vehicle.swapping
        ? `${vehicle.swap_remaining ?? 0} s (${vehicle.swap_station_id ?? "trạm"})`
        : metric(sample.charge_remaining_s, "s", 0)],
      ["Tốc độ ngang", metric(sample.speed_mps, "m/s")],
      ["Leo / hạ độ cao", metric(sample.climb_mps, "m/s")],
      ["Hướng", heading],
      ["Độ cao ENU", metric(vehicle.position[2], "m")],
      ["Tọa độ X / Y", `${fixed(vehicle.position[0])} / ${fixed(vehicle.position[1])} m`],
      ["Tải", `${fixed(load,2)} / ${fixed(vehicle.capacity_kg,0)} kg`],
    ]);
    const decision = snapshot.policy_decisions.find(entry => entry.uav_id === selected);
    const decisionReason = {action_mask:"Không đáp ứng điều kiện bay", joint_reservation:"Nhường vì khoảng cách dự kiến"};
    const stopsText = vehicle.route_stops?.length
      ? vehicle.route_stops.map(s => `${s.kind === "pickup" ? "Lấy" : "Giao"} ${location(s.node)} (${s.order_id})`).join(" → ")
      : "—";
    setPairs($("monitor-route"), [
      ["Mã đơn", id ?? "—"],
      ["Lấy → giao", order ? `${location(flow?.pickup_node)} → ${location(order.goal)}` : "—"],
      ["Chuỗi PDPTW", stopsText],
      ["Vị trí trên graph", vehicle.edge ? `${location(vehicle.node)} → ${location(vehicle.edge.to)}` : location(vehicle.node)],
      ["Đích hiện tại", location(vehicle.target)],
      ["Hạn giao", sim(order?.deadline_s)],
      ["ETA giao", sim(flow?.plan?.eta_s)],
      ["ETA về ô", sim(sample.plan_finish_s)],
      ["Chờ liên tục", `${sample.wait_s ?? 0} s`],
      ["Lượt bay tiếp", sim(sample.next_move_s)],
      ["UAV gần nhất", sample.nearest_uav ? `${sample.nearest_uav} · ${fixed(sample.nearest_m,2)} m` : "—"],
      ["Lệnh vừa chạy", decision ? decision.executed_action === 0 ? "Chờ / giữ cạnh" : `Bay theo cạnh #${decision.executed_action}` : "—"],
      ["Can thiệp", decisionReason[decision?.intervention_reason] ?? "—"],
    ]);
    $("monitor-chart-note").textContent = renderTelemetryChart($("monitor-chart"), run, vehicle, $("monitor-signal").value);
    eventList($("monitor-activity"), run.events.filter(e => idsOf(e).has(selected)).slice(-6).reverse(),
              "UAV chưa có sự kiện trong ca.");
  }

  function renderAlerts(snapshot) {
    const alerts = snapshot.monitor?.alerts ?? [];
    const queue = Object.entries(snapshot.workflow?.orders ?? {}).filter(([, flow]) => ["queued","approval"].includes(flow.phase));
    $("alert-count").textContent = `${alerts.length} đang mở`;
    $("alert-count").dataset.tone = alerts.some(a => a.severity === "error") ? "critical" : alerts.length ? "warning" : "";
    $("monitor-queue-count").textContent = `Đơn chờ điều phối (${queue.length})`;
    const cards = alerts.map(alert => {
      const item = el("article", null, `monitor-alert ${alert.severity}`);
      item.append(el("strong", alert.message),
        el("p", `${alert.uav_ids.join(" · ")} · ${sim(alert.first_s)} đến ${sim(alert.last_s)}`));
      const detail = [
        alert.node ? location(alert.node) : null,
        alert.wait_until_s != null ? `Đợi tới ${sim(alert.wait_until_s)}` : null,
        alert.predicted_m != null ? `Dự kiến ${fixed(alert.predicted_m,2)} m` : null,
        alert.measured_m != null ? `Đo được ${fixed(alert.measured_m,2)} m` : null,
        alert.limit_m != null ? `Ngưỡng ${alert.limit_m} m` : null,
      ].filter(Boolean).join(" · ");
      if (detail) item.append(el("p", detail));
      return item;
    });
    $("monitor-alerts").replaceChildren(...(cards.length ? cards : [el("p", "Chưa có cảnh báo xung đột đang mở.", "monitor-muted")]));
    $("monitor-queue").replaceChildren(...(queue.length ? queue.map(([id, flow]) => {
      const group = el("article", null, "monitor-queue-item");
      group.append(el("strong", id), el("p", flow.reason ?? "Đợi ca tiếp tục để tự điều phối."));
      return group;
    }) : [el("p", "Hiện không có đơn chờ.", "monitor-muted")]));

  }

  function renderLogs() {
    const uid = $("monitor-log-uav").value;
    const group = $("monitor-log-category").value;
    const severity = $("monitor-log-level").value;
    const term = $("monitor-log-search").value.trim().toLocaleLowerCase("vi");
    const matches = run.events.filter(event =>
      (!uid || idsOf(event).has(uid)) && (!group || category(event) === group) &&
      (!severity || (event.severity ?? "info") === severity) &&
      (!term || [event.message, event.event_type, event.order_id, event.event_id,
                 ...idsOf(event)].join(" ").toLocaleLowerCase("vi").includes(term)),
    ).reverse();
    const pages = Math.max(1, Math.ceil(matches.length / pageSize));
    page = Math.min(page, pages - 1);
    $("monitor-log-count").textContent = `${matches.length} / ${run.events.length} sự kiện`;
    $("monitor-log-page").textContent = `Trang ${page + 1} / ${pages}`;
    $("monitor-log-back").disabled = page === 0;
    $("monitor-log-next").disabled = page + 1 === pages;
    eventList($("monitor-log"), matches.slice(page * pageSize, (page + 1) * pageSize),
              "Chưa có sự kiện khớp bộ lọc.");
  }

  for (const id of ["monitor-log-uav", "monitor-log-category", "monitor-log-level", "monitor-log-search"]) {
    $(id).oninput = () => { page = 0; renderLogs(); };
  }
  $("monitor-log-back").onclick = () => { page--; renderLogs(); };
  $("monitor-log-next").onclick = () => { page++; renderLogs(); };
  return {renderFleet, renderAlerts, renderLogs};
}
