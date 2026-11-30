export function addCampusLayer(C, viewer, run, world) {
  for(const b of run.scenario.obstacles){
    const center=b.min.map((x,i)=>(x+b.max[i])/2);
    const pos=world(center);
    viewer.entities.add({position:pos,orientation:C.Transforms.headingPitchRollQuaternion(pos,new C.HeadingPitchRoll()),
      box:{dimensions:new C.Cartesian3(...b.max.map((x,i)=>x-b.min[i])),material:C.Color.fromCssColorString('#cedcde'),outline:true,outlineColor:C.Color.fromCssColorString('#71888e')}});
  }
  for(const [a,b] of run.scenario.edges){viewer.entities.add({polyline:{positions:[world(run.scenario.nodes[a]),world(run.scenario.nodes[b])],width:3,material:C.Color.WHITE.withAlpha(.35)}});}
}
