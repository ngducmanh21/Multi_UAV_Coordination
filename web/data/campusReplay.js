import {validateOnlineReplay} from './onlineContract.js';
export function campusReplay(data) {
  validateOnlineReplay(data);
  const config=data.config, names=Object.fromEntries(config.campus.pads.map(p=>[p.node,p.name+' · '+p.code]));
  const plans=config.fleet.map(v=>{
    const rows=data.telemetry.filter(r=>r.uav_id===v.uav_id);
    const segments=rows.slice(1).map((r,i)=>[rows[i].time_s,r.time_s,[rows[i].x,rows[i].y,rows[i].z],[r.x,r.y,r.z],rows[i].status]);
    if(!segments.length)segments.push([0,1,v.home?config.nodes[v.home]:[0,0,0],config.nodes[v.home],'idle']);
    return {uav_id:v.uav_id,segments,delay_s:0,pickup_start_s:0,route_node_ids:[]};
  });
  return {run_id:data.run_id,schema_version:'3.0',preview:false,online:data,
    run_status:data.snapshot.status==='completed'?'success':data.snapshot.status,failure_reason:data.snapshot.failure_reason,
    telemetry:data.telemetry,plans,events:data.events,
    scenario:{...config,missions:config.fleet.map(v=>({uav_id:v.uav_id,start:names[v.home],goal:'Các bãi đỗ được phân công',speed_mps:v.speed_mps})),obstacles:config.campus.layout.buildings},
    metrics:{...data.metrics,duration_s:Math.max(1,data.snapshot.sim_time),total_delay_s:data.metrics.wait_s??0}};
}
