import {icon} from "./icons.js";

const $ = id => document.getElementById(id);
const routeTypes = new Set(["mission_replanned", "close_edge", "open_edge", "route_review"]);
const safetyTypes = new Set(["conflict_opened", "conflict_cleared", "deadlock"]);
const kindLabels = {
  separation: "Vi phạm khoảng cách",
  shield: "Nguy cơ giảm phân cách",
  near: "Gần ngưỡng khoảng cách",
  reservation: "Chờ lượt hành lang",
  route: "Đang chờ tuyến khả thi",
};
const priority = {separation:0, shield:1, near:2, route:3, reservation:4};
const eventLabels = {
  close_edge:"Đã đóng đoạn hành lang", open_edge:"Đã mở lại đoạn hành lang",
  conflict_cleared:"Đã hết cảnh báo", delivered:"Đã giao hàng",
  service_restored:"Đã khôi phục ca ở trạng thái tạm dừng",
  incident_opened:"Đã mở sự cố mô phỏng", incident_resolved:"Đã xử lý sự cố",
  battery_swap_started:"Bắt đầu đổi pin tại trạm", battery_swapped:"Đã đổi pin tại trạm",
};

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (className) element.className = className;
  return element;
}
const meters = n => Number.isFinite(n) ? `${new Intl.NumberFormat("vi", {maximumFractionDigits:2}).format(n)} m` : "";
const simTime = t => `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`;
const edgeLabel = edge => Array.isArray(edge) && edge.length === 2
  ? edge.map(String).join(" ↔ ") : "";
const eventGroup = event => safetyTypes.has(event.event_type) ? "safety"
  : routeTypes.has(event.event_type) ? "route" : "ops";
const edgeOf = item => edgeLabel(item) ? item : null;

