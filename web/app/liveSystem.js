import { icon } from "../controls/icons.js";
import { systemMetricGroups } from "../controls/LiveMetrics.js";
import { alertMarkup, bindOperationsMonitor, logsMarkup, monitorMarkup } from "../controls/OperationsMonitor.js";
import { bindScheduleOverview } from "../controls/ScheduleOverview.js";
import { bindBatteryStationsPanel } from "../controls/BatteryStationsPanel.js";
import { bindIncidents, incidentMarkup } from "../controls/WorkflowPanels.js";
import { liveMetrics } from "../data/liveMetrics.js";
import {
  bindDisconnect, bindLiveConnectionForm, connectionError, followShift, isActiveShift, readShift, shiftLabel,
} from "../data/liveOperations.js";

const $ = id => document.getElementById(id);
const styles = document.createElement("link");
styles.rel = "stylesheet";
styles.href = "styles/operations.css";
const scheduleStyles = document.createElement("link");
scheduleStyles.rel = "stylesheet";
scheduleStyles.href = "styles/schedule.css";
const stationStyles = document.createElement("link");
stationStyles.rel = "stylesheet";
stationStyles.href = "styles/battery-stations.css";
document.head.append(styles, scheduleStyles, stationStyles);
document.documentElement.lang = "vi";
document.title = "System · UTC UAV Control";

document.querySelector(".control-header").innerHTML = `
  <a class="control-brand" href="./">${icon("drone")}<strong>UTC UAV Control</strong></a>
  <nav class="control-nav" aria-label="Điều hướng chính">
    <a href="./">${icon("map")}Live Map</a>
    <a href="./?view=missions">${icon("mission")}Missions</a>
    <a href="system.html" aria-current="page">${icon("system")}System</a>
  </nav>
  <div class="control-actions">
    <details id="session-selector" class="control-menu">
      <summary><span class="session-dot" aria-hidden="true"></span><span id="session-label" role="status">Chưa kết nối</span></summary>
      <div class="control-popover">
        <button id="disconnect" type="button" disabled>Ngắt kết nối</button>
        <a href="system.html?archive=1">Mở replay</a>
      </div>
    </details>
  </div>`;

const page = $("live-system");
page.innerHTML = `
  <div class="system-page-heading">
    <div><h1>System</h1><p>Vận hành Campus UTC · Mô phỏng live</p></div>
    <a class="system-link" href="system.html?archive=1">Mở replay ↗</a>
  </div>
  <section id="connect-panel" aria-labelledby="system-connect-title">
    <h2 id="system-connect-title">Kết nối backend</h2>
    <p id="connect-feedback" role="status"></p>
    <button class="template-button" id="retry-connection" type="button" hidden>Kết nối lại</button>
    <a id="local-link" href="http://127.0.0.1:8000/app/system.html" hidden>Mở trên máy chạy backend</a>
    <details id="advanced-backend" hidden>
      <summary>Kết nối backend khác</summary>
      <form id="connect-operations">
        <label>Backend URL<input name="backend" type="url" required placeholder="https://backend.example.vn"></label>
        <label>API token<input name="token" type="password" required autocomplete="off"></label>
        <button class="order-primary" type="submit">Kết nối backend</button>
      </form>
    </details>
  </section>
  <div id="system-live-content" hidden>
    <section id="shift-bar" class="monitor-card" aria-label="Điều khiển ca">
      <div class="shift-context">
        <span id="shift-status" class="live-label"></span>
        <span id="shift-clock"></span>
        <span id="shift-storage"></span>
      </div>
      <div class="shift-controls">
        <button id="pause-shift" type="button">Tạm dừng</button>
        <button id="resume-shift" type="button">Tiếp tục</button>
        <button id="end-shift" type="button">Kết thúc ca</button>
        <button id="next-shift" type="button">Mở ca mới</button>
        <button id="reset-backend" type="button" class="danger-button">Reset backend</button>
        <button id="shift-export" type="button">↓ Xuất báo cáo JSON</button>
      </div>
      <p id="system-result" class="workspace-feedback" role="status"></p>
      <p id="shift-connection" class="workspace-feedback" role="status"></p>
    </section>
    <p id="system-empty" class="monitor-card" hidden></p>
    <div id="shift-data" hidden>
      <div id="live-kpis" aria-label="Chỉ số trong ca"></div>
      <section id="schedule-overview" class="schedule-overview monitor-card" aria-labelledby="schedule-title"></section>
      <section id="battery-stations" class="battery-stations monitor-card" aria-labelledby="battery-stations-title"></section>
      <div class="system-columns">
        <div>${monitorMarkup}</div>
        <div>
          <section id="incidents" class="monitor-card" aria-labelledby="incident-heading">
            <div class="live-section-heading"><h2 id="incident-heading">Sự cố mô phỏng</h2><span id="incident-count" class="live-label"></span></div>
            ${incidentMarkup}
            <details id="closed-corridors" class="live-inspector" hidden>
              <summary id="closed-corridor-count"></summary><ul id="closed-corridor-list"></ul>
            </details>
          </section>
          ${alertMarkup}
          ${logsMarkup}
        </div>
      </div>
    </div>
  </div>
  <dialog id="stop-confirm" aria-labelledby="stop-confirm-title">
    <form method="dialog">
      <h2 id="stop-confirm-title">Kết thúc ca?</h2>
      <p>Các đơn còn chờ sẽ được hủy. Bạn có thể xuất báo cáo sau khi đóng ca.</p>
      <div class="shift-controls"><button value="cancel">Quay lại</button><button value="stop" class="order-primary">Kết thúc ca</button></div>
    </form>
  </dialog>
  <dialog id="reset-confirm" class="confirm-dialog" aria-labelledby="reset-confirm-title">
    <form method="dialog">
      <h2 id="reset-confirm-title">Reset backend?</h2>
      <p>Hủy ca hiện tại, xóa toàn bộ đơn đang chạy, sự cố và mở ca mới sạch từ t=0 s (pin đội UAV và 11 trạm đổi pin về 100%).</p>
      <div class="shift-controls"><button type="submit" value="cancel">Quay lại</button><button type="submit" value="reset" class="danger-primary">Xác nhận reset</button></div>
    </form>
  </dialog>`;

