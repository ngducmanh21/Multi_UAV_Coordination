import assert from "node:assert/strict";
import { test } from "node:test";
import { createDemoRun } from "../../web/data/demoRun.js";
import { liveMetrics } from "../../web/data/liveMetrics.js";
import { airspacePaths, fleetRoutePlans, trackedFleet } from "../../web/data/liveTracking.js";
import { telemetryPoints } from "../../web/controls/LiveTelemetryChart.js";
import { createLiveBuffer } from "../../web/playback/liveBuffer.js";
import { buildScheduleOverview, filterScheduleRows } from "../../web/data/scheduleModel.js";
import { buildBatteryStationsView, filterBatteryStations } from "../../web/data/batteryStationsModel.js";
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

test("live playback absorbs irregular arrivals without jumping or outrunning known samples", () => {
  const playback = createLiveBuffer();
  let head = 10;
  let time = playback.accept(head, true, 0, 6);
  const arrivals = new Map([[270, 11], [470, 12], [810, 13], [1070, 14], [1330, 15], [1620, 16]]);
  for (let now = 10; now <= 1780; now += 10) {
    if (arrivals.has(now)) {
      head = arrivals.get(now);
      assert.equal(playback.accept(head, true, now), null);
    }
    const speed = playback.speedAt(time);
    assert.ok(speed >= 2 && speed <= 6);
    time = Math.min(head, time + speed / 100);
    assert.ok(time < head);
  }
  assert.ok(time > 14 && time < 16);
  assert.equal(playback.speedAt(head), 0);
  assert.equal(playback.accept(17, true, 2000), null);
  assert.equal(playback.speedAt(head), 0);
  playback.accept(18, true, 2260);
  assert.ok(playback.speedAt(head) > 0);
});

test("live playback holds immediately on pause and rebases near the latest sample after a long gap", () => {
  const playback = createLiveBuffer();
  assert.equal(playback.accept(40, true, 0, 36), 38.4);
  assert.equal(playback.accept(42, false, 400), 42);
  assert.equal(playback.speedAt(42), 0);
  assert.equal(playback.accept(42, true, 500), null);
  assert.equal(playback.speedAt(42), 0);
  assert.equal(playback.accept(120, true, 10000, 119), 119);
  assert.equal(playback.speedAt(119), 0);
  playback.accept(121, true, 10250);
  assert.ok(playback.speedAt(119) > 0);
});

