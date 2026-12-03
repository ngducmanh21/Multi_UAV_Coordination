import { createDemoRun } from "./demoRun.js";
import { normalizeRun } from "./contracts.js";
export async function loadRun(url = "./run.json") {
  const response = await fetch(url);
  if (response.status === 404) return normalizeRun(createDemoRun());
  if (!response.ok)
    throw new Error(`Unable to load simulation (${response.status}).`);
  const run = normalizeRun(await response.json());
  if (run.run_status && run.run_status !== "success") return run;
  if (
    !run.plans?.length ||
    !run.telemetry?.length ||
    !run.scenario?.origin ||
    !Number.isFinite(run.metrics?.duration_s)
  )
    throw new Error(
      "Invalid run.json: expected scenario, plans, telemetry and duration.",
    );
  return run;
}
