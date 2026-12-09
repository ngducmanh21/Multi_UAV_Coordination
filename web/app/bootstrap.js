import { campusOrigin, campusOverview } from "./campus-frame.js";
import { createLocalFrame } from "../coordinates/localFrame.js";
import { configureClock } from "../playback/clock.js";
import { createSceneViewer } from "../scene/SceneViewer.js";
import { addCampusLayer } from "../layers/campus/CampusLayer.js";
import { addUavLayer } from "../layers/uav/UavLayer.js";
import { bindDashboard } from "../controls/Dashboard.js";
import { icon } from "../controls/icons.js";
import { setupDispatchNavigation, bindDispatchWorkspace } from "../controls/DispatchWorkspace.js";
import { connectCampus, followLiveCampus } from "../data/liveCampus.js";
import { bindMetricsHud } from "../controls/LiveMetrics.js";

const view = new URLSearchParams(location.search).get("view");
if (view === "system") location.replace("system.html");
else await startMap();

async function startMap() {
  setupDispatchNavigation();
  try {
    const connection = await connectCampus();
    const {run} = connection;
    document.getElementById("scene-loading").hidden = false;
    await new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = document.querySelector("[data-cesium-src]").dataset.cesiumSrc;
      script.onload = resolve;
      script.onerror = () => reject(new Error("Không tải được bản đồ 3D. Hãy tải lại trang."));
      document.head.append(script);
    });
    const C = window.Cesium;
    for (const [id, name] of Object.entries({
      home: "target",
      fullscreen: "expand",
      "close-panel": "close",
    }))
      document.getElementById(id).insertAdjacentHTML("afterbegin", icon(name));
    for (const id of ["home", "fullscreen", "close-panel"]) {
      const el = document.getElementById(id);
      for (const child of [...el.childNodes])
        if (child.nodeType === 3) child.remove();
    }
    const viewer = createSceneViewer(C, { campus: true });
    const { world } = createLocalFrame(C, campusOrigin);
    const { start, at } = configureClock(C, viewer, run.metrics.duration_s);
    let flat = false;
    const compactLayout = window.matchMedia("(max-width: 900px)");
    const map = document.querySelector("main");
    const panel = document.querySelector("#panel");
    map.classList.add("campus-map");
    const observer = new ResizeObserver(() => {
      map.style.setProperty("--fleet-sheet-height", `${panel.offsetHeight + 16}px`);
      viewer.scene.requestRender();
    });
    observer.observe(panel);
    function home() {
      viewer.camera.lookAt(
        world(flat ? [0, 0, 0] : campusOverview.target),
        new C.HeadingPitchRange(
          C.Math.toRadians(flat ? 0 : campusOverview.heading),
          C.Math.toRadians(flat ? -89 : campusOverview.pitch),
          campusOverview.range * (compactLayout.matches ? 1.16 : 1.08),
        ),
      );
      viewer.scene.requestRender();
    }
    home();
    const campus = await addCampusLayer(C, viewer, run, world);
    const uavs = addUavLayer(C, viewer, run, world, at);
    document.querySelector("#panel").hidden = false;
    document.querySelector(".map-heading").hidden = false;
    document.querySelector(".map-bottom").hidden = false;
    document.querySelector(".dispatch-footer").hidden = false;
    bindDashboard(C, viewer, run, uavs);
    const renderMetrics = bindMetricsHud(() => run.online);
    const renderShift = bindDispatchWorkspace(connection);
    const clearRoute = document.getElementById("clear-workflow-route");
    let routeOrder, routeVersion, overlays = [];
    function drawWorkflowRoute() {
      const plan = run.online.snapshot.workflow?.orders[routeOrder]?.plan;
      if (plan?.id === routeVersion) return;
      routeVersion = plan?.id;
      for (const overlay of overlays) viewer.entities.remove(overlay);
      overlays = [];
      clearRoute.hidden = !plan;
      if (!plan) {
        viewer.scene.requestRender();
        return;
      }
      for (const [edges, color, width] of [[plan.edges, "#0669ba", 4], [plan.alternate?.edges, "#e29623", 2]]) {
        if (!edges?.length) continue;
        const nodes = [edges[0][0], ...edges.map(edge => edge[1])];
        if (nodes.some(id => !run.scenario.nodes[id])) continue;
        overlays.push(viewer.entities.add({
          polyline: {
            positions: nodes.map(id => world(run.scenario.nodes[id])),
            arcType: C.ArcType.NONE,
            width,
            material: C.Color.fromCssColorString(color),
          },
        }));
      }
      viewer.scene.requestRender();
    }
    window.addEventListener("show-workflow-route", event => {
      routeOrder = event.detail;
      drawWorkflowRoute();
    });
    window.addEventListener("campus-update", drawWorkflowRoute);
    clearRoute.onclick = () => {
      routeOrder = undefined;
      drawWorkflowRoute();
    };
    followLiveCampus(connection, C, viewer, start, uavs, (info, connected, error) => {
      renderMetrics(connected);
      renderShift(info, connected, error);
    });
    if (view === "missions") document.getElementById("open-orders").click();
    const stopLoading = viewer.scene.postRender.addEventListener(() => {
      if (viewer.dataSourceDisplay.ready) {
        document.querySelector("#scene-loading").classList.add("ready");
        stopLoading();
      }
    });
    viewer.scene.requestRender();
    document.querySelector("#home").onclick = home;
    for (const mode of ["2d", "3d"])
      document.querySelector(`#mode-${mode}`).onclick = () => {
        flat = mode === "2d";
        home();
        document.querySelector("#mode-2d").classList.toggle("active", flat);
        document.querySelector("#mode-3d").classList.toggle("active", !flat);
      };
    document.querySelector("#layers").onchange = (e) => {
      campus.buildings.forEach(x => (x.show = e.target.value !== "routes"));
      [...campus.routes, ...(campus.zones ?? []), ...uavs.routes].forEach(
        x => (x.show = e.target.value !== "buildings"),
      );
      viewer.scene.requestRender();
    };
    document.querySelector("#fullscreen").onclick = async () => {
      try {
        if (document.fullscreenElement) await document.exitFullscreen();
        else await document.documentElement.requestFullscreen();
      } catch {
        const error = document.querySelector("#error");
        error.textContent = "Fullscreen is unavailable in this browser.";
        error.hidden = false;
      }
    };
  } catch (e) {
    document.getElementById("session-label").textContent = "Lỗi kết nối";
    const error = document.querySelector("#error");
    document.querySelector("#scene-loading").hidden = true;
    error.hidden = false;
    error.textContent = e.message;
    console.error(e);
  }
}
