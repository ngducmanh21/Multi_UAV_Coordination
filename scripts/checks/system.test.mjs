import assert from "node:assert/strict";
import { test } from "node:test";
import { createDemoRun } from "../../web/data/demoRun.js";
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
