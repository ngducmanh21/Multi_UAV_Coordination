/** Synthetic epoch for replay only; not the acquisition date. */
export function configureClock(C, viewer, duration) {
  const start = C.JulianDate.fromIso8601('2026-01-01T00:00:00Z');
  const at = seconds => C.JulianDate.addSeconds(start, seconds, new C.JulianDate());
  const end = at(duration);
  viewer.clock.startTime = start.clone();
  viewer.clock.stopTime = end.clone();
  viewer.clock.currentTime = start.clone();
  viewer.clock.clockRange = C.ClockRange.CLAMPED;
  viewer.clock.shouldAnimate = false;
  viewer.timeline.zoomTo(start, end);
  return {start, at};
}