test("schedule overview tracks UAV PDPTW stop chains, deadlines, tags and filters", () => {
  const config = {
    horizon_s: 3600,
    campus: {
      pads: [
        { node: "10", code: "P-MEDICAL" },
        { node: "20", code: "P-A1" },
        { node: "30", code: "P-SPORTS" },
        { node: "40", code: "P-LIBRARY" },
        { node: "2101", code: "H1" },
        { node: "2102", code: "H2" },
      ],
    },
  };
  const snapshot = {
    sim_time: 100,
    vehicles: [
      {
        uav_id: "UAV-01", home: "2101", node: "10", edge: null, target: "20",
        service: 0, charging: false, energy_wh: 24, battery_wh: 30, capacity_kg: 3,
        cargo: [{ order_id: "MED-1", goal: "20", mass_kg: 1 }],
        route_stops: [
          { kind: "delivery", order_id: "MED-1", node: "20" },
          { kind: "pickup", order_id: "MED-2", node: "20" },
          { kind: "delivery", order_id: "MED-2", node: "30" },
        ],
      },
      {
        uav_id: "UAV-02", home: "2102", node: "2102", edge: null, target: null,
        service: 0, charging: true, energy_wh: 15, battery_wh: 30, capacity_kg: 3,
        cargo: [], route_stops: [],
      },
    ],
    orders: [
      { order_id: "MED-1", goal: "20", mass_kg: 1, release_time_s: 0, deadline_s: 300, state: "onboard", assigned_uav: "UAV-01", delivered_at: null },
      { order_id: "MED-2", goal: "30", mass_kg: 1, release_time_s: 20, deadline_s: 260, state: "pending", assigned_uav: null, delivered_at: null },
      { order_id: "QUE-3", goal: "40", mass_kg: 1.5, release_time_s: 50, deadline_s: 150, state: "pending", assigned_uav: null, delivered_at: null },
      { order_id: "DONE-4", goal: "30", mass_kg: 0.5, release_time_s: 0, deadline_s: 120, state: "delivered", assigned_uav: "UAV-02", delivered_at: 85 },
    ],
    workflow: {
      fleet: { "UAV-01": { maintenance: false }, "UAV-02": { maintenance: false } },
      incidents: [],
      orders: {
        "MED-1": { phase: "in_flight", priority: "urgent", pickup_node: "10", plan: { uav_id: "UAV-01", eta_s: 160, edges: [["10", "20"]] } },
        "MED-2": { phase: "to_pickup", priority: "important", pickup_node: "20", plan: { uav_id: "UAV-01", eta_s: 290, edges: [["20", "30"]] } },
        "QUE-3": { phase: "queued", priority: "normal", pickup_node: "10", reason: "Chờ UAV rảnh", plan: null },
        "DONE-4": { phase: "confirmed", priority: "normal", pickup_node: "40", plan: { uav_id: "UAV-02", eta_s: 85, edges: [["40", "30"]] } },
      },
    },
    monitor: {
      fleet: {
        "UAV-01": { wait_s: 0, plan_finish_s: 350 },
        "UAV-02": { wait_s: 2, plan_finish_s: null },
      },
      dpdptw: { rolling_cycles: 4, energy_feedback_reroutes: 1, speed_adjustments: 2 },
    },
  };
  const events = [
    { order_id: "MED-2", event_type: "mission_dispatched", payload: { dynamic_insertion: true, rerouted: true } },
    { order_id: "MED-2", event_type: "speed_adjusted", payload: {} },
    { order_id: "QUE-3", event_type: "energy_feedback", payload: {} },
  ];

  const overview = buildScheduleOverview(snapshot, config, events);
  assert.deepEqual(overview.counts, { total: 4, active: 2, queued: 1, done: 1, issue: 0, onTime: 1, late: 0 });
  assert.equal(overview.lanes[0].stops.length, 3);
  assert.equal(overview.lanes[0].stops[1].padCode, "P-A1");
  assert.equal(overview.lanes[1].charging, true);

  const med1 = overview.rows.find(r => r.orderId === "MED-1");
  const med2 = overview.rows.find(r => r.orderId === "MED-2");
  const que3 = overview.rows.find(r => r.orderId === "QUE-3");
  assert.equal(med1.tone, "good");
  assert.equal(med2.tone, "critical"); // eta 290 > deadline 260
  assert.deepEqual(med2.tags, ["Chèn động", "Đổi tuyến", "Giảm tốc"]);
  assert.equal(que3.tone, "warning"); // deadline 150 - simTime 100 = 50s <= 120s
  assert.deepEqual(que3.tags, ["Phản hồi pin"]);

  assert.equal(filterScheduleRows(overview.rows, { group: "active" }).length, 2);
  assert.equal(filterScheduleRows(overview.rows, { uav: "__unassigned__" }).length, 1);
  assert.equal(filterScheduleRows(overview.rows, { uav: "UAV-01", search: "sports" }).length, 1);
  assert.equal(filterScheduleRows(overview.rows, { priority: "urgent" })[0].orderId, "MED-1");
});

