import {addSharedCampus} from "../layers/campus/SharedCampus.js";
import { createSceneViewer } from "../scene/SceneViewer.js";
import { createLocalFrame } from "../coordinates/localFrame.js";
import { validateOnlineReplay } from "../data/onlineContract.js";
const $ = (id) => document.getElementById(id);
const escape = (value) =>
  String(value ?? "—").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
let base = "",
  token = "",
  socket = null,
  current = null,
  mapRun = null,
  viewer = null,
  world = null,
  entities = new Map(),
  generation = 0,
  replay = null,
  lastSequence = -1,
  formRun = null;
let sharedCampus = null, campusLoad = 0;
$("backend").value = location.pathname.startsWith("/app/")
  ? location.origin
  : "";
const say = (text) => {
  $("feedback").textContent = text;
};
async function request(path, method = "GET", body) {
  const response = await fetch(base + path, {
    method,
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
    },
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail ?? `HTTP ${response.status}`);
  return data;
}
function controls(connected) {
  const active =
    connected &&
    !replay &&
    current &&
    !["ended", "stopped"].includes(current.control_state);
  $("create").disabled = !connected || Boolean(active);
  for (const id of ["refresh-runs", "replay-saved"])
    $(id).disabled = !base || !token;
  $("restore-run").disabled = !connected || Boolean(active);
  for (const id of ["start", "pause", "stop"]) $(id).disabled = !active;
  $("export-run").disabled = !connected || !current || Boolean(replay);
  document
    .querySelectorAll("[data-event]")
    .forEach((button) => (button.disabled = !active));
}
function drawMap(state) {
  if (!window.Cesium) {
    say(
      "Cesium chưa tải được. Số liệu vẫn hiển thị; hãy build frontend để có tài nguyên bản đồ.",
    );
    return;
  }
  const C = window.Cesium;
  if (!viewer) viewer = createSceneViewer(C);
  if (mapRun !== state.run_id) {
    mapRun = state.run_id;
    sharedCampus?.dispose(); sharedCampus=null;
    const load = ++campusLoad;
    viewer.entities.removeAll();
    entities.clear();
    const frame = createLocalFrame(C, state.scenario.origin.lon_lat_height);
    world = frame.world;
    if(state.scenario.campus) addSharedCampus(C,viewer,state.scenario,world,{routes:false}).then(layer=>{if(load!==campusLoad)layer.dispose();else sharedCampus=layer;}).catch(e=>say(e.message));
    for (const [id, pos] of Object.entries(state.scenario.nodes).filter(()=>!state.scenario.campus))
      viewer.entities.add({
        id: "node-" + id,
        position: world(pos),
        point: { pixelSize: 6, color: C.Color.WHITE },
        label: {
          text: id,
          font: "11px sans-serif",
          pixelOffset: new C.Cartesian2(0, -12),
        },
      });
    for (const [a, b] of state.scenario.edges)
      viewer.entities.add({
        id: "edge-" + [a, b].sort().join("-"),
        polyline: {
          positions: [
            world(state.scenario.nodes[a]),
            world(state.scenario.nodes[b]),
          ],
          arcType:C.ArcType.NONE,
          width: state.scenario.campus ? 1 : 3,
          material: C.Color.fromCssColorString("#a4c8eb").withAlpha(state.scenario.campus ? 0.1 : 1),
        },
      });
    viewer.camera.lookAt(
      world(state.scenario.campus ? [0,0,20] : [60, 60, 20]),
      new C.HeadingPitchRange(0, C.Math.toRadians(-55), state.scenario.campus ? 1000 : 330),
    );
  }
  for (const [a, b] of state.scenario.edges) {
    const closed = state.closed_edges.some(
      (e) => e.includes(a) && e.includes(b),
    );
    viewer.entities.getById(
      "edge-" + [a, b].sort().join("-"),
    ).polyline.material = closed
      ? C.Color.RED
      : C.Color.fromCssColorString("#a4c8eb").withAlpha(state.scenario.campus ? 0.1 : 1);
  }
  for (const [i, v] of state.vehicles.entries()) {
    let entity = entities.get(v.uav_id);
    if (!entity) {
      entity = viewer.entities.add({
        id: v.uav_id,
        ...(state.scenario.campus ? {model:{uri:"assets/campus/uav.glb"},orientation:C.Transforms.headingPitchRollQuaternion(world([0,0,0]),new C.HeadingPitchRoll())} : {point: {
          pixelSize: 14,
          color: [C.Color.CYAN, C.Color.ORANGE, C.Color.LIME, C.Color.VIOLET][
            i % 4
          ],
          outlineWidth: 2,
          outlineColor: C.Color.WHITE,
        }}),
        label: {
          text: v.uav_id,
          font: "12px sans-serif",
          pixelOffset: new C.Cartesian2(0, -30),
        },
      });
      entities.set(v.uav_id, entity);
    }
    const target = world(v.position);
    const previous = entity.position?.getValue(C.JulianDate.now());
    const started = performance.now();
    entity.position =
      !state.scenario.campus && !replay && state.control_state === "running" && previous
        ? new C.CallbackPositionProperty(
            (_time, result) =>
              C.Cartesian3.lerp(
                previous,
                target,
                Math.min(1, (performance.now() - started) / 150),
                result,
              ),
            false,
          )
        : target;
  }
}
function render(state) {
  if (!state) {
    current = null;
    ((lastSequence = -1), (formRun = null));
    mapRun = null;
    sharedCampus?.dispose(); sharedCampus=null; campusLoad++;
    viewer?.entities.removeAll();
    entities.clear();
    $("run-info").textContent = "Backend đã kết nối · chưa có phiên hoạt động";
    $("checkpoint").textContent = "Checkpoint: —";
    $("live-fleet").textContent = "Chưa có phiên.";
    $("live-metrics").textContent = "";
    $("live-events").textContent = "Chưa có sự kiện.";
    $("decision-rows").replaceChildren();
    $("order-rows").replaceChildren();
    $("order-summary").textContent = "Chưa có phiên.";
    controls(true);
    say("Backend đã kết nối. Chọn policy và tạo phiên.");
    return;
  }
  if (
    !replay &&
    current?.run_id === state.run_id &&
    state.sequence < lastSequence
  )
    return;
  lastSequence = state.sequence;
  current = state;
  if (formRun !== state.run_id) {
    formRun = state.run_id;
    $("order-goal").innerHTML = (state.scenario.campus ? state.scenario.campus.pads.map(p=>p.node) : Object.keys(state.scenario.nodes))
      .filter((n) => !state.scenario.fleet.some((v) => v.home === n))
      .map(
        (n) => `<option value="${escape(n)}" ${n === "6" ? "selected" : ""}>${escape(state.scenario.campus?.pads.find(p=>p.node===n)?.code ?? n)}</option>`,
      )
      .join("");
    $("event-edge").innerHTML = state.scenario.edges
      .map(
        (e) =>
          `<option value="${escape(e.join(","))}" ${e.join(",") === "5,6" ? "selected" : ""}>${escape(e.join(" → "))}</option>`,
      )
      .join("");
    $("event-uav").innerHTML = state.vehicles
      .map((v) => `<option>${escape(v.uav_id)}</option>`)
      .join("");
  }
  $("kpi-title").textContent = replay
    ? "KPI tổng kết toàn run"
    : "KPI của phiên";
  const labels = {
    pending: "Chờ lấy",
    onboard: "Đang mang",
    delivered: "Đã giao",
  };
  $("order-rows").innerHTML = state.orders
    .map(
      (o) =>
        `<tr><td>${escape(o.order_id)}</td><td>${escape(state.scenario.campus?.pads.find(p=>p.node===o.goal)?.code ?? o.goal)}</td><td>${escape(o.mass_kg)} kg</td><td>${escape(o.deadline_s)}s</td><td>${escape(o.assigned_uav ?? "—")}</td><td>${escape(labels[o.state] ?? o.state)}</td></tr>`,
    )
    .join("");
  $("order-summary").textContent =
    `${state.orders.length} đơn đang hiển thị · ${state.orders.filter((o) => o.state !== "delivered").length} chưa giao${state.failure_reason ? " · Lý do kết thúc: " + state.failure_reason : ""}`;
  $("run-info").textContent =
    `${replay ? "REPLAY V3" : "LIVE SIMULATION"} · ${state.run_id} · ${{ ready: "Sẵn sàng", running: "Đang chạy", paused: "Tạm dừng", ended: "Đã kết thúc", stopped: "Đã dừng" }[state.control_state] ?? state.control_state}${state.failure_reason ? " / " + state.failure_reason : ""} · T+${state.sim_time}s · plan ${state.plan_version}`;
  $("checkpoint").textContent =
    `${state.policy.name} · Tối đa ${state.scenario.max_active_uavs ?? state.vehicles.length}/${state.vehicles.length} UAV hoạt động · ${state.policy.checkpoint_sha256 ?? "không dùng checkpoint"}`;
  $("live-fleet").innerHTML = state.vehicles
    .map(
      (v) =>
        `<div class="vehicle-line"><strong>${escape(v.uav_id)} · ${escape(v.state)}</strong>Năng lượng: ${v.energy_wh.toFixed(3)} Wh · ${v.cargo.length} kiện<br>Đích: ${escape(replay ? "không lưu trong mẫu replay" : (v.target ?? "đỗ tại kho"))}</div>`,
    )
    .join("");
  const m = state.metrics;
  $("live-metrics").textContent =
    (replay
      ? `Kết quả toàn run: ${replay.snapshot.status}${replay.snapshot.failure_reason ? " / " + replay.snapshot.failure_reason : ""}\n`
      : "") +
    `Giao được: ${m.delivered}/${m.total_orders}\nĐúng hạn / tổng đơn: ${(m.on_time_rate * 100).toFixed(1)}%\nNăng lượng: ${m.energy_wh.toFixed(3)} Wh\nChờ: ${m.wait_s}s\nKhoảng cách nhỏ nhất: ${m.minimum_separation_m?.toFixed(2) ?? "chưa đo"} m\nBước vi phạm: ${m.separation_violation_steps}\nCan thiệp: ${(m.intervention_rate * 100).toFixed(1)}%\nBế tắc: ${m.deadlock_count ?? "chưa đo"}\nTái lập kế hoạch: ${m.replan_ms_mean?.toFixed(2) ?? "—"} ms\nSuy luận: ${state.inference_ms?.toFixed(2) ?? "—"} ms`;
  $("decision-rows").innerHTML = state.policy_decisions
    .map(
      (d) =>
        `<tr><td>${escape(d.uav_id)}</td><td>${escape(d.time_s)}s</td><td>${escape(d.proposed_action)}</td><td>${escape(d.executed_action)}</td><td>${escape(d.intervention_reason ?? "không sửa")}</td></tr>`,
    )
    .join("");
  $("live-events").textContent =
    state.events
      .map((e) => `T+${e.time_s}s · ${e.event_type}: ${e.message}`)
      .join("\n") || "Chưa có sự kiện.";
  $("decision-note").textContent =
    `Hành động 0 = WAIT; 1–${(state.scenario.action_size ?? 5)-1} là slot cạnh kề theo ID node tăng dần. ${state.scenario.campus ? "Campus hỗ trợ Graph-MAPPO riêng; checkpoint grid không tương thích." : "Policy học là checkpoint thử nghiệm."}`;
  drawMap(state);
  controls(Boolean(socket && socket.readyState === WebSocket.OPEN));
}
function connectStream(myGeneration) {
  const ws = new WebSocket(base.replace(/^http/, "ws") + "/api/stream");
  socket = ws;
  ws.onopen = () => {
    if (myGeneration !== generation) {
      ws.close();
      return;
    }
    ws.send(JSON.stringify({ token }));
    $("connection").textContent = "Đã kết nối · live simulation";
    controls(true);
  };
  ws.onmessage = (event) => {
    if (myGeneration === generation) render(JSON.parse(event.data));
  };
  ws.onclose = () => {
    if (myGeneration !== generation) return;
    $("connection").textContent =
      "Mất kết nối · dữ liệu đang giữ là snapshot cũ";
    controls(false);
    say("Phiên backend không tự tạo lại. Đang thử lấy snapshot để nối lại…");
    setTimeout(async () => {
      if (myGeneration !== generation) return;
      try {
        restrictCampusPolicy();
    render(await request("/api/snapshot"));
        connectStream(myGeneration);
      } catch (error) {
        say(error.message + " · Bấm Kết nối để thử lại.");
      }
    }, 2000);
  };
}
$("connect").onclick = async () => {
  try {
    const url = new URL($("backend").value);
    if (!["http:", "https:"].includes(url.protocol))
      throw new Error("URL cần http hoặc https");
    if (location.protocol === "https:" && url.protocol !== "https:")
      throw new Error(
        "Trang HTTPS cần backend HTTPS. Với backend local, mở trang từ http://127.0.0.1:8000/app/simulation.html",
      );
    base = url.origin;
    token = $("token").value.trim();
    if (!token) throw new Error("Nhập API token local.");
    generation++;
    socket?.close();
    replay = null;
    $("replay-controls").hidden = true;
    const system = await request("/api/system");
    $("storage-info").textContent =
      `Lưu trữ: ${system.storage} · engine ${system.engine_version}${system.restore_error ? " · Không tự khôi phục: " + system.restore_error : ""}`;
    const policies = await request("/api/policies");
    for (const option of $("policy").options) {
      const p = policies.find((p) => p.name === option.value);
      option.dataset.available=String(Boolean(p?.available));
      option.disabled = !p?.available;
      option.textContent =
        option.value +
        (p?.available
          ? option.value === "heuristic"
            ? ""
            : " · thử nghiệm"
          : " · chưa có checkpoint");
    }
    restrictCampusPolicy();
    render(await request("/api/snapshot"));
    connectStream(generation);
    say("Đã lấy trạng thái backend. Tải lại trang không tạo phiên mới.");
  } catch (error) {
    controls(false);
    say(error.message);
  }
};
$("create").onclick = async () => {
  $("create").disabled = true;
  say("Đang tạo phiên và tải checkpoint… Lần tải đầu có thể mất vài giây.");
  try {
    render(
      await request("/api/runs", "POST", {
        seed: Number($("seed").value),
        orders: Number($("orders").value),
        uavs: Number($("uavs").value),
        map_id: $("map-id").value,
        horizon_s: $("map-id").value === "utc-campus" ? 1200 : 240,
        dispatcher: $("dispatcher").value,
        policy: $("policy").value,
      }),
    );
    say("Phiên đã tạo, bấm Chạy.");
  } catch (e) {
    say(e.message);
    controls(Boolean(base && token));
  }
};
for (const command of ["start", "pause", "stop"])
  $(command).onclick = async () => {
    try {
      render(await request("/api/control/" + command, "POST"));
    } catch (e) {
      say(e.message);
    }
  };
