// Source of truth for the v2 JSON Schemas; v1 schemas remain unchanged.
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
const str = { type: "string", minLength: 1 },
  num = { type: "number" },
  nonneg = { type: "number", minimum: 0 },
  positive = { type: "number", exclusiveMinimum: 0 };
const nullable = (s) => ({ anyOf: [s, { type: "null" }] });
const array = (items) => ({ type: "array", items });
const object = (properties, required = Object.keys(properties)) => ({
  type: "object",
  properties,
  required,
  additionalProperties: false,
});
const point = { type: "array", items: num, minItems: 3, maxItems: 3 };
const ref = (name) => ({ $ref: `${name}.schema.json` });
const status = {
  enum: ["waiting", "pickup", "flying", "delivery", "completed"],
};
const mission = object({
  mission_id: str,
  uav_id: str,
  start_node_id: str,
  goal_node_id: str,
  speed_mps: positive,
  priority: num,
  release_time_s: nonneg,
  deadline_s: nullable(nonneg),
  pickup_duration_s: positive,
  delivery_duration_s: positive,
});
const segment = object({
  segment_id: str,
  start_time_s: nonneg,
  end_time_s: positive,
  start_position: point,
  end_position: point,
  status: { enum: status.enum.filter((s) => s !== "completed") },
});
const plan = object({
  plan_id: str,
  run_id: str,
  mission_id: str,
  uav_id: str,
  route_node_ids: { ...array(str), minItems: 2 },
  pickup_start_s: nonneg,
  departure_time_s: nonneg,
  completion_time_s: positive,
  delay_s: nonneg,
  delay_reason: nullable(str),
  segments: { ...array(ref("segment")), minItems: 1 },
});
const scenario = JSON.parse(
  readFileSync("schemas/scenario/scenario.schema.json", "utf8"),
);
delete scenario.$schema;
scenario.properties.schema_version = { const: "2.0" };
scenario.properties.scenario_id = str;
scenario.properties.node_metadata = {
  type: "object",
  additionalProperties: object({
    name: str,
    kind: { enum: ["pickup", "delivery", "junction", "hub"] },
  }),
};
scenario.properties.missions = { ...array(ref("mission")), minItems: 1 };
scenario.required.push("scenario_id", "node_metadata");
const telemetry = JSON.parse(
  readFileSync("schemas/telemetry/telemetry.schema.json", "utf8"),
);
delete telemetry.$schema;
const event = object({
  event_id: str,
  run_id: str,
  time_s: nonneg,
  uav_id: nullable(str),
  mission_id: nullable(str),
  severity: { enum: ["info", "warning", "error"] },
  event_type: {
    enum: [
      "state_changed",
      "departure_delayed",
      "scheduling_failed",
      "validation_failed",
      "conflict_detected",
    ],
  },
  message: str,
  source: { enum: ["scheduler", "simulator", "validator", "derived"] },
});
const assessment = {
  enum: ["passed", "failed", "not_evaluated", "not_applicable"],
};
const metrics = object({
  duration_s: nonneg,
  total_delay_s: nonneg,
  completed_missions: { type: "integer", minimum: 0 },
  minimum_separation_m: nullable(nonneg),
  separation: object({
    status: assessment,
    required_m: positive,
    minimum_m: nullable(nonneg),
  }),
  obstacles: object({
    status: assessment,
    violation_count: nullable({ type: "integer", minimum: 0 }),
  }),
});
const run = object({
  schema_version: { const: "2.0" },
  run_id: telemetry.properties.run_id,
  scenario_id: str,
  data_source: { enum: ["simulation", "illustrative_demo"] },
  run_status: { enum: ["success", "infeasible", "failed"] },
  failure_reason: nullable(str),
  scenario: ref("scenario"),
  scheduler: object({
    name: str,
    version: str,
    parameters: object({
      delay_step_s: positive,
      max_delay_s: { type: "integer", minimum: 0, maximum: 3600 },
    }),
  }),
  plans: array(ref("plan")),
  telemetry: array(ref("telemetry")),
  events: array(ref("event")),
  metrics: ref("metrics"),
});
run.allOf = [
  {
    if: { properties: { run_status: { const: "success" } } },
    then: {
      properties: {
        plans: { minItems: 1 },
        telemetry: { minItems: 1 },
        failure_reason: { type: "null" },
      },
    },
    else: {
      properties: {
        failure_reason: str,
        plans: { maxItems: 0 },
        telemetry: { maxItems: 0 },
      },
    },
  },
];
mkdirSync("schemas/v2", { recursive: true });
for (const [name, schema] of Object.entries({
  scenario,
  mission,
  segment,
  plan,
  telemetry,
  event,
  metrics,
  run,
}))
  writeFileSync(
    `schemas/v2/${name}.schema.json`,
    JSON.stringify(
      {
        $schema: "https://json-schema.org/draft/2020-12/schema",
        $id: `https://uav.local/schemas/v2/${name}.schema.json`,
        title: `UAV ${name} v2`,
        ...schema,
      },
      null,
      2,
    ) + "\n",
  );
