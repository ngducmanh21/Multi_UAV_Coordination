// Blender export maps local (x,y,z) to glTF (x,z,-y).
// Cesium must only undo Y-up, without its default extra Z-forward -> X-forward rotation.
export function campusModelAxes(Cesium) {
  return { upAxis: Cesium.Axis.Y, forwardAxis: Cesium.Axis.X };
}
