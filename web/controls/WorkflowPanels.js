export const workflowMarkup = `
  <div id="workflow-tabs" class="intake-switch workspace-nav" hidden>
    <button type="button" data-workspace="orders">Missions</button>
    <button type="button" data-workspace="warehouse">Kho hàng</button>
    <button type="button" data-workspace="system">System</button>
  </div>`;

export const orderFields = `
  <fieldset id="workflow-order-fields" hidden>
    <label>Kho lấy hàng<select name="pickup_code"></select></label>
    <div class="order-fields">
      <label>Mã hàng (SKU)<input name="sku" maxlength="32" value="HANG-LE" required></label>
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

export const warehouseMarkup = `
  <section id="warehouse-view" hidden>
    <div class="order-workbench">
      <section class="order-intake">
        <h3>Điều chỉnh tồn kho</h3>
        <form id="stock-form">
          <label>Kho<select name="warehouse" required></select></label>
          <label>Mã hàng (SKU)<input name="sku" maxlength="32" value="HANG-LE" required></label>
          <label>Tên hàng<input name="name" maxlength="80" placeholder="Cần khi tạo mã mới"></label>
          <label>Số lượng điều chỉnh<input name="amount" type="number" min="-10000" max="10000" required value="1"></label>
          <p class="workflow-note">Số dương để nhập, số âm để giảm tồn.</p>
          <button type="submit" class="order-primary" data-write>Cập nhật tồn</button>
        </form>
        <p id="stock-feedback" class="workspace-feedback" role="status"></p>
      </section>
      <section><h3>Tồn theo kho</h3><div id="stock-list"></div></section>
    </div>
  </section>`;

export const systemMarkup = `
  <section id="workflow-system" hidden>
    <h3>Hiệu quả của ca</h3><div id="business-kpis" class="business-kpis"></div>
    <h3>Sự cố mô phỏng</h3>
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
    <div id="incident-list"></div>
  </section>`;

const $ = id => document.getElementById(id);
const phases = {
  accepted: "Tiếp nhận", checked: "Kiểm tra kiện",
  queued: "Chờ điều phối", approval: "Chờ duyệt tuyến", approved: "Đã duyệt",
  in_flight: "Đang giao", receipt: "Chờ xác nhận giao",
  confirmed: "Đã xác nhận", failed: "Giao thất bại", canceled: "Đã hủy", expired: "Quá hạn",
};
const priorities = {normal: "Bình thường", important: "Quan trọng", urgent: "Khẩn cấp"};
const incidentNames = {weather: "Thời tiết bất lợi", offline: "Mất kết nối UAV",
                       battery: "Pin thấp", obstacle: "Đóng hành lang"};
const conditionNames = {intact: "Nguyên kiện", damaged: "Hư hỏng", not_received: "Không nhận được"};

export function describeIntake(order) {
  const pickup = order.pickup_code || "Tự chọn kho";
  return `${order.order_id} · ${pickup} → ${order.pad_code} · ${order.sku ?? "HANG-LE"} × ${order.quantity ?? 1} · ${order.mass_kg} kg · ${priorities[order.priority ?? "normal"]}`;
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

export function bindWorkflowPanels({run, info, command, showRoute}) {
  const active = Boolean(info.workflow);
  const labels = new Map(run.scenario.campus.pads.map(p => [p.node, `${p.code} · ${p.name}`]));
  const sections = $("workflow-order-fields");
  sections.hidden = !active;
  sections.disabled = !active;
  $("workflow-tabs").hidden = !active;
  $("workflow-system").hidden = !active;
  if (!active) return null;

  const manual = $("manual-order"), stockForm = $("stock-form"), incidentForm = $("incident-form");
  const opened = new Set();
  let orderCache, stockCache, incidentCache;
  manual.elements.pickup_code.add(new Option("Tự chọn kho có hàng", ""));
  for (const pad of info.pickups) {
    manual.elements.pickup_code.add(new Option(labels.get(pad.node), pad.code));
    stockForm.elements.warehouse.add(new Option(labels.get(pad.node), pad.node));
  }
  for (const v of run.scenario.fleet) {
    incidentForm.elements.uav_id.add(new Option(v.uav_id, v.uav_id));
  }

  function actionButton(title, data, feedback, enabled) {
    const node = element("button", title);
    node.type = "button";
    node.disabled = !enabled;
    node.onclick = () => command(data, feedback);
    return node;
  }

  stockForm.onsubmit = event => {
    event.preventDefault();
    command({action: "stock", ...Object.fromEntries(new FormData(stockForm))}, "stock-feedback");
  };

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
        $("system-result").textContent = "Cần có tuyến đã đề xuất hoặc đang bay để chọn đoạn hành lang.";
        return;
      }
      data.edge = JSON.parse(incidentForm.elements.edge.value);
    }
    command(data, "system-result");
  };

  function renderOrders(snapshot, writable, online) {
    const { workflow } = snapshot;
    const cache = JSON.stringify([snapshot.orders, workflow.orders, writable, online]);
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
      detail.append(element("p", `${flow.pickup_node ? labels.get(flow.pickup_node) : "Kho tự chọn"} → ${labels.get(order.goal)} · Hạn t=${order.deadline_s}s`));
      if (flow.reason) detail.append(element("p", flow.reason, "workflow-note"));
      const toolbar = element("div", null, "workflow-actions");
      if (flow.plan) {
        const p = flow.plan;
        detail.append(element("p", `${p.uav_id} · ${labels.get(p.pickup_node)} · ${p.distance_m} m · ${p.estimated_wh} Wh`));
        if (p.alternate || flow.phase === "approval") detail.append(element("p", p.alternate
          ? `Dự phòng có ${p.alternate.edges.length} đoạn · ETA t=${p.alternate.eta_s}s`
          : "Dự phòng: giữ tại bãi nếu tuyến chưa đạt kiểm tra."));
        detail.append(element("p", p.eta_s == null ? `Về bãi t=${p.return_s}s`
          : `ETA t=${p.eta_s}s · Về bãi t=${p.return_s}s`));
        const route = element("button", "Xem tuyến 3D");
        route.type = "button";
        route.onclick = () => showRoute(id);
        toolbar.append(route);
        if (flow.phase === "approval") toolbar.append(actionButton("Duyệt & xuất kho",
          {action: "approve", order_id: id, plan_id: p.id}, "order-result", writable));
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
        toolbar.append(select, change, actionButton("Hủy đơn", {action:"cancel", order_id:id}, "order-result", writable));
      }
      if (flow.phase === "receipt") {
        const condition = element("select");
        condition.setAttribute("aria-label", `Tình trạng kiện ${id}`);
        for (const [value, text] of Object.entries(conditionNames)) condition.add(new Option(text, value));
        for (const [outcome, text] of [["accepted", "Xác nhận đã nhận"], ["rejected", "Ghi nhận giao thất bại"]]) {
          const node = element("button", text);
          node.disabled = !online;
          node.onclick = () => command({action:"receipt", order_id:id, outcome, condition:condition.value}, "order-result");
          if (outcome === "accepted") node.className = "order-primary";
          toolbar.append(node);
        }
        toolbar.prepend(condition);
      }
      if (flow.receipt) detail.append(element("p", `Biên nhận t=${flow.receipt.time_s}s · ${conditionNames[flow.receipt.condition]}`));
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

  function renderStock(workflow) {
    const cache = JSON.stringify([workflow.stock, Object.values(workflow.orders).map(o => [
      o.phase, o.plan?.pickup_node, o.sku, o.quantity,
    ])]);
    if (cache === stockCache) return;
    stockCache = cache;
    $("stock-list").replaceChildren(...Object.entries(workflow.stock).map(([home, entries]) => {
      const box = element("article", null, "stock-card");
      box.append(element("strong", labels.get(home)));
      const rows = Object.entries(entries);
      if (!rows.length) box.append(element("p", "Chưa có mã hàng."));
      for (const [sku, item] of rows) {
        const reserved = Object.values(workflow.orders).filter(o =>
          o.phase === "approval" && o.sku === sku && o.plan.pickup_node === home,
        ).reduce((n,o) => n + o.quantity, 0);
        box.append(element("p", `${sku} · ${item.name} · Tồn ${item.quantity} · Giữ ${reserved} · Khả dụng ${item.quantity - reserved}`));
      }
      return box;
    }));
  }

  function renderSystem(snapshot, writable) {
    const m = snapshot.business_metrics, core = snapshot.metrics, workflow = snapshot.workflow;
    const percent = m.confirmed ? `${Math.round(100*m.on_time/m.confirmed)}%` : "—";
    const metrics = [
      ["Đã xác nhận", `${m.confirmed}/${m.received}`],
      ["Chờ biên nhận", m.awaiting_confirmation], ["Lỗi / quá hạn", m.failed],
      ["Đúng hạn (đơn đã nhận)", percent],
      ["Thời gian giao TB", m.avg_delivery_s == null ? "—" : `${m.avg_delivery_s.toFixed(1)} s`],
      ["Năng lượng", `${core.energy_wh.toFixed(2)} Wh`],
      ["Thời gian chờ UAV", `${core.wait_s} s`],
      ["Bước vi phạm khoảng cách", core.separation_violation_steps],
    ];
    $("business-kpis").replaceChildren(...metrics.map(([title, value]) => {
      const metric = element("div", null, "business-kpi");
      metric.append(element("strong", value), element("small", title));
      return metric;
    }));
    const cache = JSON.stringify([workflow.incidents, Object.values(workflow.orders).map(o => [
      o.phase, o.plan?.id, o.plan?.edges,
    ]), writable]);
    if (cache === incidentCache) return;
    incidentCache = cache;
    const select = incidentForm.elements.edge;
    const chosen = select.value;
    select.replaceChildren(new Option("Chọn đoạn trên tuyến", ""));
    const added = new Set(snapshot.closed_edges.map(edge => JSON.stringify([...edge].sort())));
    for (const [id, order] of Object.entries(workflow.orders)) {
      if (!["approval", "in_flight"].includes(order.phase)) continue;
      for (const [a, b] of order.plan?.edges ?? []) {
        const key = JSON.stringify([a,b].sort());
        if (added.has(key)) continue;
        added.add(key);
        select.add(new Option(`${id} · Nút ${a} → ${b}`, key));
      }
    }
    if ([...select.options].some(o => o.value === chosen)) select.value = chosen;
    $("incident-list").replaceChildren(...workflow.incidents.slice().reverse().map(i => {
      const box = element("article", null, "stock-card");
      box.append(element("strong", `#${i.id} · ${incidentNames[i.kind]}${i.uav_id ? " · " + i.uav_id : ""}`));
      box.append(element("p", i.resolved_at == null ? "Đang xử lý" : `Đã đóng t=${i.resolved_at}s`));
      if (i.resolved_at == null) box.append(actionButton(i.kind === "battery" ? "Thay pin & xử lý" : "Đánh dấu đã xử lý",
        {action:"resolve", incident_id:i.id}, "system-result", writable));
      return box;
    }));
  }

  function vehicleControl(v, workflow, writable) {
    const maintenance = workflow.fleet[v.uav_id].maintenance;
    return actionButton(maintenance ? "Xong bảo trì" : "Bảo trì",
      {action:"maintenance", uav_id:v.uav_id, enabled:!maintenance}, "system-result",
      writable && !v.edge && !v.target && !v.service && v.node === v.home);
  }

  function vehicleStatus(v, workflow) {
    if (workflow.fleet[v.uav_id].maintenance) return "Đang bảo trì";
    const incidents = workflow.incidents.filter(i => i.resolved_at == null);
    if (incidents.some(i => i.uav_id === v.uav_id && i.kind === "offline")) return "Mất kết nối";
    if (incidents.some(i => i.uav_id === v.uav_id && i.kind === "battery")) return "Pin thấp";
    if (incidents.some(i => i.hold)) return "Tạm giữ ca";
    if (v.cargo.length) return "Đang giao";
    if (v.node !== v.home || v.edge || v.target || v.service) return "Đang về bãi";
    if (Object.values(workflow.orders).some(order => order.phase === "approval" && order.plan?.uav_id === v.uav_id))
      return "Giữ cho đơn chờ duyệt";
    return "Sẵn sàng";
  }

  return {renderOrders, renderStock, renderSystem, vehicleControl, vehicleStatus};
}
