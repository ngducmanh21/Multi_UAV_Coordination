import assert from "node:assert/strict";
import { test } from "node:test";
import { createDemoRun } from "../../web/data/demoRun.js";
import { liveMetrics } from "../../web/data/liveMetrics.js";
import { airspacePaths, trackedFleet } from "../../web/data/liveTracking.js";
import { telemetryPoints } from "../../web/controls/LiveTelemetryChart.js";
import {
  buildMonitor,
  sampleAt,
  speedAt,
  filterEvents,
} from "../../web/data/systemModel.js";
test("replay never leaks future samples and reaches completed state for every aircraft", () => {
  const run = createDemoRun(),
    model = buildMonitor(run);
  for (const samples of model.streams.values()) {
    assert.equal(sampleAt(samples, -1), null);
    assert.equal(sampleAt(samples, 0.5).time_s, 0);
    assert.equal(sampleAt(samples, run.metrics.duration_s).status, "completed");
    assert.equal(speedAt(samples, 0), null);
  }
  assert.equal(
    run.metrics.total_delay_s,
    run.plans.reduce((s, p) => s + p.delay_s, 0),
  );
});
test("events honor replay time, source, level and case-insensitive search", () => {
  const { events } = buildMonitor(createDemoRun());
  const filtered = filterEvents(events, {
    time: 36,
    uav: "UAV-02",
    query: "FLYING",
    level: "INFO",
  });
  assert.equal(filtered.length, 1);
  assert.equal(filtered[0].time, 8);
  assert.equal(filterEvents(events, { time: 0, query: "flying" }).length, 0);
  assert.equal(filterEvents(events, { time: 100, level: "WARN" }).length, 0);
});
test("unsorted and missing telemetry remains explicit rather than fabricated", () => {
  const model = buildMonitor({
    plans: [{ uav_id: "empty" }],
    telemetry: [
      { uav_id: "a", time_s: 2, x: null, y: 0, z: 0, status: "transit" },
      { uav_id: "a", time_s: 1, x: 0, y: 0, z: 0, status: "pickup" },
    ],
  });
  assert.equal(sampleAt(model.streams.get("empty"), 10), null);
  assert.equal(sampleAt(model.streams.get("a"), 1.5).status, "pickup");
  assert.equal(speedAt(model.streams.get("a"), 1), null);
  assert.equal(model.events.filter((e) => e.level === "WARN").length, 2);
});
import {
  operationState,
  separationAssessment,
  signalDomain,
} from "../../web/data/systemModel.js";
test("demo never claims verified separation and queued states use scheduled departure", () => {
  const run = createDemoRun();
  run.metrics.minimum_separation_m = 100;
  run.scenario.rules = { separation_m: 12 };
  assert.equal(separationAssessment(run).kind, "unknown");
  const sample = { status: "pickup" };
  assert.equal(operationState(run, "UAV-04", sample, 36), "Queued");
  assert.equal(operationState(run, "UAV-04", sample, 74), "Picking up");
  run.preview = false;
  run.data_source = "simulation";
  delete run.metrics.separation;
  assert.equal(separationAssessment(run).kind, "pass");
  run.metrics.minimum_separation_m = 4;
  assert.equal(separationAssessment(run).kind, "warning");
});
test("speed chart remains nonnegative while coordinate charts preserve negative positions", () => {
  assert.deepEqual(signalDomain([0, 0], "speed"), { min: 0, max: 5 });
  assert.deepEqual(signalDomain([-100, -100], "x"), { min: -105, max: -95 });
});

test("live KPIs count airborne orders and corridor replans from the same snapshot", () => {
  const pad = [0, 0, 0.17];
  const data = {
    config: {campus: {pads: [{node: "home"}]}, nodes: {home: pad, corridor: [0, 0, 35]}},
    plan_versions: [{reason: "locker_dispatch"}, {reason: "close_edge"}, {reason: "event_onboard_replan"}],
    snapshot: {
      plan_version: 3,
      metrics: {delivered: 1, total_orders: 3, on_time_rate: 1/3, separation_violation_steps: 0},
      orders: [{state: "delivered", delivered_at: 20, deadline_s: 30}],
      vehicles: [
        {node: "home", position: pad, edge: {to: "corridor"}, charging: false, cargo: [], battery_wh: 30, energy_wh: 28},
        {node: "corridor", position: [0, 0, 35], cargo: [{order_id: "in-flight"}], battery_wh: 30, energy_wh: 18},
      ],
      closed_edges: [["home", "corridor"]],
      workflow: {orders: {waiting: {phase: "queued"}, flying: {phase: "in_flight"}, complete: {phase: "confirmed"}}},
    },
  };
  const {airborne, flyingOrders, onTime, queued, minimumBattery, plan, replan} = liveMetrics(data);
  assert.deepEqual({airborne, flyingOrders, onTime, queued, minimumBattery, plan, replan},
    {airborne: 1, flyingOrders: 1, onTime: 1, queued: 1, minimumBattery: 60, plan: 3, replan: 1});
});

test("live chart aligns the sample window and reports measured horizontal speed", () => {
  const vehicle = {uav_id: "UAV-01", battery_wh: 30};
  const data = {
    snapshot: {sim_time: 400},
    telemetry: [
      {uav_id: "UAV-01", time_s: 99, x: 0, y: 0, z: 30},
      {uav_id: "UAV-01", time_s: 100, x: 3, y: 4, z: 40},
      {uav_id: "UAV-02", time_s: 101, x: 8, y: 5, z: 40},
      {uav_id: "UAV-01", time_s: 102, x: 9, y: 12, z: 60},
    ],
    vehicle_state: [{uav_id: "UAV-01", time_s: 102, energy_wh: 15}],
  };
  assert.deepEqual(telemetryPoints(data, vehicle, "speed"), [[100, 5], [102, 5]]);
  assert.deepEqual(telemetryPoints(data, vehicle, "altitude"), [[100, 40], [102, 60]]);
  assert.deepEqual(telemetryPoints(data, vehicle, "battery"), [[102, 50]]);
});

test("mission lines split at closed or disconnected corridors instead of drawing shortcuts", () => {
  const nodes = Object.fromEntries(["a", "b", "c", "d", "e", "f", "g"].map(id => [id, [0, 0, 0]]));
  assert.deepEqual(airspacePaths(
    [["a", "b"], ["b", "c"], ["c", "d"], ["e", "f"], ["f", "g"]],
    nodes, [["c", "b"]],
  ), [["a", "b"], ["c", "d"], ["e", "f", "g"]]);
});

test("map fleet uses ground positions and alerts affecting each aircraft", () => {
  const config = {campus: {pads: [{node: "hub"}]}, nodes: {hub: [0, 0, 0.17]}};
  const snapshot = {
    vehicles: [
      {uav_id: "UAV-01", node: "hub", position: [0, 0, 0.17], cargo: []},
      {uav_id: "UAV-02", node: "air", position: [0, 0, 20], cargo: []},
    ],
    orders: [],
    workflow: {orders: {}, incidents: [{uav_id: "UAV-01", resolved_at: 5}]},
    monitor: {alerts: [{uav_ids: ["UAV-02"], severity: "warning"}]},
  };
  const [ground, airborne] = trackedFleet(snapshot, config);
  assert.equal(ground.airborne, false);
  assert.equal(ground.alert, undefined);
  assert.equal(airborne.airborne, true);
  assert.equal(airborne.alert.severity, "warning");
});
