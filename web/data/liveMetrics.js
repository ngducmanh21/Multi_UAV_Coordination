export function liveMetrics(data) {
  const {snapshot, plan_versions: versions = []} = data;
  const m = snapshot.metrics;
  const business = snapshot.business_metrics;
  const flows = Object.values(snapshot.workflow?.orders ?? {});
  const fleet = snapshot.vehicles;
  const pads = new Set(data.config.campus.pads.map(p => p.node));
  const flying = fleet.filter(v => isAirborne(v, pads, data.config.nodes));
  const flyingOrders = new Set(flying.flatMap(v => v.route_stops?.length
    ? v.route_stops.map(s => s.order_id)
    : v.collection_batch?.length ? v.collection_batch
    : v.collection ? [v.collection] : v.cargo.map(order => order.order_id)));
  const batteries = fleet.map(batteryPercent).filter(Number.isFinite);
  const delivered = m.delivered;
  const deliveredOnTime = snapshot.orders.filter(order => order.state === "delivered" &&
    Number.isFinite(order.delivered_at) && order.delivered_at <= order.deadline_s).length;
  const monStations = snapshot.monitor?.battery_stations;
  const wfStations = Object.values(snapshot.workflow?.battery_stations ?? {});
  const wfTotalPacks = wfStations.reduce((sum, st) => sum + (st.packs?.length ?? st.capacity ?? 0), 0);
  const wfReadyPacks = wfStations.reduce(
    (sum, st) => sum + (st.packs?.filter(p => p.ready || p.status === "ready").length ?? 0), 0);
  const wfSwaps = wfStations.reduce((sum, st) => sum + (st.total_swaps ?? 0), 0);
  const hasMonStations = Number.isFinite(monStations?.total_packs) && monStations.total_packs > 0;
  const stationTotalPacks = hasMonStations ? monStations.total_packs : wfTotalPacks;
  const stationReadyPacks = hasMonStations ? (monStations.ready_packs ?? 0) : wfReadyPacks;
  const stationSwaps = hasMonStations ? (monStations.total_swaps ?? 0) : wfSwaps;
  return {
    total: m.total_orders, delivered, confirmed: business?.confirmed ?? delivered,
    queued: flows.length ? flows.filter(o => ["accepted", "checked", "approval", "queued"].includes(o.phase)).length
      : snapshot.orders.filter(o => o.state === "pending").length,
    activeOrders: flows.length ? flows.filter(o => ["to_pickup", "pickup", "in_flight"].includes(o.phase)).length
      : snapshot.orders.filter(o => o.state === "onboard").length,
    flyingOrders: flyingOrders.size,
    onTime: delivered ? deliveredOnTime / delivered : null,
    averageDelivery: business?.avg_delivery_s,
    failed: flows.filter(o => o.phase === "failed").length,
    expired: flows.filter(o => o.phase === "expired").length,
    loaded: business?.loaded_uav_rate,
    minimum: m.minimum_separation_m, violations: m.separation_violation_steps,
    shield: m.intervention_rate, deadlocks: m.deadlock_count,
    plan: snapshot.plan_version,
    replan: data.corridor_replans ?? versions.filter(v => ["open_edge", "close_edge"].includes(v.reason)).length,
    delay: m.replan_ms_mean, energy: m.energy_wh, wait: m.wait_s,
    aircraft: fleet.length, airborne: flying.length,
    charging: fleet.filter(v => v.charging).length,
    swapping: fleet.filter(v => v.swapping).length,
    stationReadyPacks,
    stationTotalPacks,
    stationSwaps,
    averageBattery: batteries.length ? batteries.reduce((total, battery) => total + battery, 0) / batteries.length : null,
    minimumBattery: batteries.length ? Math.min(...batteries) : null,
    closed: snapshot.closed_edges.length,
    incidents: (snapshot.workflow?.incidents ?? []).filter(i => i.resolved_at == null).length,
    alerts: snapshot.monitor?.alerts?.length ?? 0,
  };
}

export function isAirborne(v, pads, nodes) {
  if (!v.edge) return !pads.has(v.node);
  const atGround = [v.node, v.edge.to].some(id => pads.has(id) &&
    nodes[id].every((coordinate, i) => Math.abs(coordinate - v.position[i]) < 1e-6));
  return !atGround;
}
export const batteryPercent = v => v.battery_wh > 0
  ? Math.min(100, Math.max(0, 100 * v.energy_wh / v.battery_wh)) : null;
export const fixed = (value, digits = 1) => Number.isFinite(value) ? value.toFixed(digits) : "—";
export const unit = (value, suffix, digits = 1) => Number.isFinite(value) ? `${fixed(value, digits)} ${suffix}` : "—";
export const percent = (value, digits = 0) => Number.isFinite(value) ? `${fixed(value, digits)}%` : "—";
export const rate = (value, digits = 0) => Number.isFinite(value) ? percent(value * 100, digits) : "—";
export const onTimeTone = value => value == null ? "" : value >= 0.95 ? "good" : value >= 0.8 ? "warning" : "critical";

export function vehicleStatus(v, workflow) {
  if (workflow?.fleet?.[v.uav_id]?.maintenance) return "Bảo trì";
  const incidents = workflow?.incidents?.filter(i => i.resolved_at == null) ?? [];
  if (incidents.some(i => i.uav_id === v.uav_id && i.kind === "offline")) return "Mất kết nối";
  if (incidents.some(i => i.uav_id === v.uav_id && i.kind === "battery")) return "Pin thấp";
  if (v.swapping) return "Đổi pin";
  if (v.charging) return "Đang sạc";
  if (v.collection) return v.state === "pickup" ? "Đang lấy kiện" : "Đi lấy kiện";
  if (v.cargo.length) return "Đang giao";
  if (v.node !== v.home || v.edge || v.target || v.service) return "Về hub";
  return "Sẵn sàng";
}

export function vehicleOrder(snapshot, v) {
  const id = v.route_stops?.[0]?.order_id ?? v.collection ?? v.cargo[0]?.order_id;
  const order = snapshot.orders.find(o => o.order_id === id);
  const flow = snapshot.workflow?.orders?.[id];
  return {id, order, flow, load: v.cargo.reduce((total, o) => total + o.mass_kg, 0)};
}
