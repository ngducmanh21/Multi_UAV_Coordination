import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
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
  assert.ok(medical.length > 300 && medical.length < 400);
  assert.equal(medical.maxAltitude, 35);
  assert.equal(planRoute(network, "medical", "giang_duong").maxAltitude, 105);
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
