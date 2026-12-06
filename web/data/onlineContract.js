export function validateOnlineReplay(data) {
  const fail = () => {
    throw new Error("File replay v3 không hợp lệ hoặc thiếu dữ liệu đồng bộ.");
  };
  if (
    data?.schema_version !== "3.0" ||
    typeof data.run_id !== "string" ||
    !data.snapshot?.scenario?.nodes
  )
    fail();
  for (const key of [
    "telemetry",
    "vehicle_state",
    "events",
    "assignments",
    "plan_versions",
    "policy_decisions",
  ])
    if (!Array.isArray(data[key])) fail();
  if (
    !Array.isArray(data.snapshot.orders) ||
    !Array.isArray(data.snapshot.scenario.fleet)
  )
    fail();
  const ids = new Set(data.snapshot.scenario.fleet.map((v) => v.uav_id));
  if (!ids.size || ids.size !== data.snapshot.scenario.fleet.length) fail();
  const samples = new Set(),
    states = new Set(),
    last = new Map();
  for (const sample of data.telemetry) {
    const key = `${sample.uav_id}/${sample.time_s}`;
    if (
      !ids.has(sample.uav_id) ||
      sample.run_id !== data.run_id ||
      samples.has(key) ||
      ![sample.time_s, sample.x, sample.y, sample.z].every(Number.isFinite) ||
      sample.time_s < 0 ||
      sample.time_s <= (last.get(sample.uav_id) ?? -1)
    )
      fail();
    samples.add(key);
    last.set(sample.uav_id, sample.time_s);
  }
  for (const state of data.vehicle_state) {
    const key = `${state.uav_id}/${state.time_s}`;
    if (
      !samples.has(key) ||
      states.has(key) ||
      ![state.energy_wh, state.load_kg].every(Number.isFinite) ||
      !Array.isArray(state.cargo)
    )
      fail();
    states.add(key);
  }
  if (
    states.size !== samples.size ||
    [...ids].some((id) => !states.has(`${id}/0`))
  )
    fail();
  for (const order of data.snapshot.orders)
    if (
      ![order.mass_kg, order.deadline_s, order.release_time_s].every(
        Number.isFinite,
      )
    )
      fail();
  for (const point of Object.values(data.snapshot.scenario.nodes))
    if (
      !Array.isArray(point) ||
      point.length !== 3 ||
      !point.every(Number.isFinite)
    )
      fail();
  return data;
}
