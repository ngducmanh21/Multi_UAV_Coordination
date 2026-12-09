import { bindWorkflowPanels, describeIntake, workflowMarkup, orderFields, systemMarkup } from "./WorkflowPanels.js";
import { icon } from "./icons.js";

const $ = id => document.getElementById(id);
const formatState = (info, connected) => {
  if (!connected) return "Mất kết nối";
  if (info.control_state === "paused") return "Tạm dừng";
  if (info.control_state === "stopped") return "Đã đóng ca";
  if (info.control_state === "ended") return info.status === "failed" ? "Ca lỗi" : "Hết ca";
  if (info.charging) return "Đang sạc tại hub";
  return info.waiting ? "Chờ đơn" : "Đang điều phối";
};

export function setupDispatchNavigation() {
  const connect = $("connect-panel"), dialog = $("workspace");
  const open = (event, type) => {
    if (!connect.hidden) {
      $("connect-operations").elements.backend.focus();
      return;
    }
    dialog.dispatchEvent(new CustomEvent("open-workspace", {detail: {type, trigger: event.currentTarget}}));
  };
  $("open-orders").onclick = event => open(event, "orders");
  $("open-system").onclick = event => open(event, "system");
  $("quick-order").onclick = event => open(event, "orders");
  $("reconnect").onclick = () => {
    $("session-selector").open = false;
    if (connect.hidden) location.reload();
    else $("connect-operations").elements.backend.focus();
  };
  for (const [id, image] of [["open-orders", "mission"], ["open-system", "system"]]) {
    $(id).insertAdjacentHTML("afterbegin", icon(image));
  }
  document.querySelector('[data-view="map"]').insertAdjacentHTML("afterbegin", icon("map"));
  document.querySelector(".control-brand").insertAdjacentHTML("afterbegin", icon("drone"));
  document.addEventListener("click", event => {
    const menu = $("session-selector");
    if (menu.open && !menu.contains(event.target)) menu.open = false;
  });
}

