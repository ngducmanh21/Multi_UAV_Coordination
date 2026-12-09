/** Presentation-only values for the explicitly marked demo; never solver telemetry. */
export const demoFleet = [
  {
    order: "ORD-1045",
    cargo: "Lab supplies",
    weight: "2.5 kg",
    battery: 91,
    pilot: "Autonomous · A1",
    recipient: "Research team",
    zone: "B3",
    signal: 98,
  },
  {
    order: "ORD-1046",
    cargo: "Student parcel",
    weight: "1.2 kg",
    battery: 82,
    pilot: "Autonomous · A2",
    recipient: "Residence desk",
    zone: "D2",
    signal: 96,
  },
  {
    order: "ORD-1047",
    cargo: "Library books",
    weight: "1.8 kg",
    battery: 88,
    pilot: "Autonomous · A3",
    recipient: "Library reception",
    zone: "A1",
    signal: 99,
  },
  {
    order: "ORD-1048",
    cargo: "Medical kit",
    weight: "0.8 kg",
    battery: 100,
    pilot: "Autonomous · A4",
    recipient: "Campus clinic",
    zone: "E1",
    signal: 100,
  },
];
export function flightState(run, plan, t) {
  if(run.online) {
    const data=run.online,v=data.config.fleet.find(v=>v.uav_id===plan.uav_id);
    const rows=data.telemetry.filter(r=>r.uav_id===v.uav_id && r.time_s<=t),row=rows.at(-1);
    const st=data.vehicle_state.filter(r=>r.uav_id===v.uav_id && r.time_s<=t).at(-1);
    const lastSegment=plan.segments.at(-1);
    const segment=plan.segments.find(s=>t>=s[0]&&t<s[1])
      ?? (run.live && row && t===lastSegment?.[1] && t===row.time_s ? lastSegment : null);
    const assigned=data.assignments.filter(a=>a.uav_id===v.uav_id && a.time_s<=t);
    const delivered=assigned.filter(a=>data.snapshot.orders.find(o=>o.order_id===a.order_id)?.delivered_at!==null && data.snapshot.orders.find(o=>o.order_id===a.order_id)?.delivered_at<=t).length;
    const moving=segment ? segment[2].some((x,i)=>x!==segment[3][i]) : false;
    const position=row?[row.x,row.y,row.z]:run.scenario.nodes[v.home];
    const pads=data.config.campus?.pads;
    const airborne=row && pads ? !pads.some(pad =>
      data.config.nodes[pad.node].every((coordinate,i)=>Math.abs(coordinate-position[i])<1e-6)
    ) : moving;
    const labels={idle:'Đậu tại bãi',pickup:'Lấy hàng',delivery:'Giao hàng',flying:'Đang bay',returning:'Về bãi',waiting:'Chờ hành lang'};
    return {meta:null,end:run.metrics.duration_s,moving,airborne,waiting:st?.state==='waiting',complete:!run.live && data.snapshot.status==='completed' && t>=run.metrics.duration_s,
      status:labels[st?.state ?? row?.status]??row?.status??'Chờ dữ liệu',progress:assigned.length?Math.round(delivered/assigned.length*100):0,
      position,speed:moving?Math.hypot(...segment[3].map((x,i)=>x-segment[2][i]))/(segment[1]-segment[0]):0,
      battery:st?Math.round(st.energy_wh/v.battery_wh*100):null,remaining:Math.max(0,Math.ceil(run.metrics.duration_s-t)),stage:row?.status==='delivery'?2:moving?1:0};
  }
  const i = run.plans.indexOf(plan),
    meta = run.preview ? demoFleet[i % 4] : null;
  const end = plan.segments.at(-1)[1],
    segment = plan.segments.find((s) => t >= s[0] && t < s[1]);
  const moving = !!segment && segment[2].some((v, k) => v !== segment[3][k]);
  const pickupStart = plan.pickup_start_s ?? plan.delay_s;
  const waiting = t < pickupStart,
    complete = t >= end - 1e-6;
  const status = complete
    ? "Delivered"
    : waiting
      ? "Queued"
      : moving
        ? "Delivering"
        : segment?.[4] === "delivery"
          ? "Arriving"
          : "Picking up";
  const progress = waiting
    ? 0
    : complete
      ? 100
      : Math.max(
          0,
          Math.min(
            99,
            Math.floor(((t - pickupStart) / (end - pickupStart)) * 100),
          ),
        );
  const ratio = segment
    ? Math.max(0, Math.min(1, (t - segment[0]) / (segment[1] - segment[0])))
    : 1;
  const position = segment
    ? segment[2].map((v, k) => v + (segment[3][k] - v) * ratio)
    : plan.segments.at(-1)[3];
  return {
    meta,
    end,
    moving,
    waiting,
    complete,
    status,
    progress,
    position,
    speed: moving
      ? Math.hypot(...segment[3].map((v, k) => v - segment[2][k])) /
        (segment[1] - segment[0])
      : 0,
    battery: meta
      ? Math.max(
          20,
          Math.round(
            meta.battery - Math.max(0, Math.min(t, end) - plan.delay_s) * 0.075,
          ),
        )
      : null,
    remaining: complete ? 0 : Math.max(0, Math.ceil(end - t)),
    stage: complete ? 3 : segment?.[4] === "delivery" ? 2 : moving ? 1 : 0,
  };
}
