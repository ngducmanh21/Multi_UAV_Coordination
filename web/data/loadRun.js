import { normalizeRun } from "./contracts.js";
import {campusReplay} from './campusReplay.js';
export async function loadRun(url = "./data/campus-example.json") {
  const response = await fetch(url);
  if (!response.ok)
    throw new Error(`Unable to load simulation (${response.status}).`);
  const data = await response.json();
  const run = data.schema_version==='3.0' ? campusReplay(data) : normalizeRun(data);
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
