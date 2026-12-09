import { fixed } from "../data/liveMetrics.js";

const ns = "http://www.w3.org/2000/svg";
const signals = {
  battery: {name: "Pin", unit: "%", bounds: [0, 100]},
  energy: {name: "Năng lượng còn", unit: "Wh"},
  altitude: {name: "Độ cao ENU", unit: "m"},
  speed: {name: "Tốc độ ngang", unit: "m/s"},
};

function svg(tag, attrs, text) {
  const node = document.createElementNS(ns, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  if (text != null) node.textContent = text;
  return node;
}

export function telemetryPoints(data, vehicle, signal) {
  const id = vehicle.uav_id;
  const start = Math.max(0, data.snapshot.sim_time - 300);
  if (signal === "battery" || signal === "energy") {
    return data.vehicle_state.filter(row => row.uav_id === id && row.time_s >= start)
      .map(row => [row.time_s, signal === "energy" ? row.energy_wh
        : vehicle.battery_wh > 0 ? row.energy_wh * 100 / vehicle.battery_wh : null])
      .filter(([, value]) => Number.isFinite(value));
  }
  const rows = data.telemetry.filter(row => row.uav_id === id && row.time_s >= start - 1);
  return rows.flatMap((row, index) => {
    if (row.time_s < start) return [];
    if (signal === "altitude") return [[row.time_s, row.z]];
    const last = rows[index - 1];
    const duration = last && row.time_s - last.time_s;
    return duration > 0 ? [[row.time_s, Math.hypot(row.x - last.x, row.y - last.y) / duration]] : [];
  });
}

export function renderTelemetryChart(target, data, vehicle, key) {
  const signal = signals[key];
  const points = telemetryPoints(data, vehicle, key);
  const figure = svg("svg", {viewBox: "0 0 520 158", role: "img",
    "aria-label": `${vehicle.uav_id} · ${signal.name} · ${signal.unit}`});
  target.replaceChildren(figure);
  if (!points.length) {
    figure.append(svg("text", {x: 260, y: 80, "text-anchor": "middle"}, "Đang chờ mẫu đo"));
    return "Chưa có mẫu cho tín hiệu này.";
  }
  const [first] = points[0];
  const [last, latest] = points.at(-1);
  const values = points.map(([, value]) => value);
  const [min, max] = signal.bounds ?? [
    Math.min(0, ...values), key === "energy" ? vehicle.battery_wh : Math.max(1, ...values),
  ];
  const x = time => 51 + (time - first) * 446 / Math.max(1, last - first);
  const y = value => 123 - (value - min) * 106 / Math.max(1, max - min);
  for (const level of [min, (min + max) / 2, max]) {
    figure.append(
      svg("line", {x1: 51, x2: 497, y1: y(level), y2: y(level), class: "telemetry-gridline"}),
      svg("text", {x: 43, y: y(level) + 4, "text-anchor": "end"}, fixed(level, max - min > 20 ? 0 : 1)),
    );
  }
  if (points.length > 1) figure.append(svg("polyline", {
    points: points.map(([time, value]) => `${x(time).toFixed(1)},${y(value).toFixed(1)}`).join(" "),
    class: "telemetry-line",
  }));
  figure.append(
    svg("circle", {cx: x(last), cy: y(latest), r: 4, class: "telemetry-end"}),
    svg("text", {x: 51, y: 145}, `${first} s`),
  );
  if (last > first) figure.append(svg("text", {x: 497, y: 145, "text-anchor": "end"}, `${last} s`));
  return `${fixed(latest, key === "battery" ? 0 : 2)} ${signal.unit} tại t=${last} s · ${points.length} mẫu`;
}