export function bindDispatchWorkspace(connection) {
  const {run, request} = connection;
  const dialog = $("workspace");
  const path = `/api/operations/${run.run_id}`;
  const pads = new Map(connection.info.pads.map(p => [p.code, p]));
  const padName = new Map(run.scenario.campus.pads.map(p => [p.node, `${p.code} · ${p.name}`]));
  let info = connection.info, connected = true, preview = [], submitting = false;
  let trigger;
  let view = "orders";
  dialog.innerHTML = `
    <div class="workspace-head"><h2 id="workspace-title" tabindex="-1"></h2>
      <button id="close-workspace" type="button" aria-label="Đóng">×</button>
    </div>
    <div class="workspace-body">
      ${workflowMarkup}
      <section id="orders-view">
        <div class="order-workbench">
          <section class="order-intake" aria-labelledby="intake-title">
            <h3 id="intake-title">Nhận đơn</h3>
            <div class="intake-switch">
              <button id="manual-tab" type="button" aria-pressed="true">Tạo thủ công</button>
              <button id="excel-tab" type="button" aria-pressed="false">Nhập Excel</button>
            </div>
            <form id="manual-order">
              <label>Mã đơn<input name="order_id" required maxlength="48" placeholder="VD: UTC-001"></label>
              <label>Điểm giao<select name="pad_code" required></select></label>
              <div class="order-fields">
                <label>Khối lượng (kg)<input name="mass_kg" type="number" min="0.01" max="3" step="0.01" value="1" required></label>
                <label>Hạn (phút mô phỏng)<input name="due_in_min" type="number" min="1" max="60" value="20" required></label>
              </div>
              ${orderFields}
              <button class="order-primary" type="submit" data-write>Tạo đơn</button>
            </form>
            <form id="excel-order" hidden>
              <label>File đơn hàng<input id="order-file" type="file" accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" required></label>
              <p>Tối đa 50 đơn và 2 MB. Dùng mã điểm giao trong file mẫu.</p>
              <button type="button" id="get-template" class="template-button">Tải Excel mẫu ↓</button>
              <button class="order-primary" type="submit" data-write>Kiểm tra file</button>
              <div id="import-preview" hidden>
                <strong id="preview-count"></strong>
                <ul id="preview-rows"></ul>
                <button id="confirm-import" class="order-primary" type="button" data-write>Nhập đơn</button>
              </div>
            </form>
            <p id="order-result" class="workspace-feedback" role="status"></p>
          </section>
          <section class="order-queue" aria-labelledby="queue-title">
            <h3 id="queue-title">Đơn trong ca <span id="order-count">0 / 50</span></h3>
            <button type="button" id="replan-orders" data-write hidden>Lập lại kế hoạch</button>
            <p id="workflow-feedback" class="workspace-feedback" role="status"></p>
            <p id="order-empty">Chưa có đơn. Tạo đơn hoặc nhập Excel để bắt đầu.</p>
            <div id="order-list"></div>
          </section>
        </div>
      </section>
      <section id="system-view" hidden>
        <h3>Ca điều phối</h3>
        <p id="system-state" role="status"></p>
        <div class="shift-controls">
          <button id="pause-shift" type="button">Tạm dừng</button>
          <button id="resume-shift" type="button">Tiếp tục</button>
          <button id="end-shift" type="button">Kết thúc ca</button>
          <button id="next-shift" type="button" hidden>Mở ca mới</button>
        </div>
        <p id="system-result" class="workspace-feedback" role="status"></p>
        <h3>Đội UAV</h3>
        <ul id="system-fleet"></ul>
        <h3>Sự kiện gần nhất</h3>
        <ul id="system-events"></ul>
        ${systemMarkup}
      </section>
    </div>`;
  const manual = $("manual-order"), excel = $("excel-order");
  const select = manual.elements.pad_code;
  select.add(new Option("Chọn bãi giao", ""));
  for (const [code, pad] of pads) select.add(new Option(`${code} · ${pad.name}`, code));
  const workflow = bindWorkflowPanels({
    run, info,
    command,
    showRoute(orderId) {
      window.dispatchEvent(new CustomEvent("show-workflow-route", {detail: orderId}));
      dialog.close();
    },
  });
  $("replan-orders").hidden = !workflow;
  $("replan-orders").onclick = () => command({action: "replan"}, "workflow-feedback");
  function setView(type) {
    view = type;
    for (const section of ["orders", "system"]) {
      $(section + "-view").hidden = type !== section;
    }
    for (const button of $("workflow-tabs").querySelectorAll("[data-workspace]")) {
      button.setAttribute("aria-pressed", String(button.dataset.workspace === type));
    }
    $("workspace-title").textContent = {
      orders: "Missions · Đơn giao", system: "System · Điều phối live",
    }[type];
    if (!dialog.open) dialog.showModal();
    render();
    $("workspace-title").focus();
  }
  dialog.addEventListener("open-workspace", event => {
    trigger = event.detail.trigger;
    setView(event.detail.type);
  });
  for (const button of $("workflow-tabs").querySelectorAll("[data-workspace]")) {
    button.onclick = () => setView(button.dataset.workspace);
  }
  $("close-workspace").onclick = () => dialog.close();
  dialog.addEventListener("close", () => trigger?.focus());

  function switchInput(toExcel) {
    manual.hidden = toExcel;
    excel.hidden = !toExcel;
    $("manual-tab").setAttribute("aria-pressed", String(!toExcel));
    $("excel-tab").setAttribute("aria-pressed", String(toExcel));
    $("order-result").textContent = "";
  }
  $("manual-tab").onclick = () => switchInput(false);
  $("excel-tab").onclick = () => switchInput(true);
  function clearPreview() {
    preview = [];
    $("import-preview").hidden = true;
  }
  $("order-file").onchange = clearPreview;

  const accepting = () => connected && !["ended", "stopped"].includes(info.control_state);
  function renderButtons() {
    for (const button of dialog.querySelectorAll("[data-write]")) button.disabled = !accepting() || submitting;
    $("get-template").disabled = !connected || submitting;
    $("pause-shift").disabled = !accepting() || info.control_state === "paused" || submitting;
    $("resume-shift").disabled = !accepting() || info.control_state !== "paused" || submitting;
    $("end-shift").disabled = !accepting() || submitting;
    $("next-shift").hidden = !connected || accepting();
    $("quick-order").disabled = !accepting();
  }

  async function withFeedback(target, action) {
    if (submitting || !connected) return;
    submitting = true;
    renderButtons();
    target.textContent = "Đang xử lý…";
    try {
      target.textContent = await action();
    } catch (error) {
      target.textContent = error.message === "Failed to fetch"
        ? "Không kết nối được backend. Kiểm tra trạng thái ca và thử lại." : error.message;
    } finally {
      submitting = false;
      renderButtons();
    }
  }

  function command(data, target) {
    const feedback = $(target === "order-result" ? "workflow-feedback" : target);
    withFeedback(feedback, async () => {
      await request(path + "/workflow", {method: "POST", body: data});
      return ({
        approve: "Đã điều phối UAV đến điểm lấy kiện.",
        receipt: "Đã lưu biên nhận.", incident: "Đã ghi nhận sự cố mô phỏng.",
        resolve: "Đã xử lý sự cố.", replan: "Đã rà lại điều kiện cho các đơn đang chờ.",
        cancel: "Đã hủy đơn.", maintenance: "Đã cập nhật bảo trì.", priority: "Đã cập nhật ưu tiên.",
      })[data.action];
    });
  }

  async function submit(orders) {
    const result = await request("/api/operations/orders", {
      method: "POST", body: {run_id: run.run_id, orders},
    });
    return result.added ? `Đã nhận ${result.added} đơn vào ca.` : "Các đơn này đã có trong ca.";
  }
  manual.onsubmit = event => {
    event.preventDefault();
    const fields = new FormData(manual);
    withFeedback($("order-result"), async () => {
      const message = await submit([Object.fromEntries(fields)]);
      manual.elements.order_id.value = "";
      return message;
    });
  };
  excel.onsubmit = event => {
    event.preventDefault();
    const file = $("order-file").files[0];
    clearPreview();
    withFeedback($("order-result"), async () => {
      if (!file || !file.name.toLowerCase().endsWith(".xlsx")) throw new Error("Chọn file .xlsx.");
      if (file.size > 2 * 1024 * 1024) throw new Error("File Excel tối đa 2 MB.");
      const result = await request(path + "/import-preview", {method: "POST", body: file});
      if (result.errors.length) return result.errors.map(error =>
        `${error.row ? "Dòng " + error.row + ": " : ""}${error.message}`,
      ).join("\n");
      preview = result.orders;
      $("preview-count").textContent = `${preview.length} đơn hợp lệ`;
      $("preview-rows").replaceChildren(...preview.map(order => {
        const row = document.createElement("li");
        row.textContent = workflow ? describeIntake(order) : `${order.order_id} · ${order.pad_code} · ${order.mass_kg} kg`;
        return row;
      }));
      $("import-preview").hidden = false;
      return "Kiểm tra danh sách rồi bấm Nhập đơn.";
    });
  };
  $("confirm-import").onclick = () => withFeedback($("order-result"), async () => {
    const message = await submit(preview);
    clearPreview();
    excel.reset();
    return message;
  });
  $("get-template").onclick = () => withFeedback($("order-result"), async () => {
    const blob = await request(path + "/template", {response: "blob"});
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "campus-orders.xlsx";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    return "Điền đơn ở trang Orders và tra mã điểm lấy, điểm giao trong file.";
  });

  for (const [id, command] of [["pause-shift","pause"],["resume-shift","resume"],["end-shift","stop"]]) {
    $(id).onclick = () => {
      if (command === "stop" && !confirm("Kết thúc ca? Những đơn còn chờ sẽ không được điều phối trong ca này.")) return;
      withFeedback($("system-result"), async () => {
        info = await request(path + "/control/" + command, {method: "POST"});
        render();
        return formatState(info, true);
      });
    };
  }
  $("next-shift").onclick = () => location.reload();

  function render() {
    renderButtons();
    if (!dialog.open) return;
    const snapshot = run.online.snapshot;
    if (view === "orders") {
      $("order-count").textContent = `${snapshot.orders.length} / 50`;
      $("order-empty").hidden = snapshot.orders.length > 0;
      if (workflow) {
        workflow.renderOrders(snapshot, accepting() && !submitting, connected && !submitting);
        return;
      }
      $("order-list").replaceChildren(...snapshot.orders.map(order => {
        const card = document.createElement("article");
        card.className = "queued-order";
        const title = document.createElement("strong");
        title.textContent = order.order_id;
        const status = document.createElement("span");
        const s = order.state === "delivered" ? "Đã giao"
          : order.state === "onboard" ? "Đang giao"
          : order.deadline_s <= snapshot.sim_time ? "Quá hạn"
          : ["ended", "stopped"].includes(info.control_state) ? "Chưa phục vụ" : "Chờ điều phối";
        status.textContent = s;
        status.dataset.state = order.state;
        const detail = document.createElement("small");
        detail.textContent = `${padName.get(order.goal)} · ${order.mass_kg} kg${order.assigned_uav ? " · " + order.assigned_uav : ""}`;
        card.append(title, status, detail);
        return card;
      }));
    } else {
      $("system-state").textContent = `${formatState(info, connected)} · ${snapshot.sim_time} s mô phỏng · ${info.storage === "postgresql" ? "PostgreSQL" : "Lưu trên máy chủ"}`;
      $("system-fleet").replaceChildren(...snapshot.vehicles.map(vehicle => {
        const row = document.createElement("li");
        const battery = Math.round(100 * vehicle.energy_wh / vehicle.battery_wh);
        const altitude = vehicle.position[2].toFixed(1);
        const payload = vehicle.cargo.reduce((kg, order) => kg + order.mass_kg, 0);
        const condition = workflow ? ` · ${workflow.vehicleStatus(vehicle, snapshot.workflow)}` : "";
        const stand = info.single_hub ? run.scenario.campus.pads.find(p => p.node === vehicle.home)?.code : "";
        row.append(`${vehicle.uav_id}${stand ? " · " + stand : ""} · Pin ${battery}% · Z ${altitude} m · ${Number(payload.toFixed(2))}/${vehicle.capacity_kg} kg${condition}`);
        if (workflow) row.append(workflow.vehicleControl(vehicle, snapshot.workflow, accepting() && !submitting));
        return row;
      }));
      if (workflow) workflow.renderSystem(snapshot, accepting() && !submitting);
      const events = snapshot.events.slice(-15).reverse();
      $("system-events").replaceChildren(...events.map(event => {
        const row = document.createElement("li");
        row.textContent = `${event.time_s} s · ${event.uav_id ? event.uav_id + " · " : ""}${event.message}`;
        return row;
      }));
    }
  }

  return (status, isConnected, error) => {
    info = status;
    connected = isConnected;
    const label = formatState(info, connected);
    $("dispatch-state").textContent = label;
    $("session-label").textContent = connected ? "Live mô phỏng" : "Mất kết nối";
    $("session-selector").querySelector("summary").dataset.status = connected ? "live" : "offline";
    if (!connected) $("source").textContent = error + " · Đang giữ vị trí cuối.";
    else $("source").textContent = label + " · Campus UTC · Greedy";
    render();
  };
}
