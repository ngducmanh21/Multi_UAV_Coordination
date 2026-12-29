import { validateOnlineReplay } from "./onlineContract.js";

const sessionKey = "utc-uav-live";
const disconnectedKey = "utc-uav-live-disconnected";
export const statusPath = "/api/operations/status";
const terminalStates = new Set(["ended", "stopped"]);

export function isActiveShift(info) {
  return Boolean(info?.operation && !terminalStates.has(info.control_state));
}

export function shiftLabel(info) {
  if (!info?.operation) return "Chưa mở ca";
  if (info.control_state === "paused") return info.paused_by_incident ? "Đang giữ vì sự cố" : "Tạm dừng";
  if (info.control_state === "stopped") return "Đã đóng ca";
  if (info.control_state === "ended") return info.status === "failed" ? "Ca lỗi" : "Hết ca";
  if (info.charging) return "Đang đổi / sạc pin";
  return info.waiting ? "Chờ đơn" : "Đang điều phối";
}

export function credentials(backend, token) {
  const url = new URL(backend);
  if (!["https:", "http:"].includes(url.protocol) || url.username || url.password) {
    throw new Error("Nhập địa chỉ backend HTTP hoặc HTTPS.");
  }
  if (location.protocol === "https:" && url.protocol !== "https:") {
    throw new Error("Dùng backend HTTPS hoặc mở ứng dụng trực tiếp trên máy chạy backend.");
  }
  if (!token.trim()) throw new Error("Nhập API token.");
  return {backend: url.origin, token: token.trim()};
}

function localConnection() {
  if (location.pathname.startsWith("/app/") &&
      ["127.0.0.1", "localhost", "[::1]"].includes(location.hostname)) {
    return {backend: location.origin, local: true};
  }
  return null;
}

export function savedSession() {
  try {
    const value = JSON.parse(sessionStorage.getItem(sessionKey));
    if (value?.local) return value.backend === location.origin ? localConnection() : null;
    return value && credentials(value.backend, value.token);
  } catch {
    return null;
  }
}

export function saveSession(session) {
  try {
    sessionStorage.setItem(sessionKey, JSON.stringify(session));
    sessionStorage.removeItem(disconnectedKey);
  } catch { /* Storage may be disabled. */ }
}

function disconnected() {
  try { return sessionStorage.getItem(disconnectedKey) === "1"; } catch { return false; }
}

export function connectionError(error) {
  if (error instanceof TypeError || error.name === "TimeoutError") {
    return "Không kết nối được backend. Kiểm tra địa chỉ và máy chủ.";
  }
  return error.message;
}

