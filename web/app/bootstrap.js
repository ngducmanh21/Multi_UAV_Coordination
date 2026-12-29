import { campusOrigin } from "./campus-frame.js";
import { createLocalFrame } from "../coordinates/localFrame.js";
import { configureClock } from "../playback/clock.js";
import { createSceneViewer } from "../scene/SceneViewer.js";
import { addCampusBoundary, addSharedCampus } from "../layers/campus/SharedCampus.js";
import { addUavLayer } from "../layers/uav/UavLayer.js";
import { bindDashboard } from "../controls/Dashboard.js";
import { icon } from "../controls/icons.js";
import { setupDispatchNavigation, bindDispatchWorkspace } from "../controls/DispatchWorkspace.js";
import { connectCampus, followLiveCampus } from "../data/liveCampus.js";
import { bindMetricsHud } from "../controls/LiveMetrics.js";
import { createLiveMapCamera } from "../controls/LiveMapCamera.js";
import { bindLiveMapLayers } from "../controls/LiveMapLayers.js";
import { bindHomeMonitor } from "../controls/HomeMonitor.js";
import { bindScheduleOverview } from "../controls/ScheduleOverview.js";
import { bindBatteryStationsPanel } from "../controls/BatteryStationsPanel.js";

const view = new URLSearchParams(location.search).get("view");
if (view === "system") location.replace("system.html");
else await startMap();

