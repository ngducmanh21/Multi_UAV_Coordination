import { campusOverview } from "../app/campus-frame.js";

export function createLiveMapCamera(C, viewer, world) {
  const camera = viewer.camera;
  const fromAbove = document.getElementById("mode-2d");
  const perspective = document.getElementById("mode-3d");
  const followButton = document.getElementById("follow-uav");
  const modeLabel = document.getElementById("viewport-mode");
  const compact = matchMedia("(max-width: 900px)");
  const offset = new C.Cartesian3();
  const frame = new C.Matrix4();
  const center = new C.Cartesian3();
  const position = new C.Cartesian3();
  let following;
  const heading = () => C.Math.toRadians(fromAbove.getAttribute("aria-pressed") === "true" ? 0 : campusOverview.heading);
  const pitch = () => C.Math.toRadians(fromAbove.getAttribute("aria-pressed") === "true" ? -89.9 : campusOverview.pitch);
  const angle = range => new C.HeadingPitchRange(heading(), pitch(), range);
  const target = entity => entity.position.getValue(viewer.clock.currentTime, position);

  function setFollowing(entity) {
    following = entity;
    followButton.setAttribute("aria-pressed", String(Boolean(entity)));
    followButton.textContent = entity ? "Dừng bám" : "Bám UAV";
    modeLabel.textContent = entity ? `Đang bám ${entity.id}` : "";
    modeLabel.hidden = !entity;
  }

  function stop() {
    if (!following) return;
    camera.lookAtTransform(C.Matrix4.IDENTITY);
    setFollowing(null);
    viewer.scene.requestRender();
  }

  function overview() {
    stop();
    camera.cancelFlight();
    const range = campusOverview.range * (compact.matches ? 1.13 : 1.02);
    camera.lookAt(world(campusOverview.target), angle(range));
    viewer.scene.requestRender();
  }

  function follow(entity) {
    const point = entity && target(entity);
    if (!point) return;
    camera.cancelFlight();
    camera.lookAt(point, angle(compact.matches ? 135 : 155));
    C.Cartesian3.clone(point, center);
    setFollowing(entity);
    viewer.scene.requestRender();
  }

  function locate(entity) {
    const point = entity && target(entity);
    if (!point) return;
    stop();
    camera.cancelFlight();
    camera.lookAt(point, angle(compact.matches ? 180 : 210));
    viewer.scene.requestRender();
  }

  function fit(points) {
    if (!points.length) return;
    stop();
    camera.flyToBoundingSphere(C.BoundingSphere.fromPoints(points), {
      offset: angle(0), duration: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 0.6,
    });
    viewer.scene.requestRender();
  }

  viewer.clock.onTick.addEventListener(() => {
    const point = following && target(following);
    if (!point || C.Cartesian3.distanceSquared(point, center) < 0.04) return;
    C.Cartesian3.clone(camera.position, offset);
    C.Cartesian3.clone(point, center);
    camera.lookAtTransform(C.Transforms.eastNorthUpToFixedFrame(point, C.Ellipsoid.WGS84, frame), offset);
    viewer.scene.requestRender();
  });

  document.getElementById("home").onclick = overview;
  for (const button of [fromAbove, perspective]) {
    button.onclick = () => {
      for (const mode of [fromAbove, perspective]) {
        mode.setAttribute("aria-pressed", String(mode === button));
        mode.classList.toggle("active", mode === button);
      }
      if (following) follow(following);
      else overview();
    };
  }
  overview();
  return {fit, follow, locate, stop, following: () => following?.id};
}
