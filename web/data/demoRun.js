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
      segments.push([t, end, path[j - 1], path[j], "transit"]);
      t = end;
    }
    segments.push([t, t + 5, path.at(-1), path.at(-1), "delivery"]);
    return { uav_id: `UAV-0${i + 1}`, delay_s: i === 3 ? 70 : i * 4, segments };
  });
  const duration = Math.max(...plans.map((p) => p.segments.at(-1)[1]));
  const telemetry = [];
  const sampleTimes = Array.from({ length: Math.ceil(duration) }, (_, i) => i);
  sampleTimes.push(duration);
  for (const p of plans)
    for (const t of sampleTimes) {
      const s =
        p.segments.find((s) => t >= s[0] && t < s[1]) ?? p.segments.at(-1);
      const f = Math.max(0, Math.min(1, (t - s[0]) / (s[1] - s[0])));
      const [x, y, z] = s[2].map((v, k) => v + (s[3][k] - v) * f);
      telemetry.push({
        uav_id: p.uav_id,
        time_s: t,
        x,
        y,
        z,
        status: t >= p.segments.at(-1)[1] ? "completed" : s[4],
      });
    }
  return {
    preview: true,
    run_id: "campus-preview",
    scenario: {
      name: "Illustrative campus",
      origin: { lon_lat_height: [105.803, 21.028, 0] },
      obstacles,
      nodes: {},
      edges: [],
      missions: plans.map((p, i) => ({
        uav_id: p.uav_id,
        start: "Operations",
        goal: ["Research Center", "Dormitory", "Library", "East hub"][i],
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
  };
}
