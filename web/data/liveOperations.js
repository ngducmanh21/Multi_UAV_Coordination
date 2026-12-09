import { validateOnlineReplay } from "./onlineContract.js";

const sessionKey = "utc-uav-live";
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
  if (info.charging) return "Đang sạc tại hub";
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

export function savedSession() {
  try {
    const value = JSON.parse(sessionStorage.getItem(sessionKey));
    return value && credentials(value.backend, value.token);
  } catch {
    return null;
  }
}

export function saveSession(session) {
  try { sessionStorage.setItem(sessionKey, JSON.stringify(session)); } catch { /* Storage may be disabled. */ }
}

export function clearSession() {
  try { sessionStorage.removeItem(sessionKey); } catch { /* Storage may be disabled. */ }
}

export function connectionError(error) {
  if (error instanceof TypeError || error.name === "TimeoutError") {
    return "Không kết nối được backend. Kiểm tra địa chỉ và máy chủ.";
  }
  return error.message;
}

export function makeConnection({backend, token}) {
  return async (path, {method = "GET", body, response = "json"} = {}) => {
    const file = body instanceof File;
    const result = await fetch(backend + path, {
      method,
      headers: {
        Authorization: "Bearer " + token,
        ...(body == null ? {} : {"Content-Type": file
          ? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" : "application/json"}),
      },
      body: body == null || file ? body : JSON.stringify(body),
      signal: AbortSignal.timeout(file ? 30000 : 12000),
      redirect: "error",
      cache: "no-store",
    });
    if (!result.ok) {
      const {detail} = await result.json().catch(() => ({}));
      const message = result.status === 401 ? "API token không hợp lệ."
        : result.status === 404 && path.startsWith("/api/operations/")
          ? "Backend chưa hỗ trợ luồng điều phối này. Hãy cập nhật backend."
          : Array.isArray(detail) ? detail.map(issue =>
            `${issue.row ? "Dòng " + issue.row + ": " : ""}${issue.message ?? issue.msg}`).join(" ")
          : typeof detail === "string" ? detail : "Yêu cầu chưa thực hiện được.";
      throw new Error(message);
    }
    return response === "blob" ? result.blob() : result.json();
  };
}

export async function readShift(request, info) {
  const data = await request("/api/export");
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
  const feedback = document.getElementById("connect-feedback");
  const submit = form.querySelector('button[type="submit"]');
  const saved = savedSession();
  if (saved) form.elements.backend.value = saved.backend;
  else if (location.pathname.startsWith("/app/")) form.elements.backend.value = location.origin;
  else {
    const local = document.getElementById("local-link");
    if (local) local.hidden = false;
  }
  async function connect(session) {
    submit.disabled = true;
    feedback.textContent = "Đang kiểm tra backend…";
    try {
      const request = makeConnection(session);
      const info = await request(statusPath + "?include_pads=true");
      saveSession(session);
      form.elements.token.value = "";
      await onConnected(request, info);
    } catch (error) {
      feedback.textContent = connectionError(error);
    } finally {
      submit.disabled = false;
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
  if (saved) connect(saved);
}

export function bindDisconnect() {
  document.getElementById("disconnect").onclick = () => {
    clearSession();
    location.reload();
  };
}