const results = $("system-result");
const cells = [];
for (const [heading, metrics] of systemMetricGroups) {
  const section = document.createElement("section");
  const title = document.createElement("h2");
  const row = document.createElement("div");
  title.textContent = heading;
  row.className = "system-kpi-row";
  for (const [name, format, help, tone] of metrics) {
    const card = document.createElement("div");
    const label = document.createElement("span");
    const value = document.createElement("strong");
    const context = document.createElement("small");
    card.className = "system-kpi";
    label.textContent = name;
    card.append(label, value, context);
    row.append(card);
    cells.push({card, value, context, format, help, tone});
  }
  section.append(title, row);
  $("live-kpis").append(section);
}

let request, info, data, monitorRun, monitor, incidents, refresh;
const scheduleOverview = bindScheduleOverview($("schedule-overview"), {
  onFocusUav: () => $("fleet-view")?.scrollIntoView({ behavior: "smooth", block: "start" }),
  showRouteAction: false,
});
const stationsPanel = bindBatteryStationsPanel($("battery-stations"));
let connected = false, pending = false;
const writeable = () => connected && !pending && isActiveShift(info);
const shiftPath = () => `/api/operations/${encodeURIComponent(info.run_id)}`;

function renderControls() {
  const active = isActiveShift(info);
  const locked = !connected || pending;
  const paused = info?.control_state === "paused";
  $("pause-shift").disabled = locked || !active || paused;
  $("resume-shift").disabled = locked || !active || !paused || info.paused_by_incident
    || Boolean(data?.snapshot.workflow?.incidents.some(i => i.hold && i.resolved_at == null));
  $("end-shift").disabled = locked || !active;
  $("next-shift").disabled = locked || active || (!info?.operation && info?.control_state === "running");
  $("reset-backend").disabled = locked;
  $("shift-export").disabled = locked || !data;
}

function renderData() {
  const snapshot = data.snapshot;
  const metrics = liveMetrics(data);
  for (const {card, value, context, format, help, tone} of cells) {
    value.textContent = format(metrics);
    context.textContent = help?.(metrics) ?? "";
    card.dataset.tone = tone?.(metrics) ?? "";
  }
  $("incident-count").textContent = `${metrics.incidents} đang mở`;
  $("incident-count").dataset.tone = metrics.incidents ? "warning" : "";
  $("closed-corridors").hidden = !metrics.closed;
  $("closed-corridor-count").textContent = `Hành lang đóng (${metrics.closed})`;
  $("closed-corridor-list").replaceChildren(...snapshot.closed_edges.map(edge => {
    const row = document.createElement("li");
    row.textContent = edge.join(" → ");
    return row;
  }));
  renderDetails();
}

function renderDetails() {
  if (!data || !monitor) return;
  incidents(data.snapshot, writeable());
  monitor.renderFleet(data.snapshot, writeable());
  monitor.renderAlerts(data.snapshot);
  monitor.renderLogs();
  scheduleOverview.render(data.snapshot, data.config, data.events ?? [], connected);
  stationsPanel.render(data.snapshot, data.config);
}

