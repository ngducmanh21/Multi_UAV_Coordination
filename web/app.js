import {createSceneViewer} from './components/SceneViewer.js';
import {addCampusLayer} from './components/CampusLayer.js';
import {addUavLayer} from './components/UavLayer.js';
import {bindPlaybackControls} from './components/PlaybackControls.js';
const error = document.querySelector('#error');
try {
  const C = window.Cesium;
  if (!C) throw new Error('Chạy npm install trước khi mở viewer.');
  const response = await fetch('./run.json');
  if (!response.ok) throw new Error('Chạy python3 -m core để tạo kết quả trước.');
  const run = await response.json();
  const viewer = createSceneViewer(C);
  const origin = C.Cartesian3.fromDegrees(...run.scenario.origin.lon_lat_height);
  const matrix=C.Transforms.eastNorthUpToFixedFrame(origin);
  const world=p=>C.Matrix4.multiplyByPoint(matrix,new C.Cartesian3(...p),new C.Cartesian3());
  const start=C.JulianDate.fromIso8601('2026-01-01T00:00:00Z');
  const at=t=>C.JulianDate.addSeconds(start,t,new C.JulianDate());
  const end=at(run.metrics.duration_s);
  viewer.clock.startTime=start.clone();viewer.clock.stopTime=end.clone();viewer.clock.currentTime=start.clone();
  viewer.clock.clockRange=C.ClockRange.CLAMPED;viewer.clock.shouldAnimate=false;
  viewer.timeline.zoomTo(start,end);
  addCampusLayer(C, viewer, run, world);
  addUavLayer(C, viewer, run, world, start, at);
  viewer.camera.lookAt(origin,new C.HeadingPitchRange(C.Math.toRadians(25),C.Math.toRadians(-40),420));
  document.querySelector('#metrics').textContent=`${run.plans.length} UAV · Cách nhau tối thiểu ${run.metrics.minimum_separation_m?.toFixed(1) ?? '—'} m`;
  bindPlaybackControls(C, viewer, run, start);
} catch(e){error.textContent=e.message;console.error(e);}
