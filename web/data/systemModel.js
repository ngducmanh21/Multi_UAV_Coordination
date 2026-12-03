export function buildMonitor(run) {
  const ids = [
    ...new Set([
      ...run.plans.map((p) => p.uav_id),
      ...run.telemetry.map((p) => p.uav_id),
    ]),
  ];
  const streams = new Map(
    ids.map((id) => [
      id,
      run.telemetry
        .filter((p) => p.uav_id === id && Number.isFinite(p.time_s))
        .sort((a, b) => a.time_s - b.time_s),
    ]),
  );
  const events = [
    {
      time: 0,
      level: "INFO",
      source: "Dataset",
      message: `Loaded ${run.telemetry.length} telemetry samples for ${ids.length} aircraft.`,
    },
  ];
  for (const [id, samples] of streams) {
    let previous;
    for (const sample of samples) {
      if (sample.status !== previous)
        events.push({
          time: sample.time_s,
          level: "INFO",
          source: id,
          message: `Recorded state: ${sample.status ?? "unknown"}`,
        });
      previous = sample.status;
      if (![sample.x, sample.y, sample.z].every(Number.isFinite))
        events.push({
          time: sample.time_s,
          level: "WARN",
          source: id,
          message: "Position sample contains missing or invalid coordinates.",
        });
    }
    if (!samples.length)
      events.push({
        time: 0,
        level: "WARN",
        source: id,
        message: "No timestamped telemetry samples available.",
      });
  }
  events.sort((a, b) => b.time - a.time);
  return { ids, streams, events };
}
export function sampleAt(samples, time) {
  let lo = 0,
    hi = samples.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (samples[mid].time_s <= time) lo = mid + 1;
    else hi = mid;
  }
  return lo ? samples[lo - 1] : null;
}
export function speedAt(samples, index) {
  if (index < 1) return null;
  const a = samples[index - 1],
    b = samples[index],
    dt = b.time_s - a.time_s;
  return dt > 0 && [a.x, a.y, a.z, b.x, b.y, b.z].every(Number.isFinite)
    ? Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z) / dt
    : null;
}
export function operationState(run, id, sample, time) {
  const plan = run.plans.find((p) => p.uav_id === id);
  if (!sample) return "No data";
  if (Number.isFinite(plan?.delay_s) && time < plan.delay_s) return "Queued";
  return (
    {
      waiting: "Queued",
      pickup: "Picking up",
      flying: "In flight",
      transit: "In flight",
      delivery: "Delivering",
      completed: "Completed",
    }[sample.status] ??
    sample.status ??
    "Unknown"
  );
}
export function separationAssessment(run) {
  const minimum = run.metrics?.minimum_separation_m;
  const required = run.scenario?.rules?.separation_m;
  if (run.preview || !Number.isFinite(minimum) || !Number.isFinite(required))
    return {
      label: "Separation not evaluated",
      detail: "No verified separation result is available for this run.",
      kind: "unknown",
    };
  return {
    label:
      minimum >= required
        ? "Separation requirement met"
        : "Separation violation",
    detail: `Reported minimum ${minimum.toFixed(1)} m · required ${required.toFixed(1)} m · full run`,
    kind: minimum >= required ? "pass" : "warning",
  };
}
export function signalDomain(values, signal) {
  let min = Math.min(...values),
    max = Math.max(...values);
  if (min === max) {
    min -= 5;
    max += 5;
  }
  if (signal === "speed") min = 0;
  return { min, max };
}
export function filterEvents(
  events,
  { time, level = "all", uav = "all", query = "" },
) {
  const needle = query.trim().toLowerCase();
  return events.filter(
    (e) =>
      e.time <= time &&
      (level === "all" || e.level === level) &&
      (uav === "all" || e.source === uav) &&
      `${e.source} ${e.message} ${e.level}`.toLowerCase().includes(needle),
  );
}
