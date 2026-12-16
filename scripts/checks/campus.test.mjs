import { corridorLines } from "../../web/layers/campus/SharedCampus.js";
import { planFleet, fleetPosition, closest } from "../../web/app/campus-fleet.js";
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { Axis, Matrix4, Cartesian3 } from "cesium";
import ModelUtility from "../../node_modules/@cesium/engine/Source/Scene/Model/ModelUtility.js";
import { campusModelAxes } from "../../web/app/campus-frame.js";
import { zoomCampusView } from "../../web/controls/CampusCamera.js";
import {
  buildNetwork,
  planRoute,
  segmentIntersectsBox,
  routePosition,
} from "../../web/app/campus-network.js";
const read = (p) => JSON.parse(readFileSync(p, "utf8").replace(/^\uFEFF/, ""));
const layout = read("web/assets/campus/airspace.json"),
  source = read("web/assets/campus/collision-source.json"),
  network = buildNetwork(layout, source);

test("campus zoom retains the cursor anchor and clamps the camera target to the area", () => {
  const {bounds} = layout;
  const target = [0, 0, 22], anchor = [120, -60, 22];
  assert.deepEqual(zoomCampusView(target, anchor, 0.5, bounds), [60, -30, 22]);
  assert.deepEqual(zoomCampusView([270, 240, 22], [-240, -200, 22], 2, bounds),
    [bounds.max[0], bounds.max[1], 22]);
});

test('actual Cesium axis correction aligns rendered GLB with every obstacle and pad', () => {
  const axes=campusModelAxes({Axis});
  const correction=ModelUtility.getAxisCorrectionMatrix(axes.upAxis,axes.forwardAxis,new Matrix4());
  for(const p of [...layout.pads.map(p=>p.position),...source.obstacles.flatMap(b=>[b.min,b.max])]) {
    const gltf=new Cartesian3(p[0],p[2],-p[1]);
    const rendered=Matrix4.multiplyByPoint(correction,gltf,new Cartesian3());
    assert.ok(Cartesian3.distance(rendered,Cartesian3.fromArray(p))<1e-8);
  }
  // Reproduce the original defect: the default Z-forward rotates the campus 90 degrees.
  const old=ModelUtility.getAxisCorrectionMatrix(Axis.Y,Axis.Z,new Matrix4());
  assert.deepEqual(Matrix4.multiplyByPoint(old,new Cartesian3(10,30,-20),new Cartesian3()),new Cartesian3(-20,10,30));
});
test("continuous segment collision catches crossing, tangency and clearance, not just endpoints", () => {
  const box = { min: [0, 0, 0], max: [10, 10, 10] };
  assert.equal(segmentIntersectsBox([-5, 5, 5], [15, 5, 5], box), true);
  assert.equal(segmentIntersectsBox([-5, -1, 5], [15, -1, 5], box), false);
  assert.equal(segmentIntersectsBox([-5, -1, 5], [15, -1, 5], box, 2), true);
  assert.equal(segmentIntersectsBox([5, 5, 11], [5, 5, 20], box), false);
  assert.equal(segmentIntersectsBox([5, 5, 10], [5, 5, 20], box), true);
});
test("all campus destinations connect through collision-checked corridors, including roof equipment", () => {
  assert.equal(layout.georeferenced, false);
  assert.equal(layout.buildings.length, 23);
  for (const b of layout.buildings)
    assert.ok(Math.abs(b.height - (b.max[2] - b.min[2])) < 0.001);
  for (const b of layout.buildings.filter(
    (b) => b.provenance === "simulation-extension",
  ))
    assert.ok(b.collision_max[2] >= b.max[2] + 2);
  for (const e of network.edges)
    assert.ok(
      network.clear(network.nodes.get(e.a).p, network.nodes.get(e.b).p),
      e.id,
    );
  for (const a of layout.pads)
    for (const b of layout.pads) {
      if (a.id === b.id) continue;
      const route = planRoute(network, a.id, b.id);
      assert.ok(route, `${a.id} -> ${b.id}`);
      assert.deepEqual(route.points[0], a.position);
      assert.deepEqual(routePosition(route, route.duration).point, b.position);
    }
  const medical = planRoute(network, "medical", "a1");
  assert.ok(medical.length > 0);
  assert.equal(medical.maxAltitude, 35);
  assert.equal(layout.pads.length,layout.buildings.length);
  for (const p of layout.pads) {
    assert.ok(p.surface_z < 6);
    assert.ok(Math.abs(p.position[2]-p.surface_z-.55)<1e-8);
    const r=planRoute(network,"medical",p.id);
    if(r) {const a=r.points.at(-2),b=r.points.at(-1);assert.equal(a[0],b[0]);assert.equal(a[1],b[1]);assert.ok(a[2]>b[2]);}
  }
});
test("closing corridors reroutes or reports disconnected, never fabricates a straight line", () => {
  const before = planRoute(network, "medical", "a1"),
    closed = new Set([before.legs[2].id]);
  const after = planRoute(network, "medical", "a1", closed);
  assert.ok(after);
  assert.ok(after.legs.every((e) => !closed.has(e.id)));
  const allAccess = new Set(network.adj.get("pad:medical").map((e) => e.id));
  assert.equal(planRoute(network, "medical", "a1", allAccess), null);
  assert.equal(planRoute(network, "medical", "medical"), null);
  const blocked = buildNetwork(
    {
      ...layout,
      no_fly_zones: [{ min: [-1000, -1000, -1000], max: [1000, 1000, 1000] }],
    },
    source,
  );
  assert.equal(planRoute(blocked, "medical", "a1"), null);
});

