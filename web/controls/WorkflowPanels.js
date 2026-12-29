export const orderFields = `
  <fieldset id="workflow-order-fields" hidden disabled>
    <label>Điểm lấy hàng<select name="pickup_code"></select></label>
    <div class="order-fields">
      <label>Mã kiện<input name="sku" maxlength="32" value="HANG-LE" required></label>
      <label>Số lượng<input name="quantity" type="number" min="1" max="50" value="1" required></label>
    </div>
    <div class="parcel-dimensions">
      <label>Dài (cm)<input name="length_cm" type="number" min="1" max="40" value="20" required></label>
      <label>Rộng (cm)<input name="width_cm" type="number" min="1" max="40" value="15" required></label>
      <label>Cao (cm)<input name="height_cm" type="number" min="1" max="40" value="10" required></label>
    </div>
    <label>Ưu tiên<select name="priority">
      <option value="normal">Bình thường</option>
      <option value="important">Quan trọng</option>
      <option value="urgent">Khẩn cấp</option>
    </select></label>
  </fieldset>`;

export const incidentMarkup = `
    <form id="incident-form">
      <label>Tình huống<select name="kind">
        <option value="weather">Thời tiết bất lợi</option>
        <option value="offline">Mất kết nối UAV</option>
        <option value="battery">Pin thấp tại bãi</option>
        <option value="obstacle">Đóng đoạn hành lang</option>
      </select></label>
      <label id="incident-uav-label" hidden>UAV<select name="uav_id"></select></label>
      <label id="incident-edge-label" hidden>Đoạn tuyến<select name="edge"></select></label>
      <button type="submit" data-write class="order-primary">Tạo sự cố</button>
    </form>
    <div id="incident-list"></div>`;

const $ = id => document.getElementById(id);
const phases = {
  accepted: "Tiếp nhận", checked: "Kiểm tra kiện",
  queued: "Chờ điều phối", approval: "Chờ điều phối", approved: "Đã duyệt",
  to_pickup: "Đi lấy kiện", pickup: "Đang lấy kiện",
  in_flight: "Đang giao", receipt: "Chờ ghi biên nhận",
  confirmed: "Đã xác nhận", failed: "Giao thất bại", canceled: "Đã hủy", expired: "Quá hạn",
};
const priorities = {normal: "Bình thường", important: "Quan trọng", urgent: "Khẩn cấp"};
const incidentNames = {weather: "Thời tiết bất lợi", offline: "Mất kết nối UAV",
                       battery: "Pin thấp", obstacle: "Đóng hành lang"};
const conditionNames = {intact: "Nguyên kiện", damaged: "Hư hỏng", not_received: "Không nhận được"};

