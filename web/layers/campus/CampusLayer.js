import {addSharedCampus} from './SharedCampus.js';
export function addCampusLayer(C, viewer, run, world) {
  if(run.scenario.campus) return addSharedCampus(C,viewer,run.scenario,world);
  const buildings = [],
    routes = [];
  const color = (s) => C.Color.fromCssColorString(s);
  function box(x, y, z, w, d, h, fill) {
    const p = world([x, y, z]);
    const e = viewer.entities.add({
      position: p,
      orientation: C.Transforms.headingPitchRollQuaternion(
        p,
        new C.HeadingPitchRoll(),
      ),
      box: { dimensions: new C.Cartesian3(w, d, h), material: color(fill) },
    });
    buildings.push(e);
    return e;
  }
  function line(points, width, fill) {
    return viewer.entities.add({
      polyline: { positions: points.map(world), width, material: color(fill) },
    });
  }
  if (run.preview) {
    box(0, 0, -2, 550, 440, 3, "#829c73");
    box(0, 0, -3, 1100, 900, 2, "#6e8864");
    // Plazas and paths give the procedural campus a legible ground plan.
    for (const b of run.scenario.obstacles) {
      const x = (b.min[0] + b.max[0]) / 2,
        y = (b.min[1] + b.max[1]) / 2;
      box(
        x,
        y,
        0.12,
        b.max[0] - b.min[0] + 13,
        b.max[1] - b.min[1] + 13,
        0.2,
        "#c3c9ba",
      );
      box(x, y / 2, 0.18, 4, Math.abs(y), 0.2, "#b8c3ad");
    }
    viewer.entities.add({
      position: world([-160, -35, 0.5]),
      ellipse: {
        semiMajorAxis: 33,
        semiMinorAxis: 22,
        material: color("#679f9f"),
        height: 0.5,
        outline: true,
        outlineColor: color("#c8d3b9"),
      },
    });
    viewer.entities.add({
      position: world([-160, -35, 0.6]),
      ellipse: {
        semiMajorAxis: 28,
        semiMinorAxis: 17,
        material: color("#79b3b2"),
        height: 0.6,
      },
    });
    box(-160, -12, 1, 38, 4, 1, "#b7a686");
    for (let x = -200; x <= 200; x += 25) {
      box(x, 175, 0.5, 2, 7, 0.4, "#b8c3aa");
    }
    box(0, -28, 0.3, 77, 62, 0.4, "#a2b3b0");
    for (const x of [-26, 26]) box(x, -28, 1, 1, 44, 1, "#58c6da");
    for (const y of [-50, -6]) box(0, y, 1, 53, 1, 1, "#58c6da");
    for (let i = 0; i < 3; i++) {
      box(31 + i * 12, -71, 0.4, 10, 18, 0.4, "#a9b3b0");
      box(31 + i * 12, -71, 0.7, 8, 15, 0.2, "#bdc9c5");
    }

    for (const x of [-230, 0, 230]) box(x, 0, 0.05, 12, 420, 0.1, "#a6b0a7");
    for (const y of [-190, 0, 190]) box(0, y, 0.1, 530, 12, 0.2, "#a6b0a7");
    for (const x of [-230, 230])
      for (let y = -190; y < 190; y += 18)
        box(x, y, 0.2, 0.6, 8, 0.1, "#e9e9cc");
    box(0, -28, 6, 52, 38, 12, "#d9e4df");
    box(0, -28, 12.5, 55, 41, 1, "#72858b");
    viewer.entities.add({
      position: world([0, -28, 14]),
      ellipse: {
        semiMajorAxis: 10,
        semiMinorAxis: 10,
        material: color("#e2bc3f").withAlpha(0.75),
      },
      label: {
        text: "H",
        font: "bold 24px sans-serif",
        fillColor: color("#fff3a6"),
        pixelOffset: new C.Cartesian2(0, 0),
      },
    });
    viewer.entities.add({
      position: world([0, -28, 30]),
      label: {
        text: "OPERATIONS HUB",
        font: "bold 10px sans-serif",
        showBackground: true,
        backgroundColor: color("#103e69").withAlpha(0.95),
        backgroundPadding: new C.Cartesian2(10, 7),
        pixelOffset: new C.Cartesian2(0, 18),
        disableDepthTestDistance: Infinity,
      },
    });
    box(160, -145, 0.3, 85, 47, 0.3, "#548861");
    for (const y of [-166, -124])
      line(
        [
          [120, y, 1],
          [200, y, 1],
        ],
        2,
        "#e2e9cb",
      );
    for (const x of [120, 160, 200])
      line(
        [
          [x, -166, 1],
          [x, -124, 1],
        ],
        2,
        "#e2e9cb",
      );
    let seed = 42;
    const random = () => {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      return seed / 4294967296;
    };
    for (let i = 0; i < 280; i++) {
      const x = random() * 510 - 255,
        y = random() * 400 - 200;
      if (
        Math.abs(x) < 18 ||
        Math.abs(y) < 18 ||
        Math.abs(Math.abs(x) - 230) < 15 ||
        Math.abs(Math.abs(y) - 190) < 13 ||
        run.scenario.obstacles.some(
          (b) =>
            x > b.min[0] - 9 &&
            x < b.max[0] + 9 &&
            y > b.min[1] - 9 &&
            y < b.max[1] + 9,
        ) ||
        (Math.abs(x) < 40 && y > -60 && y < 15) ||
        (x > 112 && y < -115) ||
        (Math.abs(x + 160) < 38 && Math.abs(y + 35) < 29)
      )
        continue;
      const h = 4 + random() * 5;
      box(x, y, h / 2, 1.2, 1.2, h, "#75684a");
      viewer.entities.add({
        position: world([x, y, h + 2]),
        orientation: C.Transforms.headingPitchRollQuaternion(
          world([x, y, h + 2]),
          new C.HeadingPitchRoll(),
        ),
        ellipsoid: {
          radii: new C.Cartesian3(4, 4, 5),
          material: color(["#426d42", "#4c7c43", "#63894a"][i % 3]),
        },
      });
    }
  }
  for (const b of run.scenario.obstacles) {
    const [x, y, z] = b.min.map((v, i) => (v + b.max[i]) / 2);
    const [w, d, h] = b.max.map((v, i) => v - b.min[i]);
    box(x, y, z, w, d, h, "#e1e7df");
    box(x, y, b.max[2] + 0.6, w + 2, d + 2, 1.2, "#aebdc3");
    box(x, y, b.max[2] + 1.4, w - 6, d - 6, 0.4, "#c9d3d6");
    for (let dx = -w / 2 + 10; dx < w / 2 - 8; dx += 13) {
      box(x + dx, y, b.max[2] + 2.1, 9, 15, 0.7, "#5b7c92");
      for (let n = -5; n <= 5; n += 5)
        box(x + dx, y + n, b.max[2] + 2.5, 9, 0.25, 0.1, "#9cb6c9");
    }
    box(x, b.min[1] - 0.8, 2.5, 8, 1.2, 5, "#4f7988");
    box(x, b.min[1] - 3, 5.5, 12, 6, 0.7, "#e8eadd");
    for (let level = 6; level < h - 2; level += 6) {
      box(x, b.min[1] - 0.15, level, w - 6, 0.3, 2.5, "#668a99");
      box(b.max[0] + 0.15, y, level, 0.3, d - 6, 2.5, "#7394a0");
    }
    for (let dx = -w / 2 + 8; dx < w / 2; dx += 9)
      box(x + dx, b.min[1] - 0.4, h / 2, 1, 0.6, h, "#dbe5e7");
    viewer.entities.add({
      position: world([x, y, b.max[2] + 7]),
      label: {
        text: b.id,
        font: "11px sans-serif",
        showBackground: true,
        backgroundColor: color("#223b39").withAlpha(0.8),
        backgroundPadding: new C.Cartesian2(8, 5),
        scaleByDistance: new C.NearFarScalar(250, 1, 900, 0.7),
        disableDepthTestDistance: Infinity,
      },
    });
  }
  for (const [a, b] of run.scenario.edges)
    routes.push(
      line([run.scenario.nodes[a], run.scenario.nodes[b]], 2, "#c4dfce"),
    );
  return { buildings, routes };
}
