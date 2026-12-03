import { demoContract } from "./contracts.js";
/** Deterministic UI preview only; not output of the coordination solver. */
export function createDemoRun() {
  const paths = [
    [
      [0, 0, 32],
      [0, 60, 32],
      [100, 60, 32],
      [160, 110, 32],
    ],
    [
      [0, -15, 35],
      [0, -110, 35],
      [-95, -110, 35],
      [-160, -65, 35],
    ],
    [
      [-15, 0, 38],
      [-110, 0, 38],
      [-110, 100, 38],
      [-175, 140, 38],
    ],
    [
      [20, -15, 30],
      [85, -15, 30],
    ],
  ];
  const names = [
    "Lecture Hall A",
    "Research Center",
    "Student Center",
    "Library",
    "Dormitory",
    "Innovation Lab",
  ];
  const boxes = [
    [-105, 45, 65, 45, 32],
    [75, 105, 65, 45, 38],
    [90, -100, 65, 50, 30],
    [-185, 95, 45, 65, 26],
    [-135, -110, 70, 45, 32],
    [175, 10, 45, 65, 24],
  ];
  const obstacles = boxes.map(([x, y, w, d, h], i) => ({
    id: names[i],
    min: [x - w / 2, y - d / 2, 0],
    max: [x + w / 2, y + d / 2, h],
  }));
  const nodes = {},
    edges = [],
    node_metadata = {};
  const destinations = ["Research Center", "Dormitory", "Library", "East hub"];
  const routes = paths.map((path, i) =>
    path.map((position, j) => {
      const id = `uav-${i + 1}-node-${j}`;
      nodes[id] = position;
      node_metadata[id] = {
        name:
          j === 0
            ? "Operations"
            : j === path.length - 1
              ? destinations[i]
              : `Corridor ${i + 1}.${j}`,
        kind:
          j === 0 ? "pickup" : j === path.length - 1 ? "delivery" : "junction",
      };
      if (j) edges.push([`uav-${i + 1}-node-${j - 1}`, id]);
      return id;
    }),
  );
  const plans = paths.map((path, i) => {
    let t = i === 3 ? 70 : i * 4;
    const segments =
      t > 0
        ? [
            [0, t, path[0], path[0], "waiting"],
            [t, t + 4, path[0], path[0], "pickup"],
          ]
        : [[0, 4, path[0], path[0], "pickup"]];
    t += 4;
    for (let j = 1; j < path.length; j++) {
      let end =
        t + Math.hypot(...path[j].map((v, k) => v - path[j - 1][k])) / 4;
      segments.push([t, end, path[j - 1], path[j], "flying"]);
      t = end;
    }
    segments.push([t, t + 5, path.at(-1), path.at(-1), "delivery"]);
    return {
      route_node_ids: routes[i],
      uav_id: `UAV-0${i + 1}`,
      delay_s: i === 3 ? 70 : i * 4,
      segments,
    };
  });
  const duration = Math.max(...plans.map((p) => p.segments.at(-1)[1]));
  const telemetry = [];
  for (const p of plans) {
    const end = p.segments.at(-1)[1];
    const times = new Set(
      Array.from({ length: Math.floor(end) + 1 }, (_, i) => i),
    );
    p.segments.forEach((s) => times.add(s[0]));
    times.add(end);
    for (const t of [...times].sort((a, b) => a - b)) {
      const s =
        p.segments.find((s) => t >= s[0] && t < s[1]) ?? p.segments.at(-1);
      const f = Math.max(0, Math.min(1, (t - s[0]) / (s[1] - s[0])));
      const [x, y, z] = s[2].map((v, k) => v + (s[3][k] - v) * f);
      telemetry.push({
        run_id: "campus-preview",
        uav_id: p.uav_id,
        time_s: t,
        x,
        y,
        z,
        status: t >= p.segments.at(-1)[1] ? "completed" : s[4],
      });
    }
  }
  telemetry.sort(
    (a, b) => a.time_s - b.time_s || a.uav_id.localeCompare(b.uav_id),
  );
  return demoContract({
    preview: true,
    run_id: "campus-preview",
    scenario: {
      name: "Illustrative campus",
      origin: { lon_lat_height: [105.803, 21.028, 0] },
      obstacles,
      nodes,
      node_metadata,
      edges,
      missions: plans.map((p, i) => ({
        uav_id: p.uav_id,
        start: routes[i][0],
        goal: routes[i].at(-1),
        speed_mps: 4,
      })),
    },
    plans,
    telemetry,
    metrics: {
      duration_s: duration,
      minimum_separation_m: null,
      total_delay_s: plans.reduce((sum, plan) => sum + plan.delay_s, 0),
    },
  });
}