document.querySelectorAll("[data-event]").forEach(
  (button) =>
    (button.onclick = async () => {
      const event = {
        order: {
          type: "new_order",
          order: {
            order_id: "NEW-" + Date.now(),
            goal: $("order-goal").value,
            mass_kg: Number($("order-mass").value),
            deadline_s:
              (current?.sim_time ?? 0) + Number($("order-deadline").value),
          },
        },
        close: { type: "close_edge", edge: $("event-edge").value.split(",") },
        open: { type: "open_edge", edge: $("event-edge").value.split(",") },
        slow: { type: "slow_uav", uav_id: $("event-uav").value, factor: 0.5 },
      }[button.dataset.event];
      try {
        render(await request("/api/events", "POST", event));
        say("Đã ghi nhận sự kiện " + event.type);
      } catch (e) {
        say(e.message);
      }
    }),
);
$("export-run").onclick = async () => {
  try {
    const data = await request("/api/export");
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = data.run_id + "-v3.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (e) {
    say(e.message);
  }
};
$("replay-file").onchange = async (event) => {
  try {
    const file = event.target.files[0];
    if (!file) return;
    if (file.size > 30_000_000) throw new Error("File vượt giới hạn 30 MB.");
    const data = JSON.parse(await file.text());
    openReplay(data);
  } catch (e) {
    say(e.message);
  }
};
function openReplay(data) {
  validateOnlineReplay(data);
  if (
    data.schema_version !== "3.0" ||
    !data.snapshot?.scenario?.nodes ||
    !Array.isArray(data.telemetry) ||
    !Array.isArray(data.vehicle_state) ||
    !data.telemetry.length
  )
    throw new Error("Cần file export v3 từ Simulation Lab.");
  if (
    data.telemetry.some(
      (s) => ![s.time_s, s.x, s.y, s.z].every(Number.isFinite),
    )
  )
    throw new Error("Telemetry chứa giá trị không hợp lệ.");
  generation++;
  socket?.close();
  replay = data;
  ((lastSequence = -1), (formRun = null));
  $("connection").textContent = "Replay local · không điều khiển backend";
  $("replay-controls").hidden = false;
  $("replay-slider").max = data.telemetry.reduce(
    (max, sample) => Math.max(max, sample.time_s),
    0,
  );
  $("replay-slider").value = 0;
  showReplay();
  say("Đã mở kết quả lưu. Dùng thanh thời gian phía trên bản đồ để xem lại.");
  controls(false);
}
for (const [id, file] of [
  ["example-replay", "campus-example.json"],
  ["learned-replay", "learned-example.json"],
  ["campus-learned-replay", "campus-stable-example.json"],
]) {
  $(id).onclick = async () => {
    try {
      const response = await fetch("data/" + file);
      if (!response.ok) throw new Error("Không tải được replay đã lưu.");
      openReplay(await response.json());
    } catch (e) {
      say(e.message);
    }
  };
}
function showReplay() {
  const t = Number($("replay-slider").value),
    state = structuredClone(replay.snapshot);
  state.sim_time = t;
  state.status = "replay";
  state.failure_reason =
    t >= replay.snapshot.sim_time ? replay.snapshot.failure_reason : null;
  state.control_state = "paused";
  state.vehicles = state.scenario.fleet.map((v) => {
    const p = replay.telemetry
      .filter((s) => s.uav_id === v.uav_id && s.time_s <= t)
      .at(-1);
    const s = replay.vehicle_state
      .filter((s) => s.uav_id === v.uav_id && s.time_s <= t)
      .at(-1);
    return {
      ...v,
      ...s,
      position: [p.x, p.y, p.z],
      target: null,
      cargo: s.cargo,
    };
  });
  state.orders = replay.snapshot.orders
    .filter((o) => o.release_time_s <= t)
    .map((o) => {
      const assignment = replay.assignments.find(
        (a) => a.order_id === o.order_id && a.time_s <= t,
      );
      const delivered = o.delivered_at != null && o.delivered_at <= t;
      return {
        ...o,
        state: delivered ? "delivered" : assignment ? "onboard" : "pending",
        assigned_uav: assignment?.uav_id ?? null,
      };
    });
  state.events = replay.events.filter((e) => e.time_s <= t).slice(-20);
  state.policy_decisions = replay.policy_decisions
    .filter((d) => d.time_s <= t)
    .slice(-state.vehicles.length);
  state.closed_edges = [];
  for (const e of replay.events.filter((e) => e.time_s <= t)) {
    if (e.event_type === "close_edge") state.closed_edges.push(e.payload.edge);
    if (e.event_type === "open_edge")
      state.closed_edges = state.closed_edges.filter(
        (edge) => !edge.every((n) => e.payload.edge.includes(n)),
      );
  }
  state.plan_version =
    replay.plan_versions.filter((p) => p.time_s <= t).at(-1)?.plan_version ?? 0;
  $("replay-time").textContent = t + "s";
  render(state);
}
$("replay-slider").oninput = showReplay;
controls(false);

