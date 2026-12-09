import { campusReplay } from "./campusReplay.js";

const $ = id => document.getElementById(id);

function describe(error) {
  if (Array.isArray(error)) return error.map(issue =>
    `${issue.row ? "Dòng " + issue.row + ": " : ""}${issue.message ?? issue.msg}`,
  ).join(" ");
  return error || "Yêu cầu chưa thực hiện được.";
}

export function makeConnection(base, token) {
  return async (path, { method = "GET", body, response = "json" } = {}) => {
    const file = body instanceof File;
    const result = await fetch(base + path, {
      method,
      headers: {
        Authorization: "Bearer " + token,
        ...(body == null ? {} : {"Content-Type": file
          ? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" : "application/json"}),
      },
      body: body == null || file ? body : JSON.stringify(body),
      signal: AbortSignal.timeout(file ? 30000 : 12000),
      cache: "no-store",
    });
    if (!result.ok) {
      const error = await result.json().catch(() => ({}));
      const message = result.status === 401 ? "API token không hợp lệ."
        : result.status === 404 && path.startsWith("/api/operations/")
          ? "Backend chưa hỗ trợ luồng điều phối này. Hãy cập nhật backend."
          : describe(error.detail);
      throw new Error(message);
    }
    return response === "blob" ? result.blob() : result.json();
  };
}

/** Keep API credentials in this page's memory. */
export function connectCampus() {
  const form = $("connect-operations");
  const feedback = $("connect-feedback");
  const open = $("open-shift");
  const local = $("local-link");
  if (location.pathname.startsWith("/app/")) form.elements.backend.value = location.origin;
  else local.hidden = false;

  return new Promise(resolve => {
    async function enter(request, info) {
      const data = await request("/api/export");
      if (data.run_id !== info.run_id || !data.run_metadata?.operation) {
        throw new Error("Ca đã thay đổi. Kết nối backend để chọn lại ca.");
      }
      const run = Object.assign(campusReplay(data), {live: true});
      $("connect-panel").hidden = true;
      resolve({request, run, info});
    }

    form.onsubmit = async event => {
      event.preventDefault();
      const submit = form.querySelector('button[type="submit"]');
      submit.disabled = true;
      open.hidden = true;
      feedback.textContent = "Đang kiểm tra backend…";
      try {
        const url = new URL(form.elements.backend.value);
        if (!["https:", "http:"].includes(url.protocol)) throw new Error("Nhập URL HTTP hoặc HTTPS.");
        if (location.protocol === "https:" && url.protocol === "http:") {
          throw new Error("Backend local dùng HTTP. Chọn «Mở trên máy chạy backend» để kết nối.");
        }
        const request = makeConnection(url.origin, form.elements.token.value.trim());
        const info = await request("/api/operations/status?include_pads=true");
        if (info.operation && !["ended", "stopped"].includes(info.control_state)) {
          await enter(request, info);
          return;
        }
        if (!info.operation && info.control_state === "running") {
          throw new Error("Một phiên thử đang chạy. Tạm dừng phiên trong Simulation Lab rồi kết nối lại.");
        }
        const switchFrom = !info.operation && ["paused", "ready"].includes(info.control_state)
          ? info.run_id : null;
        feedback.textContent = switchFrom
          ? "Có phiên thử đang lưu. Mở ca mới sẽ giữ phiên thử trong lịch sử."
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
            feedback.textContent = error.message;
          } finally {
            open.disabled = false;
          }
        };
      } catch (error) {
        feedback.textContent = error.message === "Failed to fetch"
          ? "Không kết nối được backend. Kiểm tra URL và máy chủ." : error.message;
      } finally {
        submit.disabled = false;
      }
    };
  });
}

export function followLiveCampus(connection, C, viewer, start, uavs, onUpdate) {
  const {run, request} = connection;
  const clock = viewer.clock;
  const at = t => C.JulianDate.addSeconds(start, t, new C.JulianDate());
  let info = connection.info;
  let stopped = false;
  const stateAt = () => Math.floor(C.JulianDate.secondsDifference(clock.currentTime, start));
  clock.currentTime = at(run.online.snapshot.sim_time);
  clock.stopTime = at(run.online.snapshot.sim_time);
  clock.onTick.addEventListener(() => {
    const value = `${stateAt()} s mô phỏng`;
    if ($("live-time").textContent !== value) $("live-time").textContent = value;
    if (C.JulianDate.greaterThanOrEquals(clock.currentTime, clock.stopTime)) clock.shouldAnimate = false;
  });

  async function tick() {
    try {
      info = await request("/api/operations/status");
      if (stopped) return;
      if (info.run_id !== run.run_id) throw new Error("Ca đã thay đổi. Kết nối lại để xem ca mới.");
      if (info.sequence !== run.online.snapshot.sequence) {
        const data = await request("/api/export");
        if (stopped) return;
        if (data.run_id !== run.run_id) throw new Error("Ca đã thay đổi. Kết nối lại để xem ca mới.");
        if (data.config.campus.sha256 !== run.scenario.campus.sha256) throw new Error("Mạng Campus đã đổi.");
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
    } catch (error) {
      if (!stopped) onUpdate(info, false, error.message);
    }
    if (!stopped) setTimeout(tick, 1000);
  }
  onUpdate(info, true);
  window.addEventListener("pagehide", () => { stopped = true; }, {once: true});
  tick();
}
