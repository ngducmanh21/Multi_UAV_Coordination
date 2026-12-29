import { batteryPercent, vehicleStatus } from "./liveMetrics.js";

const ACTIVE_PHASES = new Set(["to_pickup", "pickup", "in_flight", "receipt"]);
const DONE_PHASES = new Set(["confirmed"]);
const ISSUE_PHASES = new Set(["failed", "expired", "canceled"]);
const PRIORITY_RANK = { urgent: 0, important: 1, normal: 2 };
const GROUP_RANK = { active: 0, queued: 1, issue: 2, done: 3 };
const PROGRESS_BY_PHASE = {
  accepted: 5,
  checked: 10,
  approval: 12,
  queued: 15,
  approved: 20,
  to_pickup: 40,
  pickup: 58,
  in_flight: 80,
  receipt: 92,
  confirmed: 100,
  failed: 0,
  expired: 0,
  canceled: 0,
};

export const PHASE_LABELS = {
  accepted: "Tiếp nhận",
  checked: "Kiểm tra kiện",
  approval: "Chờ điều phối",
  queued: "Chờ điều phối",
  approved: "Đã duyệt",
  to_pickup: "Đi lấy kiện",
  pickup: "Đang lấy kiện",
  in_flight: "Đang giao",
  receipt: "Chờ biên nhận",
  confirmed: "Đã giao",
  failed: "Thất bại",
  expired: "Quá hạn",
  canceled: "Đã hủy",
};

export const PRIORITY_LABELS = {
  urgent: "Khẩn cấp",
  important: "Quan trọng",
  normal: "Bình thường",
};

export function orderGroup(phase) {
  if (ACTIVE_PHASES.has(phase)) return "active";
  if (DONE_PHASES.has(phase)) return "done";
  if (ISSUE_PHASES.has(phase)) return "issue";
  return "queued";
}

function collectOrderTags(events) {
  const tagsByOrder = new Map();
  const addTag = (orderId, tag) => {
    if (!orderId) return;
    let set = tagsByOrder.get(orderId);
    if (!set) {
      set = new Set();
      tagsByOrder.set(orderId, set);
    }
    set.add(tag);
  };
  for (const event of events ?? []) {
    const oid = event.order_id;
    if (!oid) continue;
    if (event.payload?.dynamic_insertion) addTag(oid, "Chèn động");
    if (event.event_type === "mission_replanned" || event.payload?.rerouted) addTag(oid, "Đổi tuyến");
    if (event.event_type === "speed_adjusted" || event.payload?.speed_adjusted) addTag(oid, "Giảm tốc");
    if (event.event_type === "energy_feedback") addTag(oid, "Phản hồi pin");
    if (event.event_type === "battery_swapped") addTag(oid, "Đổi pin");
  }
  return tagsByOrder;
}

