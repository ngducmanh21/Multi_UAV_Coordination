import { liveMetrics, onTimeTone, percent, rate, unit } from "../data/liveMetrics.js";

const $ = id => document.getElementById(id);
const fraction = (count, total) => `${count}/${total}`;
const separation = m => unit(m.minimum, "m", 2);
const replanDelay = m => m.replan ? unit(m.delay, "ms") : "—";

function setText(element, value) {
  if (element.textContent !== String(value)) element.textContent = value;
}

export function bindMetricsHud(data) {
  const bar = $("live-metrics");
  const toggle = $("metrics-toggle");
  let expanded = true;
  toggle.onclick = () => {
    expanded = !expanded;
    bar.classList.toggle("collapsed", !expanded);
    toggle.setAttribute("aria-expanded", String(expanded));
    toggle.title = expanded ? "Thu gọn chỉ số" : "Mở rộng chỉ số";
    toggle.setAttribute("aria-label", toggle.title);
    toggle.textContent = expanded ? "−" : "+";
  };

  function update(isConnected) {
    const m = liveMetrics(data());
    const cells = bar.querySelectorAll("[data-hud]");
    const values = [
      [fraction(m.delivered, m.total), `${m.flyingOrders} đang bay · ${m.queued} chờ`],
      [rate(m.onTime), "Trong số đơn đã giao", onTimeTone(m.onTime)],
      [separation(m), `${m.violations} bước vi phạm`, m.violations ? "critical" : ""],
      [fraction(m.airborne, m.aircraft) + " đang bay",
        `Pin TB ${percent(m.averageBattery)} · ${m.swapping ? `${m.swapping} đổi pin` : `${m.charging} sạc`}`],
      [unit(m.energy, "Wh", 2),
        m.stationTotalPacks
          ? `Trạm ${m.stationReadyPacks}/${m.stationTotalPacks} pin sẵn · ${m.stationSwaps} lượt đổi`
          : `Chờ ${m.wait} s · Shield ${rate(m.shield, 2)}`,
        m.stationTotalPacks && m.stationReadyPacks < Math.ceil(m.stationTotalPacks * 0.5) ? "warning" : ""],
      [`${m.incidents} sự cố · ${m.closed} đoạn đóng`, m.alerts ? `${m.alerts} cảnh báo · Mở System` : "Mở System ↗",
        m.incidents || m.closed ? "warning" : ""],
    ];
    cells.forEach((cell, i) => {
      const [value, detail, tone] = values[i];
      setText(cell.querySelector("strong"), value);
      setText(cell.querySelector("small"), detail);
      cell.dataset.tone = tone ?? "";
    });
    bar.dataset.status = isConnected ? "live" : "offline";
    $("metrics-source").textContent = isConnected ? "Chỉ số live" : "Dữ liệu cuối";
  }
  bar.hidden = false;
  update(true);
  return update;
}

const groups = [
  ["Đơn hàng", [
    ["Thời gian giao TB", m => unit(m.averageDelivery, "s")],
    ["Lỗi / quá hạn", m => `${m.failed} / ${m.expired}`],
    ["Tỷ lệ mang tải", m => rate(m.loaded)],
  ]],
  ["Điều phối & an toàn", [
    ["Phiên bản kế hoạch", m => m.plan],
    ["Độ trễ tính lại tuyến TB", replanDelay],
    ["Bế tắc", m => m.deadlocks],
    ["Can thiệp Shield", m => rate(m.shield, 2)],
    ["Khoảng cách nhỏ nhất", separation],
    ["Bước vi phạm", m => m.violations],
  ]],
  ["Năng lượng & đội bay", [
    ["Pin thấp nhất", m => percent(m.minimumBattery)],
    ["Tổng năng lượng", m => unit(m.energy, "Wh", 2)],
    ["Pin sẵn tại trạm", m => m.stationTotalPacks ? `${m.stationReadyPacks}/${m.stationTotalPacks}` : "—"],
    ["Lượt đổi pin", m => m.stationSwaps],
    ["Đoạn hành lang đóng", m => m.closed],
  ]],
];

export function bindMetricTables(target) {
  const values = [];
  for (const [title, metrics] of groups) {
    const section = document.createElement("section");
    const heading = document.createElement("h3");
    const rows = document.createElement("dl");
    heading.textContent = title;
    for (const [name, format] of metrics) {
      const term = document.createElement("dt");
      const value = document.createElement("dd");
      term.textContent = name;
      rows.append(term, value);
      values.push([value, format]);
    }
    section.append(heading, rows);
    target.append(section);
  }
  return metric => values.forEach(([node, format]) => setText(node, format(metric)));
}

export const systemMetricGroups = [
  ["Vận hành", [
    ["Đã giao / xác nhận", m => fraction(m.delivered, m.confirmed),
      m => `Tổng số đơn: ${m.total}`],
    ["Chờ xử lý", m => m.queued, m => `${m.activeOrders} đang thực hiện`],
    ["Đúng hạn", m => rate(m.onTime), () => "Trong số đơn đã giao", m => onTimeTone(m.onTime)],
    ["Thời gian giao TB", m => unit(m.averageDelivery, "s")],
    ["Lỗi / quá hạn", m => `${m.failed} / ${m.expired}`],
  ]],
  ["Kỹ thuật & an toàn", [
    ["Khoảng cách nhỏ nhất", separation],
    ["Bước vi phạm", m => m.violations, null, m => m.violations ? "critical" : "good"],
    ["Can thiệp Shield", m => rate(m.shield, 2)],
    ["Năng lượng & chờ", m => unit(m.energy, "Wh", 2), m => `Chờ cộng dồn ${m.wait} s`],
    ["Trạm đổi pin", m => m.stationTotalPacks ? `${m.stationReadyPacks}/${m.stationTotalPacks} sẵn` : "—",
      m => `${m.stationSwaps} lượt đổi · ${m.swapping} UAV đang đổi`,
      m => m.stationTotalPacks && m.stationReadyPacks < Math.ceil(m.stationTotalPacks * 0.5) ? "warning" : "good"],
    ["Tính lại tuyến do hành lang", m => `${m.replan} lần`, m => `Kế hoạch #${m.plan} · TB ${replanDelay(m)}`],
  ]],
];
