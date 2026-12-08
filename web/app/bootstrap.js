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
  const replayFile = {"campus-gnn-mappo":"./data/campus-learned-example.json", "campus-gnn-mappo-v2":"./data/campus-stable-example.json"}[policyQuery];
  const run = connection?.run ?? await loadRun(replayFile);
  if (!run.online && run.run_status && run.run_status !== "success")
    throw new Error(
      `Run ${run.run_status}: ${run.failure_reason}. Open System for failure details.`,
    );
  const viewer = createSceneViewer(C),
    { origin, world } = createLocalFrame(C, run.scenario.origin.lon_lat_height),
    { start, at } = configureClock(C, viewer, run.metrics.duration_s);
  const campus = await addCampusLayer(C, viewer, run, world),
    uavs = addUavLayer(C, viewer, run, world, start, at);
  let flat = false;
  const compactLayout = window.matchMedia("(max-width: 900px)");
  function home() {
    viewer.camera.lookAt(
      origin,
      new C.HeadingPitchRange(
        C.Math.toRadians(15),
        C.Math.toRadians(flat ? -89 : -48),
        run.preview
          ? compactLayout.matches && innerWidth < 480
            ? 800
            : 600
          : run.scenario.campus ? 1050 : 440,
      ),
    );
    if (!compactLayout.matches) viewer.camera.moveRight(80);
  }
  home();
  compactLayout.addEventListener("change", home);
  bindPlaybackControls(C, viewer, run, start);
  bindDashboard(C, viewer, run, start, uavs);
  if(connection)followLiveCampus(connection,run,C,viewer,world,start,uavs);
  if(run.online) {
    document.querySelector(".demo").textContent=run.live ? "LIVE · CORE CAMPUS" : (run.online.snapshot.policy.name.startsWith("campus-gnn-mappo") ? "GRAPH-MAPPO · REPLAY THỬ NGHIỆM" : "HEURISTIC CAMPUS · REPLAY");
    document.querySelector(".live").textContent=run.live ? "Live backend" : "Replay";
    document.querySelector(".online").textContent="Campus mô phỏng · 23 bãi đỗ";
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
  document.querySelector("#home").onclick = home;
  for (const mode of ["2d", "3d"])
    document.querySelector(`#mode-${mode}`).onclick = () => {
      flat = mode === "2d";
      home();
      document.querySelector("#mode-2d").classList.toggle("active", flat);
      document.querySelector("#mode-3d").classList.toggle("active", !flat);
    };
  document.querySelector("#layers").onchange = (e) => {
    campus.buildings.forEach((x) => (x.show = e.target.value !== "routes"));
    [...campus.routes, ...uavs.routes].forEach(
      (x) => (x.show = e.target.value !== "buildings"),
    );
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
