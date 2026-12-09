import { campusReplay } from "./campusReplay.js";
import {
  bindLiveConnectionForm, connectionError, followShift, isActiveShift, readShift,
} from "./liveOperations.js";

const $ = id => document.getElementById(id);

export function connectCampus() {
  const feedback = $("connect-feedback");
  const open = $("open-shift");
  return new Promise(resolve => {
    async function enter(request, info) {
      const data = await readShift(request, info);
      const run = Object.assign(campusReplay(data), {live: true});
      $("connect-panel").hidden = true;
      resolve({request, run, info});
    }
    bindLiveConnectionForm(async (request, info) => {
      open.hidden = true;
      $("session-label").textContent = "Backend đã kết nối";
      if (isActiveShift(info)) {
        await enter(request, info);
        return;
      }
      if (!info.operation && info.control_state === "running") {
        throw new Error("Một phiên thử đang chạy. Tạm dừng phiên trong Simulation Lab rồi kết nối lại.");
      }
      const switchFrom = !info.operation && ["paused", "ready"].includes(info.control_state)
        ? info.run_id : null;
      feedback.textContent = switchFrom
        ? "Mở ca mới sẽ giữ phiên thử hiện tại trong lịch sử."
        : "Backend đã kết nối. Mở ca để bắt đầu nhận đơn.";
      open.textContent = switchFrom ? "Mở ca mới và giữ phiên cũ" : "Mở ca điều phối";
      open.hidden = false;
      open.onclick = async () => {
        open.disabled = true;
        try {
          const next = await request("/api/operations/open", {
            method: "POST", body: {switch_from: switchFrom},
          });
          await enter(request, next);
        } catch (error) {
          feedback.textContent = connectionError(error);
        } finally {
          open.disabled = false;
        }
      };
    });
  });
}

export function followLiveCampus(connection, C, viewer, start, uavs, onUpdate) {
  const {run, request} = connection;
  const clock = viewer.clock;
  const at = t => C.JulianDate.addSeconds(start, t, new C.JulianDate());
  const stateAt = () => Math.floor(C.JulianDate.secondsDifference(clock.currentTime, start));
  clock.currentTime = at(run.online.snapshot.sim_time);
  clock.stopTime = at(run.online.snapshot.sim_time);
  clock.onTick.addEventListener(() => {
    const value = `${stateAt()} s mô phỏng`;
    if ($("live-time").textContent !== value) $("live-time").textContent = value;
    if (C.JulianDate.greaterThanOrEquals(clock.currentTime, clock.stopTime)) clock.shouldAnimate = false;
  });

  onUpdate(connection.info, true);
  return followShift(request, (info, data, changed, error) => {
    if (error) {
      onUpdate(info, false, error);
      return;
    }
    if (data?.run_id !== run.run_id) {
      location.reload();
      return;
    }
    if (changed) {
      if (data.config.campus.sha256 !== run.scenario.campus.sha256) {
        location.reload();
        return;
      }
      const next = campusReplay(data);
      uavs.appendTelemetry(data.telemetry);
      Object.assign(run, next, {live: true});
      const t = data.snapshot.sim_time;
      const remaining = t - C.JulianDate.secondsDifference(clock.currentTime, start);
      clock.stopTime = at(t);
      clock.shouldAnimate = data.snapshot.control_state === "running" && remaining > 0;
      if (clock.shouldAnimate) clock.multiplier = remaining;
      else clock.currentTime = at(t);
      window.dispatchEvent(new Event("campus-update"));
      viewer.scene.requestRender();
    }
    onUpdate(info, true);
  }, {info: connection.info, data: run.online});
}
