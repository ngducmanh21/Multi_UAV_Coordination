import { setSessionStatus } from "../controls/ControlHeader.js";
import {campusReplay} from './campusReplay.js';
/** Credentials remain in memory. No token in URL, storage or WebSocket URL. */
export async function chooseLiveCampus() {
  if(!new URLSearchParams(location.search).has('live'))return null;
  const box=document.createElement('form');box.className='live-connect';
  box.innerHTML='<h2>Kết nối Live Map campus</h2><p>Tạo phiên Campus UTC trong Simulation Lab trước, rồi kết nối phiên đó tại đây.</p><label>Backend URL <input name="backend" type="url" required placeholder="http://127.0.0.1:8000"></label><label>API token <input name="token" type="password" required autocomplete="off"></label><button>Kết nối phiên hiện tại</button><p role="status"></p><a href="simulation.html">Mở Simulation Lab</a> · <a href="./">Xem replay campus</a>';
  document.body.append(box);
  if(location.pathname.startsWith('/app/'))box.elements.backend.value=location.origin;
  return new Promise(resolve=>{
    box.onsubmit=async event=>{
      event.preventDefault();const status=box.querySelector('[role=status]');
      try {
        const url=new URL(box.elements.backend.value);
        if(!['http:','https:'].includes(url.protocol))throw new Error('Backend cần http/https.');
        if(location.protocol==='https:'&&url.protocol==='http:')throw new Error('Backend local HTTP: mở http://127.0.0.1:8000/app/?live=1 để kết nối cùng nguồn.');
        const token=box.elements.token.value,base=url.origin;
        const read=async()=>{const r=await fetch(base+'/api/export',{headers:{Authorization:'Bearer '+token},signal:AbortSignal.timeout(8000)});if(!r.ok)throw new Error('Không đọc được phiên. Kiểm tra token và tạo phiên Campus UTC trước.');return r.json();};
        const data=await read();if(!data.config?.campus)throw new Error('Phiên hiện tại không dùng Campus UTC.');
        const run=campusReplay(data);run.live=true;
        box.remove();resolve({run,read,base,token});
      } catch(error){status.textContent=error.message;}
    };
  });
}
export function followLiveCampus(connection, run, C, viewer, start, uavs) {
  let stopped = false;
  let last = run.online.snapshot.sequence;
  const clock = viewer.clock;
  const at = seconds => C.JulianDate.addSeconds(start, seconds, new C.JulianDate());
  clock.currentTime = at(run.online.snapshot.sim_time);
  const source = document.querySelector("#source");
  const scrubber = document.getElementById("scrubber");
  document.querySelector("footer .clock-label").firstChild.textContent = "LIVE SIMULATION";
  document.querySelector("footer small").textContent = "Campus UTC · telemetry từ backend";
  for (const id of ["play", "reset", "scrubber", "speed"]) {
    document.getElementById(id).disabled = true;
  }

  function showStatus(snapshot) {
    source.textContent = `Live campus · ${snapshot.control_state} · đã nhận t=${snapshot.sim_time} s`;
    setSessionStatus("live");
  }

  async function tick() {
    try {
      const data = await connection.read();
      if (stopped) return;
      if (data.run_id !== run.run_id) throw new Error("Backend đã chuyển phiên. Kết nối lại để chọn phiên mới.");
      if (data.config.campus.sha256 !== run.scenario.campus.sha256) {
        throw new Error("Mạng campus thay đổi. Hãy kết nối lại.");
      }
      if (data.snapshot.sequence > last) {
        const next = campusReplay(data);
        uavs.appendTelemetry(data.telemetry);
        Object.assign(run, next, {live: true});
        last = data.snapshot.sequence;
        const simTime = data.snapshot.sim_time;
        const remaining = simTime - C.JulianDate.secondsDifference(clock.currentTime, start);
        clock.stopTime = at(simTime);
        scrubber.max = run.metrics.duration_s;
        // Consume received samples over one polling interval, with no extrapolation.
        clock.shouldAnimate = data.snapshot.control_state === "running" && remaining > 0;
        if (clock.shouldAnimate) clock.multiplier = remaining;
        else clock.currentTime = at(simTime);
        window.dispatchEvent(new Event("campus-update"));
        viewer.scene.requestRender();
      }
      showStatus(data.snapshot);
    } catch (error) {
      source.textContent = error.message + " Dữ liệu đang giữ là snapshot cũ.";
      setSessionStatus("offline");
    }
    if (!stopped) setTimeout(tick, 1000);
  }
  showStatus(run.online.snapshot);
  window.addEventListener("pagehide", () => { stopped = true; }, {once: true});
  tick();
}
