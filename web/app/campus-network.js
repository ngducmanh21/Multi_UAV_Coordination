/** Local-frame airspace graph. All distances are simulation units, not survey data. */
export function segmentIntersectsBox(a, b, box, margin = 0) {
  let lo = 0,
    hi = 1;
  for (let i = 0; i < 3; i++) {
    const d = b[i] - a[i],
      min = box.min[i] - margin,
      max = box.max[i] + margin;
    if (Math.abs(d) < 1e-9) {
      if (a[i] < min || a[i] > max) return false;
      continue;
    }
    let t0 = (min - a[i]) / d,
      t1 = (max - a[i]) / d;
    if (t0 > t1) [t0, t1] = [t1, t0];
    lo = Math.max(lo, t0);
    hi = Math.min(hi, t1);
    if (lo > hi) return false;
  }
  return true;
}
export function buildNetwork(layout, source) {
  const solids = [
    ...source.obstacles,
    // Treat complete functional blocks as solids, including hollow facades and roofs.
    ...source.buildings,
    ...layout.buildings
      .filter((b) => b.provenance === "simulation-extension")
      .map((b) => ({ ...b, min: b.collision_min, max: b.collision_max })),
    ...layout.obstacles,
  ];
  const restrictions = [...solids, ...layout.no_fly_zones];
  const clear = (a, b) => {
    // Contact with model ground is allowed only along a stand's own vertical shaft.
    const landing = layout.pads.find(p => Math.abs(a[0]-p.position[0])<1e-6 && Math.abs(b[0]-p.position[0])<1e-6 && Math.abs(a[1]-p.position[1])<1e-6 && Math.abs(b[1]-p.position[1])<1e-6 && Math.min(a[2],b[2])>=p.position[2]-1e-6);
    return !restrictions.some(box => {
      if (landing && layout.ground_support_ids?.includes(box.id)) return false;
      return segmentIntersectsBox(a,b,box,layout.clearance_m);
    });
  };
  const nodes = new Map(),
    edges = [],
    adj = new Map();
  const addNode = (id, p, level) => {
    nodes.set(id, { id, p, level });
    adj.set(id, []);
  };
  const link = (a, b, kind = "corridor") => {
    if (!nodes.has(a) || !nodes.has(b)) return;
    const pa = nodes.get(a).p,
      pb = nodes.get(b).p;
    if (!clear(pa, pb)) return;
    const length = Math.hypot(...pa.map((v, i) => v - pb[i]));
    const e = {
      id: `${a}~${b}`,
      a,
      b,
      length,
      duration: length / (Math.abs(pa[2] - pb[2]) > 1 ? 3 : 8),
      kind,
      width: layout.corridor_width_m,
    };
    edges.push(e);
    adj.get(a).push(e);
    adj.get(b).push(e);
  };
  const xs = layout.grid.x,
    ys = layout.grid.y;
  layout.levels.forEach((l, k) => {
    xs.forEach((x, i) =>
      ys.forEach((y, j) => {
        const p = [x, y, l.z];
        if (clear(p, p)) addNode(`${k}:${i}:${j}`, p, k);
      }),
    );
  });
  layout.levels.forEach((l, k) =>
    xs.forEach((x, i) =>
      ys.forEach((y, j) => {
        const id = `${k}:${i}:${j}`;
        link(id, `${k}:${i + 1}:${j}`);
        link(id, `${k}:${i}:${j + 1}`);
        if (i % 3 === 0 && j % 3 === 0)
          link(id, `${k + 1}:${i}:${j}`, "vertical");
      }),
    ),
  );
  const gridNodes = [...nodes.values()];
  for (const pad of layout.pads) {
    addNode(`pad:${pad.id}`, pad.position, -1);
    for (let k = 0; k < layout.levels.length; k++) {
      const z = layout.levels[k].z;
      if (z < pad.position[2]) continue;
      const gate = [pad.position[0], pad.position[1], z];
      if (!clear(pad.position, gate)) continue;
      const candidates = gridNodes
      .filter((n) => n.level === k && clear(gate, n.p))
      .sort(
        (a, b) =>
          Math.hypot(...a.p.map((v, i) => v - gate[i])) -
          Math.hypot(...b.p.map((v, i) => v - gate[i])),
      );
      if (!candidates.length) continue;
      const existing = candidates.find(n=>n.p.every((v,i)=>Math.abs(v-gate[i])<1e-8));
      const id = existing?.id ?? `gate:${pad.id}:${k}`;
      if (!existing) addNode(id, gate, k);
      link(`pad:${pad.id}`, id, "approach");
      if (!existing) for (const n of candidates.slice(0, 4)) link(id, n.id, "access");
      break; // one dedicated approach shaft; upper levels use network interchanges
    }
  }
  return { nodes, edges, adj, clear, restrictions };
}
export function planRoute(network, from, to, closed = new Set(), cruiseZ = null) {
  const start = `pad:${from}`,
    goal = `pad:${to}`;
  if (!network.nodes.has(start) || !network.nodes.has(goal) || start === goal)
    return null;
  const distances = new Map([[start, 0]]),
    previous = new Map(),
    pending = new Set([start]),
    seen = new Set();
  while (pending.size) {
    let at = [...pending].reduce((a, b) =>
      distances.get(a) < distances.get(b) ? a : b,
    );
    pending.delete(at);
    if (at === goal) break;
    seen.add(at);
    for (const e of network.adj.get(at)) {
      if (closed.has(e.id)) continue;
      const next = e.a === at ? e.b : e.a;
      if (seen.has(next) || (next.startsWith("pad:") && next !== goal))
        continue;
      // Prefer the requested cruise level, retaining the real shafts and pad access.
      const offLevel = cruiseZ !== null && e.kind === "corridor" &&
        network.nodes.get(at).p[2] !== cruiseZ;
      const cost = distances.get(at) + e.duration * (offLevel ? 12 : 1);
      if (cost < (distances.get(next) ?? Infinity)) {
        distances.set(next, cost);
        previous.set(next, { at, e });
        pending.add(next);
      }
    }
  }
  if (!previous.has(goal)) return null;
  let ids = [goal],
    legs = [],
    at = goal;
  while (at !== start) {
    const p = previous.get(at);
    legs.unshift(p.e);
    ids.unshift(p.at);
    at = p.at;
  }
  const points = ids.map((id) => network.nodes.get(id).p);
  return {
    ids,
    points,
    legs,
    length: legs.reduce((s, e) => s + e.length, 0),
    duration: legs.reduce((s, e) => s + e.duration, 0),
    maxAltitude: Math.max(...points.map((p) => p[2])),
  };
}
export function routePosition(route, time) {
  if (time >= route.duration)
    return { point: [...route.points.at(-1)], leg: route.legs.length - 1 };
  let remaining = Math.max(0, Math.min(time, route.duration));
  for (let i = 0; i < route.legs.length; i++) {
    const d = route.legs[i].duration;
    if (remaining <= d || i === route.legs.length - 1) {
      const t = Math.min(1, remaining / d);
      return {
        point: route.points[i].map(
          (v, j) => v + (route.points[i + 1][j] - v) * t,
        ),
        leg: i,
      };
    }
    remaining -= d;
  }
}