test('thin source roofs are retained and approach shafts never cut diagonally through buildings', () => {
  const roof=source.obstacles.find(b=>b.name.includes('Plane.004_L_a8'));
  assert.ok(roof, 'previous extractor dropped the zero-thickness A8 roof');
  assert.equal(network.clear([roof.min[0]+10,roof.min[1]+10,40],[roof.min[0]+10,roof.min[1]+10,50]), false);
  for(const e of network.edges) {
    const a=network.nodes.get(e.a).p,b=network.nodes.get(e.b).p;
    if(Math.abs(a[2]-b[2])>1e-6) assert.ok(Math.abs(a[0]-b[0])<1e-6 && Math.abs(a[1]-b[1])<1e-6,e.id);
    if(e.kind==='corridor') assert.ok(e.length<=20.001);
  }
  for(const p of layout.pads) {
    assert.equal(network.adj.get('pad:'+p.id).length,1);
    assert.equal(network.adj.get('pad:'+p.id)[0].kind,'approach');
  }
});

test('core artifact and dashboard replay share the exact campus graph', async () => {
  const graph=read('web/assets/campus/network.json');
  const replay=read('web/data/campus-example.json');
  assert.equal(graph.sha256,replay.config.campus.sha256);
  assert.equal(graph.edges.length,network.edges.length);
  assert.equal(Object.keys(graph.nodes).length,network.nodes.size);
  for(const [a,b] of graph.edges) assert.ok(Math.hypot(...graph.nodes[a].map((v,i)=>v-graph.nodes[b][i]))>0);
  const {campusReplay}=await import('../../web/data/campusReplay.js');
  const {flightState}=await import('../../web/data/demoPresentation.js');
  const run=campusReplay(replay);
  assert.equal(run.plans.length,4);
  assert.equal(flightState(run,run.plans[0],0).progress,0);
  assert.equal(flightState(run,run.plans[0],run.metrics.duration_s).progress,100);
});

test('learned campus replay identifies its packaged checkpoint and audited geometry', async () => {
  const replay=read('web/data/campus-learned-example.json');
  const manifest=read('models/manifest.json')['campus-gnn-mappo'];
  assert.equal(replay.snapshot.policy.name,'campus-gnn-mappo');
  assert.equal(replay.snapshot.policy.checkpoint_sha256,manifest.sha256);
  assert.equal(replay.config.campus.sha256,read('web/assets/campus/network.json').sha256);
  assert.equal(replay.run_metadata.geometry_violations,0);
  assert.ok(replay.run_metadata.geometry_checked_segments>0);
  assert.ok(replay.policy_decisions.length>0);
  for(const d of replay.policy_decisions) {
    assert.equal(d.policy_version,manifest.sha256);
    assert.equal(d.observation_version,'utc-campus-local-v1');
  }
  const {campusReplay}=await import('../../web/data/campusReplay.js');
  const run=campusReplay(replay);
  assert.equal(run.online.snapshot.policy.name,'campus-gnn-mappo');
});