export function describeIntake(order) {
  const pickup = order.pickup_code || "P-HUB";
  return `${order.order_id} · ${pickup} → ${order.pad_code} · ${order.sku ?? "HANG-LE"} × ${order.quantity ?? 1} · ${order.mass_kg} kg · ${priorities[order.priority ?? "normal"]}`;
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function actionButton(title, action, enabled) {
  const node = element("button", title);
  node.type = "button";
  node.disabled = !enabled;
  node.onclick = action;
  return node;
}

export function bindOrderPanel({run, info, command, showRoute}) {
  if (!info.workflow) return null;
  const labels = new Map(run.scenario.campus.pads.map(p => [p.node, `${p.code} · ${p.name}`]));
  const fields = $("workflow-order-fields");
  fields.hidden = false;
  fields.disabled = false;
  const pickup = $("manual-order").elements.pickup_code;
  for (const pad of info.pickups) pickup.add(new Option(labels.get(pad.node), pad.code));
  pickup.value = "P-HUB";
  const opened = new Set();
  let orderCache;

  function renderOrders(snapshot, writable) {
    const { workflow } = snapshot;
    const cache = JSON.stringify([snapshot.orders, workflow.orders, writable]);
    if (cache === orderCache) return;
    orderCache = cache;
    const cards = snapshot.orders.map(order => {
      const flow = workflow.orders[order.order_id];
      const id = order.order_id;
      const card = element("details", null, "workflow-order");
      card.open = opened.has(id);
      card.ontoggle = () => {
        if (card.open) opened.add(id);
        else opened.delete(id);
      };
      const heading = element("summary", null, "workflow-order-summary");
      const title = element("strong", id);
      const priority = element("span", priorities[flow.priority], `priority-tag ${flow.priority}`);
      const state = element("span", phases[flow.phase], `phase-tag ${flow.phase}`);
      heading.append(title, priority, state);
      const detail = element("div", null, "workflow-order-body");
      detail.append(element("p", `${flow.sku} × ${flow.quantity} · ${order.mass_kg} kg · ${flow.dimensions_cm.join(" × ")} cm`));
      detail.append(element("p", `${labels.get(flow.pickup_node) ?? "P-HUB"} → ${labels.get(order.goal)} · Hạn t=${order.deadline_s}s`));
      if (flow.reason) detail.append(element("p", flow.reason, "workflow-note"));
      const toolbar = element("div", null, "workflow-actions");
      if (flow.plan) {
        const p = flow.plan;
        detail.append(element("p", `${p.uav_id} · ${labels.get(p.pickup_node)} · ${p.distance_m} m · ${p.estimated_wh} Wh`));
        if (p.alternate) detail.append(element("p",
          `Dự phòng có ${p.alternate.edges.length} đoạn · ETA t=${p.alternate.eta_s}s`));
        detail.append(element("p", p.eta_s == null ? `Về bãi t=${p.return_s}s`
          : `ETA t=${p.eta_s}s · Về bãi t=${p.return_s}s`));
        const route = element("button", "Xem tuyến 3D");
        route.type = "button";
        route.onclick = () => showRoute(id);
        toolbar.append(route);
      }
      if (["queued", "approval"].includes(flow.phase)) {
        const select = element("select");
        select.setAttribute("aria-label", `Đổi ưu tiên đơn ${id}`);
        for (const [value, text] of Object.entries(priorities)) select.add(new Option(text, value));
        select.value = flow.priority;
        select.disabled = !writable;
        const change = element("button", "Lưu ưu tiên");
        change.disabled = !writable;
        change.onclick = () => command({action:"priority", order_id:id, priority:select.value}, "order-result");
        toolbar.append(select, change, actionButton("Hủy đơn", () => command({action:"cancel", order_id:id}, "order-result"), writable));
      }
      if (flow.receipt) detail.append(element("p", `Biên nhận${flow.receipt.source === "simulation" ? " tự động" : ""} t=${flow.receipt.time_s}s · ${conditionNames[flow.receipt.condition]}`));
      detail.append(toolbar);
      const steps = element("ol", null, "workflow-steps");
      for (const stage of flow.history) {
        steps.append(element("li", `t=${stage.time_s}s · ${phases[stage.phase] ?? stage.phase}${stage.reason ? " · " + stage.reason : ""}`));
      }
      detail.append(steps);
      card.append(heading, detail);
      return card;
    });
    $("order-list").replaceChildren(...cards);
  }

  return {renderOrders};
}

export function bindIncidents(config, command) {
  const incidentForm = $("incident-form");
  let incidentCache;
  incidentForm.elements.uav_id.replaceChildren(...config.fleet.map(v => new Option(v.uav_id, v.uav_id)));
  updateIncidentFields();

  function updateIncidentFields() {
    const kind = incidentForm.elements.kind.value;
    $("incident-uav-label").hidden = !["offline", "battery"].includes(kind);
    $("incident-edge-label").hidden = kind !== "obstacle";
  }
  incidentForm.elements.kind.onchange = updateIncidentFields;
  incidentForm.onsubmit = event => {
    event.preventDefault();
    const kind = incidentForm.elements.kind.value;
    const data = {action: "incident", kind};
    if (["offline", "battery"].includes(kind)) data.uav_id = incidentForm.elements.uav_id.value;
    if (kind === "obstacle") {
      if (!incidentForm.elements.edge.value) {
        $("system-result").textContent = "Cần có tuyến đang điều phối để chọn đoạn hành lang.";
        return;
      }
      data.edge = JSON.parse(incidentForm.elements.edge.value);
    }
    command(data);
  };

  return (snapshot, writable) => {
    const workflow = snapshot.workflow;
    const incidents = (workflow?.incidents ?? []).filter(i => i.resolved_at == null).reverse();
    incidentForm.hidden = !workflow;
    incidentForm.querySelector("button[type=submit]").disabled = !writable;
    const cache = JSON.stringify([incidents, snapshot.closed_edges, Object.values(workflow?.orders ?? {}).map(o => [
      o.phase, o.plan?.id, o.plan?.edges,
    ]), writable]);
    if (cache === incidentCache) return;
    incidentCache = cache;
    const select = incidentForm.elements.edge;
    const chosen = select.value;
    select.replaceChildren(new Option("Chọn đoạn trên tuyến", ""));
    const added = new Set(snapshot.closed_edges.map(edge => JSON.stringify([...edge].sort())));
    for (const [id, order] of Object.entries(workflow?.orders ?? {})) {
      if (!["approval", "to_pickup", "pickup", "in_flight"].includes(order.phase)) continue;
      for (const [a, b] of order.plan?.edges ?? []) {
        const key = JSON.stringify([a,b].sort());
        if (added.has(key)) continue;
        added.add(key);
        select.add(new Option(`${id} · Nút ${a} → ${b}`, key));
      }
    }
    if ([...select.options].some(o => o.value === chosen)) select.value = chosen;
    $("incident-list").replaceChildren(...(incidents.length ? incidents.map(i => {
      const box = element("article", null, "incident-card");
      box.append(element("strong", `#${i.id} · ${incidentNames[i.kind]}${i.uav_id ? " · " + i.uav_id : ""}`));
      box.append(element("p", i.resolved_at == null ? "Đang xử lý" : `Đã đóng t=${i.resolved_at}s`));
      if (i.edge) box.append(element("p", i.edge.join(" → ")));
      box.append(actionButton(i.kind === "battery" ? "Cho phép đổi / sạc pin" : "Đánh dấu đã xử lý",
        () => command({action:"resolve", incident_id:i.id}), writable));
      return box;
    }) : [element("p", "Chưa có sự cố đang mở.", "monitor-muted")]));
  };
}

export function maintenanceButton(v, workflow, writable, command) {
  const maintenance = workflow?.fleet?.[v.uav_id]?.maintenance;
  return actionButton(maintenance ? "Xong bảo trì" : "Bảo trì",
    () => command({action: "maintenance", uav_id: v.uav_id, enabled: !maintenance}),
    Boolean(workflow && writable && !v.edge && !v.target && !v.service && v.node === v.home));
}
