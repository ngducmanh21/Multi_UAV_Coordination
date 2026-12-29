import {campusOverview} from "../app/campus-frame.js";
import {createCampusCamera} from "./CampusCamera.js";

const $ = id => document.getElementById(id);

export function createLiveMapCamera(C, viewer, frame, layout) {
  const fromAbove = $("mode-2d"), perspective = $("mode-3d");
  const select = $("campus-area"), orbit = $("map-orbit");
  const followButton = $("follow-uav"), modeLabel = $("viewport-mode");
  const compact = matchMedia("(max-width: 900px)");
  const position = new C.Cartesian3();
  const center = new C.Cartesian3();
  let following;
  const view = createCampusCamera(C, viewer, frame, layout.bounds, stop);
  const target = entity => entity?.position?.getValue(viewer.clock.currentTime, position);

  function setFollowing(entity) {
    following = entity;
    followButton.setAttribute("aria-pressed", String(Boolean(entity)));
    followButton.textContent = entity ? "Dừng bám" : "Bám UAV";
    modeLabel.textContent = entity ? `Đang bám ${entity.id}` : "";
    modeLabel.hidden = !entity;
  }
  function stop() {
    if (following) setFollowing(null);
  }
  function overview() {
    stop();
    select.value = "";
    view.overview(campusOverview.range * (compact.matches ? 1.18 : 0.95));
  }
  function follow(entity) {
    const point = target(entity);
    if (!point) return;
    select.value = "";
    view.focus(view.local(point), compact.matches ? 128 : 145, -58);
    C.Cartesian3.clone(point, center);
    setFollowing(entity);
  }
  function locate(entity) {
    const point = target(entity);
    if (!point) return;
    stop();
    select.value = "";
    view.focus(view.local(point), compact.matches ? 148 : 164, -51);
  }
  function fit(points) {
    if (!points.length) return;
    stop();
    select.value = "";
    view.fit(points);
  }
  function focusEdge(edge, nodes) {
    if (!edge?.every(id => nodes[id])) return;
    fit(edge.map(id => frame.world(nodes[id])));
  }
  function focusNode(nodeId, nodes) {
    if (!nodeId || !nodes?.[nodeId]) return;
    stop();
    select.value = "";
    view.focus(nodes[nodeId], compact.matches ? 148 : 164, -51);
  }

  const buildings = [...layout.buildings].sort((a, b) => a.name.localeCompare(b.name, "vi"));
  for (const building of buildings) select.add(new Option(building.name, building.id));
  select.onchange = () => {
    const building = buildings.find(item => item.id === select.value);
    if (!building) return;
    stop();
    const target = building.min.map((v, i) => (v + building.max[i]) / 2);
    const span = Math.hypot(...building.max.map((v, i) => v - building.min[i]));
    view.focus(target, Math.max(115, span * (compact.matches ? 2.35 : 1.7)), -48);
  };

  viewer.clock.onTick.addEventListener(() => {
    const point = target(following);
    if (!point || C.Cartesian3.distanceSquared(point, center) < 0.04) return;
    C.Cartesian3.clone(point, center);
    view.follow(view.local(point));
  });
  $("home").onclick = overview;
  $("map-zoom-in").onclick = () => { stop(); view.zoom(0.8); };
  $("map-zoom-out").onclick = () => { stop(); view.zoom(1.25); };
  orbit.onclick = () => {
    const next = orbit.getAttribute("aria-pressed") !== "true";
    orbit.setAttribute("aria-pressed", String(next));
    view.setOrbit(next);
  };
  for (const button of [fromAbove, perspective]) {
    button.onclick = () => {
      for (const mode of [fromAbove, perspective]) {
        mode.setAttribute("aria-pressed", String(mode === button));
        mode.classList.toggle("active", mode === button);
      }
      const top = button === fromAbove;
      orbit.disabled = top;
      view.setTop(top);
    };
  }
  overview();
  return {fit, follow, locate, stop, focusEdge, focusNode, following: () => following?.id};
}
