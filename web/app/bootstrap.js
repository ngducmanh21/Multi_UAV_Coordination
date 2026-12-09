import { campusOrigin } from "./campus-frame.js";
import { createLocalFrame } from "../coordinates/localFrame.js";
import { configureClock } from "../playback/clock.js";
import { createSceneViewer } from "../scene/SceneViewer.js";
import { addSharedCampus } from "../layers/campus/SharedCampus.js";
import { addUavLayer } from "../layers/uav/UavLayer.js";
import { bindDashboard } from "../controls/Dashboard.js";
import { icon } from "../controls/icons.js";
import { setupDispatchNavigation, bindDispatchWorkspace } from "../controls/DispatchWorkspace.js";
import { connectCampus, followLiveCampus } from "../data/liveCampus.js";
import { bindMetricsHud } from "../controls/LiveMetrics.js";
import { createLiveMapCamera } from "../controls/LiveMapCamera.js";
import { bindLiveMapLayers } from "../controls/LiveMapLayers.js";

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
      fullscreen: "expand",
      "close-panel": "close",
    }))
      document.getElementById(id).insertAdjacentHTML("afterbegin", icon(name));
    for (const id of ["fullscreen", "close-panel"]) {
      const el = document.getElementById(id);
      for (const child of [...el.childNodes])
        if (child.nodeType === 3) child.remove();
    }
    const viewer = createSceneViewer(C, { campus: true });
    const { world } = createLocalFrame(C, campusOrigin);
    const { start, at } = configureClock(C, viewer, Math.max(1, run.online.snapshot.sim_time));
    viewer.clock.currentTime = at(run.online.snapshot.sim_time);
    const map = document.querySelector("main");
    const panel = document.querySelector("#panel");
    map.classList.add("campus-map");
    const observer = new ResizeObserver(() => {
      map.style.setProperty("--fleet-sheet-height", `${panel.offsetHeight + 16}px`);
      viewer.scene.requestRender();
    });
    observer.observe(panel);
    const camera = createLiveMapCamera(C, viewer, world);
    const campus = await addSharedCampus(C, viewer, run.scenario, world, {routes: false});
    const uavs = addUavLayer(C, viewer, run, world, at);
    const liveLayers = bindLiveMapLayers(C, viewer, run, world, campus);
    document.querySelector("#panel").hidden = false;
    document.querySelector(".map-heading").hidden = false;
    document.querySelector(".map-bottom").hidden = false;
    document.querySelector(".dispatch-footer").hidden = false;
    bindDashboard(C, viewer, run, uavs, camera, liveLayers);
    const renderMetrics = bindMetricsHud(() => run.online);
    const renderShift = bindDispatchWorkspace(connection);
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
