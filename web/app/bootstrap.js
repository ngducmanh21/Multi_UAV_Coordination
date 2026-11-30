import {loadRun} from '../data/loadRun.js';
import {createLocalFrame} from '../coordinates/localFrame.js';
import {configureClock} from '../playback/clock.js';
import {createSceneViewer} from '../scene/SceneViewer.js';
import {addCampusLayer} from '../layers/campus/CampusLayer.js';
import {addUavLayer} from '../layers/uav/UavLayer.js';
import {bindPlaybackControls} from '../controls/PlaybackControls.js';
const error = document.querySelector('#error');
try {
  const C = window.Cesium;
  if (!C) throw new Error('Chạy npm install trước khi mở viewer.');
  const run = await loadRun();
  const viewer = createSceneViewer(C);
  const {origin, world} = createLocalFrame(C, run.scenario.origin.lon_lat_height);
  const {start, at} = configureClock(C, viewer, run.metrics.duration_s);
  addCampusLayer(C, viewer, run, world);
  addUavLayer(C, viewer, run, world, start, at);
  viewer.camera.lookAt(origin,new C.HeadingPitchRange(C.Math.toRadians(25),C.Math.toRadians(-40),420));
  document.querySelector('#metrics').textContent=`${run.plans.length} UAV · Cách nhau tối thiểu ${run.metrics.minimum_separation_m?.toFixed(1) ?? '—'} m`;
  bindPlaybackControls(C, viewer, run, start);
} catch(e){error.textContent=e.message;console.error(e);}
