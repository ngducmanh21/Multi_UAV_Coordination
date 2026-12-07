const $ = (id) => document.getElementById(id);
let viewer;
async function start() {
  const C = window.Cesium;
  if (!C) throw new Error("Không tải được thư viện 3D. Hãy thử tải lại trang.");
  const response = await fetch("assets/campus/metadata.json");
  if (!response.ok) throw new Error("Chưa có metadata của mô hình.");
  const metadata = await response.json();
  $("load-detail").textContent =
    `Đang tải ${(metadata.glb_bytes / 1048576).toFixed(1)} MB · vật liệu từ mô hình nguồn`;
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
  viewer.scene.screenSpaceCameraController.minimumZoomDistance = 5;
  viewer.scene.screenSpaceCameraController.maximumZoomDistance = 1500;
  viewer.scene.light = new C.DirectionalLight({
    direction: new C.Cartesian3(-1, -0.6, -0.8),
    intensity: 2.2,
  });
  // An arbitrary render anchor, not a geographic registration of the campus.
  const frame = C.Transforms.eastNorthUpToFixedFrame(
    C.Cartesian3.fromDegrees(0, 0, 0),
  );
  const world = (p) =>
    C.Matrix4.multiplyByPoint(
      frame,
      C.Cartesian3.fromArray(p),
      new C.Cartesian3(),
    );
  const model = await C.Model.fromGltfAsync({
    url: "assets/campus/utc-campus.glb",
    modelMatrix: frame,
    imageBasedLighting: new C.ImageBasedLighting({
      imageBasedLightingFactor: new C.Cartesian2(1.2, 1),
    }),
  });
  viewer.scene.primitives.add(model);
  // Start rendering the model immediately; waiting for readiness without a
  // camera near the model can leave a culled asset permanently loading.
  const bounds = metadata.bounds;
  const center = bounds.min.map((n, i) => (n + bounds.max[i]) / 2);
  center[2] = bounds.min[2] + (bounds.max[2] - bounds.min[2]) * 0.2;
  const radius = Math.hypot(...bounds.max.map((n, i) => n - bounds.min[i])) / 2;
  let target = center,
    range = radius * 2.7,
    heading = 135,
    pitch = -45;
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
  const title = document.querySelector(".scene-title");
  const overview = () => {
    title.hidden = false;
    target = center;
    range = radius * 3.2;
    pitch = -45;
    heading = 135;
    fly();
    document.querySelectorAll(".landmark").forEach((b) => {
      b.classList.remove("active");
      b.setAttribute("aria-pressed", "false");
    });
  };
  overview();
  const labels = [];
  for (const [index, point] of metadata.landmarks.entries()) {
    const button = document.createElement("button");
    button.className = "landmark";
    button.type = "button";
    button.setAttribute("aria-pressed", "false");
    const num = document.createElement("span");
    num.className = "number";
    num.textContent = String(index + 1).padStart(2, "0");
    const name = document.createElement("strong");
    name.textContent = point.name;
    const arrow = document.createElement("span");
    arrow.className = "arrow";
    arrow.textContent = "↗";
    arrow.setAttribute("aria-hidden", "true");
    button.append(num, name, arrow);
    $("landmarks").append(button);
    button.onclick = () => {
      title.hidden = true;
      document.querySelectorAll(".landmark").forEach((b) => {
        b.classList.remove("active");
        b.setAttribute("aria-pressed", "false");
      });
      button.classList.add("active");
      button.setAttribute("aria-pressed", "true");
      target = point.center;
      range = Math.max(65, point.radius * 3.2);
      pitch = -35;
      fly();
    };
    labels.push(
      viewer.entities.add({
        position: world(point.center),
        show: false,
        label: {
          text: point.name,
          font: "12px sans-serif",
          fillColor: C.Color.fromCssColorString("#244735"),
          showBackground: true,
          backgroundColor: C.Color.WHITE.withAlpha(0.9),
          pixelOffset: new C.Cartesian2(0, -20),
          disableDepthTestDistance: Number.POSITIVE_INFINITY,
        },
      }),
    );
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
  $("show-labels").onchange = (e) => {
    labels.forEach((l) => (l.show = e.target.checked));
    viewer.scene.requestRender();
  };
  $("overview").onclick = overview;
  $("top-view").onclick = () => {
    title.hidden = false;
    target = center;
    range = radius * 2.8;
    pitch = -89;
    heading = 0;
    fly();
  };
  $("rotate-view").onclick = () => {
    heading += 45;
    fly();
  };
  $("zoom-in").onclick = () => {
    viewer.camera.zoomIn(radius * 0.15);
    viewer.scene.requestRender();
  };
  $("zoom-out").onclick = () => {
    viewer.camera.zoomOut(radius * 0.15);
    viewer.scene.requestRender();
  };
  $("source-summary").textContent =
    `${metadata.mesh_count} mesh nguồn · ${metadata.web_export?.images ?? metadata.image_count} ảnh trong GLB · ${(metadata.glb_bytes / 1048576).toFixed(1)} MB. Nguồn: ${metadata.source_file}.`;
  model.errorEvent.addEventListener((error) => showError(error));
  const ready = () => {
    $("loading").hidden = true;
    $("model-state").textContent =
      "Mô hình nguồn · " + metadata.landmarks.length + " địa điểm";
  };
  if (model.ready) ready();
  else model.readyEvent.addEventListener(ready);
  viewer.scene.requestRender();
}
function showError(error) {
  $("loading").hidden = true;
  $("campus-error").hidden = false;
  $("error-detail").textContent =
    error?.message || "Không thể hiển thị 3D trên trình duyệt này.";
  $("model-state").textContent = "Chưa tải được";
  console.error(error);
}
$("retry").onclick = () => location.reload();
start().catch(showError);
