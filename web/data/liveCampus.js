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
        const read=async()=>{const r=await fetch(base+'/api/export',{headers:{Authorization:'Bearer '+token}});if(!r.ok)throw new Error('Không đọc được phiên. Kiểm tra token và tạo phiên Campus UTC trước.');return r.json();};
        const data=await read();if(!data.config?.campus)throw new Error('Phiên hiện tại không dùng Campus UTC.');
        const run=campusReplay(data);run.live=true;
        box.remove();resolve({run,read,base,token});
      } catch(error){status.textContent=error.message;}
    };
  });
}
export function followLiveCampus(connection,run,C,viewer,world,start,uavs) {
  let stopped=false,last=-1;
  const source=document.querySelector('#source');
  document.querySelector('footer .clock-label').firstChild.textContent='LIVE SIMULATION';
  document.querySelector('footer small').textContent='Campus UTC · backend kết nối';
  for(const id of ['play','reset','scrubber','speed'])document.getElementById(id).disabled=true;
  const badge=document.querySelector('.online');
  const tick=async()=>{
    try {
      const data=await connection.read();
      if(data.run_id!==run.run_id)throw new Error('Backend đã chuyển phiên. Kết nối lại để chọn phiên mới.');
      if(data.config.campus.sha256!==run.scenario.campus.sha256)throw new Error('Mạng campus thay đổi; cần kết nối lại.');
      if(data.snapshot.sequence>last) {
        last=data.snapshot.sequence;
        const next=campusReplay(data);Object.assign(run,next,{live:true});
        for(const entity of uavs.entities) {
          const v=data.snapshot.vehicles.find(v=>v.uav_id===entity.id);
          // Snapshot updates are discrete: no tween cutting corners across missing samples.
          entity.position=world(v.position);
        }
        viewer.clock.stopTime=C.JulianDate.addSeconds(start,run.metrics.duration_s,new C.JulianDate());
        viewer.clock.currentTime=C.JulianDate.addSeconds(start,data.snapshot.sim_time,new C.JulianDate());
        document.getElementById("scrubber").max=run.metrics.duration_s;
        viewer.clock.shouldAnimate=false;
        window.dispatchEvent(new Event("campus-update"));
      }
      source.textContent='Live campus · '+data.snapshot.control_state+' · t='+data.snapshot.sim_time+' s';
      badge.textContent='Live · backend đã kết nối';
    } catch(error){source.textContent=error.message+' Dữ liệu đang giữ là snapshot cũ.';badge.textContent='Mất kết nối · snapshot cũ';}
    if(!stopped)setTimeout(tick,1000);
  };
  window.addEventListener('pagehide',()=>{stopped=true;},{once:true});tick();
}
