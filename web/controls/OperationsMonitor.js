const $ = id => document.getElementById(id);
const pageSize = 30;

export const monitorMarkup = `
  <section id="fleet-view" class="monitor-view" hidden>
    <div class="monitor-layout">
      <section aria-labelledby="fleet-monitor-title" class="monitor-card">
        <h3 id="fleet-monitor-title">Đội bay</h3>
        <div id="monitor-vehicles" class="monitor-vehicles"></div>
      </section>
      <section class="monitor-card" aria-labelledby="monitor-vehicle-name">
        <div class="monitor-head"><div><h3 id="monitor-vehicle-name">UAV</h3><p id="monitor-vehicle-state"></p></div>
          <div class="monitor-controls"><button id="monitor-locate" type="button">Định vị trên bản đồ</button>
            <div id="monitor-maintenance"></div></div>
        </div>
        <dl id="monitor-telemetry" class="monitor-telemetry"></dl>
        <div class="monitor-detail">
          <section><h4>Nhiệm vụ và tuyến</h4><dl id="monitor-route"></dl></section>
          <section><h4>Pin trong 300 giây mô phỏng</h4>
            <canvas id="monitor-chart" width="720" height="156" role="img" aria-label="Lịch sử phần trăm pin"></canvas>
            <p id="monitor-chart-note" class="monitor-muted"></p>
          </section>
        </div>
        <h4>Hoạt động gần nhất</h4>
        <ol id="monitor-activity" class="monitor-events"></ol>
      </section>
    </div>
  </section>
  <section id="alerts-view" class="monitor-view" hidden>
    <div class="monitor-kpis" id="alert-summary"></div>
    <div class="monitor-detail">
      <section class="monitor-card"><h3>Cảnh báo đang mở</h3><div id="monitor-alerts"></div></section>
      <section class="monitor-card"><h3>Đơn chờ điều phối</h3><div id="monitor-queue"></div></section>
    </div>
    <section class="monitor-card"><h3>Lịch sử cảnh báo</h3><ol id="monitor-alert-history" class="monitor-events"></ol></section>
  </section>
  <section id="logs-view" class="monitor-view monitor-card" hidden>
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
  if (/^(order|mission|receipt|delivered)/.test(kind)) return "dispatch";
  if (/^(charge|fleet)/.test(kind)) return "fleet";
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

function chart(canvas, samples, capacity) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const {width, height} = canvas;
  const left = 38, bottom = height - 24, top = 13, right = width - 12;
  ctx.clearRect(0, 0, width, height);
  ctx.font = "12px system-ui";
  ctx.lineWidth = 1;
  for (const percent of [0, 25, 50, 75, 100]) {
    const y = bottom - (bottom - top) * percent / 100;
    ctx.strokeStyle = "#dbe5ef";
    ctx.beginPath(); ctx.moveTo(left, y); ctx.lineTo(right, y); ctx.stroke();
    ctx.fillStyle = "#52677c"; ctx.fillText(percent.toString(), 4, y + 4);
  }
  if (!samples.length || !capacity) return;
  const first = samples[0].time_s, last = samples.at(-1).time_s;
  const duration = Math.max(1, last - first);
  ctx.strokeStyle = "#087b98";
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  for (const [i, frame] of samples.entries()) {
    const x = left + (right - left) * (frame.time_s - first) / duration;
    const y = bottom - (bottom - top) * Math.max(0, Math.min(1, frame.energy_wh / capacity));
    if (i) ctx.lineTo(x, y);
    else ctx.moveTo(x, y);
    if (i === samples.length - 1) {
      ctx.stroke();
      ctx.beginPath(); ctx.fillStyle = "#087b98"; ctx.arc(x, y, 3.5, 0, Math.PI * 2); ctx.fill();
    }
  }
  ctx.fillStyle = "#52677c";
  ctx.fillText(sim(first), left, height - 5);
  if (last !== first) ctx.fillText(sim(last), right - ctx.measureText(sim(last)).width, height - 5);
}

export function bindOperationsMonitor(run, workflow) {
  const names = new Map(run.scenario.campus.pads.map(p => [p.node, p.code]));
  const location = node => node == null ? "—" : names.get(node) ?? `Nút ${node}`;
  const crew = run.scenario.fleet.map(v => v.uav_id);
  let selected = crew[0], page = 0, lastSnapshot, lastWritable;
  for (const uid of crew) $("monitor-log-uav").add(new Option(uid, uid));
  const crewButtons = new Map();
  $("monitor-locate").onclick = () => {
    window.dispatchEvent(new CustomEvent("locate-monitor-uav", {detail: selected}));
    $("workspace").close();
  };
  for (const uid of crew) {
    const button = el("button", null, "monitor-vehicle");
    button.type = "button";
    const title = el("strong", uid), status = el("small"), battery = el("span", null, "monitor-battery");
    button.append(title, status, battery);
    button.onclick = () => { selected = uid; renderFleet(lastSnapshot, lastWritable); };
    crewButtons.set(uid, {button,status,battery});
    $("monitor-vehicles").append(button);
  }

  function renderFleet(snapshot, writable) {
    lastSnapshot = snapshot;
    lastWritable = writable;
    const monitor = snapshot.monitor;
    const vehicle = snapshot.vehicles.find(v => v.uav_id === selected);
    for (const v of snapshot.vehicles) {
      const row = crewButtons.get(v.uav_id);
      row.button.setAttribute("aria-pressed", String(v.uav_id === selected));
      row.status.textContent = workflow.vehicleStatus(v, snapshot.workflow);
      row.battery.textContent = `${Math.round(100 * v.energy_wh / v.battery_wh)}%`;
    }
    const sample = monitor?.fleet[vehicle.uav_id] ?? {};
    const mass = vehicle.cargo.reduce((sum, o) => sum + o.mass_kg, 0);
    const heading = sample.heading_deg == null ? "—" : `${fixed(sample.heading_deg,0)}°`;
    $("monitor-vehicle-name").textContent = `${selected} · Ô ${location(vehicle.home)}`;
    $("monitor-vehicle-state").textContent = `${workflow.vehicleStatus(vehicle, snapshot.workflow)} · Mẫu ${sim(sample.sample_s)}`;
    const maintenance = workflow.vehicleControl(vehicle, snapshot.workflow, writable);
    const previous = $("monitor-maintenance").firstChild;
    if (!previous || previous.textContent !== maintenance.textContent) $("monitor-maintenance").replaceChildren(maintenance);
    else {
      previous.disabled = maintenance.disabled;
      previous.onclick = maintenance.onclick;
    }
    const metric = (value, unit, digits = 1) => Number.isFinite(value) ? `${fixed(value,digits)} ${unit}` : "—";
    setPairs($("monitor-telemetry"), [
      ["Pin", `${fixed(vehicle.energy_wh,2)} / ${fixed(vehicle.battery_wh,0)} Wh`],
      ["Dự trữ", metric(vehicle.reserve_wh, "Wh", 2)],
      ["Sạc còn", metric(sample.charge_remaining_s, "s", 0)],
      ["Tốc độ ngang", metric(sample.speed_mps, "m/s")],
      ["Leo / hạ độ cao", metric(sample.climb_mps, "m/s")],
      ["Hướng", heading],
      ["Độ cao ENU", metric(vehicle.position[2], "m")],
      ["Tọa độ X / Y", `${fixed(vehicle.position[0])} / ${fixed(vehicle.position[1])} m`],
      ["Tải", `${fixed(mass,2)} / ${fixed(vehicle.capacity_kg,0)} kg`],
    ]);
    const orderIds = sample.order_ids ?? [];
    const order = snapshot.orders.find(o => o.order_id === orderIds[0]);
    const flow = snapshot.workflow.orders[orderIds[0]];
    const decision = snapshot.policy_decisions.find(entry => entry.uav_id === selected);
    const decisionReason = {action_mask:"Không đáp ứng điều kiện bay", joint_reservation:"Nhường vì khoảng cách dự kiến"};
    setPairs($("monitor-route"), [
      ["Mã đơn", orderIds.join(", ") || "—"],
      ["Lấy → giao", order ? `${location(flow.pickup_node)} → ${location(order.goal)}` : "—"],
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
    const frames = run.online.vehicle_state.filter(f => f.uav_id === selected && f.time_s >= snapshot.sim_time - 300);
    chart($("monitor-chart"), frames, vehicle.battery_wh);
    $("monitor-chart-note").textContent = frames.length
      ? `${sim(frames[0].time_s)} đến ${sim(frames.at(-1).time_s)} · ${frames.length} mẫu pin`
      : "Đang chờ mẫu pin.";
    eventList($("monitor-activity"), run.online.events.filter(e => idsOf(e).has(selected)).slice(-6).reverse(),
              "UAV chưa có sự kiện trong ca.");
  }

  function renderAlerts(snapshot) {
    const alerts = snapshot.monitor?.alerts ?? [];
    const incidents = snapshot.workflow.incidents.filter(i => i.resolved_at == null);
    const queue = Object.entries(snapshot.workflow.orders).filter(([, flow]) => ["queued","approval"].includes(flow.phase));
    const stats = [["Cảnh báo đang mở", alerts.length], ["Sự cố đang mở", incidents.length],
      ["Bước vi phạm", snapshot.metrics.separation_violation_steps],
      ["Khoảng cách nhỏ nhất", Number.isFinite(snapshot.metrics.minimum_separation_m)
        ? `${fixed(snapshot.metrics.minimum_separation_m,2)} m` : "—"]];
    $("alert-summary").replaceChildren(...stats.map(([title, value]) => {
      const node = el("div", null, "business-kpi");
      node.append(el("strong", value), el("small", title));
      return node;
    }));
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
    const titles = {weather:"Thời tiết bất lợi", offline:"Mất kết nối UAV", battery:"Pin thấp",
                    obstacle:"Đóng hành lang"};
    for (const i of incidents) {
      const card = el("article", null, `monitor-alert ${i.hold ? "error" : "warning"}`);
      card.append(el("strong", titles[i.kind] ?? i.kind), el("p",
        [i.uav_id, i.edge?.join(" → "), sim(i.time_s), i.hold ? "Đang giữ ca" : "Đang mở"].filter(Boolean).join(" · ")));
      cards.push(card);
    }
    $("monitor-alerts").replaceChildren(...(cards.length ? cards : [el("p", "Hiện không có cảnh báo hoặc sự cố mở.", "monitor-muted")]));
    $("monitor-queue").replaceChildren(...(queue.length ? queue.map(([id, flow]) => {
      const group = el("article", null, "monitor-queue-item");
      group.append(el("strong", id), el("p", flow.reason ?? "Đợi ca tiếp tục để tự điều phối."));
      return group;
    }) : [el("p", "Hiện không có đơn chờ.", "monitor-muted")]));
    eventList($("monitor-alert-history"), run.online.events.filter(e => category(e) === "safety").slice(-20).reverse(),
              "Chưa ghi nhận cảnh báo trong ca.");
  }

  function renderLogs() {
    const uid = $("monitor-log-uav").value;
    const group = $("monitor-log-category").value;
    const severity = $("monitor-log-level").value;
    const term = $("monitor-log-search").value.trim().toLocaleLowerCase("vi");
    const matches = run.online.events.filter(event =>
      (!uid || idsOf(event).has(uid)) && (!group || category(event) === group) &&
      (!severity || (event.severity ?? "info") === severity) &&
      (!term || [event.message, event.event_type, event.order_id, event.event_id,
                 ...idsOf(event)].join(" ").toLocaleLowerCase("vi").includes(term)),
    ).reverse();
    const pages = Math.max(1, Math.ceil(matches.length / pageSize));
    page = Math.min(page, pages - 1);
    $("monitor-log-count").textContent = `${matches.length} / ${run.online.events.length} sự kiện`;
    $("monitor-log-page").textContent = `Trang ${page + 1} / ${pages}`;
    $("monitor-log-back").disabled = page === 0;
    $("monitor-log-next").disabled = page + 1 === pages;
    eventList($("monitor-log"), matches.slice(page * pageSize, (page + 1) * pageSize),
              "Chưa có sự kiện khớp bộ lọc.");
  }

  for (const id of ["monitor-log-uav", "monitor-log-category", "monitor-log-level", "monitor-log-search"]) {
    $(id).addEventListener("input", () => { page = 0; renderLogs(); });
  }
  $("monitor-log-back").onclick = () => { page--; renderLogs(); };
  $("monitor-log-next").onclick = () => { page++; renderLogs(); };
  return {renderFleet, renderAlerts, renderLogs};
}
