import { buildNetwork, planRoute, routePosition } from "./campus-network.js";
import { campusModelAxes } from "./campus-frame.js";
const $ = (id) => document.getElementById(id);
let viewer;
async function start() {
  const C = window.Cesium;
  if (!C) throw new Error("Không tải được thư viện 3D.");
  const read = async (path) => {
    const r = await fetch(path);
    if (!r.ok) throw new Error(`Không tải được ${path}`);
    return r.json();
  };
  const [metadata, layout, source] = await Promise.all(
    ["metadata.json", "airspace.json", "collision-source.json"].map((f) =>
      read("assets/campus/" + f),
    ),
  );
  const network = buildNetwork(layout, source),
    closed = new Set();
  viewer = new C.Viewer("campus-viewer", {
    baseLayer: false,
    globe: false,
    skyBox: false,
    skyAtmosphere: false,
    baseLayerPicker: false,
    geocoder: false,
    homeButton: false,
    sceneModePicker: false,
    navigationHelpButton: false,
    animation: false,
    timeline: false,
    fullscreenButton: false,
    infoBox: false,
    selectionIndicator: false,
    requestRenderMode: true,
  });
  viewer.scene.backgroundColor = C.Color.fromCssColorString("#e8eee9");
  viewer.scene.fog.enabled = false;
  viewer.resolutionScale = Math.min(devicePixelRatio, 1.5);
  const control = viewer.scene.screenSpaceCameraController;
  control.minimumZoomDistance = 8;
  control.maximumZoomDistance = 2200;
  viewer.scene.light = new C.DirectionalLight({
    direction: new C.Cartesian3(-1, -0.6, -0.8),
    intensity: 2.2,
  });
  const frame = C.Transforms.eastNorthUpToFixedFrame(
    C.Cartesian3.fromDegrees(0, 0, 0),
  );
  const world = (p) =>
    C.Matrix4.multiplyByPoint(
      frame,
      C.Cartesian3.fromArray(p),
      new C.Cartesian3(),
    );
  const color = (s) => C.Color.fromCssColorString(s);
  let followUav = false;
  let target = [0, 0, 22],
    range = 1000,
    heading = 135,
    pitch = -48;
  const fly = () => {
    viewer.camera.lookAt(
      world(target),
      new C.HeadingPitchRange(
        C.Math.toRadians(heading),
        C.Math.toRadians(pitch),
        range,
      ),
    );
    viewer.scene.requestRender();
  };
  const focus = (p, r = 180) => {
    followUav = false;
    target = p;
    range = r;
    pitch = -45;
    fly();
  };
  $("overview").onclick = () => {
    followUav = false;
    target = [0, 0, 22];
    range = 1000;
    pitch = -48;
    heading = 135;
    fly();
    document.querySelector(".scene-title").hidden = false;
  };
  $("top-view").onclick = () => {
    followUav = false;
    target = [0, 0, 0];
    range = 900;
    pitch = -89;
    heading = 0;
    fly();
  };
  $("rotate-view").onclick = () => {
    heading += 45;
    fly();
  };
  $("zoom-in").onclick = () => {
    viewer.camera.zoomIn(60);
    viewer.scene.requestRender();
  };
  $("zoom-out").onclick = () => {
    viewer.camera.zoomOut(60);
    viewer.scene.requestRender();
  };
  fly();
  $("load-detail").textContent =
    `Mô hình nguồn ${(metadata.glb_bytes / 1048576).toFixed(1)} MB + khu mở rộng`;
  const models = await Promise.all(
    ["utc-campus.glb", "extension.glb", "stands.glb"].map((url) =>
      C.Model.fromGltfAsync({
        ...campusModelAxes(C),
        url: "assets/campus/" + url,
        modelMatrix: frame,
        imageBasedLighting: new C.ImageBasedLighting({
          imageBasedLightingFactor: new C.Cartesian2(1.2, 1),
        }),
      }),
    ),
  );
  let readyCount = 0;
  for (const model of models) {
    viewer.scene.primitives.add(model);
    model.errorEvent.addEventListener(showError);
    const ready = () => {
      readyCount++;
      if (readyCount === models.length) $("loading").hidden = true;
    };
    if (model.ready) ready();
    else model.readyEvent.addEventListener(ready);
  }
  const box = (b, fill, alpha, outline) => {
    const p = b.min.map((v, i) => (v + b.max[i]) / 2);
    return viewer.entities.add({
      position: world(p),
      orientation: C.Transforms.headingPitchRollQuaternion(
        world(p),
        new C.HeadingPitchRoll(),
      ),
      box: {
        dimensions: new C.Cartesian3(...b.max.map((v, i) => v - b.min[i])),
        material: color(fill).withAlpha(alpha),
        outline: true,
        outlineColor: color(outline || fill).withAlpha(0.65),
      },
    });
  };
  const label = (p, text, fill, always = false) =>
    viewer.entities.add({
      position: world(p),
      label: {
        text,
        font: "11px sans-serif",
        fillColor: color(fill),
        showBackground: true,
        backgroundColor: C.Color.WHITE.withAlpha(0.92),
        horizontalOrigin: C.HorizontalOrigin.CENTER,
        verticalOrigin: C.VerticalOrigin.BOTTOM,
        backgroundPadding: new C.Cartesian2(7, 5),
        pixelOffset: new C.Cartesian2(0, -10),
        distanceDisplayCondition: new C.DistanceDisplayCondition(
          0,
          always ? 10000 : 800,
        ),
        disableDepthTestDistance: Infinity,
      },
    });
  const labels = [],
    zones = [],
    bounds = [],
    junctions = [],
    edgeEntities = new Map();
  const selectedBox = box(
    { min: [0, 0, 0], max: [1, 1, 1] },
    "#d6efb5",
    0.1,
    "#5c9d54",
  );
  selectedBox.show = false;
  function selectBuilding(b) {
    document.querySelector(".scene-title").hidden = true;
    focus(
      b.min.map((v, i) => (v + b.max[i]) / 2),
      Math.max(100, Math.hypot(b.max[0] - b.min[0], b.max[1] - b.min[1]) * 3),
    );
    const detail = $("place-detail");
    detail.hidden = false;
    detail.replaceChildren();
    const title = document.createElement("strong");
    title.textContent = b.name;
    detail.append(title);
    const body = document.createElement("div");
    const stand = layout.pads.find(p=>p.building_id===b.id);
    body.textContent = `${stand ? `Bãi đỗ ${stand.code} · dưới đất · X=${stand.position[0]}, Y=${stand.position[1]}, mặt bãi Z=${stand.surface_z.toFixed(2)} m. ` : ""}${b.height.toFixed(1)} m chiều cao · đỉnh mái Z=${b.max[2].toFixed(1)} m. ${b.provenance === "source-geometry" ? "Đo từ geometry nguồn, chưa khảo sát." : `Khu bổ sung giả lập · ${b.floors} tầng thiết kế.`}`;
    detail.append(body);
    const pad = layout.pads.find((p) => p.building_id === b.id);
    if (pad) {
      const action = document.createElement("button");
      action.className = "text-button";
      action.textContent = "Chọn làm điểm giao →";
      action.onclick = () => {
        $("destination").value = pad.id;
        if ($("origin").value === pad.id) $("origin").value = "hub";
        selectTab("mission");
        updateRoute();
      };
      detail.append(action);
      const viewStand = document.createElement("button");
      viewStand.className = "text-button";
      viewStand.textContent = `Xem bãi đỗ ${pad.code} ↗`;
      viewStand.onclick = () => { focus(pad.position,35); pitch=-65; fly(); };
      detail.append(viewStand);
    }
    selectedBox.position = world(b.min.map((v, i) => (v + b.max[i]) / 2));
    selectedBox.orientation = C.Transforms.headingPitchRollQuaternion(
      world(b.min.map((v, i) => (v + b.max[i]) / 2)),
      new C.HeadingPitchRoll(),
    );
    selectedBox.box.dimensions = new C.Cartesian3(
      ...b.max.map((v, i) => v - b.min[i] + 1),
    );
    selectedBox.show = true;
    viewer.scene.requestRender();
    document
      .querySelectorAll(".landmark")
      .forEach((e) => e.classList.toggle("active", e.dataset.id === b.id));
  }
  const sorted = [...layout.buildings].sort(
    (a, b) =>
      a.provenance.localeCompare(b.provenance) ||
      a.name.localeCompare(b.name, "vi"),
  );
  for (const b of sorted) {
    const button = document.createElement("button");
    button.className = "landmark";
    button.dataset.id = b.id;
    const name = document.createElement("strong");
    name.textContent = b.id === "a1" ? "Tòa A · Nhà A1" : b.name;
    const sub = document.createElement("small");
    sub.textContent =
      b.provenance === "source-geometry"
        ? "Geometry nguồn"
        : "Khu mở rộng giả lập";
    name.append(sub);
    const badge = document.createElement("span");
    badge.className =
      "height-chip " + (b.height > 50 ? "high" : b.height > 24 ? "mid" : "low");
    badge.textContent = b.height.toFixed(1) + " m";
    button.append(name, badge);
    button.onclick = () => selectBuilding(b);
    $("landmarks").append(button);
    const p = [
      (b.min[0] + b.max[0]) / 2,
      (b.min[1] + b.max[1]) / 2,
      b.max[2] + 5,
    ];
    const entity = label(
      p,
      `${b.id === "a1" ? "Tòa A · A1" : b.name}\n${b.height.toFixed(1)} m`,
      b.height > 50 ? "#8360a6" : "#315746",
    );
    entity.buildingId = b.id;
    entity.localPoint = p;
    entity.labelWidth = Math.min(175, Math.max(80, b.name.length * 6));
    labels.push(entity);
  }
  for (const z of layout.no_fly_zones) {
    zones.push(box(z, "#e76e62", 0.085));
    zones.push(
      label(
        [(z.min[0] + z.max[0]) / 2, (z.min[1] + z.max[1]) / 2, z.max[2] + 3],
        z.name + "\n0–" + z.max[2] + " m",
        "#a8574c",
      ),
    );
    const button = document.createElement("button");
    button.className = "zone-card";
    const title = document.createElement("strong");
    title.textContent = z.name;
    const text = document.createElement("span");
    text.textContent = `0–${z.max[2]} m · ${z.reason}`;
    button.append(title, text);
    button.onclick = () =>
      focus(
        z.min.map((v, i) => (v + z.max[i]) / 2),
        230,
      );
    $("zone-list").append(button);
  }
  for (const b of source.obstacles) {
    const entity = box(b, "#e4b06e", 0.025);
    entity.show = false;
    bounds.push(entity);
  }
  for (const e of network.edges) {
    const a = network.nodes.get(e.a),
      b = network.nodes.get(e.b),
      shade = layout.levels[Math.max(0, a.level)]?.color || "#77948b";
    const entity = viewer.entities.add({
      polyline: {
        positions: [world(a.p), world(b.p)],
        width: e.kind === "vertical" ? 1 : 1.4,
        arcType: C.ArcType.NONE,
        material: color(shade).withAlpha(e.kind === "access" ? 0.3 : 0.22),
      },
    });
    edgeEntities.set(e.id, entity);
  }
  for (const n of network.nodes.values()) {
    if (n.level < 0) continue;
    const entity = viewer.entities.add({
      position: world(n.p),
      show: false,
      point: {
        pixelSize: 4,
        color: color(layout.levels[n.level].color).withAlpha(0.7),
      },
    });
    junctions.push(entity);
  }
  for (const p of layout.pads) {
    const isHub = p.id === "hub";
    viewer.entities.add({
      position: world([p.position[0],p.position[1],p.surface_z]),
      buildingId: p.building_id,
      point: {
        pixelSize: isHub ? 12 : 7,
        color: color(isHub ? "#e8bb63" : "#edf7d8"),
        outlineColor: color("#366f59"),
        outlineWidth: 2,
      },
      label: {
        text: p.code,
        font: "11px sans-serif",
        fillColor: color("#345f49"),
        showBackground: true,
        backgroundColor: C.Color.WHITE.withAlpha(0.9),
        pixelOffset: new C.Cartesian2(0, 18),
        disableDepthTestDistance: 0,
        distanceDisplayCondition: new C.DistanceDisplayCondition(0, 220),
      },
    });
  }
  const normalize = (s) =>
    s
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/đ/g, "d")
      .toLowerCase();
  $("landmark-search").oninput = (e) => {
    let visible = 0;
    document.querySelectorAll(".landmark").forEach((b) => {
      b.hidden = !normalize(b.textContent).includes(normalize(e.target.value));
      if (!b.hidden) visible++;
    });
    $("empty-search").hidden = visible > 0;
  };
  function selectTab(name) {
    for (const id of ["mission", "places", "airspace"]) {
      $("tab-" + id).setAttribute("aria-selected", String(id === name));
      $("tab-" + id).tabIndex = id === name ? 0 : -1;
      $("panel-" + id).hidden = id !== name;
    }
  }
  for (const id of ["mission", "places", "airspace"]) {
    $("tab-" + id).onclick = () => selectTab(id);
    $("tab-" + id).onkeydown = (e) => {
      if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
        const ids = ["mission", "places", "airspace"];
        const next =
          ids[(ids.indexOf(id) + (e.key === "ArrowRight" ? 1 : 2)) % 3];
        selectTab(next);
        $("tab-" + next).focus();
        e.preventDefault();
      }
    };
  }
  selectTab("mission");
  const toggle = (id, items) => {
    $(id).onchange = (e) => {
      for (const item of items) item.show = e.target.checked;
      viewer.scene.requestRender();
    };
  };
  toggle("show-network", [...edgeEntities.values()]);
  toggle("show-zones", zones);
  toggle("show-obstacles", bounds);
  toggle("show-junctions", junctions);
  let labelsEnabled = true;
  $("show-labels").onchange = (e) => {
    labelsEnabled = e.target.checked;
    viewer.scene.requestRender();
  };
  viewer.scene.preRender.addEventListener(() => {
    const occupied = [];
    const priority = (e) =>
      [$("origin").value, $("destination").value, "hub"].indexOf(e.buildingId);
    for (const entity of [...labels].sort(
      (a, b) =>
        (priority(a) < 0 ? 99 : priority(a)) -
        (priority(b) < 0 ? 99 : priority(b)),
    )) {
      const screen = C.SceneTransforms.worldToWindowCoordinates(
        viewer.scene,
        world(entity.localPoint),
      );
      let show =
        labelsEnabled &&
        !(followUav && Math.hypot(...entity.localPoint.map((v,i)=>v-target[i])) < 20) &&
        !!screen &&
        C.Cartesian3.distance(
          world(entity.localPoint),
          viewer.camera.positionWC,
        ) < 900;
      if (show) {
        const w = entity.labelWidth;
        const box = {
          x: screen.x - w / 2 - 5,
          y: screen.y - 48,
          w: w + 10,
          h: 42,
        };
        show =
          box.x >= 0 &&
          box.x + box.w < viewer.scene.canvas.clientWidth &&
          box.y >= 10 &&
          box.y + box.h < viewer.scene.canvas.clientHeight - 140 &&
          !occupied.some(
            (b) =>
              box.x < b.x + b.w &&
              box.x + box.w > b.x &&
              box.y < b.y + b.h &&
              box.y + box.h > b.y,
          );
        if (show) occupied.push(box);
      }
      entity.show = show;
    }
  });
  const pick = new C.ScreenSpaceEventHandler(viewer.scene.canvas);
  pick.setInputAction((e) => {
    const id = viewer.scene.pick(e.position)?.id?.buildingId;
    if (id) {
      selectTab("places");
      selectBuilding(layout.buildings.find((b) => b.id === id));
    }
  }, C.ScreenSpaceEventType.LEFT_CLICK);
  for (const id of ["origin", "destination"])
    for (const p of layout.pads) {
      const option = document.createElement("option");
      option.value = p.id;
      option.textContent = `${p.name} · ${p.code}`;
      $(id).append(option);
    }
  $("origin").value = "medical";
  $("destination").value = "a1";
  let route = null,
    routeEntities = [],
    flightTime = 0,
    playing = false,
    lastTick = 0,
    rafId = 0,
    downloadUrl;
  const drone = viewer.entities.add({
    show: false,
    position: world([0, 0, 0]),
    orientation: C.Transforms.headingPitchRollQuaternion(world([0,0,0]), new C.HeadingPitchRoll()),
    model: { uri: 'assets/campus/uav.glb', scale: 1 },

  });
  function stopPlayback() {
    playing = false;
    cancelAnimationFrame(rafId);
    $("play-route").textContent = "▶ Bay thử tuyến";
  }
  function flight() {
    if (!route) return;
    const state = routePosition(route, flightTime);
    drone.position = world(state.point);
    drone.show = true;
    if (followUav) {
      target = state.point;
      range = 70;
      pitch = -65;
      fly();
    }
    $("flight-slider").value = flightTime;
    $("flight-time").value =
      `${flightTime.toFixed(0)} / ${route.duration.toFixed(0)} s`;
    $("flight-state").textContent =
      flightTime >= route.duration
        ? `Đã hạ cánh tại ${layout.pads.find(p=>p.id === $("destination").value).code} · UAV đậu dưới đất.`
        : `${flightTime === 0 ? "Đang đậu tại bãi xuất phát" : state.leg === 0 ? "Đang cất cánh thẳng đứng" : state.leg === route.legs.length-1 ? "Đang hạ cánh xuống bãi đỗ" : "Đang bay trong hành lang"} · Chặng ${state.leg + 1}/${route.legs.length} · Z=${state.point[2].toFixed(1)} m. Minh họa 4×.`;
    viewer.scene.requestRender();
  }
  $("follow-uav").onclick = () => {
    followUav = true;
    document.querySelector(".scene-title").hidden = true;
    flight();
  };
  function tick(now) {
    if (playing && route) {
      flightTime = Math.min(
        route.duration,
        flightTime + ((now - lastTick) / 1000) * 4,
      );
      flight();
      if (flightTime >= route.duration) stopPlayback();
    }
    lastTick = now;
    if (playing) rafId = requestAnimationFrame(tick);
  }
  $("play-route").onclick = () => {
    if (!route) return;
    if (playing) {
      stopPlayback();
      return;
    }
    if (flightTime >= route.duration) flightTime = 0;
    playing = true;
    lastTick = performance.now();
    $("play-route").textContent = "Ⅱ Tạm dừng";
    rafId = requestAnimationFrame(tick);
  };
  $("reset-route").onclick = () => {
    stopPlayback();
    flightTime = 0;
    flight();
  };
  $("flight-slider").oninput = (e) => {
    stopPlayback();
    flightTime = Math.min(route.duration, Number(e.target.value));
    flight();
  };
  $("hub-origin").onclick = () => {
    $("origin").value = "hub";
    if ($("destination").value === "hub") $("destination").value = "a1";
    updateRoute();
  };
  function routeView() {
    if (!route) return;
    const min = [0, 1, 2].map((i) =>
        Math.min(...route.points.map((p) => p[i])),
      ),
      max = [0, 1, 2].map((i) => Math.max(...route.points.map((p) => p[i])));
    focus(
      min.map((v, i) => (v + max[i]) / 2),
      Math.max(200, Math.hypot(...min.map((v, i) => v - max[i])) * 2),
    );
    document.querySelector(".scene-title").hidden = true;
  }
  $("route-view").onclick = routeView;
  function updateRoute() {
    document.querySelector(".mission-heading h3").textContent =
      $("origin").value === "medical" && $("destination").value === "a1"
        ? "Vật tư y tế đến Tòa A"
        : `${layout.pads.find((p) => p.id === $("origin").value).name} → ${layout.pads.find((p) => p.id === $("destination").value).name}`;
    stopPlayback();
    flightTime = 0;
    routeEntities.forEach((e) => viewer.entities.remove(e));
    routeEntities = [];
    route = planRoute(
      network,
      $("origin").value,
      $("destination").value,
      closed,
    );
    $("reopen").hidden = closed.size === 0;
    $("route-legs").replaceChildren();
    $("altitude-profile").replaceChildren();
    $("play-route").disabled = !route;
    $("flight-slider").disabled = !route;
    if (downloadUrl) {
      URL.revokeObjectURL(downloadUrl);
      downloadUrl = null;
    }
    $("download-plan").hidden = !route;
    if (!route) {
      $("route-status").className = "route-status error";
      $("route-status").textContent =
        $("origin").value === $("destination").value
          ? "Chọn hai điểm khác nhau."
          : "Không có hành lang nối hai điểm với các đoạn đang đóng. Hãy mở lại đoạn hoặc đổi điểm giao.";
      for (const id of [
        "route-distance",
        "route-altitude",
        "route-duration",
        "route-segments",
      ])
        $(id).textContent = "—";
      drone.show = false;
      $("flight-state").textContent =
        "Không có tuyến khả dụng; không vẽ đường xuyên vùng cấm.";
      viewer.scene.requestRender();
      return;
    }
    $("route-status").className = "route-status";
    $("route-status").textContent =
      `✓ Tuyến khả dụng · ${route.legs.length} chặng đã kiểm tra bao vật cản${closed.size ? " · đã tính lại sau đóng đoạn" : ""}`;
    $("route-distance").textContent = Math.round(route.length) + " m";
    $("route-altitude").textContent = Math.round(route.maxAltitude) + " m";
    $("route-duration").textContent = Math.round(route.duration) + " s";
    $("route-segments").textContent = route.legs.length + " CHẶNG";
    $("flight-slider").max = Math.ceil(route.duration * 10) / 10;
    const positions = route.points.map(world);
    routeEntities.push(
      viewer.entities.add({
        polyline: {
          positions,
          width: 5,
          arcType: C.ArcType.NONE,
          material: new C.PolylineGlowMaterialProperty({
            glowPower: 0.18,
            color: color("#f5c277"),
          }),
        },
      }),
    );
    // Straight local-frame cylinders, never geodesic/extruded bends that depart from the validated segments.
    route.legs.forEach((leg, i) => {
      const a = positions[i], b = positions[i + 1];
      const delta = C.Cartesian3.normalize(C.Cartesian3.subtract(b,a,new C.Cartesian3()), new C.Cartesian3());
      const axis = C.Cartesian3.cross(C.Cartesian3.UNIT_Z, delta, new C.Cartesian3());
      const q = delta.z < -0.999999
        ? C.Quaternion.fromAxisAngle(C.Cartesian3.UNIT_X, Math.PI)
        : C.Quaternion.normalize(new C.Quaternion(axis.x,axis.y,axis.z,1+delta.z),new C.Quaternion());
      routeEntities.push(viewer.entities.add({
        position: C.Cartesian3.midpoint(a,b,new C.Cartesian3()), orientation:q,
        cylinder:{length:leg.length,topRadius:leg.width/2,bottomRadius:leg.width/2,
          material:color(leg.kind==='approach'||leg.kind==='vertical'?'#67c5c1':'#e9bb6d').withAlpha(.17),slices:12},
      }));
    });
    route.points.forEach((p, i) =>
      routeEntities.push(
        viewer.entities.add({
          position: world(p),
          point: {
            pixelSize: 6,
            color: color("#fff3c9"),
            outlineColor: color("#ba8c44"),
            outlineWidth: 1,
          },
          label: {
            distanceDisplayCondition: new C.DistanceDisplayCondition(0, 550),
            text: i === 0 || i === route.points.length - 1 ? "" : String(i + 1).padStart(2, "0"),
            font: "9px sans-serif",
            fillColor: color("#73552b"),
            showBackground: true,
            backgroundColor: C.Color.WHITE.withAlpha(0.85),
            pixelOffset: new C.Cartesian2(0, -14),
            disableDepthTestDistance: Infinity,
          },
        }),
      ),
    );
    let distance = 0;
    const profile = route.points.map((p, i) => {
      if (i) distance += route.legs[i - 1].length;
      return `${12 + (distance / route.length) * 256},${68 - (p[2] / 130) * 57}`;
    });
    const ns = "http://www.w3.org/2000/svg";
    for (const z of [35, 65, 105]) {
      const line = document.createElementNS(ns, "line");
      for (const [k, v] of Object.entries({
        x1: 10,
        x2: 270,
        y1: 68 - (z / 130) * 57,
        y2: 68 - (z / 130) * 57,
        stroke: "#dce6d9",
        "stroke-dasharray": "3 4",
      }))
        line.setAttribute(k, v);
      $("altitude-profile").append(line);
    }
    const poly = document.createElementNS(ns, "polyline");
    poly.setAttribute("points", profile.join(" "));
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", "#69a07a");
    poly.setAttribute("stroke-width", "2");
    $("altitude-profile").append(poly);
    route.legs.forEach((e, i) => {
      const li = document.createElement("li"),
        button = document.createElement("button"),
        close = document.createElement("button");
      button.className = "leg-focus";
      button.textContent = `${i + 1}. ${e.kind === 'approach' ? 'Trục tiếp cận' : e.kind === 'vertical' ? 'Đổi tầng' : 'Bay ngang'} · Z ${route.points[i][2].toFixed(0)} → ${route.points[i + 1][2].toFixed(0)} m · ${e.length.toFixed(0)} m · rộng ${e.width} m`;
      button.onclick = () =>
        focus(
          route.points[i].map((v, j) => (v + route.points[i + 1][j]) / 2),
          160,
        );
      close.className = "leg-close";
      close.textContent = "Đóng";
      close.setAttribute("aria-label", `Đóng chặng ${i + 1}`);
      close.onclick = () => {
        closed.add(e.id);
        edgeEntities.get(e.id).polyline.material = color("#ed7863");
        edgeEntities.get(e.id).polyline.width = 3;
        updateRoute();
      };
      li.append(button, close);
      $("route-legs").append(li);
    });
    const exported = {
      schema_version: "campus-airspace-1",
      source: "designed_simulation",
      georeferenced: false,
      dimensions_verified: false,
      units: layout.units,
      clearance_m: layout.clearance_m,
      from: $("origin").value,
      to: $("destination").value,
      route,
      closed_edges: [...closed],
      network: { nodes: [...network.nodes.values()], edges: network.edges },
      buildings: layout.buildings,
      obstacles: layout.obstacles,
      no_fly_zones: layout.no_fly_zones,
      source_collision: source,
    };
    downloadUrl = URL.createObjectURL(
      new Blob([JSON.stringify(exported, null, 2)], {
        type: "application/json",
      }),
    );
    $("download-plan").href = downloadUrl;
    flight();
  }
  $("origin").onchange = updateRoute;
  $("destination").onchange = updateRoute;
  $("reopen").onclick = () => {
    for (const id of closed) {
      const e = network.edges.find((e) => e.id === id),
        n = network.nodes.get(e.a);
      edgeEntities.get(id).polyline.material = color(
        layout.levels[Math.max(0, n.level)].color,
      ).withAlpha(0.22);
      edgeEntities.get(id).polyline.width = 1.4;
    }
    closed.clear();
    updateRoute();
  };
  $("scene-summary").textContent =
    `${layout.buildings.length} khối chức năng · ${layout.pads.length} điểm giao · ${network.edges.length} đoạn hành lang`;
  $("network-summary").textContent =
    `${network.nodes.size} nút · ${network.edges.length} đoạn nối · ${layout.levels.length} tầng cao độ. ${source.obstacles.length} bao vật cản nguồn + ${layout.obstacles.length} vật cản bổ sung. ${layout.no_fly_zones.length} vùng cấm bay từ mặt đất tới 130 m.`;
  $("source-summary").textContent =
    `${metadata.mesh_count} mesh từ ${metadata.source_file}. ${layout.buildings.filter((b) => b.provenance === "simulation-extension").length} khu chức năng mở rộng. Mô hình nguồn được giữ riêng, không thay đổi bố cục.`;
  $("model-state").textContent =
    "Không phận giả lập · mạng hành lang đã kiểm tra";
  updateRoute();
  viewer.scene.requestRender();
}
function showError(error) {
  $("loading").hidden = true;
  $("campus-error").hidden = false;
  $("error-detail").textContent = error?.message || "Không thể hiển thị 3D.";
  $("model-state").textContent = "Chưa tải được";
  console.error(error);
}
$("retry").onclick = () => location.reload();
start().catch(showError);
