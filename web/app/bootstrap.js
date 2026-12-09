import { campusOrigin, campusOverview } from "./campus-frame.js";
import { loadRun } from "../data/loadRun.js";
import { createLocalFrame } from "../coordinates/localFrame.js";
import { configureClock } from "../playback/clock.js";
import { createSceneViewer } from "../scene/SceneViewer.js";
import { addCampusLayer } from "../layers/campus/CampusLayer.js";
import { addUavLayer } from "../layers/uav/UavLayer.js";
import { bindPlaybackControls } from "../controls/PlaybackControls.js";
import { bindDashboard } from "../controls/Dashboard.js";
import { icon } from "../controls/icons.js";
import {chooseLiveCampus,followLiveCampus} from '../data/liveCampus.js';
try {
  const C = window.Cesium;
  if (!C)
    throw new Error(
      "Install dependencies with npm install, then restart the viewer.",
    );
  document.querySelector(".brand em").innerHTML = icon("drone");
  const navIcons = {
    map: "map",
    missions: "mission",
    fleet: "drone",
    orders: "box",
    analytics: "chart",
  };
  document.querySelectorAll("nav [data-view]").forEach((button) => {
    const label = button.textContent.trim().replace(/^.\s*/u, "");
    button.innerHTML =
      icon(navIcons[button.dataset.view]) + "<span>" + label + "</span>";
  });
  for (const [id, name] of Object.entries({
    home: "target",
    fullscreen: "expand",
    "close-panel": "close",
    "activity-toggle": "bell",
    reset: "reset",
  }))
    document.getElementById(id).insertAdjacentHTML("afterbegin", icon(name));
  for (const id of ["home", "fullscreen", "close-panel", "reset"]) {
    const el = document.getElementById(id);
    for (const child of [...el.childNodes])
      if (child.nodeType === 3) child.remove();
  }
  document
    .querySelectorAll("[data-weather]")
    .forEach((el) => (el.innerHTML = icon(el.dataset.weather)));
  const connection = await chooseLiveCampus();
  const policyQuery = new URLSearchParams(location.search).get("policy");
  const replayFile = new Map([
    ["campus-gnn-mappo", "./data/campus-learned-example.json"],
    ["campus-gnn-mappo-v2", "./data/campus-stable-example.json"],
  ]).get(policyQuery);
  const run = connection?.run ?? await loadRun(replayFile);
  if (!run.online && run.run_status && run.run_status !== "success")
    throw new Error(
      `Run ${run.run_status}: ${run.failure_reason}. Open System for failure details.`,
    );
  const isCampus = Boolean(run.scenario.campus);
  const viewer = createSceneViewer(C, { campus: isCampus });
  const { origin, world } = createLocalFrame(
    C, isCampus ? campusOrigin : run.scenario.origin.lon_lat_height,
  );
  const { start, at } = configureClock(C, viewer, run.metrics.duration_s);
  let flat = false;
  const compactLayout = window.matchMedia("(max-width: 900px)");
  if (isCampus) {
    const map = document.querySelector("main");
    const panel = document.querySelector("#panel");
    map.classList.add("campus-map");
    const observer = new ResizeObserver(() => {
      // Reserve room for the collapsed fleet sheet on a narrow screen.
      map.style.setProperty("--fleet-sheet-height", `${panel.offsetHeight + 16}px`);
      viewer.scene.requestRender();
    });
    observer.observe(panel);
  }
  function home() {
    const target = isCampus ? world(flat ? [0, 0, 0] : campusOverview.target) : origin;
    viewer.camera.lookAt(
      target,
      new C.HeadingPitchRange(
        C.Math.toRadians(isCampus ? (flat ? 0 : campusOverview.heading) : 15),
        C.Math.toRadians(flat ? -89 : campusOverview.pitch),
        run.preview
          ? compactLayout.matches && innerWidth < 480
            ? 800
            : 600
          : isCampus ? campusOverview.range * (compactLayout.matches ? 1.16 : 1.08) : 440,
      ),
    );
    if (!isCampus && !compactLayout.matches) viewer.camera.moveRight(80);
    viewer.scene.requestRender();
  }
  home();
  if (!isCampus) compactLayout.addEventListener("change", home);
  const campus = await addCampusLayer(C, viewer, run, world);
  const uavs = addUavLayer(C, viewer, run, world, at);
  bindPlaybackControls(C, viewer, run, start);
  bindDashboard(C, viewer, run, start, uavs);
  if (connection) followLiveCampus(connection, run, C, viewer, start, uavs);
  if(run.online) {
    document.querySelector(".demo").textContent=run.live ? "LIVE · CORE CAMPUS" : (run.online.snapshot.policy.name.startsWith("campus-gnn-mappo") ? "GRAPH-MAPPO · REPLAY THỬ NGHIỆM" : "HEURISTIC CAMPUS · REPLAY");
    document.querySelector(".live").textContent=run.live ? "Live backend" : "Replay";
    if (!run.live) {
      document.querySelector(".online").textContent =
        `Campus mô phỏng · ${run.scenario.campus.pads.length} bãi đỗ`;
    }
    document.querySelector(".map-heading h1").textContent = "Campus UTC";
  }
  if (run.preview) {
    viewer.clock.currentTime = at(36);
    viewer.clock.shouldAnimate = !matchMedia("(prefers-reduced-motion: reduce)")
      .matches;
  }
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
  const error = document.querySelector("#error");
  document.querySelector("#scene-loading").hidden = true;
  error.hidden = false;
  error.textContent = e.message;
  console.error(e);
}