$("refresh-runs").onclick = async () => {
  try {
    const runs = await request("/api/runs");
    $("saved-runs").innerHTML = runs.length
      ? runs
          .map(
            (r) =>
              `<option value="${escape(r.run_id)}">${escape(r.run_id.slice(0, 8))} · ${escape(r.status)} · ${r.sim_time}s · ${escape(r.policy?.name)}</option>`,
          )
          .join("")
      : '<option value="">Chưa có phiên đã lưu</option>';
  } catch (error) {
    say(error.message);
  }
};
$("replay-saved").onclick = async () => {
  try {
    if ($("saved-runs").value)
      openReplay(
        await request(
          `/api/runs/${encodeURIComponent($("saved-runs").value)}/export`,
        ),
      );
  } catch (error) {
    say(error.message);
  }
};
$("restore-run").onclick = async () => {
  try {
    if (!$("saved-runs").value) return;
    render(
      await request(
        `/api/runs/${encodeURIComponent($("saved-runs").value)}/restore`,
        "POST",
      ),
    );
    say("Đã khôi phục snapshot; chỉ bấm Chạy khi bạn muốn tiếp tục.");
  } catch (error) {
    say(error.message);
  }
};

function restrictCampusPolicy() {
  const campus = $("map-id").value === "utc-campus";
  for (const option of $("policy").options) {
    if (option.value !== "heuristic") {
      option.disabled = option.dataset.available !== "true" || (campus !== option.value.startsWith("campus-gnn-mappo"));
    }
  }
  if ($("policy").selectedOptions[0]?.disabled) $("policy").value = "heuristic";
}
$("map-id").addEventListener("change", restrictCampusPolicy);
restrictCampusPolicy();
