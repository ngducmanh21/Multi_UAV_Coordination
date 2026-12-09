import {
  bindLiveConnectionForm, connectionError, isActiveShift, pollLive,
} from "./liveOperations.js";
import { createLiveBuffer } from "../playback/liveBuffer.js";

const $ = id => document.getElementById(id);

function mapRequest(request, runId, after, sequence, eventCursor) {
  const query = new URLSearchParams({run_id: runId});
  if (after != null) {
    query.set("after_s", after);
    query.set("sequence", sequence);
  }
  if (eventCursor != null) query.set("after_event", eventCursor);
  return request(`/api/operations/map?${query}`);
}

function checkPacket(packet, ids, after = -1) {
  const {info, snapshot, telemetry, reset} = packet;
  const invalid = () => { throw new Error("Dữ liệu vị trí của ca không hợp lệ."); };
  if (!Number.isSafeInteger(info.sim_time) || !Number.isSafeInteger(info.sequence) ||
      typeof reset !== "boolean" || !Array.isArray(telemetry)) invalid();
  if (snapshot && (snapshot.sim_time !== info.sim_time || snapshot.sequence !== info.sequence ||
      !Array.isArray(snapshot.vehicles) || !Array.isArray(snapshot.orders) ||
      !Array.isArray(snapshot.closed_edges) || !snapshot.metrics)) invalid();
  const last = new Map();
  for (const sample of telemetry) {
    const t = sample.time_s;
    if (sample.run_id !== info.run_id || !ids.has(sample.uav_id) ||
        !Number.isSafeInteger(t) || t <= (last.get(sample.uav_id) ?? after) || t > info.sim_time ||
        ![sample.x, sample.y, sample.z].every(Number.isFinite) || typeof sample.status !== "string") invalid();
    last.set(sample.uav_id, t);
  }
  if ((reset || info.sim_time > after) &&
      [...ids].some(id => last.get(id) !== info.sim_time)) invalid();
}

function receiveEvents(packet, online) {
  const {events, event_cursor: next} = packet;
  if (next == null && events == null) return;
  const cursor = online.eventCursor;
  if (!Number.isSafeInteger(next) || next < (cursor ?? 0) || !Array.isArray(events) ||
      events.length > 40 || events.length > next - (cursor ?? 0) ||
      events.some((event, index) => event?.event_id !== `event-${next - events.length + index}` ||
        !Number.isSafeInteger(event.time_s) || typeof event.event_type !== "string" ||
        typeof event.message !== "string")) {
    throw new Error("Nhật ký điều phối không hợp lệ.");
  }
  const consecutive = cursor === next - events.length;
  online.events = [...(consecutive ? online.events ?? [] : []), ...events].slice(-40);
  online.eventCursor = next;
}

export function connectCampus() {
  const feedback = $("connect-feedback");
  const open = $("open-shift");
  return new Promise(resolve => {
    async function enter(request, info) {
      const packet = await mapRequest(request, info.run_id);
      if (packet.info?.run_id !== info.run_id || !packet.info.operation || !packet.snapshot) {
        throw new Error("Ca đã thay đổi. Hãy kết nối lại.");
      }
      const {config, telemetry} = packet;
      if (!config?.campus?.sha256 || !Array.isArray(config.fleet) || !config.fleet.length ||
          !config.nodes || Object.values(config.nodes).some(point =>
            !Array.isArray(point) || point.length !== 3 || !point.every(Number.isFinite))) {
        throw new Error("Dữ liệu Campus không hợp lệ.");
      }
      const fleet = new Set(config.fleet.map(v => v.uav_id));
      if (fleet.size !== config.fleet.length) throw new Error("Danh sách UAV không hợp lệ.");
      checkPacket(packet, fleet);
      const run = {
        run_id: info.run_id, live: true, scenario: config, telemetry,
        plans: config.fleet, online: {config, snapshot: packet.snapshot, corridor_replans: packet.corridor_replans},
      };
      receiveEvents(packet, run.online);
      $("connect-panel").hidden = true;
      resolve({request, run, info: {...info, ...packet.info}, fleet});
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
  const {run, request, fleet} = connection;
  const clock = viewer.clock;
  const buffer = createLiveBuffer();
  const at = t => C.JulianDate.addSeconds(start, t, new C.JulianDate());
  const stateAt = () => C.JulianDate.secondsDifference(clock.currentTime, start);
  let info = connection.info;
  let offline = false;
  const moving = state => state.control_state === "running" && !state.waiting;

  function updatePace() {
    const speed = buffer.speedAt(stateAt());
    clock.shouldAnimate = speed > 0;
    if (speed > 0) clock.multiplier = speed;
  }

  function updateClock(firstSample = null) {
    const cursor = buffer.accept(info.sim_time, moving(info), performance.now(), firstSample);
    clock.stopTime = at(info.sim_time);
    if (cursor != null) clock.currentTime = at(cursor);
    updatePace();
  }

  updateClock(run.telemetry[0].time_s);
  clock.onTick.addEventListener(() => {
    const value = `${Math.floor(stateAt())} s mô phỏng`;
    if ($("live-time").textContent !== value) $("live-time").textContent = value;
    updatePace();
  });

  onUpdate(info, true);
  return pollLive(async current => {
    const eventCursor = run.online.eventCursor;
    const packet = await mapRequest(request, run.run_id, info.sim_time, info.sequence, eventCursor);
    if (!current()) return;
    if (packet.info?.run_id !== run.run_id || !packet.info.operation || packet.rewound) {
      location.reload();
      return;
    }
    checkPacket(packet, fleet, info.sim_time);
    if (packet.info.sequence !== info.sequence && !packet.snapshot) {
      throw new Error("Thiếu trạng thái mới của ca điều phối.");
    }
    receiveEvents(packet, run.online);
    const controlChanged = info.control_state !== packet.info.control_state ||
      info.waiting !== packet.info.waiting || info.charging !== packet.info.charging;
    info = packet.info;
    if (packet.snapshot) {
      uavs.appendTelemetry(packet.telemetry);
      run.online.snapshot = packet.snapshot;
      run.online.corridor_replans = packet.corridor_replans;
      updateClock(packet.reset ? packet.telemetry[0].time_s : null);
      window.dispatchEvent(new Event("campus-update"));
      viewer.scene.requestRender();
    } else if (controlChanged) updateClock();
    if (packet.snapshot || controlChanged || offline || eventCursor !== run.online.eventCursor) onUpdate(info, true);
    offline = false;
  }, error => {
    if (!offline) onUpdate(info, false, error);
    offline = true;
  }, 200);
}
