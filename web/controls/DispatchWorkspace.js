import { bindOrderPanel, describeIntake, orderFields } from "./WorkflowPanels.js";
import { icon } from "./icons.js";
import { bindDisconnect, connectionError, isActiveShift, shiftLabel } from "../data/liveOperations.js";

const $ = id => document.getElementById(id);
export function setupDispatchNavigation() {
  const connect = $("connect-panel"), dialog = $("workspace");
  const focusConnection = () => {
    const action = ["open-shift", "retry-connection", "local-link", "advanced-backend"]
      .map($).find(element => !element.hidden);
    (action?.querySelector("summary") ?? action)?.focus();
  };
  const open = event => {
    if (!connect.hidden) {
      focusConnection();
      return;
    }
    dialog.dispatchEvent(new CustomEvent("open-workspace", {detail: event.currentTarget}));
  };
  $("open-orders").onclick = open;
  $("quick-order").onclick = open;
  bindDisconnect();
  $("reconnect").onclick = () => {
    $("session-selector").open = false;
    if (connect.hidden) location.reload();
    else if (!$("retry-connection").hidden) $("retry-connection").click();
    else focusConnection();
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
  dialog.innerHTML = `
    <div class="workspace-head"><h2 id="workspace-title" tabindex="-1">Missions · Đơn giao</h2>
      <button id="close-workspace" type="button" aria-label="Đóng">×</button>
    </div>
    <div class="workspace-body">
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
            <p class="workflow-note">Đơn hợp lệ được xếp lượt và điều phối tự động.</p>
            <p id="workflow-feedback" class="workspace-feedback" role="status"></p>
            <p id="order-empty">Chưa có đơn. Tạo đơn hoặc nhập Excel để bắt đầu.</p>
            <div id="order-list"></div>
          </section>
        </div>
      </section>
    </div>`;
  const manual = $("manual-order"), excel = $("excel-order");
  const select = manual.elements.pad_code;
  select.add(new Option("Chọn bãi giao", ""));
  for (const [code, pad] of pads) select.add(new Option(`${code} · ${pad.name}`, code));
  const workflow = bindOrderPanel({
    run, info,
    command,
    showRoute(orderId) {
      window.dispatchEvent(new CustomEvent("show-workflow-route", {detail: orderId}));
      dialog.close();
    },
  });
  dialog.addEventListener("open-workspace", event => {
    trigger = event.detail;
    if (!dialog.open) dialog.showModal();
    render();
    $("workspace-title").focus();
  });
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

  const resetButton = $("reset-backend");
  const menuResetButton = $("menu-reset-backend");
  const resetDialog = $("reset-confirm");

  const accepting = () => connected && isActiveShift(info);
  function renderButtons() {
    for (const button of dialog.querySelectorAll("[data-write]")) button.disabled = !accepting() || submitting;
    $("get-template").disabled = !connected || submitting;
    $("quick-order").disabled = !accepting();
    if (resetButton) resetButton.disabled = !connected || submitting;
    if (menuResetButton) menuResetButton.disabled = !connected || submitting;
  }

  function openResetConfirm() {
    $("session-selector").open = false;
    if (!connected || submitting || !resetDialog) return;
    resetDialog.returnValue = "";
    resetDialog.showModal();
  }
  if (resetButton) resetButton.onclick = openResetConfirm;
  if (menuResetButton) menuResetButton.onclick = openResetConfirm;
  if (resetDialog) {
    resetDialog.onclose = async () => {
      if (resetDialog.returnValue !== "reset" || !connected || submitting) return;
      submitting = true;
      renderButtons();
      $("dispatch-state").textContent = "Đang reset backend…";
      try {
        await request("/api/operations/reset", {method: "POST", body: {}});
        location.reload();
      } catch (error) {
        $("dispatch-state").textContent = connectionError(error);
        submitting = false;
        renderButtons();
      }
    };
  }

  async function withFeedback(target, action) {
    if (submitting || !connected) return;
    submitting = true;
    renderButtons();
    target.textContent = "Đang xử lý…";
    try {
      target.textContent = await action();
    } catch (error) {
      target.textContent = connectionError(error);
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
        cancel: "Đã hủy đơn.", priority: "Đã cập nhật ưu tiên.",
      })[data.action];
    });
  }

  async function submit(orders) {
    const result = await request("/api/operations/orders", {
      method: "POST", body: {run_id: run.run_id, orders},
    });
    return result.added ? `Đã nhận ${result.added} đơn. Đã điều phối ${result.dispatched}, đang chờ ${result.queued}.`
      : "Các đơn này đã có trong ca.";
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

  function render() {
    renderButtons();
    if (!dialog.open) return;
    const snapshot = run.online.snapshot;
    $("order-count").textContent = `${snapshot.orders.length} / 50`;
    $("order-empty").hidden = snapshot.orders.length > 0;
    if (workflow) {
      workflow.renderOrders(snapshot, accepting() && !submitting);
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
  }

  return (status, isConnected, error) => {
    info = status;
    connected = isConnected;
    const label = connected ? shiftLabel(info) : "Mất kết nối";
    $("dispatch-state").textContent = label;
    $("session-label").textContent = connected ? "Live mô phỏng" : "Mất kết nối";
    $("session-selector").querySelector("summary").dataset.status = connected ? "live" : "offline";
    if (!connected) $("source").textContent = error + " · Đang giữ vị trí cuối.";
    else $("source").textContent = label + " · Campus UTC · Greedy";
    render();
  };
}