function receive(status, payload, changed = false, error) {
  const wasConnected = connected;
  info = status;
  data = payload;
  connected = !error;
  $("session-label").textContent = connected ? info?.operation ? "Live mô phỏng" : "Backend đã kết nối" : "Mất kết nối";
  $("session-selector").querySelector("summary").dataset.status = connected ? "live" : "offline";
  $("shift-status").textContent = connected ? shiftLabel(info) : "Mất kết nối";
  $("shift-status").dataset.tone = connected
    ? info?.control_state === "running" ? "good" : info?.paused_by_incident ? "warning" : ""
    : "critical";
  $("shift-clock").textContent = data ? `t=${data.snapshot.sim_time} s mô phỏng` : "Chưa có đồng hồ ca";
  $("shift-storage").textContent = info?.storage === "postgresql" ? "PostgreSQL" : info?.storage ? "Lưu máy chủ" : "";
  $("shift-connection").textContent = error ? `${error} ${data ? "Đang hiển thị dữ liệu cuối." : ""}` : "";
  $("shift-data").hidden = !data;
  $("system-empty").hidden = Boolean(data);
  if (!data) $("system-empty").textContent = info?.control_state === "running"
    ? "Một phiên nghiên cứu đang chạy. Tạm dừng trong Simulation Lab trước khi mở ca."
    : "Chưa có ca điều phối. Chọn Mở ca mới để nhận đơn và theo dõi đội bay.";
  renderControls();
  if (!data) return;
  if (monitorRun?.run_id !== data.run_id) {
    monitorRun = {...data};
    monitor = bindOperationsMonitor(monitorRun, command);
    incidents = bindIncidents(data.config, command);
    changed = true;
  } else if (changed) Object.assign(monitorRun, data);
  if (changed) renderData();
  else if (wasConnected !== connected) renderDetails();
}

async function action(task) {
  if (!connected || pending) return;
  pending = true;
  renderControls();
  renderDetails();
  results.textContent = "Đang xử lý…";
  try {
    results.textContent = await task();
  } catch (error) {
    results.textContent = connectionError(error);
  } finally {
    pending = false;
    renderControls();
    renderDetails();
    refresh?.();
  }
}

function command(body) {
  if (!writeable()) return;
  action(async () => {
    await request(shiftPath() + "/workflow", {method: "POST", body});
    return {incident: "Đã tạo sự cố mô phỏng.", resolve: "Đã xử lý sự cố.",
      maintenance: "Đã cập nhật bảo trì."}[body.action];
  });
}

const shiftCommand = name => action(async () => {
  info = await request(shiftPath() + "/control/" + name, {method: "POST"});
  return shiftLabel(info);
});
$("pause-shift").onclick = () => shiftCommand("pause");
$("resume-shift").onclick = () => shiftCommand("resume");
const stopDialog = $("stop-confirm");
$("end-shift").onclick = () => {
  stopDialog.returnValue = "";
  stopDialog.showModal();
};
stopDialog.onclose = () => { if (stopDialog.returnValue === "stop") shiftCommand("stop"); };
$("next-shift").onclick = () => action(async () => {
  info = await request("/api/operations/open", {
    method: "POST", body: {switch_from: info?.operation ? null : info?.run_id ?? null},
  });
  return "Đã mở ca mới.";
});
const resetDialog = $("reset-confirm");
$("reset-backend").onclick = () => {
  resetDialog.returnValue = "";
  resetDialog.showModal();
};
resetDialog.onclose = () => {
  if (resetDialog.returnValue !== "reset") return;
  action(async () => {
    info = await request("/api/operations/reset", {method: "POST", body: {}});
    monitorRun = null;
    return "Đã reset backend và mở ca mới từ t=0 s.";
  });
};
$("shift-export").onclick = () => action(async () => {
  const expected = data.run_id;
  const current = await readShift(request, {run_id: expected});
  const url = URL.createObjectURL(new Blob([JSON.stringify(current, null, 2)], {type: "application/json"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = "campus-" + expected + ".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return "Đã xuất báo cáo JSON.";
});

bindDisconnect();
bindLiveConnectionForm(async (connection, status) => {
  const initial = status.operation ? await readShift(connection, status) : null;
  request = connection;
  $("connect-panel").hidden = true;
  $("system-live-content").hidden = false;
  receive(status, initial, true);
  refresh = followShift(request, receive, {info: status, data: initial});
  if (["#alerts", "#incidents", "#live-logs"].includes(location.hash)) {
    requestAnimationFrame(() => $(location.hash.slice(1)).scrollIntoView({block: "start"}));
  }
});
page.hidden = false;