test('v2 campus replay identifies its packaged checkpoint and audited geometry', async () => {
  const replay=read('web/data/campus-stable-example.json');
  const manifest=read('models/manifest.json')['campus-gnn-mappo-v2'];
  assert.equal(replay.snapshot.policy.name,'campus-gnn-mappo-v2');
  assert.equal(replay.snapshot.policy.checkpoint_sha256,manifest.sha256);
  assert.equal(replay.config.campus.sha256,read('web/assets/campus/network.json').sha256);
  assert.equal(replay.run_metadata.geometry_violations,0);
  assert.ok(replay.run_metadata.geometry_checked_segments>0);
  assert.ok(replay.policy_decisions.length>0);
  for(const d of replay.policy_decisions) {
    assert.equal(d.policy_version,manifest.sha256);
    assert.equal(d.observation_version,'utc-campus-local-v2');
  }
  const {campusReplay}=await import('../../web/data/campusReplay.js');
  const run=campusReplay(replay);
  assert.equal(run.online.snapshot.policy.name,'campus-gnn-mappo-v2');
});

test("live campus interpolates received telemetry and holds across missing samples", async () => {
  const C = await import("cesium");
  const { addUavLayer } = await import("../../web/layers/uav/UavLayer.js");
  const viewer = {entities: new C.EntityCollection()};
  const epoch = C.JulianDate.fromIso8601("2026-01-01T00:00:00Z");
  const at = t => C.JulianDate.addSeconds(epoch, t, new C.JulianDate());
  const sample = (time_s, x, y, z) => ({uav_id: "UAV-01", time_s, x, y, z});
  const start = sample(0, 10, 20, 4), rise = sample(1, 10, 20, 14);
  const afterGap = sample(4, 30, 20, 35);
  const run = {
    scenario: {campus: true},
    live: true,
    plans: [{uav_id: "UAV-01"}],
    telemetry: [start],
  };
  const layer = addUavLayer(C, viewer, run, C.Cartesian3.fromArray, at);
  layer.appendTelemetry([start, rise, afterGap]);
  const position = layer.entities[0].position;
  assert.deepEqual(position.getValue(at(0.5)), new C.Cartesian3(10, 20, 9));
  assert.deepEqual(position.getValue(at(3.9999)), new C.Cartesian3(10, 20, 14));
  assert.deepEqual(position.getValue(at(4)), new C.Cartesian3(30, 20, 35));
  assert.deepEqual(position.getValue(at(8)), new C.Cartesian3(30, 20, 35));
  assert.equal(layer.routes.length, 0);
});

test("live fleet still counts airborne UAVs at the newest telemetry sample", async () => {
  const {flightState} = await import("../../web/data/demoPresentation.js");
  const plan = {uav_id: "UAV-01", segments: [
    [0, 1, [0, 0, 0.2], [0, 0, 3.2], "flying"],
    [1, 2, [0, 0, 3.2], [0, 0, 3.2], "waiting"],
  ]};
  const run = {
    live: true,
    scenario: {nodes: {home: [0, 0, 0.2]}},
    metrics: {duration_s: 2},
    online: {
      config: {
        campus: {pads: [{node: "home"}]},
        fleet: [{uav_id: "UAV-01", home: "home", battery_wh: 20}],
        nodes: {home: [0, 0, 0.2]},
      },
      telemetry: [
        {uav_id: "UAV-01", time_s: 0, x: 0, y: 0, z: 0.2},
        {uav_id: "UAV-01", time_s: 1, x: 0, y: 0, z: 3.2},
        {uav_id: "UAV-01", time_s: 2, x: 0, y: 0, z: 3.2},
      ],
      vehicle_state: [],
      assignments: [],
      snapshot: {orders: []},
    },
  };
  assert.equal(flightState(run, plan, 0).airborne, false);
  assert.equal(flightState(run, plan, 2).airborne, true);
  assert.equal(flightState(run, plan, 2).speed, 0);
  plan.segments.pop();
  run.online.telemetry.pop();
  assert.equal(flightState(run, plan, 1).speed, 3);
});


