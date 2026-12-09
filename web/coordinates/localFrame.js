/** ENU metres to Earth-fixed coordinates; origin is WGS84 lon/lat/height. */
export function createLocalFrame(C, lonLatHeight) {
  const origin = C.Cartesian3.fromDegrees(...lonLatHeight);
  const matrix = C.Transforms.eastNorthUpToFixedFrame(origin);
  const world = point => C.Matrix4.multiplyByPoint(
    matrix, new C.Cartesian3(...point), new C.Cartesian3());
  return {origin, matrix, world};
}
