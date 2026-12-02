import { createDemoRun } from "./demoRun.js";
export async function loadRun(url = "./run.json") {
  const response = await fetch(url);
  if (response.status === 404) return createDemoRun();
  if (!response.ok)
    throw new Error(`Unable to load simulation (${response.status}).`);
  const run = await response.json();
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
