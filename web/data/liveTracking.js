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

export function fleetRoutePlans(snapshot) {
  const workflowOrders = snapshot?.workflow?.orders ?? {};
  const allFlows = Object.values(workflowOrders);
  const routes = [];
  (snapshot?.vehicles ?? []).forEach((v, colorIndex) => {
    const candidates = [
      ...(v.route_stops ?? []).map(s => s.order_id),
      ...(v.collection_batch ?? []),
      v.collection,
      ...(v.cargo ?? []).map(c => c.order_id),
    ].filter(Boolean);
    let orderId = null;
    let planId = "";
    let edges = [];
    for (const candidate of candidates) {
      const plan = workflowOrders[candidate]?.plan;
      if (plan?.edges?.length) {
        orderId = candidate;
        planId = plan.id ?? "";
        edges = plan.edges;
        break;
      }
    }
    const returningOrMoving = Boolean(v.edge)
      || Boolean(v.target && v.target !== v.node)
      || Boolean(v.node && v.home && v.node !== v.home);
    if (!edges.length && returningOrMoving) {
      let bestFlow = null;
      let bestScore = -Infinity;
      for (const flow of allFlows) {
        if (flow?.plan?.uav_id !== v.uav_id || !flow.plan.edges?.length) continue;
        const score = flow.plan.updated_at ?? flow.plan.eta_s ?? 0;
        if (score >= bestScore) {
          bestScore = score;
          bestFlow = flow;
        }
      }
      if (bestFlow) {
        const planEdges = bestFlow.plan.edges;
        let idx = planEdges.findIndex(e => e[0] === v.node && (!v.edge?.to || e[1] === v.edge.to));
        if (idx < 0) idx = planEdges.findIndex(e => e[0] === v.node);
        if (idx >= 0) {
          orderId = bestFlow.order_id ?? bestFlow.id ?? null;
          planId = bestFlow.plan.id ?? "";
          edges = planEdges.slice(idx);
        }
      }
      if (!edges.length && v.edge?.to) {
        edges = [[v.node, v.edge.to]];
      }
    }
    if (edges.length) {
      routes.push({
        uavId: v.uav_id,
        colorIndex,
        orderId,
        planId,
        edges,
      });
    }
  });
  return routes;
}