export function bindHomeMonitor(run, dashboard) {
  const filters = [...document.querySelectorAll("[data-event-filter]")];
  const note = $("home-log-note");
  const alertsSection = $("home-alerts");
  const alertList = $("home-alert-list");
  const alertsToggle = $("toggle-home-alerts");
  let filter = "all", seenCursor, alertsStamp, lastConnected, alertsCollapsed = false;

  if (alertsToggle && alertsSection && alertList) {
    alertsToggle.onclick = () => {
      alertsCollapsed = !alertsCollapsed;
      alertsSection.classList.toggle("is-collapsed", alertsCollapsed);
      alertList.hidden = alertsCollapsed;
      alertsToggle.setAttribute("aria-expanded", String(!alertsCollapsed));
      alertsToggle.textContent = alertsCollapsed ? "Mở" : "Thu gọn";
    };
  }

  function card({title, subject, detail, tone, action, runAction}) {
    const article = node("article", null, `home-alert ${tone}`);
    const heading = node("h3");
    heading.innerHTML = icon(tone === "route" ? "reset" : "bell");
    heading.append(document.createTextNode(title));
    article.append(heading);
    const bodyText = [subject, detail].filter(Boolean).join(" · ");
    if (bodyText) article.append(node("p", bodyText));
    if (action) {
      const button = node("button", null, "home-event-action");
      button.type = "button";
      const short = action === "Định vị trên bản đồ" ? "Định vị" : action;
      button.setAttribute("aria-label", action);
      button.append(node("span", action, "event-action-full"), node("span", short, "event-action-short"));
      button.onclick = runAction;
      article.append(button);
    }
    return article;
  }

  function renderAlerts(connected) {
    const {snapshot, events} = run.online;
    const alerts = [...(snapshot.monitor?.alerts ?? [])].sort((a,b) =>
      (priority[a.kind] ?? 99) - (priority[b.kind] ?? 99));
    const blocked = (snapshot.workflow?.incidents ?? [])
      .filter(incident => incident.kind === "obstacle" && incident.hold && incident.resolved_at == null);
    const totalIssues = alerts.length + blocked.length;
    const recent = !totalIssues ? (events ?? []).filter(event => snapshot.sim_time - event.time_s <= 30) : [];
    const latestReplan = recent.findLast(event => event.event_type === "mission_replanned");
    const triggeringEdge = latestReplan && recent.slice(0, recent.lastIndexOf(latestReplan))
      .findLast(event => ["close_edge","open_edge"].includes(event.event_type) &&
        event.time_s === latestReplan.time_s);
    const mark = alerts.find(alert => ["separation","shield","near"].includes(alert.kind));
    dashboard.markRisk(mark);
    const status = $("home-alert-status");
    const label = !connected ? "Dữ liệu cuối" : totalIssues ? `${totalIssues} đang mở` : "Ổn định";
    if (status.textContent !== label) status.textContent = label;
    status.dataset.tone = !connected || totalIssues ? "warning" : "good";

    const incident = blocked[0];
    const visible = incident ? alerts.slice(0, 1) : alerts.slice(0, 2);
    const signature = JSON.stringify([visible.map(a => [
      a.kind, a.message, a.uav_ids, a.predicted_m, a.measured_m, a.limit_m, a.wait_until_s,
    ]), blocked.map(item => item.edge), latestReplan?.event_id, triggeringEdge?.event_id]);
    if (signature === alertsStamp) return;
    alertsStamp = signature;
    const result = visible.map(alert => {
      const ids = Array.isArray(alert.uav_ids) ? alert.uav_ids : [];
      const distance = Number.isFinite(alert.measured_m) ? `Đo ${meters(alert.measured_m)}`
        : Number.isFinite(alert.predicted_m) ? `Dự kiến ${meters(alert.predicted_m)}` : "";
      const threshold = distance && Number.isFinite(alert.limit_m) ? `Ngưỡng ${meters(alert.limit_m)}` : "";
      return card({
        title:kindLabels[alert.kind] ?? "Cảnh báo điều phối",
        subject: ids.join(" ↔ "),
        detail: [distance, threshold].filter(Boolean).join(" · ") || alert.message,
        tone: alert.kind === "separation" ? "critical" : "warning",
        action: ids.length ? "Định vị" : "",
        runAction: () => dashboard.focusAircraft(ids),
      });
    });
    if (incident) {
      result.unshift(card({
        title:"Giữ ca do đóng hành lang",
        detail: edgeLabel(incident.edge) ? `Đoạn ${edgeLabel(incident.edge)}` : "",
        tone:"warning",
        action: edgeLabel(incident.edge) ? "Xem đoạn đóng" : "",
        runAction: () => dashboard.focusEdge(incident.edge),
      }));
    }
    if (!result.length && latestReplan) {
      const edge = edgeOf(triggeringEdge?.payload?.edge);
      result.push(card({
        title:"Đã tự đổi tuyến",
        subject: [latestReplan.uav_id, latestReplan.order_id].filter(Boolean).join(" · "),
        detail: edge ? `${eventLabels[triggeringEdge.event_type]} ${edgeLabel(edge)}` : latestReplan.message,
        tone:"route",
        action: latestReplan.order_id ? "Xem tuyến" : "",
        runAction: () => dashboard.showRoute(latestReplan.order_id, edge),
      }));
    }
    alertList.replaceChildren(...(result.length ? result
      : [node("p", "Không có cảnh báo đang mở.", "home-empty")]));
  }

  function renderLogs() {
    const events = run.online.events;
    const shown = (events ?? []).filter(event => filter === "all" || eventGroup(event) === filter).slice(-3).reverse();
    note.textContent = !lastConnected ? "Mất kết nối · Đang hiển thị dữ liệu cuối."
      : !events ? "Backend chưa gửi nhật ký tới Live Map."
      : shown.length ? "" : "Chưa có sự kiện trong nhóm này.";
    note.hidden = !note.textContent;
    $("home-log-list").replaceChildren(...shown.map(event => {
      const li = node("li", null, "home-log-row");
      const group = eventGroup(event);
      const label = {safety:"An toàn", route:"Đổi tuyến", ops:"Vận hành"}[group];
      const subject = [event.uav_id, event.order_id].filter(Boolean).join(" · ");
      const edge = edgeLabel(event.payload?.edge);
      li.append(node("time", simTime(event.time_s)), node("span", label, `event-${group}`),
        node("strong", subject), node("span", [
          eventLabels[event.event_type] ?? event.message, edge,
        ].filter(Boolean).join(" · ")));
      return li;
    }));
  }
  filters.forEach(button => {
    button.onclick = () => {
      filter = button.dataset.eventFilter;
      filters.forEach(item => item.setAttribute("aria-pressed", String(item === button)));
      renderLogs();
    };
  });
  $("home-log").hidden = false;
  return connected => {
    renderAlerts(connected);
    if (lastConnected !== connected || seenCursor !== run.online.eventCursor) {
      lastConnected = connected;
      seenCursor = run.online.eventCursor;
      renderLogs();
    }
  };
}
