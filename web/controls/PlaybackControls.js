export function bindPlaybackControls(C, viewer, run, start) {
  document.querySelector('#play').onclick=()=>{viewer.clock.shouldAnimate=!viewer.clock.shouldAnimate;};
  document.querySelector('#reset').onclick=()=>{viewer.clock.currentTime=start.clone();viewer.clock.shouldAnimate=false;};
  viewer.clock.onTick.addEventListener(clock=>{
    const t=C.JulianDate.secondsDifference(clock.currentTime,start);
    document.querySelector('#time').textContent=`${t.toFixed(1)} / ${run.metrics.duration_s.toFixed(1)} giây`;
  });
}
