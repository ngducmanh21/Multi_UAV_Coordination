import fs from "node:fs";
import { buildNetwork, planRoute } from "../web/app/campus-network.js";
const read = (p) =>
  JSON.parse(fs.readFileSync(p, "utf8").replace(/^\uFEFF/, ""));
const a = read("web/assets/campus/airspace.json"),
  s = read("web/assets/campus/collision-source.json");
const n = buildNetwork(a, s);
if (process.argv.includes('--export')) fs.writeFileSync('runs/campus-network-audit.json', JSON.stringify({edges:n.edges.map(e=>({id:e.id,kind:e.kind,a:n.nodes.get(e.a).p,b:n.nodes.get(e.b).p}))}));
console.log("network", n.nodes.size, n.edges.length);
for (const p of a.pads.filter((p) => p.id !== "hub"))
  console.log(
    p.id,
    !!planRoute(n, "hub", p.id),
    n.adj.get("pad:" + p.id).length,
  );
const r = planRoute(n, "medical", "a1");
console.log(
  "medical → A",
  r && { length: r.length, duration: r.duration, legs: r.legs.length },
);
