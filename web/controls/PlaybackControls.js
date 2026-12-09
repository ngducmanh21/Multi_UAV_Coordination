import { icon } from "./icons.js";
export function bindPlaybackControls(C, viewer, run, start) {
  const play = document.querySelector("#play"),
    scrubber = document.querySelector("#scrubber");
  scrubber.max = run.metrics.duration_s;
  play.onclick = () => {
    if (
      C.JulianDate.greaterThanOrEquals(
        viewer.clock.currentTime,
        viewer.clock.stopTime,
      )
    )
      viewer.clock.currentTime = start.clone();
    viewer.clock.shouldAnimate = !viewer.clock.shouldAnimate;
    viewer.scene.requestRender();
  };
  document.querySelector("#reset").onclick = () => {
    viewer.clock.currentTime = start.clone();
    viewer.clock.shouldAnimate = false;
    viewer.scene.requestRender();
  };
  scrubber.oninput = () => {
    viewer.clock.currentTime = C.JulianDate.addSeconds(
      start,
      +scrubber.value,
      new C.JulianDate(),
    );
    viewer.scene.requestRender();
  };
  document.querySelector("#speed").onchange = (e) => {
    viewer.clock.multiplier = +e.target.value;
  };
  const format = (t) =>
    `${Math.floor(t / 60)}:${Math.floor(t % 60)
      .toString()
      .padStart(2, "0")}`;
  const timeLabel = document.querySelector("#time");
  let lastLabel;
  viewer.clock.onTick.addEventListener((clock) => {
    const t = C.JulianDate.secondsDifference(clock.currentTime, start);
    if (t >= run.metrics.duration_s - 1e-6) clock.shouldAnimate = false;
    const state = clock.shouldAnimate ? "pause" : "play";
    if (play.dataset.state !== state) {
      play.innerHTML = icon(state);
      play.dataset.state = state;
      play.setAttribute("aria-label", state === "pause" ? "Pause simulation" : "Play simulation");
    }
    if (Number(scrubber.value) !== t) scrubber.value = t;
    const label = `${format(t)} / ${format(run.metrics.duration_s)}`;
    if (label !== lastLabel) {
      timeLabel.textContent = label;
      lastLabel = label;
    }
  });
}