export function makeConnection({backend, local, token}) {
  return async (path, {method = "GET", body, response = "json"} = {}) => {
    const file = body instanceof File;
    const result = await fetch(backend + path, {
      method,
      headers: {
        ...(local ? {"X-UAV-Local": "1"} : {Authorization: "Bearer " + token}),
        ...(body == null ? {} : {"Content-Type": file
          ? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" : "application/json"}),
      },
      body: body == null || file ? body : JSON.stringify(body),
      signal: AbortSignal.timeout(file ? 30000 : 12000),
      redirect: "error",
      mode: local ? "same-origin" : "cors",
      cache: "no-store",
    });
    if (!result.ok) {
      const {detail} = await result.json().catch(() => ({}));
      const message = result.status === 401 ? (local
        ? "Backend chưa bật kết nối trực tiếp. Khởi động bằng scripts/start-local.ps1."
        : "API token không hợp lệ.")
        : result.status === 404 && path.startsWith("/api/operations/")
          ? "Backend chưa hỗ trợ luồng điều phối này. Hãy cập nhật backend."
          : Array.isArray(detail) ? detail.map(issue =>
            `${issue.row ? "Dòng " + issue.row + ": " : ""}${issue.message ?? issue.msg}`).join(" ")
          : typeof detail === "string" ? detail : "Yêu cầu chưa thực hiện được.";
      throw Object.assign(new Error(message), {status: result.status});
    }
    return response === "blob" ? result.blob() : result.json();
  };
}

export async function readShift(request, info) {
  const data = await request(`/api/operations/${encodeURIComponent(info.run_id)}/export`);
  if (data.run_id !== info.run_id || !data.run_metadata?.operation) {
    throw new Error("Ca đã thay đổi. Đang chờ nhận ca mới.");
  }
  validateOnlineReplay(data);
  return data;
}

export function pollLive(task, failed, interval = 1000) {
  let timer, busy = false, visible = true, refresh = false;
  async function poll() {
    if (busy || !visible) return;
    busy = true;
    try {
      await task(() => visible);
    } catch (error) {
      if (visible) failed(connectionError(error));
    } finally {
      busy = false;
      if (visible) timer = setTimeout(poll, refresh ? 0 : interval);
      refresh = false;
    }
  }
  function pollNow() {
    clearTimeout(timer);
    if (busy) refresh = true;
    else poll();
  }
  window.addEventListener("pagehide", () => {
    visible = false;
    clearTimeout(timer);
  });
  window.addEventListener("pageshow", event => {
    if (!event.persisted) return;
    if (!savedSession()) {
      location.reload();
      return;
    }
    visible = true;
    pollNow();
  });
  pollNow();
  return pollNow;
}

export function followShift(request, onUpdate, initial = {}) {
  let {info, data} = initial;
  return pollLive(async current => {
    const next = await request(statusPath);
    let snapshot = data;
    if (!next.operation) snapshot = null;
    else if (next.run_id !== data?.run_id || next.sequence !== data.snapshot.sequence) {
      snapshot = await readShift(request, next);
    }
    if (!current()) return;
    const changed = snapshot !== data;
    info = next;
    data = snapshot;
    onUpdate(info, data, changed);
  }, error => onUpdate(info, data, false, error));
}

export function bindLiveConnectionForm(onConnected) {
  const form = document.getElementById("connect-operations");
  const advanced = document.getElementById("advanced-backend");
  const feedback = document.getElementById("connect-feedback");
  const retry = document.getElementById("retry-connection");
  const label = document.getElementById("session-label");
  const disconnect = document.getElementById("disconnect");
  const submit = form.querySelector('button[type="submit"]');
  const saved = savedSession();
  const local = localConnection();
  if (!local) document.getElementById("local-link").hidden = false;
  if (saved) form.elements.backend.value = saved.backend;
  else if (local) form.elements.backend.value = local.backend;
  async function connect(session, fallback = null) {
    retry.disabled = true;
    submit.disabled = true;
    label.textContent = "Đang kết nối";
    disconnect.disabled = true;
    feedback.textContent = "Đang kiểm tra backend…";
    try {
      const path = statusPath + "?include_pads=true";
      let request = makeConnection(session), info;
      try {
        info = await request(path);
      } catch (error) {
        if (!fallback || error.status !== 401) throw error;
        session = fallback;
        request = makeConnection(session);
        info = await request(path);
      }
      await onConnected(request, info);
      saveSession(session);
      form.elements.token.value = "";
      advanced.hidden = true;
      retry.hidden = true;
      disconnect.disabled = false;
    } catch (error) {
      label.textContent = "Mất kết nối";
      feedback.textContent = connectionError(error);
      advanced.hidden = false;
      retry.hidden = !local;
    } finally {
      submit.disabled = false;
      retry.disabled = false;
    }
  }
  form.onsubmit = event => {
    event.preventDefault();
    try {
      const session = credentials(form.elements.backend.value, form.elements.token.value);
      connect(session);
    } catch (error) {
      feedback.textContent = connectionError(error);
    }
  };
  if (local) {
    const fallback = saved && !saved.local && saved.backend === local.backend ? saved : null;
    retry.onclick = () => connect(local, fallback);
  }
  if (disconnected()) {
    feedback.textContent = "Đã ngắt kết nối.";
    label.textContent = "Đã ngắt kết nối";
    retry.hidden = !local;
    advanced.hidden = Boolean(local);
  } else if (local || saved) {
    if (local && (!saved || saved.backend === local.backend)) retry.onclick();
    else connect(saved);
  } else {
    feedback.textContent = "Mở ứng dụng trên máy chạy backend hoặc chọn backend khác.";
    advanced.hidden = false;
  }
}

export function bindDisconnect() {
  document.getElementById("disconnect").onclick = () => {
    try {
      sessionStorage.removeItem(sessionKey);
      sessionStorage.setItem(disconnectedKey, "1");
    } catch { /* Storage may be disabled. */ }
    location.reload();
  };
}
