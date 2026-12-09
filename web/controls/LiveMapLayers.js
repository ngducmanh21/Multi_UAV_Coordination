import { airspacePaths } from "../data/liveTracking.js";

export function bindLiveMapLayers(C, viewer, run, world, campus) {
  const controls = document.getElementById("layers");
  const routeStatus = document.getElementById("map-route-status");
  const routeLegend = document.getElementById("route-legend");
  const closeLegend = document.getElementById("closure-legend");
  const toggleRoute = document.getElementById("toggle-workflow-route");
  const fitRoute = document.getElementById("fit-workflow-route");
  const {nodes} = run.scenario;
  const pads = new Map(run.scenario.campus.pads.map(pad => [pad.node, pad.code]));
  const hub = run.scenario.campus.operations_hub?.locker_node
    ?? run.scenario.campus.pads.find(pad => pad.code === "P-HUB")?.node;
  const color = css => C.Color.fromCssColorString(css);
  let mission, signature;
  let planEntities = [], closedEntities = [], routePoints = [];
  let routeVisible = true;

  function drawLines(paths, width, material, target) {
    for (const path of paths) {
      const positions = path.map(node => world(nodes[node]));
      target.push(viewer.entities.add({polyline: {
        positions, width, arcType: C.ArcType.NONE, material,
      }}));
    }
  }

  function markPad(id, caption, fill) {
    if (!pads.has(id) || !nodes[id]) return;
    planEntities.push(viewer.entities.add({
      position: world(nodes[id]),
      point: {
        pixelSize: 13, color: fill, outlineColor: C.Color.WHITE,
        outlineWidth: 2, disableDepthTestDistance: Infinity,
      },
      label: {
        text: `${caption} · ${pads.get(id)}`, font: "bold 12px sans-serif",
        showBackground: true, backgroundColor: color("#132e49").withAlpha(0.94),
        pixelOffset: new C.Cartesian2(0, 19), disableDepthTestDistance: Infinity,
      },
    }));
  }

  function render() {
    const snapshot = run.online.snapshot;
    const flow = snapshot.workflow?.orders?.[mission?.id];
    const plan = flow?.plan;
    const order = snapshot.orders.find(item => item.order_id === mission?.id);
    const showPlan = routeVisible && Boolean(order && plan?.edges.length);
    const mode = controls.value;
    const stamp = JSON.stringify([mission?.id, mission?.compare, plan?.id, showPlan, mode, snapshot.closed_edges]);
    if (stamp === signature) return;
    signature = stamp;
    for (const entity of [...planEntities, ...closedEntities]) viewer.entities.remove(entity);
    planEntities = [];
    closedEntities = [];
    routePoints = [];
    campus.setAirspaceVisible(mode !== "mission");
    for (const [node, marker] of campus.padMarkers) {
      const highlighted = showPlan && (node === flow.pickup_node || node === order.goal);
      marker.show = !highlighted && (mode !== "mission" || node === hub);
    }
    if (showPlan) {
      const main = airspacePaths(plan.edges, nodes, snapshot.closed_edges);
      routePoints = main.flat().map(node => world(nodes[node]));
      drawLines(main, 5, new C.PolylineOutlineMaterialProperty({
        color: color("#54e5c3"), outlineColor: color("#123c49"), outlineWidth: 1.5,
      }), planEntities);
      if (mission.compare) drawLines(airspacePaths(plan.alternate?.edges ?? [], nodes, snapshot.closed_edges),
        3, new C.PolylineDashMaterialProperty({color: color("#f7a936"), dashLength: 14}), planEntities);
      markPad(flow.pickup_node, "Lấy", color("#0c9c77"));
      markPad(order.goal, "Giao", color("#1265f5"));
    }
    drawLines(snapshot.closed_edges.filter(([a, b]) => nodes[a] && nodes[b]), 5,
      new C.PolylineDashMaterialProperty({color: color("#ffc47c"), gapColor: color("#854119")}), closedEntities);
    routeLegend.hidden = !routePoints.length;
    closeLegend.hidden = !snapshot.closed_edges.length;
    closeLegend.textContent = snapshot.closed_edges.length ? `${snapshot.closed_edges.length} đoạn đóng` : "";
    routeStatus.textContent = showPlan ? `Tuyến ${order.order_id}` : "";
    routeStatus.hidden = !showPlan;
    fitRoute.disabled = !routePoints.length;
    toggleRoute.hidden = !plan?.edges.length;
    toggleRoute.textContent = showPlan ? "Ẩn tuyến" : "Hiện tuyến";
    toggleRoute.setAttribute("aria-pressed", String(showPlan));
    viewer.scene.requestRender();
  }

  controls.onchange = render;
  toggleRoute.onclick = () => {
    routeVisible = !routeVisible;
    render();
  };
  render();
  return {
    showMission(id, compare = false) {
      if (id !== mission?.id || compare !== mission?.compare) routeVisible = true;
      mission = {id, compare};
      render();
    },
    routePoints: () => routePoints,
  };
}