export function buildScheduleOverview(snapshot, config, events = []) {
  if (!snapshot || !config) {
    return {
      simTime: 0,
      horizonS: 3600,
      dpdptw: { rolling_cycles: 0, energy_feedback_reroutes: 0, speed_adjustments: 0 },
      counts: { total: 0, active: 0, queued: 0, done: 0, issue: 0, onTime: 0, late: 0 },
      lanes: [],
      rows: [],
      uavIds: [],
    };
  }
  const simTime = snapshot.sim_time ?? 0;
  const horizonS = config.horizon_s ?? 3600;
  const pads = config.campus?.pads ?? [];
  const padNames = new Map(pads.map(p => [p.node, p.code]));
  const formatPad = node => node == null ? "—" : padNames.get(node) ?? `Nút ${node}`;
  const orders = snapshot.orders ?? [];
  const ordersById = new Map(orders.map(o => [o.order_id, o]));
  const flows = snapshot.workflow?.orders ?? {};
  const fleetMonitor = snapshot.monitor?.fleet ?? {};
  const tagsByOrder = collectOrderTags(events);
  const stopPosition = new Map();

  const lanes = (snapshot.vehicles ?? []).map(v => {
    const uid = v.uav_id;
    const rawStops = v.route_stops?.length
      ? v.route_stops
      : [
          ...(v.collection_batch?.length
            ? v.collection_batch
            : v.collection ? [v.collection] : []
          ).map(id => ({
            kind: "pickup",
            order_id: id,
            node: flows[id]?.pickup_node,
          })),
          ...(v.cargo ?? []).map(o => ({
            kind: "delivery",
            order_id: o.order_id,
            node: o.goal,
          })),
        ];

    const stops = rawStops.map((st, idx) => {
      const order = ordersById.get(st.order_id);
      const flow = flows[st.order_id] ?? {};
      const etaS = st.kind === "delivery" ? (flow.plan?.eta_s ?? null) : null;
      const deadlineS = order?.deadline_s ?? null;
      if (!stopPosition.has(st.order_id)) {
        stopPosition.set(st.order_id, { uavId: uid, stopIndex: idx + 1 });
      }
      return {
        kind: st.kind,
        orderId: st.order_id,
        node: st.node,
        padCode: formatPad(st.node),
        etaS,
        deadlineS,
        priority: flow.priority ?? "normal",
        massKg: order?.mass_kg ?? null,
      };
    });

    const sample = fleetMonitor[uid] ?? {};
    return {
      uavId: uid,
      status: vehicleStatus(v, snapshot.workflow),
      batteryPct: batteryPercent(v),
      energyWh: v.energy_wh,
      batteryWh: v.battery_wh,
      loadKg: (v.cargo ?? []).reduce((sum, o) => sum + o.mass_kg, 0),
      capacityKg: v.capacity_kg,
      charging: Boolean(v.charging),
      swapping: Boolean(v.swapping),
      swapStation: v.swap_station_id ?? null,
      swapRemainingS: v.swap_remaining ?? 0,
      waitS: sample.wait_s ?? 0,
      planFinishS: sample.plan_finish_s ?? null,
      stops,
      activeOrderCount: new Set(stops.map(s => s.orderId)).size,
    };
  });

  const counts = { total: orders.length, active: 0, queued: 0, done: 0, issue: 0, onTime: 0, late: 0 };

  const rows = orders.map(order => {
    const oid = order.order_id;
    const flow = flows[oid] ?? {};
    const phase = flow.phase ?? (
      order.state === "delivered" ? "confirmed"
      : order.state === "onboard" ? "in_flight" : "queued"
    );
    const group = orderGroup(phase);
    counts[group] += 1;

    const assigned = stopPosition.get(oid);
    const uavId = assigned?.uavId ?? (group === "done" ? order.assigned_uav : flow.plan?.uav_id ?? order.assigned_uav) ?? null;
    const stopIndex = assigned?.stopIndex ?? null;
    const etaS = flow.plan?.eta_s ?? null;
    const deliveredAt = order.delivered_at ?? null;
    const deadlineS = order.deadline_s ?? null;
    const refTime = deliveredAt ?? (group === "active" && Number.isFinite(etaS) ? etaS : simTime);
    const slackS = Number.isFinite(deadlineS) ? deadlineS - refTime : null;

    if (group === "done" && slackS != null) {
      if (slackS >= 0) counts.onTime += 1;
      else counts.late += 1;
    }

    let tone = "";
    if (group === "issue") tone = "critical";
    else if (group === "done") tone = slackS != null && slackS < 0 ? "warning" : "good";
    else if (slackS != null && slackS < 0) tone = "critical";
    else if (slackS != null && slackS <= 120) tone = "warning";
    else if (group === "active") tone = "good";

    const priority = flow.priority ?? "normal";
    return {
      orderId: oid,
      priority,
      massKg: order.mass_kg,
      pickupCode: formatPad(flow.pickup_node),
      goalCode: formatPad(order.goal),
      phase,
      phaseLabel: PHASE_LABELS[phase] ?? phase,
      group,
      uavId,
      stopIndex,
      releaseS: order.release_time_s ?? 0,
      etaS,
      deliveredAt,
      deadlineS,
      slackS,
      tone,
      progressPct: PROGRESS_BY_PHASE[phase] ?? 0,
      tags: [...(tagsByOrder.get(oid) ?? [])],
      note: flow.reason ?? (group === "done" && slackS != null && slackS < 0 ? "Giao trễ hạn" : ""),
      hasRoute: Boolean(flow.plan?.edges?.length),
    };
  });

  rows.sort((a, b) => {
    const g = (GROUP_RANK[a.group] ?? 9) - (GROUP_RANK[b.group] ?? 9);
    if (g !== 0) return g;
    if (a.group === "done") {
      const da = a.deliveredAt ?? 0;
      const db = b.deliveredAt ?? 0;
      if (db !== da) return db - da;
      const p = (PRIORITY_RANK[a.priority] ?? 9) - (PRIORITY_RANK[b.priority] ?? 9);
      if (p !== 0) return p;
    } else {
      const p = (PRIORITY_RANK[a.priority] ?? 9) - (PRIORITY_RANK[b.priority] ?? 9);
      if (p !== 0) return p;
      const d = (a.deadlineS ?? Infinity) - (b.deadlineS ?? Infinity);
      if (d !== 0) return d;
    }
    return a.orderId.localeCompare(b.orderId);
  });

  return {
    simTime,
    horizonS,
    dpdptw: snapshot.monitor?.dpdptw ?? {
      rolling_cycles: 0,
      energy_feedback_reroutes: 0,
      speed_adjustments: 0,
    },
    counts,
    lanes,
    rows,
    uavIds: lanes.map(l => l.uavId),
  };
}

export function filterScheduleRows(rows, { group = "all", uav = "", priority = "", search = "" } = {}) {
  const term = search.trim().toLocaleLowerCase("vi");
  return rows.filter(row => {
    if (group !== "all" && row.group !== group) return false;
    if (uav === "__unassigned__" && row.uavId != null) return false;
    if (uav && uav !== "__unassigned__" && row.uavId !== uav) return false;
    if (priority && row.priority !== priority) return false;
    if (term) {
      const haystack = [
        row.orderId,
        row.pickupCode,
        row.goalCode,
        row.uavId ?? "",
        row.phaseLabel,
        row.note,
        ...row.tags,
      ].join(" ").toLocaleLowerCase("vi");
      if (!haystack.includes(term)) return false;
    }
    return true;
  });
}
