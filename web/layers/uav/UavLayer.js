export const routeColors = ["#00d99a", "#ffab42", "#39b7ff", "#b878ff"];
export const droneImage =
  "data:image/svg+xml;charset=utf-8," +
  encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" width="160" height="110" viewBox="0 0 160 110"><g stroke="#22374c" stroke-width="7" stroke-linecap="round"><path d="M45 32L115 74M115 32L45 74"/></g><g fill="#edf7ff" stroke="#8da6b8" stroke-width="2"><ellipse cx="40" cy="30" rx="31" ry="8"/><ellipse cx="120" cy="30" rx="31" ry="8"/><ellipse cx="40" cy="76" rx="31" ry="8"/><ellipse cx="120" cy="76" rx="31" ry="8"/><path d="M57 42Q80 30 103 42L99 62Q80 74 61 62Z"/></g><path d="M68 67v22m24-22v22" stroke="#21354b" stroke-width="4"/><rect x="69" y="76" width="23" height="23" rx="3" fill="#d7a65a"/><path d="M80 76v23" stroke="#ffe4ad" stroke-width="3"/><ellipse cx="80" cy="49" rx="12" ry="7" fill="#d6e4ef"/><circle cx="80" cy="60" r="4" fill="#26aaff"/></svg>`,
  );
// Campus core records one point per simulation second. Hold across a gap
// instead of drawing or flying a shortcut between non-adjacent samples.
function consecutiveSeconds(begin, end) {
  return end - begin === 1;
}

export function addUavLayer(C, viewer, run, world, at) {
  const entities = [];
  const routes = [];
  const tracks = new Map();
  const campus = Boolean(run.scenario.campus);
  function appendTelemetry(rows) {
    const pending = new Map();
    for (const row of rows) {
      const track = tracks.get(row.uav_id);
      if (!track || (track.last && row.time_s <= track.last.time_s)) continue;
      if (!pending.has(track)) pending.set(track, {times: [], points: []});
      const {times, points} = pending.get(track);
      const point = world([row.x, row.y, row.z]);
      if (campus && track.last && !consecutiveSeconds(track.last.time_s, row.time_s)) {
        track.gaps.addInterval(new C.TimeInterval({
          start: at(track.last.time_s),
          stop: at(row.time_s),
          isStopIncluded: false,
          data: track.lastPoint,
        }));
      }
      times.push(at(row.time_s));
      points.push(point);
      track.last = row;
      track.lastPoint = point;
    }
    for (const [track, {times, points}] of pending) track.position.addSamples(times, points);
  }
  run.plans.forEach((plan, i) => {
    const sampled = new C.SampledPositionProperty();
    sampled.forwardExtrapolationType = C.ExtrapolationType.HOLD;
    const gaps = new C.TimeIntervalCollection();
    tracks.set(plan.uav_id, { position: sampled, gaps, last: null, lastPoint: null });
    const position = campus ? new C.CallbackPositionProperty((time, result) => {
      const held = gaps.findDataForIntervalContainingDate(time);
      return held ? C.Cartesian3.clone(held, result) : sampled.getValue(time, result);
    }, false) : sampled;
    const color = C.Color.fromCssColorString(routeColors[i % 4]);
    entities.push(
      viewer.entities.add({
        id: plan.uav_id,
        position,
        ...(run.scenario.campus ? {model:{uri:"assets/campus/uav.glb"},orientation:C.Transforms.headingPitchRollQuaternion(world([0,0,0]),new C.HeadingPitchRoll())} : {billboard: {
          image: droneImage,
          width: 60,
          height: 42,
          disableDepthTestDistance: Infinity,
        }}),
        ...(run.live && {point: {
          color,
          pixelSize: 7,
          outlineColor: C.Color.fromCssColorString("#132e49"),
          outlineWidth: 2,
          disableDepthTestDistance: Infinity,
        }}),
        label: {
          text: plan.uav_id,
          font: run.live ? "bold 12px sans-serif" : "bold 11px sans-serif",
          pixelOffset: new C.Cartesian2(0, run.live ? -23 : -34),
          showBackground: true,
          backgroundColor: color.withAlpha(0.9),
          backgroundPadding: new C.Cartesian2(8, 5),
          fillColor: C.Color.WHITE,
          disableDepthTestDistance: Infinity,
        },
        ...(!run.scenario.campus && {ellipse: {
          semiMajorAxis: 5,
          semiMinorAxis: 5,
          material: color.withAlpha(0.4),
          height: 1,
        }}),
      }),
    );
    if (run.preview) {
      const end = plan.segments.at(-1)[3];
      routes.push(
        viewer.entities.add({
          position: world([end[0], end[1], 1]),
          ellipse: {
            semiMajorAxis: 7,
            semiMinorAxis: 7,
            material: color.withAlpha(0.25),
            height: 1,
            outline: true,
            outlineColor: color,
          },
          label: {
            text: "◇",
            font: "bold 28px sans-serif",
            fillColor: color,
            outlineColor: C.Color.WHITE,
            outlineWidth: 2,
            style: C.LabelStyle.FILL_AND_OUTLINE,
            disableDepthTestDistance: Infinity,
            pixelOffset: new C.Cartesian2(0, -10),
          },
        }),
      );
    }
    // A live aircraft follows received telemetry. Recorded paths belong to replay.
    if (run.live) return;
    const paths = [[]];
    for (const [begin, end, from, to] of plan.segments) {
      if (campus && !consecutiveSeconds(begin, end)) {
        paths.push([]);
        continue;
      }
      const path = paths.at(-1);
      if (!path.length) path.push(from);
      if (to.some((value, axis) => value !== path.at(-1)[axis])) path.push(to);
    }
    for (const points of paths) {
      if (points.length < 2) continue;
      routes.push(viewer.entities.add({
        polyline: {
          positions: points.map(world),
          arcType: C.ArcType.NONE,
          width: 3,
          material: new C.PolylineGlowMaterialProperty({ glowPower: 0.15, color }),
        },
      }));
    }
  });
  appendTelemetry(run.telemetry);
  return { entities, routes, appendTelemetry };
}
