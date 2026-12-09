// Blender exports local (x,y,z) as glTF (x,z,-y).
export function campusModelAxes(C) {
  return { upAxis: C.Axis.Y, forwardAxis: C.Axis.X };
}

// Campus UTC is a local simulation, anchored at this synthetic WGS84 origin.
export const campusOrigin = Object.freeze([0, 0, 0]);
export const campusOverview = Object.freeze({
  target: Object.freeze([0, 0, 22]),
  range: 1000,
  heading: 135,
  pitch: -48,
});
