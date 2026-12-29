import { buildBatteryStationsView, filterBatteryStations } from "../data/batteryStationsModel.js";

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

const FILTER_OPTIONS = [
  ["all", "Tất cả trạm"],
  ["hub", "Trạm chính"],
  ["field", "Điểm giao"],
  ["active", "Đang đổi / sạc"],
  ["low", "Pin sẵn ít"],
];

const PACK_STATUS_LABELS = {
  ready: "Sẵn sàng",
  charging: "Đang sạc",
  low: "Pin thấp",
};

export function bindBatteryStationsPanel(container, { onLocateNode } = {}) {
  if (!container) return { render() {}, expandAndScroll() {} };

  let collapsed = false;
  let filter = "all";
  let search = "";
  let lastSnapshot = null;
  let lastConfig = null;
  let signature = "";

  container.replaceChildren();

  const header = el("div", null, "stations-head");
  const titleWrap = el("div", null, "stations-title-wrap");
  const title = el("h2", "Trạm đổi pin & Tình trạng pin");
  title.id = "battery-stations-title";
  const meta = el("span", "Đang chờ dữ liệu trạm đổi pin...", "stations-meta");
  titleWrap.append(title, meta);

  const headActions = el("div", null, "stations-head-actions");
  const summaryBadge = el("span", "0/0 pin sẵn sàng", "stations-summary-badge");
  const toggleBtn = el("button", "Thu gọn", "stations-toggle");
  toggleBtn.type = "button";
  toggleBtn.setAttribute("aria-expanded", "true");
  headActions.append(summaryBadge, toggleBtn);
  header.append(titleWrap, headActions);

  const body = el("div", null, "stations-body");

  const kpiRow = el("div", null, "stations-kpis");
  const kpiItems = [
    ["Pin sẵn sàng", "0/0", "Đủ ≥ 85% để đổi ngay", "good"],
    ["Đang sạc lại", "0", "Pin vừa rút từ UAV", "charging"],
    ["Tổng lượt đổi", "0", "Hub + các điểm giao", "swaps"],
    ["Đang đổi live", "0", "Thao tác ~10 s/lượt", "active"],
  ];
  const kpiNodes = kpiItems.map(([label, val, hint, tone]) => {
    const card = el("div", null, "stations-kpi");
    card.dataset.tone = tone;
    const l = el("span", label);
    const v = el("strong", val);
    const h = el("small", hint);
    card.append(l, v, h);
    kpiRow.append(card);
    return { v, h };
  });

  const controls = el("div", null, "stations-controls");
  const filterGroup = el("div", null, "stations-filters");
  filterGroup.setAttribute("role", "group");
  filterGroup.setAttribute("aria-label", "Lọc trạm đổi pin");
  const filterBtns = FILTER_OPTIONS.map(([key, label]) => {
    const btn = el("button", label);
    btn.type = "button";
    btn.dataset.stationFilter = key;
    btn.setAttribute("aria-pressed", String(key === filter));
    btn.onclick = () => {
      filter = key;
      for (const b of filterBtns) b.setAttribute("aria-pressed", String(b.dataset.stationFilter === filter));
      renderNow(true);
    };
    filterGroup.append(btn);
    return btn;
  });

  const searchInput = document.createElement("input");
  searchInput.type = "search";
  searchInput.className = "stations-search";
  searchInput.placeholder = "Tìm điểm trạm (VD: P-A1, Thư viện...)";
  searchInput.setAttribute("aria-label", "Tìm trạm đổi pin");
  searchInput.oninput = () => {
    search = searchInput.value;
    renderNow(true);
  };
  controls.append(filterGroup, searchInput);

  const grid = el("div", null, "stations-grid");
  const emptyNote = el("p", "Không có trạm đổi pin khớp bộ lọc.", "stations-empty");
  emptyNote.hidden = true;

  body.append(kpiRow, controls, grid, emptyNote);
  container.append(header, body);

  toggleBtn.onclick = () => {
    collapsed = !collapsed;
    body.hidden = collapsed;
    toggleBtn.textContent = collapsed ? "Mở rộng" : "Thu gọn";
    toggleBtn.setAttribute("aria-expanded", String(!collapsed));
  };

  function renderStationCard(station) {
    const card = el("article", null, "station-card");
    card.dataset.role = station.role;
    card.dataset.tone = station.tone;

    const top = el("div", null, "station-card-head");
    const nameBlock = el("div", null, "station-name-block");
    const codeRow = el("div", null, "station-code-row");
    const code = el("strong", station.padCode, "station-code");
    const roleTag = el("span", station.role === "hub" ? "Trạm chính" : "Điểm giao", "station-role-tag");
    codeRow.append(code, roleTag);
    const name = el("small", station.name, "station-name");
    nameBlock.append(codeRow, name);

    const readyPill = el("span", `${station.readyCount}/${station.capacity} sẵn`, "station-ready-pill");
    top.append(nameBlock, readyPill);
    card.append(top);

    const stats = el("div", null, "station-stats");
    stats.append(
      el("span", `TB ${station.avgPct}%`),
      el("span", `Đã đổi ${station.totalSwaps} lượt`),
      el("span", station.lastSwapS != null ? `Gần nhất t=${station.lastSwapS} s` : "Chưa đổi"),
    );
    card.append(stats);

    if (station.activeSwaps.length) {
      for (const act of station.activeSwaps) {
        const liveBanner = el(
          "div",
          `${act.uav_id} đang đổi pin tại điểm · còn ${act.remaining_s} s`,
          "station-live-banner",
        );
        card.append(liveBanner);
      }
    }

    const packsWrap = el("div", null, "station-packs");
    for (const pack of station.packs) {
      const packRow = el("div", null, "pack-cell");
      packRow.dataset.status = pack.status;
      packRow.title = `${pack.packId}: ${pack.energyWh.toFixed(1)}/${pack.batteryWh.toFixed(0)} Wh (${PACK_STATUS_LABELS[pack.status] ?? pack.status})`
        + (pack.lastUav ? ` · gần nhất: ${pack.lastUav}` : "");
      const packHead = el("div", null, "pack-head");
      const shortId = pack.packId.split("-").at(-1);
      packHead.append(el("span", shortId, "pack-id"), el("strong", `${pack.pct}%`, "pack-pct"));
      const bar = el("div", null, "pack-bar");
      const fill = el("div", null, "pack-fill");
      fill.style.width = `${Math.max(4, pack.pct)}%`;
      bar.append(fill);
      const packFoot = el("div", null, "pack-foot");
      packFoot.textContent = `${pack.energyWh.toFixed(1)} Wh`;
      if (pack.lastUav && pack.status !== "ready") {
        packFoot.textContent += ` · ${pack.lastUav}`;
      }
      packRow.append(packHead, bar, packFoot);
      packsWrap.append(packRow);
    }
    card.append(packsWrap);

    if (onLocateNode && station.node) {
      const foot = el("div", null, "station-card-foot");
      const locBtn = el("button", "Xem điểm trên 3D", "station-locate-btn");
      locBtn.type = "button";
      locBtn.onclick = () => onLocateNode(station.node);
      foot.append(locBtn);
      card.append(foot);
    }
    return card;
  }

  function renderNow(force = false) {
    if (!lastSnapshot || !lastConfig) return;
    const view = buildBatteryStationsView(lastSnapshot, lastConfig);
    const s = view.summary;
    const stamp = JSON.stringify([
      lastSnapshot.sim_time,
      s.readyPacks,
      s.chargingPacks,
      s.lowPacks,
      s.totalSwaps,
      s.activeSwapCount,
      filter,
      search,
      view.stations.map(st => [st.stationId, st.avgPct, st.totalSwaps, st.activeSwaps.map(a => a.remaining_s)]),
    ]);
    if (!force && stamp === signature) return;
    signature = stamp;

    meta.textContent = `${s.stationCount} điểm trạm · ${s.totalPacks} cục pin · TB toàn mạng ${s.avgPct}%`;
    summaryBadge.textContent = `${s.readyPacks}/${s.totalPacks} pin sẵn · ${s.totalSwaps} lượt đổi`;

    kpiNodes[0].v.textContent = `${s.readyPacks}/${s.totalPacks}`;
    kpiNodes[1].v.textContent = String(s.chargingPacks + s.lowPacks);
    kpiNodes[1].h.textContent = s.lowPacks ? `${s.lowPacks} pin < 30% đang nạp` : "Đang nạp tự động trong khay";
    kpiNodes[2].v.textContent = String(s.totalSwaps);
    kpiNodes[3].v.textContent = String(s.activeSwapCount);

    const visible = filterBatteryStations(view.stations, { filter, search });
    grid.replaceChildren(...visible.map(renderStationCard));
    emptyNote.hidden = visible.length > 0;
  }

  return {
    render(snapshot, config) {
      lastSnapshot = snapshot;
      lastConfig = config;
      renderNow(false);
    },
    expandAndScroll() {
      collapsed = false;
      body.hidden = false;
      toggleBtn.textContent = "Thu gọn";
      toggleBtn.setAttribute("aria-expanded", "true");
      container.scrollIntoView({ behavior: "smooth", block: "start" });
    },
  };
}
