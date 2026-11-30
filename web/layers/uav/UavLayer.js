export function addUavLayer(C, viewer, run, world, start, at) {
  const colors=[C.Color.AQUAMARINE,C.Color.ORANGE,C.Color.CORNFLOWERBLUE];
  run.plans.forEach((plan,i)=>{
    const rows=run.telemetry.filter(r=>r.uav_id===plan.uav_id);
    const property=new C.SampledPositionProperty();
    rows.forEach(r=>property.addSample(at(r.time_s),world([r.x,r.y,r.z])));
    const color=colors[i%colors.length];
    viewer.entities.add({id:plan.uav_id,availability:new C.TimeIntervalCollection([new C.TimeInterval({start,stop:at(rows.at(-1).time_s)})]),position:property,
      point:{pixelSize:14,color,outlineColor:C.Color.WHITE,outlineWidth:2},
      label:{text:plan.uav_id,font:'14px sans-serif',pixelOffset:new C.Cartesian2(0,-25),fillColor:color},
      path:{width:3,material:color,leadTime:0,trailTime:120}});
  });
}