test("fleetRoutePlans extracts active routes per UAV, skips idle, and slices returning flights", () => {
  const snapshot = {
    vehicles: [
      {
        uav_id: "UAV-01",
        home: "hub",
        node: "n1",
        edge: { to: "n2" },
        target: "n3",
        collection: null,
        cargo: [{ order_id: "ORD-1" }],
        route_stops: [{ order_id: "ORD-1" }, { order_id: "ORD-2" }],
      },
      {
        uav_id: "UAV-02",
        home: "hub",
        node: "hub",
        edge: null,
        target: null,
        collection: null,
        cargo: [],
        route_stops: [],
      },
      {
        uav_id: "UAV-03",
        home: "hub",
        node: "r1",
        edge: { to: "hub" },
        target: "hub",
        collection: null,
        cargo: [],
        route_stops: [],
      },
      {
        uav_id: "UAV-04",
        home: "hub",
        node: "x1",
        edge: { to: "hub" },
        target: "hub",
        collection: null,
        cargo: [],
        route_stops: [],
      },
    ],
    workflow: {
      orders: {
        "ORD-1": { plan: { id: "plan-1", uav_id: "UAV-01", edges: [["hub", "n1"], ["n1", "n2"], ["n2", "n3"]] } },
        "ORD-OLD": { plan: { id: "plan-old", uav_id: "UAV-03", updated_at: 10, edges: [["hub", "a"], ["a", "hub"]] } },
        "ORD-RECENT": {
          order_id: "ORD-RECENT",
          plan: { id: "plan-recent", uav_id: "UAV-03", updated_at: 50, edges: [["hub", "p1"], ["p1", "r1"], ["r1", "hub"]] },
        },
      },
    },
  };
  const routes = fleetRoutePlans(snapshot);
  assert.equal(routes.length, 3);
  assert.deepEqual(routes[0], {
    uavId: "UAV-01",
    colorIndex: 0,
    orderId: "ORD-1",
    planId: "plan-1",
    edges: [["hub", "n1"], ["n1", "n2"], ["n2", "n3"]],
  });
  assert.deepEqual(routes[1], {
    uavId: "UAV-03",
    colorIndex: 2,
    orderId: "ORD-RECENT",
    planId: "plan-recent",
    edges: [["r1", "hub"]],
  });
  assert.deepEqual(routes[2], {
    uavId: "UAV-04",
    colorIndex: 3,
    orderId: null,
    planId: "",
    edges: [["x1", "hub"]],
  });
});

test("batteryStationsModel summarizes station packs, active swaps, and filters", () => {
  const config = { campus: { battery_swap: { ready_ratio: 0.85 } } };
  const snapshot = {
    sim_time: 120,
    workflow: {
      battery_stations: {
        "P-A1": {
          station_id: "P-A1",
          pad_code: "P-A1",
          name: "Tòa A · Nhà A1",
          role: "field",
          node: "2042",
          capacity: 3,
          total_swaps: 1,
          last_swap_s: 110,
          packs: [
            { pack_id: "P-A1-B1", energy_wh: 30.0, battery_wh: 30.0, status: "ready", last_uav: null },
            { pack_id: "P-A1-B2", energy_wh: 12.0, battery_wh: 30.0, status: "charging", last_uav: "UAV-01" },
            { pack_id: "P-A1-B3", energy_wh: 5.0, battery_wh: 30.0, status: "low", last_uav: "UAV-02" },
          ],
        },
        "P-HUB": {
          station_id: "P-HUB",
          pad_code: "P-HUB",
          name: "Trung tâm điều phối",
          role: "hub",
          node: "2001",
          capacity: 2,
          total_swaps: 2,
          last_swap_s: 115,
          packs: [
            { pack_id: "P-HUB-B1", energy_wh: 30.0, battery_wh: 30.0, status: "ready", last_uav: null },
            { pack_id: "P-HUB-B2", energy_wh: 29.0, battery_wh: 30.0, status: "ready", last_uav: null },
          ],
        },
      },
    },
    monitor: {
      battery_stations: {
        active_swaps: [{ uav_id: "UAV-03", station_id: "P-A1", pad_code: "P-A1", remaining_s: 6 }],
      },
    },
  };
  const view = buildBatteryStationsView(snapshot, config);
  assert.deepEqual(view.summary, {
    stationCount: 2,
    totalPacks: 5,
    readyPacks: 3,
    chargingPacks: 1,
    lowPacks: 1,
    totalSwaps: 3,
    activeSwapCount: 1,
    avgPct: 71,
  });
  // P-HUB comes first, then field stations.
  assert.equal(view.stations[0].stationId, "P-HUB");
  assert.equal(view.stations[1].activeSwaps[0].uav_id, "UAV-03");
  assert.equal(view.stations[1].tone, "warning");
  assert.equal(filterBatteryStations(view.stations, { filter: "hub" }).length, 1);
  assert.equal(filterBatteryStations(view.stations, { filter: "low" }).length, 1);
  assert.equal(filterBatteryStations(view.stations, { filter: "active" }).length, 1);
  assert.equal(filterBatteryStations(view.stations, { search: "nhà a1" }).length, 1);
});
