import { validateContract } from "./validateContract.js";
/** The wire contract is v2; existing rendering modules receive a normalized view. */
export function normalizeRun(input) {
  const run = structuredClone(input);
  if (run.schema_version && !["1.0", "2.0"].includes(run.schema_version))
    throw new Error("Unsupported run schema version");
  if (run.schema_version === "2.0") {
    validateContract(run);
    run.preview = run.data_source === "illustrative_demo";
    run.scenario.missions = run.scenario.missions.map((m) => ({
      ...m,
      start:
        run.scenario.node_metadata?.[m.start_node_id]?.name ?? m.start_node_id,
      goal:
        run.scenario.node_metadata?.[m.goal_node_id]?.name ?? m.goal_node_id,
    }));
    run.plans = run.plans.map((p) => ({
      ...p,
      segments: p.segments.map((s) => [
        s.start_time_s,
        s.end_time_s,
        s.start_position,
        s.end_position,
        s.status,
      ]),
    }));
  }
  run.telemetry = run.telemetry.map((r) => ({
    ...r,
    run_id: r.run_id ?? run.run_id,
    status: r.status === "transit" ? "flying" : r.status,
  }));
  return run;
}

export function demoContract(legacy) {
  const run_id = legacy.run_id,
    scenario = legacy.scenario;
  const missions = scenario.missions.map((m, i) => ({
    mission_id: `mission-${i + 1}`,
    uav_id: m.uav_id,
    start_node_id: m.start,
    goal_node_id: m.goal,
    speed_mps: m.speed_mps,
    priority: 1,
    release_time_s: 0,
    deadline_s: null,
    pickup_duration_s: 4,
    delivery_duration_s: 5,
  }));
  const plans = legacy.plans.map((p, i) => ({
    plan_id: `plan-${i + 1}`,
    run_id,
    mission_id: missions[i].mission_id,
    uav_id: p.uav_id,
    route_node_ids: p.route_node_ids,
    pickup_start_s: p.delay_s,
    departure_time_s: p.delay_s + 4,
    completion_time_s: p.segments.at(-1)[1],
    delay_s: p.delay_s,
    delay_reason: p.delay_s ? "illustrative_departure_delay" : null,
    segments: p.segments.map((s, j) => ({
      segment_id: `segment-${j + 1}`,
      start_time_s: s[0],
      end_time_s: s[1],
      start_position: s[2],
      end_position: s[3],
      status: s[4],
    })),
  }));
  const events = [];
  for (const p of plans) {
    let previous;
    for (const row of legacy.telemetry.filter((r) => r.uav_id === p.uav_id)) {
      if (row.status !== previous)
        events.push({
          event_id: `event-${events.length + 1}`,
          run_id,
          time_s: row.time_s,
          uav_id: p.uav_id,
          mission_id: p.mission_id,
          severity: "info",
          event_type: "state_changed",
          source: "derived",
          message: `State: ${row.status}`,
        });
      previous = row.status;
    }
  }
  return {
    schema_version: "2.0",
    run_id,
    scenario_id: "campus-preview",
    data_source: "illustrative_demo",
    run_status: "success",
    failure_reason: null,
    scenario: {
      schema_version: "2.0",
      scenario_id: "campus-preview",
      name: scenario.name,
      coordinate_frame: "ENU",
      origin: {
        ...scenario.origin,
        height_reference: "WGS84 ellipsoid; illustrative anchor only",
      },
      nodes: scenario.nodes,
      node_metadata: scenario.node_metadata,
      edges: scenario.edges,
      obstacles: scenario.obstacles,
      rules: {
        separation_m: 12,
        obstacle_clearance_m: 5,
        pickup_s: 4,
        delivery_s: 5,
        sample_step_s: 1,
        max_delay_s: 120,
      },
      missions,
    },
    scheduler: {
      name: "illustrative-fixture",
      version: "2.0",
      parameters: { delay_step_s: 1, max_delay_s: 120 },
    },
    plans,
    telemetry: legacy.telemetry,
    events: events.sort((a, b) => a.time_s - b.time_s),
    metrics: {
      ...legacy.metrics,
      completed_missions: plans.length,
      separation: { status: "not_evaluated", required_m: 12, minimum_m: null },
      obstacles: { status: "not_evaluated", violation_count: null },
    },
  };
}
