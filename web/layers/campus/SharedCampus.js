import { campusModelAxes } from "../../app/campus-frame.js";

const assets = "assets/campus/";
const modelFiles = ["utc-campus.glb", "extension.glb", "stands.glb"];

export function addCampusBoundary(C, viewer, world, bounds) {
  const [west, south] = bounds.min;
  const [east, north] = bounds.max;
  const corners = [[west,south], [east,south], [east,north], [west,north]];
  const color = value => C.Color.fromCssColorString(value);
  viewer.entities.add({polyline:{
    positions:[...corners, corners[0]].map(([x,y]) => world([x,y,0.1])),
    arcType:C.ArcType.NONE, width:2, material:color("#385f62").withAlpha(0.85),
  }});
}

export async function loadCampusModels(C, scene, frame) {
  const fetched = await Promise.allSettled(modelFiles.map(file => C.Model.fromGltfAsync({
    url: assets + file,
    modelMatrix: frame,
    ...campusModelAxes(C),
    imageBasedLighting: new C.ImageBasedLighting({
      imageBasedLightingFactor: new C.Cartesian2(1.2, 1),
    }),
  })));
  const models = fetched.flatMap(entry => entry.status === "fulfilled" ? [entry.value] : []);
  const failure = fetched.find(entry => entry.status === "rejected");
  if (failure) {
    models.forEach(model => model.destroy());
    throw failure.reason;
  }
  const ready = Promise.all(models.map(model => new Promise((resolve, reject) => {
    scene.primitives.add(model);
    const removeError = model.errorEvent.addEventListener(reject);
    if (model.ready) {
      removeError();
      resolve();
    } else {
      const removeReady = model.readyEvent.addEventListener(() => {
        removeError();
        removeReady();
        resolve();
      });
    }
  })));
  // In request-render mode a paused shift can otherwise stop advancing a
  // model's loading pipeline between async decode and GPU upload.
  const loadingPulse = setInterval(() => scene.requestRender(), 60);
  scene.requestRender();
  try {
    await ready;
  } catch (error) {
    models.forEach(model => scene.primitives.remove(model));
    throw error;
  } finally {
    clearInterval(loadingPulse);
  }
  return models;
}

// Offset in local metres before projecting into Cesium.
export function corridorLines(a, b, edge) {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const length = Math.hypot(dx, dy);
  if (edge.kind !== "corridor" || !length || !Number.isFinite(edge.width) || edge.width <= 0) {
    return [[a, b]];
  }
  const offset = edge.width / (2 * length);
  return [-offset, offset].map(scale =>
    [a, b].map(([x, y, z]) => [x - dy * scale, y + dx * scale, z])
  );
}

export function addCorridorNetwork(C, scene, edges, nodes, levels, world, opacity) {
  const geometryInstances = edges.flatMap(edge => {
    const lines = corridorLines(nodes(edge.a), nodes(edge.b), edge);
    return lines.map(([a, b]) => new C.GeometryInstance({
      geometry: new C.PolylineGeometry({
        positions: [world(a), world(b)],
        width: lines.length === 2 ? 1.3 : 1,
        arcType: C.ArcType.NONE,
        vertexFormat: C.PolylineColorAppearance.VERTEX_FORMAT,
      }),
      attributes: {
        color: C.ColorGeometryInstanceAttribute.fromColor(C.Color.fromCssColorString(
          levels[edge.level]?.color ?? "#77948b",
        ).withAlpha(opacity)),
      },
    }));
  });
  return scene.primitives.add(new C.Primitive({
    geometryInstances,
    appearance: new C.PolylineColorAppearance({ translucent: true }),
    allowPicking: false,
  }));
}

export function addCampusPad(C, viewer, world, pad) {
  const color = value => C.Color.fromCssColorString(value);
  const charging = pad.role === "charge";
  const marker = viewer.entities.add({
    position: world([pad.position[0], pad.position[1], pad.surface_z]),
    point: {
      pixelSize: pad.id === "hub" ? 12 : charging ? 9 : 7,
      color: color(pad.id === "hub" ? "#e8bb63" : charging ? "#79dafa" : "#edf7d8"),
      outlineColor: color("#366f59"),
      outlineWidth: 2,
    },
    label: {
      text: charging ? `${pad.code} • Sạc` : pad.code,
      font: "11px sans-serif",
      fillColor: color("#345f49"),
      showBackground: true,
      backgroundColor: C.Color.WHITE.withAlpha(0.9),
      pixelOffset: new C.Cartesian2(0, 18),
      distanceDisplayCondition: new C.DistanceDisplayCondition(0, 220),
    },
  });
  marker.buildingId = pad.building_id;
  return marker;
}

export async function addSharedCampus(C, viewer, config, world, {routes: showRoutes = true} = {}) {
  const response = await fetch(assets + "network.json");
  if (!response.ok) throw new Error("Không tải được mạng campus.");
  const current = await response.json();
  if (current.sha256 !== config.campus.sha256) {
    throw new Error("Phiên dùng phiên bản campus khác. Hãy tạo phiên mới hoặc dùng đúng bộ assets của replay.");
  }
  const scene = viewer.scene;
  const frame = C.Transforms.eastNorthUpToFixedFrame(world([0, 0, 0]));
  const models = await loadCampusModels(C, scene, frame);
  const zones = config.campus.layout.no_fly_zones.map(zone => {
    const center = world(zone.min.map((value, i) => (value + zone.max[i]) / 2));
    return viewer.entities.add({
      position: center,
      orientation: C.Transforms.headingPitchRollQuaternion(center, new C.HeadingPitchRoll()),
      box: {
        dimensions: new C.Cartesian3(...zone.max.map((value, i) => value - zone.min[i])),
        material: C.Color.fromCssColorString("#e76e62").withAlpha(0.085),
        outline: true,
        outlineColor: C.Color.fromCssColorString("#e76e62").withAlpha(0.65),
      },
    });
  });
  const pads = config.campus.pads.map(pad => addCampusPad(C, viewer, world, pad));
  const routes = [];
  function setAirspaceVisible(visible) {
    for (const zone of zones) zone.show = visible;
    if (routes.length) {
      routes[0].show = visible;
      return;
    }
    if (!visible) return;
    const approach = config.campus.operations_hub?.approaches.map(([a,b]) => ({a,b,kind:"vertical"})) ?? [];
    routes.push(addCorridorNetwork(C, scene, [...current.edge_metadata, ...approach].map(edge => ({
      ...edge, level: current.layout.levels.findIndex(level => level.z === config.nodes[edge.a][2]),
    })), id => config.nodes[id], current.layout.levels, world, 0.14));
  }
  if (showRoutes) setAirspaceVisible(true);
  return {
    buildings: [...models, ...pads],
    padMarkers: new Map(config.campus.pads.map((pad, index) => [pad.node, pads[index]])),
    zones,
    routes,
    setAirspaceVisible,
    dispose() {
      for (const primitive of [...models, ...routes]) scene.primitives.remove(primitive);
      for (const entity of [...zones, ...pads]) viewer.entities.remove(entity);
    },
  };
}
