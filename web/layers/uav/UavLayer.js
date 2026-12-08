export const routeColors = ["#00d99a", "#ffab42", "#39b7ff", "#b878ff"];
export const droneImage =
  "data:image/svg+xml;charset=utf-8," +
  encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" width="160" height="110" viewBox="0 0 160 110"><g stroke="#22374c" stroke-width="7" stroke-linecap="round"><path d="M45 32L115 74M115 32L45 74"/></g><g fill="#edf7ff" stroke="#8da6b8" stroke-width="2"><ellipse cx="40" cy="30" rx="31" ry="8"/><ellipse cx="120" cy="30" rx="31" ry="8"/><ellipse cx="40" cy="76" rx="31" ry="8"/><ellipse cx="120" cy="76" rx="31" ry="8"/><path d="M57 42Q80 30 103 42L99 62Q80 74 61 62Z"/></g><path d="M68 67v22m24-22v22" stroke="#21354b" stroke-width="4"/><rect x="69" y="76" width="23" height="23" rx="3" fill="#d7a65a"/><path d="M80 76v23" stroke="#ffe4ad" stroke-width="3"/><ellipse cx="80" cy="49" rx="12" ry="7" fill="#d6e4ef"/><circle cx="80" cy="60" r="4" fill="#26aaff"/></svg>`,
  );
export function addUavLayer(C, viewer, run, world, start, at) {
  const entities = [],
    routes = [];
  run.plans.forEach((plan, i) => {
    const rows = run.telemetry.filter((r) => r.uav_id === plan.uav_id);
    if (!rows.length) return;
    const position = new C.SampledPositionProperty();
    rows.forEach((r) =>
      position.addSample(at(r.time_s), world([r.x, r.y, r.z])),
    );
    position.forwardExtrapolationType = C.ExtrapolationType.HOLD;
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
        label: {
          text: plan.uav_id,
          font: "bold 11px sans-serif",
          pixelOffset: new C.Cartesian2(0, -34),
          showBackground: true,
          backgroundColor: color.withAlpha(0.9),
          backgroundPadding: new C.Cartesian2(8, 5),
          fillColor: C.Color.WHITE,
          disableDepthTestDistance: Infinity,
        },
        ellipse: {
          semiMajorAxis: 5,
          semiMinorAxis: 5,
          material: color.withAlpha(0.4),
          height: 1,
        },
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
    const points = plan.segments
      .flatMap((s) => [s[2], s[3]])
      .filter((p, j, a) => !j || p.some((v, k) => v !== a[j - 1][k]));
    if (points.length > 1)
      routes.push(
        viewer.entities.add({
          polyline: {
            positions: points.map(world),
            arcType: C.ArcType.NONE,
            width: 3,
            material: new C.PolylineGlowMaterialProperty({
              glowPower: 0.15,
              color,
            }),
          },
        }),
      );
  });
  return { entities, routes };
}