async function startMap() {
  setupDispatchNavigation();
  try {
    const connection = await connectCampus();
    const {run} = connection;
    document.getElementById("live-workspace").hidden = false;
    document.getElementById("scene-loading").hidden = false;
    await new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = document.querySelector("[data-cesium-src]").dataset.cesiumSrc;
      script.onload = resolve;
      script.onerror = () => reject(new Error("Không tải được bản đồ 3D. Hãy tải lại trang."));
      document.head.append(script);
    });
    const C = window.Cesium;
    const closePanelBtn = document.getElementById("close-panel");
    closePanelBtn.insertAdjacentHTML("afterbegin", icon("close"));
    for (const child of [...closePanelBtn.childNodes]) {
      if (child.nodeType === 3) child.remove();
    }
    const viewer = createSceneViewer(C, { campus: true });
    const frame = createLocalFrame(C, campusOrigin);
    const {world} = frame;
    const { start, at } = configureClock(C, viewer, Math.max(1, run.online.snapshot.sim_time));
    viewer.clock.currentTime = at(run.online.snapshot.sim_time);
    const map = document.querySelector("main");
    map.classList.add("campus-map");
    const camera = createLiveMapCamera(C, viewer, frame, run.scenario.campus.layout);
    addCampusBoundary(C, viewer, world, run.scenario.campus.layout.bounds);
    const campus = await addSharedCampus(C, viewer, run.scenario, world, {routes: false});
    const uavs = addUavLayer(C, viewer, run, world, at);
    const liveLayers = bindLiveMapLayers(C, viewer, run, world, campus);
    document.querySelector("#panel").hidden = false;
    document.querySelector(".map-heading").hidden = false;
    document.querySelector(".map-bottom").hidden = false;
    document.querySelector(".dispatch-footer").hidden = false;
    const dashboard = bindDashboard(C, viewer, run, uavs, camera, liveLayers);
    const renderHomeMonitor = bindHomeMonitor(run, dashboard);
    const scheduleEl = document.getElementById("schedule-overview");
    scheduleEl.hidden = false;
    const scheduleOverview = bindScheduleOverview(scheduleEl, {
      onFocusUav: uid => dashboard.focusAircraft([uid]),
      onShowRoute: orderId => dashboard.showRoute(orderId),
      showRouteAction: true,
    });
    document.getElementById("open-schedule").onclick = () => scheduleOverview.expandAndScroll();
    const stationsEl = document.getElementById("battery-stations");
    stationsEl.hidden = false;
    const stationsPanel = bindBatteryStationsPanel(stationsEl, {
      onLocateNode: node => dashboard.focusNode(node),
    });
    document.getElementById("open-stations").onclick = () => stationsPanel.expandAndScroll();
    const renderMetrics = bindMetricsHud(() => run.online);
    const renderShift = bindDispatchWorkspace(connection);
    scheduleOverview.render(run.online.snapshot, run.scenario, run.online.events, true);
    stationsPanel.render(run.online.snapshot, run.scenario);
    followLiveCampus(connection, C, viewer, start, uavs, (info, connected, error) => {
      renderMetrics(connected);
      renderShift(info, connected, error);
      renderHomeMonitor(connected);
      scheduleOverview.render(run.online.snapshot, run.scenario, run.online.events, connected);
      stationsPanel.render(run.online.snapshot, run.scenario);
    });
    if (view === "missions") document.getElementById("open-orders").click();
    const stopLoading = viewer.scene.postRender.addEventListener(() => {
      if (viewer.dataSourceDisplay.ready) {
        document.querySelector("#scene-loading").classList.add("ready");
        stopLoading();
      }
    });
    viewer.scene.requestRender();
    const mapStage = document.querySelector(".map-stage");
    const fullscreenBtn = document.querySelector("#fullscreen");
    let mapFullscreen = false;
    let nativeFullscreen = false;

    function syncFullscreenButton(active) {
      if (!fullscreenBtn) return;
      fullscreenBtn.replaceChildren();
      fullscreenBtn.insertAdjacentHTML("afterbegin", icon(active ? "close" : "expand"));
      const label = document.createElement("span");
      label.className = "fullscreen-label";
      label.textContent = active ? "Thu nhỏ" : "Full màn 3D";
      fullscreenBtn.append(label);
      fullscreenBtn.setAttribute("aria-pressed", String(active));
      fullscreenBtn.setAttribute(
        "aria-label",
        active ? "Thu nhỏ bản đồ 3D" : "Phóng to bản đồ 3D toàn màn hình",
      );
    }

    function applyMapFullscreen(active) {
      mapFullscreen = active;
      mapStage.classList.toggle("is-fullscreen", active);
      document.body.classList.toggle("map-fullscreen-open", active);
      syncFullscreenButton(active);
      requestAnimationFrame(() => {
        viewer.resize();
        viewer.scene.requestRender();
      });
    }

    syncFullscreenButton(false);

    fullscreenBtn.onclick = async () => {
      if (!mapFullscreen) {
        applyMapFullscreen(true);
        if (mapStage.requestFullscreen) {
          try {
            await mapStage.requestFullscreen();
            nativeFullscreen = true;
          } catch {
            nativeFullscreen = false;
          }
        }
      } else {
        applyMapFullscreen(false);
        if (document.fullscreenElement === mapStage) {
          try {
            await document.exitFullscreen();
          } catch {}
        }
        nativeFullscreen = false;
      }
    };

    document.addEventListener("fullscreenchange", () => {
      if (document.fullscreenElement === mapStage) {
        nativeFullscreen = true;
        applyMapFullscreen(true);
      } else if (!document.fullscreenElement && nativeFullscreen) {
        nativeFullscreen = false;
        applyMapFullscreen(false);
      } else {
        requestAnimationFrame(() => {
          viewer.resize();
          viewer.scene.requestRender();
        });
      }
    });

    document.addEventListener("keydown", event => {
      if (!event.defaultPrevented && event.key === "Escape" && mapFullscreen && !document.fullscreenElement) {
        applyMapFullscreen(false);
      }
    });
  } catch (e) {
    document.getElementById("session-label").textContent = "Lỗi kết nối";
    const error = document.querySelector("#error");
    document.querySelector("#scene-loading").hidden = true;
    error.hidden = false;
    error.textContent = e.message;
    console.error(e);
  }
}