test("corridor boundaries preserve metric width and altitude in both directions", () => {
  const a = [0, 0, 35], b = [3, 4, 35];
  const edge = {kind: "corridor", width: 6};
  for (const [start, end] of [[a,b], [b,a]]) {
    const [left, right] = corridorLines(start, end, edge);
    for (const [i, center] of [start, end].entries()) {
      const diff = left[i].map((v,k) => v - right[i][k]);
      assert.ok(Math.abs(Math.hypot(...diff) - 6) < 1e-9);
      assert.ok(Math.abs(3*diff[0] + 4*diff[1]) < 1e-9);
      assert.equal(left[i][2], center[2]);
      assert.equal(right[i][2], center[2]);
    }
  }
  const upper = [0,0,65];
  assert.deepEqual(corridorLines(a, upper, {kind:"vertical", width:6}), [[a, upper]]);
  assert.deepEqual(corridorLines(a, b, {...edge, width:0}), [[a,b]]);
});


function dispatch(settings = {}, closed = new Set()) {
  return planFleet(network, layout, "medical", "a1", closed,
    {count:6, width:12, levels:3, ...settings});
}

test("fleet uses parallel lanes on the same real edge at all three heights", () => {
  const fleet = dispatch();
  assert.deepEqual(fleet.parallel.map(m => m.z), [35,65,105]);
  for (const {pair,time,z} of fleet.parallel) {
    const [a,b] = pair.map(i => {
      const f = fleet.flights[i], state = fleetPosition(f,time);
      assert.equal(state.point[2], z);
      assert.equal(state.status, "Đang bay");
      return f.route.legs[state.leg];
    });
    assert.equal(a.id,b.id);
    assert.notEqual(a.lane,b.lane);
    assert.equal(a.width,12);
  }
  assert.ok(fleet.minimum >= 6 - 1e-7);
  for (const f of fleet.flights) {
    assert.equal(fleetPosition(f,f.departure-0.1).visible,false);
    assert.deepEqual(fleetPosition(f,f.departure).point,network.nodes.get("pad:medical").p);
    const end = f.departure + f.route.duration;
    assert.deepEqual(fleetPosition(f,end+1).point,network.nodes.get("pad:a1").p);
    assert.equal(fleetPosition(f,end+3).visible,false);
  }
});

test("all width and tier choices keep continuous separation and actual obstacle clearance", () => {
  for (const width of [6,12,18]) for (const levels of [1,2,3]) {
    const fleet = dispatch({width,levels,count:8});
    assert.equal(fleet.flights.length,8);
    assert.ok(fleet.minimum >= 6-1e-7);
    if (width===6) assert.equal(fleet.parallel.length,0);
    assert.equal(Math.max(...fleet.flights.map(f=>f.lane)),width/6);
    for (const {route,axis} of fleet.flights) {
      route.legs.forEach((e,i) => {
        assert.ok(network.clear(route.points[i],route.points[i+1]),e.id);
        assert.ok(e.lane===null || e.lane<=e.width/6);
        assert.ok(e.speed_mps<=8.000001);
      });
      axis.legs.forEach((e,i) => {
        if (e.width<=6) return;
        assert.ok(!network.restrictions.some(box =>
          segmentIntersectsBox(axis.points[i],axis.points[i+1],box,e.width/2+3)));
      });
    }
  }
});

test("fleet replans closed segments, shares narrow sections and rejects blocked pads", () => {
  const before = dispatch({width:18});
  assert.ok(before.flights.some(f=>f.route.legs.some(e=>e.kind==="corridor" && !e.lane)));
  const edge = before.flights[0].route.legs.find(e=>e.lane);
  const after = dispatch({},new Set([edge.id]));
  assert.ok(after.flights.every(f=>!f.route.legs.some(e=>e.id===edge.id)));
  assert.equal(dispatch({},new Set([before.flights[0].route.legs[0].id])),null);
  assert.equal(dispatch({width:10}),null);
  assert.equal(dispatch({count:0}),null);
});

test("fleet separation includes between-sample crossings and touchdown holds", () => {
  const a = [{start:0,end:1,p:[0,0,35],v:[20,0,0]}];
  const b = [{start:0,end:1,p:[10,-10,35],v:[0,20,0]}];
  assert.equal(closest(a,b),0);
  assert.equal(closest(a,b,2),Infinity);
  assert.equal(closest(a,[{start:1,end:3,p:[20,0,35],v:[0,0,0]}]),0);
});
