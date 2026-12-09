import { isAirborne, vehicleOrder } from "./liveMetrics.js";

export function trackedFleet(snapshot, config) {
  const pads = new Set(config.campus.pads.map(pad => pad.node));
  const alerts = snapshot.monitor?.alerts ?? [];
  const incidents = snapshot.workflow?.incidents.filter(item => item.resolved_at == null) ?? [];
  return snapshot.vehicles.map(vehicle => ({
    vehicle,
    airborne: isAirborne(vehicle, pads, config.nodes),
    alert: alerts.find(item => item.severity === "error" && item.uav_ids.includes(vehicle.uav_id))
      ?? incidents.find(item => item.uav_id === vehicle.uav_id)
      ?? alerts.find(item => item.uav_ids.includes(vehicle.uav_id)),
    ...vehicleOrder(snapshot, vehicle),
  }));
}

export function airspacePaths(edges, nodes, closedEdges = []) {
  const key = (a, b) => JSON.stringify([a, b].sort());
  const closed = new Set(closedEdges.map(([a, b]) => key(a, b)));
  const paths = [];
  let path;
  for (const [a, b] of edges) {
    if (!nodes[a] || !nodes[b] || closed.has(key(a, b))) {
      path = null;
      continue;
    }
    if (path?.at(-1) === a) path.push(b);
    else {
      path = [a, b];
      paths.push(path);
    }
  }
  return paths;
}
