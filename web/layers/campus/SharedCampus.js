import {campusModelAxes} from '../../app/campus-frame.js';
/** Shared by the management dashboard and live simulation; config is exported by core. */
export async function addSharedCampus(C,viewer,config,world,options={}) {
  const assets='assets/campus/';
  const current=await fetch(assets+'network.json').then(r=>{if(!r.ok)throw new Error('Không tải được mạng campus');return r.json();});
  if(current.sha256!==config.campus.sha256)throw new Error('Phiên dùng phiên bản campus khác. Hãy tạo phiên mới hoặc dùng đúng bộ assets của replay.');
  const buildings=[],routes=[];
  const frame=C.Transforms.eastNorthUpToFixedFrame(world([0,0,0]));
  try {
    for(const file of ['utc-campus.glb','extension.glb','stands.glb']) {
      const model=await C.Model.fromGltfAsync({url:assets+file,modelMatrix:frame,...campusModelAxes(C)});
      viewer.scene.primitives.add(model);buildings.push(model);
    }
    for(const zone of config.campus.layout.no_fly_zones) {
      const p=world(zone.min.map((v,i)=>(v+zone.max[i])/2));
      buildings.push(viewer.entities.add({position:p,orientation:C.Transforms.headingPitchRollQuaternion(p,new C.HeadingPitchRoll()),box:{dimensions:new C.Cartesian3(...zone.max.map((v,i)=>v-zone.min[i])),material:C.Color.RED.withAlpha(.07),outline:true,outlineColor:C.Color.RED.withAlpha(.35)}}));
    }
    for(const p of config.campus.pads) buildings.push(viewer.entities.add({position:world([p.position[0],p.position[1],p.surface_z+1]),label:{text:p.code+' · '+p.name,font:'11px sans-serif',showBackground:true,backgroundColor:C.Color.fromCssColorString('#163c32').withAlpha(.85),distanceDisplayCondition:new C.DistanceDisplayCondition(0,350)}}));
    if(options.routes!==false)for(const [a,b] of config.edges) routes.push(viewer.entities.add({polyline:{positions:[world(config.nodes[a]),world(config.nodes[b])],arcType:C.ArcType.NONE,width:1,material:C.Color.fromCssColorString('#5bb9b3').withAlpha(.07)}}));
  } catch(error) { for(const x of buildings) {if(viewer.scene.primitives.contains(x))viewer.scene.primitives.remove(x);else viewer.entities.remove(x);} throw error; }
  return {buildings,routes,dispose(){for(const x of [...buildings,...routes]) {if(viewer.scene.primitives.contains(x))viewer.scene.primitives.remove(x);else viewer.entities.remove(x);}}};
}
