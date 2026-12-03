/** Cross-record checks which a per-row JSON Schema cannot express. */
export function validateContract(run) {
  const check = (condition, message) => {
    if (!condition) throw new Error(`Invalid run contract: ${message}`);
  };
  const unique = (rows, key) => {
    const ids = rows.map((r) => r[key]);
    check(new Set(ids).size === ids.length, `duplicate ${key}`);
  };
  const finite = (v) => typeof v === "number" && Number.isFinite(v);
  const point = (p) => Array.isArray(p) && p.length === 3 && p.every(finite);
  const near = (a, b) => Math.abs(a - b) < 1e-6;
  const scene = run.scenario;
  check(run.scenario_id === scene.scenario_id, "scenario_id mismatch");
  unique(scene.missions, "mission_id");
  unique(scene.missions, "uav_id");
  unique(run.plans, "plan_id");
  unique(run.plans, "uav_id");
  unique(run.events, "event_id");
  for (const p of Object.values(scene.nodes))
    check(point(p), "invalid node coordinates");
  for (const id of Object.keys(scene.node_metadata))
    check(id in scene.nodes, "unknown node metadata");
  for (const [a, b] of scene.edges)
    check(a !== b && a in scene.nodes && b in scene.nodes, "invalid corridor");
  for (const box of scene.obstacles)
    check(
      point(box.min) &&
        point(box.max) &&
        box.min.every((v, i) => v < box.max[i]),
      "invalid obstacle bounds",
    );
  const missions = new Map(scene.missions.map((m) => [m.mission_id, m]));
  for (const m of missions.values()) {
    check(
      m.start_node_id in scene.nodes &&
        m.goal_node_id in scene.nodes &&
        m.start_node_id !== m.goal_node_id,
      "mission node references",
    );
    check(finite(m.release_time_s) && m.release_time_s >= 0, "invalid release");
    check(
      m.deadline_s === null ||
        (finite(m.deadline_s) && m.deadline_s >= m.release_time_s),
      "deadline before release",
    );
  }
  const plans = new Map(run.plans.map((p) => [p.uav_id, p]));
  for (const p of plans.values()) {
    const m = missions.get(p.mission_id);
    check(
      m && m.uav_id === p.uav_id && p.run_id === run.run_id,
      "plan references",
    );
    check(
      p.route_node_ids.length >= 2 &&
        p.route_node_ids.every((id) => id in scene.nodes),
      "route references",
    );
    check(
      p.route_node_ids[0] === m.start_node_id &&
        p.route_node_ids.at(-1) === m.goal_node_id,
      "route endpoints",
    );
    for (let i = 1; i < p.route_node_ids.length; i++)
      check(
        scene.edges.some(
          ([a, b]) =>
            (a === p.route_node_ids[i - 1] && b === p.route_node_ids[i]) ||
            (b === p.route_node_ids[i - 1] && a === p.route_node_ids[i]),
        ),
        "route outside corridor graph",
      );
    check(near(p.pickup_start_s, m.release_time_s + p.delay_s), "delay origin");
    check(
      m.deadline_s === null || p.completion_time_s <= m.deadline_s + 1e-6,
      "missed deadline",
    );
    unique(p.segments, "segment_id");
    let end = 0,
      position = scene.nodes[m.start_node_id];
    for (const s of p.segments) {
      check(
        finite(s.start_time_s) &&
          finite(s.end_time_s) &&
          s.end_time_s > s.start_time_s &&
          near(s.start_time_s, end),
        "segment time continuity",
      );
      check(
        point(s.start_position) &&
          point(s.end_position) &&
          s.start_position.every((v, i) => near(v, position[i])),
        "segment spatial continuity",
      );
      end = s.end_time_s;
      position = s.end_position;
    }
    check(
      near(end, p.completion_time_s) &&
        position.every((v, i) => near(v, scene.nodes[m.goal_node_id][i])),
      "plan completion",
    );
    check(
      near(
        p.segments.find((s) => s.status === "pickup")?.start_time_s,
        p.pickup_start_s,
      ),
      "pickup time",
    );
    check(
      near(
        p.segments.find((s) => s.status === "flying")?.start_time_s,
        p.departure_time_s,
      ),
      "departure time",
    );
  }
  const previous = new Map(),
    completed = new Set();
  for (const r of run.telemetry) {
    const p = plans.get(r.uav_id);
    check(r.run_id === run.run_id && p, "telemetry references");
    check(
      finite(r.time_s) &&
        r.time_s >= 0 &&
        r.time_s > (previous.get(r.uav_id) ?? -1),
      "duplicate or unordered telemetry timestamp",
    );
    check(
      point([r.x, r.y, r.z]) && !completed.has(r.uav_id),
      "invalid or post-completion telemetry",
    );
    const last = near(r.time_s, p.completion_time_s);
    const s = last
      ? p.segments.at(-1)
      : p.segments.find(
          (s) => r.time_s >= s.start_time_s && r.time_s < s.end_time_s,
        );
    check(
      s && r.status === (last ? "completed" : s.status),
      "telemetry state disagrees with plan",
    );
    const f = last
      ? 1
      : (r.time_s - s.start_time_s) / (s.end_time_s - s.start_time_s);
    check(
      [r.x, r.y, r.z].every((v, i) =>
        near(
          v,
          s.start_position[i] + f * (s.end_position[i] - s.start_position[i]),
        ),
      ),
      "telemetry position disagrees with plan",
    );
    if (last) completed.add(r.uav_id);
    previous.set(r.uav_id, r.time_s);
  }
  for (const e of run.events) {
    check(
      e.run_id === run.run_id &&
        finite(e.time_s) &&
        e.time_s >= 0 &&
        e.time_s <= run.metrics.duration_s,
      "event run/time",
    );
    const m = e.mission_id === null ? null : missions.get(e.mission_id);
    check(e.mission_id === null || !!m, "event mission");
    check(
      e.uav_id === null || scene.missions.some((m) => m.uav_id === e.uav_id),
      "event UAV",
    );
    check(
      !m || e.uav_id === null || m.uav_id === e.uav_id,
      "event mission/UAV mismatch",
    );
  }
  if (run.run_status === "success") {
    check(
      run.plans.length === scene.missions.length &&
        completed.size === run.plans.length,
      "missing completed mission",
    );
    check(
      near(
        run.metrics.duration_s,
        Math.max(...run.plans.map((p) => p.completion_time_s)),
      ),
      "duration mismatch",
    );
    check(
      near(
        run.metrics.total_delay_s,
        run.plans.reduce((n, p) => n + p.delay_s, 0),
      ),
      "total delay mismatch",
    );
  } else
    check(
      !run.plans.length && !run.telemetry.length && !!run.failure_reason,
      "failure contains trajectories or lacks reason",
    );
  check(
    run.metrics.completed_missions === run.plans.length,
    "completed mission count",
  );
  const a = run.metrics.separation;
  check(
    a.minimum_m === run.metrics.minimum_separation_m &&
      a.required_m === scene.rules.separation_m,
    "separation metric mismatch",
  );
  if (a.status === "passed")
    check(
      finite(a.minimum_m) && a.minimum_m >= a.required_m,
      "false separation pass",
    );
  if (a.status === "failed")
    check(
      finite(a.minimum_m) && a.minimum_m < a.required_m,
      "false separation failure",
    );
  if (a.status === "not_applicable")
    check(run.plans.length < 2, "separation incorrectly not applicable");
  if (run.data_source === "illustrative_demo")
    check(
      a.status === "not_evaluated" &&
        run.metrics.obstacles.status === "not_evaluated",
      "demo claims evaluated safety",
    );
  return run;
}
