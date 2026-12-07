import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import Ajv2020 from "ajv/dist/2020.js";
import { validateOnlineReplay } from "../../web/data/onlineContract.js";
import { createDemoRun } from "../../web/data/demoRun.js";
import { normalizeRun } from "../../web/data/contracts.js";
import { validateContract } from "../../web/data/validateContract.js";
const ajv = new Ajv2020({ allErrors: true, strict: false });
for (const example of ["online-example.json", "learned-example.json"])
  test(`recorded ${example} conforms to v3 envelope and telemetry`, () => {
    const schema = JSON.parse(
      readFileSync("schemas/v3/run.schema.json", "utf8"),
    );
    const validateOnline = new Ajv2020({ strict: false }).compile(schema);
    const run = JSON.parse(readFileSync(`web/data/${example}`, "utf8"));
    assert.ok(validateOnline(run), JSON.stringify(validateOnline.errors));
    assert.ok(run.telemetry.length > 0);
    assert.ok(run.telemetry.every((row) => row.run_id === run.run_id));
    assert.equal(validateOnlineReplay(run), run);
    for (const corrupt of [
      (r) => r.vehicle_state.pop(),
      (r) => (r.telemetry[0].run_id = "other-run"),
      (r) => (r.snapshot.orders[0].mass_kg = "<img src=x onerror=alert(1)>"),
    ]) {
      const copy = structuredClone(run);
      corrupt(copy);
      assert.throws(() => validateOnlineReplay(copy));
    }
  });
for (const name of readdirSync("schemas/v2"))
  ajv.addSchema(JSON.parse(readFileSync(`schemas/v2/${name}`, "utf8")));
const validate = ajv.getSchema("https://uav.local/schemas/v2/run.schema.json");
function check(run) {
  assert.ok(validate(run), JSON.stringify(validate.errors));
  validateContract(run);
}
test("public demo conforms to all v2 contracts and cross-record invariants", () => {
  check(createDemoRun());
  const view = normalizeRun(createDemoRun());
  assert.equal(view.preview, true);
  assert.ok(Array.isArray(view.plans[0].segments[0]));
  assert.equal(view.scenario.missions[0].goal, "Research Center");
});
test("contract rejects wrong IDs, duplicate samples, false safety, invalid segments and late completion", () => {
  for (const mutate of [
    (r) => (r.telemetry[0].run_id = "wrong"),
    (r) => r.telemetry.splice(1, 0, r.telemetry[0]),
    (r) => (r.metrics.separation.status = "passed"),
    (r) => (r.plans[0].segments[0].end_time_s = -1),
    (r) => (r.scenario.missions[0].deadline_s = 1),
  ]) {
    const r = createDemoRun();
    mutate(r);
    assert.throws(() => check(r));
  }
});
test("unknown fields and noncanonical status are rejected by JSON Schema", () => {
  const r = createDemoRun();
  r.telemetry[0].battery = 90;
  assert.equal(validate(r), false);
  delete r.telemetry[0].battery;
  r.telemetry[0].status = "transit";
  assert.equal(validate(r), false);
});
test("legacy runs remain readable without mutating input", () => {
  const r = {
    run_id: "old",
    plans: [],
    telemetry: [
      { uav_id: "a", time_s: 0, x: 0, y: 0, z: 0, status: "transit" },
    ],
  };
  const view = normalizeRun(r);
  assert.equal(view.telemetry[0].status, "flying");
  assert.equal(view.telemetry[0].run_id, "old");
  assert.equal(r.telemetry[0].status, "transit");
});
for (const file of [
  "tests/fixtures/run-v2.json",
  "tests/fixtures/run-v2-infeasible.json",
  ...(process.env.UAV_CONTRACT_FIXTURES?.split(";").filter(Boolean) ?? []),
]) {
  test(`Python export validates: ${file}`, () =>
    check(JSON.parse(readFileSync(file, "utf8"))));
}
