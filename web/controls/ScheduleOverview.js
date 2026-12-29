import { buildScheduleOverview, filterScheduleRows, PRIORITY_LABELS } from "../data/scheduleModel.js";

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

const fmtSec = value => Number.isFinite(value) ? `t=${Math.round(value)}s` : "—";
const fmtSlack = value => {
  if (!Number.isFinite(value)) return "—";
  const rounded = Math.round(value);
  return rounded >= 0 ? `Còn ${rounded}s` : `Trễ ${Math.abs(rounded)}s`;
};
const fmtKg = value => Number.isFinite(value) ? `${value.toFixed(1)} kg` : "—";

const GROUP_CHIPS = [
  ["all", "Tất cả"],
  ["active", "Đang chạy"],
  ["queued", "Chờ điều phối"],
  ["done", "Đã giao"],
  ["issue", "Lỗi / Hủy"],
];

export function bindScheduleOverview(container, options = {}) {
  const {
    onFocusUav = null,
    onShowRoute = null,
    showRouteAction = true,
    startCollapsed = false,
  } = options;

  let group = "all";
  let uavFilter = "";
  let priorityFilter = "";
  let search = "";
  let collapsed = Boolean(startCollapsed);
  let lastSnapshot = null;
  let lastConfig = null;
  let lastEvents = [];
  let lastConnected = true;
  let renderStamp = "";

  container.replaceChildren();

  const header = el("div", null, "schedule-head");
  const titleWrap = el("div", null, "schedule-title-wrap");
  const title = el("h2", "Toàn cảnh lập lịch tất cả đơn");
  title.id = "schedule-title";
  const meta = el("small", "Chờ dữ liệu điều phối…", "schedule-meta");
  titleWrap.append(title, meta);

  const headActions = el("div", null, "schedule-head-actions");
  const dpdptwBadge = el("span", "D-PDPTW · 0 chu kỳ", "schedule-dpdptw-badge");
  const toggleBtn = el("button", collapsed ? "Mở rộng" : "Thu gọn", "schedule-toggle");
  toggleBtn.type = "button";
  toggleBtn.setAttribute("aria-expanded", String(!collapsed));
  headActions.append(dpdptwBadge, toggleBtn);
  header.append(titleWrap, headActions);

  const body = el("div", null, "schedule-body");
  body.hidden = collapsed;

  const chipRow = el("div", null, "schedule-chips");
  chipRow.setAttribute("role", "group");
  chipRow.setAttribute("aria-label", "Lọc theo nhóm trạng thái");
  const chipButtons = new Map();
  for (const [key, label] of GROUP_CHIPS) {
    const btn = el("button", null, "schedule-chip");
    btn.type = "button";
    btn.dataset.group = key;
    btn.setAttribute("aria-pressed", String(key === group));
    const textSpan = el("span", label);
    const countSpan = el("strong", "0");
    btn.append(textSpan, countSpan);
    btn.onclick = () => {
      group = key;
      for (const [k, item] of chipButtons) {
        item.btn.setAttribute("aria-pressed", String(k === group));
      }
      redraw();
    };
    chipButtons.set(key, { btn, countSpan });
    chipRow.append(btn);
  }

  const toolbar = el("div", null, "schedule-toolbar");
  const uavLabel = el("label", "UAV");
  const uavSelect = el("select");
  uavSelect.append(new Option("Tất cả UAV", ""), new Option("Chưa gán UAV", "__unassigned__"));
  uavLabel.append(uavSelect);

  const prioLabel = el("label", "Ưu tiên");
  const prioSelect = el("select");
  prioSelect.append(
    new Option("Tất cả ưu tiên", ""),
    new Option("Khẩn cấp", "urgent"),
    new Option("Quan trọng", "important"),
    new Option("Bình thường", "normal"),
  );
  prioLabel.append(prioSelect);

  const searchLabel = el("label", "Tìm nhanh");
  const searchInput = el("input");
  searchInput.type = "search";
  searchInput.placeholder = "Mã đơn, bãi lấy/giao, UAV…";
  searchLabel.append(searchInput);

  toolbar.append(uavLabel, prioLabel, searchLabel);

  const lanesWrap = el("div", null, "schedule-lanes");
  lanesWrap.setAttribute("aria-label", "Lịch trình theo từng UAV");

  const tableWrap = el("div", null, "schedule-table-wrap");
  const table = el("table", null, "schedule-table");
  const thead = document.createElement("thead");
  const headRow = document.createElement("tr");
  for (const col of ["Mã đơn", "Hành trình", "UAV / Thứ tự", "Trạng thái", "Tiến độ & Thời gian", "Lập lịch & Thao tác"]) {
    headRow.append(el("th", col));
  }
  thead.append(headRow);
  const tbody = document.createElement("tbody");
  table.append(thead, tbody);
  tableWrap.append(table);

  const emptyNote = el("p", "Chưa có đơn hàng nào trong ca.", "schedule-empty");
  emptyNote.hidden = true;

  body.append(chipRow, toolbar, lanesWrap, tableWrap, emptyNote);
  container.append(header, body);

  toggleBtn.onclick = () => {
    collapsed = !collapsed;
    body.hidden = collapsed;
    toggleBtn.textContent = collapsed ? "Mở rộng" : "Thu gọn";
    toggleBtn.setAttribute("aria-expanded", String(!collapsed));
    if (!collapsed) redraw();
  };
  uavSelect.onchange = () => { uavFilter = uavSelect.value; redraw(); };
  prioSelect.onchange = () => { priorityFilter = prioSelect.value; redraw(); };
  searchInput.oninput = () => { search = searchInput.value; redraw(); };

  function syncUavOptions(uavIds) {
    const sig = uavIds.join(",");
    if (uavSelect.dataset.uavSig === sig) return;
    uavSelect.dataset.uavSig = sig;
    const prev = uavSelect.value;
    uavSelect.replaceChildren(
      new Option("Tất cả UAV", ""),
      ...uavIds.map(id => new Option(id, id)),
      new Option("Chưa gán UAV", "__unassigned__"),
    );
    if ([...uavSelect.options].some(o => o.value === prev)) {
      uavSelect.value = prev;
    } else {
      uavFilter = "";
    }
  }

  function redraw() {
    if (!lastSnapshot || !lastConfig) return;
    const model = buildScheduleOverview(lastSnapshot, lastConfig, lastEvents);
    syncUavOptions(model.uavIds);

    const { counts, dpdptw, simTime } = model;
    meta.textContent = `${counts.total} đơn · ${counts.active} đang chạy · ${counts.queued} chờ · ${counts.done} đã giao${counts.issue ? ` · ${counts.issue} lỗi/hủy` : ""} · t=${simTime}s${lastConnected ? "" : " (ngoại tuyến)"}`;
    dpdptwBadge.textContent = `Bi-Layer · ${dpdptw.rolling_cycles ?? 0} chu kỳ · ${dpdptw.energy_feedback_reroutes ?? 0} phản hồi pin · ${dpdptw.speed_adjustments ?? 0} điều tốc`;

    chipButtons.get("all").countSpan.textContent = String(counts.total);
    chipButtons.get("active").countSpan.textContent = String(counts.active);
    chipButtons.get("queued").countSpan.textContent = String(counts.queued);
    chipButtons.get("done").countSpan.textContent = String(counts.done);
    chipButtons.get("issue").countSpan.textContent = String(counts.issue);

    if (collapsed) return;

    const filtered = filterScheduleRows(model.rows, {
      group,
      uav: uavFilter,
      priority: priorityFilter,
      search,
    });

    const stamp = JSON.stringify([
      simTime,
      lastConnected,
      group,
      uavFilter,
      priorityFilter,
      search,
      model.lanes.map(l => [l.uavId, l.status, Math.round(l.batteryPct ?? 0), l.loadKg, l.planFinishS, l.swapping, l.swapRemainingS, l.stops]),
      filtered.map(r => [r.orderId, r.phase, r.uavId, r.stopIndex, r.etaS, r.deliveredAt, r.slackS, r.tags, r.note, r.hasRoute]),
    ]);
    if (stamp === renderStamp) return;
    renderStamp = stamp;

    // Render UAV swimlanes.
    lanesWrap.replaceChildren(...model.lanes.map(lane => {
      const card = el("article", null, "schedule-lane");
      const laneHead = el("div", null, "schedule-lane-head");
      const uavBtn = el("button", lane.uavId, "schedule-uav-btn");
      uavBtn.type = "button";
      uavBtn.title = `Xem chi tiết ${lane.uavId}`;
      uavBtn.onclick = () => onFocusUav?.(lane.uavId);

      const statusBadge = el("span", lane.status, "schedule-lane-status");
      const stats = el(
        "small",
        `${Number.isFinite(lane.batteryPct) ? `${Math.round(lane.batteryPct)}%` : "—"} · ${lane.loadKg.toFixed(1)}/${lane.capacityKg} kg`,
        "schedule-lane-stats",
      );
      laneHead.append(uavBtn, statusBadge, stats);

      const stopsRow = el("div", null, "schedule-stops");
      if (lane.stops.length) {
        for (const [idx, st] of lane.stops.entries()) {
          if (idx > 0) stopsRow.append(el("span", "→", "schedule-stop-arrow"));
          const pill = el(
            "span",
            `${idx + 1}. ${st.kind === "pickup" ? "Lấy" : "Giao"} ${st.padCode} (${st.orderId})`,
            `schedule-stop ${st.kind}`,
          );
          if (Number.isFinite(st.etaS)) pill.title = `ETA ${fmtSec(st.etaS)}`;
          stopsRow.append(pill);
        }
      } else {
        stopsRow.append(el(
          "span",
          lane.swapping
            ? `Đổi pin tại ${lane.swapStation ?? "trạm"} (còn ${lane.swapRemainingS} s)`
            : lane.charging ? "Đang sạc bổ sung tại hub" : "Sẵn sàng nhận đơn",
          "schedule-lane-idle",
        ));
      }

      const laneFoot = el(
        "div",
        lane.planFinishS != null ? `Dự kiến xong chuỗi: ${fmtSec(lane.planFinishS)}` : `Chờ tại nút: ${lane.waitS}s`,
        "schedule-lane-foot",
      );
      card.append(laneHead, stopsRow, laneFoot);
      return card;
    }));

    // Render order table rows.
    emptyNote.hidden = filtered.length > 0;
    tableWrap.hidden = filtered.length === 0;
    tbody.replaceChildren(...filtered.map(row => {
      const tr = document.createElement("tr");
      if (row.tone) tr.dataset.tone = row.tone;

      const tdOrder = document.createElement("td");
      const idStrong = el("strong", row.orderId, "schedule-order-id");
      const prioTag = el("span", PRIORITY_LABELS[row.priority] ?? row.priority, `priority-tag ${row.priority}`);
      const massMeta = el("small", fmtKg(row.massKg), "schedule-sub");
      tdOrder.append(idStrong, document.createTextNode(" "), prioTag, document.createElement("br"), massMeta);

      const tdRoute = document.createElement("td");
      tdRoute.append(
        el("span", `${row.pickupCode} → ${row.goalCode}`, "schedule-route-text"),
        document.createElement("br"),
        el("small", `Nhận lúc ${fmtSec(row.releaseS)}`, "schedule-sub"),
      );

      const tdUav = document.createElement("td");
      if (row.uavId) {
        const uavBtn = el("button", row.uavId, "schedule-uav-link");
        uavBtn.type = "button";
        uavBtn.onclick = () => onFocusUav?.(row.uavId);
        tdUav.append(uavBtn);
        if (row.stopIndex != null) {
          tdUav.append(document.createElement("br"), el("small", `Chặng #${row.stopIndex}`, "schedule-sub"));
        }
      } else {
        tdUav.append(el("span", "Chưa gán", "schedule-sub"));
      }

      const tdPhase = document.createElement("td");
      tdPhase.append(el("span", row.phaseLabel, `phase-tag ${row.phase}`));

      const tdTiming = document.createElement("td");
      const bar = el("div", null, "schedule-progress");
      const fill = el("div", null, "schedule-progress-fill");
      fill.style.width = `${row.progressPct}%`;
      bar.append(fill);
      const timingPrimary = row.deliveredAt != null
        ? `Giao ${fmtSec(row.deliveredAt)} · Hạn ${fmtSec(row.deadlineS)}`
        : Number.isFinite(row.etaS)
          ? `ETA ${fmtSec(row.etaS)} · Hạn ${fmtSec(row.deadlineS)}`
          : `Hạn ${fmtSec(row.deadlineS)}`;
      const timingSub = el("small", `${timingPrimary} · ${fmtSlack(row.slackS)}`, "schedule-sub");
      tdTiming.append(bar, timingSub);

      const tdAction = document.createElement("td");
      if (row.tags.length) {
        const tagWrap = el("div", null, "schedule-tags");
        for (const tag of row.tags) {
          tagWrap.append(el("span", tag, "schedule-tag"));
        }
        tdAction.append(tagWrap);
      }
      if (row.note) {
        tdAction.append(el("small", row.note, "schedule-note"));
      }
      if (showRouteAction && row.hasRoute && onShowRoute) {
        const routeBtn = el("button", "Xem tuyến", "schedule-route-btn");
        routeBtn.type = "button";
        routeBtn.onclick = () => onShowRoute(row.orderId);
        tdAction.append(routeBtn);
      }
      if (!row.tags.length && !row.note && !(showRouteAction && row.hasRoute && onShowRoute)) {
        tdAction.append(el("span", "—", "schedule-sub"));
      }

      tr.append(tdOrder, tdRoute, tdUav, tdPhase, tdTiming, tdAction);
      return tr;
    }));
  }

  return {
    render(snapshot, config, events = [], connected = true) {
      lastSnapshot = snapshot;
      lastConfig = config;
      lastEvents = events;
      lastConnected = connected;
      redraw();
    },
    expandAndScroll() {
      if (collapsed) {
        collapsed = false;
        body.hidden = false;
        toggleBtn.textContent = "Thu gọn";
        toggleBtn.setAttribute("aria-expanded", "true");
        redraw();
      }
      container.scrollIntoView({ behavior: "smooth", block: "start" });
    },
  };
}
