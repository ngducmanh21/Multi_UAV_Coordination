import {campusOverview} from "../app/campus-frame.js";

const MIN_RANGE = 26, MAX_RANGE = 1320;
const MIN_PITCH = -89.9, MAX_PITCH = -28;
const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));

// Scale the camera and its target around the picked point on the local plane.
export function zoomCampusView(target, anchor, ratio, bounds) {
  return [
    clamp(anchor[0] + (target[0] - anchor[0]) * ratio, bounds.min[0], bounds.max[0]),
    clamp(anchor[1] + (target[1] - anchor[1]) * ratio, bounds.min[1], bounds.max[1]),
    target[2],
  ];
}

export function createCampusCamera(C, viewer, {matrix, world}, bounds, onGesture = () => {}) {
  const {scene, camera} = viewer;
  const canvas = scene.canvas;
  const inverse = C.Matrix4.inverseTransformation(matrix, new C.Matrix4());
  const up = C.Cartesian3.subtract(world([0, 0, 1]), world([0, 0, 0]), new C.Cartesian3());
  C.Cartesian3.normalize(up, up);
  const hit = new C.Cartesian3();
  const point = new C.Cartesian2();
  const plane = new C.Plane(up, 0);
  const ray = new C.Ray();
  const fingers = new Map();
  let {target, range, pitch, heading} = campusOverview;
  let top = false, orbitMode = false, role;

  scene.screenSpaceCameraController.enableInputs = false;
  viewer.screenSpaceEventHandler.removeInputAction(C.ScreenSpaceEventType.LEFT_DOUBLE_CLICK);
  canvas.style.touchAction = "none";
  canvas.style.cursor = "grab";
  canvas.tabIndex = 0;
  canvas.setAttribute("aria-label", "Bản đồ Campus. Kéo để di chuyển, Shift và kéo để xoay, cuộn để zoom.");

  function local(position) {
    const p = C.Matrix4.multiplyByPoint(inverse, position, new C.Cartesian3());
    return [p.x, p.y, p.z];
  }
  function paint() {
    camera.lookAt(world(target), new C.HeadingPitchRange(
      C.Math.toRadians(top ? 0 : heading),
      C.Math.toRadians(top ? MIN_PITCH : pitch),
      range,
    ));
    scene.requestRender();
  }
  function setTarget(next) {
    target = next.map((v, i) => clamp(v, bounds.min[i], bounds.max[i]));
  }
  function ground(x, y) {
    const rect = canvas.getBoundingClientRect();
    point.x = x - rect.left;
    point.y = y - rect.top;
    const pickRay = camera.getPickRay(point, ray);
    if (!pickRay) return null;
    C.Plane.fromPointNormal(world([0, 0, target[2]]), up, plane);
    const landed = C.IntersectionTests.rayPlane(pickRay, plane, hit);
    return landed ? local(landed) : null;
  }
  function pan(from, to) {
    const a = ground(from.x, from.y), b = ground(to.x, to.y);
    if (!a || !b) return;
    setTarget([target[0] + a[0] - b[0], target[1] + a[1] - b[1], target[2]]);
    paint();
  }
  function zoom(factor, x, y) {
    const next = clamp(range * factor, MIN_RANGE, MAX_RANGE);
    if (next === range) return;
    const anchor = x == null ? target : ground(x, y);
    if (anchor) setTarget(zoomCampusView(target, anchor, next / range, bounds));
    range = next;
    paint();
  }
  function rotate(yaw, tilt = 0) {
    if (top) return;
    heading = (heading + yaw) % 360;
    pitch = clamp(pitch + tilt, MIN_PITCH, MAX_PITCH);
    paint();
  }
  const midpoint = (a, b) => ({x:(a.x + b.x) / 2, y:(a.y + b.y) / 2});
  const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  const pointer = event => ({x:event.clientX, y:event.clientY});

  canvas.addEventListener("contextmenu", event => event.preventDefault());
  canvas.addEventListener("wheel", event => {
    event.preventDefault();
    onGesture();
    const delta = event.deltaY * (event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? 160 : 1);
    zoom(Math.exp(clamp(delta, -250, 250) * 0.00175), event.clientX, event.clientY);
  }, {passive:false});
  canvas.addEventListener("pointerdown", event => {
    if ((event.pointerType === "mouse" && event.button > 2) || fingers.size >= 2) return;
    if (!fingers.size) {
      role = event.button === 2 || event.shiftKey || orbitMode ? "orbit" : "pan";
      canvas.style.cursor = "grabbing";
    }
    fingers.set(event.pointerId, pointer(event));
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", event => {
    const previous = fingers.get(event.pointerId);
    if (!previous) return;
    const current = pointer(event);
    if (current.x === previous.x && current.y === previous.y) return;
    fingers.set(event.pointerId, current);
    onGesture();
    if (fingers.size === 2) {
      const other = [...fingers.entries()].find(([id]) => id !== event.pointerId)[1];
      const a = midpoint(previous, other), b = midpoint(current, other);
      zoom(Math.max(10, distance(previous, other)) / Math.max(10, distance(current, other)), a.x, a.y);
      pan(a, b);
    } else if (role === "orbit") rotate((previous.x - current.x) * 0.35, (current.y - previous.y) * 0.22);
    else pan(previous, current);
  });
  function release(event) {
    fingers.delete(event.pointerId);
    if (!fingers.size) canvas.style.cursor = "grab";
  }
  for (const name of ["pointerup", "pointercancel", "lostpointercapture"]) canvas.addEventListener(name, release);
  canvas.addEventListener("keydown", event => {
    const delta = {ArrowUp:[0,45], ArrowDown:[0,-45], ArrowLeft:[45,0], ArrowRight:[-45,0]}[event.key];
    if (!delta && !["+", "=", "-"].includes(event.key)) return;
    event.preventDefault();
    onGesture();
    if (!delta) zoom(event.key === "-" ? 1.24 : 0.8);
    else if (event.shiftKey) rotate(delta[0] / 3, -delta[1] / 5);
    else {
      const r = canvas.getBoundingClientRect();
      const a = {x:r.left + r.width / 2, y:r.top + r.height / 2};
      pan(a, {x:a.x + delta[0], y:a.y + delta[1]});
    }
  });

  return {
    local, rotate, zoom,
    target: () => target,
    setOrbit(value) { orbitMode = value; },
    setTop(value) { top = value; paint(); },
    overview(nextRange = campusOverview.range) {
      ({target, heading, pitch} = campusOverview);
      range = clamp(nextRange, MIN_RANGE, MAX_RANGE);
      setTarget(target);
      paint();
    },
    focus(next, distance = range, inclination = pitch) {
      setTarget(next);
      range = clamp(distance, MIN_RANGE, MAX_RANGE);
      pitch = clamp(inclination, MIN_PITCH, MAX_PITCH);
      paint();
    },
    follow(next) { setTarget(next); paint(); },
    fit(positions, minRange = 85) {
      if (!positions.length) return;
      const sphere = C.BoundingSphere.fromPoints(positions);
      const fovy = camera.frustum.fovy;
      const aperture = Math.min(fovy / 2, Math.atan(Math.tan(fovy / 2) * camera.frustum.aspectRatio));
      setTarget(local(sphere.center));
      range = clamp(sphere.radius * 1.2 / Math.sin(aperture), minRange, MAX_RANGE);
      paint();
    },
  };
}
